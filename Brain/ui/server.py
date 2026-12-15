# Brain/ui/server.py
"""Droni saves UI: browse every saved generation by name and date, run one in the
simulator, and watch the replay on a map of the field.

    python Brain/ui/server.py --runs runs            # then open http://127.0.0.1:8765

Standard library only. It lives outside Brain/src on purpose: editing the UI must not
change the training source fingerprint, so it never blocks --resume.

Safety: binds to 127.0.0.1 by default. To reach it from another machine prefer an SSH
tunnel (ssh -L 8765:127.0.0.1:8765 user@server). If you bind another address, a random
access token is required. The server only launches Brain/src/play.py for generations
listed in a run's catalog.json; play.py re-verifies every checksum before loading.
"""
import argparse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "Brain" / "src"
INDEX = Path(__file__).with_name("index.html")
GEN_ID = re.compile(r"^g\d{6}-s\d{10}-[0-9a-f]{8}$")
REPLAY = re.compile(r"^[A-Za-z0-9_.-]{1,200}\.json$")
RUN_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,120}$")
MAX_JOBS = 2


def iso_mtime(path):
    return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return default


def atomic_write(path, value):
    tmp = path.with_name(path.name + f".tmp-{secrets.token_hex(4)}")
    tmp.write_text(json.dumps(value, indent=2))
    os.replace(tmp, path)


class Saves:
    """Read-only view of a runs folder (plus the UI's own labels.json per run)."""

    def __init__(self, root):
        self.root = Path(root).resolve()

    def runs(self):
        if not self.root.is_dir():
            return {}
        return {p.name: p for p in sorted(self.root.iterdir())
                if p.is_dir() and RUN_NAME.match(p.name) and (p / "catalog.json").is_file()}

    def run_path(self, name):
        path = self.runs().get(name)
        if path is None:
            raise LookupError("Unknown run")
        return path

    def summary(self, name, path):
        catalog = read_json(path / "catalog.json", {"entries": []})
        run = read_json(path / "run.json", {}) or {}
        env = (run.get("config") or {}).get("environment", {})
        mission = env.get("mission")
        labels = read_json(path / "labels.json", {}) or {}
        saves = []
        for e in catalog.get("entries", []):
            gen = path / "generations" / e["id"]
            if not gen.is_dir():
                continue
            state = read_json(gen / "state.json", {}) or {}
            v = state.get("validation") or None
            saves.append(dict(
                id=e["id"], run=name, label=labels.get(e["id"], ""), generation=e["generation"],
                steps=e["steps"], episodes=state.get("episodes"),
                saved_at=e.get("saved_at") or state.get("saved_at") or iso_mtime(gen),
                date_source="recorded" if (e.get("saved_at") or state.get("saved_at")) else "file time",
                latest=e["id"] == catalog.get("latest"), best=e["id"] == catalog.get("best"),
                score=e.get("score"),
                validation=None if not v else {k: v.get(k) for k in (
                    "success_rate", "crash_rate", "waypoint_rate", "mean_return", "n", "success_ci95")}))
        replays = sorted((path / "replays").glob("*.json")) if (path / "replays").is_dir() else []
        return dict(name=name, saves=saves, replays=len(replays),
                    device=run.get("compute_device"), env=env and {
                        "n_obstacles": env.get("n_obstacles"), "episode_len_sec": env.get("episode_len_sec"),
                        "speed_limit": env.get("speed_limit")},
                    mission=mission and {k: mission.get(k) for k in (
                        "area", "waypoints", "altitude", "order", "min_spacing")},
                    warm_start=read_json(path / "parent.json"))

    def all(self):
        return [self.summary(n, p) for n, p in self.runs().items()]

    def check_save(self, run, gen):
        path = self.run_path(run)
        if not GEN_ID.match(gen or ""):
            raise LookupError("Unknown save")
        ids = {e["id"] for e in read_json(path / "catalog.json", {"entries": []})["entries"]}
        if gen not in ids:
            raise LookupError("Save is no longer retained in this run")
        return path

    def label(self, run, gen, text):
        path = self.check_save(run, gen)
        text = " ".join(str(text).split())[:60]
        labels = read_json(path / "labels.json", {}) or {}
        if text:
            labels[gen] = text
        else:
            labels.pop(gen, None)
        atomic_write(path / "labels.json", labels)
        return text

    def replays(self, run):
        folder = self.run_path(run) / "replays"
        out = []
        for f in sorted(folder.glob("*.json"), reverse=True) if folder.is_dir() else []:
            doc = read_json(f) or {}
            out.append(dict(file=f.name, created_at=doc.get("created_at") or iso_mtime(f),
                            generation=doc.get("generation"), seed=doc.get("seed"),
                            summary=doc.get("summary"), episodes=len(doc.get("episodes", []))))
        return out

    def replay(self, run, name):
        if not REPLAY.match(name or ""):
            raise LookupError("Unknown replay")
        path = self.run_path(run) / "replays" / name
        if not path.is_file():
            raise LookupError("Unknown replay")
        return path.read_bytes()


