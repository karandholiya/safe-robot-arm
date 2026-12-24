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
AREA = (0.12, 0.88, 0.16, 0.82)          # left, right, top, bottom: as large as pinch and stop palm still allow at its edges
BONES = ((0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11), (11, 12), (9, 13), (13, 14),
         (14, 15), (15, 16), (13, 17), (0, 17), (17, 18), (18, 19), (19, 20))
_FINGERS = ((5, 6, 8), (9, 10, 12), (13, 14, 16), (17, 18, 20))   # knuckle, middle joint, tip


def is_open_palm(p, picture: tuple = ()) -> bool:
    """p holds 21 (x, y, z) hand points. Four straight fingers and a thumb held away from the palm.

    The detector only guesses points outside the picture (width, height), usually too close to the hand.
    So one or two fingers that end out there do not have to look straight.
    """
    def d(a, b):
        return math.dist(p[a], p[b])

    size = d(0, 9)
    if size < 1e-6:
        return False
    straight = [d(tip, mcp) > 0.9 * (d(mcp, pip) + d(pip, tip)) and d(0, tip) > 1.25 * d(0, pip) for mcp, pip, tip in _FINGERS]
    unseen = [bool(picture) and not (0 <= p[tip][0] <= picture[0] and 0 <= p[tip][1] <= picture[1]) for *_, tip in _FINGERS]
    return all(a or b for a, b in zip(straight, unseen)) and sum(straight) >= 2 and d(4, 5) > 0.45 * size


SPREAD = 0.95              # thumb tip to index tip, compared with the size of the hand
FAN = 1.25                 # outer fingertips apart, compared with the outer knuckles
HOLD = 0.5                 # seconds an unclear open hand must last to count as stop
AFTER_PINCH = 0.7          # seconds after a pinch in which opening the hand first means "let go"


def hand_size(p) -> float:
    """Palm length. A hand tilted towards the camera looks short, but its knuckles stay wide."""
    return max(math.dist(p[0], p[9]), 1.3 * math.dist(p[5], p[17]), 1e-6)


def steering_point(p) -> tuple[float, float]:
    """Between the first two knuckles. They hardly move during a pinch, and thumb and little finger are equally far away."""
    return (p[5][0] + p[9][0]) / 2, (p[5][1] + p[9][1]) / 2


def is_spread_palm(p, picture: tuple = ()) -> bool:
    """While steering by hand: an open palm with the thumb far from the index finger.

    People pinch with the other three fingers up. Opening that pinch a little looks like an
    open palm, but the thumb stays near the index finger.
    """
    return is_open_palm(p, picture) and math.dist(p[4], p[8]) > SPREAD * hand_size(p)


def is_clear_stop(p, picture: tuple = ()) -> bool:
    """A spread palm that faces the camera with the fingers fanned out. Nobody does this by accident."""
    knuckles = math.dist(p[5], p[17])
    return is_spread_palm(p, picture) and math.dist(p[8], p[20]) > FAN * knuckles and math.dist(p[0][:2], p[9][:2]) > knuckles


class SteeringStop:
    """Decides whether a steering hand means stop. A clear sign counts at once, an unclear one must last."""

    def __init__(self) -> None:
        self.pinched, self.since = -9.0, None

    def update(self, hands, now: float, picture: tuple = ()) -> bool:
        if any(math.dist(h[4], h[8]) < 0.35 * hand_size(h) for h in hands):
            self.pinched = now
        if not any(is_spread_palm(h, picture) for h in hands):
            self.since = None
            return False
        if self.since is None:
            self.since = now
        clear = any(is_clear_stop(h, picture) for h in hands) and now - self.pinched > AFTER_PINCH
        return clear or now - self.since >= HOLD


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
        return any(is_open_palm(p, (w, h)) for p in hands), hands

    def close(self) -> None:
        self._hands.close()


class PalmWatcher:
    def __init__(self, latch: StopLatch, camera: int = 0, detector=None, open_camera=None) -> None:
        self.latch, self.camera = latch, camera
        self._make_detector = detector or PalmDetector
        self._open_camera = open_camera or self._webcam
        self._run = threading.Event()
        self._turn, self._thread = 0, None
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
        self._turn += 1
        self._thread = threading.Thread(target=self._loop, args=(self._turn, self._thread), name="palm", daemon=True)
        self._thread.start()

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

    def _loop(self, turn: int, before: threading.Thread | None) -> None:
        cap = detect = None
        on = lambda: self._run.is_set() and self._turn == turn        # false as soon as this camera run was switched off
        if before:
            before.join(5)                                            # the last run gives the camera back first
        try:
            cap = self._open_camera(self.camera)
            if not cap.isOpened():
                self._fault("the camera could not be opened")
                return
            detect = self._make_detector()
            seen, misses, rule = 0, 0, SteeringStop()
            while on():
                ok, bgr = cap.read()
                if not on():
                    break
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
                if not on():
                    break
                if self.steering and hands:
                    palm = rule.update(hands, now, (bgr.shape[1], bgr.shape[0]))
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
            with self._lock:
                self._jpeg = None
            if self._turn == turn:
                if not self._run.is_set():                # switched off while the last picture was still being looked at
                    self.status, self.palm = "off", False
                    self.latch.set_active("open palm", False)
                self._run.clear()

    def _draw(self, bgr, hands, palm) -> None:
        import cv2
        img = bgr.copy()
        colour = (40, 40, 230) if palm else (80, 200, 80)
        if self.steering:                         # the part of the picture that covers the table
            h, w = img.shape[:2]
            l, r, t, b = int(AREA[0] * w), int(AREA[1] * w), int(AREA[2] * h), int(AREA[3] * h)
            cv2.rectangle(img, (l, t), (r, b), (255, 255, 255), 1, cv2.LINE_AA)
            for x, y, sx, sy in ((l, t, 1, 1), (r, t, -1, 1), (l, b, 1, -1), (r, b, -1, -1)):       # strong corners
                cv2.line(img, (x, y), (x + sx * 34, y), (255, 255, 255), 4)
                cv2.line(img, (x, y), (x, y + sy * 34), (255, 255, 255), 4)
        for hand in hands:
            pt = [(int(x), int(y)) for x, y, _ in hand]
            for a, b in BONES:
                cv2.line(img, pt[a], pt[b], colour, 4, cv2.LINE_AA)
            for k in (4, 8):                      # the two fingers that pinch
                cv2.circle(img, pt[k], 11, (60, 200, 255), -1, cv2.LINE_AA)
            if self.steering:                     # the point that steers
                cv2.circle(img, tuple(int(c) for c in steering_point(hand)), 9, (255, 255, 255), 3, cv2.LINE_AA)
        ok, buf = cv2.imencode(".jpg", cv2.flip(img, 1), [cv2.IMWRITE_JPEG_QUALITY, 75])
        if ok:
            with self._lock:
                self._jpeg = buf.tobytes()
