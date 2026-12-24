"""The local web interface.  python -m safe_arm.app  ->  http://127.0.0.1:8765

Only reachable from this computer. Threads:
  simulation  steps the physics in real time and checks the stop latch every step
  palm        watches the webcam (optional)
  voice       listens to the microphone (optional)
Slow work, such as the language model, never runs in the simulation thread.
"""
from __future__ import annotations

import collections
import math
import queue
import threading
import time
from pathlib import Path

import mujoco
import numpy as np
from flask import Flask, Response, jsonify, request, send_from_directory

from . import config as C
from .commands import Command
from .hand import HandPilot
from .kinematics import fk
from .live import clamp_target
from .llm import Parser
from .palm import HAND_MODEL, PalmWatcher
from .pipeline import Pipeline, Result
from .robot import Robot
from .stop import StopLatch
from .voice import WHISPER, Listener
from .words import is_stop, sounds_like_command
from .worlds import LAB, TRAY_BOX, WORLDS, Mission, World

PORT = 8765
HAND_PULL, MOUSE_PULL = 0.055, 0.030            # metres
WEB = Path(__file__).resolve().parent / "web"


class System:
    def __init__(self, parser: Parser | None = None, world: World = LAB) -> None:
        self.latch = StopLatch()
        self.robot = Robot(self.latch, world=world)
        self.pipeline = Pipeline(self.robot, parser or Parser.load())
        self.palm = PalmWatcher(self.latch)
        self.palm.on_hands = self._hands
        self.pilot, self.live_mode, self.hand_seen = HandPilot(), "mouse", False
        self._grabs: queue.Queue = queue.Queue(maxsize=1)
        self.mission, self.world_id = Mission(world), 1
        self.demo_id = self.demo_on = 0
        self.message: dict | None = None
        self.voice = Listener(self.latch, self._heard)
        self.log: collections.deque = collections.deque(maxlen=30)
        self.last: dict | None = None
        self.thinking = False
        self.path_id, self.path = 0, dict(id=0, ok=True, points=[])
        self.realtime = 1.0
        self._locked: str | None = None           # what the aim is locked onto
        self._one = threading.Lock()              # one command at a time
        self._spoken: queue.Queue = queue.Queue(maxsize=3)
        self._outcome_seen = None
        self._alive = threading.Event()

    def start(self) -> None:
        self._alive.set()
        for f in (self._simulate, self._speech_worker, self._grab_worker):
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
        if via != "demo":
            self.demo_id += 1                     # you take over from the demo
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
        if d["decision"] == "refuse" and via != "demo":
            self.mission.slip()
        self.note(d["decision"], f"\u201c{d['text']}\u201d \u2014 {d['reason']}")
        return d

    def act(self, data: dict) -> dict:
        """A click. Same strict format, same checker, no language model."""
        stops = self.latch.count
        self.demo_id += 1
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
        dt, batch, turns = self.robot.scene.model.opt.timestep, 5, 0
        clock, was_set, n, mark = time.perf_counter(), False, 0, time.perf_counter()
        while self._alive.is_set():
            for _ in range(batch):
                self.robot.tick()
            n += batch
            self.palm.check_alive()
            turns += 1
            if turns % 10 == 0:
                rb = self.robot
                with rb.lock:
                    st = rb.state()
                    moving = rb.busy or (rb.live is not None and float(np.abs(rb.live.vel[:3]).max()) > 0.02)
                    self.mission.update(st, moving, rb.vessel_now, rb.steps * dt)
            now_set = self.latch.is_set()
            if now_set and not was_set and self.latch.info:
                self.note("stop", f"Stopped by {self.latch.info.source}.")
            was_set = now_set
            out = self.robot.outcome
            if out is not None and out is not self._outcome_seen:
                self._outcome_seen = out
                if out.status != "stopped":
                    self.note(out.status, out.reason or "Finished the motion.")
                if out.status == "failed":
                    self.mission.slip()
                    self._say(out.reason + " Please try again.", "failed")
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
        return dict(bodies=[m.body(b).name for b in range(m.nbody)], geoms=geoms, reach=[C.R_MIN, C.R_MAX], y_max=C.Y_ABS_MAX,
                    world=self.world_id, key=self.world.key, objects=list(self.world.objects), spots=self.world.spots,
                    stack=self.world.stack, tray=self.world.tell("tray"), places={n: self.world.place(n) for n in ("tray", *self.world.spots)}, zone=self.world.tell("vessel zone"),
                    tray_box=TRAY_BOX)

    def pose(self) -> dict:
        """Small and quick: asked for about 30 times a second."""
        rb, info = self.robot, self.latch.info
        with rb.lock:
            d = rb.data
            bodies = np.round(np.hstack([d.xpos, d.xquat]), 5).tolist()
            tcp, busy, held = d.site_xpos[rb.scene.tcp].round(4).tolist(), rb.busy, rb.holding
            step = rb._step.label if busy else ""
            progress = (rb._index + 1) / (len(rb.plan.steps) + 1) if busy else 0
            gap, live = rb.vessel_now, rb.live
            aim = live.target if live else None
            hint = self._choice()[1] if live and not busy else ""
        return dict(t=time.perf_counter(), bodies=bodies, tcp=tcp, busy=busy, holding=held, step=step, progress=round(progress, 2),
                    vessel_cm=round(gap * 100, 1), stopped=self.latch.is_set(), stop_source=info.source if info else "",
                    palm=self.palm.palm, thinking=self.thinking, path=self.path_id, world=self.world_id,
                    live=self.live_mode if live else "off", aim=aim, hint=hint, glove=self.pilot.shape if live and self.live_mode == "hand" else None, blocked=bool(live and live.blocked), hand=self.hand_seen, pinched=self.pilot.closed,
                    demo=bool(self.demo_on and self.demo_on == self.demo_id))

    def suggestions(self) -> list[str]:
        st, w = self.robot.state(), self.world
        if st.holding:
            return [w.tell("Put it in the tray"), *[f"Put it {w.place(s)}" for s in w.spots], "Go home"]
        return [*w.ideas, "Go home"]

    # ---- scenes and missions ----
    @property
    def world(self) -> World:
        return self.robot.scene.world

    def load(self, key: str) -> None:
        self.demo_id += 1
        with self._one:
            self.pipeline.load(WORLDS[key])
            self._fresh()
            self.world_id += 1
        self.note("info", f"{self.world.title} opened.")

    def reset(self) -> None:
        self.demo_id += 1
        self.robot.reset()
        self._fresh()
        self.note("info", "Scene reset.")

    def _fresh(self) -> None:
        self.last, self.message, self.mission = None, None, Mission(self.world)
        self.pilot.reset()
        self.palm.steering = False
        self.path = dict(id=self.path_id + 1, ok=True, points=[])
        self.path_id += 1

    def play_demo(self) -> None:
        self.robot.set_live(False)
        self.demo_id += 1
        threading.Thread(target=self._demo, args=(self.demo_id, self.latch.count), name="demo", daemon=True).start()

    def _demo(self, me: int, stops: int) -> None:
        """Types the scene's demo sentences. They go through the same parser and checker as yours."""
        self.demo_on = me
        try:
            for text in self.world.demo:
                if me != self.demo_id or self.latch.count != stops:
                    return
                self.command(text, "demo", stops)
                time.sleep(1.2)
                while self.robot.busy:
                    time.sleep(0.05)
        finally:
            if self.demo_on == me:
                self.demo_on = 0

    # ---- live control ----
    def live(self, mode: str) -> tuple[bool, str]:
        """mode is "hand", "mouse" or "off"."""
        self.demo_id += 1
        self.pilot.reset()
        self.palm.steering = mode == "hand"
        if mode == "off":
            self.robot.set_live(False)
            return True, ""
        if mode == "hand":
            if not HAND_MODEL.exists():
                return False, "The hand tracking model is not installed."
            self.palm.start()
        if not self.robot.set_live(True):
            return False, "The robot is stopped. Hold the green button first."
        self.live_mode = mode
        return True, ""

    def aim(self, x: float, y: float) -> None:
        live = self.robot.live
        if live:
            live.target = clamp_target(*self._pull(x, y, HAND_PULL if self.live_mode == "hand" else MOUSE_PULL))

    def _pull(self, x: float, y: float, radius: float) -> tuple[float, float]:
        """Aim help: near something useful, the aim locks onto its centre. The safety filter comes after this."""
        st, w = self.robot.state(), self.world
        if not st.holding:
            places = {o: p[:2] for o, p in st.objects.items()}
        else:
            places = dict(w.spots) | ({o: p[:2] for o, p in st.objects.items() if o != st.holding} if w.stack else {})
        far = {n: math.hypot(p[0] - x, p[1] - y) - (0.015 if n == self._locked else 0) for n, p in places.items()}
        best = min(far, key=far.get, default=None)
        self._locked = best if best is not None and far[best] < radius else None
        return places[self._locked] if self._locked else (x, y)

    def _hands(self, hands, width, height, palm) -> None:
        """Called by the camera thread for every picture, so it must stay quick."""
        if self.robot.live is None or self.live_mode != "hand":
            return
        point, event = self.pilot.update(hands, width, height, palm)
        self.hand_seen = point is not None
        if point:
            self.aim(*point)
        if event:
            try:
                self._grabs.put_nowait((event, self.latch.count))
            except queue.Full:
                pass

    def _grab_worker(self) -> None:
        while self._alive.is_set():
            try:
                event, stops = self._grabs.get(timeout=0.3)
            except queue.Empty:
                continue
            if self.latch.count == stops:
                self.grab(event)

    def grab(self, event: str = "toggle") -> dict:
        """Picks up what is below the gripper, or puts down what it holds. Always a full checked plan."""
        st, w = self.robot.state(), self.world
        if self.robot.live is None or self.robot.busy or (event == "grab" and st.holding) or (event == "release" and not st.holding):
            return {}
        action, _ = self._choice()
        return self.act(action) if action else self._say("Nothing to grab here. Aim at an object first.")

    def _choice(self) -> tuple[dict | None, str]:
        """What a grab or a release would do now, and the words for it. The page shows exactly this."""
        st, w, live = self.robot.state(), self.world, self.robot.live
        x, y = live.target if live and live.target else st.pose.xyz[:2]         # where you aim, not where the arm has got to
        if not st.holding:
            near = sorted((round(math.hypot(p[0] - x, p[1] - y), 2), -p[2], o) for o, p in st.objects.items())
            if near[0][0] > 0.05:
                return None, ""
            return dict(action="pick", object=near[0][2]), f"grab the {near[0][2]}"
        base = dict(action="pick_and_place", object=st.holding)
        rest = sorted((math.hypot(p[0] - x, p[1] - y), -p[2], o) for o, p in st.objects.items() if o != st.holding)
        spot = min(((math.hypot(sx - x, sy - y), n) for n, (sx, sy) in w.spots.items()), default=(9, ""))
        if w.stack and rest[0][0] < 0.045:
            under = min((r for r in rest if r[0] < rest[0][0] + 0.02), key=lambda r: r[1])[2]
            return base | dict(target=under), f"put it on the {under}"
        if spot[0] < 0.06:
            return base | dict(target=spot[1]), f"put it {w.place(spot[1])}"
        if TRAY_BOX[0] - 0.05 < x < TRAY_BOX[1] + 0.05 and TRAY_BOX[2] - 0.05 < y < TRAY_BOX[3] + 0.05:
            return base | dict(target="tray"), f"put it {w.place('tray')}"
        return base | dict(position_cm=dict(x=round(x * 100), y=round(y * 100))), "put it down here"

    def _say(self, text: str, kind: str = "hint") -> dict:
        self.message = dict(text=text, kind=kind, at=time.time())
        return dict(message=text)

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
            suggest=self.suggestions(), message=self.message,
            world=dict(key=self.world.key, title=self.world.title, brief=self.world.brief),
            worlds=[dict(key=w.key, title=w.title, short=w.key.capitalize()) for w in WORLDS.values()],
            mission=self.mission.as_dict(rb.steps * rb.scene.model.opt.timestep), last=self.last, log=list(self.log)[:12])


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
        system.reset()
        return jsonify(ok=True)

    @app.post("/api/world")
    def world():
        key = body("key", str, "")
        if key not in WORLDS:
            return jsonify(error="unknown scene"), 400
        system.load(key)
        return jsonify(ok=True)

    @app.post("/api/demo")
    def demo():
        system.play_demo()
        return jsonify(ok=True)

    @app.post("/api/live")
    def live():
        ok, message = system.live(body("mode", str, "off"))
        return jsonify(ok=ok, message=message)

    @app.post("/api/aim")
    def aim():
        x, y = float(body("x", (int, float), 0.3)), float(body("y", (int, float), 0.0))
        if system.live_mode == "mouse" and math.isfinite(x) and math.isfinite(y):
            system.aim(x, y)
        return jsonify(ok=True)

    @app.post("/api/grab")
    def grab():
        return jsonify(system.grab())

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
    system = System(world=WORLDS["theatre"])
    system.start()
    print(f"Simulation only, not a medical device.\nOpen http://127.0.0.1:{PORT}", flush=True)
    create_app(system).run("127.0.0.1", PORT, threaded=True)


if __name__ == "__main__":
    main()
