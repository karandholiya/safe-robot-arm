"""The flight recorder: the measured distance to the forbidden zone, and one line for every command.

It only writes down what happened. Nothing in the control of the robot reads it.
"""

from __future__ import annotations

import collections
import time

from . import config as C

RATE = 0.05  # seconds between two points of the curve


class Recorder:
    def __init__(self, scene: str) -> None:
        self.scene, self.began = scene, time.time()
        # (second, smallest distance in mm), two minutes
        self.trace: collections.deque = collections.deque(maxlen=2400)
        self.jobs: collections.deque = collections.deque(maxlen=200)
        self.stops: collections.deque = collections.deque(maxlen=200)
        self._least, self._next, self._open, self._from = float("inf"), 0.0, None, 0.0

    def tick(self, t: float, gap: float) -> None:
        """Called a hundred times a second. Keeps the smallest distance of every 0.05 seconds, so no dip is lost."""
        self._least = min(self._least, gap)
        if self._open:
            self._open["measured_mm"] = min(self._open["measured_mm"], round(gap * 1000, 1))
        if t >= self._next:
            self.trace.append((round(t, 2), round(self._least * 1000, 1)))
            self._least, self._next = float("inf"), t + RATE

    def command(self, d: dict, t: float, planned: float | None, gap: float) -> None:
        job = dict(
            at=time.strftime("%Y-%m-%d %H:%M:%S"),
            said=d["text"],
            english=d["english"],
            how=d["via"],
            read_by=d["source"],
            command=d["command"],
            decision=d["decision"],
            reason=d["reason"],
            checks=[dict(c) for c in d["checks"]],
        )
        if d["decision"] == "execute" and planned is not None:
            job |= dict(
                planned_mm=round(planned * 1000, 1),
                measured_mm=round(gap * 1000, 1),
                ended="running",
            )
            self._open, self._from = job, t
        self.jobs.append(job)

    def finish(self, outcome, t: float) -> None:
        if self._open:
            self._open |= dict(
                ended=outcome.status,
                why=outcome.reason,
                seconds=round(t - self._from, 1),
                result=outcome.result,
            )
            self._open = None

    def stop(self, source: str, t: float) -> None:
        self.stops.append(
            dict(at=time.strftime("%Y-%m-%d %H:%M:%S"), second=round(t, 1), source=source)
        )

    def resume(self, how: str, t: float) -> None:
        if self.stops:
            self.stops[-1] |= dict(resumed_by=how, resumed_second=round(t, 1))

    def since(self, t: float) -> dict:
        job = next((j for j in reversed(self.jobs) if "planned_mm" in j), None)
        return dict(
            points=[p for p in list(self.trace) if p[0] > t],
            limit=C.VESSEL_MARGIN * 1000,
            guard=C.GUARD_MARGIN * 1000,
            planned=job and job["planned_mm"],
            measured=job and job["measured_mm"],
            running=bool(self._open),
        )

    def document(self) -> dict:
        return dict(
            about="Simulated robot arm. Not a medical device.",
            scene=self.scene,
            began=time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.began)),
            limits_mm=dict(plan=C.VESSEL_MARGIN * 1000, guard=C.GUARD_MARGIN * 1000),
            commands=list(self.jobs),
            stops=list(self.stops),
            distance=dict(
                columns=["second", "smallest distance to the forbidden zone in mm"],
                rows=list(self.trace),
            ),
        )
