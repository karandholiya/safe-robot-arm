"""Watches the simulation and writes down what really happened: ink on the paper,
keys that went down, pearls in the glass, how much of a spill is wiped away.

Like the mission, it reads the simulator and never the commands. A drawing that
missed the paper leaves no ink, and a key that was not pressed makes no sound.
"""

from __future__ import annotations

import math
import time

import numpy as np

INK_HEIGHT = 0.002  # the pen writes when its tip is this close to the paper
KEY_DOWN, KEY_UP = 0.004, 0.002
WIPE_HEIGHT = 0.004
CELL = 0.005


class Watch:
    def __init__(self, world, scene) -> None:
        self.world, self.scene, m = world, scene, scene.model
        self.ink: list[list] = []  # x, y, pen number, 1 where a new line starts
        self.ink_id = 1
        self._down: str | None = None  # the pen that is writing now
        self.notes: list[dict] = []
        self.keys = {k: m.joint(f"{_id(k)}_key").qposadr[0] for k in world.keys}
        self._pressed: set[str] = set()
        self.pearls = [m.body(b).id for b in range(m.nbody) if m.body(b).name.startswith("pearl_")]
        self.wet = self._spill() if world.spill else None
        self.wet0 = int(self.wet.sum()) if world.spill else 0
        # Finished plans that wanted something, with how well it went
        self.done: list[dict] = []
        self._mark = (0, 0)
        self._free = 0  # ink from free drawing since the last new sheet

    # ---- called every 10 ms by the robot ----
    def update(self, robot) -> None:
        d = robot.data
        if self.world.paper:
            self._ink(robot, d)
        for k, a in self.keys.items():
            depth = -d.qpos[a]
            if depth > KEY_DOWN and k not in self._pressed:
                self._pressed.add(k)
                self.notes.append(
                    dict(
                        id=len(self.notes) + 1,
                        key=k,
                        at=time.perf_counter(),
                        sim=robot.steps * self.scene.model.opt.timestep,
                    )
                )
            elif depth < KEY_UP:
                self._pressed.discard(k)
        if self.wet is not None and robot.holding_now in self.world.wipes:
            self._wipe(d, robot.holding_now)

    def _ink(self, robot, d) -> None:
        pen = robot.holding_now
        if pen not in self.world.pens:
            self._down = None
            return
        i = self.scene.model.body(pen).id
        x, y, z = d.xpos[i] + d.xmat[i].reshape(3, 3) @ np.array(
            [0, 0, -self.world.objects[pen].rest_z]
        )
        x0, x1, y0, y1 = self.world.paper
        if z > INK_HEIGHT or not (x0 < x < x1 and y0 < y < y1):
            self._down = None
            return
        fresh = self._down != pen
        if fresh or math.hypot(x - self.ink[-1][0], y - self.ink[-1][1]) > 0.0008:
            self.ink.append(
                [
                    round(float(x), 4),
                    round(float(y), 4),
                    list(self.world.pens).index(pen),
                    int(fresh),
                ]
            )
            if robot.live and robot.plan is None:
                self._free += 1
                if self._free == 80:  # about 7 cm of line: that is a drawing of your own
                    self.done.append(dict(kind="draw", name="your own", ok=True))
        self._down = pen

    # ---- a spill is a grid of small wet cells ----
    def _spill(self) -> np.ndarray:
        x0, x1, y0, y1 = self.world.spill
        nx, ny = round((x1 - x0) / CELL), round((y1 - y0) / CELL)
        u, v = np.meshgrid(
            (np.arange(nx) + 0.5) / nx * 2 - 1, (np.arange(ny) + 0.5) / ny * 2 - 1, indexing="ij"
        )
        a = np.arctan2(v, u)
        return np.hypot(u, v) < 0.80 + 0.10 * np.sin(3 * a + 1) + 0.07 * np.sin(5 * a)

    def _wipe(self, d, name) -> None:
        i, spec = self.scene.model.body(name).id, self.world.objects[name]
        p, R = d.xpos[i], d.xmat[i].reshape(3, 3)
        if p[2] - spec.rest_z > WIPE_HEIGHT or R[2, 2] < 0.98:
            return
        x0, _, y0, _ = self.world.spill
        nx, ny = self.wet.shape
        X, Y = np.meshgrid(
            x0 + (np.arange(nx) + 0.5) * CELL - p[0],
            y0 + (np.arange(ny) + 0.5) * CELL - p[1],
            indexing="ij",
        )
        half = self.scene.model.geom_size[self.scene.obj_geoms[name][0]]
        self.wet &= ~(
            (np.abs(X * R[0, 0] + Y * R[1, 0]) < half[0])
            & (np.abs(X * R[0, 1] + Y * R[1, 1]) < half[1])
        )

    # ---- counting ----
    def in_glass(self, d) -> int:
        """Pearls that lie inside the glass right now."""
        if not self.pearls or not self.world.glass:
            return 0
        x, y, r, h = self.world.glass
        p = d.xpos[self.pearls]
        return int(
            (
                (np.abs(p[:, 0] - x) < r)
                & (np.abs(p[:, 1] - y) < r)
                & (p[:, 2] < h)
                & (p[:, 2] > 0)
            ).sum()
        )

    def facts(self, d) -> dict:
        out = dict(done=self.done, ink=len(self.ink))
        if self.pearls:
            out |= dict(pearls=len(self.pearls), in_glass=self.in_glass(d))
        if self.wet is not None:
            out["wiped"] = round(1 - int(self.wet.sum()) / self.wet0, 3)
        if self.keys:
            out["pressed"] = {n["key"] for n in self.notes}
        return out

    def new_paper(self) -> None:
        self.ink, self._down, self._free = [], None, 0
        self.ink_id += 1

    # ---- did a plan do what it wanted? ----
    def begin(self) -> None:
        self._mark = (len(self.ink), len(self.notes))

    def finish(self, plan, d) -> dict | None:
        """Compares the finished plan with what was measured while it ran."""
        a = plan.about
        if not a:
            return None
        out = dict(kind=a["kind"], name=a.get("name", ""))
        if a["kind"] in ("draw", "write"):
            out |= self._compare_ink(a["lines"], [p for p in self.ink[self._mark[0] :]])
        elif a["kind"] == "play":
            out |= self._compare_notes(a["notes"], self.notes[self._mark[1] :])
        elif a["kind"] == "press":
            out["ok"] = any(n["key"] == a["name"] for n in self.notes[self._mark[1] :])
        elif a["kind"] == "pour":
            out |= dict(count=self.in_glass(d), of=len(self.pearls))
            out["ok"] = out["count"] >= 0.8 * out["of"]
        elif a["kind"] == "wipe":
            out["share"] = round(1 - int(self.wet.sum()) / self.wet0, 3)
            out["ok"] = out["share"] >= 0.9
        self.done.append(out)
        return out

    @staticmethod
    def _compare_ink(lines, ink) -> dict:
        """Average and largest distance from the wanted line to the ink that is really there."""
        if len(ink) < 2:
            return dict(ok=False, mean_mm=None, max_mm=None)
        want, real = np.concatenate(lines), np.array(ink)[:, :2]
        far = np.array([np.hypot(*(real - w).T).min() for w in want[::2]]) * 1000
        return dict(
            ok=bool(np.mean(far < 3) > 0.95),
            mean_mm=round(float(far.mean()), 2),
            max_mm=round(float(far.max()), 2),
        )

    @staticmethod
    def _compare_notes(want, got) -> dict:
        """The right keys in the right order, and how even the rhythm is."""
        right = sum(a[0] == b["key"] for a, b in zip(want, got)) if len(want) == len(got) else 0
        off = 0.0
        if right == len(want) and right > 1:
            late = np.array([b["sim"] - a[1] for a, b in zip(want, got)])
            off = float(np.abs(late - late.mean()).max() * 1000)
        return dict(ok=right == len(want), right=right, of=len(want), off_ms=round(off))


def _id(name: str) -> str:
    return name.replace(" ", "_").lower()
