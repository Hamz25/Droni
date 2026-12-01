# Verification strategy
Unit tests exercise checkpoint atomicity, integrity, locking, ranking, seed separation, PPO restore and time-limit returns. Simulator integration tests exercise deterministic episode reset, finite observations, invalid actions and crash precedence. CLI smoke tests cover exact step budgets, resume, append logs and evaluation reports. M3 adds export parity and shadow safety fault tests.

Model quality requires full held-out evaluation and multiple independent training runs. Physical verification requires the flight ladder in the deployment guide. Test results are reported with environment and scope; a green unit suite is never a flight approval.
