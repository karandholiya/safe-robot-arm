"""Webcam stop: an open palm sets the stop latch directly. A thumbs up, held for a second, is the way back.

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
FRAMES_NEEDED = 2  # pictures in a row, so one bad detection does not stop the robot
CAMERA_TIMEOUT = 1.0  # seconds without a picture before we stop
# Left, right, top, bottom: as large as pinch and stop palm still allow at its edges
AREA = (0.12, 0.88, 0.16, 0.82)
_FINGERS = ((5, 6, 8), (9, 10, 12), (13, 14, 16), (17, 18, 20))  # knuckle, middle joint, tip


def is_open_palm(p, picture: tuple = ()) -> bool:
    """p holds 21 (x, y, z) hand points. Four straight fingers and a thumb held away from the palm.

    The detector only guesses points outside the picture (width, height), usually too close to the hand.
    So one or two fingers that end out there do not have to look straight.
    A perfectly straight finger reaches about 1.35 where 1.18 is asked for, a relaxed one about 1.1.
    """

    def d(a, b):
        return math.dist(p[a], p[b])

    size = d(0, 9)
    if size < 1e-6:
        return False
    straight = [
        d(tip, mcp) > 0.86 * (d(mcp, pip) + d(pip, tip)) and d(0, tip) > 1.18 * d(0, pip)
        for mcp, pip, tip in _FINGERS
    ]
    unseen = [
        bool(picture) and not (0 <= p[tip][0] <= picture[0] and 0 <= p[tip][1] <= picture[1])
        for *_, tip in _FINGERS
    ]
    return (
        all(a or b for a, b in zip(straight, unseen))
        and sum(straight) >= 2
        and d(4, 5) > 0.45 * size
    )


SPREAD = 0.95  # thumb tip to index tip, compared with the size of the hand
FAN = 1.25  # outer fingertips apart, compared with the outer knuckles
HOLD = 0.5  # seconds an unclear open hand must last to count as stop
# Seconds after a pinch or a thumbs up in which opening the hand is not yet a stop sign
AFTER_PINCH = 0.7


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
    return (
        is_spread_palm(p, picture)
        and math.dist(p[8], p[20]) > FAN * knuckles
        and math.dist(p[0][:2], p[9][:2]) > knuckles
    )


class SteeringStop:
    """Decides whether a steering hand means stop. A clear sign counts at once, an unclear one must last."""

    def __init__(self) -> None:
        self.pinched, self.since = -9.0, None

    def update(self, hands, now: float, picture: tuple = ()) -> bool:
        if any(math.dist(h[4], h[8]) < 0.35 * hand_size(h) or is_thumbs_up(h) for h in hands):
            self.pinched = now
        if not any(is_spread_palm(h, picture) for h in hands):
            self.since = None
            return False
        if self.since is None:
            self.since = now
        clear = any(is_clear_stop(h, picture) for h in hands) and now - self.pinched > AFTER_PINCH
        return clear or now - self.since >= HOLD


def is_thumbs_up(p) -> bool:
    """A fist with a straight thumb that points up and stands well above the rest of the hand."""
    d = lambda a, b: math.dist(p[a], p[b])
    folded = all(d(tip, 0) < d(pip, 0) for _, pip, tip in _FINGERS)
    # The thumb lies in the picture, where depth is only a guess
    a, b, c = (p[i][:2] for i in (2, 3, 4))
    straight = math.dist(a, c) > 0.9 * (math.dist(a, b) + math.dist(b, c))
    # The picture's y runs downwards
    up, side = a[1] - c[1], abs(c[0] - a[0])
    rest = min(q[1] for i, q in enumerate(p) if i not in (3, 4))
    return folded and straight and up > 1.2 * side and rest - c[1] > 0.35 * hand_size(p)


THUMB = 1.0  # seconds a thumbs up must be held


class ThumbSign:
    """Going on after a stop must be deliberate. The sign has to begin after the stop, with no stop palm in sight, and be held."""

    def __init__(self) -> None:
        self.up, self.progress, self._since, self._gone, self._fresh = False, 0.0, None, 0, True

    def restart(self) -> None:
        """A thumb that is already up does not count: it has to go down first."""
        self.progress, self._since, self._fresh = 0.0, None, False

    def update(self, hands, palm: bool, now: float) -> bool:
        """True once, when the sign has been held long enough."""
        self.up = not palm and any(is_thumbs_up(h) for h in hands)
        self._gone = 0 if self.up else self._gone + 1
        # One or two bad pictures do not break it
        if palm or self._gone > 2:
            self._since, self._fresh = None, True
        elif self.up and self._fresh and self._since is None:
            self._since = now
        self.progress = min(1.0, (now - self._since) / THUMB) if self._since is not None else 0.0
        if self.progress < 1:
            return False
        self.restart()
        return True


class PalmDetector:
    """Picture in, 'is there an open palm' out."""

    def __init__(self) -> None:
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision

        self._mp, self._t = mp, 0
        # Passing the bytes avoids trouble with spaces in Windows paths.
        self._hands = vision.HandLandmarker.create_from_options(
            vision.HandLandmarkerOptions(
                base_options=BaseOptions(model_asset_buffer=HAND_MODEL.read_bytes()),
                running_mode=vision.RunningMode.VIDEO,
                num_hands=2,
                min_hand_detection_confidence=0.6,
            )
        )

    def __call__(self, rgb):
        h, w = rgb.shape[:2]
        self._t = max(self._t + 1, int(time.perf_counter() * 1000))
        found = self._hands.detect_for_video(
            self._mp.Image(self._mp.ImageFormat.SRGB, rgb), self._t
        )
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
        # True while a hand steers the robot: then only a spread palm means stop
        self.steering = False
        # Optional: receives every picture's hand points for live control
        self.on_hands = None
        self.sign = ThumbSign()
        self.on_thumb = None  # optional: called when a thumbs up was held long enough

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
        self._thread = threading.Thread(
            target=self._loop, args=(self._turn, self._thread), name="palm", daemon=True
        )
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
        if (
            self._run.is_set()
            and self.status == "watching"
            and time.perf_counter() - self.last_frame > CAMERA_TIMEOUT
        ):
            self._fault("the camera stopped sending pictures")

    def _fault(self, why: str) -> None:
        self.status = f"fault: {why}"
        self.latch.set_active("camera", True, why)

    def _loop(self, turn: int, before: threading.Thread | None) -> None:
        cap = detect = None
        # False as soon as this camera run was switched off
        on = lambda: self._run.is_set() and self._turn == turn
        # A camera that nobody wants any more must not stop the robot
        fault = lambda why: on() and self._fault(why)
        if before:
            # The last run gives the camera back first
            before.join(5)
        try:
            cap = self._open_camera(self.camera)
            if not cap.isOpened():
                fault("the camera could not be opened")
                return
            detect = self._make_detector()
            seen, misses, rule, stops = 0, 0, SteeringStop(), self.latch.count
            self.sign = ThumbSign()
            while on():
                ok, bgr = cap.read()
                if not on():
                    break
                if not ok:
                    if time.perf_counter() - self.last_frame > CAMERA_TIMEOUT:
                        fault("the camera stopped sending pictures")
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
                    self.palm = False  # the latch itself stays set
                    self.latch.set_active("open palm", False)
                if stops != self.latch.count:
                    stops = self.latch.count
                    self.sign.restart()
                if self.sign.update(hands, palm or self.palm, now) and self.on_thumb:
                    self.on_thumb()
                if self.on_hands:
                    self.on_hands(hands, bgr.shape[1], bgr.shape[0], palm or self.palm)
                self.process_ms = (time.perf_counter() - now) * 1000
                self._draw(bgr, hands)
        except Exception as e:
            fault(f"{type(e).__name__}: {e}")
        finally:
            if cap is not None:
                cap.release()
            if detect is not None and hasattr(detect, "close"):
                detect.close()
            with self._lock:
                self._jpeg = None
            if self._turn == turn:
                # Switched off while the last picture was still being looked at
                if not self._run.is_set():
                    self.status, self.palm = "off", False
                    self.latch.set_active("open palm", False)
                self._run.clear()

    def _draw(self, bgr, hands) -> None:
        """Only what helps you: the area that covers the table, your two pinching fingertips, and how far a thumbs up has got."""
        import cv2

        img, white, dark = bgr.copy(), (255, 255, 255), (40, 40, 40)
        if self.steering:  # the part of the picture that covers the table
            h, w = img.shape[:2]
            l, r, t, b = int(AREA[0] * w), int(AREA[1] * w), int(AREA[2] * h), int(AREA[3] * h)
            for x, y, sx, sy in ((l, t, 1, 1), (r, t, -1, 1), (l, b, 1, -1), (r, b, -1, -1)):
                cv2.line(img, (x, y), (x + sx * 46, y), white, 3, cv2.LINE_AA)
                cv2.line(img, (x, y), (x, y + sy * 46), white, 3, cv2.LINE_AA)
        for hand in hands:
            thumb, finger = ((int(hand[k][0]), int(hand[k][1])) for k in (4, 8))
            # The picture is mirrored below, so the ring fills clockwise
            if is_thumbs_up(hand):
                cv2.ellipse(img, thumb, (26, 26), -90, 0, 360, dark, 7, cv2.LINE_AA)
                cv2.ellipse(
                    img,
                    thumb,
                    (26, 26),
                    -90,
                    0,
                    -360 * self.sign.progress,
                    (120, 220, 60),
                    5,
                    cv2.LINE_AA,
                )
            elif self.steering:
                cv2.line(img, thumb, finger, white, 2, cv2.LINE_AA)
                for tip in (thumb, finger):
                    cv2.circle(img, tip, 9, dark, -1, cv2.LINE_AA)
                    cv2.circle(img, tip, 7, white, -1, cv2.LINE_AA)
        ok, buf = cv2.imencode(".jpg", cv2.flip(img, 1), [cv2.IMWRITE_JPEG_QUALITY, 75])
        if ok:
            with self._lock:
                self._jpeg = buf.tobytes()
