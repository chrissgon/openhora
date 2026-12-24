"""Drive the demo's city world through the zoom and pan scenarios of the profiler's report and record what the page did (CITY-LOOK 7.3). One run is one view (`desk1`,
`desk2` or `phone`) and one repetition; `measure.py` starts it, with the pinned Playwright, on a copy of the demo that holds the injected globals, and reads its JSON.

    uv run --with playwright==1.63.0 python3 scripts/paint_measure/driver.py --root <demo copy> --config desk1 --rep 1 --out <dir> [--trace] [--only a,b]

Input goes through the DevTools protocol (`Input.dispatchMouseEvent`, `Input.dispatchTouchEvent`), the autopilot is taken over with a key press, reduced motion is off and
the route is `#/city`. The scenarios run in that page one after the other, except the two cold ones, each in a fresh page of its own; the file is written after each one.
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import browser as B  # noqa: E402

CATS = ["devtools.timeline", "disabled-by-default-devtools.timeline", "disabled-by-default-devtools.timeline.frame", "toplevel", "v8.execute", "blink.user_timing"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", required=True, type=Path, help="the demo copy that holds the injected globals")
    ap.add_argument("--config", required=True, choices=sorted(B.CONFIGS))
    ap.add_argument("--rep", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--trace", action="store_true", help="record a Chrome trace of each scenario (for the style p95)")
    ap.add_argument("--only", default="", help="comma-separated scenario names")
    args = ap.parse_args()
    B.ensure_playwright()
    args.out.mkdir(parents=True, exist_ok=True)
    only = set(filter(None, args.only.split(",")))
    cfg, rep, tracing, out = args.config, args.rep, args.trace, args.out
    results: dict = {"config": cfg, "rep": rep, "traced": tracing, "scenarios": []}
    path = out / f"{cfg}-{rep}.json"
    with B.serve(args.root) as port, B.browser() as (_pw, b):
        ctx = B.new_context(b, cfg)
        try:
            pg = B.open_city(ctx, port)
            page_errors: list[str] = []
            pg.on("pageerror", lambda e: page_errors.append(str(e)))
            cdp = ctx.new_cdp_session(pg)
            cdp.send("Performance.enable")
            results["first_idle_ms"] = pg.evaluate("__waitIdle(30000)")
            lat: list[float] = []

            def metrics():
                return {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}

            def stats():
                return pg.evaluate("""() => { const w = globalThis.__wbWorld; if (!w) return {}; const s = w.stats(); let px = 0, n = 0; for (const c of document.querySelectorAll('canvas')) { n++; px += c.width * c.height; }
                  return { ...s, levels: w.control.camera.levels(), canvases: n, canvasMPx: px / 1e6 }; }""")

            def target():
                return pg.evaluate("""() => { const b = document.querySelector('.wb-scr-02-bld[data-project]'); const w = __wbWorld.el.getBoundingClientRect();
                  if (!b) return [w.x + w.width / 2, w.y + w.height / 2]; const r = b.getBoundingClientRect();
                  const left = w.width > 800 ? 380 : 40; const x = Math.min(Math.max(r.x + r.width / 2, w.x + left), w.x + w.width - 80), y = Math.min(Math.max(r.y + r.height / 2, w.y + 140), w.y + w.height - 120); return [x, y]; }""")

            def send(method, params):
                t = time.perf_counter()
                cdp.send(method, params)
                lat.append((time.perf_counter() - t) * 1000)

            def wheel(x, y, dy, ctrl=False):
                send("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": x, "y": y, "deltaX": 0, "deltaY": dy, "modifiers": 2 if ctrl else 0})

            def paced(n, every_ms, fn):
                t0 = time.perf_counter()
                for i in range(n):
                    wait = t0 + i * every_ms / 1000 - time.perf_counter()
                    if wait > 0:
                        time.sleep(wait)
                    fn(i)

            def drag(x0, y0, dx, dy, n=60, touch=False):
                if touch:
                    send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x0, "y": y0, "id": 1}]})
                    paced(n, 16, lambda i: send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x0 + dx * (i + 1) / n, "y": y0 + dy * (i + 1) / n, "id": 1}]}))
                    send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
                else:
                    send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x0, "y": y0})
                    send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x0, "y": y0, "button": "left", "clickCount": 1})
                    paced(n, 16, lambda i: send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x0 + dx * (i + 1) / n, "y": y0 + dy * (i + 1) / n, "button": "left", "buttons": 1}))
                    send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x0 + dx, "y": y0 + dy, "button": "left", "clickCount": 1})

            def notches(dy, n=4, every_ms=700):
                """n wheel notches, `every_ms` apart: the pause is between them, never after the last, so that the time to sharp is counted from the last input."""
                for i in range(n):
                    wheel(*target(), dy)
                    if i < n - 1:
                        time.sleep(every_ms / 1000)

            def burst(n, dy, ctrl=False, every_ms=16):
                """A burst of wheel events dispatched in the page, `every_ms` apart by the page's own clock (a DevTools call awaits each event and would stretch the burst)."""
                x, y = target()
                pg.evaluate(f"__burst({n}, {dy}, {'true' if ctrl else 'false'}, {x}, {y}, {every_ms})")

            def pinch_touch(cx, cy, d0, d1, n=50):
                def pts(d):
                    return [{"x": cx - d / 2, "y": cy, "id": 1}, {"x": cx + d / 2, "y": cy, "id": 2}]
                send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": pts(d0)})
                paced(n, 16, lambda i: send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": pts(d0 + (d1 - d0) * (i + 1) / n)}))
                send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})

            def button(label, times, every_ms=700):
                loc = pg.get_by_label(label).first
                box = loc.bounding_box() if loc.count() and loc.is_visible() else None
                if not box:
                    # no visible button (the phone): the button's own handler, world.zoomBy
                    step = 1 if label == "Zoom in" else -1
                    paced(times, every_ms, lambda i: pg.evaluate(f"__wbWorld.zoomBy({step})"))
                    return
                x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

                def one(_i):
                    send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left", "clickCount": 1})
                    send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y, "button": "left", "clickCount": 1})
                paced(times, every_ms, one)

            def reset_fit():
                pg.evaluate("__wbWorld.fit()")
                return pg.evaluate("__waitIdle(30000)")

            def zoom_to(z):
                """Step the zoom from where it is until it rests at the level `z`."""
                for _ in range(12):
                    now = pg.evaluate("__wbWorld.stats().zoom")
                    if abs(now - z) < 1e-6:
                        return
                    button("Zoom in" if now < z else "Zoom out", 1)
                    pg.evaluate("__waitIdle(30000)")
                raise RuntimeError(f"the zoom never rested at {z}")

            def run(name, action, prep=None, idle=True):
                if only and name not in only:
                    return
                if prep:
                    prep()
                pre_idle = pg.evaluate("__waitIdle(30000)") if idle else None
                before = stats()
                m0 = metrics()
                lat.clear()
                if tracing:
                    b.start_tracing(page=pg, categories=CATS)
                pg.evaluate("__recStart()")
                t0 = time.perf_counter()
                action()
                t_in = (time.perf_counter() - t0) * 1000
                # time to sharp from the last input event: the view's (the old rule) and the ring's (ring included)
                sharp_both = pg.evaluate("__waitSharp(20000)")
                sharp, sharp_ring = sharp_both["view"], sharp_both["ring"]
                rec = pg.evaluate("__recStop()")
                trace = None
                if tracing:
                    data = b.stop_tracing()
                    trace = f"{cfg}-{rep}-{name}.json.gz"
                    with gzip.open(out / trace, "wb") as f:
                        f.write(data)
                m1 = metrics()
                after = stats()
                dm = {k: m1[k] - m0.get(k, 0) for k in m1 if isinstance(m1[k], (int, float))}
                results["scenarios"].append({"name": name, "pre_idle_ms": pre_idle, "input_ms": t_in, "sharp_after_input_ms": sharp, "sharp_ring_ms": sharp_ring, "before": before, "after": after,
                                             "sharp_tiles_ms": sharp_both["tiles"], "bytes_tiles": sharp_both["bytesTiles"], "bytes_ring": sharp_both["bytesRing"], "jobs_tiles": sharp_both["jobsTiles"],
                                             "metrics_delta": dm, "rec": rec, "dispatch_ms": list(lat), "trace": trace, "page_errors": list(page_errors)})
                page_errors.clear()
                path.write_text(json.dumps(results), encoding="utf-8")
                print(cfg, rep, name, "frames", len(rec["frames"]), "p", before.get("p"), "->", after.get("p"), "tiles", round(sharp_both["tiles"]), "sharp", round(sharp), "ring", round(sharp_ring), flush=True)

            def to_level(z):
                reset_fit()
                zoom_to(z)

            def cold(name, action, prep=None):
                """One scenario in a page of its own, on the screen the demo's tour reached (a building): what that page holds of the city is in the record's `before`."""
                nonlocal pg, cdp
                if only and name not in only:
                    return
                first, first_cdp = pg, cdp
                fresh = B.new_context(b, cfg)
                try:
                    pg = B.open_demo(fresh, port)
                    pg.on("pageerror", lambda e: page_errors.append(str(e)))
                    cdp = fresh.new_cdp_session(pg)
                    cdp.send("Performance.enable")
                    pg.wait_for_function("() => globalThis.__wbWorld && globalThis.__wbPaint", timeout=15000)
                    run(name, action, prep=prep, idle=False)
                finally:
                    pg, cdp = first, first_cdp
                    fresh.close()

            def inside_at_three():
                if not pg.evaluate("location.hash.startsWith('#/p/')"):
                    raise RuntimeError("the demo's tour is not on a building")
                pg.evaluate("__waitIdle(30000)")
                zoom_to(3)

            if cfg != "phone":
                run("wheel-step-in", lambda: notches(-100), prep=reset_fit)
                run("wheel-step-out", lambda: notches(100))
                # the pool and the caches are warm now: the same step in again, to count the canvases made while moving
                run("warm-step-in", lambda: notches(-100), prep=reset_fit)
                run("wheel-burst-in", lambda: burst(24, -12), prep=reset_fit)
                run("wheel-burst-out", lambda: burst(24, 12))
                run("pinch-in", lambda: burst(52, -4, ctrl=True), prep=reset_fit)
                run("pinch-out", lambda: burst(52, 4, ctrl=True))
                run("buttons-in", lambda: button("Zoom in", 4), prep=reset_fit)
                run("buttons-out", lambda: button("Zoom out", 4))
                run("pan-at-half", lambda: (drag(1000, 500, -500, -150), drag(500, 350, 500, 150)), prep=lambda: to_level(0.5))
                run("pan-at-one", lambda: (drag(1000, 500, -500, -150), drag(500, 350, 500, 150)), prep=lambda: to_level(1))
            else:
                run("buttons-in", lambda: button("Zoom in", 4), prep=reset_fit)
                run("buttons-out", lambda: button("Zoom out", 4))

                def mid():
                    return pg.evaluate("(() => { const r = __wbWorld.el.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 3]; })()")
                run("touch-pinch-in", lambda: (lambda xy: pinch_touch(xy[0], xy[1], 60, 300))(mid()), prep=reset_fit)
                run("touch-pinch-out", lambda: (lambda xy: pinch_touch(xy[0], xy[1], 300, 60))(mid()))

                def touch_pan():
                    x, y = mid()
                    drag(x + 100, y, -200, -80, touch=True)
                    drag(x - 100, y - 80, 200, 80, touch=True)
                run("touch-pan-mid", touch_pan, prep=lambda: to_level(0.5))
                run("touch-pan-overview", touch_pan, prep=lambda: to_level(0.25))
            cold("cold-overview", lambda: pg.evaluate("location.hash = '#/city'"))
            cold("cold-burst-out", lambda: burst(24, 12), prep=inside_at_three)
            results["errors"] = page_errors[:20]
        finally:
            path.write_text(json.dumps(results), encoding="utf-8")
            ctx.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
