"""Tests of the zoom measure harness (`scripts/paint_measure/`, CITY-LOOK CL-P1): the injection into a copy of the demo (exits unless the anchor is found exactly once),
the statistics (median and range, the scaled target), the wheel-step rule of Z8 applied to delivered events, the frames that move a whole level, and the style-recalculation
p95 read from a Chrome trace. Offline: no browser, no server.

Run: uv run --with pytest==9.1.1 pytest scripts/tests/test_paint_measure.py
"""
from __future__ import annotations

import gzip
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1] / "paint_measure"
sys.path.insert(0, str(HERE))
import browser as B  # noqa: E402
import chrometrace as T  # noqa: E402
import measure as M  # noqa: E402

LINE = "  world = createWorld({ layout: first.layout, hooks, painter });"


def test_the_injection_goes_after_the_one_statement_and_exits_when_it_is_not_found_exactly_once():
    text = f"a\n{LINE}\nb\n"
    out = B.inject(text)
    assert out.splitlines() == ["a", LINE, "  " + B.INJECTED, "b"], "the line after the statement, with its indent"
    with pytest.raises(B.AnchorError):
        B.inject("a\nb\n")
    with pytest.raises(B.AnchorError):
        B.inject(f"{LINE}\n{LINE}\n")
    with pytest.raises(B.AnchorError):
        B.inject(out)


def test_a_copy_is_patched_and_the_built_demo_is_not(tmp_path):
    demo = tmp_path / "demo"
    (demo / "js" / "app" / "mount").mkdir(parents=True)
    target = demo / B.WORLD_FILE
    target.write_text(f"x\n{LINE}\n", encoding="utf-8")
    copy = B.prepared_copy(demo, tmp_path / "work")
    assert B.INJECTED in (copy / B.WORLD_FILE).read_text(encoding="utf-8")
    assert B.INJECTED not in target.read_text(encoding="utf-8"), "the built demo is never patched"


def test_the_phone_pans_the_overview_too_and_no_job_at_a_sixteenth_is_timed():
    driver = (HERE / "driver.py").read_text(encoding="utf-8")
    phone = driver.split('run("touch-pinch-out"')[1].split('cold("cold-overview"')[0]
    assert 'run("touch-pan-mid", touch_pan, prep=lambda: to_level(0.5))' in phone
    assert 'run("touch-pan-overview", touch_pan, prep=lambda: to_level(0.25))' in phone, "the phone's overview is the level a finger pans first"
    assert "1 / 16" not in (HERE / "measure.js").read_text(encoding="utf-8"), "the city paints nothing at 1/16: the lowest level is 1/4"


def test_measure_exits_2_when_the_anchor_is_missing(tmp_path):
    demo = tmp_path / "demo"
    (demo / "js" / "app" / "mount").mkdir(parents=True)
    (demo / B.WORLD_FILE).write_text("nothing here\n", encoding="utf-8")
    (demo / "index.html").write_text("<html></html>", encoding="utf-8")
    done = subprocess.run([sys.executable, str(HERE / "measure.py"), "--demo", str(demo), "--runs", "1"], capture_output=True, text=True, timeout=60)
    assert done.returncode == 2, done.stderr


def test_median_range_and_the_scaled_target():
    assert M.median([3, 1, 2]) == 2 and M.median([1, 2, 3, 100]) == 2.5
    assert M.with_range([5, 1, 3]) == "3 (1-5)" and M.with_range([4]) == "4" and M.with_range([]) == "n/a"
    assert M.scaled_target(1000, 7697, 7000) == (1000, None), "within 30 %: the target stays"
    t, ratio = M.scaled_target(1000, 7697, 19403)
    assert ratio and abs(ratio - 19403 / 7697) < 1e-9 and abs(t - 1000 * ratio) < 1e-6, "over 30 %: the target scales by the ratio"
    assert M.scaled_target(1000, 7697, None) == (1000, None)


def test_the_wheel_steps_follow_the_rule_for_the_delivered_events():
    ev = lambda dy, **k: {"dy": dy, **k}  # noqa: E731
    assert M.wheel_steps([ev(-100)] * 4, 900) == 4, "four notches are four steps"
    assert M.wheel_steps([ev(-12)] * 24, 900) == 5, "24 events of 12 px: 288 px, one step per 50"
    assert M.wheel_steps([ev(-250)], 900) == 1, "a big delta is one notch, one step"
    assert M.wheel_steps([ev(-30), ev(30), ev(30)], 900) == -1, "a sign change resets the accumulator"
    assert M.wheel_steps([ev(-40), ev(-100), ev(-40)], 900) == 1, "a notch resets it"
    assert M.wheel_steps([ev(-2, mode=1)], 900) == 1, "two lines are 80 px"
    assert M.wheel_steps([ev(1, mode=2)], 900) == -1, "a page is the view's height"
    assert M.wheel_steps([ev(-4, ctrl=True)] * 50, 900) == 0, "a ctrl wheel is a pinch, not a step"


def test_a_frame_that_moves_a_whole_level_is_counted_and_a_smooth_zoom_is_not():
    levels = [0.25, 0.5, 1, 2]
    assert M.whole_level_frames([0.25, 0.5, 0.5], levels) == 1
    assert M.whole_level_frames([0.251, 0.5], levels) == 1
    smooth = [0.5 * 2 ** (i / 10) for i in range(11)]
    assert M.whole_level_frames(smooth, levels) == 0
    assert abs(M.max_jump_octaves([1, 2, 2.1]) - 1.0) < 1e-9


