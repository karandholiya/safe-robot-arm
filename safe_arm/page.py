"""Everything the page shows, as plain data. A part of System. It only reads and never moves the robot."""

from __future__ import annotations

import functools
import time

import mujoco
import numpy as np

from . import config as C
from .languages import LANGS, names, say, text_of
from .palm import HAND_MODEL
from .rules import exact, parse_rules
from .voice import model_for
from .words import is_stop
from .worlds import WORLDS


@functools.lru_cache(300)
def _order(text: str, key: str):
    """What the words on a button mean, read without the language model."""
    w = WORLDS[key]
    return exact(text, w) or parse_rules(text, w.able)


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


class PageData:
    def scene(self) -> dict:
        """Every shape in the simulation, read from the model, so the page draws what is really checked."""
        m = self.robot.scene.model
        kinds = {
            int(getattr(mujoco.mjtGeom, f"mjGEOM_{k.upper()}")): k
            for k in ("box", "capsule", "cylinder", "sphere")
        }
        geoms = [
            dict(
                name=m.geom(g).name,
                kind=kinds[int(m.geom_type[g])],
                size=m.geom_size[g].tolist(),
                body=int(m.geom_bodyid[g]),
                pos=m.geom_pos[g].tolist(),
                quat=m.geom_quat[g].tolist(),
            )
            for g in range(m.ngeom)
            if int(m.geom_type[g]) in kinds
        ]
        return dict(
            bodies=[m.body(b).name for b in range(m.nbody)],
            geoms=geoms,
            reach=[C.R_MIN, C.R_MAX],
            y_max=C.Y_ABS_MAX,
            world=self.world_id,
            key=self.world.key,
            objects=list(self.world.objects),
            spots=self.world.spots,
            stack=self.world.stack,
            tray=self.world.tell("tray"),
            places={n: self.world.place(n) for n in ("tray", *self.world.spots)},
            zone=self.world.zone,
            tray_box=self.world.tray_box,
            skills=self.world.skills,
            camera=self.world.camera,
            paper=self.world.paper,
            pens=self.world.pens,
            keys={k: v[:3] for k, v in self.world.keys.items()},
            glass=self.world.glass,
            spill=self.world.spill,
            wipes=self.world.wipes,
        )

    def pose(self, paper: int = 0, ink: int = 0, note: int = 0) -> dict:
        """Small and quick: asked for about 30 times a second. It sends only the ink and the notes the page does not have yet."""
        rb, info = self.robot, self.latch.info
        with rb.lock:
            d = rb.data
            bodies = np.round(np.hstack([d.xpos, d.xquat]), 5).tolist()
            tcp, busy, held = d.site_xpos[rb.scene.tcp].round(4).tolist(), rb.busy, rb.holding
            looking = self.looking
            step = rb._step.label if busy else ""
            progress = (rb._index + 1) / (len(rb.plan.steps) + 1) if busy else 0
            gap, live = rb.vessel_now, rb.live
            aim = live.target if live else None
            hint = self._choice()[1] if live and not busy else ""
            w, more = rb.watch, {}
            if self.world.paper:
                ink = min(ink, len(w.ink)) if paper == w.ink_id else 0
                more |= dict(paper=w.ink_id, ink=w.ink[ink : ink + 400], ink_from=ink)
            if self.world.keys:
                more |= dict(notes=w.notes[max(0, min(note, len(w.notes))) :], note=len(w.notes))
            if w.wet is not None:
                more |= dict(wet=np.packbits(w.wet).tobytes().hex(), wet_size=w.wet.shape)
            if live and (live.lines or live.strikes):
                more |= dict(queue=len(live.lines) or len(live.strikes))
        return more | dict(
            t=time.perf_counter(),
            bodies=bodies,
            tcp=tcp,
            busy=busy or looking,
            looking=looking,
            holding=held,
            step="scan" if looking and not busy else step,
            progress=round(progress, 2),
            vessel_cm=round(gap * 100, 1),
            stopped=self.latch.is_set(),
            stop_source=info.source if info else "",
            palm=self.palm.palm,
            thinking=self.thinking,
            path=self.path_id,
            world=self.world_id,
            live=self.live_mode if live else "off",
            aim=aim,
            hint=hint,
            hint_text=_capital(say(hint, self.lang)),
            grip=(
                round(self.pilot.grip, 2)
                if live and self.live_mode == "hand" and self.pilot.point
                else None
            ),
            mode=self.mode,
            sign=round(self.palm.sign.progress, 2) if self.palm.status == "watching" else None,
            thumb=self.palm.sign.up,
            cheers=self.cheers,
            blocked=bool(live and live.blocked),
            hand=self.hand_seen,
            pinched=self.pilot.closed,
            demo=bool(self.demo_on and self.demo_on == self.demo_id),
        )

    def suggestions(self) -> list[str]:
        """Example commands for the buttons. Only what is still to do and possible now, plus one unsafe example."""
        st, w = self.robot.state(), self.world
        can = lambda text: self.pipeline.checker.useful(text, _order(text, w.key), st)
        if st.holding in w.pens:
            shown = ("Draw a star", "Write hello", "New paper", w.tell("Put it in the tray"))
            return [s for s in shown if can(s)]
        if st.holding:
            shown = [
                *["Pour the pearls into the glass"] * (st.holding in w.pours[:1]),
                *["Wipe the counter"] * (st.holding in w.wipes),
                *[w.tell("Put it in the tray")] * w.tray,
                *(f"Put it {w.place(s)}" for s in w.spots),
            ]
            return [*(s for s in shown if can(s)), "Go home"]
        *ideas, unsafe = w.ideas
        if not w.skills:  # the lab shows a clear, a vague and an unsafe example
            clear = next((s for s in w.wishes if can(s)), None)
            return [*filter(None, [clear]), *ideas[1:], unsafe, "Go home"]
        scan = ["Scan the table"] * ("scan" in w.able)
        if scan and self.robot.sight is not None and not self.robot.sight:
            # It knows nothing yet
            return [*scan, "Go home"]
        wanted = (*w.wishes, *ideas) if w.stack else (*ideas, *w.wishes)
        more = ("New paper",) * bool(w.paper)
        tasks = [s for s in dict.fromkeys((*wanted, *more)) if can(s)][: max(2, len(ideas))]
        # Two steps in one sentence: about two things, and with a free hand after the first
        thing = lambda text: _order(text, w.key).object
        one = next((s for s in tasks if not s.startswith("Pick up")), None)
        two = next((s for s in tasks if one and thing(s) != thing(one)), None)
        both = [f"{one}, then {two[0].lower()}{two[1:]}"] if two else []
        return [*tasks[:1], *both, *tasks[1:], unsafe, *scan, "Go home"]

    def questions(self) -> list[str]:
        """Two questions that fit this moment, as buttons."""
        m, w = self.memory, self.world
        now = (
            ["Why did you stop?"]
            if self.latch.is_set()
            else (
                ["Why did you refuse?"]
                if m.refused and m.refused is self.last
                else (["Why did you go around?"] if m.last and m.last["detour"] else [])
                + (["How did it go?"] if m.report else [])
            )
        )
        thing = next((o for o in w.objects if o != self.robot.holding), None)
        return [
            *now,
            "What can you do?",
            *([f"Where is the {thing}?"] if thing else ["What do you see?"]),
            "How do you decide?",
            "What is left to do?",
        ][:3]

    def _things(self) -> list[str]:
        w = self.world
        return [
            *w.objects,
            *w.spots,
            *w.keys,
            "tray",
            "vessel",
            w.tell("tray"),
            w.tell("vessel zone"),
            w.zone,
            "glass",
            "paper",
            "spill",
            "pearls",
        ]

    def snapshot(self) -> dict:
        rb, info = self.robot, self.latch.info
        with rb.lock:
            x, y, z = rb.data.site_xpos[rb.scene.tcp] * 100
            holding, busy = rb.holding, rb.busy
            step = rb._step.label if busy else ""
        w, mission = self.world, self.mission.as_dict(rb.steps * rb.scene.model.opt.timestep)
        return dict(
            stopped=self.latch.is_set(),
            stop_source=info.source if info else "",
            stop_detail=info.detail if info else "",
            busy=busy,
            step=step,
            thinking=self.thinking,
            holding=holding,
            gripper=[round(float(v), 1) for v in (x, y, z)],
            vessel_cm=round(rb.vessel_now * 100, 1),
            realtime=round(self.realtime, 2),
            model=(
                "loading"
                if self.loading
                else "language model" if self.pipeline.parser.model else "rules only"
            ),
            camera=dict(
                status=self.palm.status,
                palm=self.palm.palm,
                fps=round(self.palm.fps),
                available=HAND_MODEL.exists(),
            ),
            voice=dict(
                status=self.voice.status,
                level=round(self.voice.level, 4),
                text=self.voice.last_text,
                available=(model_for(self.lang) / "model.bin").exists(),
            ),
            sight=dict(
                on=rb.sight is not None,
                able="scan" in w.able,
                looking=self.looking,
                id=self.found_id,
                pictures=self.lookout.pictures,
                now=self.lookout.names if self.looking else [],
                found=[dict(name=o, **f) for o, f in self.found.items()],
                missing=self.missing,
            ),
            jobs=self.jobs
            and self.jobs | dict(texts=[say(s, self.lang) for s in self.jobs["texts"]]),
            suggest=[say(s, self.lang) for s in self.suggestions()],
            ask=[say(s, self.lang) for s in self.questions()],
            message=self.message and self.message | dict(text=say(self.message["text"], self.lang)),
            lang=self.lang,
            langs=LANGS,
            names=names(self._things(), self.lang),
            world=dict(
                key=w.key, title=text_of(w.title, self.lang), brief=text_of(w.brief, self.lang)
            ),
            worlds=[
                dict(
                    key=o.key,
                    title=text_of(o.title, self.lang),
                    short=text_of(o.key.capitalize(), self.lang),
                )
                for o in WORLDS.values()
            ],
            mission=mission
            | dict(goals=[g | dict(text=text_of(g["text"], self.lang)) for g in mission["goals"]]),
            last=self.shown(self.last),
            chat=[
                dict(
                    who=m["who"],
                    kind=m["kind"],
                    at=m["at"],
                    text=m["parts"][0] if m["who"] == "you" else self.words(*m["parts"]),
                    quiet=any(is_stop(say(p, self.lang)) for p in m["parts"]),
                )
                for m in list(self.chat)[-24:]
            ],
            log=[
                dict(
                    kind=e["kind"],
                    at=e["at"],
                    text=(f"\u201c{e['said']}\u201d \u2014 " if e["said"] else "")
                    + say(e["text"], self.lang),
                )
                for e in list(self.log)[:12]
            ],
        )
