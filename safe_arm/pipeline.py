"""Words in, decision out, robot moves only if the checker says so.

    text -> stop words? -> parser (model or rules) -> safety checker -> robot
                 |                                                      ^
                 +---------------- stop latch, directly ----------------+
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from .commands import Command
from .llm import Parser
from .robot import Robot
from .safety import Check, Decision, SafetyChecker
from .words import is_stop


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
                    note=self.note, parse_ms=round(self.parse_ms, 1), check_ms=round(self.check_ms, 1), at=self.at)


class Pipeline:
    def __init__(self, robot: Robot, parser: Parser) -> None:
        self.robot, self.parser = robot, parser
        self.checker = SafetyChecker(robot.scene)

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
        parsed = self.parser.parse(text)
        t0 = time.perf_counter()
        decision = self.decide(text, parsed.command)
        if decision.kind == "execute" and self.robot.latch.count != stops:
            decision = Decision("refuse", "The robot was stopped after you gave this command, so it was cancelled. Please give it again.",
                                decision.checks)
        if decision.kind == "execute" and start:
            if parsed.command.action == "stop":
                self.robot.latch.trigger("stop command", text[:40])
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
