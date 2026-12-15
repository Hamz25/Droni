# Brain/src/drone_env.py
"""GoToTargetAviary - 'navigate to a target while avoiding obstacles' for RL.

MISSION MODE (optional `mission` config, see mission.py): a field area holds several
random waypoints. The observation is unchanged: goal_rel always points at the ACTIVE
waypoint. Reaching it pays `waypoint_bonus` and activates the next one; reaching the
last one is success. Without `mission`, behaviour is the original single-target task.

Matches your roadmap, Option B: the neural network only decides WHERE TO GO (a velocity
command). A PID controller (the stand-in for PX4/ArduPilot) keeps the drone stable.

OBSERVATION (flat vector, 16 + N_RAYS numbers)
    0-2    goal_rel      target - drone position (m)                 <- "direction and distance to target"
    3-5    velocity      vx, vy, vz (m/s)                            <- drone state
    6-8    rpy           roll, pitch, yaw (rad)                      <- drone state (orientation)
    9-11   ang_vel       wx, wy, wz (rad/s)                          <- IMU gyro equivalent
    12-15  last_action   previous command (smooths behaviour)
    16-..  ranges        N_RAYS horizontal distance readings, 0..1   <- simulated ToF / LiDAR (0 = touching)
    Absolute altitude is NOT recoverable from goal_rel alone; runtime safety uses separate telemetry.

ACTION (4 numbers in [-1, 1])
    [dx, dy, dz, speed]  -> direction vector (normalised inside) and |speed| fraction of
                            `speed_limit`. This is the "vx, vy, vz" command your roadmap
                            describes, expressed as direction + magnitude. Yaw is held.
"""
import numpy as np
import pybullet as p
from gymnasium import spaces
from config import ENV_SCHEMA
from mission import MissionSpec

from gym_pybullet_drones.envs.BaseRLAviary import BaseRLAviary
from gym_pybullet_drones.utils.enums import DroneModel, Physics, ActionType, ObservationType


