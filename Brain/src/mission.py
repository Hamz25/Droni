# Brain/src/mission.py
"""Field missions: an area (rectangle or polygon) plus random waypoints inside it.

Pure NumPy so it can be unit-tested and reused on the companion computer. The
policy never sees this module directly: the environment feeds it ONE active
waypoint at a time through the unchanged 24-value observation (goal_rel), the
same way a PX4/ArduPilot mission feeds the next setpoint to a position loop.

Algorithms (see docs/guide/ALGORITHMS.md for the comparison and sources):
  * point-in-polygon ......... even-odd ray casting (crossing number)
  * waypoint sampling ........ rejection sampling with a minimum spacing
                               ("dart throwing" Poisson-disk), inside the area
                               and at least `edge_margin` metres from its border
  * visiting order ........... "shortest": exact Held-Karp DP for <= 10 waypoints,
                               otherwise nearest-neighbour then 2-opt + Or-opt
                               local search on the open path from home;
                               "optimal": always exact (<= 12 waypoints);
                               "nearest": nearest-neighbour only (for comparison);
                               "random": shuffled; "as_sampled": draw order
  * geofence ................. distance outside the polygon > geofence_margin
"""
from dataclasses import dataclass
import itertools
import math
import numpy as np

ORDERS = ("shortest", "optimal", "nearest", "random", "as_sampled")
MAX_WAYPOINTS = 20
MAX_OPTIMAL = 12
EXACT_LIMIT = 10   # "shortest" solves exactly up to here (measured ~12 ms at 10 points)
MAX_COORD = 500.0

DEFAULTS = dict(waypoints=5, altitude=[1.0, 2.0], min_spacing=1.5, edge_margin=0.5,
                order="shortest", reach_radius=0.25, geofence_margin=1.0, home=None,
                waypoint_bonus=5.0)


# ---------------------------------------------------------------- geometry
def polygon_area(poly):
    x, y = poly[:, 0], poly[:, 1]
    return 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))


def point_in_polygon(x, y, poly):
    """Even-odd ray casting. Points exactly on an edge may go either way;
    callers that care use edge_distance() with a margin instead."""
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xc = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xc:
                inside = not inside
    return inside