class Jobs:
    def __init__(self, python):
        self.python, self.items, self.lock = python, {}, threading.Lock()

    def start(self, run_path, run, gen, seed, episodes, gui):
        with self.lock:
            if sum(j["status"] == "running" for j in self.items.values()) >= MAX_JOBS:
                raise RuntimeError(f"{MAX_JOBS} flights are already running; wait for one to finish")
            job_id = secrets.token_hex(6)
            cmd = [self.python, str(SRC / "play.py"), "--run", str(run_path), "--checkpoint", gen,
                   "--episodes", str(episodes), "--json"]
            if seed is not None:
                cmd += ["--seed", str(seed)]
            if gui:
                cmd.append("--gui")
            job = dict(id=job_id, run=run, generation=gen, seed=seed, episodes=episodes, gui=gui,
                       status="running", started=time.time(), log=[], result=None,
                       command=" ".join(cmd[1:]).replace(str(ROOT) + "/", ""))
            self.items[job_id] = job
        env = dict(os.environ, TF_CPP_MIN_LOG_LEVEL="3", PYTHONUNBUFFERED="1")
        try:
            proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, env=env)
        except OSError as exc:
            job.update(status="failed", log=[f"Could not start play.py: {exc}"], finished=time.time())
            return self.public(job)
        threading.Thread(target=self._follow, args=(job, proc), daemon=True).start()
        return self.public(job)

    def _follow(self, job, proc):
        for line in proc.stdout:
            line = line.rstrip()
            if line.startswith("{") and '"summary"' in line:
                job["result"] = read_json_line(line)
            elif line and not line.startswith(("[INFO]", "pybullet build")):
                job["log"] = (job["log"] + [line])[-60:]
        code = proc.wait()
        job["status"] = "done" if code == 0 and job["result"] else "failed"
        job["finished"] = time.time()

    def public(self, job):
        return {k: v for k, v in job.items()}

    def list(self):
        return sorted((self.public(j) for j in self.items.values()), key=lambda j: -j["started"])


def read_json_line(line):
    try:
        return json.loads(line)
    except ValueError:
        return None


