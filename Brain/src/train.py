# Brain/src/train.py
"""Run from the repository root. See docs/guide/TRAIN_ON_SERVER.md.

When the requested steps are reached, the latest generation is flown once in the simulator,
then the best generation too if it differs (--play-after both|latest|best|none). Their
replays are saved for the saves UI."""
import argparse
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
from importlib.metadata import distributions
import time

from checkpoints import CheckpointStore, atomic_json, run_lock
from config import ENV_SCHEMA, SIMULATOR_REV, load_config, source_hash


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default="Brain/config/server.json")
    ap.add_argument("--steps", type=int, default=100000, help="absolute total training steps")
    ap.add_argument("--out", default="runs/server")
    ap.add_argument("--device", choices=["cpu", "gpu"], default="cpu", help="GPU mode requires a working GPU; it never silently falls back")
    ap.add_argument("--resume", action="store_true", help="continue latest in the same run")
    ap.add_argument("--init-from", help="warm-start from retained generation directory into a NEW run")
    ap.add_argument("--play-after", choices=["both", "latest", "best", "none"], default="both",
                    help="after reaching --steps, fly the latest generation (and the best one too when "
                         "it differs, with 'both') and save replays")
    ap.add_argument("--play-gui", action="store_true", help="open the PyBullet window for that flight")
    ap.add_argument("--play-episodes", type=int, default=1)
    args = ap.parse_args()
    if args.steps < 1 or (args.resume and args.init_from):
        ap.error("steps must be positive; resume and init-from are exclusive")
    c = load_config(args.config)
    from compute import configure
    tf, compute_info = configure(args.device, c["threads"])
    print(json.dumps({"compute": compute_info}), flush=True)
    import numpy as np
    from drone_env import GoToTargetAviary
    from ppo_tf import PPOAgent
    from evaluation import evaluate, rank
    tf.keras.utils.set_random_seed(c["seed"])
    out = Path(args.out)
    finished = False
    with run_lock(out):
        store = CheckpointStore(out, c["keep_last"], c["keep_best"])
        run_file = out / "run.json"
        generation, steps, episodes = 0, 0, 0
        scenario_rng = np.random.default_rng(c["seed"])
        provenance = dict(config=c, env_schema=ENV_SCHEMA, simulator_revision=SIMULATOR_REV,
                          source_sha256=source_hash(), compute_device=args.device)
        if args.resume:
            old = json.loads(run_file.read_text())
            if old != provenance:
                raise ValueError("Resume config/source differs. Use original files or start a new run with --init-from")
            path = store.resolve("latest")
            state = json.loads((path / "state.json").read_text())
            agent = PPOAgent.load(path)
            generation, steps, episodes = state["generation"], state["steps"], state["episodes"]
            scenario_rng.bit_generator.state = state["scenario_rng"]
        else:
            if run_file.exists() or store.catalog()["latest"]:
                raise ValueError("Run exists: use --resume or a new --out directory")
            agent = PPOAgent(24, 4, seed=c["seed"], **c["agent"])
            if args.init_from:
                path = Path(args.init_from)
                parent_store = CheckpointStore(path.parent.parent)
                path = parent_store.resolve(path.name)
                parent = json.loads((path / "state.json").read_text())
                if parent["env_schema"] != ENV_SCHEMA:
                    raise ValueError("Warm-start environment schema mismatch")
                trained = PPOAgent.load(path)
                if trained.hidden != agent.hidden:
                    raise ValueError("Warm-start network architecture mismatch")
                agent.actor.set_weights(trained.actor.get_weights())
                agent.critic.set_weights(trained.critic.get_weights())
                agent.log_std.assign(trained.log_std)
                agent.obs_rms = trained.obs_rms
                atomic_json(out / "parent.json", {"generation": str(path.resolve()), "mode": "warm-start; new optimizer"})
            atomic_json(run_file, provenance)
            (out / "environment.txt").write_text("\n".join(sorted(
                f"{d.metadata['Name']}=={d.version}" for d in distributions())) + "\n")
        atomic_json(out / "compute.json", compute_info)
        if args.steps <= steps:
            print(f"Already at {steps} steps; no update needed")
            return
        stop = [False]
        def request_stop(signum, frame):
            stop[0] = True
            print("Stop requested; finishing current rollout/update and saving", flush=True)
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, request_stop)
        env = GoToTargetAviary(gui=False, **c["environment"])
        def reset():
            return env.reset(seed=int(scenario_rng.integers(0, 100000)))[0]
        obs = reset()
        start_time, start_steps = time.monotonic(), steps
        fields = ["generation", "steps", "episodes", "policy_loss", "value_loss", "approx_kl", "train_steps_per_s", "validation_success", "validation_crash", "validation_waypoints"]
        log_path = out / "metrics.csv"
        try:
            with log_path.open("a", newline="") as log:
                writer = csv.DictWriter(log, fieldnames=fields)
                if log_path.stat().st_size == 0:
                    writer.writeheader()
                while steps < args.steps and not stop[0]:
                    batch = {k: [] for k in ("obs", "act", "logp", "rew", "val", "done")}
                    raw = []
                    for _ in range(min(c["rollout"], args.steps-steps)):
                        # Normalizer frozen across this rollout and its PPO update.
                        raw.append(obs.copy())
                        o = agent.obs_rms(obs)
                        latent, logp, val = agent.act(o)
                        nxt, reward, term, trunc, info = env.step(np.tanh(latent))
                        if trunc and not term:
                            reward += agent.gamma * agent.value(agent.obs_rms(nxt))
                        for key, value in zip(batch, (o, latent, logp, reward, val, float(term or trunc))):
                            batch[key].append(value)
                        obs = nxt
                        steps += 1
                        if term or trunc:
                            episodes += 1
                            obs = reset()
                    arr = {k: np.asarray(v, np.float32) for k,v in batch.items()}
                    adv, ret = agent.compute_gae(arr["rew"], arr["val"], arr["done"], agent.value(agent.obs_rms(obs)))
                    stats = agent.update(arr["obs"], arr["act"], arr["logp"], adv, ret)
                    agent.obs_rms.update(np.asarray(raw))
                    generation += 1
                    result = None
                    if generation % c["eval_every"] == 0 or steps == args.steps or stop[0]:
                        result = evaluate(agent, lambda: GoToTargetAviary(gui=False, **c["environment"]), c["validation_seeds"])
                    state = dict(generation=generation, steps=steps, episodes=episodes,
                                 saved_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                 scenario_rng=scenario_rng.bit_generator.state,
                                 env_schema=ENV_SCHEMA, validation=result, statistics=stats,
                                 provenance=provenance, compute=compute_info)
                    name = store.commit(agent, state, rank(result) if result else None)
                    row = dict(generation=generation, steps=steps, episodes=episodes, **stats,
                               train_steps_per_s=(steps-start_steps)/(time.monotonic()-start_time),
                               validation_success=result["success_rate"] if result else "",
                               validation_crash=result["crash_rate"] if result else "",
                               validation_waypoints=result["waypoint_rate"] if result else "")
                    writer.writerow(row)
                    log.flush()
                    print(json.dumps({"saved": name, **row}), flush=True)
                finished = steps >= args.steps and not stop[0]
        finally:
            env.close()
    if finished and args.play_after != "none":
        play_after_training(out, args.play_after, args.play_gui, args.play_episodes)


