"""Inference-only runtime: NumPy, no TensorFlow/PyBullet required."""
import hashlib
import json
from pathlib import Path
import numpy as np
from config import ENV_SCHEMA


class Policy:
    def __init__(self, bundle):
        root = Path(bundle)
        self.manifest = json.loads((root / "manifest.json").read_text())
        m = self.manifest
        if m.get("bundle_schema") != 1 or m.get("env_schema") != ENV_SCHEMA or m.get("action") != "tanh4_direction_abs_speed":
            raise ValueError("Incompatible policy contract")
        if m.get("obs_dim") != 24 or m.get("act_dim") != 4:
            raise ValueError("Incompatible policy dimensions")
        for name, expected in m["sha256"].items():
            if Path(name).name != name or hashlib.sha256((root/name).read_bytes()).hexdigest() != expected:
                raise ValueError("Policy integrity failure")
        if "policy.npz" not in m["sha256"]:
            raise ValueError("Missing policy digest")
        with np.load(root / "policy.npz", allow_pickle=False) as data:
            self.mean = data["mean"].copy()
            self.var = data["var"].copy()
            self.layers = [(data[f"w{i}"].copy(), data[f"b{i}"].copy()) for i in range(m["layers"])]
        if self.mean.shape != (24,) or self.var.shape != (24,) or (self.var < 0).any():
            raise ValueError("Invalid normalization")
        width = 24
        for w, b in self.layers:
            if w.ndim != 2 or w.shape[0] != width or b.shape != (w.shape[1],):
                raise ValueError("Invalid layer dimensions")
            width = w.shape[1]
        if width != 4 or not all(np.isfinite(x).all() for x in [self.mean,self.var]+[x for pair in self.layers for x in pair]):
            raise ValueError("Invalid policy parameters")

    def predict(self, observation):
        obs = np.asarray(observation, dtype=np.float32)
        if obs.shape != (24,) or not np.isfinite(obs).all():
            raise ValueError("Observation must be 24 finite values")
        x = np.clip((obs-self.mean)/np.sqrt(self.var+1e-8), -10, 10).astype(np.float32)
        for w,b in self.layers:
            x = np.tanh(x @ w + b)
        if not np.isfinite(x).all():
            raise ValueError("Nonfinite prediction")
        return x.astype(np.float32)
