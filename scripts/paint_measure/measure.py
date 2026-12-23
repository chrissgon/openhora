#!/usr/bin/env python3
"""Measure how fast the city world's zoom becomes sharp, and what it costs while it moves (CITY-LOOK 7.2 and 7.3).

Usage:
  python3 scripts/paint_measure/measure.py --demo <built demo> --runs 3 [--only wheel-step-in,pinch-out] [--configs desk1,desk2,phone] [--trace]
                                           [--jobs 3] [--out <dir>] [--before <summary.json>]
  python3 scripts/paint_measure/measure.py --help

What it does:
  1. Copies the built demo (`python3 scripts/build_demo.py --out <dir> --replace`) into a scratch folder and inserts `globalThis.__wbWorld = world; globalThis.__wbPaint = paintOf();`
     into the copy's `js/app/mount/world.js`, on the line after the one `world = createWorld(...)` statement. It exits 2 unless that statement is found exactly once. The
     repository and the built demo are never patched.
  2. Runs `driver.py` for each view (desk 1440 x 900 at dpr 1 and 2, phone 390 x 760 at dpr 3) and each repetition, with the pinned Playwright (`uv run --with
     playwright==1.63.0`), `--jobs` runs at once. The scenarios are the profiler's: wheel step, wheel burst, pinch, buttons and pans; and two of a fresh page each, the overview and a
     burst out of a building with nothing of the city seen.
  3. Takes the median of the repetitions of each measure and prints it with its range, as markdown tables on stdout: every scenario, then the done-when tables of 7.2 (time to
     sharp, and the other measures) with the target beside each and whether it is met; then, per row, the jobs by kind, the kept MB, the placements, the longest frame and long
     animation frame and the forced style time, and the targets of 7.3, where "view sharp" is the time the tiles and facades of the view are in.
  4. With `--trace` it also runs `--runs` traced repetitions of the desk's pinch in and prints the median of their style-recalculation p95 (a traced run is slower, so its other
     numbers are never used).

Several runs at once share the machine's cores, which moves every time a little: both tables of a comparison are taken with the same `--jobs`, in one session. `ONLY` and
`DEMO_ROOT` are read as in the profiler's driver when `--only` and `--demo` are not given.
Exit codes: 0 done, 1 a run failed, 2 usage error (the anchor is not found exactly once, a missing demo).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import browser as B  # noqa: E402
import chrometrace as T  # noqa: E402

WHEEL_STEP = 50
NOTCH = 100

#: 7.2: (key = view/scenario, label, the report's "before" median in ms, the target in ms). The report's before is what a re-measured one is compared with (a difference over 30 % scales the target).
TIME_ROWS = [
    ("desk1/wheel-step-in", "desk dpr 1, wheel step in", 7697, 1000),
    ("desk1/wheel-burst-in", "desk dpr 1, wheel burst in", 13861, 3000),
    ("desk1/buttons-in", "desk dpr 1, buttons in", 6711, 1700),
    ("desk1/wheel-step-out", "desk dpr 1, wheel step out", 4173, 1000),
    ("desk1/wheel-burst-out", "desk dpr 1, wheel burst out", 5665, 1000),
    ("desk2/wheel-step-out", "desk dpr 2, wheel step out", 11100, 1000),
    ("desk2/wheel-burst-out", "desk dpr 2, wheel burst out", 10720, 1000),
    ("desk2/buttons-out", "desk dpr 2, buttons out", 10353, 1000),
    ("desk2/pinch-out", "desk dpr 2, pinch out", 14626, 1500),
    ("phone/touch-pinch-out", "phone dpr 3, touch pinch out", 6878, 1500),
]
SCALE_OVER = 0.30
#: 7.2: the desk dpr 2 zoom-outs have a second target, for the case the destination is not in the cache yet
COLD_MS = 2500
COLD_ROWS = {"desk2/wheel-step-out", "desk2/wheel-burst-out", "desk2/buttons-out"}

#: CITY-LOOK 7.3: (label, view/scenario, measure, target or None for a figure only recorded). "view sharp" is `sharp_tiles`; MB is the kept tiles and pool.
CITY_ROWS = [
    ("Overview, desk dpr 1 at 1/2, ring included: MB kept", "desk1/cold-overview", "mb_ring", 40),
    ("Overview, desk dpr 1 at 1/2, ring included: jobs", "desk1/cold-overview", "jobs", 60),
    ("Overview, phone at 1/4, ring included: MB kept", "phone/cold-overview", "mb_ring", 40),
    ("Overview, phone at 1/4, ring included: jobs", "phone/cold-overview", "jobs", 60),
    ("Overview, desk dpr 2, view only: MB kept", "desk2/cold-overview", "mb_tiles", 40),
    ("Overview, desk dpr 2, view only: jobs", "desk2/cold-overview", "jobs_tiles", 60),
    ("Overview, desk dpr 2, ring included: MB kept", "desk2/cold-overview", "mb_ring", None),
    ("Overview, desk dpr 2, ring included: jobs", "desk2/cold-overview", "jobs", None),
    ("cold-overview, desk dpr 2: view sharp ms", "desk2/cold-overview", "sharp_tiles", 2500),
    ("cold-overview, desk dpr 2: ring ms", "desk2/cold-overview", "sharp_ring", 4500),
    ("cold-overview, desk dpr 1: view sharp ms", "desk1/cold-overview", "sharp_tiles", 4000),
    ("cold-burst-out, desk dpr 2: view sharp ms, cached target", "desk2/cold-burst-out", "sharp_tiles", 1000),
    ("cold-burst-out, desk dpr 2: view sharp ms, cold target", "desk2/cold-burst-out", "sharp_tiles", 2500),
    ("Step in, desk dpr 1: longest long task ms", "desk1/wheel-step-in", "longmax", 50),
    ("First zoom in, desk dpr 1: longest long animation frame ms", "desk1/wheel-step-in", "loafmax", 50),
    ("Step in, desk dpr 1: longest frame ms", "desk1/wheel-step-in", "max", 50),
    ("Step in, desk dpr 1: placements while moving", "desk1/wheel-step-in", "pmoving", 0),
    ("Step in, desk dpr 1: placements in all", "desk1/wheel-step-in", "pchanges", None),
    ("Step in, desk dpr 1: forced style ms", "desk1/wheel-step-in", "forced", 0),
]


class UsageError(Exception):
    pass


# ---- statistics (pure; tested offline) -----------------------------------------------------------------------------------------------------------------------------
def median(values: list[float]) -> float:
    return float(statistics.median(values)) if values else 0.0


def spread(values: list[float]) -> tuple[float, float]:
    return (min(values), max(values)) if values else (0.0, 0.0)


def percentile(values: list[float], q: float) -> float:
    return T.percentile(values, q)


def with_range(values: list[float], digits: int = 0) -> str:
    """`median (min-max)`, the range only for more than one value."""
    if not values:
        return "n/a"
    f = f"{{:.{digits}f}}"
    m = f.format(median(values))
    lo, hi = spread(values)
    return m if len(values) < 2 else f"{m} ({f.format(lo)}-{f.format(hi)})"


def scaled_target(target: float, report_before: float, measured_before: float | None) -> tuple[float, float | None]:
    """The target of a row, scaled by `measured / report` when the re-measured before differs from the report's by more than 30 % (7.2). Returns (target, the ratio or None)."""
    if not measured_before or not report_before:
        return target, None
    ratio = measured_before / report_before
    if abs(ratio - 1.0) > SCALE_OVER:
        return target * ratio, ratio
    return target, None


