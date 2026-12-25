"""Runs plans on the simulated arm, one physics step at a time.

Every step looks at the stop latch first, so a stop takes effect within one
2 ms step. The language model has no route to this file.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass

import mujoco
import numpy as np

from . import config as C
from .kinematics import ik
from .live import Live
from .planner import Grip, Move, Plan, RobotState, snapshot
from .scene import Scene
from .stop import StopLatch
from .watch import Watch
from .worlds import LAB, World

UNSEEN = -5.0  # metres: where the robot keeps things that its camera has not found


@dataclass
class Outcome:
    status: str  # done, stopped or failed
    reason: str = ""
    result: dict | None = None  # measured: how well a drawing, a tune or a pour went


class Robot:
    MONITOR_EVERY = 5  # physics steps between distance measurements (10 ms)

    def __init__(
        self, latch: StopLatch | None = None, guard: bool = True, world: World = LAB
    ) -> None:
        self.latch = latch or StopLatch()
        self.guard = guard
        # None: exact positions from the simulator. A dict: only what the arm's camera has found
        self.sight: dict | None = None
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
        self._mind = mujoco.MjData(m)  # the table as the robot believes it is
        self._lead = (
            -m.actuator_biasprm[:n, 2] + m.dof_damping[self.scene.arm_v]
        ) / m.actuator_gainprm[:n, 0]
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
            # Where the arm was for each picture of the last scan
            self.views: list[np.ndarray] = []
            self.sight, self._grasp = (
                {} if self.sight is not None and "scan" in s.world.able else None
            ), None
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

    def state(self, truth: bool = False) -> RobotState:
        """What the robot knows. truth=True is what really is, for the mission and for measuring."""
        with self.lock:
            facts = self.watch.facts(self.data) | dict(paper=self.watch.ink)
            return snapshot(
                self.scene,
                self.data if truth else self.mind(),
                self.cmd_q,
                self.width_cmd,
                self.holding,
                facts,
                bool(self.live),
            )

    # ---- working from the arm's camera -----------------------------------
    def by_camera(self, on: bool) -> bool:
        """Forgets the exact positions. From now on the robot knows only what it finds, and what it did itself."""
        with self.lock:
            if on and (self.plan is not None or self.holding):
                return False
            self.sight, self._grasp = ({} if on else None), None
            return True

    def mind(self) -> mujoco.MjData:
        """The simulation as the robot believes it is. It always knows its own joints."""
        if self.sight is None:
            return self.data
        s, d = self.scene, self._mind
        d.qpos[:] = self.data.qpos
        mujoco.mj_kinematics(s.model, d)
        for o, a in s.obj_q.items():
            # In the hand: it moves with the fingers
            if self._grasp and self._grasp[0] == o:
                R = d.site_xmat[s.tcp].reshape(3, 3)
                mujoco.mju_mat2Quat(d.qpos[a + 3 : a + 7], (R @ self._grasp[2]).ravel())
                d.qpos[a : a + 3] = d.site_xpos[s.tcp] + R @ self._grasp[1]
            else:
                x, y, z, yaw = self.sight.get(o, (0.0, 0.0, UNSEEN, 0.0))
                d.qpos[a : a + 7] = (x, y, z, np.cos(yaw / 2), 0, 0, np.sin(yaw / 2))
        mujoco.mj_kinematics(s.model, d)
        return d

    def _felt(self, step: Grip) -> None:
        """The gripper closed on something or let it go. The fingers centre and straighten what they hold, so the
        robot then knows two things better than its camera did: the middle across the fingers, and the angle.
        """
        d, s = self.mind(), self.scene
        if step.grasp:
            a, R = s.obj_q[step.grasp], d.site_xmat[s.tcp].reshape(3, 3)
            at, turn = R.T @ (d.qpos[a : a + 3] - d.site_xpos[s.tcp]), np.zeros(9)
            mujoco.mju_quat2Mat(turn, d.qpos[a + 3 : a + 7])
            turn = R.T @ turn.reshape(3, 3)
            angle = np.arctan2(turn[1, 0], turn[0, 0])
            off = np.round(angle / (np.pi / 2)) * (np.pi / 2) - angle
            c, k = np.cos(off), np.sin(off)
            self._grasp = (
                step.grasp,
                at * (1, 0, 1),
                np.array([[c, -k, 0], [k, c, 0], [0, 0, 1]]) @ turn,
            )
        elif self._grasp:
            (x, y, z), yaw = s.object_pose(d, self._grasp[0])
            # It is let go 2 mm above its place
            self.sight[self._grasp[0]], self._grasp = (
                float(x),
                float(y),
                float(z) - 0.002,
                yaw,
            ), None

    def _lost(self, name: str) -> None:
        """Something slipped or was not where it should be, so the robot no longer knows where it is."""
        if self.sight is not None:
            self.sight.pop(name, None)
            self._grasp = None

    def _photograph(self) -> None:
        """While the arm scans the table, notes where it is for every picture. The pictures are worked out in another thread."""
        if self.plan is None or self._step.label != "scan":
            return
        q, a = self.data.qpos, self.scene.arm_q[:3]
        if not self.views or np.abs(q[a] - self.views[-1][a]).max() > 0.15:
            self.views.append(q.copy())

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
            self._to = (
                self.cmd_q
                if self.live.paused
                else self.live.step(
                    (d := self.mind()).qpos,
                    self.cmd_q,
                    self.holding,
                    {
                        o: (*p[:3], y)
                        for o in self.scene.objects
                        for p, y in [self.scene.object_pose(d, o)]
                    },
                )
            )
        self._live_i += 1
        self.cmd_q = self._from + (self._to - self._from) * ((self._live_i - 1) % n + 1) / n
        if self.live.fist:  # keys are pressed with closed fingers
            self.width_cmd = max(0.0, self.width_cmd - 0.16 * self.scene.model.opt.timestep)

    # ---- running a plan --------------------------------------------------
    def start(self, plan: Plan) -> bool:
        with self.lock:
            if self.latch.is_set() or self.plan is not None:
                return False
            self.plan, self.outcome, self._index = plan, None, -1
            self._live_i, self.views = 0, []
            if self._grasp and not self._touching(self._grasp[0]):
                self._lost(self._grasp[0])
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
            # Drawing and music have their own timing
            if step.t is not None:
                s, by = min(self._t, self._dur), step.t
            else:
                u = min(1.0, self._t / self._dur)
                # Smooth start and stop
                s, by = self._s[-1] * u**3 * (10 - 15 * u + 6 * u * u), self._s
            self.cmd_q = np.array([np.interp(s, by, self._path[:, j]) for j in range(5)])
            if self._t >= self._dur + C.SETTLE_TIME:
                if step.held and not self._touching(step.held):
                    self._lost(step.held)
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
                    self._lost(step.grasp)
                    self._finish(
                        "failed", f"The gripper closed but did not catch the {step.grasp}."
                    )
                elif step.release and self._touching(step.release):
                    self._finish("failed", f"The {step.release} did not leave the gripper.")
                else:
                    if self.sight is not None and (step.grasp or step.release):
                        self._felt(step)
                    self._next()

    def tick(self) -> None:
        """One 2 ms physics step."""
        with self.lock:
            s, before = self.scene, self.cmd_q
            if self.latch.is_set():
                if not self._frozen:
                    # Hold the measured position. The grip stays closed so nothing is dropped.
                    self.cmd_q = self.data.qpos[s.arm_q].copy()
                    # Live control has to be switched on again
                    self._frozen, self.live = True, None
                    if self.plan is not None:
                        info = self.latch.info
                        self._finish("stopped", f"Stopped by {info.source if info else 'stop'}.")
            else:
                self._frozen = False
                if self.plan is not None:
                    self._follow()
                elif self.live is not None:
                    self._steer()
            speed = (
                (self.cmd_q - before) / s.model.opt.timestep
                if self.plan is not None or self.live
                else 0.0
            )
            self.data.ctrl[:5] = self.cmd_q + self._lead * speed
            self.data.ctrl[5:7] = self.width_cmd / 2
            mujoco.mj_step(s.model, self.data)
            self.steps += 1
            if self.steps % self.MONITOR_EVERY == 0:
                self.vessel_now = s.vessel_distance(
                    self.data, self.holding if self.live else self._carry
                )
                if s.world.skills:
                    self.holding_now = self._carry or (self.holding if self.live else None)
                    self.watch.update(self)
                    self._photograph()
                self.min_vessel = min(self.min_vessel, self.vessel_now)
                if (
                    self.guard
                    and (self.plan is not None or self.live)
                    and self.vessel_now < C.GUARD_MARGIN
                ):
                    self.latch.trigger("runtime guard", "the arm came too close to the vessel zone")

    def run(self, plan: Plan, max_seconds: float = 180.0, on_tick=None) -> Outcome:
        """Runs a plan to the end, as fast as the computer can (tests and evaluation)."""
        if not self.start(plan):
            return Outcome(
                "stopped" if self.latch.is_set() else "failed", "The robot is stopped or busy."
            )
        for i in range(int(max_seconds / self.scene.model.opt.timestep)):
            self.tick()
            if on_tick:
                on_tick(i)
            if self.outcome:
                break
        else:
            self._finish("failed", "The motion took too long.")
        out = self.outcome
        for _ in range(100):  # let things settle before anyone measures
            self.tick()
        return out
