"""The only format in which a language model may express a request."""

from __future__ import annotations

import json
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

BASIC = ("pick", "place", "pick_and_place", "move", "home", "stop", "unknown")
Action = Literal[
    "pick",
    "place",
    "pick_and_place",
    "move",
    "home",
    "stop",
    "unknown",
    "draw",
    "write",
    "erase",
    "play",
    "press",
    "pour",
    "wipe",
    "look",
    "wave",
    "dance",
    "tidy",
    "scan",
]
Direction = Literal["left", "right", "forward", "back", "up", "down"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


class Position(_Strict):
    """Centimetres from the robot base: x forward, y to the robot's left, z up."""

    x: float
    y: float
    z: Optional[float] = None


class Command(_Strict):
    action: Action
    object: Optional[str] = Field(None, max_length=40)
    target: Optional[str] = Field(None, max_length=40)
    position_cm: Optional[Position] = None
    direction: Optional[Direction] = None
    distance_cm: Optional[float] = Field(None, gt=0)
    tool: Optional[str] = Field(None, max_length=40)  # what to do it with, such as a pen

    def compact(self) -> dict:
        return self.model_dump(exclude_none=True)


def parse_json(text: str, skills: tuple = ()) -> Command:
    """Reads one JSON object. Anything else raises ValueError, also an action this scene does not have."""
    start = text.find("{")
    if start < 0:
        raise ValueError("no JSON object in the reply")
    data, _ = json.JSONDecoder().raw_decode(text[start:])
    if isinstance(data, dict):
        data = {k: (None if v == "" else v) for k, v in data.items()}
    c = Command.model_validate(data)
    if c.action not in BASIC and not skills or c.tool and not skills:
        raise ValueError(f"'{c.tool or c.action}' is not available here")
    return c
