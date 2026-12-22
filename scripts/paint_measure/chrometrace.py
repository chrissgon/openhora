"""Read the style-recalculation cost per frame out of a Chrome trace (CITY-LOOK 7.2: "style recalc p95, pinch in").

The trace is the gzip file `driver.py` writes with `--trace`. A frame is one `ProxyMain::BeginMainFrame` (or `WebFrameWidgetImpl::BeginMainFrame`, `BeginMainThreadFrame`) of the renderer's main thread, and, in a trace
that has none of them (the headless shell's), one outermost main-thread task that holds a `Commit`; its style cost is the sum of the `UpdateLayoutTree` events (the
style recalculation) that start inside it. Pure functions over the event list, so a test can feed them a handmade trace; nothing here needs a browser.
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

FRAME_NAMES = ("ProxyMain::BeginMainFrame", "WebFrameWidgetImpl::BeginMainFrame", "BeginMainThreadFrame")
STYLE_NAMES = ("UpdateLayoutTree",)
TASK_NAMES = ("RunTask", "ThreadControllerImpl::RunTask")


def load(path: str | Path) -> list[dict]:
    """The events of a trace file (gzip or plain JSON; an object with `traceEvents` or a bare list)."""
    p = Path(path)
    raw = gzip.open(p).read() if p.suffix == ".gz" else p.read_bytes()
    data = json.loads(raw)
    return data["traceEvents"] if isinstance(data, dict) else data


def main_thread(events: list[dict]) -> tuple[int, int] | None:
    """(pid, tid) of the renderer main thread with the most events, or None when the trace names none."""
    names = {(e["pid"], e["tid"]): e["args"]["name"] for e in events if e.get("ph") == "M" and e.get("name") == "thread_name"}
    counts: dict[tuple[int, int], int] = {}
    for e in events:
        key = (e.get("pid"), e.get("tid"))
        if names.get(key) == "CrRendererMain" and e.get("ph") in ("X", "B", "E"):
            counts[key] = counts.get(key, 0) + 1
    return max(counts, key=lambda k: counts[k]) if counts else None


def percentile(values: list[float], q: float) -> float:
    """The q-quantile (0..1) of the values by linear interpolation; 0 for none."""
    if not values:
        return 0.0
    ordered = sorted(values)
    k = (len(ordered) - 1) * q
    lo = int(k)
    hi = min(lo + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (k - lo)


def frames_of(events: list[dict], main: tuple[int, int]) -> list[tuple[float, float]]:
    """The (start, end) of each frame of the main thread, in microseconds: the `BeginMainFrame` events when the trace has them, else the outermost tasks that hold a `Commit`
    (the rendering update of a frame ends in one commit)."""
    mine = [e for e in events if (e.get("pid"), e.get("tid")) == main and e.get("ph") == "X" and "dur" in e]
    named = sorted((e for e in mine if e["name"] in FRAME_NAMES), key=lambda e: e["ts"])
    if named:
        return [(e["ts"], e["ts"] + e["dur"]) for e in named]
    tasks: list[dict] = []
    end = -1.0
    for e in sorted((e for e in mine if e["name"] in TASK_NAMES), key=lambda e: (e["ts"], -e["dur"])):
        if e["ts"] >= end:
            tasks.append(e)
            end = e["ts"] + e["dur"]
    commits = sorted(e["ts"] for e in mine if e["name"] == "Commit")
    out: list[tuple[float, float]] = []
    ci = 0
    for t in tasks:
        while ci < len(commits) and commits[ci] < t["ts"]:
            ci += 1
        if ci < len(commits) and commits[ci] < t["ts"] + t["dur"]:
            out.append((t["ts"], t["ts"] + t["dur"]))
    return out


def style_per_frame(events: list[dict], window_ms: float | None = None) -> list[float]:
    """The style-recalculation time of each main-thread frame, in ms. A frame with no style work counts as 0. With `window_ms`, only the frames that start within that time of
    the first frame (the input of a scenario and a little after it, not the wait for the pictures that follows)."""
    main = main_thread(events)
    if main is None:
        return []
    styles = sorted((e for e in events if (e.get("pid"), e.get("tid")) == main and e.get("ph") == "X" and e.get("name") in STYLE_NAMES and "dur" in e), key=lambda e: e["ts"])
    out: list[float] = []
    si = 0
    frames = frames_of(events, main)
    first = frames[0][0] if frames else 0.0
    for start, end in frames:
        if window_ms is not None and start - first > window_ms * 1000:
            break
        total = 0.0
        while si < len(styles) and styles[si]["ts"] < start:
            si += 1
        j = si
        while j < len(styles) and styles[j]["ts"] < end:
            total += styles[j]["dur"]
            j += 1
        out.append(total / 1000.0)
    return out


def style_p95_ms(path: str | Path, window_ms: float | None = None) -> float:
    """The 95th percentile of `style_per_frame` for a trace file, in ms."""
    return percentile(style_per_frame(load(path), window_ms), 0.95)


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        frames = style_per_frame(load(arg), 1100.0)
        print(f"{Path(arg).name}: frames={len(frames)} style p50={percentile(frames, .5):.2f} p95={percentile(frames, .95):.2f} max={max(frames, default=0):.2f} ms")
