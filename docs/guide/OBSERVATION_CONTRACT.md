# Observation and action contract

Schema: `droni-state24-tanh4-v2`. Training and runtime must agree on every index, unit, axis, timestamp and action interpretation. A shape match alone is insufficient.

| Indices | Values | Units / convention |
|---|---|---|
| 0–2 | goal position minus vehicle position | meters, calibrated world x/y/z; in a mission the goal is the ACTIVE waypoint |
| 3–5 | linear velocity | m/s, world axes |
| 6–8 | roll, pitch, yaw | radians, simulator quaternion-to-Euler convention |
| 9–11 | angular velocity | rad/s, WORLD axes, as returned by PyBullet |
| 12–15 | last executed clipped action | four values in [-1,1] |
| 16–23 | eight horizontal ranges | distance from vehicle center / 3m, clipped [0,1] |

Ray 0 points at vehicle yaw, then rays increase counterclockwise in 45° increments in the horizontal world plane. The simulated ray begins 0.08m from the vehicle center and ends at 3m. Version 2 corrects the returned fraction to center distance before normalization. Missing range data is not equivalent to clear space: invalid measurements are rejected; a valid no-hit/over-range reading can map to 3m. One forward ToF sensor cannot supply this observation contract. Vertical obstacles and sensor blind spots are not covered.

The simulator has an arbitrary z-up world. For deployment design, explicitly align it to a local ENU map (x east, y north, z up) and use `frame: ENU_WORLD`. Origin and yaw alignment must be calibrated; the code does not derive them from GPS. ENU velocity [east,north,up] maps to NED [north,east,-up]. The provided enu_to_ned helper transforms velocity only. Convert full attitude via quaternions/frame rotations; do not casually swap Euler angles. A body-frame gyro must be rotated into world axes to reproduce indices 9–11. The future adapter must account for sensor mount orientation, latency, timestamps and tilted beams.

A runtime snapshot includes position_enu, goal_enu, velocity_enu, rpy_enu, angular_velocity_world_enu, last_action, ranges_m (8), ranges_valid (8 booleans), estimator_valid, manual_override and battery_fraction. timestamps_s has four times in the SAME monotonic clock domain: state, ranges, goal and supervisor. All must be refreshed even when a goal is unchanged. Replay supplies recorded now_s; a live adapter must use its own monotonic clock, never a sender-controlled receipt timestamp. The 150ms freshness limit is an illustrative gate setting needing sensor-rate validation.

Output contract: action [dx,dy,dz,s] = tanh(actor(normalized_observation)); desired world velocity = normalize([dx,dy,dz]) × abs(s) × speed_limit. Zero direction means zero velocity. The shadow gate caps the example at 0.3m/s and checks a one-second projected position; this is not a stopping-distance proof. In a live loop, last_action must describe what was actually sent after limits, expressed in the same four-value encoding. If a supervisor alters velocity, reconstruct the action or redesign and retrain the contract. Do not feed the unexecuted proposal back as history.

Absolute altitude is not encoded directly in the policy observation. The separate position telemetry is therefore essential for safety. This release's actor is not a geofence or altitude safety controller. The pure safety gate requires valid data, conservative bounds, adequate clearance, acceptable tilt/battery and no manual override. A denied decision returns no velocity; the future supervisor decides the verified firmware fallback. A zero velocity is not universally safe when localization has failed.

Field missions (M5) keep this schema unchanged. The mission layer owns the waypoint list and replaces `goal_enu` with the next waypoint when the drone is within the reach radius. On a real vehicle that switch belongs to the supervisor/mission manager, together with the geofence check against the field polygon; the policy never sees the list or the field boundary.
