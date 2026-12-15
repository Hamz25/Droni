# Saves UI: find a save by name and date, fly it, watch the replay

Training keeps generations (saves) under `runs/<run>/generations/`. The saves UI is a small web page that lists every retained save of every run, lets you name them, flies any of them in the simulator, and animates the flight on a map of the field.

## Start it
On the machine that holds `runs/` (the server or your laptop), inside the project's virtual environment:

```bash
python Brain/ui/server.py --runs runs
```

Open the printed address, `http://127.0.0.1:8765/`. It uses only the Python standard library; flights reuse the training environment you already installed.

From your laptop to the headless server, use an SSH tunnel instead of exposing the port:

```bash
ssh -L 8765:127.0.0.1:8765 USER@SERVER      # replace with your user and host
```

then open `http://127.0.0.1:8765/` on the laptop. If you really need it on the network, `--host 0.0.0.0` makes the server generate a random token and print a URL containing it; anyone without the token gets 401.

## What you can do
- **Runs** (left): every folder under `runs/` that has a `catalog.json`, with its field size, waypoint count, number of saves and replays.
- **Saves table**: name, run, saved date and time (your local time zone), steps, and the validation results stored with the save — missions completed, crash rate, waypoints reached. `LATEST` and `BEST` badges come straight from `catalog.json`.
- **Find by name and date**: the search box matches the name, run and generation id; *Saved from/to* filter by day; sort by newest, oldest, best validation or name.
- **Rename**: give a save a readable name (e.g. "Before obstacles"). Names live in `runs/<run>/labels.json`; checkpoints are never modified.
- **Fly**: choose a scenario seed (blank = a new random field), 1–5 episodes, and on a desktop machine optionally the PyBullet window. The flight runs `Brain/src/play.py` in the background; its progress appears under *Flights*.
- **Replay**: a top-down map of the field with numbered waypoints, obstacles, the planned route and the flown path coloured by altitude, with play/pause, speed and a timeline. Below it, altitude (blue) and speed (red) over time with a green tick at every waypoint reached. Outcome, waypoints, path length and duration are summarised under the map.

Every finished training run also leaves replays of its latest and best generations (see `--play-after` in FIELD_MISSIONS.md), so a new run appears with something to watch.

## Same thing from the terminal

```bash
python Brain/src/play.py --run runs/field --checkpoint latest
python Brain/src/play.py --run runs/field --checkpoint best --episodes 3
python Brain/src/play.py --run runs/field --checkpoint g000480-s0000491520-1a2b3c4d --seed 424242 --gui
```

`--checkpoint` takes `latest`, `best` or a generation id. Without `--seed` each flight draws a fresh field that is never one of the run's validation or test seeds; the seed is printed and stored so you can repeat a flight exactly. Replays are written to `runs/<run>/replays/<time>-<generation>-seed<seed>.json`; `--no-save` skips that.

## Dates
New saves record `saved_at` (UTC) in `state.json` and `catalog.json`. Saves made before M5 have no recorded time, so the UI shows the generation folder's modification time and marks it "file time" in the tooltip.

## Safety and limits
- Read-only for training artifacts: the UI never edits `catalog.json` or a generation. `play.py` re-checks every SHA-256 before loading weights.
- Only saves listed in a run's catalog can be flown; run, generation and replay names are validated, so a request cannot reach other files.
- At most two flights run at once. Flying while training continues is fine, but the trainer may prune a save you were looking at; refresh to see the current list.
- The UI lives in `Brain/ui/`, outside `Brain/src/`, so editing it never changes the source fingerprint that `--resume` checks.
- A replay is one simulated flight. It is evidence for discussion, not flight qualification.
