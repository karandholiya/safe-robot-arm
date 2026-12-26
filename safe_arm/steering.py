"""Live control: the arm follows a hand in front of the webcam, or the mouse. A part of System.

This only chooses the point to aim at and when to grab. Every small step on the way there is measured
in live.py, and every grab and put-down is a full plan from the safety checker.
"""

from __future__ import annotations

import math
import queue
import time

from .live import clamp_target
from .palm import HAND_MODEL

HAND_PULL, MOUSE_PULL = 0.055, 0.030  # metres


class Steering:
    def live(self, mode: str) -> tuple[bool, str]:
        """mode is "hand", "mouse" or "off"."""
        self.demo_id += 1
        self.pilot.reset()
        self.palm.steering = mode == "hand"
        if mode == "off":
            self.robot.set_live(False)
            self.mode = mode
            return True, ""
        if mode == "hand":
            if not HAND_MODEL.exists():
                return (
                    False,
                    "The hand tracking model is not installed. The README shows how to get it.",
                )
            self.palm.start()
        if not self.robot.set_live(True):
            return False, "The robot is stopped. Let it go on first."
        self.live_mode = self.mode = mode
        return True, ""

    def aim(self, x: float, y: float) -> None:
        live = self.robot.live
        if live:
            live.aim(
                *clamp_target(
                    *self._pull(x, y, HAND_PULL if self.live_mode == "hand" else MOUSE_PULL)
                )
            )

    def _pull(self, x: float, y: float, radius: float) -> tuple[float, float]:
        """Aim help: near something useful, the aim locks onto its centre. The safety filter comes after this."""
        st, w = self.robot.state(), self.world
        # It takes a little more to leave a place than to find it
        stay = 0.015
        if not st.holding:
            places = {o: p[:2] for o, p in st.objects.items()} | {
                k: v[:2] for k, v in w.keys.items()
            }
            stay = 0.004 if len(w.keys) > 2 else stay
        elif st.holding in w.pens:
            places = {st.holding: w.homes[st.holding]}
        else:
            places = dict(w.spots) | (
                {o: p[:2] for o, p in st.objects.items() if o != st.holding} if w.stack else {}
            )
        far = {
            n: math.hypot(p[0] - x, p[1] - y) - (stay if n == self._locked else 0)
            for n, p in places.items()
        }
        best = min(far, key=far.get, default=None)
        self._locked = best if best is not None and far[best] < radius else None
        return places[self._locked] if self._locked else (x, y)

    def _hands(self, hands, width, height, palm) -> None:
        """Called by the camera thread for every picture, so it must stay quick."""
        if self.robot.live is None or self.live_mode != "hand":
            return
        if self.palm.sign.up:  # a sign, not steering
            self.pilot.rest()
            self.hand_seen = True
            return
        point, event = self.pilot.update(hands, width, height, palm)
        self.hand_seen = point is not None
        if point:
            self.aim(*point)
        if event and self.press(event == "grab"):
            event = None
        if event:
            try:
                self._grabs.put_nowait((event, self.latch.count))
            except queue.Full:
                pass

    def _grab_worker(self) -> None:
        while self._alive.is_set():
            try:
                event, stops = self._grabs.get(timeout=0.3)
            except queue.Empty:
                continue
            if self.latch.count != stops:
                continue
            d = self.grab(event)
            if (
                event == "release"
                and d.get("decision") == "refuse"
                and d["checks"][-1]["name"] == "Whole path"
            ):
                self._let_go_later(stops)

    def _let_go_later(self, stops: int) -> None:
        """The way from here was refused, and your fingers are open. One more try from the place you point at."""
        goal, end = self._choice()[0], time.time() + 6
        while (
            time.time() < end
            and self.latch.count == stops
            and not self.pilot.closed
            and not self.robot.busy
            and self.robot.holding
        ):
            live = self.robot.live
            if live is None or self._choice()[0] != goal:
                return
            if live.target and math.dist(self.robot.state().pose.xyz[:2], live.target) < 0.01:
                self.grab("release")
                return
            time.sleep(0.05)

    def press(self, down: bool) -> bool:
        """A pinch or a mouse button. With a pen over the paper it draws, over a key it plays. False: something else is meant."""
        live, w = self.robot.live, self.world
        if live is None or self.robot.busy or live.target is None:
            return False
        held = self.robot.holding
        if held in w.pens:
            before = len(live.lines)
            live.pen(down)
            return not down or len(live.lines) > before
        key = self._key_at(live.target) if held is None else None
        if key and down:
            live.strikes.append(key)
        return key is not None

    def _key_at(self, p) -> str | None:
        k = min(self.world.keys, key=lambda n: math.dist(self.world.keys[n][:2], p), default=None)
        return k if k and math.dist(self.world.keys[k][:2], p) < 0.012 else None

    def grab(self, event: str = "toggle") -> dict:
        """Picks up what is below the gripper, or puts down what it holds. Always a full checked plan."""
        st, w = self.robot.state(), self.world
        if self.robot.live is None or self.robot.busy:
            return {}
        # A pen stays in the hand until you pinch over its stand; everything else is let go by
        # opening the fingers.
        if st.holding in w.pens:
            if event == "release":
                return {}
        elif (event == "grab" and st.holding) or (event == "release" and not st.holding):
            return {}
        action, _ = self._choice()
        return (
            self.act(action)
            if action
            else self._say("Nothing to grab here. Aim at an object first.")
        )

    def _choice(self) -> tuple[dict | None, str]:
        """What a grab or a release would do now, and the words for it. The page shows exactly this."""
        st, w, live = self.robot.state(), self.world, self.robot.live
        # Where you aim, not where the arm has got to
        x, y = live.target if live and live.target else st.pose.xyz[:2]
        if not st.holding:
            if key := self._key_at((x, y)):
                return dict(action="press", object=key), (
                    f"hit the {key}"
                    if key == "drum"
                    else f"ring the {key}" if key == "bell" else f"play {key}"
                )
            near = sorted(
                (round(math.hypot(p[0] - x, p[1] - y), 2), -p[2], o) for o, p in st.objects.items()
            )
            if not near or near[0][0] > 0.05:
                return None, ""
            return dict(action="pick", object=near[0][2]), f"grab the {near[0][2]}"
        base = dict(action="pick_and_place", object=st.holding)
        if st.holding in w.pens:
            if math.dist((x, y), w.homes[st.holding]) < 0.055:
                return base | dict(target="tray"), f"put it back {w.place('tray')}"
            a, b, c, d = w.paper
            return None, "draw" if a < x < b and c < y < d else ""
        if st.holding in w.pours[:1] and math.dist((x, y), w.glass[:2]) < 0.07:
            return dict(action="pour"), "pour the pearls"
        rest = sorted(
            (math.hypot(p[0] - x, p[1] - y), -p[2], o)
            for o, p in st.objects.items()
            if o != st.holding
        )
        spot = min(
            ((math.hypot(sx - x, sy - y), n) for n, (sx, sy) in w.spots.items()), default=(9, "")
        )
        if w.stack and rest[0][0] < 0.045:
            under = min((r for r in rest if r[0] < rest[0][0] + 0.02), key=lambda r: r[1])[2]
            return base | dict(target=under), f"put it on the {under}"
        if spot[0] < 0.06:
            return base | dict(target=spot[1]), f"put it {w.place(spot[1])}"
        a, b, c, d = w.tray_box
        if (w.tray or w.upright) and a - 0.05 < x < b + 0.05 and c - 0.05 < y < d + 0.05:
            return base | dict(target="tray"), f"put it {w.place('tray')}"
        return base | dict(position_cm=dict(x=round(x * 100), y=round(y * 100))), "put it down here"