def play_after_training(out, selector, gui, episodes):
    """Compare latest and best, then fly them. Never fails the training run."""
    if selector == "none":
        return
    from checkpoints import CheckpointStore
    from play import play, report, gui_available
    catalog = CheckpointStore(out).catalog()
    for label in ("latest", "best"):
        name = catalog.get(label)
        if not name:
            continue
        v = json.loads((out / "generations" / name / "state.json").read_text()).get("validation")
        if v:
            print(f"{label:6} {name}: success {v['success_rate']:.0%}, crash {v['crash_rate']:.0%}, "
                  f"waypoints {v.get('waypoint_rate', v['success_rate']):.0%}", flush=True)
    differ = bool(catalog["best"]) and catalog["best"] != catalog["latest"]
    if selector == "both":
        targets = ["latest", "best"] if differ else ["latest"]
    elif selector == "best" and not catalog["best"]:
        targets = ["latest"]
    else:
        targets = [selector]
    if selector == "latest" and differ:
        print("Note: best differs from latest. Fly it with: python Brain/src/play.py "
              f"--run {out} --checkpoint best", flush=True)
    if gui and not gui_available():
        print("No desktop session found; playing headless (replays still saved).", flush=True)
        gui = False
    for target in targets:
        try:
            print(report(play(out, target, episodes=episodes, gui=gui)), flush=True)
        except Exception as exc:  # training work is already committed; report and continue
            print(f"Post-training play of {target} skipped: {exc}", flush=True)


if __name__ == "__main__":
    main()
