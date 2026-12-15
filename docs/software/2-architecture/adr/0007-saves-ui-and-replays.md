# ADR 0007 — Post-training flight, replays and a local saves UI
Status: accepted, 2026-12-15.

Context: after training, the team wants to see the newest generation fly, and to find and run any save by its name and date without typing generation ids.

Decision: after reaching its step budget train.py flies `latest`, and also `best` when it is a different generation (configurable: both/latest/best/none), storing a replay JSON beside the run's generations. Flying both was chosen because a measured run showed the final generation crashing far more often than the best one. play.py flies any retained save (latest, best or id) headless or in the PyBullet GUI and records scenario + 10 Hz trajectory. Brain/ui/server.py (standard library) lists runs and saves with recorded `saved_at` times, stores human names in labels.json, launches play.py jobs, and serves a single-page viewer that animates replays. It binds to localhost, requires a token on any other address, validates every name against catalog.json and replays/, and lives outside Brain/src so UI edits never change the training fingerprint.

Consequences: no new dependencies; checkpoints stay immutable; old saves show file times instead of recorded times. Replays are simulation evidence only. A GUI flight needs a desktop session; headless servers use the browser viewer through an SSH tunnel.