def _trace(frames: list[tuple[float, float, float]]) -> list[dict]:
    """A trace of a renderer main thread: for each (start us, frame length us, style us) a task holding a style recalculation and a commit."""
    events = [{"ph": "M", "name": "thread_name", "pid": 1, "tid": 7, "args": {"name": "CrRendererMain"}}]
    for start, length, style in frames:
        events.append({"ph": "X", "name": "RunTask", "pid": 1, "tid": 7, "ts": start, "dur": length})
        events.append({"ph": "X", "name": "UpdateLayoutTree", "pid": 1, "tid": 7, "ts": start + 10, "dur": style})
        events.append({"ph": "X", "name": "Commit", "pid": 1, "tid": 7, "ts": start + length - 20, "dur": 10})
    events.append({"ph": "X", "name": "RunTask", "pid": 1, "tid": 7, "ts": 1, "dur": 5})  # a task with no commit is no frame
    return events


def test_the_style_p95_is_read_per_frame_from_a_trace(tmp_path):
    frames = [(10_000 * (i + 1), 5_000, 1_000 if i < 19 else 9_000) for i in range(20)]
    per = T.style_per_frame(_trace(frames))
    assert len(per) == 20 and per[0] == 1.0 and per[-1] == 9.0, "ms of style work in each frame"
    path = tmp_path / "t.json.gz"
    with gzip.open(path, "wb") as f:
        f.write(json.dumps({"traceEvents": _trace(frames)}).encode())
    assert T.style_p95_ms(path) >= 1.0
    assert len(T.style_per_frame(_trace(frames), window_ms=100)) <= 11, "a window keeps the frames of the input"


def _scenario(sharp: float, ring: float | None) -> dict:
    s = {"name": "wheel-step-in", "input_ms": 100.0, "sharp_after_input_ms": sharp, "before": {"levels": [0.25, 0.5, 1], "zoom": 0.25}, "after": {"zoom": 1},
         "metrics_delta": {}, "page_errors": [], "rec": {"frames": [16.0] * 5, "zooms": [], "long": [], "jobs": {}, "wheel": [], "C": {"canvasNew": 0, "canvasMoving": 0, "ctxMoving": 0, "canvasPxAlloc": 0}}}
    if ring is not None:
        s["sharp_ring_ms"] = ring
    return s


def test_the_ring_included_time_is_its_own_figure_and_an_older_file_falls_back_to_the_views():
    a = M.scenario_row(_scenario(12.0, 530.0), 900)
    assert a["sharp"] == 12.0 and a["sharp_ring"] == 530.0 and not a["never_ring"]
    b = M.scenario_row(_scenario(12.0, None), 900)
    assert b["sharp_ring"] == 12.0, "a file with no ring figure stands in with the view's"
    c = M.scenario_row(_scenario(12.0, -1), 900)
    assert c["never_ring"] and c["sharp_ring"] == 20000 and not c["never_sharp"]


def test_the_done_tables_are_written_by_both_rules_and_only_the_honest_one_carries_the_other_measures():
    rows = {"desk1/wheel-step-in": {"sharp": 12.0, "sharp_runs": [12.0, 13.0, 11.0], "sharp_ring": 530.0, "sharp_ring_runs": [530.0, 540.0, 520.0], "never_sharp": 0, "never_ring": 0}}
    summary = {"scenarios": rows, "style_p95_pinch_in": None, "style_p95_runs": []}
    ring = M.done_tables(summary, None, "ring")
    view = M.done_tables(summary, None, "view")
    assert "ring included" in ring and "530" in ring and "Other measures" in ring
    assert "the old rule" in view and "12" in view and "Other measures" not in view


def test_the_city_rows_read_the_tiles_time_the_memory_the_placements_and_the_forced_style():
    s = _scenario(900.0, 1500.0) | {"sharp_tiles_ms": 400.0, "bytes_tiles": 24e6, "bytes_ring": 48e6, "jobs_tiles": 20}
    s["rec"] |= {"jobs": {"ground@0.5": {"n": 20, "stale": 0, "cancelled": 0, "failed": 0}, "facade": {"n": 3, "stale": 0, "cancelled": 0, "failed": 0}}, "pchanges": 1, "pmoving": 0,
                 "loaf": [{"dur": 60.0, "scripts": [{"url": "js/a.js", "forced": 2.5}, {"url": "js/b.js", "forced": 1.0}, {"url": "", "forced": 9.0}]}, {"dur": 80.0, "scripts": []}]}
    row = M.scenario_row(s, 900)
    assert (row["sharp_tiles"], row["mb_tiles"], row["mb_ring"], row["jobs_tiles"]) == (400.0, 24.0, 48.0, 20)
    assert (row["loafmax"], row["forced"], row["pchanges"], row["pmoving"]) == (80.0, 3.5, 1, 0)
    assert M.kinds_of([row]) == "facade 3, ground@0.5 20"
    old = M.scenario_row(_scenario(12.0, 530.0), 900)
    assert old["sharp_tiles"] is None and old["mb_ring"] is None, "a file of an older driver has no such figure"
    table = {"desk2": {"cold-overview": [row]}}
    summary = M.summarise(table, [])
    out = M.city_targets(summary, None)
    assert "| cold-overview, desk dpr 2: view sharp ms | n/a | 400 | <= 2500 | met |" in out
    assert "| Overview, desk dpr 2, ring included: MB kept | n/a | 48 | - | recorded |" in out and "desk dpr 1" not in out
    assert "ground@0.5 20" in M.city_table(table)
