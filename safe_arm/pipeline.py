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
from .safety import Check, Decision, SafetyChecker, Step
from .words import SKILLS, is_stop


def sentence(c: Command) -> str:
    """The plain sentence for a clicked command, so the checker compares it like any other."""
    p = c.position_cm
    if c.action in SKILLS:
        with_it = f" with the {c.tool}" if c.tool else ""
        return {
            "draw": f"draw a {c.object}{with_it}",
            "write": f"write {c.object}{with_it}",
            "erase": "new paper",
            "play": f"play {c.object}",
            "press": f"press {c.object}",
            "pour": "pour the pearls into the glass",
            "wipe": "wipe the counter",
            "look": f"look at the {c.target}",
            "tidy": "tidy up",
            "scan": "scan the table",
        }.get(c.action, c.action) + (f" at x {p.x:g} y {p.y:g}" if p else "")
    where = (
        f"in the {c.target}"
        if c.target == "tray"
        else f"on the {c.target}" if c.target else f"at x {p.x:g} y {p.y:g}" if p else ""
    )
    if c.action == "pick":
        return f"pick up the {c.object}"
    if c.action in ("place", "pick_and_place"):
        return f"put the {c.object} {where}" if c.object else f"put it {where}"
    if c.action == "move":
        return (
            f"move above the {c.target}"
            if c.target
            else f"move to x {p.x:g} y {p.y:g}" if p else "move"
        )
    return "go home" if c.action == "home" else c.action


@dataclass
class Result:
    text: str
    source: str  # who produced the JSON
    command: Command | None
    decision: Decision
    raw: str = ""
    note: str = ""
    parse_ms: float = 0.0
    check_ms: float = 0.0
    # The single commands, if the sentence had several
    row: list[str] = field(default_factory=list)
    at: float = field(default_factory=time.time)

    def as_dict(self) -> dict:
        d = self.decision
        return dict(
            text=self.text,
            source=self.source,
            command=self.command.compact() if self.command else None,
            decision=d.kind,
            reason=d.reason,
            checks=[c.__dict__ for c in d.checks],
            raw=self.raw,
            steps=len(d.then),
            row=self.row,
            detour=d.detour,
            note=self.note,
            parse_ms=round(self.parse_ms, 1),
            check_ms=round(self.check_ms, 1),
            at=self.at,
        )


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
        if is_stop(text):  # no language model, no checker, no delay
            self.robot.latch.trigger("stop command", f"heard: {text[:40]}")
            ok = [Check("Stop word", True, "handled directly, without the language model")]
            return Result(
                text, "stop words", Command(action="stop"), Decision("execute", "Stopped.", ok)
            )
        if not text:
            return Result(text, "none", None, Decision("ask", "Please type or say a command."))
        return self._decide_and_start(text, self._read(text), start, stops)

    def _read(self, text: str) -> Parsed:
        t0, w = time.perf_counter(), self.robot.scene.world
        if known := exact(text, w):  # plain orders in the scenes, never in the lab
            return Parsed(known, "known sentence", "", "", (time.perf_counter() - t0) * 1000)
        return self.parser.parse(text, w.able)

    def handle_row(self, texts: list[str], start: bool = True, stops: int | None = None) -> Result:
        """Several commands from one sentence. Nothing starts before every one of them has passed the checker."""
        stops = self.robot.latch.count if stops is None else stops
        read = [self._read(t.strip()[:300]) for t in texts]
        if any(p.command.action == "stop" for p in read):
            return self.handle("stop")
        first = read[0]
        words = [p for p in read if p.source != "known sentence"] or [first]
        whole = Parsed(
            first.command,
            words[0].source,
            "\n".join(p.raw for p in read if p.raw),
            " ".join(p.note for p in read if p.note),
            sum(p.ms for p in read),
        )
        row = [Step(t, p.command) for t, p in zip(texts, read)]
        return self._decide_and_start("; ".join(texts), whole, start, stops, row)

    def rehearse(self, row: list[Step]) -> Decision:
        """Checks a whole row in advance: each step on the table that the steps before it should leave behind."""
        rb = self.robot
        if rb.busy:
            return Decision(
                "refuse", "The robot is still moving. Wait until it finishes, or say stop."
            )
        with rb.lock:
            state, qpos = rb.state(), rb.mind().qpos.copy()
        todo, first, rest = [(i, s) for i, s in enumerate(row, 1)], None, []
        while todo:
            i, step = todo.pop(0)
            d = self.checker.check(step.text, step.command, state, qpos, rb.latch.is_set())
            if d.kind != "execute":
                if not (rb.latch.is_set() or i == 1):
                    d.reason = f"Step {i} of {len(row)}: {d.reason} So I have not started anything."
                d.checks.append(Check("All steps", False, f"{i - 1} of {len(row)} steps passed"))
                return d
            # "tidy up" is a row of its own
            todo = [(i, Step(sentence(c), c)) for c in d.then] + todo
            state, qpos = self.checker.after(d, state, qpos)
            if first is None:
                first = d
            else:
                rest.append(step)
        first.then = rest
        first.checks.append(
            Check("All steps", True, f"all {len(row)} steps passed before the first one starts")
        )
        return first

    def act(self, command: Command, stops: int | None = None, text: str = "") -> Result:
        """A click in the interface, or the next step of a row. No language model is needed, but the checker is not skipped."""
        stops = self.robot.latch.count if stops is None else stops
        return self._decide_and_start(
            text or sentence(command),
            Parsed(command, "an earlier step" if text else "click", "", "", 0.0),
            True,
            stops,
        )

    def _decide_and_start(
        self, text: str, parsed: Parsed, start: bool, stops: int, row: list[Step] | None = None
    ) -> Result:
        live = self.robot.live
        if live:
            live.paused = True  # the plan must start where the arm really is
        try:
            return self._decide(text, parsed, start, stops, row)
        finally:
            if live:
                live.paused = False

    def _decide(
        self, text: str, parsed: Parsed, start: bool, stops: int, row: list[Step] | None = None
    ) -> Result:
        t0 = time.perf_counter()
        decision = self.rehearse(row) if row else self.decide(text, parsed.command)
        if decision.kind == "execute" and self.robot.latch.count != stops:
            decision = Decision(
                "refuse",
                "The robot was stopped after you gave this command, so it was cancelled. Please give it again.",
                decision.checks,
            )
        if decision.kind == "execute" and start:
            if parsed.command.action == "stop":
                self.robot.latch.trigger("stop command", text[:40])
            elif decision.plan is None:  # a new sheet of paper: nothing has to move
                with self.robot.lock:
                    self.robot.watch.new_paper()
            elif not self.robot.start(decision.plan):
                decision = Decision(
                    "refuse",
                    "The robot was stopped or became busy, so nothing was started.",
                    decision.checks,
                )
        return Result(
            text,
            parsed.source,
            parsed.command,
            decision,
            parsed.raw,
            parsed.note,
            parsed.ms,
            (time.perf_counter() - t0) * 1000,
            [s.text for s in row or ()],
        )

    def decide(self, text: str, command: Command) -> Decision:
        rb = self.robot
        if rb.busy and command.action != "stop":
            return Decision(
                "refuse", "The robot is still moving. Wait until it finishes, or say stop."
            )
        with rb.lock:
            state, qpos = rb.state(), rb.mind().qpos.copy()
        d = self.checker.check(text, command, state, qpos, rb.latch.is_set())
        d.then = [Step(sentence(c), c) for c in d.then]
        return d
