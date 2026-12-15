# Brain

Run commands from the repository root. Start with [Ubuntu server training](../docs/guide/TRAIN_ON_SERVER.md), [checkpoints](../docs/guide/CHECKPOINTS.md) and [engineering status](../docs/engineering/STATUS.md).

Modules: mission.py owns field areas, waypoint sampling and route order; drone_env.py owns simulation; ppo_tf.py owns learning; train.py orchestrates; checkpoints.py owns artifact storage; evaluation.py computes independent evaluation metrics; evaluate.py is its CLI; play.py flies any save and records a replay. ui/server.py + ui/index.html are the saves UI (kept outside src so UI edits never block --resume). pi5.json is the small CPU baseline; smoke.json only checks the pipeline. *_field.json configs train field missions (smoke_field.json is the pipeline check). `pytest.ini` points to Brain/tests.
