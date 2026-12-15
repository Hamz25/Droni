# Brain/src/evaluation.py
"""Validation/test evaluation without updating normalization or policy."""
import math
import time
import numpy as np


def run_episode(agent, env, seed, gui=False, record=False, record_hz=10):
    """Fly one deterministic episode. With record=True the result carries a replay:
    the scenario (area, start, waypoints, obstacles) and a down-sampled trajectory."""
    obs, _ = env.reset(seed=seed)
    prev = env.pos[0].copy()
    path, total, steps = 0.0, 0.0, 0
    every = max(1, int(round(env.CTRL_FREQ / record_hz)))
    frames, events = [], []
    scenario = env.scenario() if record and hasattr(env, "scenario") else None
    wp = 0
    while True:
        action, _, _ = agent.act(agent.obs_rms(obs), deterministic=True)
        obs, reward, term, trunc, info = env.step(action)
        path += float(np.linalg.norm(env.pos[0] - prev))
        prev = env.pos[0].copy()
        total += reward
        steps += 1
        if record:
            reached = info.get("waypoints_reached", 0)
            if reached > wp:
                events.append(dict(t=round(steps / env.CTRL_FREQ, 3), type="waypoint", index=reached))
                wp = reached
            if steps % every == 0 or term or trunc:
                frames.append([round(steps / env.CTRL_FREQ, 3), *np.round(env.pos[0], 3).tolist(),
                               round(float(env.rpy[0, 2]), 3), round(float(np.linalg.norm(env.vel[0])), 3)])
        if gui:
            time.sleep(1 / env.CTRL_FREQ)
        if term or trunc:
            break
    episode = dict(seed=seed, success=bool(info["success"]), crashed=bool(info["crashed"]),
                   collision=bool(info["collision"]), out_of_bounds=bool(info.get("out_of_bounds", False)),
                   flipped=bool(info.get("flipped", False)), timeout=bool(trunc and not term),
                   return_=float(total), path_m=path, duration_s=steps / env.CTRL_FREQ,
                   waypoints_reached=int(info.get("waypoints_reached", int(info["success"]))),
                   waypoints_total=int(info.get("waypoints_total", 1)))
    if record:
        if scenario is not None:
            scenario["start"] = env.INIT_XYZS[0].tolist()
        episode["replay"] = dict(scenario=scenario, events=events,
                                 frame_fields=["t", "x", "y", "z", "yaw", "speed"], frames=frames)
    return episode


def summarize(episodes):
    n = len(episodes)
    sr = sum(e["success"] for e in episodes) / n
    cr = sum(e["crashed"] for e in episodes) / n
    distance = sum(e["path_m"] for e in episodes)
    collisions = sum(e["collision"] for e in episodes)
    reached = sum(e["waypoints_reached"] for e in episodes)
    planned = sum(e["waypoints_total"] for e in episodes)
    # Wilson 95% interval: finite sample uncertainty, not a flight guarantee.
    z = 1.96
    center = (sr + z*z/(2*n))/(1+z*z/n)
    half = z*math.sqrt(sr*(1-sr)/n+z*z/(4*n*n))/(1+z*z/n)
    return dict(episodes=episodes, n=n, success_rate=sr, crash_rate=cr,
                waypoint_rate=reached / planned if planned else 0.0,
                mean_return=float(np.mean([e["return_"] for e in episodes])),
                total_path_m=distance, collisions=collisions,
                collisions_per_100m=100*collisions/distance if distance > 1e-9 else None,
                success_ci95=[max(0, center-half), min(1, center+half)])


def evaluate(agent, env_factory, seeds, gui=False):
    if not seeds:
        raise ValueError("At least one evaluation seed required")
    env = env_factory()
    try:
        episodes = [run_episode(agent, env, seed, gui=gui) for seed in seeds]
    finally:
        env.close()
    return summarize(episodes)


def rank(result):
    """Lexicographic: fewer crashes, then more full missions, then more waypoints
    reached, then higher return. waypoint_rate equals success_rate for single-target
    runs, so older results rank exactly as before."""
    return [-result["crash_rate"], result["success_rate"],
            result.get("waypoint_rate", result["success_rate"]), result["mean_return"]]
