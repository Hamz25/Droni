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

M5 algorithm sources (checked 15 December 2026); the comparison tables and measured data are in [ALGORITHMS.md](ALGORITHMS.md):

| Source | What it supports |
|---|---|
| [TD3, Fujimoto et al. 2018](https://arxiv.org/abs/1802.09477) | Published MuJoCo returns of TD3, DDPG, PPO, TRPO, ACKTR, SAC |
| [What matters in on-policy RL, Andrychowicz et al. 2021](https://arxiv.org/abs/2006.05990) | PPO loss, normalization, initialization, tanh and Adam findings |
| [GAE, Schulman et al. 2016](https://arxiv.org/abs/1506.02438) | λ trade-off and best intermediate values |
| [Learned control benchmark, Kaufmann et al. 2022](https://arxiv.org/abs/2202.10796) | Velocity vs body-rate vs rotor-thrust action spaces |
| [Swift, Nature 2023](https://doi.org/10.1038/s41586-023-06419-4) and [Song et al. 2023](https://arxiv.org/abs/2310.10943) | RL (PPO family) in state-of-the-art drone flight |
| [Johnson & McGeoch TSP case study](https://redmine.iam.upr.si/attachments/download/242/TSPchapter.pdf) | Tour heuristic quality (NN, greedy, Christofides, 2-opt, 3-opt) |
| [Brown, Cai & DasGupta 2001](https://doi.org/10.1214/ss/1009213286) | Wald vs Wilson interval coverage |
| [UGA Extension C1297](https://fieldreport.caes.uga.edu/publications/C1297/) | Soil-sampling grid size vs application accuracy |
