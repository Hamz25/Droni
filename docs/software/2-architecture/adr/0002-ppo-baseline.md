# ADR 0002 — Keep PPO as the beta navigation baseline
Status: accepted for this software delivery, 2026-12-01.

Context: UC-01.1 and roadmap Stage 4 describe imitation learning and camera inputs. Actual beta code is TensorFlow PPO with kinematic state and horizontal ranges. Hardware is undecided and the training server is a Pi 5 with 4GB RAM.

Decision: retain readable TensorFlow PPO and the high-level velocity interface. Add a 64x64 network profile and single headless environment. Use simulator experience instead of a downloaded labeled dataset. No expert planner or image classifier is claimed. Preserve roadmap ambitions as future work.

Consequences: small reproducible baseline, CPU cost still uncertain on Pi; state-based simulation is not camera navigation; no automatic sim-to-real transfer. Imitation learning remains a future experiment, not silently deleted from the product roadmap.
