# From simulation to a real drone

## Current readiness
You have an Ubuntu training server (Ryzen 5 3500X, GTX 1660 Super, 10GB RAM) and a Pi 5 with 4GB RAM for companion inference. The airframe, flight controller/firmware and sensors are undecided. This release delivers training and offline inference preparation. It has **no live sensor driver, MAVLink connection, arming command, takeoff/landing controller or complete mission supervisor**. The next steps below are an engineering integration plan, not a claim that the included policy can fly hardware.

## Decide the physical interface first
| Decision | Required evidence before implementation |
|---|---|
| Mission | Start with short point-to-point navigation; decide indoor/outdoor and operating volume |
| Airframe | Measured all-up mass, thrust reserve, inertia/response and battery endurance |
| Flight controller | Supported board and a fixed PX4 or ArduPilot firmware version; independent RC input |
| Localization | Verified local position/velocity/attitude source suited to the site, including GPS-denied cases |
| Ranging | Eight calibrated directions or a documented scan/depth resampling method matching the contract |
| Companion | CPU architecture, power, thermals and measured end-to-end loop latency |
| Link | Supported serial/USB/network MAVLink route, voltage compatibility and tested disconnect behavior |

Use the existing off-the-shelf hardware decision. Do not select parts from the software alone or wire an unknown UART based on this guide. Obtain board-specific pinout, voltage and power documentation after selection. The Ubuntu training server stays on the ground; the Pi companion runs onboard inference. The flight controller closes the stabilization loop; the companion supplies high-level setpoints.

## Build the missing adapter
Implement a SensorAdapter that collects and timestamps actual telemetry/ranges, applies frame and unit conversions, checks estimator validity and produces the exact snapshot in OBSERVATION_CONTRACT.md. Implement a MissionSupervisor that owns takeoff, navigation, goal acceptance, landing, fallback and pilot override. Implement a FlightControllerPort that accepts bounded velocity/yaw setpoints and reports mode/acknowledgment/health. Dependency injection should let this port be replaced with a recorder in tests.

Begin with recording only. Carry the powered sensor package by hand and compare physical movement against ENU values and eight ray directions. Check known distances, yaw signs and altitude signs. Confirm body gyro to world rotation. Reproduce sample records through shadow.py. Never fill absent sensors with invented clear-space values.

Reference control cycle for the future adapter:
```python
# Design pseudocode, NOT a runnable flight program.
while supervisor.navigation_active:
    snapshot = sensor_adapter.synchronized_snapshot()
    if operator_override_or_mode_change():
        supervisor.yield_to_pilot()
        break
    proposal = policy.predict(observation(snapshot))
    decision = gate.check(proposal, snapshot, monotonic_now())
    if not decision.allowed:
        supervisor.enter_verified_fallback(decision.reason)
        break
    flight_port.send_velocity(convert_frames(decision.velocity_enu))
    watchdog.mark_fresh_success()
```
The supervisor must independently detect inference stalls, process death, stale commands and control-mode changes. The example gate has no live watchdog, braking model, vertical obstacle sensing or guaranteed safe fallback. It must not be used as the sole physical safety system.

## PX4 example and ArduPilot alternative
PX4 Offboard requires a setpoint/proof-of-life stream above 2Hz, present for more than a second before entry, plus suitable state estimates. Offboard-loss timeout/action are firmware settings to test. PX4 uses NED conventions for these interfaces; our policy world must be explicitly aligned and converted. See the [versioned PX4 guide](https://docs.px4.io/v1.16/en/flight_modes/offboard).

MAVSDK may automatically resend its last setpoint. A healthy transport stream can therefore hide a stalled policy. The future supervisor must track policy freshness separately and invoke a tested fallback; do not rely only on offboard-stream loss. See [MAVSDK Offboard](https://mavsdk.mavlink.io/main/en/cpp/guide/offboard.html).

If you select ArduPilot, implement and test its Guided-mode interface separately using the [official commands](https://ardupilot.org/dev/docs/copter-commands-in-guided-mode.html). PX4 parameter names and mode behavior are not interchangeable with ArduPilot. Flight-stack selection remains an open ADR.

## Verification ladder
| Gate | Work | Evidence required to advance |
|---|---|---|
| G0 Reproducible simulation | Train in the matching scenario; evaluate untouched seeds and several training seeds | Config, artifact hashes, test results and failure videos; meet stated targets |
| G1 Vehicle/sensor calibration | Replace Crazyflie assumptions with measured dynamics and actual sensor model | Calibrated transforms, timing/noise/dropout logs, bounded mismatch |
| G2 SITL | Run the chosen real flight stack against its supported simulator and the new adapter | Takeoff/navigation/landing; dropped sensor/link; stale inference; override; low battery; fence tests |
| G3 Bench | Props removed, verify links, modes, estimator and independent RC/failsafes | Wiring review and timestamped test records, including process kill and frozen inference |
| G4 Manual/shadow | Prove basic airworthiness under the pilot; shadow model only | Stable manual flight, accurate logged observations and expected proposed commands |
| G5 Supervised autonomy | Trained pilot, controlled bounded area, conservative limits and immediate override | Repeated short flights with recorded failures, interventions and rollback readiness |
| G6 Mission expansion | Add obstacle/mission complexity one change at a time | New calibration and regression evidence; agriculture remains a separate work package |

SITL means the actual flight stack is in the loop. The delivered PyBullet PID simulation is not SITL. Use a more capable computer for Gazebo/SITL if the 4GB Pi cannot run it comfortably. [PX4 simulation documentation](https://docs.px4.io/v1.16/en/simulation/) describes supported approaches. Do not run physical exploration/RL training on an airborne vehicle.

## Close the sim-to-real gap
The default simulator is a small Crazyflie model, not an arbitrary payload quadcopter. Randomizing start/goal/pillars is not dynamics randomization. Measure and implement mass/inertia, control response, drag, motor limits, wind, sensor bias/noise, missed measurements, latency and actuation delay appropriate to the selected hardware. Compare logged response to simulation, then retrain. Calibrate first; broad randomization cannot repair a wrong coordinate frame.

The existing model sees privileged simulator state. Real estimates have delay and uncertainty. Also, simulated pillars are static and horizontal ray coverage is sparse. Passing these worlds does not establish outdoor navigation, moving-obstacle avoidance or crop flight. The original >=90% success and <1 collision/100m metrics are simulator research targets, not a real-world collision allowance. Physical release needs an appropriate hazard review, pilot procedures, site permissions and applicable local operating rules once the flight location is known.

## Release and rollback record
Record: bundle ID and SHA-256; source/config; exact firmware and parameters; sensor calibration; airframe/mass/payload; held-out results; measured full-loop p95/p99 latency; tested failsafes; pilot/site/test plan; previous approved bundle. Transfer a candidate into a new directory, verify it in shadow/bench tests, and only then select it through the supervised release procedure. Never have a training job replace the active onboard model automatically. After an anomaly, return control to the pilot or the verified firmware fallback and inspect logs before another flight.
