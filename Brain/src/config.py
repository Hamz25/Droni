# Brain/src/config.py
"""Versioned training configuration, separate from CLI orchestration."""
import hashlib
import json
from pathlib import Path

ENV_SCHEMA = "droni-state24-tanh4-v2"
SIMULATOR_REV = "3d7b12edd4915a27e6cec9f2c0eb4b5479f7735e"


def load_config(path):
    c = json.loads(Path(path).read_text())
    expected = {"schema", "seed", "rollout", "eval_every", "validation_seeds", "test_seeds",
                "keep_last", "keep_best", "threads", "agent", "environment"}
    if set(c) != expected or c["schema"] != 1:
        raise ValueError("Unknown/missing configuration fields or schema")
    for key in ("rollout", "eval_every", "keep_last", "keep_best", "threads"):
        if not isinstance(c[key], int) or isinstance(c[key], bool) or c[key] < 1:
            raise ValueError(f"{key} must be a positive integer")
    v, t = c["validation_seeds"], c["test_seeds"]
    for seeds in (v, t):
        if not seeds or len(set(seeds)) != len(seeds) or any(type(s) is not int or s < 100000 for s in seeds):
            raise ValueError("Evaluation seeds must be unique integers >= 100000")
    if set(v) & set(t):
        raise ValueError("Validation and test seeds overlap")
    if type(c["seed"]) is not int or not 0 <= c["seed"] < 100000:
        raise ValueError("Training seed must be in [0,100000)")
    a = c["agent"]
    if set(a) != {"hidden", "lr", "epochs", "batch_size"}:
        raise ValueError("Invalid agent configuration")
    if not a["hidden"] or any(type(n) is not int or n < 1 for n in a["hidden"]):
        raise ValueError("Invalid hidden layers")
    if not 0 < a["lr"] < 1 or any(type(a[k]) is not int or a[k] < 1 for k in ("epochs", "batch_size")):
        raise ValueError("Invalid learning parameters")
    e = c["environment"]
    base = {"n_obstacles", "ctrl_freq", "pyb_freq", "episode_len_sec", "speed_limit"}
    if not base <= set(e) <= base | {"mission"}:
        raise ValueError("Invalid environment configuration")
    if "mission" in e:
        from mission import normalize
        # Defaults are filled in here so run.json records the full effective mission.
        e["mission"] = normalize(e["mission"])
    if type(e["n_obstacles"]) is not int or not 0 <= e["n_obstacles"] <= 10:
        raise ValueError("n_obstacles must be 0..10")
    if any(type(e[k]) is not int or e[k] < 1 for k in ("ctrl_freq", "pyb_freq")) or e["pyb_freq"] % e["ctrl_freq"]:
        raise ValueError("Physics frequency must be a multiple of control frequency")
    if not 0 < e["episode_len_sec"] <= 120 or not 0 < e["speed_limit"] <= 2:
        raise ValueError("Invalid duration/speed")
    return c


def source_hash():
    h = hashlib.sha256()
    for p in sorted(Path(__file__).parent.glob("*.py")):
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()
