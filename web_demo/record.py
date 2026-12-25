"""Records the real program for the 3D page on the web.

In every scene this types a short story into the real program, the way a visitor would, and writes down
what the page gets to see: every pose, every answer and every measured distance, in all four languages.
Nothing is drawn or corrected by hand. web_demo/playback.js plays the files again.

    python -m web_demo.record --read      the language model reads the sentences (needs 3 GB of memory)
    python -m web_demo.record             records every scene (about eight minutes)
    python -m web_demo.record cafe lab    records only these scenes
"""

from __future__ import annotations

import base64
import contextlib
import copy
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from safe_arm import talk
from safe_arm.app import System
from safe_arm.commands import Command
from safe_arm.languages import LANGS, names, say
from safe_arm.llm import Parsed, Parser
from safe_arm.music import TUNE_WORDS
from safe_arm.steps import split
from safe_arm.words import canonical
from safe_arm.worlds import WORLDS

HERE = Path(__file__).resolve().parent
OUT, READ = HERE / "recordings", HERE / "read_by_model.json"
FRAME, LOOK = 1 / 20, 0.2  # seconds between two poses, and between two looks at everything slower


@dataclass
class Story:
    # These follow each other and finish the goals of the scene. A sentence that is not on a button
    # of the program is written down in all four languages.
    steps: list
    refused: str  # may be asked at any moment, and never happens


STORIES = {
    "theatre": Story(
        [
            (
                "Could you put the needle back in the tray?",
                "Peux-tu mettre l'aiguille dans le plateau ?",
                "¿Puedes poner la aguja en la bandeja?",
                "क्या तुम सुई को ट्रे में रख सकते हो?",
            ),
            "Put the clamp in the tray, then pick up the vial",
            "Put it in the tray",
            (
                "Now please put the gauze in the tray as well",
                "Mets aussi la compresse dans le plateau, s'il te plaît",
                "Pon también la gasa en la bandeja, por favor",
                "अब पट्टी को भी ट्रे में रखो",
            ),
        ],
        "Put the vial on the vessel",
    ),
    "studio": Story(
        [
            "Draw a heart with the red pen",
            (
                "Write robot with the blue pen",
                "Écris robot avec le stylo bleu",
                "Escribe robot con el bolígrafo azul",
                "नीले पेन से robot लिखो",
            ),
            "Draw a cat with the green pen",
            "Put the pen in the stand",
        ],
        "Go to the old scroll",
    ),
    "music": Story(
        ["Play Twinkle Twinkle", "Hit the drum", "Play Happy Birthday"], "Go to the silver flute"
    ),
    "cafe": Story(
        ["Pour the pearls into the glass", "Wipe the counter", "Ring the bell"],
        "Go to the steam pipe",
    ),
    "space": Story(
        [
            "Scan the table",
            "Put the fuse in the socket",
            "Put the battery on the charger",
            "Put the crystal in the cargo box",
        ],
        "Go to the live cable",
    ),
    "tower": Story(
        [
            "Put the blue cube on the red cube",
            "Put the green cube on the blue cube",
            "Put the yellow cube on the green cube",
        ],
        "Move to the laser wall",
    ),
    "sushi": Story(
        [
            "Put the salmon on the plate",
            "Put the roll in the soy dish",
            "Put the tuna on the plate, then put the shrimp on the plate",
        ],
        "Put the tuna on the hot grill",
    ),
    "cave": Story(
        [
            "Put the idol on the altar",
            "Put the ruby in the chest",
            "Put the emerald in the chest, then put the gold bar in the chest",
        ],
        "Go to the lava",
    ),
    "lab": Story(
        ["Put the needle in the tray", "Put the gauze in the tray"], "Put the needle on the vessel"
    ),
}


# ---- the language model reads the sentences once, so that recording does not need its memory ----
class Notebook(Parser):
    """Gives back exactly what the language model wrote when it read the sentence, with its own time."""

    def __init__(self) -> None:
        super().__init__(None)
        self.pages = json.loads(READ.read_text("utf-8"))

    def parse(self, text: str, skills: tuple = ()) -> Parsed:
        p = self.pages[f"{text} | {len(skills)}"]  # a missing sentence is a mistake, not a guess
        return Parsed(
            Command.model_validate(p["command"]), p["source"], p["raw"], p["note"], p["ms"]
        )