def wheel_steps(events: list[dict], view_h: float) -> int:
    """The level steps W2-61's rule gives for the wheel events a page was delivered (Z8): the delta in px (line x 40, page x the view's height); an event of 100 px or more is a
    notch, one step in its direction, and resets the accumulator; a smaller one adds to it (a sign change resets it) and one step is taken per 50 px crossed, keeping the
    remainder. Ctrl wheel events are a pinch, not steps. A negative delta zooms in (a positive count)."""
    acc = 0.0
    total = 0
    for e in events:
        if e.get("ctrl"):
            continue
        px = e["dy"] * (40 if e.get("mode") == 1 else view_h if e.get("mode") == 2 else 1)
        if abs(px) >= NOTCH:
            total += 1 if px < 0 else -1
            acc = 0.0
            continue
        if acc * px < 0:
            acc = 0.0
        acc += px
        n = int(abs(acc) // WHEEL_STEP)
        if n:
            total += n if acc < 0 else -n
            acc -= math.copysign(n * WHEEL_STEP, acc)
    return total


def level_index(levels: list[float], zoom: float) -> int:
    """The index of the level nearest the zoom, compared in log2."""
    lz = math.log2(max(zoom, 1e-9))
    return min(range(len(levels)), key=lambda i: abs(math.log2(levels[i]) - lz))


def whole_level_frames(zooms: list[float], levels: list[float]) -> int:
    """How many frames moved the zoom by (nearly) the whole distance between two neighbouring levels: the jump of the profiler's cause 5, 0.251 -> 0.5 or 1.021 -> 2 in one frame.
    A jump counts when its size in log2 is at least 0.9 of the gap, in log2, between the two levels around the lower zoom."""
    n = 0
    for a, b in zip(zooms, zooms[1:]):
        lo, hi = min(a, b), max(a, b)
        if lo <= 0:
            continue
        k = max((i for i in range(len(levels) - 1) if levels[i] <= lo * (1 + 1e-6)), default=0)
        gap = math.log2(levels[min(k + 1, len(levels) - 1)] / levels[k]) if len(levels) > 1 else 1.0
        if gap > 0 and math.log2(hi / lo) >= 0.9 * gap:
            n += 1
    return n


def max_jump_octaves(zooms: list[float]) -> float:
    return max((abs(math.log2(b / a)) for a, b in zip(zooms, zooms[1:]) if a > 0 and b > 0), default=0.0)


def scenario_row(s: dict, view_h: float, style_p95: float | None = None) -> dict:
    """The measures of one scenario of one run."""
    r = s["rec"]
    frames = r["frames"]
    acc = 0.0
    during: list[float] = []
    for x in frames:
        acc += x
        if acc <= s["input_ms"] + 200:
            during.append(x)
    jobs = r["jobs"]
    levels = s["before"].get("levels") or []
    wheel_events = r.get("wheel", [])
    steps = None
    if levels and wheel_events:
        steps = level_index(levels, s["after"]["zoom"]) - level_index(levels, s["before"]["zoom"])
    c = r["C"]
    loaf = r.get("loaf", [])
    mb = lambda b: None if b is None else b / 1e6  # noqa: E731
    tiles_ms = s.get("sharp_tiles_ms")
    return {
        "sharp_tiles": None if tiles_ms is None else 20000 if tiles_ms == -1 else max(0.0, tiles_ms),
        "mb_tiles": mb(s.get("bytes_tiles")), "mb_ring": mb(s.get("bytes_ring")), "jobs_tiles": s.get("jobs_tiles"),
        "kinds": {k: v["n"] for k, v in jobs.items()},
        "pchanges": r.get("pchanges", 0), "pmoving": r.get("pmoving", 0),
        "loafmax": max((x["dur"] for x in loaf), default=0.0),
        # the page's own modules only: this recorder reads the layout too, to see the facades in
        "forced": sum(sc.get("forced") or 0.0 for x in loaf for sc in x.get("scripts", []) if str(sc.get("url", "")).startswith("js/")),
        "sharp": 20000 if s["sharp_after_input_ms"] == -1 else max(0.0, s["sharp_after_input_ms"]),
        "never_sharp": s["sharp_after_input_ms"] == -1,
        # the honest figure: from the last input event to the ring painted too (a file of an older driver has none: the view's figure stands in)
        "sharp_ring": 20000 if s.get("sharp_ring_ms", s["sharp_after_input_ms"]) == -1 else max(0.0, s.get("sharp_ring_ms", s["sharp_after_input_ms"])),
        "never_ring": s.get("sharp_ring_ms", s["sharp_after_input_ms"]) == -1,
        "p50": percentile(during, 0.5), "p95": percentile(during, 0.95), "max": max(during, default=0.0),
        "long": len(r["long"]), "longmax": max((x["dur"] for x in r["long"]), default=0.0),
        "jobs": sum(v["n"] for v in jobs.values()),
        "stale": sum(v["stale"] for v in jobs.values()),
        "cancelled": sum(v["cancelled"] for v in jobs.values()),
        "failed": sum(v["failed"] for v in jobs.values()),
        "mips": sorted({k for k in jobs}),
        "canvases": c["canvasNew"], "moving_canvases": c["canvasMoving"], "moving_contexts": c["ctxMoving"], "alloc_mb": c["canvasPxAlloc"] * 4 / 1e6,
        "errors": len(s.get("page_errors", [])),
        "steps": steps, "steps_expected": wheel_steps(wheel_events, view_h) if wheel_events else None, "wheel_events": len(wheel_events),
        "whole_level_frames": whole_level_frames(r.get("zooms", []), levels) if levels else None,
        "max_jump": max_jump_octaves(r.get("zooms", [])),
        "style_p95": style_p95,
        "task_ms": s["metrics_delta"].get("TaskDuration", 0) * 1000,
    }


# ---- the injection and the runs -------------------------------------------------------------------------------------------------------------------------------------
def run_driver(root: Path, cfg: str, rep: str, out: Path, trace: bool, only: str, timeout: int) -> Path:
    cmd = B.playwright_command(HERE / "driver.py", "--root", str(root), "--config", cfg, "--rep", rep, "--out", str(out))
    if trace:
        cmd.append("--trace")
    if only:
        cmd += ["--only", only]
    log = out / f"{cfg}-{rep}.log"
    with log.open("w", encoding="utf-8") as fh:
        done = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, timeout=timeout)
    if done.returncode != 0:
        raise RuntimeError(f"driver failed for {cfg} {rep} (exit {done.returncode}); see {log}")
    return out / f"{cfg}-{rep}.json"