def make_handler(saves, jobs, token, allowed_hosts):
    class Handler(BaseHTTPRequestHandler):
        server_version = "DroniSavesUI/1"

        def log_message(self, fmt, *args):
            if "/api/job" not in self.path:      # keep polling out of the console
                sys.stderr.write("%s %s\n" % (self.log_date_time_string(), fmt % args))

        # ---------- helpers
        def send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body, allow_nan=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                             "script-src 'self' 'unsafe-inline'; img-src 'self' data:")
            self.end_headers()
            self.wfile.write(data)

        def guard(self, post=False):
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
            if not token and host not in allowed_hosts:   # DNS-rebinding protection (local mode)
                self.send(403, {"error": "Host not allowed"})
                return False
            if token:
                given = self.headers.get("X-Droni-Token") or parse_qs(urlparse(self.path).query).get("token", [""])[0]
                if not secrets.compare_digest(given, token):
                    self.send(401, {"error": "Token required"})
                    return False
            if post and self.headers.get("X-Requested-With") != "droni-ui":
                self.send(403, {"error": "Missing UI header"})   # blocks cross-site form posts
                return False
            return True

        def body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > 10000:
                raise ValueError("Request too large")
            return json.loads(self.rfile.read(n) or b"{}")

        # ---------- routes
        def do_GET(self):
            url = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            if url.path in ("/", "/index.html"):
                if not self.guard():
                    return
                return self.send(200, INDEX.read_bytes(), "text/html; charset=utf-8")
            if not self.guard():
                return
            try:
                if url.path == "/api/status":
                    return self.send(200, dict(runs_root=str(saves.root), gui_available=bool(
                        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")),
                        python=jobs.python, now=datetime.now(timezone.utc).isoformat(timespec="seconds")))
                if url.path == "/api/runs":
                    return self.send(200, saves.all())
                if url.path == "/api/replays":
                    return self.send(200, saves.replays(q.get("run", "")))
                if url.path == "/api/replay":
                    return self.send(200, saves.replay(q.get("run", ""), q.get("file", "")))
                if url.path == "/api/jobs":
                    return self.send(200, jobs.list())
            except LookupError as exc:
                return self.send(404, {"error": str(exc)})
            self.send(404, {"error": "Not found"})

        def do_POST(self):
            url = urlparse(self.path)
            if not self.guard(post=True):
                return
            try:
                data = self.body()
                if url.path == "/api/play":
                    run, gen = str(data.get("run", "")), str(data.get("generation", ""))
                    path = saves.check_save(run, gen)
                    seed = data.get("seed")
                    if seed in ("", None):
                        seed = None
                    elif not (isinstance(seed, int) and 0 <= seed < 2**31):
                        raise ValueError("Seed must be a whole number")
                    episodes = data.get("episodes", 1)
                    if not (isinstance(episodes, int) and 1 <= episodes <= 5):
                        raise ValueError("Episodes must be 1 to 5")
                    return self.send(202, jobs.start(path, run, gen, seed, episodes, bool(data.get("gui"))))
                if url.path == "/api/label":
                    text = saves.label(str(data.get("run", "")), str(data.get("generation", "")),
                                       data.get("label", ""))
                    return self.send(200, {"label": text})
            except LookupError as exc:
                return self.send(404, {"error": str(exc)})
            except (ValueError, RuntimeError) as exc:
                return self.send(400, {"error": str(exc)})
            self.send(404, {"error": "Not found"})

    return Handler


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", default="runs", help="folder that contains your run directories")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--token", help="access token (generated automatically for non-local hosts)")
    ap.add_argument("--python", default=sys.executable,
                    help="interpreter for play.py (default: the one running this server)")
    args = ap.parse_args()
    try:
        loopback = args.host == "localhost" or ipaddress.ip_address(args.host).is_loopback
    except ValueError:
        loopback = False
    token = args.token or (None if loopback else secrets.token_urlsafe(16))
    allowed = {"localhost", "127.0.0.1", "::1"}
    saves = Saves(args.runs)
    server = ThreadingHTTPServer((args.host, args.port), make_handler(saves, Jobs(args.python), token, allowed))
    shown = "127.0.0.1" if loopback else args.host
    url = f"http://{shown}:{args.port}/" + (f"?token={token}" if token else "")
    print(f"Droni saves UI · runs folder: {saves.root}\nOpen {url}", flush=True)
    if not loopback:
        print("Warning: reachable from the network. Keep the token private; prefer an SSH tunnel.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
