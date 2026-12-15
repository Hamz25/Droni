# Brain/src/checkpoints.py
"""Transactional generation repository. Linux advisory lock: one writer per run."""
from contextlib import contextmanager
from pathlib import Path
import fcntl
import hashlib
import json
import os
import shutil
import uuid


def atomic_json(path, value):
    path = Path(path)
    temp = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex)
    try:
        with temp.open("w") as f:
            json.dump(value, f, indent=2, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
        fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        temp.unlink(missing_ok=True)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@contextmanager
def run_lock(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    with (root / ".writer.lock").open("a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Another trainer owns this run") from exc
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


class CheckpointStore:
    def __init__(self, root, keep_last=5, keep_best=3):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.generations = self.root / "generations"
        self.generations.mkdir(exist_ok=True)
        if keep_last < 1 or keep_best < 1:
            raise ValueError("retention must be positive")
        self.keep_last, self.keep_best = keep_last, keep_best

    def catalog(self):
        path = self.root / "catalog.json"
        if not path.exists():
            return {"schema": 1, "latest": None, "best": None, "entries": []}
        data = json.loads(path.read_text())
        if data.get("schema") != 1:
            raise ValueError("Unsupported catalog schema")
        return data

    def resolve(self, selector="latest"):
        catalog = self.catalog()
        name = catalog.get(selector) if selector in ("latest", "best") else selector
        if not name or name not in {e["id"] for e in catalog["entries"]}:
            raise ValueError(f"No retained checkpoint: {selector}")
        path = self.generations / name
        hashes = json.loads((path / "sha256.json").read_text())
        for file, expected in hashes.items():
            if Path(file).name != file or digest(path / file) != expected:
                raise ValueError(f"Checkpoint integrity failure: {file}")
        return path

    def commit(self, agent, state, score=None):
        """Caller holds run_lock. score is [-crash_rate, success_rate, return]."""
        catalog = self.catalog()
        name = f"g{state['generation']:06d}-s{state['steps']:010d}-{uuid.uuid4().hex[:8]}"
        stage = self.generations / (".staging-" + name)
        stage.mkdir()
        try:
            agent.save(stage)
            atomic_json(stage / "state.json", state)
            hashes = {p.name: digest(p) for p in stage.iterdir() if p.is_file()}
            atomic_json(stage / "sha256.json", hashes)
            # Flush all model files before making the directory visible.
            for p in stage.iterdir():
                with p.open("rb") as f:
                    os.fsync(f.fileno())
            os.replace(stage, self.generations / name)
            fd = os.open(self.generations, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            entries = catalog["entries"] + [{"id": name, "generation": state["generation"],
                                            "steps": state["steps"], "score": score,
                                            "saved_at": state.get("saved_at")}]
            ranked = sorted([e for e in entries if e["score"] is not None],
                            key=lambda e: tuple(e["score"]), reverse=True)
            keep = {e["id"] for e in entries[-self.keep_last:] + ranked[:self.keep_best]}
            updated = {"schema": 1, "latest": name,
                       "best": ranked[0]["id"] if ranked else None,
                       "entries": [e for e in entries if e["id"] in keep]}
            atomic_json(self.root / "catalog.json", updated)
            for e in entries:
                if e["id"] not in keep:
                    shutil.rmtree(self.generations / e["id"])
            return name
        finally:
            if stage.exists():
                shutil.rmtree(stage)