class GoToTargetAviary(BaseRLAviary):
    SCHEMA = ENV_SCHEMA
    N_RAYS = 8
    RAY_RANGE = 3.0          # metres (a typical cheap ToF/LiDAR range)
    ARENA = 3.0              # half-size of the allowed area (a "geofence")
    Z_MIN, Z_MAX = 0.05, 3.0

    def __init__(self, gui=False, ctrl_freq=30, pyb_freq=240, episode_len_sec=15.0,
                 n_obstacles=0, speed_limit=1.0, seed=None, mission=None):
        self.EPISODE_LEN_SEC = episode_len_sec
        self.n_obstacles = n_obstacles
        self.mission = MissionSpec(mission) if mission is not None else None
        self.waypoints = np.array([[1.0, 0.0, 1.0]])
        self.wp_index = 0
        self._wp_marker_ids = []
        self.rng = np.random.default_rng(seed)
        self.target = np.array([1.0, 0.0, 1.0])
        self._obstacle_specs = []       # (x, y, radius)
        self._obstacle_ids = []
        self._last_action = np.zeros(4, np.float32)
        self._prev_dist = 1.0
        self._collided = False
        self._init_start = np.array([[0.0, 0.0, 1.0]])
        super().__init__(drone_model=DroneModel.CF2X, num_drones=1,
                         initial_xyzs=self._init_start.copy(), initial_rpys=np.zeros((1, 3)),
                         physics=Physics.PYB, pyb_freq=pyb_freq, ctrl_freq=ctrl_freq,
                         gui=gui, record=False, obs=ObservationType.KIN, act=ActionType.VEL)
        self.SPEED_LIMIT = speed_limit  # base class default is only ~0.25 m/s

    # ---------- spaces ----------
    def _observationSpace(self):
        d = 16 + self.N_RAYS
        return spaces.Box(-np.inf, np.inf, shape=(d,), dtype=np.float32)

    def _actionSpace(self):
        return spaces.Box(-1.0, 1.0, shape=(4,), dtype=np.float32)

    # ---------- world building (called on every reset) ----------
    def _addObstacles(self):
        self._obstacle_ids = []
        for (x, y, r) in self._obstacle_specs:
            col = p.createCollisionShape(p.GEOM_CYLINDER, radius=r, height=3.0,
                                         physicsClientId=self.CLIENT)
            vis = p.createVisualShape(p.GEOM_CYLINDER, radius=r, length=3.0,
                                      rgbaColor=[0.8, 0.3, 0.2, 1], physicsClientId=self.CLIENT)
            uid = p.createMultiBody(0, col, vis, [x, y, 1.5], physicsClientId=self.CLIENT)
            self._obstacle_ids.append(uid)
        # visual markers for the waypoints (no collision): active = green, next = yellow
        self._wp_marker_ids = []
        for i, wp in enumerate(self.waypoints):
            vis = p.createVisualShape(p.GEOM_SPHERE, radius=0.12, rgbaColor=self._marker_rgba(i),
                                      physicsClientId=self.CLIENT)
            self._wp_marker_ids.append(p.createMultiBody(0, -1, vis, wp.tolist(),
                                                         physicsClientId=self.CLIENT))
        if self.GUI and self.mission is not None:
            self._draw_area()

    def _marker_rgba(self, i):
        if i < self.wp_index:
            return [0.55, 0.55, 0.55, 0.5]   # visited
        return [0.1, 0.9, 0.2, 0.75] if i == self.wp_index else [0.95, 0.75, 0.1, 0.6]

    def _draw_area(self):
        """GUI only: field boundary, planned route and a camera that fits the field."""
        p.removeAllUserDebugItems(physicsClientId=self.CLIENT)
        poly = self.mission.polygon
        for a, b in zip(poly, np.roll(poly, -1, axis=0)):
            p.addUserDebugLine([a[0], a[1], 0.02], [b[0], b[1], 0.02], [0.2, 0.6, 0.2], 3,
                               physicsClientId=self.CLIENT)
        route = [self.INIT_XYZS[0]] + list(self.waypoints)
        for a, b in zip(route[:-1], route[1:]):
            p.addUserDebugLine(list(a), list(b), [0.95, 0.75, 0.1], 1, physicsClientId=self.CLIENT)
        for i, wp in enumerate(self.waypoints):
            p.addUserDebugText(str(i + 1), [wp[0], wp[1], wp[2] + 0.25], [0.1, 0.1, 0.1], 1.2,
                               physicsClientId=self.CLIENT)
        lo, hi = poly.min(0), poly.max(0)
        p.resetDebugVisualizerCamera(cameraDistance=float(max(3.0, 0.9 * np.max(hi - lo))),
                                     cameraYaw=-30, cameraPitch=-55,
                                     cameraTargetPosition=[*((lo + hi) / 2).tolist(), 0.0],
                                     physicsClientId=self.CLIENT)

    def _activate(self, index):
        """Make waypoint `index` the goal and recolour the GUI markers."""
        self.wp_index = index
        self.target = self.waypoints[min(index, len(self.waypoints) - 1)].copy()
        if self.GUI:
            for i, uid in enumerate(self._wp_marker_ids):
                p.changeVisualShape(uid, -1, rgbaColor=self._marker_rgba(i), physicsClientId=self.CLIENT)

    def _sample_scenario(self):
        self.wp_index = 0
        if self.mission is not None:
            return self._sample_mission()
        start = np.array([self.rng.uniform(-0.5, 0.5), self.rng.uniform(-0.5, 0.5),
                          self.rng.uniform(0.8, 1.2)])
        while True:
            tgt = np.array([self.rng.uniform(-2.2, 2.2), self.rng.uniform(-2.2, 2.2),
                            self.rng.uniform(0.6, 1.6)])
            if np.linalg.norm(tgt - start) > 1.2:
                break
        self.target = tgt
        self.waypoints = tgt[None, :].copy()
        self._obstacle_specs = []
        tries = 0
        while len(self._obstacle_specs) < self.n_obstacles and tries < 200:
            tries += 1
            x, y, r = self.rng.uniform(-2.2, 2.2), self.rng.uniform(-2.2, 2.2), self.rng.uniform(0.15, 0.3)
            # keep start and target clear
            if np.hypot(x - start[0], y - start[1]) < r + 0.6:
                continue
            if np.hypot(x - tgt[0], y - tgt[1]) < r + 0.6:
                continue
            self._obstacle_specs.append((x, y, r))
        self.INIT_XYZS = start[None, :]

    def _sample_mission(self):
        sc = self.mission.sample(self.rng)
        self.waypoints = sc.waypoints
        self.target = self.waypoints[0].copy()
        self._obstacle_specs = []
        clear_of = [sc.start[:2]] + [w[:2] for w in sc.waypoints]
        for _ in range(self.n_obstacles):
            spec = self.mission.obstacle(self.rng, clear_of)
            if spec is not None:
                self._obstacle_specs.append(spec)
        self.INIT_XYZS = sc.start[None, :]

    def scenario(self):
        """Plain-data description of the current episode (for replays and the UI)."""
        poly = self.mission.polygon.tolist() if self.mission is not None else [
            [-self.ARENA, -self.ARENA], [self.ARENA, -self.ARENA],
            [self.ARENA, self.ARENA], [-self.ARENA, self.ARENA]]
        return dict(area=poly, start=self.INIT_XYZS[0].tolist(), waypoints=self.waypoints.tolist(),
                    obstacles=[list(o) for o in self._obstacle_specs],
                    reach_radius=self._reach_radius(), mission=self.mission is not None)

    def _reach_radius(self):
        return self.mission.reach_radius if self.mission is not None else 0.25

    # ---------- gym API ----------
    def reset(self, seed=None, options=None):
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        self._sample_scenario()
        self._last_action = np.zeros(4, np.float32)
        self._collided = False
        for controller in self.ctrl:
            controller.reset()
        self.action_buffer.clear()
        obs, info = super().reset(seed=seed, options=options)
        self._prev_dist = float(np.linalg.norm(self.target - self.pos[0]))
        return self._computeObs(), info

    def step(self, action):
        a = np.asarray(action, np.float32)
        if a.shape != (4,) or not np.isfinite(a).all():
            raise ValueError("Action must be four finite values")
        a = np.clip(a, -1, 1)
        _, _, terminated, truncated, info = super().step(a.reshape(1, 4))
        self._last_action = a
        # recompute reward AFTER the base class stepped the physics
        reward, terminated, info = self._reward_and_done(terminated, info)
        return self._computeObs(), reward, terminated, truncated, info

    # ---------- sensors ----------
    def _ranges(self):
        pos, yaw = self.pos[0], self.rpy[0, 2]
        angles = yaw + np.linspace(0, 2 * np.pi, self.N_RAYS, endpoint=False)
        dirs = np.stack([np.cos(angles), np.sin(angles), np.zeros_like(angles)], 1)
        start = pos[None, :] + dirs * 0.08
        end = pos[None, :] + dirs * self.RAY_RANGE
        hits = p.rayTestBatch(start.tolist(), end.tolist(), physicsClientId=self.CLIENT)
        return np.array([(0.08 + h[2] * (self.RAY_RANGE - 0.08)) / self.RAY_RANGE
                         if h[0] >= 0 else 1.0 for h in hits], np.float32)

    def _computeObs(self):
        s = self._getDroneStateVector(0)
        obs = np.concatenate([
            self.target - s[0:3],   # goal_rel
            s[10:13],               # velocity
            s[7:10],                # roll, pitch, yaw
            s[13:16],               # angular velocity
            self._last_action,      # last command
            self._ranges(),         # distance sensor
        ]).astype(np.float32)
        return obs

    # ---------- reward / termination ----------
    def _reward_and_done(self, terminated, info):
        s = self._getDroneStateVector(0)
        pos, rpy = s[0:3], s[7:10]
        dist = float(np.linalg.norm(self.target - pos))
        ranges = self._ranges()

        reward = 5.0 * (self._prev_dist - dist)      # progress towards the target
        reward -= 0.005                              # small time cost
        reward -= 0.01 * float(np.sum(np.abs(rpy[:2])))  # discourage wild tilting
        if ranges.min() < 0.25:                      # too close to something
            reward -= 0.1 * (0.25 - ranges.min()) / 0.25
        self._prev_dist = dist

        for c in p.getContactPoints(bodyA=self.DRONE_IDS[0], physicsClientId=self.CLIENT):
            if c[2] in self._obstacle_ids:
                self._collided = True

        reached = dist < self._reach_radius()
        if self.mission is None:
            outside = abs(pos[0]) > self.ARENA or abs(pos[1]) > self.ARENA
        else:
            outside = self.mission.outside(pos[0], pos[1]) > self.mission.geofence_margin
        out_of_bounds = outside or pos[2] < self.Z_MIN or pos[2] > self.Z_MAX
        flipped = abs(rpy[0]) > 1.0 or abs(rpy[1]) > 1.0
        crashed = self._collided or out_of_bounds or flipped
        last = self.wp_index == len(self.waypoints) - 1
        success = reached and last and not crashed

        if reached and not last and not crashed:
            # Intermediate waypoint: bonus, then the next waypoint becomes the goal.
            reward += self.mission.waypoint_bonus
            self._activate(self.wp_index + 1)
            self._prev_dist = float(np.linalg.norm(self.target - pos))
        if success:
            reward += 10.0
        elif crashed:
            reward -= 10.0
        done_count = self.wp_index + (1 if success else 0)
        info = {"success": bool(success), "crashed": bool(crashed), "distance": dist,
                "collision": bool(self._collided), "out_of_bounds": bool(out_of_bounds),
                "flipped": bool(flipped), "waypoints_reached": int(done_count),
                "waypoints_total": int(len(self.waypoints)), "waypoint_index": int(self.wp_index)}
        return float(reward), bool(success or crashed), info

    def _computeTruncated(self):
        return self.step_counter / self.PYB_FREQ >= self.EPISODE_LEN_SEC

    def _computeTerminated(self):
        return False

    def _computeReward(self):
        return 0.0

    def _computeInfo(self):
        return {}
