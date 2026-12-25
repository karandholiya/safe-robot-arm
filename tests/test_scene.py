import mujoco
import numpy as np
import pytest

from safe_arm import config as C
from safe_arm.kinematics import Unreachable, fk, ik
from safe_arm.scene import OBJECTS, Scene


@pytest.fixture(scope="module")
def scene():
    return Scene()


def test_scene_has_everything(scene):
    for g in (
        "table",
        "vessel_zone",
        "vessel_tube",
        "tray_floor",
        "needle_hub",
        "gauze_pad",
        "pad_l",
        "pad_r",
    ):
        assert scene.model.geom(g).id >= 0


def test_ik_matches_mujoco_model(scene):
    """The maths and the simulated arm must agree, or every path check is wrong."""
    rng = np.random.default_rng(0)
    d = scene.new_data()
    for _ in range(300):
        r, th, z, yaw = rng.uniform([C.R_MIN, -1.5, C.Z_MIN, -1.5], [C.R_MAX, 1.5, C.Z_MAX, 1.5])
        q = ik(r, th, z, yaw)
        lo, hi = np.array([scene.model.joint(f"j{i}").range for i in range(1, 6)]).T
        assert np.all(q >= lo) and np.all(q <= hi)
        d.qpos[scene.arm_q] = q
        mujoco.mj_forward(scene.model, d)
        want = [r * np.cos(th), r * np.sin(th), z]
        np.testing.assert_allclose(d.site_xpos[scene.tcp], want, atol=1e-9)
        np.testing.assert_allclose(fk(q), want, atol=1e-9)
        R = d.site_xmat[scene.tcp].reshape(3, 3)
        np.testing.assert_allclose(R[:, 2], [0, 0, -1], atol=1e-9)  # points down
        np.testing.assert_allclose(R[:, 1], [-np.sin(yaw), np.cos(yaw), 0], atol=1e-9)


def test_unreachable_is_reported():
    with pytest.raises(Unreachable):
        ik(0.9, 0, 0.2, 0)


def test_objects_rest_still(scene):
    d = scene.new_data()
    d.qpos[scene.arm_q] = ik(*C.HOME_POSE, 0.0)
    before = {o: scene.object_pose(d, o)[0] for o in OBJECTS}
    d.ctrl[:5] = d.qpos[scene.arm_q]
    for _ in range(1000):
        mujoco.mj_step(scene.model, d)
    for o in OBJECTS:
        assert np.linalg.norm(scene.object_pose(d, o)[0] - before[o]) < 0.002


def test_vessel_distance(scene):
    d = scene.new_data()
    d.qpos[scene.arm_q] = ik(*C.HOME_POSE, 0.0)
    mujoco.mj_forward(scene.model, d)
    assert scene.vessel_distance(d) > C.VESSEL_MARGIN  # home is safe
    d.qpos[scene.arm_q] = ik(0.40, 0.0, 0.10, 0.0)
    mujoco.mj_forward(scene.model, d)
    assert scene.vessel_distance(d) < 0  # inside the zone
