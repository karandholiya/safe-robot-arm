"""Every tunable number in one place, so the safety limits are easy to review."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCENE_XML = Path(__file__).resolve().parent / "assets" / "scene.xml"
# Models are large, so they live outside the repository and never reach git.
MODEL_DIR = Path(os.environ.get("SAFE_ARM_MODELS", Path.home() / ".safe-arm" / "models"))


def free_memory_gb() -> float:
    """Memory that programs can use right now. Unknown systems count as having enough."""
    if os.name != "nt":
        return 99.0
    import ctypes

    class Status(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [(n, ctypes.c_uint64) for n in ("total", "free", "a", "b", "c", "d", "e")]
    s = Status(size=ctypes.sizeof(Status))
    return s.free / 2**30 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)) else 99.0


# The library behind the language model can keep a second copy of all weights. Writing is then about 1.6 times
# faster, but the model needs 5.3 GB instead of 2.8 GB. A laptop that runs out of memory is far slower than that,
# so the free memory at the start decides. Both forms gave the same answer to all 100 test commands.
FAST_MODEL = os.environ.setdefault("CT2_PACKED_GEMM", "1" if free_memory_gb() > 6 else "0") != "0"

# --- arm geometry (a test checks these against the MuJoCo model) ---
SHOULDER_Z = 0.30
UPPER = 0.30
FORE = 0.28
HAND = 0.15

# --- workspace of the gripper tip, in metres ---
R_MIN, R_MAX = 0.17, 0.50
Z_MIN, Z_MAX = 0.010, 0.40
Y_ABS_MAX = 0.40
X_MIN = 0.0

# --- clearances, in metres ---
VESSEL_MARGIN = 0.015        # a planned path must stay at least this far away
GUARD_MARGIN = 0.005         # the runtime guard stops real motion at this distance
OBSTACLE_MARGIN = 0.002      # other objects and tray walls
MIN_OBJECT_SPACING = 0.065   # between a put-down point and another object

# --- motion ---
TRANSIT_Z = 0.16
GRASP_Z = 0.012
DETOUR_R = 0.19
HOME_POSE = (0.19, 0.0, 0.28)   # radius, angle, height. Room for a held needle in front of the vessel zone
MAX_JOINT_SPEED = 1.6           # rad/s, peak
CARRY_SPEED = 0.6                # fraction of full speed while holding something
PATH_STEP = 0.005               # spacing of path samples, metres
OPEN_EXTRA = 0.020              # how much wider than the object the gripper opens
MAX_OPEN = 0.080
SETTLE_TIME = 0.15
