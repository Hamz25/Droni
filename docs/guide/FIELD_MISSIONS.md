# Field missions: an area and random waypoints

M5 turns "fly to one target" into "fly a mission across a field". You describe an area; every episode Droni scatters several random waypoints inside it, orders them into a short route from the drone's start, and the drone must visit them one after another without hitting obstacles or leaving the field.

## The idea first
The policy still sees exactly 24 numbers. Its first three inputs, `goal_rel`, always point at the **active** waypoint. When the drone gets within `reach_radius` of it, the environment pays a bonus and switches `goal_rel` to the next waypoint. This mirrors how PX4 or ArduPilot run a mission: the autopilot holds a list, but the position controller only ever chases the current setpoint. Keeping the contract unchanged means:

- exported bundles, the NumPy companion runtime, export parity and the safety gate work as before;
- a mission run can warm-start from an existing single-target generation with `--init-from` (same `droni-state24-tanh4-v2` schema);
- a real mission later (a soil-sampling grid, spray spots marked by a scout) can feed its own waypoint list to the same policy.

An episode ends with **success** when the last waypoint is reached, **crash** on obstacle contact, flip, altitude limits or flying more than `geofence_margin` outside the field, or **timeout** at `episode_len_sec`.

## Configure the field
Add a `mission` block inside `environment` (configs without it behave exactly as M4):

```json
"environment": {
  "n_obstacles": 3,
  "ctrl_freq": 30,
  "pyb_freq": 240,
  "episode_len_sec": 60.0,
  "speed_limit": 1.0,
  "mission": {
    "area": {"type": "rectangle", "width": 10.0, "length": 10.0, "center": [0.0, 0.0]},
    "waypoints": 5,
    "altitude": [1.0, 2.0],
    "min_spacing": 1.5,
    "edge_margin": 0.5,
    "order": "shortest",
    "reach_radius": 0.25,
    "geofence_margin": 1.0,
    "home": null,
    "waypoint_bonus": 5.0
  }
}
```

An irregular field is a polygon (corners in metres, in order, no crossing edges):

```json
"area": {"type": "polygon", "vertices": [[-5, -4], [6, -5], [7, 3], [1, 6], [-6, 4]]}
```

| Key | Default | Meaning |
|---|---|---|
| area | required | `rectangle` (width, length, optional center) or `polygon` (vertices) |
| waypoints | 5 | Points per mission, 1–20 |
| altitude | [1.0, 2.0] | Each waypoint's height is drawn from this range (simulator ceiling is 3 m) |
| min_spacing | 1.5 | Minimum metres between any two waypoints and between a waypoint and home |
| edge_margin | 0.5 | Waypoints and a random home stay this far inside the border |
| order | shortest | `shortest` (exact up to 10 points, else nearest-neighbour + 2-opt + Or-opt), `optimal`, `nearest`, `random`, `as_sampled` |
| reach_radius | 0.25 | Distance that counts as reaching a waypoint |
| geofence_margin | 1.0 | How far outside the field the drone may drift before the episode is a crash |
| home | null | `null` = random start inside the field each episode; `[x, y]` = fixed launch point |
| waypoint_bonus | 5.0 | Reward for each intermediate waypoint (the last one gives the usual +10) |

The loader fills every default into `run.json`, so a run records the full mission it trained on. Impossible settings (too many points for the spacing, home outside the field, a self-crossing polygon) are rejected before training starts. Obstacles are placed inside the field, clear of home and every waypoint. Why these particular algorithms were chosen, with measured comparisons, is in [ALGORITHMS.md](ALGORITHMS.md).

## Ready-made configs
| Config | Use |
|---|---|
| `server_field.json` | 10 × 10 m field, 5 waypoints, 3 obstacles, 60 s episodes, server profile |
| `server_field_polygon.json` | Same on a five-corner irregular field |
| `pi5_field.json` | Pi 5 training profile of the 10 × 10 m field |
| `smoke_field.json` | 4 × 4 m, 3 waypoints, 1 s — only checks the pipeline |

`eval_every` is 25 in the field configs because each validation episode can now last up to 60 s.

## Train
The fastest path is to warm-start from your best single-target model, because it already knows how to fly to a point:

```bash
python Brain/src/train.py --config Brain/config/server_field.json --device gpu --steps 2000000 \
  --out runs/field --init-from runs/server-pillars/generations/BEST_GENERATION_ID
```

Or start fresh:

```bash
python Brain/src/train.py --config Brain/config/server_field.json --device gpu --steps 2000000 --out runs/field
```

`metrics.csv` gains a `validation_waypoints` column (share of all planned waypoints reached on the validation seeds). Early in training this moves long before full-mission success does, so watch it together with the crash rate. Best-generation ranking is now: fewer crashes → more completed missions → more waypoints reached → higher return.

The budget above is a starting point, not a promise: a 400 000-step CPU run of this repository is reported in ALGORITHMS.md section 11. Longer missions need more training than single targets.

## When training finishes
When `--steps` is reached, `train.py` prints the validation results of **latest** and **best**, flies the latest generation on a fresh random field, and — when the best generation is a different one — flies the best too. Both replays are saved in `runs/field/replays/`. Options:

```bash
--play-after both        # default: latest, plus best when it differs
--play-after latest      # only the newest generation
--play-after best        # only the best generation
--play-after none        # skip it
--play-gui               # open the PyBullet window (on a desktop, not over SSH)
--play-episodes 3        # fly three different random fields each
```

Why both? Newer is not always better. In the 400 000-step run reported in ALGORITHMS.md the final generation crashed on 50 % of validation fields, while generation 275 completed 60 % of missions with 10 % crashes. One flight is one random field, so use `--play-episodes 3` or the test split (`evaluate.py --split test`) before drawing conclusions. A stop with Ctrl+C skips the flights: you asked it to stop.

## Watch it fly
On a computer with a desktop:

```bash
python Brain/src/play.py --run runs/field --checkpoint best --gui
```

The window shows the field boundary in green, numbered waypoints (green = active, yellow = upcoming, grey = reached), the planned route and the obstacles. On the headless server, leave out `--gui` and open the saved replay in the saves UI ([SAVES_UI.md](SAVES_UI.md)).

## Limits
Waypoints are random for training and testing; agronomic sampling plans (grid, zone) are not generated here. The field is flat and the simulated drone is still a Crazyflie-sized model with ideal sensing. Wind, GPS error and real sprayer payloads are not modelled. Each waypoint is reached, not hovered at for a sampling/spraying action. None of this is a flight qualification.
