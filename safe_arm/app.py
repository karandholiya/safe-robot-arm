"""The local web interface.  python -m safe_arm.app  ->  http://127.0.0.1:8765

Only reachable from this computer. Threads:
  simulation  steps the physics in real time and checks the stop latch every step
  palm        watches the webcam (optional)
  voice       listens to the microphone (optional)
Slow work, such as the language model, never runs in the simulation thread.
"""
from __future__ import annotations

import collections
import queue
import threading
import time
from pathlib import Path

import mujoco
import numpy as np
from flask import Flask, Response, jsonify, request, send_from_directory

from . import config as C
from .commands import Command
from .kinematics import fk
from .llm import Parser
from .palm import HAND_MODEL, PalmWatcher
from .pipeline import Pipeline, Result
from .robot import Robot
from .stop import StopLatch
from .voice import WHISPER, Listener
from .words import is_stop, sounds_like_command

PORT = 8765
WEB = Path(__file__).resolve().parent / "web"


class System:
    def __init__(self, parser: Parser | None = None) -> None:
        self.latch = StopLatch()
        self.robot = Robot(self.latch)
        self.pipeline = Pipeline(self.robot, parser or Parser.load())
        self.palm = PalmWatcher(self.latch)
        self.voice = Listener(self.latch, self._heard)
        self.log: collections.deque = collections.deque(maxlen=30)
        self.last: dict | None = None
        self.thinking = False
        self.path_id, self.path = 0, dict(id=0, ok=True, points=[])
        self.realtime = 1.0
        self._one = threading.Lock()              # one command at a time
        self._spoken: queue.Queue = queue.Queue(maxsize=3)
        self._outcome_seen = None
        self._alive = threading.Event()

    def start(self) -> None:
        self._alive.set()
        for f in (self._simulate, self._speech_worker):
            threading.Thread(target=f, name=f.__name__, daemon=True).start()

    def close(self) -> None:
        self._alive.clear()
        self.palm.stop()
        self.voice.stop()

    def note(self, kind: str, text: str) -> None:
        self.log.appendleft(dict(kind=kind, text=text, at=time.time()))

    # ---- commands ----
    def command(self, text: str, via: str = "typed", stops: int | None = None) -> dict:
        stops = self.latch.count if stops is None else stops      # before any waiting
        if is_stop(text):                         # never waits behind another command
            result = self.pipeline.handle(text)
        else:
            with self._one:
                self.thinking = True
                try:
                    result = self.pipeline.handle(text, stops=stops)
                finally:
                    self.thinking = False
        return self._record(result, via)

    def _record(self, result: Result, via: str) -> dict:
        d = result.as_dict() | {"via": via}
        self.last = d
        plan = result.decision.plan or result.decision.rejected
        if plan is not None:
            pts = [fk(q).round(4).tolist() for m in plan.moves for q in m.q[::2]]
            self.path = dict(id=self.path_id + 1, ok=result.decision.plan is not None, points=pts)
            self.path_id += 1
        self.note(d["decision"], f"\u201c{d['text']}\u201d \u2014 {d['reason']}")
        return d

    def act(self, data: dict) -> dict:
        """A click. Same strict format, same checker, no language model."""
        stops = self.latch.count
        command = Command.model_validate(data)
        with self._one:
            return self._record(self.pipeline.act(command, stops), "clicked")

    def _heard(self, text: str) -> None:
        """Called in the voice thread. Hand over quickly so listening for 'stop' goes on."""
        if not is_stop(text) and (self.latch.is_set() or not sounds_like_command(text)):
            return                                # talk in the room, not a command
        try:
            self._spoken.put_nowait((text, self.latch.count))
        except queue.Full:
            self.note("info", f"Skipped \u201c{text}\u201d because earlier commands are still waiting.")

    def _speech_worker(self) -> None:
        while self._alive.is_set():
            try:
                text, stops = self._spoken.get(timeout=0.3)
            except queue.Empty:
                continue
            self.command(text, "spoken", stops)

    # ---- threads ----
    def _simulate(self) -> None:
        dt, batch = self.robot.scene.model.opt.timestep, 5
        clock, was_set, n, mark = time.perf_counter(), False, 0, time.perf_counter()
        while self._alive.is_set():
            for _ in range(batch):
                self.robot.tick()
            n += batch
            self.palm.check_alive()
            now_set = self.latch.is_set()
            if now_set and not was_set and self.latch.info:
                self.note("stop", f"Stopped by {self.latch.info.source}.")
            was_set = now_set
            out = self.robot.outcome
            if out is not None and out is not self._outcome_seen:
                self._outcome_seen = out
                if out.status != "stopped":
                    self.note(out.status, out.reason or "Finished the motion.")
            clock += dt * batch
            wait = clock - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
            elif wait < -0.25:
                clock = time.perf_counter()       # fell behind: slow down, do not rush the robot
            if n >= 500:
                t = time.perf_counter()
                self.realtime, n, mark = n * dt / (t - mark), 0, t

    # ---- 3D view ----
    def scene(self) -> dict:
        """Every shape in the simulation, read from the model, so the page draws what is really checked."""
        m = self.robot.scene.model
        kinds = {int(getattr(mujoco.mjtGeom, f"mjGEOM_{k.upper()}")): k for k in ("box", "capsule", "cylinder")}
        geoms = [dict(name=m.geom(g).name, kind=kinds[int(m.geom_type[g])], size=m.geom_size[g].tolist(),
                      body=int(m.geom_bodyid[g]), pos=m.geom_pos[g].tolist(), quat=m.geom_quat[g].tolist())
                 for g in range(m.ngeom) if int(m.geom_type[g]) in kinds]
        return dict(bodies=[m.body(b).name for b in range(m.nbody)], geoms=geoms, reach=[C.R_MIN, C.R_MAX], y_max=C.Y_ABS_MAX)

    def pose(self) -> dict:
        """Small and quick: asked for about 30 times a second."""
        rb, info = self.robot, self.latch.info
        with rb.lock:
            d = rb.data
            bodies = np.round(np.hstack([d.xpos, d.xquat]), 5).tolist()
            tcp, busy, held = d.site_xpos[rb.scene.tcp].round(4).tolist(), rb.busy, rb.holding
            step = rb._step.label if busy else ""
            progress = (rb._index + 1) / (len(rb.plan.steps) + 1) if busy else 0
            gap = rb.vessel_now
        return dict(t=time.perf_counter(), bodies=bodies, tcp=tcp, busy=busy, holding=held, step=step, progress=round(progress, 2),
                    vessel_cm=round(gap * 100, 1), stopped=self.latch.is_set(), stop_source=info.source if info else "",
                    palm=self.palm.palm, thinking=self.thinking, path=self.path_id)

    def suggestions(self) -> list[str]:
        st = self.robot.state()
        if st.holding:
            return ["Put it in the tray", f"Put the {st.holding} at x 32 y -24", "Go home"]
        spots, out = {"needle": "x 38 y -20", "gauze": "x 26 y -28"}, []
        for o, (x, y, *_r) in st.objects.items():
            out.append(f"Put the {o} at {spots[o]}" if y > 0.14 else f"Put the {o} in the tray")
        return out + ["Go home", "Pick it up", "Put the needle on the vessel"]

    # ---- what the page shows ----
    def snapshot(self) -> dict:
        rb, info = self.robot, self.latch.info
        with rb.lock:
            x, y, z = rb.data.site_xpos[rb.scene.tcp] * 100
            holding, busy = rb.holding, rb.busy
            step = rb._step.label if busy else ""
        return dict(
            stopped=self.latch.is_set(), stop_source=info.source if info else "", stop_detail=info.detail if info else "",
            busy=busy, step=step, thinking=self.thinking, holding=holding, gripper=[round(float(v), 1) for v in (x, y, z)],
            vessel_cm=round(rb.vessel_now * 100, 1), realtime=round(self.realtime, 2),
            model="language model" if self.pipeline.parser.model else "rules only",
            camera=dict(status=self.palm.status, palm=self.palm.palm, fps=round(self.palm.fps), available=HAND_MODEL.exists()),
            voice=dict(status=self.voice.status, level=round(self.voice.level, 4), text=self.voice.last_text,
                       available=(WHISPER / "model.bin").exists()),
            suggest=self.suggestions(), last=self.last, log=list(self.log)[:12])