def collect(paths: list[Path], style: dict[str, float]) -> dict[str, dict[str, list[dict]]]:
    """view -> scenario -> rows (one per run), from the driver's files."""
    table: dict[str, dict[str, list[dict]]] = {}
    for p in paths:
        d = json.loads(p.read_text(encoding="utf-8"))
        view_h = B.CONFIGS[d["config"]]["viewport"]["height"]
        for s in d["scenarios"]:
            table.setdefault(d["config"], {}).setdefault(s["name"], []).append(scenario_row(s, view_h, style.get(f"{d['config']}/{d['rep']}/{s['name']}")))
    return table


def column(rows: list[dict], key: str) -> list[float]:
    return [r[key] for r in rows if r.get(key) is not None]


def summarise(table: dict[str, dict[str, list[dict]]], style_runs: list[float]) -> dict:
    """The medians the done-when tables read, as plain data (what `--before` reads back)."""
    out: dict = {"style_p95_pinch_in": median(style_runs) if style_runs else None, "style_p95_runs": style_runs, "scenarios": {}}
    for view, names in table.items():
        for name, rows in names.items():
            key = f"{view}/{name}"
            out["scenarios"][key] = {k: median(column(rows, k)) for k in ("sharp", "sharp_ring", "p50", "p95", "max", "longmax", "jobs", "stale", "cancelled", "canvases", "moving_canvases", "moving_contexts", "alloc_mb", "errors", "max_jump", "whole_level_frames",
                                                                      "sharp_tiles", "mb_tiles", "mb_ring", "jobs_tiles", "pchanges", "pmoving", "loafmax", "forced") if column(rows, k)}
            out["scenarios"][key]["sharp_runs"] = column(rows, "sharp")
            out["scenarios"][key]["sharp_ring_runs"] = column(rows, "sharp_ring")
            out["scenarios"][key]["never_ring"] = sum(1 for r in rows if r["never_ring"])
            out["scenarios"][key]["never_sharp"] = sum(1 for r in rows if r["never_sharp"])
            out["scenarios"][key]["errors_runs"] = column(rows, "errors")
            for k in ("steps", "steps_expected"):
                out["scenarios"][key][k + "_runs"] = column(rows, k)
    return out