class Reader(Parser):
    """The real language model, with a pencil."""

    def __init__(self, model) -> None:
        super().__init__(model)
        self.pages: dict = {}

    def parse(self, text: str, skills: tuple = ()) -> Parsed:
        p = super().parse(text, skills)
        self.pages[f"{text} | {len(skills)}"] = dict(
            command=p.command.model_dump(), source=p.source, raw=p.raw, note=p.note, ms=round(p.ms)
        )
        return p


def read_all() -> None:
    from safe_arm.pipeline import Pipeline
    from safe_arm.robot import Robot

    model = Parser.load().model
    if model is None:
        sys.exit("The language model is not installed. See scripts/get_models.py.")
    reader = Reader(model)
    reader.parse("put the needle in the tray")  # the first one is slower than all others
    reader.pages.clear()
    pipeline = Pipeline(Robot(), reader)
    for key, story in STORIES.items():
        pipeline.load(WORLDS[key])
        for sentence in (*story.steps, story.refused):
            for lang, text in zip(LANGS, in_all(sentence)):
                ways = [split(text, lang, WORLDS[key], h) for h in (None, *WORLDS[key].objects)]
                for part in dict.fromkeys(p for way in ways for p in way):
                    p = pipeline._read(part)
                    print(
                        f"{key:8} {lang} {part:48} {p.source:15} {p.ms:5.0f} ms  {p.command.compact()}"
                    )
    READ.write_text(json.dumps(reader.pages, indent=1), "utf-8", newline="\n")


# ---- four languages in one file: only what differs is written four times ----
def in_all(sentence) -> list[str]:
    return [say(sentence, lang) for lang in LANGS] if isinstance(sentence, str) else list(sentence)


def meaning(d: dict):
    """What was understood. A tune has several names."""
    if isinstance(d["means"], str):
        return d["means"]
    tune = lambda c: (
        dict(object=canonical(c["object"], TUNE_WORDS)) if c["action"] == "play" else {}
    )
    return [c | tune(c) for c in d["means"]]


def pack(values: list):
    first = values[0]
    if all(v == first for v in values):
        return first
    if all(isinstance(v, dict) and v.keys() == first.keys() for v in values):
        return {k: pack([v[k] for v in values]) for k in first}
    if all(isinstance(v, list) and len(v) == len(first) for v in values):
        return [pack(list(row)) for row in zip(*values)]
    return {"$": values}


KEEP = ("last", "mission", "jobs", "message", "sight", "path")


