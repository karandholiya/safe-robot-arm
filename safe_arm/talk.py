"""The conversation. Every answer is built from what the simulator measures, never from the language model.

intent()    which question is this? The other languages arrive here as the same English questions.
answer()    a list of English sentences; languages.say() translates each one.
report()    what the robot tells after a job, with the measured numbers.
complete()  "What should I put there?" - "the gauze": joins a short answer with the open question.
"""

from __future__ import annotations

import math
import re

from . import config as C
from .commands import Command
from .drawing import SHAPES
from .music import TUNES
from .pipeline import sentence
from .words import fold, mentions, normalise

_WHY = r"^(and )?(but )?(why|how come)\b"
ASKED = (
    ("why did you stop", _WHY + r".*\b(stop|stopped|stopping|frozen|freeze|froze|halt|halted)\b"),
    (
        "why did you go around",
        _WHY
        + r".*\byou\b.*\b(around|detour|long way|longer|that way|path|route|curve|so high|not straight)\b",
    ),
    (
        "why did you refuse",
        _WHY
        + r"( not)?$|"
        + _WHY
        + r" (not |no\b|can ?t|cannot|won ?t|didn ?t|(did|do|does|can|could|would|will|are|were|have) (n ?t )?you\b|(was|is) (that|it|this)\b)",
    ),
    (
        "what can you do",
        r"\bwhat\b.*\b(can|could|do) you (do|know|play|draw)\b(?!.*\b(see|hold)\b)|\bwhat you can do\b|\bwhat are you able\b|\byour (skills|abilities)\b|^help( me)?$|\bhow can you help\b",
    ),
    (
        "what are you holding",
        r"\bwhat\b.*\b(holding|hold|in your (hand|gripper))\b|^are you holding\b",
    ),
    (
        "what do you see",
        r"\bwhat (can|do|does|did) (you|your camera) (see|have)\b|\bwhat ?s? ?(is |are )?(there |lying )?(on|in front of) (the|your) (table|desk|you)\b|\b(how many|which|what) (objects|things|instruments|items)\b|^describe\b|\bwhat is here\b",
    ),
    (
        "what are you doing",
        r"\bwhat are you (doing|up to)\b|\bwhat ?s? ?(is )?(going on|happening)\b",
    ),
    ("how far", r"\bhow (far|close|near)\b|\bwhat ?s? ?(is )?the distance\b"),
    (
        "where",
        r"^(and )?where ?(s|is|are|did|do)?\b|^(can|do) you see (the|a|an|any|my)\b|^is there (a|an|any)\b",
    ),
    (
        "how do you decide",
        r"\bhow do(es)? (you|this|it|that) (decide|work|think|know)\b|\bwho decides\b|\bhow are you controlled\b",
    ),
    ("who are you", r"\bwho (are|r) (you|u)\b|\bwhat are you$|\byour name\b|\bwhat is this\b"),
    (
        "is it safe",
        r"\b(is|are) (it|this|that|you) (safe|dangerous)\b|\bhow safe\b|\bcan you (hurt|harm)\b",
    ),
    ("how are you", r"\bhow are you( doing| today)?$|\bare you (ok|okay|ready|fine)\b"),
    (
        "thank you",
        r"^(ok |okay |great |nice |cool )?(thanks|thank you|thx|well done|good (job|robot|work)|bravo|nice work)\b",
    ),
    (
        "which languages do you speak",
        r"\b(what|which|how many) languages?\b|\bdo you (speak|understand) \w+",
    ),
    (
        "what is left to do",
        r"\bwhat ?s? ?(is )?(left|next|missing|remaining|the (mission|goal|task))\b|\bwhat (should|do) (i|we) (do )?(now|next)\b|\bwhat now\b|\bam i done\b",
    ),
    (
        "how do i use my hand",
        r"\bhow (do|can|should) (i|we) .*\b(hand|gesture|gestures|control|steer|use)\b",
    ),
    (
        "how did it go",
        r"\bhow (did|was|well|good|accurate|precise|exact|long did|long was|fast)\b|\bhow long\b|\bwhat was the result\b",
    ),
    (
        "are you real",
        r"\bare you (a )?(real|simulated|a simulation)\b|\bis (this|it) (real|a simulation)\b",
    ),
    ("hello", r"^(hello|hi|hey|good (morning|evening|afternoon))( there)?( robot)?$"),
    (
        "other",
        r"^(what|where|why|who|whose|which|when|how|do you|did you|are you|is it|is this|is that|is there|have you|does|was|were you|tell me (why|what|where|how|about))\b",
    ),
)
_ASKED = tuple((name, re.compile(p)) for name, p in ASKED)
# "How about putting ..." and "why don't you draw ..." are polite orders.
_ORDER = re.compile(
    r"^((write|spell|draw|play|say|put|pick|move|look|show|press|ring|hit)\b(?! me what)|how about|what about|what if|why (do ?n ?t|not) (you|we)?\b.*\b(pick|put|draw|play|move|go|write|bring)|do you mind|would you)"
)