def _segment_distance(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def edge_distance(x, y, poly):
    """Shortest distance from (x, y) to the polygon boundary."""
    n = len(poly)
    return min(_segment_distance(x, y, *poly[i], *poly[(i + 1) % n]) for i in range(n))


def outside_distance(x, y, poly):
    """0 inside the area, otherwise metres outside its boundary."""
    return 0.0 if point_in_polygon(x, y, poly) else edge_distance(x, y, poly)


def _segments_cross(p1, p2, p3, p4):
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2 = orient(p3, p4, p1), orient(p3, p4, p2)
    d3, d4 = orient(p1, p2, p3), orient(p1, p2, p4)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


def is_simple(poly):
    n = len(poly)
    for i in range(n):
        for j in range(i + 1, n):
            if abs(i - j) in (1, n - 1):
                continue  # neighbouring edges share a vertex
            if _segments_cross(poly[i], poly[(i + 1) % n], poly[j], poly[(j + 1) % n]):
                return False
    return True


# ---------------------------------------------------------------- ordering
def path_length(points, home=None):
    pts = np.asarray(points, float)
    if home is not None:
        pts = np.vstack([np.asarray(home, float)[None, :pts.shape[1]], pts])
    return float(np.sum(np.linalg.norm(np.diff(pts, axis=0), axis=1))) if len(pts) > 1 else 0.0


def nearest_neighbour_order(points, home):
    remaining = list(range(len(points)))
    order, cur = [], np.asarray(home, float)
    while remaining:
        j = min(remaining, key=lambda k: float(np.linalg.norm(points[k] - cur)))
        order.append(j)
        remaining.remove(j)
        cur = points[j]
    return order


def two_opt(order, points, home):
    """2-opt on an OPEN path that starts at home and may end anywhere."""
    route = [None] + list(order)  # None = home
    def pos(k):
        return np.asarray(home, float) if route[k] is None else points[route[k]]
    improved = True
    while improved:
        improved = False
        n = len(route)
        for i in range(1, n - 1):
            for j in range(i + 1, n):
                a, b = pos(i - 1), pos(i)
                c = pos(j)
                before = np.linalg.norm(a - b)
                after = np.linalg.norm(a - c)
                if j + 1 < n:
                    d = pos(j + 1)
                    before += np.linalg.norm(c - d)
                    after += np.linalg.norm(b - d)
                if after < before - 1e-9:
                    route[i:j + 1] = route[i:j + 1][::-1]
                    improved = True
    return route[1:]


def or_opt(order, points, home, max_segment=3):
    """Or-opt: move a run of 1..3 consecutive waypoints to a better place (open path).
    Fixes the 'one point left behind' tours that 2-opt reversals cannot repair."""
    route = list(order)
    h = np.asarray(home, float)
    def length(r):
        return path_length(points[r], h)
    best = length(route)
    improved = True
    while improved:
        improved = False
        n = len(route)
        for size in range(1, min(max_segment, n - 1) + 1):
            for i in range(0, n - size + 1):
                seg, rest = route[i:i + size], route[:i] + route[i + size:]
                for j in range(len(rest) + 1):
                    if j == i:
                        continue
                    for cand in (seg, seg[::-1]):
                        trial = rest[:j] + cand + rest[j:]
                        L = length(trial)
                        if L < best - 1e-9:
                            route, best, improved = trial, L, True
                            break
                    if improved:
                        break
                if improved:
                    break
            if improved:
                break
    return route


def improve(order, points, home):
    """Alternate 2-opt and Or-opt until neither shortens the path."""
    h = np.asarray(home, float)
    best = path_length(points[order], h)
    while True:
        order = or_opt(two_opt(order, points, home), points, home)
        L = path_length(points[order], h)
        if L >= best - 1e-9:
            return order
        best = L


def optimal_order(points, home):
    """Exact shortest open path from home through every point (Held-Karp DP)."""
    n = len(points)
    if n > MAX_OPTIMAL:
        raise ValueError(f"optimal order supports at most {MAX_OPTIMAL} waypoints")
    if n == 0:
        return []
    h = np.asarray(home, float)
    d = np.linalg.norm(points[:, None, :] - points[None, :, :], axis=2)
    start = np.linalg.norm(points - h, axis=1)
    best = {(1 << j, j): (start[j], -1) for j in range(n)}
    for size in range(2, n + 1):
        for subset in itertools.combinations(range(n), size):
            mask = sum(1 << k for k in subset)
            for j in subset:
                prev_mask = mask & ~(1 << j)
                best[(mask, j)] = min((best[(prev_mask, k)][0] + d[k, j], k)
                                      for k in subset if k != j)
    full = (1 << n) - 1
    j = min(range(n), key=lambda k: best[(full, k)][0])
    order, mask = [], full
    while j != -1:
        order.append(j)
        _, k = best[(mask, j)]
        mask &= ~(1 << j)
        j = k
    return order[::-1]


# ---------------------------------------------------------------- mission spec
def normalize(cfg):
    """Validate a mission dict and return it with every default filled in.

    Filled defaults are stored in run.json, so a run's provenance is explicit."""
    if not isinstance(cfg, dict):
        raise ValueError("mission must be an object")
    allowed = set(DEFAULTS) | {"area"}
    if set(cfg) - allowed or "area" not in cfg:
        raise ValueError(f"mission keys must be within {sorted(allowed)} and include area")
    m = dict(DEFAULTS)
    m.update(cfg)
    a = m["area"]
    if not isinstance(a, dict) or a.get("type") not in ("rectangle", "polygon"):
        raise ValueError("area.type must be rectangle or polygon")
    if a["type"] == "rectangle":
        if set(a) - {"type", "width", "length", "center"}:
            raise ValueError("rectangle area accepts width, length, center")
        a = dict(type="rectangle", width=a.get("width"), length=a.get("length"),
                 center=a.get("center", [0.0, 0.0]))
        if not all(_num(a[k]) and 0 < a[k] <= 2 * MAX_COORD for k in ("width", "length")):
            raise ValueError("rectangle width/length must be positive metres")
        if not _xy(a["center"]):
            raise ValueError("rectangle center must be [x, y]")
    else:
        if set(a) - {"type", "vertices"}:
            raise ValueError("polygon area accepts vertices only")
        v = a.get("vertices")
        if not isinstance(v, list) or len(v) < 3 or not all(_xy(p) for p in v):
            raise ValueError("polygon needs >= 3 [x, y] vertices")
        a = dict(type="polygon", vertices=[[float(x), float(y)] for x, y in v])
    m["area"] = a
    poly = area_polygon(a)
    if not is_simple(poly) or polygon_area(poly) < 1.0:
        raise ValueError("area polygon must be simple (no crossing edges) and >= 1 m²")
    if np.abs(poly).max() > MAX_COORD:
        raise ValueError(f"area coordinates must stay within ±{MAX_COORD} m")
    n = m["waypoints"]
    if type(n) is not int or not 1 <= n <= MAX_WAYPOINTS:
        raise ValueError(f"waypoints must be an integer 1..{MAX_WAYPOINTS}")
    alt = m["altitude"]
    if not (isinstance(alt, list) and len(alt) == 2 and all(_num(z) for z in alt)
            and 0.3 <= alt[0] <= alt[1] <= 2.7):
        raise ValueError("altitude must be [min, max] within 0.3..2.7 m (simulator ceiling is 3 m)")
    for key, lo, hi in (("min_spacing", 0.0, 100.0), ("edge_margin", 0.0, 50.0),
                        ("reach_radius", 0.05, 2.0), ("geofence_margin", 0.1, 50.0),
                        ("waypoint_bonus", 0.0, 100.0)):
        if not _num(m[key]) or not lo <= m[key] <= hi:
            raise ValueError(f"{key} must be a number in [{lo}, {hi}]")
    if m["order"] not in ORDERS:
        raise ValueError(f"order must be one of {ORDERS}")
    if m["order"] == "optimal" and n > MAX_OPTIMAL:
        raise ValueError(f"order=optimal supports at most {MAX_OPTIMAL} waypoints")
    if m["home"] is not None:
        if not _xy(m["home"]) or outside_distance(*m["home"], poly) > 0:
            raise ValueError("home must be null (random start) or an [x, y] inside the area")
        m["home"] = [float(x) for x in m["home"]]
    m["altitude"] = [float(z) for z in alt]
    spec = MissionSpec(m)
    # Feasibility: the spacing rules must be satisfiable, not just valid numbers.
    for seed in range(5):
        spec.sample(np.random.default_rng(seed))
    return m


def area_polygon(area):
    if area["type"] == "rectangle":
        cx, cy = area["center"]
        w, l = area["width"] / 2, area["length"] / 2
        return np.array([[cx - w, cy - l], [cx + w, cy - l], [cx + w, cy + l], [cx - w, cy + l]], float)
    return np.asarray(area["vertices"], float)


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _xy(p):
    return isinstance(p, (list, tuple)) and len(p) == 2 and all(_num(c) for c in p)


@dataclass
class Scenario:
    start: np.ndarray          # (3,) drone start position
    waypoints: np.ndarray      # (n, 3) in visiting order
    sampled: np.ndarray        # (n, 3) in draw order (for reporting)


class MissionSpec:
    def __init__(self, normalized):
        self.cfg = normalized
        self.polygon = area_polygon(normalized["area"])
        self.bounds = (self.polygon.min(0), self.polygon.max(0))
        for k in DEFAULTS:
            setattr(self, k, normalized[k])

    def outside(self, x, y):
        return outside_distance(x, y, self.polygon)

    def _random_xy(self, rng, margin, avoid, spacing, tries=4000):
        lo, hi = self.bounds
        for _ in range(tries):
            x, y = rng.uniform(lo[0], hi[0]), rng.uniform(lo[1], hi[1])
            if not point_in_polygon(x, y, self.polygon):
                continue
            if margin > 0 and edge_distance(x, y, self.polygon) < margin:
                continue
            if any(math.hypot(x - a[0], y - a[1]) < spacing for a in avoid):
                continue
            return np.array([x, y])
        return None

    def sample(self, rng):
        """Draw a start and n spaced waypoints, then order them."""
        lo_z, hi_z = self.altitude
        for _ in range(50):  # restart if dart throwing paints itself into a corner
            if self.home is not None:
                home = np.array(self.home, float)
            else:
                home = self._random_xy(rng, self.edge_margin, [], 0.0)
                if home is None:
                    raise ValueError("area too small for edge_margin")
            pts, ok = [], True
            for _ in range(self.waypoints):
                xy = self._random_xy(rng, self.edge_margin, [home] + [p[:2] for p in pts],
                                     self.min_spacing)
                if xy is None:
                    ok = False
                    break
                pts.append(np.array([xy[0], xy[1], rng.uniform(lo_z, hi_z)]))
            if ok:
                break
        else:
            raise ValueError("Cannot place the waypoints: enlarge the area or reduce "
                             "waypoints/min_spacing/edge_margin")
        sampled = np.array(pts)
        start = np.array([home[0], home[1], rng.uniform(lo_z, hi_z)])
        if self.order == "optimal" or (self.order == "shortest" and len(sampled) <= EXACT_LIMIT):
            order = optimal_order(sampled, start)
        elif self.order == "shortest":
            order = improve(nearest_neighbour_order(sampled, start), sampled, start)
        elif self.order == "nearest":
            order = nearest_neighbour_order(sampled, start)
        elif self.order == "random":
            order = list(rng.permutation(len(sampled)))
        else:
            order = list(range(len(sampled)))
        return Scenario(start=start, waypoints=sampled[order], sampled=sampled)

    def obstacle(self, rng, clear_of, r_range=(0.15, 0.3), clearance=0.6, tries=200):
        """Random cylinder (x, y, r) inside the area, clear of start and waypoints."""
        for _ in range(tries):
            r = rng.uniform(*r_range)
            xy = self._random_xy(rng, 0.0, [], 0.0, tries=50)
            if xy is None:
                continue
            if all(math.hypot(xy[0] - c[0], xy[1] - c[1]) >= r + clearance for c in clear_of):
                return float(xy[0]), float(xy[1]), float(r)
        return None

    def describe(self):
        return dict(polygon=self.polygon.tolist(), area_m2=polygon_area(self.polygon), **{
            k: self.cfg[k] for k in DEFAULTS})