def create_app(system: System, port: int = PORT) -> Flask:
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 4096
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}", "localhost"}

    @app.before_request
    def only_this_computer():
        # Stops other websites open in the browser from sending commands to the robot.
        if request.host not in hosts:
            return jsonify(error="wrong host"), 403
        if request.method == "POST" and not request.is_json:
            return jsonify(error="JSON only"), 415

    def body(key, kind, default):
        data = request.get_json(silent=True)
        v = data.get(key, default) if isinstance(data, dict) else default
        return v if isinstance(v, kind) else default

    @app.get("/")
    def page():
        return send_from_directory(WEB, "index.html", max_age=0)

    @app.get("/web/<path:name>")
    def web_file(name):
        return send_from_directory(WEB, name, max_age=0)

    @app.get("/api/scene")
    def scene():
        return jsonify(system.scene())

    @app.get("/api/pose")
    def pose():
        return jsonify(system.pose())

    @app.get("/api/path")
    def path():
        return jsonify(system.path)

    @app.get("/api/camera.jpg")
    def camera_picture():
        jpeg = system.palm.jpeg
        return Response(jpeg, mimetype="image/jpeg", headers={"Cache-Control": "no-store"}) if jpeg else ("", 204)

    @app.post("/api/act")
    def act():
        try:
            return jsonify(system.act(request.get_json(silent=True)))
        except ValueError as e:
            return jsonify(error=str(e).splitlines()[0]), 400

    @app.get("/api/state")
    def state():
        return jsonify(system.snapshot())

    @app.post("/api/command")
    def command():
        return jsonify(system.command(body("text", str, "")))

    @app.post("/api/stop")
    def stop():
        system.latch.trigger("stop button")
        return jsonify(ok=True)

    @app.post("/api/resume")
    def resume():
        ok, message = system.latch.resume(body("confirm", str, ""))
        system.note("info", message)
        return jsonify(ok=ok, message=message)

    @app.post("/api/reset")
    def reset():
        """Puts the scene back. Does not clear a stop."""
        system.robot.reset()
        system.last = None
        system.note("info", "Scene reset.")
        return jsonify(ok=True)

    @app.post("/api/camera")
    def camera():
        (system.palm.start if body("on", bool, False) else system.palm.stop)()
        return jsonify(ok=True)

    @app.post("/api/voice")
    def voice():
        (system.voice.start if body("on", bool, False) else system.voice.stop)()
        return jsonify(ok=True)

    return app


def main() -> None:
    import logging
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    print("Loading ...", flush=True)
    system = System()
    system.start()
    print(f"Simulation only, not a medical device.\nOpen http://127.0.0.1:{PORT}", flush=True)
    create_app(system).run("127.0.0.1", PORT, threaded=True)


if __name__ == "__main__":
    main()
