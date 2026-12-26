"""The program behind the page: takes commands, runs them step by step and tells how it went.

Threads:
  simulation  steps the physics in real time and checks the stop latch every step
  palm        watches the webcam (optional)
  voice       listens to the microphone (optional)
  lookout     works out the pictures of the arm's camera while the table is scanned
Slow work, such as the language model, never runs in the simulation thread.
"""

from __future__ import annotations

import collections
import math
import queue
import threading
import time

import numpy as np

from . import config as C
from . import talk
from .commands import Command
from .eye import Lookout, agree
from .hand import HandPilot
from .kinematics import fk
from .languages import LANGS, read, say, why_stopped
from .llm import Parser
from .page import PageData
from .palm import PalmWatcher
from .pipeline import Pipeline, Result
from .recorder import Recorder
from .robot import Robot
from .safety import Step
from .steering import Steering
from .steps import split
from .stop import RESUME_WORD, StopLatch
from .voice import Listener, model_for
from .words import is_stop, sounds_like_command
from .worlds import LAB, WORLDS, Mission, World


class System(Steering, PageData):
    def __init__(self, parser: Parser | None = None, world: World = LAB) -> None:
        self.latch = StopLatch()
        self.robot = Robot(self.latch, world=world)
        self.pipeline = Pipeline(self.robot, parser or Parser.load())
        self.palm = PalmWatcher(self.latch)
        self.palm.on_hands, self.palm.on_thumb = self._hands, self._thumb
        # How you want to control the robot (it outlives a stop and a new scene); thumbs up
        # outside a stop
        self.mode, self.cheers = "off", 0
        self.pilot, self.live_mode, self.hand_seen = HandPilot(), "mouse", False
        self._grabs: queue.Queue = queue.Queue(maxsize=1)
        self.mission, self.world_id = Mission(world), 1
        self.demo_id = self.demo_on = 0
        self.message: dict | None = None
        self.voice = Listener(self.latch, self._heard)
        self.voice.on_fault = self._deaf
        self.log: collections.deque = collections.deque(maxlen=30)
        self.last: dict | None = None
        self.lang = "en"
        self.memory = talk.Memory()
        self.chat: collections.deque = collections.deque(maxlen=40)
        self._chats, self._began, self._due, self._rest, self._quiet_until = 0, 0, None, 0, 0.0
        # Of this job, for its report: what each step measured, and how close it came to the zone
        self._job: list[tuple] = []
        self._goals = 0  # goals that were reached before it began
        # The steps of a longer command: texts, how far it is, how it ended
        self.jobs: dict | None = None
        self.thinking = self.loading = False
        self.path_id, self.path = 0, dict(id=0, ok=True, points=[])
        self.realtime = 1.0
        self.recorder = Recorder(world.key)
        self.lookout = Lookout()
        # The scan that is going on, and what the last one found
        self._scan, self._fed, self.found, self.missing, self.found_id = None, 0, {}, [], 0
        self.greet()
        self._locked: str | None = None  # what the aim is locked onto
        self._one = threading.Lock()  # one command at a time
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
        except Exception as e:  # the rules go on without it
            self.note("info", f"The language model could not be loaded: {e}")
        if self.pipeline.parser.model and not C.FAST_MODEL:
            self.note(
                "info",
                "Little free memory, so the language model runs in its small and slower form. Close heavy programs and start again for full speed.",
            )
        self.loading = False

    def close(self) -> None:
        self._alive.clear()
        self.palm.stop()
        self.voice.stop()
        self.lookout.close()

    # ---- what the robot says ----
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

    def greet(self) -> None:
        self.tell(f"Welcome. {self.world.brief}", kind="hello")

    def _say(self, text: str, kind: str = "hint") -> dict:
        self.message = dict(text=text, kind=kind, at=time.time())
        return dict(message=say(text, self.lang))

    # ---- commands ----
    def command(self, text: str, via: str = "typed", stops: int | None = None) -> dict:
        stops = self.latch.count if stops is None else stops  # before any waiting
        if via != "demo":
            self.demo_id += 1  # you take over from the demo
        text = text.strip()[:300]
        if text:
            self.tell(text, who="you")
        if is_stop(text):  # never waits behind another command
            at_rest = self.latch.is_set() or not (self.robot.busy or self.robot.live)
            if not (at_rest and self._asks_why(text)):
                return self._record(self.pipeline.handle(text), via)
            texts = ["why did you stop"]
        else:
            texts = split(text, self.lang, self.world, self.robot.holding)
        english = "; ".join(texts)
        if len(texts) > 1:
            pass  # several commands in one sentence
        elif what := talk.intent(english):
            return self._answer(what, text, english, via)
        elif (
            self.memory.open
            and time.time() - self.memory.open[2] < 90
            and not sounds_like_command(english, self.world.skills)
        ):
            english = (
                talk.complete(self.memory.open[0], english, self.world, self.robot.holding)
                or english
            )
        self._wait_for_eyes()
        with self._one:
            self.thinking = True
            try:
                result = (
                    self.pipeline.handle_row(texts, stops=stops)
                    if len(texts) > 1
                    else self.pipeline.handle(english, stops=stops)
                )
            finally:
                self.thinking = False
        return self._record(result, via, text)

    def act(self, data: dict) -> dict:
        """A click. Same strict format, same checker, no language model."""
        stops = self.latch.count
        self.demo_id += 1
        command = Command.model_validate(data)
        self._wait_for_eyes()
        with self._one:
            return self._record(self.pipeline.act(command, stops), "clicked")

    def _asks_why(self, text: str) -> bool:
        """ "Why did you stop?" is a question, but only while the robot rests. A moving robot stops at the word."""
        return talk.intent(text) == "why did you stop" or why_stopped(text, self.lang)

    def _answer(self, what: str, text: str, english: str, via: str) -> dict:
        self.memory.stop = (
            self.latch.info.source if self.latch.is_set() and self.latch.info else self.memory.stop
        )
        parts = talk.answer(what, english, self.robot, self.mission, self.memory)
        self.tell(*parts, kind="answer")
        self.last = dict(
            text=text,
            english=english,
            source="answer",
            command=None,
            decision="answer",
            parts=parts,
            reason=" ".join(parts),
            checks=[],
            raw="",
            steps=0,
            detour="",
            note="",
            parse_ms=0,
            check_ms=0,
            at=time.time(),
            via=via,
            zone=False,
        )
        return self.shown(self.last)

    def shown(self, d: dict | None) -> dict | None:
        """A decision in the language of the page."""
        return d and d | dict(
            reason=self.words(*d.get("parts", [d["reason"]])),
            checks=[c | dict(detail=say(c["detail"], self.lang)) for c in d["checks"]],
        )

    def _record(self, result: Result, via: str, said: str = "") -> dict:
        d = result.as_dict() | {"via": via, "english": result.text}
        d["zone"] = any(
            k in d["reason"] for k in ("forbidden", self.world.tell("vessel zone"), self.world.zone)
        )
        d["text"] = said or d["text"]
        self.last, go = d, d["decision"] == "execute"
        n, more = len(d["row"]), via == "next step"
        d["parts"] = [
            *[f"I checked all {n} steps before I start."] * bool(go and n),
            d["reason"],
            *["The direct way was not safe, so I go around."] * bool(go and d["detour"]),
        ]
        if not more and not stopping_words(d):
            self.jobs = (
                dict(
                    texts=[d["row"][0], *(s.text for s in result.decision.then)],
                    at=0,
                    state="running",
                )
                if go and n
                else None
            )
        stopping = stopping_words(d)
        if go and not stopping:
            self.memory.last = d
            if not more:
                self._began, self._job, self._goals = self.robot.steps, [], sum(self.mission.done)
        elif not go:
            self.memory.refused = d
        self.memory.open = (
            (result.command, d["reason"], time.time())
            if d["decision"] == "ask" and result.command and not n
            else None
        )
        # What you do by hand needs no words
        if not (go and self.robot.live and via == "clicked"):
            self.tell(*d["parts"], kind=d["decision"] if not stopping else "refuse")
        self.recorder.command(
            d, self._seconds(), result.decision.clearance_m, self.robot.vessel_now
        )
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

    def _seconds(self) -> float:
        return self.robot.steps * self.robot.scene.model.opt.timestep

    # ---- several steps in one command ----
    def _follow_up(self, steps: list[Step], moves: bool) -> None:
        """ "Tidy up" is several steps. Each one goes through the checker when its turn comes, and any stop, problem or new command ends the row."""
        if steps:
            threading.Thread(
                target=self._row,
                args=(steps, moves, self.demo_id, self.latch.count),
                name="follow-up",
                daemon=True,
            ).start()

    def _row(self, steps, moves: bool, me: int, stops: int) -> None:
        self._rest, jobs, ended = len(steps), self.jobs, False  # no report before the last step
        try:
            for step in steps:
                while self.robot.busy or self.looking:
                    time.sleep(0.05)
                out = self.robot.outcome
                if (
                    me != self.demo_id
                    or self.latch.count != stops
                    or moves
                    and (out is None or out.status != "done")
                ):
                    return
                time.sleep(0.3)
                self._rest -= 1
                if jobs:
                    jobs["at"] += 1
                with self._one:
                    if (
                        me != self.demo_id
                        or self._record(
                            result := self.pipeline.act(step.command, stops, step.text), "next step"
                        )["decision"]
                        != "execute"
                    ):
                        return
                    moves = result.decision.plan is not None
            while self.robot.busy:
                time.sleep(0.05)
            ended = (
                me == self.demo_id
                and self.latch.count == stops
                and (not moves or bool(self.robot.outcome and self.robot.outcome.status == "done"))
            )
        finally:
            self._rest = 0
            if jobs:
                jobs["state"] = "done" if ended else "ended"
                if not ended and jobs is self.jobs:
                    self.tell(
                        f"I ended the row at step {jobs['at'] + 1} of {len(jobs['texts'])}.",
                        kind="refuse",
                    )

    def _report(self) -> None:
        """After a job the robot tells how it went, with the numbers measured in all of its steps."""
        (_, steps, job, before), self._due = self._due, None
        parts = talk.report(
            [r for r, _ in job if r],
            steps * self.robot.scene.model.opt.timestep,
            min(gap for _, gap in job),
            self.world,
        )
        if (job[-1][0] or {}).get("kind") == "scan":
            parts = self._scan_report() + parts
        if self.jobs and self.jobs["at"] == len(self.jobs["texts"]) - 1:
            parts.insert(0, f"All {len(self.jobs['texts'])} steps are done.")
        self.memory.report = parts
        done = sum(self.mission.done)
        self.tell(
            *parts,
            *[f"That is goal {done} of {len(self.mission.done)}."] * (done > before),
            kind="report",
        )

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
        for view in rb.views[self._fed :]:
            look.look(view)
            self._fed += 1
        if rb.plan is self._scan or look.busy:
            return
        with rb.lock:
            self._scan, true, found = None, rb.state(truth=True).objects, agree(look.sightings)
            self.found = {
                o: dict(
                    x=round(s.x, 4),
                    y=round(s.y, 4),
                    z=round(s.z, 4),
                    mm=round(1000 * math.dist((s.x, s.y), true[o][:2]), 2),
                    match=round(s.match, 2),
                )
                for o, s in found.items()
            }
            self.missing, self.found_id = [
                o for o in rb.scene.objects if o not in found
            ], self.found_id + 1
            if rb.sight is not None:
                rb.sight |= {o: (s.x, s.y, s.z, s.yaw) for o, s in found.items()}

    def _scan_report(self) -> list[str]:
        if self.lookout.error:
            return ["I could not work out my camera pictures on this computer."]
        n, m = len(self.found), len(self.world.objects)
        return [
            f"My camera found {n} of {m} things in {self.lookout.pictures} pictures.",
            *([f"I could not find: {', '.join(self.missing)}."] if self.missing else []),
            *(
                [
                    f"The largest error is {max(f['mm'] for f in self.found.values()):.1f} mm, measured in the simulator."
                ]
                if n
                else []
            ),
        ]

    def by_camera(self, on: bool) -> tuple[bool, str]:
        """With this on, the robot plans only with what its own camera has found."""
        if on and "scan" not in self.world.able:
            return False, "There is nothing to find with the camera in this scene."
        if on and self.latch.is_set():
            return False, "The robot is stopped. Let it go on first."
        if not self.robot.by_camera(on):
            return False, (
                "Put down what the gripper holds first."
                if self.robot.holding
                else "The robot is still moving. Wait until it finishes, or say stop."
            )
        self.found, self.missing, self.found_id = {}, [], self.found_id + 1
        if on:
            self.tell(
                "From now on I use only what my own camera finds. I look over the table first.",
                kind="answer",
            )
            self.act(dict(action="scan"))
        else:
            self.tell("I use the exact positions from the simulator again.", kind="answer")
        return True, ""

    # ---- threads ----
    def _heard(self, text: str) -> None:
        """Called in the voice thread. Hand over quickly so listening for 'stop' goes on."""
        if not is_stop(text):
            if time.time() < self._quiet_until:  # the computer is reading an answer aloud
                return
            english = read(text, self.lang, self.world)
            order = sounds_like_command(english, self.world.skills) or bool(self.memory.open)
            if not talk.is_question(english) and (self.latch.is_set() or not order):
                return  # talk in the room, not a command
        try:
            self._spoken.put_nowait((text, self.latch.count))
        except queue.Full:
            self.note("info", "Skipped, because earlier commands are still waiting.", text)

    def _deaf(self) -> None:
        """A spoken stop does not work any more. Nobody should find that out in the moment they need it."""
        self.tell(
            (
                "The microphone does not work."
                if (model_for(self.lang) / "model.bin").exists()
                else "The speech model for this language is not installed."
            ),
            "I cannot hear you say stop. Use the Stop button or Esc.",
            kind="refuse",
        )

    def _speech_worker(self) -> None:
        while self._alive.is_set():
            try:
                text, stops = self._spoken.get(timeout=0.3)
            except queue.Empty:
                continue
            self.command(text, "spoken", stops)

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
                    # The mission is judged by what really happened
                    st = rb.state(truth=True)
                    moving = rb.busy or (
                        rb.live is not None and float(np.abs(rb.live.vel[:3]).max()) > 0.02
                    )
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
                        self._due = (
                            self.robot.steps + 200,
                            self.robot.steps - self._began,
                            list(self._job),
                            self._goals,
                        )
            if self._due and self.robot.steps > self._due[0] and not self.looking:
                self._report()
            clock += dt * batch
            wait = clock - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
            elif wait < -0.25:
                clock = time.perf_counter()  # fell behind: slow down, do not rush the robot
            if n >= 500:
                t = time.perf_counter()
                self.realtime, n, mark = n * dt / (t - mark), 0, t

    # ---- scenes, stops and the demo ----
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
            # The page takes it as "next scene" when a mission is complete
            self.cheers += 1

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
        threading.Thread(
            target=self._demo, args=(self.demo_id, self.latch.count), name="demo", daemon=True
        ).start()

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
                    self.live(self.mode)  # after the show it is your turn again


def stopping_words(d: dict) -> bool:
    return d["source"] == "stop words"
