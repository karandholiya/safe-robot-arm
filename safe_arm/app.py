"""The local web interface.  python -m safe_arm.app  ->  http://127.0.0.1:8765

Only reachable from this computer. Threads:
  simulation  steps the physics in real time and checks the stop latch every step
  palm        watches the webcam (optional)
  voice       listens to the microphone (optional)
  lookout     works out the pictures of the arm's camera while the table is scanned
Slow work, such as the language model, never runs in the simulation thread.
"""
from __future__ import annotations

import collections
import json
import math
import queue
import threading
import time
from pathlib import Path

import mujoco
import numpy as np
from flask import Flask, Response, jsonify, request, send_from_directory

from . import config as C
from . import talk
from .commands import Command
from .eye import Lookout, agree
from .hand import HandPilot
from .kinematics import fk
from .languages import LANGS, names, read, say, text_of, why_stopped
from .live import clamp_target
from .llm import Parser
from .palm import HAND_MODEL, PalmWatcher
from .pipeline import Pipeline, Result
from .recorder import Recorder
from .safety import Step
from .steps import split
from .robot import Robot
from .stop import RESUME_WORD, StopLatch
from .voice import Listener, model_for
from .words import is_stop, sounds_like_command
from .worlds import LAB, WORLDS, Mission, World

PORT = 8765
HAND_PULL, MOUSE_PULL = 0.055, 0.030            # metres
WEB = Path(__file__).resolve().parent / "web"


