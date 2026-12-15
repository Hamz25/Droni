# Brain/tests/test_ui.py
"""Saves UI server: listing, labels and request guards (no browser needed)."""
import importlib.util
import json
from pathlib import Path
import threading
import urllib.error
import urllib.request
import pytest
from checkpoints import CheckpointStore
from config import ENV_SCHEMA

UI = Path(__file__).parents[1] / "ui" / "server.py"
spec = importlib.util.spec_from_file_location("droni_ui_server", UI)
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)


class FakeAgent:
    def save(self, path):
        (Path(path) / "model").write_text("x")


def make_run(root, name="field", n=3):
    store = CheckpointStore(root / name, keep_last=5, keep_best=2)
    ids = []
    for i in range(1, n + 1):
        v = dict(success_rate=i / 10, crash_rate=0.0, waypoint_rate=i / 5, mean_return=i, n=10, success_ci95=[0, 1])
        ids.append(store.commit(FakeAgent(), dict(generation=i, steps=i * 1024, episodes=i, env_schema=ENV_SCHEMA,
                                                  saved_at=f"2026-12-1{i}T10:00:00+00:00", validation=v),
                                [0, v["success_rate"], v["waypoint_rate"], i]))
    (root / name / "run.json").write_text(json.dumps({"config": {"environment": {
        "n_obstacles": 3, "mission": {"area": {"type": "rectangle", "width": 10, "length": 10}, "waypoints": 5}}}}))
    return ids


def test_listing_dates_badges_and_labels(tmp_path):
    ids = make_run(tmp_path)
    (tmp_path / "not-a-run").mkdir()
    saves = ui.Saves(tmp_path)
    [run] = saves.all()
    assert run["name"] == "field" and run["mission"]["waypoints"] == 5
    by_id = {s["id"]: s for s in run["saves"]}
    assert by_id[ids[-1]]["latest"] and by_id[ids[-1]]["best"]
    assert by_id[ids[0]]["saved_at"].startswith("2026-12-11") and by_id[ids[0]]["date_source"] == "recorded"
    assert saves.label("field", ids[0], "  Before   obstacles ") == "Before obstacles"
    assert saves.summary("field", tmp_path / "field")["saves"][0]["label"] == "Before obstacles"
    saves.label("field", ids[0], "")
    assert json.loads((tmp_path / "field" / "labels.json").read_text()) == {}


@pytest.mark.parametrize("run,gen", [("../field", None), ("field", "g000001-s0000001024-zzzzzzzz"),
                                     ("field", "../../etc/passwd"), ("missing", None)])
def test_unknown_or_hostile_names_are_rejected(tmp_path, run, gen):
    ids = make_run(tmp_path)
    with pytest.raises(LookupError):
        ui.Saves(tmp_path).check_save(run, gen or ids[0])


def test_replay_names_cannot_escape(tmp_path):
    make_run(tmp_path)
    (tmp_path / "field" / "replays").mkdir()
    (tmp_path / "field" / "replays" / "ok.json").write_text('{"seed": 1}')
    saves = ui.Saves(tmp_path)
    assert json.loads(saves.replay("field", "ok.json"))["seed"] == 1
    for bad in ("../catalog.json", "..", "ok.txt", "/etc/passwd"):
        with pytest.raises(LookupError):
            saves.replay("field", bad)


@pytest.fixture
def server(tmp_path):
    ids = make_run(tmp_path)
    httpd = ui.ThreadingHTTPServer(("127.0.0.1", 0), ui.make_handler(
        ui.Saves(tmp_path), ui.Jobs("python"), None, {"localhost", "127.0.0.1"}))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}", ids
    httpd.shutdown()


def call(url, body=None, headers=None):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                 headers=headers or {}, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_http_guards(server):
    base, ids = server
    code, body = call(base + "/api/runs")
    assert code == 200 and json.loads(body)[0]["name"] == "field"
    assert call(base + "/")[0] == 200
    assert call(base + "/api/runs", headers={"Host": "attacker.example"})[0] == 403
    assert call(base + "/api/label", {"run": "field", "generation": ids[0], "label": "x"})[0] == 403
    ok = call(base + "/api/label", {"run": "field", "generation": ids[0], "label": "x"},
              {"X-Requested-With": "droni-ui"})
    assert ok[0] == 200
    bad = call(base + "/api/play", {"run": "field", "generation": ids[0], "episodes": 50},
               {"X-Requested-With": "droni-ui"})
    assert bad[0] == 400


def test_token_mode(tmp_path):
    make_run(tmp_path)
    httpd = ui.ThreadingHTTPServer(("127.0.0.1", 0), ui.make_handler(
        ui.Saves(tmp_path), ui.Jobs("python"), "secret", {"localhost"}))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        assert call(base + "/api/runs")[0] == 401
        assert call(base + "/api/runs?token=secret")[0] == 200
        assert call(base + "/api/runs", headers={"X-Droni-Token": "secret", "Host": "192.168.1.20"})[0] == 200
    finally:
        httpd.shutdown()
