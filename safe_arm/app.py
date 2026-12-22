"""The local web interface.  python -m safe_arm.app  ->  http://127.0.0.1:8765

Only reachable from this computer. Threads:
  simulation  steps the physics in real time and checks the stop latch every step
  render      draws the robot from a copy of its state
  palm        watches the webcam (optional)
  voice       listens to the microphone (optional)
Slow work, such as the language model, never runs in the simulation thread.
"""
from __future__ import annotations

import collections
import io
import queue
import threading
import time

import mujoco
import numpy as np
from flask import Flask, Response, jsonify, render_template, request
from PIL import Image

from . import config as C
from .kinematics import fk
from .llm import Parser
from .palm import HAND_MODEL, PalmWatcher
from .pipeline import Pipeline, Result
from .robot import Robot
from .stop import StopLatch
from .voice import WHISPER, Listener
from .words import is_stop

PORT = 8765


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
        self.frame: bytes | None = None
        self.realtime = 1.0
        self._one = threading.Lock()              # one command at a time
        self._spoken: queue.Queue = queue.Queue(maxsize=3)
        self._outcome_seen = None
        self._alive = threading.Event()

    def start(self) -> None:
        self._alive.set()
        for f in (self._simulate, self._render, self._speech_worker):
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
        self.note(d["decision"], f"\u201c{d['text']}\u201d \u2014 {d['reason']}")
        return d

    def _heard(self, text: str) -> None:
        """Called in the voice thread. Hand over quickly so listening for 'stop' goes on."""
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

    def _render(self) -> None:
        s = self.robot.scene
        d = mujoco.MjData(s.model)
        trail, plan_seen = [], None
        with mujoco.Renderer(s.model, 560, 896) as r:
            while self._alive.is_set():
                t = time.perf_counter()
                with self.robot.lock:
                    d.qpos[:] = self.robot.data.qpos
                    plan = self.robot.plan
                if plan is not plan_seen:
                    plan_seen = plan
                    pts = np.array([fk(q) for m in plan.moves for q in m.q[::4]]) if plan else []
                    trail = pts[:: max(1, len(pts) // 90)] if len(pts) else []
                mujoco.mj_forward(s.model, d)
                r.update_scene(d, camera="main")
                for p in trail:
                    if r.scene.ngeom >= r.scene.maxgeom:
                        break
                    mujoco.mjv_initGeom(r.scene.geoms[r.scene.ngeom], mujoco.mjtGeom.mjGEOM_SPHERE,
                                        np.full(3, 0.0035), p, np.eye(3).ravel(), np.array([0.05, 0.35, 0.75, 0.9], np.float32))
                    r.scene.ngeom += 1
                buf = io.BytesIO()
                Image.fromarray(r.render()).save(buf, "JPEG", quality=82)
                self.frame = buf.getvalue()
                time.sleep(max(0.005, 0.04 - (time.perf_counter() - t)))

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
            last=self.last, log=list(self.log)[:12])


def create_app(system: System, port: int = PORT) -> Flask:
    app = Flask(__name__, template_folder="web", static_folder=None)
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
        return render_template("index.html")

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

    def stream(get):
        def gen():
            last = None
            while True:
                f = get()
                if f is not None and f is not last:
                    last = f
                    yield b"--f\r\nContent-Type: image/jpeg\r\n\r\n" + f + b"\r\n"
                time.sleep(0.02)
        return Response(gen(), mimetype="multipart/x-mixed-replace; boundary=f")

    @app.get("/stream/robot")
    def robot_stream():
        return stream(lambda: system.frame)

    @app.get("/stream/camera")
    def camera_stream():
        return stream(lambda: system.palm.jpeg)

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
