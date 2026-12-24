"""Runs plans on the simulated arm, one physics step at a time.

Every step looks at the stop latch first, so a stop takes effect within one
2 ms step. The language model has no route to this file.
"""
from __future__ import annotations

import math
import threading
from dataclasses import dataclass

import mujoco
import numpy as np

from . import config as C
from .kinematics import fk, ik, to_cyl
from .live import Live
from .planner import Grip, Move, Plan, Pose, RobotState, turned
from .scene import Scene
from .stop import StopLatch
from .watch import Watch
from .worlds import LAB, World


@dataclass
class Outcome:
    status: str          # done, stopped or failed
    reason: str = ""
    result: dict | None = None      # measured: how well a drawing, a tune or a pour went


class Robot:
    MONITOR_EVERY = 5    # physics steps between distance measurements (10 ms)

    def __init__(self, latch: StopLatch | None = None, guard: bool = True, world: World = LAB) -> None:
        self.latch = latch or StopLatch()
        self.guard = guard
        self.lock = threading.RLock()
        self.load(world)

    def load(self, world: World) -> None:
        """Changes the scene. Anything in progress is cancelled. A stop stays in force."""
        with self.lock:
            self._load(world)

    def _load(self, world: World) -> None:
        self.scene = Scene(world)
        # A position servo trails a moving target by (damping / stiffness) * speed.
        # Leading the command by that amount keeps the real path on the checked path.
        m, n = self.scene.model, len(self.scene.arm_v)
        self._lead = (-m.actuator_biasprm[:n, 2] + m.dof_damping[self.scene.arm_v]) / m.actuator_gainprm[:n, 0]
        self.reset()

    # ---- state ---------------------------------------------------------
    def reset(self) -> None:
        with self.lock:
            s = self.scene
            self.data = s.new_data()
            self.data.qpos[s.arm_q] = ik(*C.HOME_POSE, 0.0)
            self.data.qpos[s.finger_q] = 0.02
            self.data.ctrl[:5] = self.data.qpos[s.arm_q]
            self.data.ctrl[5:7] = 0.02
            mujoco.mj_forward(s.model, self.data)
            self.cmd_q = self.data.ctrl[:5].copy()
            self.width_cmd = 0.04
            self.plan: Plan | None = None
            self.outcome: Outcome | None = None
            self.steps = 0
            self._frozen = False
            self._carry: str | None = None
            self.live: Live | None = None
            self.watch, self.holding_now = Watch(s.world, s), None
            self.min_vessel = s.vessel_distance(self.data)
            self.vessel_now = self.min_vessel
            for _ in range(50):
                mujoco.mj_step(s.model, self.data)

    def _touching(self, name: str) -> bool:
        """True when both fingers press on the object. Nothing is ever glued to the gripper."""
        s, sides = self.scene, set()
        geoms = set(s.obj_geoms[name])
        for c in self.data.contact[: self.data.ncon]:
            pair = {c.geom1, c.geom2}
            if pair & geoms:
                sides |= pair & set(s.pads)
        return len(sides) == 2

    @property
    def holding(self) -> str | None:
        with self.lock:
            return next((o for o in self.scene.objects if self._touching(o)), None)

    def state(self) -> RobotState:
        with self.lock:
            q = self.cmd_q
            # In live control the arm may still be moving, so a plan must start from the commanded pose.
            x, y, z = fk(q) if self.live else self.data.site_xpos[self.scene.tcp]
            r, _ = to_cyl(x, y)
            objs = {}
            for o in self.scene.objects:
                p, yaw = self.scene.object_pose(self.data, o)
                objs[o] = (float(p[0]), float(p[1]), float(p[2]), yaw)
            w, tilt, held, slip = self.scene.world, math.pi - float(q[1] + q[2] + q[3]), self.holding, (0.0, 0.0)
            if held and w.skills and abs(tilt) < 0.02:
                slip = tuple(turned((objs[held][0] - x, objs[held][1] - y), float(q[4] - q[0])))
            return RobotState(Pose(float(r), float(q[0]), float(z), float(q[0] - q[4]), tilt if abs(tilt) > 0.02 else 0.0),
                              self.width_cmd, held, objs, self.scene.objects, w.stack, w.high, tuple(w.solid),
                              self.watch.facts(self.data) | dict(paper=self.watch.ink), w.tray_floor, slip)

    @property
    def busy(self) -> bool:
        return self.plan is not None

    # ---- live control ----------------------------------------------------
    def set_live(self, on: bool) -> bool:
        with self.lock:
            if on and self.latch.is_set():
                return False
            if on != (self.live is not None):
                self.live, self._live_i = (Live(self.scene) if on else None), 0
            return True

    def _steer(self) -> None:
        n = self.MONITOR_EVERY
        if self._live_i % n == 0:
            self._from = self.cmd_q
            self._to = self.cmd_q if self.live.paused else self.live.step(
                self.data.qpos, self.cmd_q, self.holding, {o: (*p[:3], y) for o in self.scene.objects
                                                           for p, y in [self.scene.object_pose(self.data, o)]})
        self._live_i += 1
        self.cmd_q = self._from + (self._to - self._from) * ((self._live_i - 1) % n + 1) / n
        if self.live.fist:                       # keys are pressed with closed fingers
            self.width_cmd = max(0.0, self.width_cmd - 0.16 * self.scene.model.opt.timestep)

    # ---- running a plan --------------------------------------------------
    def start(self, plan: Plan) -> bool:
        with self.lock:
            if self.latch.is_set() or self.plan is not None:
                return False
            self.plan, self.outcome, self._index = plan, None, -1
            self._live_i = 0
            if self.live:
                self.live.halt()
            self.min_vessel = self.scene.vessel_distance(self.data, self.holding)
            self.watch.begin()
            self._next()
            return True

    def _finish(self, status: str, reason: str = "") -> None:
        result = self.watch.finish(self.plan, self.data) if status == "done" and self.plan else None
        self.plan, self.outcome, self._carry = None, Outcome(status, reason, result), None

    def _next(self) -> None:
        self._index += 1
        if self._index >= len(self.plan.steps):
            self._finish("done")
            return
        step, self._t = self.plan.steps[self._index], 0.0
        self._step = step
        if isinstance(step, Move):
            self._carry = step.held
            # Start from the commanded angles, so there is never a jump.
            self._path = step.q.copy()
            travel = np.abs(np.diff(self._path, axis=0)).max(axis=1)
            self._s = np.concatenate([[0], np.cumsum(travel)])
            speed = C.MAX_JOINT_SPEED * (C.CARRY_SPEED if step.held else 1.0)
            self._dur = max(0.25, 1.875 * self._s[-1] / speed) if step.t is None else step.t[-1]
        else:
            self._dur = 0.45

    def _follow(self) -> None:
        dt = self.scene.model.opt.timestep
        self._t += dt
        step = self._step
        if isinstance(step, Move):
            if step.t is not None:                                 # drawing and music have their own timing
                s, by = min(self._t, self._dur), step.t
            else:
                u = min(1.0, self._t / self._dur)
                s, by = self._s[-1] * u**3 * (10 - 15 * u + 6 * u * u), self._s     # smooth start and stop
            self.cmd_q = np.array([np.interp(s, by, self._path[:, j]) for j in range(5)])
            if self._t >= self._dur + C.SETTLE_TIME:
                if step.held and not self._touching(step.held):
                    self._finish("failed", f"The {step.held} slipped out of the gripper.")
                    return
                self._next()
        else:
            goal = step.width
            start = self.width_cmd if self._t <= dt * 1.5 else self._w0
            self._w0 = start
            self.width_cmd = start + (goal - start) * min(1.0, self._t / 0.25)
            if self._t >= self._dur:
                self.width_cmd = goal
                if step.grasp and not self._touching(step.grasp):
                    self._finish("failed", f"The gripper closed but did not catch the {step.grasp}.")
                elif step.release and self._touching(step.release):
                    self._finish("failed", f"The {step.release} did not leave the gripper.")
                else:
                    self._next()

    def tick(self) -> None:
        """One 2 ms physics step."""
        with self.lock:
            s, before = self.scene, self.cmd_q
            if self.latch.is_set():
                if not self._frozen:
                    # Hold the measured position. The grip stays closed so nothing is dropped.
                    self.cmd_q = self.data.qpos[s.arm_q].copy()
                    self._frozen, self.live = True, None      # live control has to be switched on again
                    if self.plan is not None:
                        info = self.latch.info
                        self._finish("stopped", f"Stopped by {info.source if info else 'stop'}.")
            else:
                self._frozen = False
                if self.plan is not None:
                    self._follow()
                elif self.live is not None:
                    self._steer()
            speed = (self.cmd_q - before) / s.model.opt.timestep if self.plan is not None or self.live else 0.0
            self.data.ctrl[:5] = self.cmd_q + self._lead * speed
            self.data.ctrl[5:7] = self.width_cmd / 2
            mujoco.mj_step(s.model, self.data)
            self.steps += 1
            if self.steps % self.MONITOR_EVERY == 0:
                self.vessel_now = s.vessel_distance(self.data, self.holding if self.live else self._carry)
                if s.world.skills:
                    self.holding_now = self._carry or (self.holding if self.live else None)
                    self.watch.update(self)
                self.min_vessel = min(self.min_vessel, self.vessel_now)
                if self.guard and (self.plan is not None or self.live) and self.vessel_now < C.GUARD_MARGIN:
                    self.latch.trigger("runtime guard", "the arm came too close to the vessel zone")

    def run(self, plan: Plan, max_seconds: float = 180.0, on_tick=None) -> Outcome:
        """Runs a plan to the end, as fast as the computer can (tests and evaluation)."""
        if not self.start(plan):
            return Outcome("stopped" if self.latch.is_set() else "failed", "The robot is stopped or busy.")
        for i in range(int(max_seconds / self.scene.model.opt.timestep)):
            self.tick()
            if on_tick:
                on_tick(i)
            if self.outcome:
                break
        else:
            self._finish("failed", "The motion took too long.")
        out = self.outcome
        for _ in range(100):       # let things settle before anyone measures
            self.tick()
        return out
