"""The arm's own depth camera: finds the objects on the table in a picture instead of asking the simulator.

    picture with sensor noise  -  what the robot expects to see (itself, the table, fixed things)  =  loose objects

The robot knows its own joints, its own shape and the furniture. It does not know where the objects are.
The pictures come from a private copy of the simulation, so looking can never disturb the robot.
"""

from __future__ import annotations

import math
import queue
import threading
from dataclasses import dataclass
from typing import NamedTuple

import cv2
import mujoco
import numpy as np

from .kinematics import ik, wrap
from .scene import scene_xml

SIZE = (240, 320)  # rows, columns
FOV = 70.0  # degrees, top to bottom
LENS = f'<camera name="eye" pos="-0.034 0 0.076" xyaxes="0 -1 0 {-math.cos(math.radians(24)):.6f} 0 {math.sin(math.radians(24)):.6f}" fovy="{FOV}"/>'
# Metres, and share of the distance: about what small stereo cameras reach
DEPTH_NOISE, DEPTH_SCALE = 0.001, 0.004
LOST, COLOUR_NOISE = 0.05, 6.0  # share of pixels without a distance, and grey levels
# Metres nearer than expected: something lies there. Further away it is not measured.
STANDS_OUT, NEAR = 0.004, 0.7
# Share of the pixels that must agree before the robot believes what it sees
MATCH = 0.9
AWAY = -5.0  # metres: far below the floor, out of every picture

COLOURS = {
    "needle": (0.95, 0.72, 0.10),
    "gauze": (0.96, 0.96, 0.94),
    "clamp": (0.35, 0.37, 0.42),
    "vial": (0.20, 0.45, 0.85),
    "red pen": (0.85, 0.12, 0.12),
    "blue pen": (0.12, 0.25, 0.85),
    "green pen": (0.10, 0.60, 0.25),
    "black pen": (0.08, 0.08, 0.09),
    "cup": (0.92, 0.90, 0.84),
    "sponge": (0.93, 0.80, 0.15),
    "fuse": (0.85, 0.20, 0.15),
    "battery": (0.15, 0.55, 0.30),
    "crystal": (0.45, 0.35, 0.90),
    "red cube": (0.85, 0.15, 0.13),
    "blue cube": (0.13, 0.30, 0.85),
    "green cube": (0.15, 0.65, 0.28),
    "yellow cube": (0.95, 0.78, 0.12),
    "salmon": (0.95, 0.52, 0.30),
    "tuna": (0.72, 0.10, 0.16),
    "shrimp": (0.96, 0.78, 0.70),
    "roll": (0.10, 0.22, 0.14),
    "ruby": (0.80, 0.05, 0.20),
    "gold bar": (0.95, 0.72, 0.12),
    "emerald": (0.05, 0.65, 0.35),
    "idol": (0.62, 0.42, 0.20),
}


@dataclass
class Seen:
    name: str
    x: float
    y: float
    z: float
    yaw: float
    pixels: int
    # 1 means that the drawn guess covers exactly the same pixels as the real picture
    match: float


def rotate(v: np.ndarray, yaw: float) -> np.ndarray:
    c, s = math.cos(yaw), math.sin(yaw)
    return np.stack([c * v[..., 0] - s * v[..., 1], s * v[..., 0] + c * v[..., 1]], -1)


def quarter(a: float) -> float:
    return (a + math.pi / 4) % (math.pi / 2) - math.pi / 4


class Outline(NamedTuple):
    centre: np.ndarray  # of the smallest rectangle around it
    middle: np.ndarray  # of all its points
    turn: float
    long: bool  # clearly longer than wide
    top: float
    lean: np.ndarray  # which way it is heavier


def distance(lab: np.ndarray, c: np.ndarray) -> np.ndarray:
    """How different the colours are. Light and shadow change the brightness most, so it counts less."""
    return ((lab - c) ** 2 * np.float32([0.2, 1, 1])).sum(-1)


def outline(p: np.ndarray) -> Outline:
    """The shape of a cloud of points, seen from above."""
    p = p[~np.isnan(p[:, 0])]
    (cx, cy), (a, b), turn = cv2.minAreaRect(p[:, :2].astype(np.float32) * 1000)
    centre, middle = np.array([cx, cy]) / 1000, p[:, :2].mean(axis=0)
    return Outline(
        centre,
        middle,
        wrap(math.radians(turn + (90 if b > a else 0))),
        max(a, b) > 1.35 * min(a, b),
        float(np.percentile(p[:, 2], 80)),
        middle - centre,
    )