# ---- the tables -------------------------------------------------------------------------------------------------------------------------------------------------------
def scenario_table(table: dict[str, dict[str, list[dict]]]) -> str:
    lines = ["| view / scenario | runs | frame p50 / p95 / max ms | long tasks max ms | time to sharp (view) ms | time to sharp (ring included) ms | jobs asked / stale / cancelled | canvases made (MB) | made while moving | errors |", "|---|---|---|---|---|---|---|---|---|---|"]
    for view, names in table.items():
        for name, rows in names.items():
            lines.append(
                f"| {view}/{name} | {len(rows)} | {median(column(rows, 'p50')):.1f} / {with_range(column(rows, 'p95'), 1)} / {with_range(column(rows, 'max'))} | {with_range(column(rows, 'longmax'))} | {with_range(column(rows, 'sharp'))}"
                f"{' (never sharp in ' + str(sum(1 for r in rows if r['never_sharp'])) + ')' if any(r['never_sharp'] for r in rows) else ''} | {with_range(column(rows, 'sharp_ring'))}"
                f" | {median(column(rows, 'jobs')):.0f} / {median(column(rows, 'stale')):.0f} / {median(column(rows, 'cancelled')):.0f}"
                f" | {median(column(rows, 'canvases')):.0f} ({median(column(rows, 'alloc_mb')):.0f}) | {median(column(rows, 'moving_canvases')):.0f} | {median(column(rows, 'errors')):.0f} |")
    return "\n".join(lines)


