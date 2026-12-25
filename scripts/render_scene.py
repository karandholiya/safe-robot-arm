"""Saves still pictures of the scene. Usage: python scripts/render_scene.py [folder]"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import mujoco
from PIL import Image

from safe_arm import config as C
from safe_arm.kinematics import ik
from safe_arm.scene import Scene

out = Path(sys.argv[1] if len(sys.argv) > 1 else C.ROOT / "docs" / "images")
out.mkdir(parents=True, exist_ok=True)
s = Scene()
d = s.new_data()
d.qpos[s.arm_q] = ik(*C.HOME_POSE, 0.0)
d.qpos[s.finger_q] = 0.03
mujoco.mj_forward(s.model, d)
with mujoco.Renderer(s.model, 720, 960) as r:
    for cam in ("main", "top"):
        r.update_scene(d, camera=cam)
        Image.fromarray(r.render()).save(out / f"scene_{cam}.png")
print("saved to", out)
