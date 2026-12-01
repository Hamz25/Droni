"""Read-only evaluation. Final test results do not update best selection."""
import argparse
import json
from pathlib import Path
from checkpoints import CheckpointStore, atomic_json
from config import ENV_SCHEMA


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", required=True)
    ap.add_argument("--checkpoint", default="best")
    ap.add_argument("--split", choices=["validation", "test"], default="test")
    ap.add_argument("--gui", action="store_true")
    ap.add_argument("--report", required=True)
    args = ap.parse_args()
    from drone_env import GoToTargetAviary
    from ppo_tf import PPOAgent
    from evaluation import evaluate
    path = CheckpointStore(args.run).resolve(args.checkpoint)
    state = json.loads((path / "state.json").read_text())
    if state["env_schema"] != ENV_SCHEMA:
        raise ValueError("Environment version mismatch")
    c = state["provenance"]["config"]
    result = evaluate(PPOAgent.load(path), lambda: GoToTargetAviary(gui=args.gui, **c["environment"]),
                      c[args.split + "_seeds"], gui=args.gui)
    report = dict(generation=path.name, split=args.split, env_schema=ENV_SCHEMA, metrics=result,
                  flight_qualified=False)
    target = Path(args.report)
    if target.exists():
        raise FileExistsError("Report exists; choose a fresh path to preserve evidence")
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(target, report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