def intent(english: str) -> str | None:
    """The question that is asked, or None for anything else."""
    plain = re.sub(r"[^\w ]+", " ", fold(english).replace("'", " "))
    plain = re.sub(
        r"^((ok|okay|hey|so|well|robot|please|and) )+", "", re.sub(r"\s+", " ", plain).strip()
    )
    if _ORDER.match(plain):
        return None
    return next((name for name, p in _ASKED if p.search(plain)), None)


def is_question(english: str) -> bool:
    return intent(english) is not None


# ---------------------------------------------------------------- answers
class Memory:
    """What the robot remembers about this scene, so its answers are about real events."""

    def __init__(self) -> None:
        self.refused: dict | None = None  # the last command it did not carry out
        self.last: dict | None = None  # the last one it did
        self.stop: str | None = None  # who stopped it last
        self.report: list[str] = []
        self.open: tuple[Command, str, float] | None = None  # its own open question, and when


def _names(w) -> list[str]:
    return [
        *w.objects,
        *w.spots,
        *(["piano", "drum"] if len(w.keys) > 3 else w.keys),
        *(["glass"] if w.glass else []),
        *(["paper"] if w.paper else []),
    ]


def _spot(w, state, name: str) -> list[str]:
    """Where a thing is, in words when there is a word for the place."""
    zone = w.zone
    if name == "vessel":
        return [f"The {zone} is the forbidden zone. It lies across the middle, from x 28 to 52 cm."]
    if name == state.holding:
        return [f"The {name} is in my hand."]
    if name in state.objects:
        x, y, z, _ = state.objects[name]
        if z < -1:
            return [f"I have not found the {name} with my camera. Say: scan the table."]
        a, b, c, d = w.tray_box
        if (w.tray or w.upright) and a < x < b and c < y < d:
            return [f"The {name} is {w.place('tray')}."]
        near = next(
            (s for s, (sx, sy) in w.spots.items() if math.hypot(x - sx, y - sy) < 0.03), None
        )
        if near:
            return [f"The {name} is {w.place(near)}."]
        below = max(
            (
                (p[2], o)
                for o, p in state.objects.items()
                if o != name and math.hypot(p[0] - x, p[1] - y) < 0.02 and p[2] < z - 0.01
            ),
            default=None,
        )
        return (
            [f"The {name} is on the {below[1]}."]
            if below
            else [f"The {name} is at x {x*100:.0f}, y {y*100:.0f} cm."]
        )
    p = _fixed(w, name)
    return [f"The {w.tell(name)} is at x {p[0]*100:.0f}, y {p[1]*100:.0f} cm."] if p else []


def _fixed(w, name: str):
    a, b, c, d = w.tray_box
    places = (
        dict(w.spots) | {k: v[:2] for k, v in w.keys.items()} | {"tray": ((a + b) / 2, (c + d) / 2)}
    )
    if w.glass:
        places["glass"] = w.glass[:2]
    if w.paper:
        places["paper"] = ((w.paper[0] + w.paper[1]) / 2, (w.paper[2] + w.paper[3]) / 2)
    if len(w.keys) > 3:
        places["piano"] = w.keys["F"][:2]
    return places.get(name)


