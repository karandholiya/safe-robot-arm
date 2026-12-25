"""Distances decide safety, so they are checked against an independent calculation."""

import mujoco
import numpy as np

from safe_arm import config as C
from safe_arm.kinematics import ik
from safe_arm.scene import Scene


def _surface(m, d, g, n, rng):
    size, kind = m.geom_size[g], m.geom_type[g]
    if kind == mujoco.mjtGeom.mjGEOM_BOX:
        p = rng.uniform(-1, 1, (n, 3))
        p[np.arange(n), rng.integers(0, 3, n)] = rng.choice([-1, 1], n)
        p *= size
    else:  # cylinders, and the straight part of capsules
        a = rng.uniform(0, 2 * np.pi, n)
        p = np.c_[size[0] * np.cos(a), size[0] * np.sin(a), rng.uniform(-1, 1, n) * size[1]]
    return d.geom_xpos[g] + p @ d.geom_xmat[g].reshape(3, 3).T


def test_vessel_distance_matches_sampled_points():
    s, rng = Scene(), np.random.default_rng(1)
    m, d = s.model, s.new_data()
    centre, half = m.geom_pos[s.zone], m.geom_size[s.zone]
    for _ in range(400):
        d.qpos[s.arm_q] = ik(
            rng.uniform(C.R_MIN, C.R_MAX),
            rng.uniform(-1.3, 1.3),
            rng.uniform(C.Z_MIN, C.Z_MAX),
            rng.uniform(-1.5, 1.5),
        )
        mujoco.mj_forward(m, d)
        for g in s.robot_geoms:
            pts = np.abs(_surface(m, d, g, 200, rng) - centre) - half
            sampled = np.linalg.norm(np.maximum(pts, 0), axis=1).min()
            got = s.pair_distance(d, g, s.zone, 5.0)
            name = m.geom(g).name
            assert got <= sampled + 1e-6, f"{name}: reports more room than there is"
            if sampled > 0:
                assert got > sampled - 0.035, f"{name}: false alarm ({got:.3f} vs {sampled:.3f})"
