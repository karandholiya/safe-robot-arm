"""Loads the MuJoCo scene and gives names to the things in it."""

from __future__ import annotations

import xml.etree.ElementTree as ET

import mujoco
import numpy as np

from . import config as C
from .boxes import box_distance
from .worlds import (
    LAB,
    OBJECTS,
    World,
)  # noqa: F401  (OBJECTS is used by the evaluation)

TRAY_GEOMS = ("tray_floor", "tray_w1", "tray_w2", "tray_w3", "tray_w4")
TRAY_FLOOR = 0.004
ARM_JOINTS = ("j1", "j2", "j3", "j4", "j5")
# The arm's own camera, on a bracket in front of the palm. Its housing is measured like every
# other part of the arm.
CAMERA = '<geom name="camera_box" class="link" type="box" pos="-0.034 0 0.062" size="0.011 0.014 0.011" mass="0.02" contype="0" conaffinity="0"/>'
MOVING_BODIES = ("turret", "upper", "fore", "wrist", "hand", "finger_l", "finger_r")


def scene_xml(world: World) -> str:
    """The same arm, table, tray and zone, with this scene's objects."""
    root = ET.parse(C.SCENE_XML).getroot()
    place = root.find("worldbody")
    gone = {*OBJECTS, *(() if world.tray else ("tray",))}
    for b in [b for b in place.findall("body") if b.get("name") in gone]:
        place.remove(b)
    place.extend(ET.fromstring(f"<x>{world.bodies}{world.fixtures}</x>"))
    if world.camera:
        root.find(".//body[@name='hand']").extend(ET.fromstring(f"<x>{CAMERA}</x>"))
    return ET.tostring(root, encoding="unicode")


class Scene:
    """Names, indices and geometry queries that work on any MjData."""

    def __init__(self, world: World = LAB) -> None:
        self.world, self.objects = world, world.objects
        self.model = (
            mujoco.MjModel.from_xml_string(scene_xml(world))
            if world.bodies or world.fixtures
            else mujoco.MjModel.from_xml_path(str(C.SCENE_XML))
        )
        m = self.model
        self.arm_q = np.array([m.joint(j).qposadr[0] for j in ARM_JOINTS])
        self.arm_v = np.array([m.joint(j).dofadr[0] for j in ARM_JOINTS])
        self.finger_q = np.array([m.joint(j).qposadr[0] for j in ("fl", "fr")])
        self.obj_q = {o: m.joint(f"{o}_free").qposadr[0] for o in self.objects}
        self.tcp = m.site("tcp").id
        self.zone = m.geom("vessel_zone").id
        self.tube = m.geom("vessel_tube").id
        self.pads = (m.geom("pad_l").id, m.geom("pad_r").id)
        bodies = {m.body(b).id for b in MOVING_BODIES}
        self.robot_geoms = [g for g in range(m.ngeom) if m.geom_bodyid[g] in bodies]
        self.obj_geoms = {o: [m.geom(g).id for g in s.geoms] for o, s in self.objects.items()}
        self.tray_geoms = [m.geom(g).id for g in TRAY_GEOMS] if world.tray else []
        self.solid = {n: [m.geom(g).id for g in gs] for n, gs in world.solid.items()}

    def new_data(self) -> mujoco.MjData:
        d = mujoco.MjData(self.model)
        mujoco.mj_forward(self.model, d)
        return d

    def min_distance(self, d, geoms_a, geoms_b, cutoff: float = 0.30) -> float:
        """Smallest gap between two groups of shapes (negative = overlapping)."""
        best = cutoff
        for a in geoms_a:
            for b in geoms_b:
                best = min(best, self.pair_distance(d, a, b, cutoff))
        return best

    def pair_distance(self, d, a: int, b: int, cutoff: float) -> float:
        m = self.model
        dist = mujoco.mj_geomDistance(m, d, a, b, cutoff, None)
        box = mujoco.mjtGeom.mjGEOM_BOX
        if dist <= 1e-9 and m.geom_type[a] == box and m.geom_type[b] == box:
            dist = box_distance(
                d.geom_xpos[a],
                d.geom_xmat[a].reshape(3, 3),
                m.geom_size[a],
                d.geom_xpos[b],
                d.geom_xmat[b].reshape(3, 3),
                m.geom_size[b],
            )
        return min(dist, cutoff)

    def vessel_distance(self, d, held: str | None = None) -> float:
        geoms = self.robot_geoms + (self.obj_geoms[held] if held else [])
        return self.min_distance(d, geoms, [self.zone])

    def object_pose(self, d, name: str) -> tuple[np.ndarray, float]:
        """Position and heading (rotation about vertical) of an object."""
        a = self.obj_q[name]
        w, x, y, z = d.qpos[a + 3 : a + 7]
        yaw = np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
        return d.qpos[a : a + 3].copy(), float(yaw)
