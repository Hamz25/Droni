# Brain/tests/test_mission.py
import itertools
import json
from pathlib import Path
import numpy as np
import pytest
from config import ENV_SCHEMA, load_config
from mission import (MissionSpec, normalize, point_in_polygon, outside_distance, edge_distance,
                     nearest_neighbour_order, two_opt, improve, optimal_order, path_length)

CONFIG = Path(__file__).parents[1] / "config"
SQUARE = {"area": {"type": "rectangle", "width": 10.0, "length": 10.0}}
L_SHAPE = {"area": {"type": "polygon", "vertices": [[0, 0], [8, 0], [8, 3], [3, 3], [3, 8], [0, 8]]}}


def test_defaults_are_filled_and_recorded():
    m = normalize(dict(SQUARE))
    assert m["waypoints"] == 5 and m["order"] == "shortest" and m["area"]["center"] == [0.0, 0.0]
    c = load_config(CONFIG / "server_field.json")
    assert c["environment"]["mission"]["area"]["type"] == "rectangle"


@pytest.mark.parametrize("bad", [
    {},                                                                     # no area
    {"area": {"type": "circle"}},
    {"area": {"type": "polygon", "vertices": [[0, 0], [4, 4], [4, 0], [0, 4]]}},  # bow-tie
    {**SQUARE, "waypoints": 0},
    {**SQUARE, "waypoints": 21},
    {**SQUARE, "altitude": [2.0, 1.0]},
    {**SQUARE, "altitude": [1.0, 2.9]},                                     # above ceiling margin
    {**SQUARE, "order": "zigzag"},
    {**SQUARE, "home": [50.0, 0.0]},                                        # home outside
    {**SQUARE, "waypoints": 20, "min_spacing": 6.0},                         # cannot fit
    {**SQUARE, "speed": 3},                                                 # unknown key
])
def test_invalid_missions_are_rejected(bad):
    with pytest.raises(ValueError):
        normalize(bad)


def test_geometry_on_concave_field():
    poly = np.array(L_SHAPE["area"]["vertices"], float)
    assert point_in_polygon(1, 1, poly) and point_in_polygon(1, 7, poly)
    assert not point_in_polygon(6, 6, poly)                  # the notch of the L
    assert outside_distance(6, 6, poly) == pytest.approx(3.0)
    assert outside_distance(1, 1, poly) == 0
    assert edge_distance(1.5, 1.0, poly) == pytest.approx(1.0)


@pytest.mark.parametrize("cfg", [SQUARE, L_SHAPE])
def test_sampled_waypoints_respect_area_margin_and_spacing(cfg):
    spec = MissionSpec(normalize({**cfg, "waypoints": 6, "min_spacing": 1.2, "edge_margin": 0.4}))
    for seed in range(30):
        sc = spec.sample(np.random.default_rng(seed))
        pts = np.vstack([sc.start[None, :2], sc.waypoints[:, :2]])
        assert len(sc.waypoints) == 6
        for x, y in pts:
            assert point_in_polygon(x, y, spec.polygon)
            assert edge_distance(x, y, spec.polygon) >= 0.4 - 1e-9
        d = np.linalg.norm(pts[:, None] - pts[None], axis=2) + np.eye(len(pts)) * 99
        assert d.min() >= 1.2 - 1e-9
        assert np.all((sc.waypoints[:, 2] >= 1.0) & (sc.waypoints[:, 2] <= 2.0))
        # The visiting order is a permutation of the sampled set.
        assert sorted(map(tuple, sc.waypoints.round(9))) == sorted(map(tuple, sc.sampled.round(9)))


def test_sampling_is_deterministic_per_seed():
    spec = MissionSpec(normalize(dict(SQUARE)))
    a, b = spec.sample(np.random.default_rng(7)), spec.sample(np.random.default_rng(7))
    np.testing.assert_array_equal(a.waypoints, b.waypoints)
    np.testing.assert_array_equal(a.start, b.start)


