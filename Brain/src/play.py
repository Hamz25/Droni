# Brain/src/play.py
"""Fly a saved generation in the simulator and record a replay.

Examples (run from the repository root):
  python Brain/src/play.py --run runs/field --checkpoint latest
  python Brain/src/play.py --run runs/field --checkpoint best --gui
  python Brain/src/play.py --run runs/field --checkpoint g000120-s0000122880-1a2b3c4d --seed 424242

Read-only for the run: it never changes catalog.json or a generation. Replays are
written to <run>/replays/ and are what the saves UI (Brain/ui) animates. Results are
from one simulated scenario, not a flight qualification.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets

from checkpoints import CheckpointStore, atomic_json
from config import ENV_SCHEMA


def pick_seed(config):
    """A fresh scenario seed that is not one of the run's validation/test seeds."""
    reserved = set(config["validation_seeds"]) | set(config["test_seeds"])
    while True:
        seed = 300000 + secrets.randbelow(700000)
        if seed not in reserved:
            return seed


def gui_available():
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def play(run, checkpoint="latest", seed=None, episodes=1, gui=False, save=True, agent=None):
    """Return a replay document; also save it under <run>/replays/ when save=True."""
    from drone_env import GoToTargetAviary
    from evaluation import run_episode, summarize
    if episodes < 1:
        raise ValueError("episodes must be positive")
    if gui and not gui_available():
        raise RuntimeError("--gui needs a desktop session (DISPLAY/WAYLAND_DISPLAY). On a headless "
                           "server, play without --gui and open the replay in the saves UI.")
    store = CheckpointStore(run)
    path = store.resolve(checkpoint)            # verifies sha256 of every file
    state = json.loads((path / "state.json").read_text())
    if state["env_schema"] != ENV_SCHEMA:
        raise ValueError("Environment version mismatch")
    config = state["provenance"]["config"]
    if agent is None:
        from ppo_tf import PPOAgent
        agent = PPOAgent.load(path)
    seed = pick_seed(config) if seed is None else int(seed)
    env = GoToTargetAviary(gui=gui, **config["environment"])
    try:
        eps = [run_episode(agent, env, seed + i, gui=gui, record=True) for i in range(episodes)]
    finally:
        env.close()
    summary = summarize([{k: v for k, v in e.items() if k != "replay"} for e in eps])
    summary.pop("episodes")
    catalog = store.catalog()
    created = datetime.now(timezone.utc)
    doc = dict(schema=1, kind="droni-replay", run=Path(run).name, generation=path.name,
               selector=checkpoint, latest=catalog["latest"] == path.name,
               best=catalog["best"] == path.name, created_at=created.isoformat(timespec="seconds"),
               saved_at=state.get("saved_at"), steps=state["steps"], seed=seed,
               environment={k: v for k, v in config["environment"].items()},
               validation={k: state["validation"][k] for k in
                           ("success_rate", "crash_rate", "waypoint_rate", "mean_return")
                           if state.get("validation") and k in state["validation"]},
               summary=summary, episodes=eps, flight_qualified=False)
    if save:
        folder = Path(run) / "replays"
        folder.mkdir(exist_ok=True)
        name = f"{created.strftime('%Y%m%dT%H%M%SZ')}-{path.name}-seed{seed}.json"
        atomic_json(folder / name, doc)
        doc["file"] = name
    return doc


def report(doc):
    s = doc["summary"]
    tag = " (latest)" if doc["latest"] else ""
    tag += " (best)" if doc["best"] else ""
    lines = [f"Generation {doc['generation']}{tag} · seed {doc['seed']}",
             f"  missions completed {s['success_rate']:.0%} · crashes {s['crash_rate']:.0%} · "
             f"waypoints reached {s['waypoint_rate']:.0%} · return {s['mean_return']:.2f}"]
    for e in doc["episodes"]:
        outcome = "success" if e["success"] else "crash" if e["crashed"] else "timeout"
        lines.append(f"  episode seed {e['seed']}: {outcome}, {e['waypoints_reached']}/"
                     f"{e['waypoints_total']} waypoints, {e['path_m']:.1f} m in {e['duration_s']:.1f} s")
    if doc.get("file"):
        lines.append(f"  replay saved: replays/{doc['file']} (open it in the saves UI)")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True, help="run directory, e.g. runs/field")
    ap.add_argument("--checkpoint", default="latest", help="latest, best or a generation id")
    ap.add_argument("--seed", type=int, help="scenario seed (default: a fresh random one)")
    ap.add_argument("--episodes", type=int, default=1)
    ap.add_argument("--gui", action="store_true", help="open the PyBullet window (needs a desktop)")
    ap.add_argument("--no-save", action="store_true", help="do not write a replay file")
    ap.add_argument("--json", action="store_true", help="print the replay summary as JSON")
    ap.add_argument("--device", choices=["cpu", "gpu"], default="cpu",
                    help="inference device; cpu is plenty for one drone")
    args = ap.parse_args()
    from compute import configure
    configure(args.device, 2)
    doc = play(args.run, args.checkpoint, args.seed, args.episodes, args.gui, not args.no_save)
    if args.json:
        print(json.dumps({k: doc[k] for k in ("run", "generation", "seed", "summary", "latest", "best")}
                         | {"file": doc.get("file")}, allow_nan=False))
    else:
        print(report(doc))


if __name__ == "__main__":
    main()
