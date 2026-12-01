# Brain

Run commands from the repository root. Start with [Ubuntu server training](../docs/guide/TRAIN_ON_SERVER.md), [checkpoints](../docs/guide/CHECKPOINTS.md) and [engineering status](../docs/engineering/STATUS.md).

Modules: drone_env.py owns simulation; ppo_tf.py owns learning; train.py orchestrates; checkpoints.py owns artifact storage; evaluation.py computes independent evaluation metrics; evaluate.py is its CLI. pi5.json is the small CPU baseline; smoke.json only checks the pipeline. `pytest.ini` points to Brain/tests.