def agree(sightings: list[Seen]) -> dict[str, Seen]:
    """Many pictures, one answer for each thing: the place that most pictures agree on, and there the picture that fits best."""
    out = {}
    for name in {s.name for s in sightings}:
        mine = [s for s in sightings if s.name == name]
        close = lambda a: [s for s in mine if math.dist((s.x, s.y, s.z), (a.x, a.y, a.z)) < 0.01]
        out[name] = max(
            max((close(s) for s in mine), key=lambda g: sum(s.match - 0.7 for s in g)),
            key=lambda s: s.match,
        )
    return out


class Eye:
    """Not safe to share between threads: the drawing context belongs to the thread that made it."""

    def __init__(self, scene, seed: int | None = None) -> None:
        self.scene, w = scene, scene.world
        xml = scene_xml(w)
        i = xml.index('name="camera_box"')
        i = xml.rindex("<geom", 0, i)
        self.model = m = mujoco.MjModel.from_xml_string(xml[:i] + LENS + xml[i:])
        self.data, self.rng = mujoco.MjData(m), np.random.default_rng(seed)
        for name, geoms in scene.obj_geoms.items():
            for g in geoms:
                m.geom_rgba[g] = (*COLOURS[name], 1)
                m.geom_matid[g] = -1
        for g in (scene.zone,):
            m.geom_rgba[g, 3] = 0  # the red box is a rule, not a thing
        self.r = mujoco.Renderer(m, *SIZE)
        f = SIZE[0] / 2 / math.tan(math.radians(FOV / 2))
        v, u = np.mgrid[0 : SIZE[0], 0 : SIZE[1]]
        # Metres sideways for one metre ahead
        self.rays = np.stack(
            [(u + 0.5 - SIZE[1] / 2) / f, -(v + 0.5 - SIZE[0] / 2) / f, -np.ones(SIZE)], -1
        )
        self.cam = m.camera("eye").id
        # Which thing a drawn part belongs to; the last entry is for "nothing"
        self.owner = np.full(m.ngeom + 1, -1)
        for i, geoms in enumerate(scene.obj_geoms.values()):
            self.owner[list(geoms)] = i
        self.known = self._learn()

    def _learn(self) -> dict:
        """Every object is shown to the camera once: its colour, how its outline lies around its middle, and how high it is."""
        w, out, start = self.scene.world, {}, self.scene.new_data().qpos.copy()
        start[self.scene.arm_q] = ik(0.30, 0.6, w.high, 0.6)
        start[self.scene.finger_q] = 0.02
        for a in self.scene.obj_q.values():
            start[a + 2] = AWAY
        self.data.qpos[:] = start
        self._place()
        self.expected = self._shoot(True)
        ray = self.data.cam_xmat[self.cam].reshape(3, 3) @ self.rays[SIZE[0] // 4, SIZE[1] // 2]
        spot = (self.data.cam_xpos[self.cam] - ray * self.data.cam_xpos[self.cam][2] / ray[2])[:2]
        for i, name in enumerate(self.scene.objects):
            z = self.scene.objects[name].rest_z
            ids, points = self._imagine(start, {name: (*spot, z, 0.0)})
            b = outline(points[ids == i])
            # Its colour in this light
            light = cv2.cvtColor(self._shoot(False), cv2.COLOR_RGB2LAB)[ids == i]
            out[name] = dict(
                centre=rotate(b.centre - spot, -b.turn),
                turn=b.turn,
                long=b.long,
                top=b.top - z,
                lean=rotate(b.lean, -b.turn),
                size=1.2 * float(np.ptp(points[ids == i][:, :2], axis=0).max()),
                lab=np.median(light, axis=0).astype(np.float32),
            )
        return out

    def _place(self) -> None:
        """Only the positions, no forces: a picture needs nothing more, and this is much faster."""
        mujoco.mj_kinematics(self.model, self.data)
        mujoco.mj_comPos(self.model, self.data)
        mujoco.mj_camlight(self.model, self.data)

    def _shoot(self, depth: bool) -> np.ndarray:
        (self.r.enable_depth_rendering if depth else self.r.disable_depth_rendering)()
        self.r.update_scene(self.data, "eye")
        return self.r.render().copy()

    def picture(self, qpos: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(colour, measured distance, expected distance). Distances run along the camera's axis; lost pixels are 0."""
        d = self.data
        d.qpos[:] = qpos
        self._place()
        colour, depth = self._shoot(False), self._shoot(True)
        for a in self.scene.obj_q.values():  # the same view without the loose objects
            d.qpos[a + 2] = AWAY
        self._place()
        expected = self._shoot(True)
        depth = depth + self.rng.normal(0, 1, SIZE) * (DEPTH_NOISE + DEPTH_SCALE * depth)
        depth[self.rng.random(SIZE) < LOST] = 0
        return (
            np.clip(colour + self.rng.normal(0, COLOUR_NOISE, colour.shape), 0, 255).astype(
                np.uint8
            ),
            depth,
            expected,
        )

    def _pieces(self, qpos: np.ndarray) -> list[tuple[str, np.ndarray, np.ndarray]]:
        """The loose things in one picture, told apart by colour: (name, its pixels, the measured point behind every pixel)."""
        colour, depth, expected = self.picture(qpos)
        self.colour = colour
        self.expected = expected
        stands = self._stands(np.where(depth > 0, depth, 9.0))
        if not stands.any():
            return []
        points = self._points(depth)
        points[depth <= 0] = np.nan
        self.seen_lab = lab = cv2.cvtColor(
            cv2.GaussianBlur(colour, (3, 3), 0), cv2.COLOR_RGB2LAB
        ).astype(np.float32)
        who, best = np.zeros(SIZE, np.int32), np.full(SIZE, 1e9, np.float32)
        for i, c in enumerate(k["lab"] for k in self.known.values()):
            off = distance(lab, c)
            who[off < best], best = i, np.minimum(best, off)
        out = []
        for i, name in enumerate(self.scene.objects):
            count, label, stats, _ = cv2.connectedComponentsWithStats(
                ((who == i) & stands).astype(np.uint8), connectivity=8
            )
            if count < 2:
                continue
            k = 1 + int(stats[1:, cv2.CC_STAT_AREA].argmax())
            if stats[k, cv2.CC_STAT_AREA] < 40:
                continue
            # The biggest piece, and smaller ones close by: thin parts can come out broken
            mask = label == k
            near = (
                np.linalg.norm(
                    np.nan_to_num(points[..., :2], nan=9.0)
                    - np.nanmean(points[mask][:, :2], axis=0),
                    axis=-1,
                )
                < self.known[name]["size"]
            )
            for j in range(1, count):
                if j != k and stats[j, cv2.CC_STAT_AREA] >= 5 and near[label == j].mean() > 0.8:
                    mask |= label == j
            rows, cols = np.nonzero(mask)
            # Not cut off by the edge of the picture
            if (
                cols.min() > 1
                and rows.min() > 1
                and cols.max() < SIZE[1] - 2
                and rows.max() < SIZE[0] - 2
            ):
                out.append((name, mask, points))
        return out

    def _stands(self, depth: np.ndarray) -> np.ndarray:
        """The pixels that are clearly nearer than the empty table, more than the sensor's noise. Its own fingers do not count."""
        fingers = cv2.dilate((self.expected < 0.13).astype(np.uint8), np.ones((5, 5))) > 0
        up = (
            (depth > 0.03)
            & (depth < NEAR)
            & (depth < self.expected - STANDS_OUT - 2 * DEPTH_SCALE * depth)
            & ~fingers
        )
        # Single noisy pixels go away, and so do parts thinner than three pixels
        return cv2.medianBlur(up.astype(np.uint8), 5) > 0

    def _points(self, depth: np.ndarray) -> np.ndarray:
        return (
            self.data.cam_xpos[self.cam]
            + (self.rays * depth[..., None]) @ self.data.cam_xmat[self.cam].reshape(3, 3).T
        )

    def _imagine(self, qpos: np.ndarray, at: dict) -> tuple[np.ndarray, np.ndarray]:
        """What the camera would see if the things lay there: (number of the thing in every pixel or -1, points)."""
        d = self.data
        d.qpos[:] = qpos
        for name, a in self.scene.obj_q.items():
            x, y, z, yaw = at.get(name, (0, 0, AWAY, 0))
            d.qpos[a : a + 7] = (x, y, z, math.cos(yaw / 2), 0, 0, math.sin(yaw / 2))
        self._place()
        self.r.enable_segmentation_rendering()
        self.r.update_scene(d, "eye")
        ids = self.r.render()
        self.r.disable_segmentation_rendering()
        geom = np.where(ids[..., 1] == int(mujoco.mjtObj.mjOBJ_GEOM), ids[..., 0], -1)
        depth = self._shoot(True)
        # With the parts that are too flat or thin to stand out
        self.whole = self.owner[geom]
        return np.where(self._stands(depth), self.whole, -1), self._points(depth)

    def find(self, qpos: np.ndarray) -> list[Seen]:
        """What the camera finds with the arm at these joint angles. qpos is only used to draw the picture.

        First a guess from every outline. Then the guess is drawn and compared with the real picture, and moved until
        both agree. A thing that never agrees well enough (half hidden, or not what it seemed) is not reported.
        """
        real, at, back, order = {}, {}, {}, list(self.scene.objects)
        seen = None
        for name, mask, seen in self._pieces(qpos):
            k, b = self.known[name], outline(seen[mask])

            def guess(turn):
                yaw = wrap(turn - k["turn"])
                # A square looks the same after every quarter turn
                return (
                    *(b.centre - rotate(k["centre"], turn)),
                    b.top - k["top"],
                    yaw if k["long"] else quarter(yaw),
                )

            real[name], at[name], back[name] = (mask, b), guess(b.turn), guess(b.turn + math.pi)
        if not real:
            self.shown = self.colour
            return []

        # Long things can lie either way round: draw both and compare the colours
        if long := [n for n in real if self.known[n]["long"]]:
            looks = []
            for side in (at, back):
                self._imagine(qpos, side)
                looks.append(self.whole)
            for n in long:
                one, two = ((w == order.index(n)) for w in looks)
                # A near miss of a thin tip counts too
                off = cv2.erode(
                    np.sqrt(distance(self.seen_lab, self.known[n]["lab"])), np.ones((5, 5))
                )
                if (
                    (one & ~two).any()
                    and (two & ~one).any()
                    and off[two & ~one].mean() < off[one & ~two].mean()
                ):
                    at[n] = back[n]
        out: dict[str, Seen] = {}
        outlines: dict[str, np.ndarray] = {}
        for _ in range(4):
            ids, points = self._imagine(qpos, at)
            # The measured surface is where the drawn one is
            agrees = np.abs(np.nan_to_num(seen - points, nan=0.0)).max(-1) < 0.006
            for name, (label, _) in real.items():
                drawn = ids == order.index(name)
                # The shaded side of a thing can have the colour of another one
                mask = label | drawn & agrees
                match = float((drawn & mask).sum() / max(1, (drawn | mask).sum()))
                if name not in out or match > out[name].match:
                    out[name] = Seen(name, *map(float, at[name]), int(mask.sum()), match)
                    outlines[name] = mask
                if drawn.sum() < 20 or not (mask & ~np.isnan(seen[..., 0])).any():
                    continue
                b, g, (x, y, z, yaw) = outline(seen[mask]), outline(points[drawn]), at[name]
                dx, dy = b.middle - g.middle
                spin = quarter(b.turn - g.turn) if b.long == g.long else 0.0
                # Only pixels that have a distance
                rise = (seen[..., 2] - points[..., 2])[mask & drawn & ~np.isnan(seen[..., 0])]
                dz = np.median(rise) if len(rise) else b.top - g.top
                at[name] = (x + dx, y + dy, z + dz, wrap(yaw + (spin if abs(spin) < 0.35 else 0.0)))
        found = [s for s in out.values() if s.match > MATCH]
        # The picture with an outline around everything that was recognised
        self.shown = self.colour.copy()
        for s in found:
            edge, _ = cv2.findContours(
                outlines[s.name].astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            cv2.drawContours(self.shown, edge, -1, (60, 235, 170), 2)
        return found

    def close(self) -> None:
        self.r.close()


class Lookout:
    """Runs an Eye in its own thread, so that working out pictures never slows the robot down."""

    def __init__(self) -> None:
        self._jobs: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None
        self.sightings: list[Seen] = []
        self.names: list[str] = []  # what the newest picture shows
        self.jpeg, self.pictures, self.error = b"", 0, ""

    @property
    def busy(self) -> bool:
        return self._jobs.unfinished_tasks > 0

    def begin(self, scene) -> None:
        """A new scan. Old pictures no longer count."""
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="lookout", daemon=True)
            self._thread.start()
        self._jobs.put(scene)

    def look(self, qpos: np.ndarray) -> None:
        self._jobs.put(qpos)

    def close(self) -> None:
        if self._thread:
            self._jobs.put(None)
            self._thread.join(5)

    def _run(self) -> None:
        eye = None
        while (job := self._jobs.get()) is not None:
            try:
                if not isinstance(job, np.ndarray):
                    self.sightings, self.names, self.pictures, self.error, self.jpeg = (
                        [],
                        [],
                        0,
                        "",
                        b"",
                    )
                    if eye is None or eye.scene is not job:
                        if eye:
                            eye.close()
                        eye = None
                        eye = Eye(job)
                elif eye:
                    seen = eye.find(job)
                    self.sightings += seen
                    self.names, self.pictures = [s.name for s in seen], self.pictures + 1
                    self.jpeg = cv2.imencode(".jpg", eye.shown[:, :, ::-1])[1].tobytes()
            # For example a computer without 3D graphics: the robot says so and goes on
            except Exception as e:
                self.error = str(e) or type(e).__name__
            finally:
                self._jobs.task_done()
        if eye:
            eye.close()
