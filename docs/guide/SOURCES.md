# Sources and scope
Checked 1 December 2026. Project-specific behavior is grounded in the delivered code and tests. External sources explain the underlying libraries and integration constraints, not the correctness or flight readiness of Droni. Versioned PX4 v1.16 pages are examples; check the selected firmware's own version before integration.

| Source | What it supports |
|---|---|
| [PPO paper, Schulman et al. 2017](https://arxiv.org/abs/1707.06347) | Rollout-based policy optimization and clipped objective |
| [TensorFlow checkpoint guide](https://www.tensorflow.org/guide/checkpoint) | Trackable model and optimizer state |
| [Gymnasium time limits](https://gymnasium.farama.org/tutorials/gymnasium_basics/handling_time_limits/) | Termination versus truncation and bootstrapping |
| [Pinned simulator](https://github.com/utiasDSL/gym-pybullet-drones/tree/3d7b12edd4915a27e6cec9f2c0eb4b5479f7735e) | Crazyflie model, PyBullet physics, velocity action PID |
| [TensorFlow 2.16.2 files](https://pypi.org/project/tensorflow/2.16.2/#files) | Pinned platform wheel listing |
| [PyBullet 3.2.7 files](https://pypi.org/project/pybullet/3.2.7/#files) | Pinned source distribution and wheel listing |
| [TensorFlow installation](https://www.tensorflow.org/install/pip) | Python/platform compatibility and ARM CPU packages |
| [Raspberry Pi 5](https://www.raspberrypi.com/products/raspberry-pi-5/) | Power and active cooling guidance |
| [PX4 Offboard v1.16](https://docs.px4.io/v1.16/en/flight_modes/offboard) | Setpoint stream, coordinate frames and offboard loss behavior |
| [MAVSDK Offboard](https://mavsdk.mavlink.io/main/en/cpp/guide/offboard.html) | Offboard API behavior and automatic setpoint resending |
| [PX4 simulation](https://docs.px4.io/v1.16/en/simulation/) | SITL and hardware simulation workflow |
| [ArduPilot Guided commands](https://ardupilot.org/dev/docs/copter-commands-in-guided-mode.html) | Alternative firmware's command interface |
| [ONNX Runtime Python](https://onnxruntime.ai/docs/get-started/with-python.html) | CPU inference sessions |

Internal primary references: original docs/software/0-framing/roadmap.md, use-cases.md, nfr.md, off-the-shelf hardware ADR and ENGINEERING-ROADMAP.pdf. The delivered architecture applies separation of concerns and traceability; it does not claim certification against ISO standards.

M4 server setup references: [Ubuntu NVIDIA drivers](https://documentation.ubuntu.com/server/how-to/graphics/install-nvidia-drivers/), [TensorFlow GPU installation](https://www.tensorflow.org/install/pip), [TensorFlow tested build combinations](https://www.tensorflow.org/install/source#gpu), [uv installation](https://docs.astral.sh/uv/getting-started/installation/) and [isolated Python management](https://docs.astral.sh/uv/guides/install-python/). These describe installation mechanisms; they are not evidence of a test on the user's actual server.