def test_ordering_quality_against_brute_force():
    rng = np.random.default_rng(3)
    for _ in range(25):
        pts, home = rng.uniform(0, 10, (6, 3)), rng.uniform(0, 10, 3)
        brute = min(path_length(pts[list(p)], home) for p in itertools.permutations(range(6)))
        nn = nearest_neighbour_order(pts, home)
        L_nn = path_length(pts[nn], home)
        L_2opt = path_length(pts[two_opt(nn, pts, home)], home)
        L_imp = path_length(pts[improve(nn, pts, home)], home)
        L_opt = path_length(pts[optimal_order(pts, home)], home)
        assert L_opt == pytest.approx(brute)
        assert brute - 1e-9 <= L_imp <= L_2opt + 1e-9 <= L_nn + 2e-9


def test_shortest_order_uses_exact_solution_for_small_missions():
    spec = MissionSpec(normalize({**SQUARE, "waypoints": 6}))
    sc = spec.sample(np.random.default_rng(11))
    brute = min(path_length(sc.sampled[list(p)], sc.start) for p in itertools.permutations(range(6)))
    assert path_length(sc.waypoints, sc.start) == pytest.approx(brute)


def mission_env(**mission):
    from drone_env import GoToTargetAviary
    m = normalize({**SQUARE, **mission})
    return GoToTargetAviary(n_obstacles=3, episode_len_sec=0.5, mission=m)


def test_mission_env_contract_determinism_and_obstacles():
    env = mission_env(waypoints=4)
    try:
        first, _ = env.reset(seed=21)
        wps, obst = env.waypoints.copy(), list(env._obstacle_specs)
        again, _ = env.reset(seed=21)
        assert first.shape == (24,) and env.SCHEMA == ENV_SCHEMA
        np.testing.assert_allclose(first, again, atol=1e-6)
        np.testing.assert_array_equal(wps, env.waypoints)
        np.testing.assert_allclose(first[:3], env.waypoints[0] - env.pos[0], atol=1e-6)
        assert obst == env._obstacle_specs and len(obst) == 3
        for x, y, r in obst:   # obstacles stay inside the field and clear of every waypoint
            assert env.mission.outside(x, y) == 0
            assert np.min(np.hypot(env.waypoints[:, 0] - x, env.waypoints[:, 1] - y)) >= r + 0.6 - 1e-9
        sc = env.scenario()
        assert len(sc["waypoints"]) == 4 and len(sc["area"]) == 4 and sc["mission"]
    finally:
        env.close()


def test_waypoint_progression_bonus_and_success():
    env = mission_env(waypoints=3, waypoint_bonus=5.0)
    try:
        env.reset(seed=4)
        env.waypoints[0] = env.pos[0].copy()
        env.target = env.waypoints[0].copy()
        env._prev_dist = 0.0
        reward, done, info = env._reward_and_done(False, {})
        assert not done and info["waypoints_reached"] == 1 and env.wp_index == 1
        assert reward > 4.0                                   # bonus minus small costs
        np.testing.assert_allclose(env._computeObs()[:3], env.waypoints[1] - env.pos[0], atol=1e-6)
        env.wp_index = 2
        env.waypoints[2] = env.pos[0].copy()
        env.target = env.waypoints[2].copy()
        _, done, info = env._reward_and_done(False, {})
        assert done and info["success"] and info["waypoints_reached"] == 3
    finally:
        env.close()


def test_geofence_follows_the_polygon():
    env = mission_env()
    try:
        env.reset(seed=1)
        assert env.mission.outside(6.5, 0) == pytest.approx(1.5)   # 1.5 m beyond a 5 m edge
        assert env.mission.outside(6.5, 0) > env.mission.geofence_margin
        assert env.mission.outside(5.5, 0) < env.mission.geofence_margin
    finally:
        env.close()


