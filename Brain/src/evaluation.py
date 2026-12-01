"""Validation/test evaluation without updating normalization or policy."""
import math
import time
import numpy as np


def evaluate(agent, env_factory, seeds, gui=False):
    if not seeds:
        raise ValueError("At least one evaluation seed required")
    env = env_factory()
    episodes = []
    try:
        for seed in seeds:
            obs, _ = env.reset(seed=seed)
            prev = env.pos[0].copy()
            path, total, steps = 0.0, 0.0, 0
            while True:
                action, _, _ = agent.act(agent.obs_rms(obs), deterministic=True)
                obs, reward, term, trunc, info = env.step(action)
                path += float(np.linalg.norm(env.pos[0] - prev))
                prev = env.pos[0].copy()
                total += reward
                steps += 1
                if gui:
                    time.sleep(1 / env.CTRL_FREQ)
                if term or trunc:
                    break
            episodes.append(dict(seed=seed, success=bool(info["success"]),
                                 crashed=bool(info["crashed"]), collision=bool(info["collision"]),
                                 timeout=bool(trunc and not term), return_=float(total),
                                 path_m=path, duration_s=steps / env.CTRL_FREQ))
    finally:
        env.close()
    n = len(episodes)
    sr = sum(e["success"] for e in episodes) / n
    cr = sum(e["crashed"] for e in episodes) / n
    distance = sum(e["path_m"] for e in episodes)
    collisions = sum(e["collision"] for e in episodes)
    # Wilson 95% interval: finite sample uncertainty, not a flight guarantee.
    z = 1.96
    center = (sr + z*z/(2*n))/(1+z*z/n)
    half = z*math.sqrt(sr*(1-sr)/n+z*z/(4*n*n))/(1+z*z/n)
    return dict(episodes=episodes, n=n, success_rate=sr, crash_rate=cr,
                mean_return=float(np.mean([e["return_"] for e in episodes])),
                total_path_m=distance, collisions=collisions,
                collisions_per_100m=100*collisions/distance if distance > 1e-9 else None,
                success_ci95=[max(0, center-half), min(1, center+half)])


def rank(result):
    return [-result["crash_rate"], result["success_rate"], result["mean_return"]]