def kinds_of(rows: list[dict]) -> str:
    """The jobs asked by kind, the median over the runs (a kind a run did not ask counts 0)."""
    names = sorted({k for r in rows for k in r.get("kinds", {})})
    return ", ".join(f"{k} {median([r.get('kinds', {}).get(k, 0) for r in rows]):.0f}" for k in names) or "none"


def city_table(table: dict[str, dict[str, list[dict]]]) -> str:
    """CITY-LOOK 7.3, per row."""
    lines = ["| view / scenario | view sharp (tiles) ms | jobs by kind | MB kept at tiles / ring | placements (moving) | longest frame ms | longest long animation frame ms | forced style ms |",
             "|---|---|---|---|---|---|---|---|"]
    for view, names in table.items():
        for name, rows in names.items():
            lines.append(f"| {view}/{name} | {with_range(column(rows, 'sharp_tiles'))} | {kinds_of(rows)} | {with_range(column(rows, 'mb_tiles'), 1)} / {with_range(column(rows, 'mb_ring'), 1)}"
                         f" | {with_range(column(rows, 'pchanges'))} ({with_range(column(rows, 'pmoving'))}) | {with_range(column(rows, 'max'))} | {with_range(column(rows, 'loafmax'))} | {with_range(column(rows, 'forced'), 1)} |")
    return "\n".join(lines)


def city_targets(summary: dict, before: dict | None) -> str:
    """The targets of 7.3 with what was measured; a row whose scenario was not run is left out."""
    lines = ["| Measure | Before | After | Target | |", "|---|---|---|---|---|"]
    for label, key, field, target in CITY_ROWS:
        now = get(summary, key, field)
        if now is None:
            continue
        b = get(before, key, field)
        verdict = "recorded" if target is None else mark(now <= target)
        lines.append(f"| {label} | {'n/a' if b is None else f'{b:.0f}'} | {now:.0f} | {'-' if target is None else f'<= {target}'} | {verdict} |")
    return "\n".join(lines)


def get(summary: dict | None, key: str, field: str):
    if not summary:
        return None
    return summary.get("scenarios", {}).get(key, {}).get(field)


def per_run_sum(summary: dict | None, prefix: str, field: str) -> list[float]:
    """For each run, the sum of `field` over the scenarios whose key starts with `prefix` (the runs are in the same order in every scenario)."""
    if not summary:
        return []
    lists = [v.get(field, []) for k, v in summary["scenarios"].items() if k.startswith(prefix)]
    return [sum(vals) for vals in zip(*lists)] if lists else []


def mark(ok: bool) -> str:
    return "met" if ok else "NOT met"


