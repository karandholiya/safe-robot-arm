"""Turns on the webcam and microphone for a few seconds. Nothing is saved.

    python scripts/device_check.py [camera number]
Hold up an open palm during the test to see whether it is detected.
"""

import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from safe_arm.palm import PalmWatcher
from safe_arm.stop import StopLatch

latch = StopLatch()
w = PalmWatcher(latch, int(sys.argv[1]) if len(sys.argv) > 1 else 0)
t0 = time.time()
w.start()
while time.time() - t0 < 15 and w.status == "starting":
    time.sleep(0.05)
print("camera:", w.status, f"after {time.time()-t0:.1f} s")
time.sleep(5)
size = len(w.jpeg or b"")
print(
    f"  {w.fps:.0f} pictures/s, {w.process_ms:.0f} ms to process each, picture {size/1000:.0f} kB, palm now={w.palm}, stopped={latch.is_set()} {latch.info or ''}"
)
w.stop()
import sounddevice as sd

rec = sd.rec(int(16000 * 2), samplerate=16000, channels=1, dtype="float32")
sd.wait()
print(
    f"microphone: {len(rec)} samples, average level {np.sqrt((rec**2).mean()):.5f}, peak {np.abs(rec).max():.4f}"
)