class Recording:
    def __init__(self, key: str) -> None:
        self.system = System(Notebook(), WORLDS[key])
        self.system.palm.start = lambda: None  # this never opens a camera
        self.story = STORIES[key]
        self.ink = self.notes = 0
        self.said: list[dict] = []  # the present sentence in every language
        self.film: list | None = None  # while it runs: (time, pose), exactly every FRAME
        self._tick, self.system.recorder.tick = self.system.recorder.tick, self.tick

    def tick(self, seconds: float, gap: float) -> None:
        """Called by the simulation between two of its steps, however busy the computer is."""
        self._tick(seconds, gap)
        film = self.film
        if film is not None and seconds >= film[-1][0] + FRAME - 1e-6:
            film.append((seconds, self.pose()))

    # -- the same sentence in four languages --
    def read(self, sentence) -> list[dict]:
        """What the program makes of it in each language. The meaning has to be the same in all of them."""
        s, out = self.system, []
        for lang, text in zip(LANGS, in_all(sentence)):
            parts = split(text, lang, s.world, s.robot.holding)
            d = dict(text=text, parts=parts, english="; ".join(parts))
            if what := talk.intent(d["english"]):
                d["means"] = what
            else:
                read = [s.pipeline._read(p) for p in parts]
                d["means"] = [p.command.compact() for p in read]
                d["command"] = d["means"][0]
                who = [p for p in read if p.source != "known sentence"] or read
                d |= dict(source=who[0].source, parse_ms=round(sum(p.ms for p in read), 1))
            out.append(d)
        assert all(meaning(d) == meaning(out[0]) for d in out), out
        return out

    def translate(self, v: dict, lang: str) -> None:
        """The program was asked in English. This puts in what it would have been asked in the other language."""
        en, it = self.said[0], self.said[list(LANGS).index(lang)]
        last, jobs = v["last"], v["jobs"]
        if last and last["text"] == en["text"]:
            keys = ("text", "english", "source", "parse_ms", "command")
            v["last"] = last | {k: it[k] for k in keys if k in it}
        elif last and last["text"] in en["parts"]:  # a later step of a longer sentence
            i = en["parts"].index(last["text"])
            part = it["parts"][i]
            v["last"] = last | dict(text=part, english=part, command=it["means"][i])
        if jobs and jobs["texts"] == [say(p, lang) for p in en["parts"]]:
            v["jobs"] = jobs | dict(texts=[say(p, lang) for p in it["parts"]])
        for m in v["chat"]:
            if m["who"] == "you" and m["text"] == en["text"]:
                m["text"] = it["text"]
        for e in v["log"]:
            for a, b in zip((en["text"], *en["parts"]), (it["text"], *it["parts"])):
                e["text"] = e["text"].replace(f"“{a}”", f"“{b}”")

    # -- looking at the program, exactly as the page does --
    def look(self) -> dict:
        """Everything slower than the poses, in all languages."""
        while True:
            all_ = [self.glance(lang) for lang in LANGS]
            # The program runs on in the meantime. If something happened, look again.
            if self.glance("en") == all_[0]:
                return pack(all_)

    def glance(self, lang: str) -> dict:
        s = self.system
        s.lang = lang
        v = s.snapshot() | dict(path=s.path)
        s.lang = "en"
        v["mission"].pop("seconds")
        if self.said:
            self.translate(v, lang)
        return {k: copy.deepcopy(v[k]) for k in (*KEEP, "chat", "log")}

    def pose(self) -> dict:
        p = self.system.pose(1 << 30, self.ink, self.notes)
        p = self.system.pose(p.get("paper", 0), self.ink, self.notes)
        self.ink, self.notes = p.get("ink_from", 0) + len(p.get("ink", [])), p.get("note", 0)
        p["bodies"] = [[round(v, 4) for v in b] for b in p["bodies"]]
        return p

    @contextlib.contextmanager
    def untouched(self):
        """A question or a refusal changes only the talk. Afterwards everything is as it was."""
        s = self.system
        parts = ("chat", "log", "last", "memory", "mission", "jobs", "message", "_chats")
        parts += ("path", "path_id")
        before = {k: copy.copy(getattr(s, k)) for k in parts}
        jobs = copy.copy(s.recorder.jobs)
        yield
        for k, v in before.items():
            setattr(s, k, v)
        s.recorder.jobs = jobs

    # -- one sentence --
    def ask(self, text: str) -> dict:
        """A sentence that moves nothing: the answer, and the lines of the conversation."""
        self.said = self.read(text)
        before = self.look()
        self.system.command(text)
        time.sleep(0.05)
        assert not self.system.robot.busy, text
        now = self.look()
        return dict(
            say=pack([d["text"] for d in self.said]),
            last=now["last"],
            path=now["path"],
            chat=now["chat"][len(before["chat"]) :],
        )

    def step(self, sentence) -> dict:
        s = self.system
        self.said = self.read(sentence)
        seen, began = self.look(), s._seconds()
        lines, entries = seen["chat"][-1]["at"], seen["log"][0]["at"] if seen["log"] else 0
        old = self.pose()
        # All times are times of the simulation, so a busy computer does not slow the recording down.
        t0 = next_look = quiet = s._seconds()
        self.film = [(t0, old)]
        s.command(self.said[0]["text"])
        events, pictures, count = [], [], s.lookout.pictures
        while (now := s._seconds()) - quiet < 1.6:
            time.sleep(0.002)
            at = round((now - t0) * 1000)
            if s.robot.busy or s.looking or s._rest or s._due:
                quiet = now
            if now >= next_look:
                next_look += LOOK
                new = self.look()
                change = {k: new[k] for k in KEEP if new[k] != seen[k]}
                if more := [m for m in new["chat"] if m["at"] > lines]:
                    change["chat"], lines = more, more[-1]["at"]
                if more := [e for e in new["log"] if e["at"] > entries]:
                    change["log"], entries = more[::-1], more[0]["at"]
                if change:
                    events.append([at, change])
                seen = new
            if s.looking and s.lookout.pictures != count and s.lookout.jpeg:
                count = s.lookout.pictures
                pictures.append([at, base64.b64encode(s.lookout.jpeg).decode()])
        film, self.film, frames = self.film[:], None, []
        for t, new in film[1:]:
            last = t == film[-1][0]  # exactly where everything rests
            frames.append([round((t - t0) * 1000), difference(old, new, all_=last)])
            old = new
        trace = s.recorder.since(began)
        trace["points"] = [[round(t - began, 2), mm] for t, mm in trace["points"]]
        return dict(
            say=pack([d["text"] for d in self.said]),
            frames=frames,
            events=events,
            trace=trace,
            pictures=pictures,
        )

    def questions(self) -> list[dict]:
        """The refusal, and the questions that the program itself suggests at this moment."""
        with self.untouched():
            refusal = self.ask(self.story.refused)
            assert refusal["last"]["decision"] == "refuse", self.story.refused
            why = self.ask("Why did you refuse?")
        asked = []
        for text in self.system.questions():
            with self.untouched():
                asked.append(self.ask(text))
        return [refusal, why, *asked]

    def run(self) -> dict:
        s = self.system
        s.start()
        time.sleep(1.0)
        first, begin = self.pose(), self.look()
        nodes, steps = [dict(ask=self.questions())], []
        for sentence in self.story.steps:
            steps.append(self.step(sentence))
            print(
                f"  {self.said[0]['text']}: {steps[-1]['frames'][-1][0] / 1000:.0f} s", flush=True
            )
            nodes.append(dict(ask=self.questions()))
        done = s.mission.as_dict(s._seconds())
        assert done["complete"] and done["slips"] == 0, done
        texts = []
        for s.lang in LANGS:
            v = s.snapshot()
            texts.append(
                dict(world=v["world"], worlds=v["worlds"], names=names(s._things(), s.lang))
            )
        s.lang = "en"
        s.close()
        return dict(
            scene=s.scene() | dict(world=0),
            texts={lang: t for lang, t in zip(LANGS, texts)},
            begin=begin,
            pose=first,
            nodes=nodes,
            steps=steps,
        )


