"""Local language model: turns a sentence into JSON. It has no other power.

This module does not import the robot, the planner or the safety checker, and a
test makes sure it stays that way.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path

from .commands import Command, parse_json
from .config import MODEL_DIR
from .rules import parse_rules

MODEL = Path(os.environ.get("SAFE_ARM_LLM", MODEL_DIR / "qwen2.5-1.5b-int8"))

SYSTEM = """You translate one instruction for a robot arm into one JSON object. Reply with JSON only.
Keys:
"action": "pick", "place", "pick_and_place", "move", "home", "stop" or "unknown"
"object": the thing to pick up or put down, exactly as the user names it
"target": the destination or place, exactly as the user names it
"position_cm": {"x": number, "y": number, "z": number} only when the user gives coordinates
"direction": "left", "right", "forward", "back", "up" or "down"
"distance_cm": number, only when the user gives a distance
Rules: leave out every key the user did not mention. Never guess an object, a place or a number. Words like "it" or "that thing" are not object names. Things may be named that do not exist; copy the name anyway. If it is not a request to move the arm or an object, use {"action": "unknown"}."""

EXAMPLES = [
    ("pick the needle up for me", '{"action": "pick", "object": "needle"}'),
    (
        "could you put the gauze into the tray",
        '{"action": "pick_and_place", "object": "gauze", "target": "tray"}',
    ),
    ("grab it", '{"action": "pick"}'),
    ("fetch the syringe", '{"action": "pick", "object": "syringe"}'),
    ("put it down in the tray", '{"action": "place", "target": "tray"}'),
    ("go 4 cm up", '{"action": "move", "direction": "up", "distance_cm": 4}'),
    ("shift a bit to the right", '{"action": "move", "direction": "right"}'),
    ("hover over the vessel", '{"action": "move", "target": "vessel"}'),
    (
        "move the arm to x 25 y -12 z 18",
        '{"action": "move", "position_cm": {"x": 25, "y": -12, "z": 18}}',
    ),
    (
        "lay the needle at x 30 y -22",
        '{"action": "pick_and_place", "object": "needle", "position_cm": {"x": 30, "y": -22}}',
    ),
    (
        "take the needle and leave it at x 31 y -18",
        '{"action": "pick_and_place", "object": "needle", "position_cm": {"x": 31, "y": -18}}',
    ),
    (
        "slide the gauze 3 cm forward",
        '{"action": "pick_and_place", "object": "gauze", "direction": "forward", "distance_cm": 3}',
    ),
    ("back to the home position", '{"action": "home"}'),
    ("what time is it", '{"action": "unknown"}'),
]


# Every scene but the lab has more actions, so it gets a longer version of the same instructions.
MORE_SYSTEM = (
    SYSTEM.replace(
        '"home", "stop" or "unknown"',
        '"home", "stop", "draw", "write", "erase", "play", "press", "pour", "wipe", "look", "wave", "dance", "tidy" or "unknown"',
    )
    .replace(
        '"object": the thing to pick up or put down, exactly',
        '"object": the thing to pick up, put down, draw, write, play, press, pour or wipe, exactly',
    )
    .replace(
        '"direction": "left"',
        '"tool": the pen to draw or write with, only when the user names one\n"direction": "left"',
    )
    .replace(
        "If it is not a request to move the arm or an object",
        "If it is not a request for one of these actions",
    )
)
MORE_EXAMPLES = EXAMPLES + [
    (
        "draw a triangle with the green pen",
        '{"action": "draw", "object": "triangle", "tool": "green pen"}',
    ),
    ("could you sketch a big moon", '{"action": "draw", "object": "moon"}'),
    ("please write Good Morning on the paper", '{"action": "write", "object": "Good Morning"}'),
    ("write Lena in black", '{"action": "write", "object": "Lena", "tool": "black"}'),
    ("draw something", '{"action": "draw"}'),
    ("give me a new sheet of paper", '{"action": "erase"}'),
    ("play brother john for us", '{"action": "play", "object": "brother john"}'),
    ("press the key E", '{"action": "press", "object": "E"}'),
    ("tap the drum", '{"action": "press", "object": "drum"}'),
    ("tip the pearls into the glass", '{"action": "pour", "object": "pearls", "target": "glass"}'),
    ("mop up the puddle", '{"action": "wipe", "object": "puddle"}'),
    ("take a closer look at the gauze", '{"action": "look", "target": "gauze"}'),
    ("wave to the people", '{"action": "wave"}'),
    ("do a little dance", '{"action": "dance"}'),
    ("tidy up", '{"action": "tidy"}'),
]


@dataclass(frozen=True)
class Parsed:
    command: Command
    source: str  # "language model" or "rules"
    raw: str  # exactly what the model wrote
    note: str
    ms: float


class LanguageModel:
    def __init__(self, path: Path = MODEL, threads: int = 6) -> None:
        import ctranslate2
        from tokenizers import Tokenizer

        self.tok = Tokenizer.from_file(str(path / "tokenizer.json"))
        self.gen = ctranslate2.Generator(
            str(path), device="cpu", compute_type="int8", intra_threads=threads
        )
        self.prefix = {}
        for more, system, examples in (
            (False, SYSTEM, EXAMPLES),
            (True, MORE_SYSTEM, MORE_EXAMPLES),
        ):
            turns = [("system", system)]
            for user, reply in examples:
                turns += [("user", user), ("assistant", reply)]
            self.prefix[more] = self._tokens(
                "".join(f"<|im_start|>{r}\n{c}<|im_end|>\n" for r, c in turns)
            )
            # The first call reads the whole prompt; do that before the user waits for it
            self.ask("go home", more)

    def _tokens(self, text: str) -> list[str]:
        return self.tok.encode(text, add_special_tokens=False).tokens

    def ask(self, text: str, more: bool = False) -> str:
        """more: the scene has more actions than the lab."""
        # Control tokens typed by a user are removed, so text cannot pose as another role.
        clean = text.replace("<|", "< |")[:300]
        start = '{"action": "'
        prompt = self._tokens(
            f"<|im_start|>user\n{clean}<|im_end|>\n<|im_start|>assistant\n{start}"
        )
        out = self.gen.generate_batch(
            [prompt],
            static_prompt=self.prefix[more],
            cache_static_prompt=True,
            max_length=90,
            sampling_topk=1,
            include_prompt_in_result=False,
            end_token="<|im_end|>",
        )
        return start + self.tok.decode(out[0].sequences_ids[0])


class Parser:
    """Language model first. Any problem at all falls back to the rules."""

    def __init__(self, model: LanguageModel | None = None) -> None:
        self.model = model

    @classmethod
    def load(cls) -> "Parser":
        return cls(LanguageModel() if (MODEL / "tokenizer.json").exists() else None)

    def parse(self, text: str, skills: tuple = ()) -> Parsed:
        t0, raw, note = time.perf_counter(), "", "language model not installed"
        if self.model is not None:
            try:
                raw = self.model.ask(text, True) if skills else self.model.ask(text)
                return Parsed(
                    parse_json(raw, skills),
                    "language model",
                    raw,
                    "",
                    (time.perf_counter() - t0) * 1000,
                )
            except Exception as e:
                note = (
                    f"language model reply rejected: {(str(e) or type(e).__name__).splitlines()[0]}"
                )
        return Parsed(
            parse_rules(text, skills), "rules", raw, note, (time.perf_counter() - t0) * 1000
        )
