## M5 update — 15 December 2026

| Milestone | Scope | Acceptance |
|---|---|---|
| M5 Field missions and saves | Polygon/rectangle field with random spaced waypoints and short visiting order; post-training flight of the latest (and best) generation; play.py replays; saves UI; algorithms report | 61 automated tests pass (mission geometry, sampling, ordering vs brute force, progression, replays, UI guards, plus all M4 tests) and a real 400 000-step CPU field run; physical flight not claimed |

Implemented scope now also includes multi-waypoint field missions inside a configurable area, with the unchanged 24-input/4-output contract. The trainer flies the latest generation (and the best one when it differs) when it reaches its step budget and saves replays. Any retained save can be flown by name from `play.py` or the saves UI, which lists saves by name and date and animates replays on a field map. Still excluded: agronomic sampling plans, spraying/sampling actions at a waypoint, wind and GPS error, real sensors and flight release. See [FIELD_MISSIONS.md](FIELD_MISSIONS.md), [SAVES_UI.md](SAVES_UI.md) and [ALGORITHMS.md](ALGORITHMS.md).