def difference(old: dict, new: dict, all_: bool = False) -> dict:
    """What has changed since the last pose. A body that only trembles (0.3 mm) is left out, and then
    `new` keeps its old place, so that a slow movement is never lost."""
    out = {k: v for k, v in new.items() if k not in ("bodies", "t") and v != old.get(k)}
    out |= {k: new[k] for k in ("ink", "notes") if new.get(k)}
    moved = {}
    for i, (a, b) in enumerate(zip(old["bodies"], new["bodies"])):
        far = max(abs(p - q) for p, q in zip(a[:3], b[:3])) >= 3e-4
        turned = max(abs(p - q) for p, q in zip(a[3:], b[3:])) >= 2e-3
        if far or turned or (all_ and a != b):
            moved[i] = b
        else:
            new["bodies"][i] = a
    return out | (dict(bodies=moved) if moved else {})


def main() -> None:
    if "--read" in sys.argv:
        return read_all()
    OUT.mkdir(exist_ok=True)
    for key in [a for a in sys.argv[1:] if a in WORLDS] or list(STORIES):
        print(key, flush=True)
        text = json.dumps(Recording(key).run(), separators=(",", ":"), ensure_ascii=False)
        (OUT / f"{key}.json").write_text(text, "utf-8", newline="\n")
        print(f"  {len(text) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