def test_legacy_task_is_unchanged():
    """No mission block: same scenario stream and single waypoint as before."""
    from drone_env import GoToTargetAviary
    env = GoToTargetAviary(n_obstacles=2, episode_len_sec=0.2)
    try:
        env.reset(seed=10)
        assert env.waypoints.shape == (1, 3) and env.mission is None
        rng = np.random.default_rng(10)
        start = np.array([rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(0.8, 1.2)])
        np.testing.assert_allclose(env.INIT_XYZS[0], start)
        _, _, info = env._reward_and_done(False, {})
        assert info["waypoints_total"] == 1
    finally:
        env.close()


def test_summary_waypoint_rate_and_rank_compatibility():
    from evaluation import summarize, rank
    eps = [dict(success=True, crashed=False, path_m=5, collision=False, return_=3, waypoints_reached=5, waypoints_total=5),
           dict(success=False, crashed=True, path_m=2, collision=True, return_=-9, waypoints_reached=2, waypoints_total=5)]
    s = summarize(eps)
    assert s["waypoint_rate"] == pytest.approx(0.7) and s["success_rate"] == 0.5
    old = dict(crash_rate=0.0, success_rate=0.4, mean_return=1.0)          # pre-mission result
    assert rank(old) == [0.0, 0.4, 0.4, 1.0]
    assert rank(dict(old, waypoint_rate=0.9)) > rank(dict(old, waypoint_rate=0.5))


def test_play_records_replay_without_touching_catalog(tmp_path):
    from ppo_tf import PPOAgent
    from checkpoints import CheckpointStore
    from play import play, report
    c = load_config(CONFIG / "smoke_field.json")
    store = CheckpointStore(tmp_path / "run")
    agent = PPOAgent(24, 4, hidden=[8, 8])
    name = store.commit(agent, dict(generation=1, steps=32, env_schema=ENV_SCHEMA, validation=None,
                                    saved_at="2026-12-15T00:00:00+00:00",
                                    provenance={"config": c}), [0, 0, 0, 0])
    before = (tmp_path / "run" / "catalog.json").read_text()
    assert json.loads(before)["entries"][0]["saved_at"] == "2026-12-15T00:00:00+00:00"
    doc = play(tmp_path / "run", "latest", seed=123456)
    assert (tmp_path / "run" / "catalog.json").read_text() == before
    saved = json.loads((tmp_path / "run" / "replays" / doc["file"]).read_text())
    ep = saved["episodes"][0]
    assert saved["generation"] == name and saved["latest"] and saved["seed"] == 123456
    assert ep["replay"]["frames"] and len(ep["replay"]["scenario"]["waypoints"]) == 3
    assert len(ep["replay"]["frames"][0]) == len(ep["replay"]["frame_fields"])
    assert "Generation" in report(doc)
    with pytest.raises(RuntimeError, match="desktop"):
        import os
        os.environ.pop("DISPLAY", None); os.environ.pop("WAYLAND_DISPLAY", None)
        play(tmp_path / "run", "latest", gui=True)


def test_post_training_play_flies_latest_and_best(tmp_path):
    from ppo_tf import PPOAgent
    from checkpoints import CheckpointStore
    from train import play_after_training
    c = load_config(CONFIG / "smoke_field.json")
    run = tmp_path / "run"
    store = CheckpointStore(run)
    v = dict(success_rate=0.5, crash_rate=0.0, waypoint_rate=0.5, mean_return=1.0)
    for g, crash in ((1, 0.0), (2, 0.5)):                 # newer generation crashes more
        store.commit(PPOAgent(24, 4, hidden=[8, 8]), dict(
            generation=g, steps=g * 32, env_schema=ENV_SCHEMA, provenance={"config": c},
            validation=dict(v, crash_rate=crash)), [-crash, 0.5, 0.5, 1.0])
    cat = store.catalog()
    assert cat["best"] != cat["latest"]
    play_after_training(run, "both", False, 1)
    flown = sorted(json.loads(p.read_text())["generation"] for p in (run / "replays").glob("*.json"))
    assert flown == sorted([cat["best"], cat["latest"]])
    play_after_training(run, "none", False, 1)
    assert len(list((run / "replays").glob("*.json"))) == 2
