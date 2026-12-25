"""The stop latch: one switch that every stop source sets directly.

Setting it needs no language model, no parser and no safety checker. It stays
set until a person deliberately resumes, and it cannot be cleared while a stop
source (such as an open palm) is still active.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

RESUME_WORD = "RESUME"


@dataclass(frozen=True)
class StopInfo:
    source: str
    detail: str
    at: float


class StopLatch:
    def __init__(self) -> None:
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._info: StopInfo | None = None
        self._active: dict[str, str] = {}
        # How many stops so far; a command given before a stop must never run after it
        self.count = 0

    def trigger(self, source: str, detail: str = "") -> None:
        with self._lock:
            if not self._event.is_set():
                self._info = StopInfo(source, detail, time.perf_counter())
                self.count += 1
                self._event.set()

    def set_active(self, source: str, active: bool, detail: str = "") -> None:
        """A continuous source reports its state. Active means stop, and also blocks resuming."""
        with self._lock:
            if active:
                self._active[source] = detail
            else:
                self._active.pop(source, None)
        if active:
            self.trigger(source, detail)

    def is_set(self) -> bool:
        return self._event.is_set()

    @property
    def info(self) -> StopInfo | None:
        return self._info

    def resume(self, confirm: str) -> tuple[bool, str]:
        with self._lock:
            if not self._event.is_set():
                return True, "The robot was not stopped."
            if confirm != RESUME_WORD:
                return False, f"To resume, confirm with the exact word {RESUME_WORD}."
            if self._active:
                return False, "Cannot resume yet: " + "; ".join(
                    d or s for s, d in self._active.items()
                )
            self._info = None
            self._event.clear()
            return True, "Resumed. The interrupted motion was cancelled, so give a new command."
