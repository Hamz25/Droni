#!/usr/bin/env python3
# scripts/benchmark_algorithms.py
"""Measure Droni's mission algorithms against their alternatives (reproducible).

    PYTHONPATH=Brain/src python scripts/benchmark_algorithms.py --out docs/guide/data/algorithm_benchmarks.json

1. Visiting order: nearest-neighbour, +2-opt, +2-opt+Or-opt, random, vs exact Held-Karp.
2. Waypoint sampling: uniform random vs minimum-spacing rejection (Poisson-disk).
3. Point-in-polygon: even-odd ray casting vs winding number (agreement and speed).
4. Success-rate intervals: exact coverage of Wald, Wilson and Clopper-Pearson 95 %
   intervals for n = 10 (validation seeds) and n = 100 (test seeds).
Pure NumPy/SciPy; no simulator or TensorFlow needed. Fixed seeds, so numbers repeat.
"""
import argparse
import json
import math
from pathlib import Path
import sys
import time
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Brain" / "src"))
from mission import (MissionSpec, normalize, nearest_neighbour_order, two_opt, improve,   # noqa: E402
                     optimal_order, path_length, point_in_polygon, polygon_area)


def ordering(rng, sizes=(5, 8, 10, 12), trials=200, side=10.0):
    rows = []
    for n in sizes:
        t = trials if n <= 10 else trials // 5
        res = {k: [] for k in ("random", "nearest", "2-opt", "2-opt+Or-opt", "exact")}
        ms = {k: 0.0 for k in res}
        for _ in range(t):
            pts, home = rng.uniform(0, side, (n, 3)), rng.uniform(0, side, 3)
            pts[:, 2] = rng.uniform(1, 2, n); home[2] = rng.uniform(1, 2)
            def timed(key, fn):
                t0 = time.perf_counter(); order = fn(); ms[key] += (time.perf_counter() - t0) * 1000
                res[key].append(path_length(pts[order], home))
                return order
            timed("random", lambda: list(rng.permutation(n)))
            nn = timed("nearest", lambda: nearest_neighbour_order(pts, home))
            timed("2-opt", lambda: two_opt(nn, pts, home))
            timed("2-opt+Or-opt", lambda: improve(nn, pts, home))
            timed("exact", lambda: optimal_order(pts, home))
        best = np.array(res["exact"])
        for k, v in res.items():
            v = np.array(v)
            rows.append(dict(waypoints=n, instances=t, method=k,
                             mean_excess_pct=round(float(np.mean(v / best - 1) * 100), 2),
                             worst_excess_pct=round(float(np.max(v / best - 1) * 100), 2),
                             optimal_pct=round(float(np.mean(np.isclose(v, best)) * 100), 1),
                             mean_ms=round(ms[k] / t, 3)))
    return rows


def sampling(trials=2000, n=5, spacing=1.5):
    cfg = {"area": {"type": "rectangle", "width": 10.0, "length": 10.0}, "waypoints": n,
           "min_spacing": spacing, "edge_margin": 0.5, "order": "as_sampled"}
    spaced = MissionSpec(normalize(cfg))
    uniform = MissionSpec(normalize({**cfg, "min_spacing": 0.0}))
    out = {}
    for name, spec in (("uniform", uniform), ("min-spacing (Poisson-disk)", spaced)):
        rng = np.random.default_rng(99)
        mins, too_close, clark_evans, t0 = [], 0, [], time.perf_counter()
        for _ in range(trials):
            sc = spec.sample(rng)
            pts = np.vstack([sc.start[None, :2], sc.waypoints[:, :2]])
            d = np.linalg.norm(pts[:, None] - pts[None], axis=2) + np.eye(len(pts)) * 1e9
            mins.append(d.min())
            too_close += d.min() < spacing
            # Clark-Evans aggregation index: observed mean NN distance / expected under CSR.
            density = len(pts) / (9.0 * 9.0)
            clark_evans.append(d.min(axis=1).mean() / (0.5 / math.sqrt(density)))
        out[name] = dict(missions=trials, points_per_mission=n + 1,
                         pct_with_pair_closer_than_spacing=round(100 * too_close / trials, 1),
                         mean_min_pair_distance_m=round(float(np.mean(mins)), 2),
                         p5_min_pair_distance_m=round(float(np.percentile(mins, 5)), 2),
                         clark_evans_R=round(float(np.mean(clark_evans)), 2),
                         mean_ms_per_mission=round((time.perf_counter() - t0) * 1000 / trials, 3))
    return out


