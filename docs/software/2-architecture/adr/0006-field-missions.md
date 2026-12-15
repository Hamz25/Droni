# ADR 0006 — Field missions feed one active waypoint through the unchanged contract
Status: accepted, 2026-12-15.

Context: the drone is meant for agricultural fields. Training needs an area with several random points to visit, instead of one target near the origin. The observation contract (droni-state24-tanh4-v2), exported bundles, NumPy companion and safety gate already depend on 24 inputs.

Decision: add an optional `environment.mission` block (mission.py). Fields are rectangles or simple polygons; waypoints are drawn by rejection sampling with minimum spacing and an edge margin; the route is ordered by exact Held-Karp up to 10 points, otherwise nearest-neighbour + 2-opt + Or-opt. The environment exposes only the active waypoint through goal_rel and switches to the next one on arrival (bonus 5, final +10). The geofence is the polygon plus a margin. Validation adds waypoint_rate; ranking becomes crash → success → waypoint rate → return. No mission block means the M4 task, bit-for-bit.

Consequences: warm-starting from single-target generations works; companion and export code are untouched. The policy cannot see the waypoint after next, so corners are not cut; a 27-input lookahead would be a new schema version. Missions need longer episodes and more training. Evidence and alternatives: docs/guide/ALGORITHMS.md.