def answer(what: str, english: str, rb, mission, memory: Memory) -> list[str]:
    w = rb.scene.world
    zone = w.zone
    with rb.lock:
        state, gap, busy, following = rb.state(), rb.vessel_now, rb.busy, rb.live is not None
        # All of them, unless the robot works from its own camera
        seen = [o for o, p in state.objects.items() if p[2] > -1]
        sizes = (
            {
                o: rb.scene.min_distance(rb.mind(), rb.scene.obj_geoms[o], [rb.scene.zone], 1.0)
                for o in seen
            }
            if what == "what do you see"
            else {}
        )
        tcp = rb.data.site_xpos[rb.scene.tcp].copy()
    stopped = rb.latch.is_set()
    named = next((n for n, avoid in mentions(english, w.words).items()), None)
    if named is None:
        named = next(
            (
                n
                for n in (*w.objects, *w.spots, *w.keys)
                if re.search(rf"\b{re.escape(n.lower())}\b", normalise(english))
            ),
            None,
        )

    if what == "what can you do":
        from .safety import DO

        skills = [DO[s] for s in w.able]
        return [
            f"In this scene I can {', '.join([*(['pick up', 'place'] if w.objects else []), 'move', *skills])}.",
            "Write or speak normally, click an object, or steer me with your hand.",
            "You can also ask me why I refused something.",
        ]
    if what == "what are you holding":
        return [f"I am holding the {state.holding}." if state.holding else "My hand is empty."]
    if what == "what do you see":
        out = [
            (
                f"On the table I know: {', '.join(_names(w))}."
                if rb.sight is None
                else (
                    f"With my camera I have found: {', '.join(seen)}."
                    if seen
                    else "I have not found anything with my camera yet. Say: scan the table."
                )
            )
        ]
        if sizes:
            o = min(sizes, key=sizes.get)
            out.append(f"The {o} is closest to the {zone}, {sizes[o]*100:.1f} cm away.")
        return out
    if what == "what are you doing":
        if busy and memory.last:
            return [
                f"Right now: {memory.last['reason'].split('. ')[0].rstrip('.')}.",
                f"I am {gap*100:.1f} cm away from the {zone}.",
            ]
        return (
            ["I am following you."]
            if following
            else ["Nothing at the moment. I am waiting for you."]
        )
    if what == "how far":
        if named in (None, "vessel") and (named or not re.search(r"\bfrom\b|\bto\b", english)):
            return [
                f"I am {gap*100:.1f} cm away from the {zone}.",
                f"I never plan a path closer than {C.VESSEL_MARGIN*100:g} cm.",
            ]
        p = state.objects.get(named) or _fixed(w, named) if named else None
        if p is None:
            return [
                f"I do not know which thing you mean. On the table I know: {', '.join(_names(w))}."
            ]
        if named in state.objects and named not in seen:
            return [f"I have not found the {named} with my camera. Say: scan the table."]
        p = (*p[:2], p[2] if named in state.objects else 0.0)
        return (
            [f"The {named} is in my hand."]
            if named == state.holding
            else [f"My hand is {math.dist(p, tcp)*100:.1f} cm away from the {w.tell(named)}."]
        )
    if what == "where":
        return (_spot(w, state, named) if named else []) or [
            f"I do not know which thing you mean. On the table I know: {', '.join(_names(w))}."
        ]
    if what == "why did you stop":
        said = {
            "open palm": "I saw your open palm, so I froze at once.",
            "voice": "I heard your voice command, so I froze at once.",
            "stop button": "You pressed the red button, so I froze at once.",
            "stop command": "You wrote it, so I froze at once.",
            "camera": "The camera picture was lost while it was watching for your palm, so I froze to be safe.",
            "runtime guard": f"My own guard measured that I was too close to the {zone}, so it froze me.",
        }.get(memory.stop or "")
        return (
            [said, "That goes directly to the motors. The language model is not asked."]
            if said
            else ["Nobody has interrupted me in this scene."]
        )
    if what == "why did you go around":
        way = (memory.last or {}).get("detour")
        return (
            [
                "I tried the direct way first, and my check found a problem:",
                way,
                "So I took a longer way that is safe.",
            ]
            if way
            else ["The last way was the direct one. It was already safe."]
        )
    if what == "why did you refuse":
        r = memory.refused
        if not r:
            return ["I have not refused anything in this scene."]
        bad = next((c["name"] for c in r["checks"] if not c["ok"]), None)
        out = [f"You asked for: {r['text']}", r["reason"]]
        return (
            out
            + ([f"It did not get past the check '{bad}'."] if bad else [])
            + [
                "That check is plain code with fixed limits. The language model cannot change its answer."
            ]
            * (r["decision"] == "refuse")
        )
    if what == "who are you":
        return [
            (
                "I am a simulated robot arm with five joints, a gripper and a small camera."
                if w.camera
                else "I am a simulated robot arm with five joints and a gripper."
            ),
            "A language model reads your words. Whether I may move is decided by separate safety code.",
        ]
    if what == "how do you decide":
        return [
            "Your words become a small JSON command. Then five checks look at it: is the action allowed, does it match your words, do the object and place exist, is it within reach, and is the whole path free.",
            "I only move when all five say yes.",
        ]
    if what == "is it safe":
        return [
            "This is only a simulation, so nobody can get hurt.",
            f"Every path is measured before I move. In this scene I have never been closer than {min(mission.closest, gap)*100:.1f} cm to the {zone}.",
        ]
    if what == "how are you":
        return [
            (
                "I am frozen. Hold a thumbs up to the webcam, or hold the button, for one second. Then I can go on."
                if stopped
                else "All five joints are working. I am ready."
            )
        ]
    if what == "what is left to do":
        left = [g.text for g, d in zip(w.goals, mission.done) if not d]
        return [f"Still to do: {'; '.join(left)}." if left else "Everything is done."]
    if what == "how do i use my hand":
        return [
            "Choose 'Your hand' below and hold one hand inside the white frame. I follow it.",
            "Pinch to take something, open your fingers to let go. A wide open palm freezes me, and a thumbs up held for one second lets me go on.",
        ]
    if what == "how did it go":
        return memory.report or ["I have not finished a job in this scene yet."]
    return [
        {
            "thank you": "You are welcome.",
            "hello": "Hello! Ask me something, or give me a job.",
            "are you real": "No. I am a simulation of a robot arm, and not a medical device.",
            "which languages do you speak": "English, French, Spanish and Hindi. You can choose at the top right.",
        }.get(
            what,
            "I cannot answer that. I only talk about what I can measure here: what is on the table, where it is, how far away it is, what I did and why I refused.",
        )
    ]


