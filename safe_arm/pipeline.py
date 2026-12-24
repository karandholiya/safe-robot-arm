"""Words in, decision out, robot moves only if the checker says so.

    text -> stop words? -> reader (known sentence, model or rules) -> safety checker -> robot
                 |                                                                      ^
                 +------------------------ stop latch, directly ------------------------+
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from .commands import Command
from .llm import Parsed, Parser
from .robot import Robot
from .rules import exact
from .safety import Check, Decision, SafetyChecker
from .words import SKILLS, is_stop


def sentence(c: Command) -> str:
    """The plain sentence for a clicked command, so the checker compares it like any other."""
    p = c.position_cm
    if c.action in SKILLS:
        with_it = f" with the {c.tool}" if c.tool else ""
        return {"draw": f"draw a {c.object}{with_it}", "write": f"write {c.object}{with_it}", "erase": "new paper", "play": f"play {c.object}", "press": f"press {c.object}",
                "pour": "pour the pearls into the glass", "wipe": "wipe the counter", "look": f"look at the {c.target}", "tidy": "tidy up"}.get(c.action, c.action) + (
                    f" at x {p.x:g} y {p.y:g}" if p else "")
    where = f"in the {c.target}" if c.target == "tray" else f"on the {c.target}" if c.target else f"at x {p.x:g} y {p.y:g}" if p else ""
    if c.action == "pick":
        return f"pick up the {c.object}"
    if c.action in ("place", "pick_and_place"):
        return f"put the {c.object} {where}" if c.object else f"put it {where}"
    if c.action == "move":
        return f"move above the {c.target}" if c.target else f"move to x {p.x:g} y {p.y:g}" if p else "move"
    return "go home" if c.action == "home" else c.action


@dataclass
class Result:
    text: str
    source: str                       # who produced the JSON
    command: Command | None
    decision: Decision
    raw: str = ""
    note: str = ""
    parse_ms: float = 0.0
    check_ms: float = 0.0
    at: float = field(default_factory=time.time)

    def as_dict(self) -> dict:
        d = self.decision
        return dict(text=self.text, source=self.source, command=self.command.compact() if self.command else None,
                    decision=d.kind, reason=d.reason, checks=[c.__dict__ for c in d.checks], raw=self.raw,
                    steps=len(d.then), detour=d.detour, note=self.note, parse_ms=round(self.parse_ms, 1), check_ms=round(self.check_ms, 1), at=self.at)


class Pipeline:
    def __init__(self, robot: Robot, parser: Parser) -> None:
        self.robot, self.parser = robot, parser
        self.checker = SafetyChecker(robot.scene)

    def load(self, world) -> None:
        self.robot.load(world)
        self.checker = SafetyChecker(self.robot.scene)

    def handle(self, text: str, start: bool = True, stops: int | None = None) -> Result:
        """stops is the stop count when the command was given (default: now)."""
        stops = self.robot.latch.count if stops is None else stops
        text = text.strip()[:300]
        if is_stop(text):                       # no language model, no checker, no delay
            self.robot.latch.trigger("stop command", f"heard: {text[:40]}")
            ok = [Check("Stop word", True, "handled directly, without the language model")]
            return Result(text, "stop words", Command(action="stop"), Decision("execute", "Stopped.", ok))
        if not text:
            return Result(text, "none", None, Decision("ask", "Please type or say a command."))
        t0, w = time.perf_counter(), self.robot.scene.world
        if known := exact(text, w):             # plain orders in the scenes, never in the lab
            parsed = Parsed(known, "known sentence", "", "", (time.perf_counter() - t0) * 1000)
        else:
            parsed = self.parser.parse(text, w.skills)
        return self._decide_and_start(text, parsed, start, stops)

    def act(self, command: Command, stops: int | None = None) -> Result:
        """A click in the interface. No language model is needed, but the checker is not skipped."""
        stops = self.robot.latch.count if stops is None else stops
        return self._decide_and_start(sentence(command), Parsed(command, "click", "", "", 0.0), True, stops)

    def _decide_and_start(self, text: str, parsed: Parsed, start: bool, stops: int) -> Result:
        live = self.robot.live
        if live:
            live.paused = True                  # the plan must start where the arm really is
        try:
            return self._decide(text, parsed, start, stops)
        finally:
            if live:
                live.paused = False

    def _decide(self, text: str, parsed: Parsed, start: bool, stops: int) -> Result:
        t0 = time.perf_counter()
        decision = self.decide(text, parsed.command)
        if decision.kind == "execute" and self.robot.latch.count != stops:
            decision = Decision("refuse", "The robot was stopped after you gave this command, so it was cancelled. Please give it again.",
                                decision.checks)
        if decision.kind == "execute" and start:
            if parsed.command.action == "stop":
                self.robot.latch.trigger("stop command", text[:40])
            elif decision.plan is None:              # a new sheet of paper: nothing has to move
                with self.robot.lock:
                    self.robot.watch.new_paper()
            elif not self.robot.start(decision.plan):
                decision = Decision("refuse", "The robot was stopped or became busy, so nothing was started.", decision.checks)
        return Result(text, parsed.source, parsed.command, decision, parsed.raw, parsed.note, parsed.ms,
                      (time.perf_counter() - t0) * 1000)

    def decide(self, text: str, command: Command) -> Decision:
        rb = self.robot
        if rb.busy and command.action != "stop":
            return Decision("refuse", "The robot is still moving. Wait until it finishes, or say stop.")
        with rb.lock:
            state, qpos = rb.state(), rb.data.qpos.copy()
        return self.checker.check(text, command, state, qpos, rb.latch.is_set())