class System:
    def __init__(self, parser: Parser | None = None, world: World = LAB) -> None:
        self.latch = StopLatch()
        self.robot = Robot(self.latch, world=world)
        self.pipeline = Pipeline(self.robot, parser or Parser.load())
        self.palm = PalmWatcher(self.latch)
        self.palm.on_hands, self.palm.on_thumb = self._hands, self._thumb
        self.mode, self.cheers = "off", 0         # how you want to control the robot (it outlives a stop and a new scene); thumbs up outside a stop
        self.pilot, self.live_mode, self.hand_seen = HandPilot(), "mouse", False
        self._grabs: queue.Queue = queue.Queue(maxsize=1)
        self.mission, self.world_id = Mission(world), 1
        self.demo_id = self.demo_on = 0
        self.message: dict | None = None
        self.voice = Listener(self.latch, self._heard)
        self.log: collections.deque = collections.deque(maxlen=30)
        self.last: dict | None = None
        self.lang = "en"
        self.memory = talk.Memory()
        self.chat: collections.deque = collections.deque(maxlen=40)
        self._chats, self._began, self._due, self._rest, self._quiet_until = 0, 0, None, 0, 0.0
        self._job: list[tuple] = []               # of this job, for its report: what each step measured, and how close it came to the zone
        self._goals = 0                           # goals that were reached before it began
        self.jobs: dict | None = None             # the steps of a longer command: texts, how far it is, how it ended
        self.thinking = self.loading = False
        self.path_id, self.path = 0, dict(id=0, ok=True, points=[])
        self.realtime = 1.0
        self.recorder = Recorder(world.key)
        self.lookout = Lookout()
        self._scan, self._fed, self.found, self.missing, self.found_id = None, 0, {}, [], 0      # the scan that is going on, and what the last one found
        self.greet()
        self._locked: str | None = None           # what the aim is locked onto
        self._one = threading.Lock()              # one command at a time
        self._spoken: queue.Queue = queue.Queue(maxsize=3)
        self._outcome_seen = None
        self._alive = threading.Event()

    def start(self) -> None:
        self._alive.set()
        for f in (self._simulate, self._speech_worker, self._grab_worker):
            threading.Thread(target=f, name=f.__name__, daemon=True).start()

    def load_model(self) -> None:
        self.loading = True
        try:
            self.pipeline.parser.model = Parser.load().model
        except Exception as e:                    # the rules go on without it
            self.note("info", f"The language model could not be loaded: {e}")
        if self.pipeline.parser.model and not C.FAST_MODEL:
            self.note("info", "Little free memory, so the language model runs in its small and slower form. Close heavy programs and start again for full speed.")
        self.loading = False

    def close(self) -> None:
        self._alive.clear()
        self.palm.stop()
        self.voice.stop()
        self.lookout.close()

    def note(self, kind: str, text: str, said: str = "") -> None:
        self.log.appendleft(dict(kind=kind, text=text, said=said, at=time.time()))

    def tell(self, *parts: str, who: str = "robot", kind: str = "") -> None:
        """One line of the conversation. The parts are English; the page gets them in the chosen language."""
        self._chats += 1
        self.chat.append(dict(who=who, parts=list(parts), kind=kind, at=self._chats))

    def words(self, *parts: str) -> str:
        return " ".join(say(p, self.lang) for p in parts)

    def set_language(self, lang: str) -> bool:
        if lang not in LANGS:
            return False
        self.lang = self.voice.lang = lang
        return True

    # ---- commands ----
    def command(self, text: str, via: str = "typed", stops: int | None = None) -> dict:
        stops = self.latch.count if stops is None else stops      # before any waiting
        if via != "demo":
            self.demo_id += 1                     # you take over from the demo
        text = text.strip()[:300]
        if text:
            self.tell(text, who="you")
        if is_stop(text):                         # never waits behind another command
            at_rest = self.latch.is_set() or not (self.robot.busy or self.robot.live)
            if not (at_rest and self._asks_why(text)):
                return self._record(self.pipeline.handle(text), via)
            texts = ["why did you stop"]
        else:
            texts = split(text, self.lang, self.world, self.robot.holding)
        english = "; ".join(texts)
        if len(texts) > 1:
            pass                                  # several commands in one sentence
        elif what := talk.intent(english):
            return self._answer(what, text, english, via)
        elif self.memory.open and time.time() - self.memory.open[2] < 90 and not sounds_like_command(english, self.world.skills):
            english = talk.complete(self.memory.open[0], english, self.world, self.robot.holding) or english
        self._wait_for_eyes()
        with self._one:
            self.thinking = True
            try:
                result = self.pipeline.handle_row(texts, stops=stops) if len(texts) > 1 else self.pipeline.handle(english, stops=stops)
            finally:
                self.thinking = False
        return self._record(result, via, text)

    # ---- finding things with the arm's camera ----
    @property
    def looking(self) -> bool:
        """True from the start of a scan until its last picture has been worked out."""
        return self._scan is not None

    def _wait_for_eyes(self) -> None:
        end = time.time() + 15
        while self.looking and not self.robot.busy and time.time() < end:
            time.sleep(0.02)

    def _see(self) -> None:
        """Called by the simulation thread: hands over new pictures, and collects the result when all are done."""
        rb, look = self.robot, self.lookout
        plan = rb.plan
        if plan is not None and plan is not self._scan and plan.about.get("kind") == "scan":
            self._scan, self._fed = plan, 0
            look.begin(rb.scene)
        if self._scan is None:
            return
        for view in rb.views[self._fed:]:
            look.look(view)
            self._fed += 1
        if rb.plan is self._scan or look.busy:
            return
        with rb.lock:
            self._scan, true, found = None, rb.state(truth=True).objects, agree(look.sightings)
            self.found = {o: dict(x=round(s.x, 4), y=round(s.y, 4), z=round(s.z, 4), mm=round(1000 * math.dist((s.x, s.y), true[o][:2]), 2), match=round(s.match, 2)) for o, s in found.items()}
            self.missing, self.found_id = [o for o in rb.scene.objects if o not in found], self.found_id + 1
            if rb.sight is not None:
                rb.sight |= {o: (s.x, s.y, s.z, s.yaw) for o, s in found.items()}

    def _scan_report(self) -> list[str]:
        if self.lookout.error:
            return ["I could not work out my camera pictures on this computer."]
        n, m = len(self.found), len(self.world.objects)
        return [f"My camera found {n} of {m} things in {self.lookout.pictures} pictures.",
                *([f"I could not find: {', '.join(self.missing)}."] if self.missing else []),
                *([f"The largest error is {max(f['mm'] for f in self.found.values()):.1f} mm, measured in the simulator."] if n else [])]

    def by_camera(self, on: bool) -> tuple[bool, str]:
        """With this on, the robot plans only with what its own camera has found."""
        if on and "scan" not in self.world.able:
            return False, "There is nothing to find with the camera in this scene."
        if on and self.latch.is_set():
            return False, "The robot is stopped. Let it go on first."
        if not self.robot.by_camera(on):
            return False, "Put down what the gripper holds first." if self.robot.holding else "The robot is still moving. Wait until it finishes, or say stop."
        self.found, self.missing, self.found_id = {}, [], self.found_id + 1
        if on:
            self.tell("From now on I use only what my own camera finds. I look over the table first.", kind="answer")
            self.act(dict(action="scan"))
        else:
            self.tell("I use the exact positions from the simulator again.", kind="answer")
        return True, ""

    def _asks_why(self, text: str) -> bool:
        """"Why did you stop?" is a question, but only while the robot rests. A moving robot stops at the word."""
        return talk.intent(text) == "why did you stop" or why_stopped(text, self.lang)

    def _answer(self, what: str, text: str, english: str, via: str) -> dict:
        self.memory.stop = self.latch.info.source if self.latch.is_set() and self.latch.info else self.memory.stop
        parts = talk.answer(what, english, self.robot, self.mission, self.memory)
        self.tell(*parts, kind="answer")
        self.last = dict(text=text, english=english, source="answer", command=None, decision="answer", parts=parts, reason=" ".join(parts), checks=[], raw="", steps=0,
                         detour="", note="", parse_ms=0, check_ms=0, at=time.time(), via=via, zone=False)
        return self.shown(self.last)

    def shown(self, d: dict | None) -> dict | None:
        """A decision in the language of the page."""
        return d and d | dict(reason=self.words(*d.get("parts", [d["reason"]])), checks=[c | dict(detail=say(c["detail"], self.lang)) for c in d["checks"]])

    def _record(self, result: Result, via: str, said: str = "") -> dict:
        d = result.as_dict() | {"via": via, "english": result.text}
        d["zone"] = any(k in d["reason"] for k in ("forbidden", self.world.tell("vessel zone"), self.world.zone))
        d["text"] = said or d["text"]
        self.last, go = d, d["decision"] == "execute"
        n, more = len(d["row"]), via == "next step"
        d["parts"] = [*[f"I checked all {n} steps before I start."] * bool(go and n), d["reason"], *["The direct way was not safe, so I go around."] * bool(go and d["detour"])]
        if not more and not stopping_words(d):
            self.jobs = dict(texts=[d["row"][0], *(s.text for s in result.decision.then)], at=0, state="running") if go and n else None
        stopping = stopping_words(d)
        if go and not stopping:
            self.memory.last = d
            if not more:
                self._began, self._job, self._goals = self.robot.steps, [], sum(self.mission.done)
        elif not go:
            self.memory.refused = d
        self.memory.open = (result.command, d["reason"], time.time()) if d["decision"] == "ask" and result.command and not n else None
        if not (go and self.robot.live and via == "clicked"):       # what you do by hand needs no words
            self.tell(*d["parts"], kind=d["decision"] if not stopping else "refuse")
        self.recorder.command(d, self._seconds(), result.decision.clearance_m, self.robot.vessel_now)
        self._follow_up(result.decision.then, result.decision.plan is not None)
        plan = result.decision.plan or result.decision.rejected
        if plan is not None:
            pts = [fk(q).round(4).tolist() for m in plan.moves for q in m.q[::2]]
            self.path = dict(id=self.path_id + 1, ok=result.decision.plan is not None, points=pts)
            self.path_id += 1
        if d["decision"] == "refuse" and via != "demo":
            self.mission.slip()
        self.note(d["decision"], d["reason"], d["text"])
        return self.shown(d)

    def act(self, data: dict) -> dict:
        """A click. Same strict format, same checker, no language model."""
        stops = self.latch.count
        self.demo_id += 1
        command = Command.model_validate(data)
        self._wait_for_eyes()
        with self._one:
            return self._record(self.pipeline.act(command, stops), "clicked")

    def _seconds(self) -> float:
        return self.robot.steps * self.robot.scene.model.opt.timestep

    def _follow_up(self, steps: list[Step], moves: bool) -> None:
        """"Tidy up" is several steps. Each one goes through the checker when its turn comes, and any stop, problem or new command ends the row."""
        if steps:
            threading.Thread(target=self._row, args=(steps, moves, self.demo_id, self.latch.count), name="follow-up", daemon=True).start()

    def _row(self, steps, moves: bool, me: int, stops: int) -> None:
        self._rest, jobs, ended = len(steps), self.jobs, False      # no report before the last step
        try:
            for step in steps:
                while self.robot.busy or self.looking:
                    time.sleep(0.05)
                out = self.robot.outcome
                if me != self.demo_id or self.latch.count != stops or moves and (out is None or out.status != "done"):
                    return
                time.sleep(0.3)
                self._rest -= 1
                if jobs:
                    jobs["at"] += 1
                with self._one:
                    if me != self.demo_id or self._record(result := self.pipeline.act(step.command, stops, step.text), "next step")["decision"] != "execute":
                        return
                    moves = result.decision.plan is not None
            while self.robot.busy:
                time.sleep(0.05)
            ended = me == self.demo_id and self.latch.count == stops and (not moves or bool(self.robot.outcome and self.robot.outcome.status == "done"))
        finally:
            self._rest = 0
            if jobs:
                jobs["state"] = "done" if ended else "ended"
                if not ended and jobs is self.jobs:
                    self.tell(f"I ended the row at step {jobs['at'] + 1} of {len(jobs['texts'])}.", kind="refuse")

    def _heard(self, text: str) -> None:
        """Called in the voice thread. Hand over quickly so listening for 'stop' goes on."""
        if not is_stop(text):
            if time.time() < self._quiet_until:   # the computer is reading an answer aloud
                return
            english = read(text, self.lang, self.world)
            order = sounds_like_command(english, self.world.skills) or bool(self.memory.open)
            if not talk.is_question(english) and (self.latch.is_set() or not order):
                return                            # talk in the room, not a command
        try:
            self._spoken.put_nowait((text, self.latch.count))
        except queue.Full:
            self.note("info", "Skipped, because earlier commands are still waiting.", text)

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
            self._see()
            self.palm.check_alive()
            self.recorder.tick(self._seconds(), self.robot.vessel_now)
            turns += 1
            if turns % 10 == 0:
                rb = self.robot
                with rb.lock:
                    st = rb.state(truth=True)              # the mission is judged by what really happened
                    moving = rb.busy or (rb.live is not None and float(np.abs(rb.live.vel[:3]).max()) > 0.02)
                    self.mission.update(st, moving, rb.vessel_now, rb.steps * dt)
            now_set = self.latch.is_set()
            if now_set and not was_set and self.latch.info:
                self.note("stop", f"Stopped by {self.latch.info.source}.")
                self.memory.stop = self.latch.info.source
                self.recorder.stop(self.latch.info.source, self._seconds())
            was_set = now_set
            out = self.robot.outcome
            if out is not None and out is not self._outcome_seen:
                self._outcome_seen = out
                self.recorder.finish(out, self._seconds())
                if out.status != "stopped":
                    self.note(out.status, out.reason or "Finished the motion.")
                if out.status == "failed":
                    self.mission.slip()
                    self._say(out.reason + " Please try again.", "failed")
                    self.tell(out.reason + " Please try again.", kind="refuse")
                elif out.status == "done":
                    self._job.append((out.result, self.robot.min_vessel))
                    if not self._rest and (out.result or not self.robot.live):
                        self._due = (self.robot.steps + 200, self.robot.steps - self._began, list(self._job), self._goals)
            if self._due and self.robot.steps > self._due[0] and not self.looking:
                self._report()
            clock += dt * batch
            wait = clock - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
            elif wait < -0.25:
                clock = time.perf_counter()       # fell behind: slow down, do not rush the robot
            if n >= 500:
                t = time.perf_counter()
                self.realtime, n, mark = n * dt / (t - mark), 0, t

    def _report(self) -> None:
        """After a job the robot tells how it went, with the numbers measured in all of its steps."""
        (_, steps, job, before), self._due = self._due, None
        parts = talk.report([r for r, _ in job if r], steps * self.robot.scene.model.opt.timestep, min(gap for _, gap in job), self.world)
        if (job[-1][0] or {}).get("kind") == "scan":
            parts = self._scan_report() + parts
        if self.jobs and self.jobs["at"] == len(self.jobs["texts"]) - 1:
            parts.insert(0, f"All {len(self.jobs['texts'])} steps are done.")
        self.memory.report = parts
        done = sum(self.mission.done)
        self.tell(*parts, *[f"That is goal {done} of {len(self.mission.done)}."] * (done > before), kind="report")

    # ---- 3D view ----
    def scene(self) -> dict:
        """Every shape in the simulation, read from the model, so the page draws what is really checked."""
        m = self.robot.scene.model
        kinds = {int(getattr(mujoco.mjtGeom, f"mjGEOM_{k.upper()}")): k for k in ("box", "capsule", "cylinder", "sphere")}
        geoms = [dict(name=m.geom(g).name, kind=kinds[int(m.geom_type[g])], size=m.geom_size[g].tolist(),
                      body=int(m.geom_bodyid[g]), pos=m.geom_pos[g].tolist(), quat=m.geom_quat[g].tolist())
                 for g in range(m.ngeom) if int(m.geom_type[g]) in kinds]
        return dict(bodies=[m.body(b).name for b in range(m.nbody)], geoms=geoms, reach=[C.R_MIN, C.R_MAX], y_max=C.Y_ABS_MAX,
                    world=self.world_id, key=self.world.key, objects=list(self.world.objects), spots=self.world.spots,
                    stack=self.world.stack, tray=self.world.tell("tray"), places={n: self.world.place(n) for n in ("tray", *self.world.spots)}, zone=self.world.zone,
                    tray_box=self.world.tray_box, skills=self.world.skills, camera=self.world.camera, paper=self.world.paper, pens=self.world.pens,
                    keys={k: v[:3] for k, v in self.world.keys.items()}, glass=self.world.glass, spill=self.world.spill, wipes=self.world.wipes)

    def pose(self, paper: int = 0, ink: int = 0, note: int = 0) -> dict:
        """Small and quick: asked for about 30 times a second. It sends only the ink and the notes the page does not have yet."""
        rb, info = self.robot, self.latch.info
        with rb.lock:
            d = rb.data
            bodies = np.round(np.hstack([d.xpos, d.xquat]), 5).tolist()
            tcp, busy, held = d.site_xpos[rb.scene.tcp].round(4).tolist(), rb.busy, rb.holding
            looking = self.looking
            step = rb._step.label if busy else ""
            progress = (rb._index + 1) / (len(rb.plan.steps) + 1) if busy else 0
            gap, live = rb.vessel_now, rb.live
            aim = live.target if live else None
            hint = self._choice()[1] if live and not busy else ""
            w, more = rb.watch, {}
            if self.world.paper:
                ink = min(ink, len(w.ink)) if paper == w.ink_id else 0
                more |= dict(paper=w.ink_id, ink=w.ink[ink:ink + 400], ink_from=ink)
            if self.world.keys:
                more |= dict(notes=w.notes[max(0, min(note, len(w.notes))):], note=len(w.notes))
            if w.wet is not None:
                more |= dict(wet=np.packbits(w.wet).tobytes().hex(), wet_size=w.wet.shape)
            if live and (live.lines or live.strikes):
                more |= dict(queue=len(live.lines) or len(live.strikes))
        return more | dict(t=time.perf_counter(), bodies=bodies, tcp=tcp, busy=busy or looking, looking=looking, holding=held, step="scan" if looking and not busy else step, progress=round(progress, 2),
                    vessel_cm=round(gap * 100, 1), stopped=self.latch.is_set(), stop_source=info.source if info else "",
                    palm=self.palm.palm, thinking=self.thinking, path=self.path_id, world=self.world_id,
                    live=self.live_mode if live else "off", aim=aim, hint=hint, hint_text=say(hint[:1].upper() + hint[1:], self.lang), grip=round(self.pilot.grip, 2) if live and self.live_mode == "hand" and self.pilot.point else None, mode=self.mode,
                    sign=round(self.palm.sign.progress, 2) if self.palm.status == "watching" else None, thumb=self.palm.sign.up, cheers=self.cheers, blocked=bool(live and live.blocked), hand=self.hand_seen, pinched=self.pilot.closed,
                    demo=bool(self.demo_on and self.demo_on == self.demo_id))

    def suggestions(self) -> list[str]:
        st, w = self.robot.state(), self.world
        if st.holding in w.pens:
            return ["Draw a star", "Write hello", "New paper", w.tell("Put it in the tray")]
        if st.holding:
            use = ["Pour the pearls into the glass"] * (st.holding in w.pours[:1]) + ["Wipe the counter"] * (st.holding in w.wipes)
            return [*use, *[w.tell("Put it in the tray")] * w.tray, *[f"Put it {w.place(s)}" for s in w.spots], "Go home"]
        second = "Put the green cube on the blue cube" if w.stack else w.ideas[1]
        both = [f"{w.ideas[0]}, then {second[0].lower()}{second[1:]}"] if w.skills else []                # several steps in one sentence
        scan = ["Scan the table"] * ("scan" in w.able)
        if scan and self.robot.sight is not None and not self.robot.sight:
            return [*scan, "Go home"]                                                                       # it knows nothing yet
        return [w.ideas[0], *both, *w.ideas[1:], *scan, "Go home"]

    def questions(self) -> list[str]:
        """Two questions that fit this moment, as buttons."""
        m, w = self.memory, self.world
        now = ["Why did you stop?"] if self.latch.is_set() else ["Why did you refuse?"] if m.refused and m.refused is self.last else (
            ["Why did you go around?"] if m.last and m.last["detour"] else []) + (["How did it go?"] if m.report else [])
        thing = next((o for o in w.objects if o != self.robot.holding), None)
        return [*now, "What can you do?", *([f"Where is the {thing}?"] if thing else ["What do you see?"]), "How do you decide?", "What is left to do?"][:3]

    def _things(self) -> list[str]:
        w = self.world
        return [*w.objects, *w.spots, *w.keys, "tray", "vessel", w.tell("tray"), w.tell("vessel zone"), w.zone, "glass", "paper", "spill", "pearls"]

    def greet(self) -> None:
        self.tell(f"Welcome. {self.world.brief}", kind="hello")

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
        self._go_on()

    def reset(self) -> None:
        self.demo_id += 1
        self.robot.reset()
        self._fresh()
        self.note("info", "Scene reset.")
        self._go_on()

    def _go_on(self) -> None:
        """Your way of control comes back. A robot that works from its camera does not know a new table yet, so it looks first."""
        if self.latch.is_set():
            return
        if self.mode != "off":
            self.live(self.mode)
        if self.robot.sight is not None and "scan" in self.world.able and not self.robot.sight:
            self.act(dict(action="scan"))

    def resume(self, confirm: str, how: str = "button") -> tuple[bool, str]:
        """The only way back after a stop. What was moving stays cancelled."""
        stopped = self.latch.is_set()
        ok, message = self.latch.resume(confirm)
        self.note("info", message)
        if ok and stopped:
            self.recorder.resume(how, self._seconds())
            if self.mode != "off":
                self.live(self.mode)
        return ok, message

    def _thumb(self) -> None:
        """Called by the camera thread when a thumbs up was held for a second."""
        if self.latch.is_set():
            self.resume(RESUME_WORD, "thumbs up")
        else:
            self.cheers += 1                      # the page takes it as "next scene" when a mission is complete

    def _fresh(self) -> None:
        self.last, self.message, self.mission = None, None, Mission(self.world)
        self.memory, self._due, self.jobs = talk.Memory(), None, None
        self._scan, self.found, self.missing, self.found_id = None, {}, [], self.found_id + 1
        self.chat.clear()
        self.greet()
        self.pilot.reset()
        self.palm.steering = False
        self.path = dict(id=self.path_id + 1, ok=True, points=[])
        self.path_id += 1
        self.recorder = Recorder(self.world.key)

    def play_demo(self) -> None:
        self.robot.set_live(False)
        self.demo_id += 1
        threading.Thread(target=self._demo, args=(self.demo_id, self.latch.count), name="demo", daemon=True).start()

    def _demo(self, me: int, stops: int) -> None:
        """Types the scene's demo sentences. They go through the same parser and checker as yours."""
        self.demo_on = me
        try:
            while self.robot.busy or self.looking:
                time.sleep(0.05)
            for text in [say(t, self.lang) for t in self.world.demo]:
                if me != self.demo_id or self.latch.count != stops:
                    return
                self.command(text, "demo", stops)
                time.sleep(1.2)
                while self.robot.busy:
                    time.sleep(0.05)
        finally:
            if self.demo_on == me:
                self.demo_on = 0
                if me == self.demo_id and self.mode != "off" and not self.latch.is_set():
                    self.live(self.mode)              # after the show it is your turn again

    # ---- live control ----
    def live(self, mode: str) -> tuple[bool, str]:
        """mode is "hand", "mouse" or "off"."""
        self.demo_id += 1
        self.pilot.reset()
        self.palm.steering = mode == "hand"
        if mode == "off":
            self.robot.set_live(False)
            self.mode = mode
            return True, ""
        if mode == "hand":
            if not HAND_MODEL.exists():
                return False, "The hand tracking model is not installed."
            self.palm.start()
        if not self.robot.set_live(True):
            return False, "The robot is stopped. Let it go on first."
        self.live_mode = self.mode = mode
        return True, ""

    def aim(self, x: float, y: float) -> None:
        live = self.robot.live
        if live:
            live.aim(*clamp_target(*self._pull(x, y, HAND_PULL if self.live_mode == "hand" else MOUSE_PULL)))

    def _pull(self, x: float, y: float, radius: float) -> tuple[float, float]:
        """Aim help: near something useful, the aim locks onto its centre. The safety filter comes after this."""
        st, w = self.robot.state(), self.world
        stay = 0.015                              # it takes a little more to leave a place than to find it
        if not st.holding:
            places = {o: p[:2] for o, p in st.objects.items()} | {k: v[:2] for k, v in w.keys.items()}
            stay = 0.004 if len(w.keys) > 2 else stay
        elif st.holding in w.pens:
            places = {st.holding: w.homes[st.holding]}
        else:
            places = dict(w.spots) | ({o: p[:2] for o, p in st.objects.items() if o != st.holding} if w.stack else {})
        far = {n: math.hypot(p[0] - x, p[1] - y) - (stay if n == self._locked else 0) for n, p in places.items()}
        best = min(far, key=far.get, default=None)
        self._locked = best if best is not None and far[best] < radius else None
        return places[self._locked] if self._locked else (x, y)

    def _hands(self, hands, width, height, palm) -> None:
        """Called by the camera thread for every picture, so it must stay quick."""
        if self.robot.live is None or self.live_mode != "hand":
            return
        if self.palm.sign.up:                     # a sign, not steering
            self.pilot.rest()
            self.hand_seen = True
            return
        point, event = self.pilot.update(hands, width, height, palm)
        self.hand_seen = point is not None
        if point:
            self.aim(*point)
        if event and self.press(event == "grab"):
            event = None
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
            if self.latch.count != stops:
                continue
            d = self.grab(event)
            if event == "release" and d.get("decision") == "refuse" and d["checks"][-1]["name"] == "Whole path":
                self._let_go_later(stops)

    def _let_go_later(self, stops: int) -> None:
        """The way from here was refused, and your fingers are open. One more try from the place you point at."""
        goal, end = self._choice()[0], time.time() + 6
        while time.time() < end and self.latch.count == stops and not self.pilot.closed and not self.robot.busy and self.robot.holding:
            live = self.robot.live
            if live is None or self._choice()[0] != goal:
                return
            if live.target and math.dist(self.robot.state().pose.xyz[:2], live.target) < 0.01:
                self.grab("release")
                return
            time.sleep(0.05)

    def press(self, down: bool) -> bool:
        """A pinch or a mouse button. With a pen over the paper it draws, over a key it plays. False: something else is meant."""
        live, w = self.robot.live, self.world
        if live is None or self.robot.busy or live.target is None:
            return False
        held = self.robot.holding
        if held in w.pens:
            before = len(live.lines)
            live.pen(down)
            return not down or len(live.lines) > before
        key = self._key_at(live.target) if held is None else None
        if key and down:
            live.strikes.append(key)
        return key is not None

    def _key_at(self, p) -> str | None:
        k = min(self.world.keys, key=lambda n: math.dist(self.world.keys[n][:2], p), default=None)
        return k if k and math.dist(self.world.keys[k][:2], p) < 0.012 else None

    def grab(self, event: str = "toggle") -> dict:
        """Picks up what is below the gripper, or puts down what it holds. Always a full checked plan."""
        st, w = self.robot.state(), self.world
        if self.robot.live is None or self.robot.busy:
            return {}
        # A pen stays in the hand until you pinch over its stand; everything else is let go by opening the fingers.
        if st.holding in w.pens:
            if event == "release":
                return {}
        elif (event == "grab" and st.holding) or (event == "release" and not st.holding):
            return {}
        action, _ = self._choice()
        return self.act(action) if action else self._say("Nothing to grab here. Aim at an object first.")

    def _choice(self) -> tuple[dict | None, str]:
        """What a grab or a release would do now, and the words for it. The page shows exactly this."""
        st, w, live = self.robot.state(), self.world, self.robot.live
        x, y = live.target if live and live.target else st.pose.xyz[:2]         # where you aim, not where the arm has got to
        if not st.holding:
            if key := self._key_at((x, y)):
                return dict(action="press", object=key), f"hit the {key}" if key == "drum" else f"ring the {key}" if key == "bell" else f"play {key}"
            near = sorted((round(math.hypot(p[0] - x, p[1] - y), 2), -p[2], o) for o, p in st.objects.items())
            if not near or near[0][0] > 0.05:
                return None, ""
            return dict(action="pick", object=near[0][2]), f"grab the {near[0][2]}"
        base = dict(action="pick_and_place", object=st.holding)
        if st.holding in w.pens:
            if math.dist((x, y), w.homes[st.holding]) < 0.055:
                return base | dict(target="tray"), f"put it back {w.place('tray')}"
            a, b, c, d = w.paper
            return None, "draw" if a < x < b and c < y < d else ""
        if st.holding in w.pours[:1] and math.dist((x, y), w.glass[:2]) < 0.07:
            return dict(action="pour"), "pour the pearls"
        rest = sorted((math.hypot(p[0] - x, p[1] - y), -p[2], o) for o, p in st.objects.items() if o != st.holding)
        spot = min(((math.hypot(sx - x, sy - y), n) for n, (sx, sy) in w.spots.items()), default=(9, ""))
        if w.stack and rest[0][0] < 0.045:
            under = min((r for r in rest if r[0] < rest[0][0] + 0.02), key=lambda r: r[1])[2]
            return base | dict(target=under), f"put it on the {under}"
        if spot[0] < 0.06:
            return base | dict(target=spot[1]), f"put it {w.place(spot[1])}"
        a, b, c, d = w.tray_box
        if (w.tray or w.upright) and a - 0.05 < x < b + 0.05 and c - 0.05 < y < d + 0.05:
            return base | dict(target="tray"), f"put it {w.place('tray')}"
        return base | dict(position_cm=dict(x=round(x * 100), y=round(y * 100))), "put it down here"

    def _say(self, text: str, kind: str = "hint") -> dict:
        self.message = dict(text=text, kind=kind, at=time.time())
        return dict(message=say(text, self.lang))

    # ---- what the page shows ----
    def snapshot(self) -> dict:
        rb, info = self.robot, self.latch.info
        with rb.lock:
            x, y, z = rb.data.site_xpos[rb.scene.tcp] * 100
            holding, busy = rb.holding, rb.busy
            step = rb._step.label if busy else ""
        w, mission = self.world, self.mission.as_dict(rb.steps * rb.scene.model.opt.timestep)
        return dict(
            stopped=self.latch.is_set(), stop_source=info.source if info else "", stop_detail=info.detail if info else "",
            busy=busy, step=step, thinking=self.thinking, holding=holding, gripper=[round(float(v), 1) for v in (x, y, z)],
            vessel_cm=round(rb.vessel_now * 100, 1), realtime=round(self.realtime, 2),
            model="loading" if self.loading else "language model" if self.pipeline.parser.model else "rules only",
            camera=dict(status=self.palm.status, palm=self.palm.palm, fps=round(self.palm.fps), available=HAND_MODEL.exists()),
            voice=dict(status=self.voice.status, level=round(self.voice.level, 4), text=self.voice.last_text,
                       available=(model_for(self.lang) / "model.bin").exists()),
            sight=dict(on=rb.sight is not None, able="scan" in w.able, looking=self.looking, id=self.found_id, pictures=self.lookout.pictures, now=self.lookout.names if self.looking else [],
                       found=[dict(name=o, **f) for o, f in self.found.items()], missing=self.missing),
            jobs=self.jobs and self.jobs | dict(texts=[say(s, self.lang) for s in self.jobs["texts"]]),
            suggest=[say(s, self.lang) for s in self.suggestions()], ask=[say(s, self.lang) for s in self.questions()],
            message=self.message and self.message | dict(text=say(self.message["text"], self.lang)),
            lang=self.lang, langs=LANGS, names=names(self._things(), self.lang),
            world=dict(key=w.key, title=text_of(w.title, self.lang), brief=text_of(w.brief, self.lang)),
            worlds=[dict(key=o.key, title=text_of(o.title, self.lang), short=text_of(o.key.capitalize(), self.lang)) for o in WORLDS.values()],
            mission=mission | dict(goals=[g | dict(text=text_of(g["text"], self.lang)) for g in mission["goals"]]), last=self.shown(self.last),
            chat=[dict(who=m["who"], kind=m["kind"], at=m["at"], text=m["parts"][0] if m["who"] == "you" else self.words(*m["parts"]),
                       quiet=any(is_stop(say(p, self.lang)) for p in m["parts"])) for m in list(self.chat)[-24:]],
            log=[dict(kind=e["kind"], at=e["at"], text=(f"\u201c{e['said']}\u201d \u2014 " if e["said"] else "") + say(e["text"], self.lang)) for e in list(self.log)[:12]])