def winding_number(x, y, poly):
    wn = 0
    n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        cross = (x2 - x1) * (y - y1) - (x - x1) * (y2 - y1)
        if y1 <= y < y2 and cross > 0:
            wn += 1
        elif y2 <= y < y1 and cross < 0:
            wn -= 1
    return wn != 0


def polygon_tests(points=50000):
    poly = np.array([[-5, -4], [6, -5], [7, 3], [1, 6], [-6, 4]], float)      # server_field_polygon.json
    rng = np.random.default_rng(5)
    xs, ys = rng.uniform(-7, 8, points), rng.uniform(-6, 7, points)
    t0 = time.perf_counter(); a = [point_in_polygon(x, y, poly) for x, y in zip(xs, ys)]; t_rc = time.perf_counter() - t0
    t0 = time.perf_counter(); b = [winding_number(x, y, poly) for x, y in zip(xs, ys)]; t_wn = time.perf_counter() - t0
    inside = float(np.mean(a))
    return dict(points=points, agreement_pct=round(100 * float(np.mean(np.array(a) == np.array(b))), 3),
                inside_fraction=round(inside, 4),
                area_estimate_m2=round(inside * 15 * 13, 2), area_exact_m2=round(polygon_area(poly), 2),
                ray_casting_us_per_point=round(t_rc / points * 1e6, 2),
                winding_number_us_per_point=round(t_wn / points * 1e6, 2))


def coverage(n, method, p):
    from scipy.stats import beta, binom
    z, cover = 1.959964, 0.0
    for k in range(n + 1):
        ph = k / n
        if method == "Wald":
            h = z * math.sqrt(ph * (1 - ph) / n); lo, hi = ph - h, ph + h
        elif method == "Wilson":
            c = (ph + z * z / (2 * n)) / (1 + z * z / n)
            h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / (1 + z * z / n); lo, hi = c - h, c + h
        else:  # Clopper-Pearson (exact)
            lo = 0.0 if k == 0 else beta.ppf(0.025, k, n - k + 1)
            hi = 1.0 if k == n else beta.ppf(0.975, k + 1, n - k)
        if lo <= p <= hi:
            cover += binom.pmf(k, n, p)
    return cover


def intervals():
    grid = np.linspace(0.05, 0.95, 91)
    rows = []
    for n in (10, 100):
        for m in ("Wald", "Wilson", "Clopper-Pearson"):
            cov = np.array([coverage(n, m, p) for p in grid])
            rows.append(dict(n=n, method=m, mean_coverage_pct=round(100 * float(cov.mean()), 1),
                             min_coverage_pct=round(100 * float(cov.min()), 1),
                             coverage_at_p_0_9_pct=round(100 * coverage(n, m, 0.9), 1)))
    return rows


def table(rows, cols):
    head = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    return head + "".join("| " + " | ".join(str(r[c]) for c in cols) + " |\n" for r in rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", help="write all results as JSON here")
    args = ap.parse_args()
    result = dict(ordering=ordering(np.random.default_rng(2026)), sampling=sampling(),
                  polygon=polygon_tests(), intervals=intervals())
    print(table(result["ordering"], ["waypoints", "method", "mean_excess_pct", "worst_excess_pct", "optimal_pct", "mean_ms"]))
    print(table([dict(method=k, **v) for k, v in result["sampling"].items()],
                ["method", "pct_with_pair_closer_than_spacing", "mean_min_pair_distance_m", "p5_min_pair_distance_m", "clark_evans_R", "mean_ms_per_mission"]))
    print(json.dumps(result["polygon"], indent=2))
    print(table(result["intervals"], ["n", "method", "mean_coverage_pct", "min_coverage_pct", "coverage_at_p_0_9_pct"]))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