def done_tables(summary: dict, before: dict | None, rule: str = "ring") -> str:
    """The done-when tables. `rule` is "ring" (the honest rule: time from the last input event to the view sharp AND the ring painted) or "view" (the old rule: the view sharp only)."""
    fld, runs = ("sharp_ring", "sharp_ring_runs") if rule == "ring" else ("sharp", "sharp_runs")
    never = "never_ring" if rule == "ring" else "never_sharp"
    out = [f"**Time to sharp, {'ring included' if rule == 'ring' else 'view only (the old rule)'}** (ms after the last input event; median over the runs, the range in brackets)", "",
           "| Scenario | Report before | Re-measured before | After | Target | |", "|---|---|---|---|---|---|"]
    for key, label, report, target in TIME_ROWS:
        now = summary["scenarios"].get(key)
        if not now:
            continue
        b = get(before, key, fld)
        tgt, ratio = scaled_target(target, report, b)
        extra = ""
        if key == "desk2/pinch-out":
            extra = f"; jobs {now.get('jobs', 0):.0f} (target <= 60)"
            ok_extra = now.get("jobs", 0) <= 60
        else:
            ok_extra = True
        ok = now[fld] <= tgt and now.get(never, 0) == 0 and ok_extra
        bshow = with_range(before["scenarios"][key][runs]) if b is not None else "n/a"
        verdict = mark(ok)
        cold = key in COLD_ROWS
        if cold and not ok and now[fld] <= COLD_MS and now.get(never, 0) == 0:
            worst = max(now[runs])
            verdict = f"NOT met cached; met cold (median <= {COLD_MS}; worst run {worst:.0f})"
        out.append(f"| {label} | {report} | {bshow} | {with_range(now[runs])}{extra} | <= {tgt:.0f}{' (scaled x%.2f)' % ratio if ratio else ''}{' cached, <= %d cold' % COLD_MS if cold else ''} | {verdict} |")
    if rule == "view":
        return "\n".join(out)
    out += ["", "**Other measures**", "", "| Measure | Report before | Re-measured before | After | Target | |", "|---|---|---|---|---|---|"]
    phone_runs = per_run_sum(summary, "phone/", "errors_runs")
    phone_runs_before = per_run_sum(before, "phone/", "errors_runs") if before else []
    if phone_runs:
        out.append(f"| Uncaught errors per phone run (all scenarios) | 18 | {'n/a' if not phone_runs_before else with_range(phone_runs_before)} | {with_range(phone_runs)} | 0 | {mark(max(phone_runs) == 0)} |")
    k = "desk1/wheel-step-in"
    now = summary["scenarios"].get(k)
    if now:
        b = get(before, k, "stale")
        tgt, ratio = scaled_target(14, 58, b)
        out.append(f"| Stale jobs, step in (desk dpr 1) | 58 | {'n/a' if b is None else f'{b:.0f}'} | {now.get('stale', 0):.0f} | <= {tgt:.0f} | {mark(now.get('stale', 0) <= tgt)} |")
        b = get(before, k, "alloc_mb")
        tgt, ratio = scaled_target(40, 106, b)
        out.append(f"| Canvas backing made per zoom in, MB (desk dpr 1, step in) | 106 | {'n/a' if b is None else f'{b:.0f}'} | {now.get('alloc_mb', 0):.0f} | <= {tgt:.0f} | {mark(now.get('alloc_mb', 0) <= tgt)} |")
    k = "desk1/warm-step-in"
    now = summary["scenarios"].get(k)
    if now:
        b = get(before, k, "moving_canvases")
        out.append(f"| Canvases made while moving, warm pool (desk dpr 1, step in again) | 250-300 | {'n/a' if b is None else f'{b:.0f}'} | {now.get('moving_canvases', 0):.0f} (contexts {now.get('moving_contexts', 0):.0f}) | 0 | {mark(now.get('moving_canvases', 0) == 0)} |")
    for view in ("desk1", "desk2"):
        k = f"{view}/wheel-step-in"
        now = summary["scenarios"].get(k)
        if now:
            got = now.get("steps_runs", [])
            want = now.get("steps_expected_runs", [])
            out.append(f"| Wheel step, 4 x -100 (desk dpr {view[-1]}): level steps | 4 | {'n/a' if not get(before, k, 'steps_runs') else with_range(before['scenarios'][k]['steps_runs'])} | {with_range(got)} | 4 | {mark(bool(got) and all(g == 4 for g in got))} |")
    for view in ("desk1", "desk2"):
        k = f"{view}/wheel-burst-in"
        now = summary["scenarios"].get(k)
        if now:
            got = now.get("steps_runs", [])
            want = now.get("steps_expected_runs", [])
            ok = bool(got) and got == want and now.get("whole_level_frames", 0) == 0
            out.append(f"| Wheel burst, 24 x -12 (desk dpr {view[-1]}): steps / the rule's steps for the delivered events / frames that moved a whole level | {'4' if view == 'desk1' else '2'} / - / - | {'n/a' if not get(before, k, 'steps_runs') else with_range(before['scenarios'][k]['steps_runs']) + ' / - / ' + str(get(before, k, 'whole_level_frames'))} | {with_range(got)} / {with_range(want)} / {now.get('whole_level_frames', 0):.0f} | equal, and 0 | {mark(ok)} |")
    if summary.get("style_p95_pinch_in") is not None:
        bs = (before or {}).get("style_p95_pinch_in")
        tgt, ratio = scaled_target(3.5, 6.5, bs)
        out.append(f"| Style recalc p95, pinch in (desk dpr 1, traced), ms | 6.5 | {'n/a' if bs is None else f'{bs:.2f}'} | {summary['style_p95_pinch_in']:.2f} ({', '.join(f'{x:.2f}' for x in summary['style_p95_runs'])}) | <= {tgt:.1f} | {mark(summary['style_p95_pinch_in'] <= tgt)} |")
    return "\n".join(out)