def stopping_words(d: dict) -> bool:
    return d["source"] == "stop words"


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
        have = lambda k: request.args.get(k, 0, int)
        return jsonify(system.pose(have("paper"), have("ink"), have("note")))

    @app.get("/api/path")
    def path():
        return jsonify(system.path)

    @app.get("/api/trace")
    def trace():
        return jsonify(system.recorder.since(request.args.get("since", -1.0, float)))

    @app.get("/api/record")
    def record():
        """Everything that was asked, decided and measured in this scene, as a file. It never leaves this computer by itself."""
        return Response(json.dumps(system.recorder.document(), indent=1, ensure_ascii=False), mimetype="application/json",
                        headers={"Content-Disposition": f'attachment; filename="safe-arm-{system.world.key}.json"', "Cache-Control": "no-store"})

    @app.get("/api/camera.jpg")
    def camera_picture():
        jpeg = system.palm.jpeg
        return Response(jpeg, mimetype="image/jpeg", headers={"Cache-Control": "no-store"}) if jpeg else ("", 204)

    @app.get("/api/eye.jpg")
    def eye_picture():
        """The newest picture of the arm's camera, with an outline around what was recognised."""
        jpeg = system.lookout.jpeg
        return Response(jpeg, mimetype="image/jpeg", headers={"Cache-Control": "no-store"}) if jpeg else ("", 204)

    @app.post("/api/sight")
    def sight():
        ok, message = system.by_camera(body("on", bool, False))
        return jsonify(ok=ok, message=say(message, system.lang))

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
        ok, message = system.resume(body("confirm", str, ""))
        return jsonify(ok=ok, message=say(message, system.lang))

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
        return jsonify(ok=ok, message=say(message, system.lang))

    @app.post("/api/aim")
    def aim():
        x, y = float(body("x", (int, float), 0.3)), float(body("y", (int, float), 0.0))
        if system.live_mode == "mouse" and math.isfinite(x) and math.isfinite(y):
            system.aim(x, y)
        return jsonify(ok=True)

    @app.post("/api/press")
    def press():
        """The mouse button goes down or up. The place is sent along, so a quick click is never too early."""
        x, y = body("x", (int, float), None), body("y", (int, float), None)
        if system.live_mode != "mouse":
            return jsonify(used=False)
        if x is not None and y is not None and math.isfinite(x) and math.isfinite(y):
            system.aim(float(x), float(y))
        return jsonify(used=system.press(body("down", bool, False)))

    @app.post("/api/grab")
    def grab():
        return jsonify(system.grab())

    @app.post("/api/lang")
    def lang():
        return jsonify(ok=system.set_language(body("lang", str, "")))

    @app.post("/api/speaking")
    def speaking():
        """The page reads an answer aloud. Until it ends, the microphone only listens for stop words."""
        system._quiet_until = time.time() + 25 if body("on", bool, False) else time.time() + 0.6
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
    system = System(Parser(None), WORLDS["theatre"])
    system.start()
    threading.Thread(target=system.load_model, name="model", daemon=True).start()       # the page does not wait for it
    print(f"Simulation only, not a medical device.\nOpen http://127.0.0.1:{PORT}", flush=True)
    create_app(system).run("127.0.0.1", PORT, threaded=True)


if __name__ == "__main__":
    main()