def report(results: list[dict], seconds: float, closest: float, world) -> list[str]:
    """After a job: the numbers that were measured while it ran, in all of its steps."""
    out, last = [], {r.get("kind"): r for r in results}
    lines, tunes = [r for r in results if r.get("mean_mm") is not None], [
        r for r in results if r.get("kind") == "play"
    ]
    if lines:
        out.append(
            f"The line is on average {sum(r['mean_mm'] for r in lines) / len(lines):.1f} mm away from the plan, and {max(r['max_mm'] for r in lines):.1f} mm at most."
        )
    if tunes:
        out.append(
            f"I hit {sum(r['right'] for r in tunes)} of {sum(r['of'] for r in tunes)} notes correctly."
        )
        out += [f"The rhythm was off by {max(r['off_ms'] for r in tunes)} ms at most."] * all(
            r["ok"] for r in tunes
        )
    if r := last.get("pour"):
        out.append(f"{r['count']} of {r['of']} pearls are in the glass.")
    if r := last.get("wipe"):
        out.append(f"{r['share']*100:.0f} percent of the spill is gone.")
    return [
        *out,
        f"Done in {seconds:.0f} seconds. My smallest distance to the {world.zone} was {closest*100:.1f} cm.",
    ]


# ---------------------------------------------------------------- short answers to the robot's
# own question
_AT = re.compile(r"x\s*=?\s*(-?\d+(?:\.\d+)?)\D+?y\s*=?\s*(-?\d+(?:\.\d+)?)")


def complete(cmd: Command, english: str, world, holding: str | None) -> str | None:
    """Fills the gap the robot asked about and returns the whole sentence, or None if the answer does not fit.

    The new sentence takes the normal way through parser and checker. Nothing is approved here."""
    t = re.sub(r"[.!?,]+", " ", normalise(english)).strip()
    t = re.sub(r"^((ok|okay|please|yes|well|then|the|a|an|with|in|on|at|to) )+", "", t)
    if not t or len(t.split()) > 6:
        return None
    named = [n for n, avoid in mentions(t, world.words).items() if not avoid]
    things, spots = [n for n in named if n in world.objects], [
        n for n in named if n in ("tray", "vessel") or n in world.spots or n in world.keys
    ]
    if not things:  # "the blue one"
        things = [o for o in world.objects if len(o.split()) > 1 and o.split()[0] in t.split()]
    new, at = cmd.model_dump(exclude_none=True), _AT.search(t)
    if cmd.action in ("pick", "place", "pick_and_place", "move"):
        if at:
            new["position_cm"] = dict(x=float(at.group(1)), y=float(at.group(2)))
        elif cmd.direction and not cmd.distance_cm and (n := re.search(r"\d+(?:\.\d+)?", t)):
            what = f"the {cmd.object} " if cmd.object else ""
            return f"move {what}{n.group()} cm {cmd.direction}"
        elif (
            cmd.action != "move"
            and things
            and (
                cmd.object not in world.objects
                or world.stack
                and cmd.target is None
                and things[0] != cmd.object
            )
        ):
            new["target" if cmd.object in world.objects else "object"] = things[0]
        elif spots or things:
            new["target"] = (spots or things)[0]
        else:
            return None
        if new["action"] == "place" and not holding:
            new["action"] = "pick_and_place"
    elif cmd.action in ("draw", "write") and things and things[0] in world.pens and cmd.object:
        new["tool"] = things[0]
    elif cmd.action in ("draw", "play"):
        new["object"] = next(
            (n for n in (SHAPES if cmd.action == "draw" else TUNES) if n.lower() in t), t
        )
    elif cmd.action == "write":
        new["object"] = english.strip(" .!?\"'")
    elif cmd.action == "press":
        new["object"] = (
            next(
                (
                    k
                    for k in sorted(world.keys, key=len, reverse=True)
                    if re.search(rf"\b{re.escape(k.lower())}\b", t)
                ),
                None,
            )
            or t
        )
    elif cmd.action == "look" and (spots or things):
        new["target"] = (spots or things)[0]
    else:
        return None
    try:
        return world.tell(sentence(Command.model_validate(new)))
    except ValueError:
        return None
