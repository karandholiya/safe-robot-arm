"""Webcam stop: an open palm sets the stop latch directly.

Runs in its own thread and imports nothing from the language side. If the camera
is switched on and then stops delivering pictures, that also stops the robot.
"""
from __future__ import annotations

import math
import threading
import time

from .config import MODEL_DIR
from .stop import StopLatch

HAND_MODEL = MODEL_DIR / "hand_landmarker.task"
FRAMES_NEEDED = 2          # pictures in a row, so one bad detection does not stop the robot
CAMERA_TIMEOUT = 1.0       # seconds without a picture before we stop
_FINGERS = ((5, 6, 8), (9, 10, 12), (13, 14, 16), (17, 18, 20))   # knuckle, middle joint, tip


def is_open_palm(p) -> bool:
    """p holds 21 (x, y, z) hand points. Four straight fingers and a thumb held away from the palm."""
    def d(a, b):
        return math.dist(p[a], p[b])

    size = d(0, 9)
    if size < 1e-6:
        return False
    straight = sum(d(tip, mcp) > 0.9 * (d(mcp, pip) + d(pip, tip)) and d(0, tip) > 1.25 * d(0, pip)
                   for mcp, pip, tip in _FINGERS)
    return straight == 4 and d(4, 5) > 0.45 * size


SPREAD = 0.95              # thumb tip to index tip, compared with the size of the hand


def is_spread_palm(p) -> bool:
    """The stop sign while steering by hand: an open palm with the thumb far from the index finger.

    People pinch with the other three fingers up. Opening that pinch a little looks like an
    open palm, but the thumb stays near the index finger.
    """
    return is_open_palm(p) and math.dist(p[4], p[8]) > SPREAD * math.dist(p[0], p[9])


class PalmDetector:
    """Picture in, 'is there an open palm' out."""

    def __init__(self) -> None:
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision

        self._mp, self._t = mp, 0
        # Passing the bytes avoids trouble with spaces in Windows paths.
        self._hands = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_buffer=HAND_MODEL.read_bytes()),
            running_mode=vision.RunningMode.VIDEO, num_hands=2, min_hand_detection_confidence=0.6))

    def __call__(self, rgb):
        h, w = rgb.shape[:2]
        self._t = max(self._t + 1, int(time.perf_counter() * 1000))
        found = self._hands.detect_for_video(self._mp.Image(self._mp.ImageFormat.SRGB, rgb), self._t)
        hands = [[(q.x * w, q.y * h, q.z * w) for q in hand] for hand in found.hand_landmarks]
        return any(is_open_palm(h) for h in hands), hands

    def close(self) -> None:
        self._hands.close()


class PalmWatcher:
    def __init__(self, latch: StopLatch, camera: int = 0, detector=None, open_camera=None) -> None:
        self.latch, self.camera = latch, camera
        self._make_detector = detector or PalmDetector
        self._open_camera = open_camera or self._webcam
        self._run = threading.Event()
        self._lock = threading.Lock()
        self._jpeg: bytes | None = None
        self.status, self.fps, self.palm, self.last_frame = "off", 0.0, False, 0.0
        self.process_ms = 0.0
        self.steering = False       # True while a hand steers the robot: then only a spread palm means stop
        self.on_hands = None        # optional: receives every picture's hand points for live control

    @staticmethod
    def _webcam(index: int):
        import cv2
        cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap

    def start(self) -> None:
        if self._run.is_set():
            return
        self._run.set()
        self.status, self.last_frame = "starting", time.perf_counter()
        threading.Thread(target=self._loop, name="palm", daemon=True).start()

    def stop(self) -> None:
        """Switching the camera off on purpose is not a fault, so it does not stop the robot."""
        self._run.clear()
        self.status, self.palm = "off", False
        self.latch.set_active("camera", False)
        self.latch.set_active("open palm", False)

    @property
    def jpeg(self) -> bytes | None:
        with self._lock:
            return self._jpeg

    def check_alive(self) -> None:
        """Called by another thread, so a frozen camera driver is noticed too."""
        if self._run.is_set() and self.status == "watching" and time.perf_counter() - self.last_frame > CAMERA_TIMEOUT:
            self._fault("the camera stopped sending pictures")

    def _fault(self, why: str) -> None:
        self.status = f"fault: {why}"
        self.latch.set_active("camera", True, why)

    def _loop(self) -> None:
        cap = detect = None
        try:
            cap = self._open_camera(self.camera)
            if not cap.isOpened():
                self._fault("the camera could not be opened")
                return
            detect = self._make_detector()
            seen, misses = 0, 0
            while self._run.is_set():
                ok, bgr = cap.read()
                if not ok:
                    if time.perf_counter() - self.last_frame > CAMERA_TIMEOUT:
                        self._fault("the camera stopped sending pictures")
                    time.sleep(0.02)
                    continue
                now = time.perf_counter()
                gap, self.last_frame = now - self.last_frame, now
                self.fps = 0.9 * self.fps + 0.1 / max(gap, 1e-3)
                if self.status != "watching":
                    self.status = "watching"
                    self.latch.set_active("camera", False)
                palm, hands = detect(bgr[:, :, ::-1].copy())
                if self.steering and hands:
                    palm = any(is_spread_palm(h) for h in hands)
                seen, misses = (seen + 1, 0) if palm else (0, misses + 1)
                if seen >= FRAMES_NEEDED:
                    self.palm = True
                    self.latch.set_active("open palm", True, "an open palm is still visible")
                elif misses >= 5 and self.palm:
                    self.palm = False                         # the latch itself stays set
                    self.latch.set_active("open palm", False)
                if self.on_hands:
                    self.on_hands(hands, bgr.shape[1], bgr.shape[0], palm or self.palm)
                self.process_ms = (time.perf_counter() - now) * 1000
                self._draw(bgr, hands, palm)
        except Exception as e:
            self._fault(f"{type(e).__name__}: {e}")
        finally:
            if cap is not None:
                cap.release()
            if detect is not None and hasattr(detect, "close"):
                detect.close()
            self._run.clear()
            with self._lock:
                self._jpeg = None

    def _draw(self, bgr, hands, palm) -> None:
        import cv2
        img = bgr.copy()
        colour = (40, 40, 230) if palm else (80, 200, 80)
        for hand in hands:
            for x, y, _ in hand:
                cv2.circle(img, (int(x), int(y)), 4, colour, -1)
        ok, buf = cv2.imencode(".jpg", cv2.flip(img, 1), [cv2.IMWRITE_JPEG_QUALITY, 75])
        if ok:
            with self._lock:
                self._jpeg = buf.tobytes()
