"""The only format in which a language model may express a request."""
from __future__ import annotations

import json
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

Action = Literal["pick", "place", "pick_and_place", "move", "home", "stop", "unknown"]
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

    def compact(self) -> dict:
        return self.model_dump(exclude_none=True)


def parse_json(text: str) -> Command:
    """Reads one JSON object. Anything else raises ValueError."""
    start = text.find("{")
    if start < 0:
        raise ValueError("no JSON object in the reply")
    data, _ = json.JSONDecoder().raw_decode(text[start:])
    if isinstance(data, dict):
        data = {k: (None if v == "" else v) for k, v in data.items()}
    return Command.model_validate(data)