# ---- main -------------------------------------------------------------------------------------------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n", 2)[2])
    ap.add_argument("--demo", default=os.environ.get("DEMO_ROOT"), help="a built demo (scripts/build_demo.py); default $DEMO_ROOT")
    ap.add_argument("--runs", type=int, default=3, help="repetitions of each view; the median is taken (at least 3 for a figure that is reported)")
    ap.add_argument("--only", default=os.environ.get("ONLY", ""), help="comma-separated scenario names; default $ONLY, else all")
    ap.add_argument("--configs", default="desk1,desk2,phone", help="the views to run")
    ap.add_argument("--trace", action="store_true", help="also run traced repetitions of the desk dpr 1 pinch in, for the style p95")
    ap.add_argument("--jobs", type=int, default=3, help="runs at once (default 3: one per view)")
    ap.add_argument("--timeout", type=int, default=1500, help="seconds one run may take")
    ap.add_argument("--out", default=None, help="a folder for the raw runs (default: a new scratch folder, kept)")
    ap.add_argument("--before", default=None, help="a summary.json of an earlier session, to show beside this one")
    args = ap.parse_args(argv)
    try:
        if not args.demo or not Path(args.demo).is_dir():
            raise UsageError("--demo must name a built demo folder")
        configs = [c for c in args.configs.split(",") if c]
        for c in configs:
            if c not in B.CONFIGS:
                raise UsageError(f"unknown view {c!r}")
        work = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="paint-measure-"))
        work.mkdir(parents=True, exist_ok=True)
        try:
            copy = B.prepared_copy(Path(args.demo), work)
        except B.AnchorError as err:
            raise UsageError(str(err))
    except UsageError as err:
        print(f"measure.py: {err}", file=sys.stderr)
        return 2
    print(f"measure.py: raw runs in {work}", file=sys.stderr)
    jobs: list[tuple[str, str, bool, str]] = [(cfg, str(i + 1), False, args.only) for i in range(args.runs) for cfg in configs]
    if args.trace and "desk1" in configs:
        jobs += [("desk1", f"t{i + 1}", True, "pinch-in") for i in range(args.runs)]
    started = time.time()
    paths: list[Path] = []
    failed = 0
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        futures = [(j, pool.submit(run_driver, copy, j[0], j[1], work, j[2], j[3], args.timeout)) for j in jobs]
        for j, fut in futures:
            try:
                paths.append(fut.result())
                print(f"measure.py: {j[0]} run {j[1]} done ({time.time() - started:.0f} s)", file=sys.stderr)
            except Exception as err:  # a failed run is reported and the others are still read
                failed += 1
                print(f"measure.py: {err}", file=sys.stderr)
    loaded = [(p, json.loads(p.read_text(encoding="utf-8"))) for p in paths]
    plain = [p for p, d in loaded if not d["traced"]]
    style: dict[str, float] = {}
    style_runs: list[float] = []
    for p, d in loaded:
        if not d["traced"]:
            continue
        for s in d["scenarios"]:
            if s.get("trace") and (work / s["trace"]).exists():
                style_runs.append(T.style_p95_ms(work / s["trace"], s["input_ms"] + 200))
    table = collect(plain, style)
    summary = summarise(table, style_runs)
    (work / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    before = json.loads(Path(args.before).read_text(encoding="utf-8")) if args.before else None
    print(f"## Zoom measure: {len(plain)} runs of {', '.join(configs)} (median of {args.runs}, range in brackets); raw data in `{work}`\n")
    print(scenario_table(table))
    print()
    print(done_tables(summary, before, "ring"))
    print()
    print(done_tables(summary, before, "view"))
    print()
    print(city_table(table))
    print()
    print(city_targets(summary, before))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
