# How Droni works

## Three different jobs
**Training** changes network weights from simulated experience. **Evaluation** runs a frozen policy in separate worlds and measures it. **Inference** only computes actions from observations; the drone does not learn during inference. A best checkpoint is a selection result, not a flight authorization.

The original task is deliberately narrow: begin airborne, move toward a sampled target, avoid cylindrical pillars, and stop the episode on success, crash or timeout. M5 adds **field missions**: an area (rectangle or polygon) with several random waypoints visited in a short order; the observation still points at one active waypoint at a time (see [FIELD_MISSIONS.md](FIELD_MISSIONS.md)). This release does not launch a drone from the ground, process images, recognize plants, or land. The original mission vision still includes those tasks, but each requires its own components and evidence.

## One decision
The environment produces 24 numbers. Three describe goal minus position; three are linear velocity; three are roll/pitch/yaw; three are angular velocity; four remember the previous executed action; eight describe horizontal range measurements. RunningMeanStd subtracts a learned mean, divides by standard deviation and clips each normalized value to [-10,10]. These exact statistics travel with the model.

Both the server and Pi profiles' actor is Dense(24,64) → tanh → Dense(64,64) → tanh → Dense(64,4) → final tanh. The critic has the same hidden layers and one scalar output without the final tanh. The critic estimates return for training; it is unnecessary in a deployment export. The actor has 6,020 parameters and the critic 5,825 in this profile. These counts do not estimate simulator or TensorFlow RAM.

The four actor outputs are [dx,dy,dz,s]. The first three form a direction; their length is normalized. Speed is abs(s) times the configured limit. A negative s does not reverse motion. A zero direction produces zero velocity. During training we sample a Gaussian latent and execute tanh(latent). The PPO likelihood is evaluated on the same latent; the tanh Jacobian cancels in the ratio. This differs from the original beta's clipped Gaussian and deliberately uses a new environment/policy schema.

The simulator's PID converts desired velocity to rotor commands for the Crazyflie CF2X dynamics. This is not a real PX4 flight stack. Sending the policy directly to motors would violate the design.

## Learning cycle
1. Freeze observation-normalization statistics for the rollout.
2. Collect observations, Gaussian latents, old log probabilities, rewards, values and episode boundaries.
3. Estimate advantages using GAE. True termination ends future reward. Timeout bootstraps the final observation's value, then ends the trace so the next episode cannot leak backward.
4. Optimize shuffled minibatches for the configured PPO epochs. Clipping limits how far a probability ratio can move in the objective; it does not guarantee safe motion.
5. Update normalization with the raw observations collected in that rollout.
6. On the configured schedule, evaluate deterministic actions on fixed validation seeds with normalization frozen.
7. Commit a generation and update latest/best. Repeat until the absolute step budget is met or a graceful stop is requested.

[PPO source](https://arxiv.org/abs/1707.06347) · [Gymnasium termination/truncation](https://gymnasium.farama.org/tutorials/gymnasium_basics/handling_time_limits/).

## Reward in this code
Reward = 5 × distance improvement − 0.005 time cost − 0.01 × (abs(roll)+abs(pitch)). When the closest normalized range is below 0.25, add a proximity penalty up to 0.1. Add 10 for safe goal arrival; subtract 10 for a crash. Success threshold is 0.25m. A crash includes obstacle contact, leaving the arena/altitude bounds, or roll/pitch above 1 radian. Crash overrides a simultaneous arrival.

In a field mission, reaching an intermediate waypoint adds `waypoint_bonus` (5 by default) and immediately makes the next waypoint the goal; the progress term restarts from the new distance so switching targets is never punished. Only the last waypoint gives +10 and success. "Arena bounds" become the field polygon plus `geofence_margin`.

This reward is a design choice. It can have loopholes. Return, success, collisions, timeouts and path length must be inspected together. Tuning reward changes the experiment and requires a new run. Training has no smooth-action penalty despite last_action being observed; memory alone does not enforce smoothness.

## Read the code in this order
config.py → mission.py → drone_env.py → ppo_tf.py → evaluation.py → checkpoints.py → train.py → play.py → policy.py → export.py → safety.py → shadow.py. The saves UI is Brain/ui/server.py with Brain/ui/index.html. Each file has one main responsibility. tests/test_training.py verifies learning/persistence behavior; tests/test_runtime.py verifies exported inference and contract rejection; tests/test_mission.py verifies areas, waypoint sampling, ordering, progression and replays; tests/test_ui.py verifies the saves UI server.

## Terms
| Term | Meaning here |
|---|---|
| Episode | One simulated attempt, ending in success, crash or timeout |
| Rollout | Fixed-size batch of interactions, possibly crossing episodes |
| Epoch | One optimization pass over a rollout |
| Generation | One rollout and its PPO update, then a checkpoint |
| Parameter | A learned weight or bias |
| Hyperparameter | A chosen setting such as learning rate or rollout size |
| Actor | Maps observations to action distribution or deterministic mean action |
| Critic | Predicts discounted future return during training |
| Validation | Worlds used to select best checkpoints |
| Test | Worlds reserved for final evaluation, never checkpoint selection |
| SITL | Real flight-stack software running against a simulator |
| Shadow mode | Compute and log decisions without controlling a vehicle |
| Mission | One episode across a field: start, ordered waypoints, obstacles |
| Waypoint rate | Share of all planned waypoints reached during validation |
| Replay | Recorded simulated flight of one save, viewable in the saves UI |

In M4, compute.py configures the selected TensorFlow device before any model is constructed. scripts/package_companion.py assembles the inference-only transfer ZIP. Training runs on Ubuntu; the Pi uses the portable actor without the training stack.

M5 adds mission.py (area geometry, waypoint sampling and ordering), play.py (fly any save and record a replay) and the saves UI. Algorithm choices and their evidence are in [ALGORITHMS.md](ALGORITHMS.md).
