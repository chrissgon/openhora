# The paint measure (CW2b)

The browser measure the spec of CITY-WORLD asks of CW2b: the time of each paint job in the Worker, of a 512 by 512 strip upload and of a light tile on the main
thread. It is a tool, not part of the interface: nothing under `interface/` loads it, and the built demo does not carry it.

## Running it

`measure.html` and `measure.js` must be served from the root of the interface folder (so that `./js/app/paint-worker.js`, the product's own Worker literal,
resolves as in the product), with a server that stores what the page POSTs to `/measure-result`. The repository holds no such server. Any static server that
(1) serves the `interface/` folder (or a built demo folder) at `/`, (2) maps `/measure.html` and `/measure.js` to the two files here, and (3) writes the body of
a POST to `/measure-result` to a file does. In Python's standard library that is about 40 lines: a `ThreadingHTTPServer` whose `do_GET` picks the file by that rule
(with `text/javascript` for `.js`) and whose `do_POST` writes `self.rfile.read(int(self.headers["Content-Length"]))` to `result-<n>.json` and answers 200. The page starts by itself; `?reps=N` sets the repeats of each job (default 5) and `?manual=1` waits for a button.

When it finishes it POSTs one JSON document (content type `application/json`) to `/measure-result` on its own origin, shows the same text on the page, and sets
the document title to `measure done` (`measure failed` when a step threw; the document still posts).

## The result (`format` 1)

```
{ "format": 1, "ok": true|false, "started": ISO, "finished": ISO, "reps": N, "errors": [text],
  "env": { "user_agent", "hardware_concurrency", "device_pixel_ratio", "clock_step_ms", "page" },
  "jobs": { "<name>": { "kind", "bytes", "reps", "worker_ms": S, "round_trip_ms": S } },
  "queue": { "one_worker": Q, "two_workers": Q },
  "strip": { "strip_512x512_per_call_ms": S, "strip_512x512_batch_mean_ms": S, "strip_512x512_forced_by_readback_ms": S,
             "interior_strip_512x464_dirty_rect_batch_mean_ms": S, "interior_strip_512x464_dirty_rect_forced_by_readback_ms": S },
  "light_tile": { "real", "per_call_ms": S, "batch_mean_ms": S, "forced_by_readback_ms": S },
  "verdict": { "strip_512_batch_mean_ms", "strip_512_forced_p95_ms", "dirty_rect_strip_batch_mean_ms", "dirty_rect_strip_forced_p95_ms",
               "light_tile_batch_mean_ms", "light_tile_forced_p95_ms", "strip_over_4_ms": true|false } }
S = { "n", "mean", "median", "p95", "min", "max" }   (milliseconds)
Q = { "cores", "workers_started_were", "inline_at_end", "workers_at_end", "jobs",
      "last_facade_ms", "last_ground_ms", "total_ms" }   (a 9-building fling: 9 facades, 30 ground tiles, 9 interiors, priorities in that order)
```

`worker_ms` is the painter's own time inside the Worker; `round_trip_ms` adds the message, the clone of the job and the transfer of the picture. `clock_step_ms`
is the smallest step of `performance.now` (Safari shows 1 ms), which is why a strip is also timed over batches of 50 and why a forced variant, a 1 by 1
`getImageData` after each strip that makes the browser finish what it queued, is reported. The light tile is the real `drawLightMap` of `blocks/world-light.js` (24 halos, 8 lit rectangles and 4 vignettes on a 512 by 512 canvas).

The stop rule of CW2b is `verdict.strip_over_4_ms`: true when the batch mean or the forced p95 of either strip (512 by 512, or the 512 by 464 dirty rect of an interior) is over 4 ms.

## What this measures for the paint service

The paint service has no timer: the page calls `service.tick()` from a loop entry that is **not ambient** and is held while `service.busy` is true (a Worker holds
a job, or inline jobs are waiting). `tick()` reads the clock for a Worker's 10 s silence, which counts only the time frames ran, and after a failure runs one
inline job per frame. A loop that stops at rest or while the page is hidden would leave inline jobs and a dead Worker unnoticed.

## The zoom measure (CITY-LOOK, CL-P1)

`measure.py`, `driver.py`, `hooks.js`, `browser.py`, `chrometrace.py` and `checks.py` measure how fast the city world's zoom becomes sharp and what it costs while it moves, in a
real browser. They are tools: nothing under `interface/` loads them.

```
python3 scripts/build_demo.py --out <dir> --replace
python3 scripts/paint_measure/measure.py --demo <dir> --runs 3 --trace --jobs 3 [--before <earlier summary.json>] [--out <folder>]
python3 scripts/paint_measure/checks.py --demo <dir> --check half-tile
python3 scripts/paint_measure/checks.py --demo <dir> --check bitmap-upload
python3 scripts/paint_measure/checks.py --demo <dir> --check no-outside
python3 scripts/paint_measure/checks.py --demo <dir> --check night-flash [--shots <folder>]
python3 scripts/paint_measure/checks.py --demo <dir> --check bmark-outside
python3 scripts/paint_measure/checks.py --demo <dir> --check world-scroll
python3 scripts/paint_measure/checks.py --demo <dir> --check no-blink
python3 scripts/paint_measure/checks.py --demo <dir> --check figure-press
```

- Time to sharp is written by two rules, side by side: the **honest rule** counts from the last input event to the view sharp **and** the ring (asked after SETTLE_MS of rest) painted, and
  the **old rule** counts the view only. A third figure, **tiles** (the camera at rest, no tile of the view unpainted or of an old mip, the shown facades in, whatever the service
  still does for the ring), is what "view sharp" means in the targets of CITY-LOOK 7.3. Wheel bursts and pinches are dispatched in the page, 16 ms apart by the page's own clock (a DevTools call awaits each event and would stretch the
  burst); the step scenarios pause between notches, never after the last.
- The browser is the pinned Playwright (`uv run --with playwright==1.63.0`, re-run by the script itself); `WB_CHROME` may name another Chromium executable.
- The built demo is copied to a scratch folder and one line, `globalThis.__wbWorld = world; globalThis.__wbPaint = paintOf();`, is put after the one `world = createWorld(...)`
  statement of the copy's `js/app/mount/world.js`; the script exits 2 unless that statement is found exactly once. The repository and the built demo are never patched.
- Each scenario of each view (desk 1440 by 900 at dpr 1 and 2, phone 390 by 760 at dpr 3) runs in a fresh page on a free 127.0.0.1 port. `measure.py` prints the table of every
  scenario (median of the runs, the range in brackets) and the done-when tables of the spec (time to sharp, the other measures) with the target beside each, then per row the jobs
  by kind, the MB kept, the placements, the longest frame and long animation frame and the forced style time, and the targets of 7.3.
- `cold-overview` (the city opened from the demo's building, timed from the change of address; the few tiles that page already keeps are in its record) and `cold-burst-out` (a burst
  out from level 3 with nothing of the city seen) each run in one more fresh page. The pans start at the level they name (1/2 and 1 on the desk; on the phone `touch-pan-mid` at 1/2 and `touch-pan-overview` at 1/4, its overview).
- Several runs at once share the cores: compare two tables only if both were taken with the same `--jobs`, in one session.
- `checks.py` exits 0 when the check passes, 1 when it fails, 2 on a usage error. `half-tile`: a 1/2 tile composed from its four 1:1 children is within a colour difference of 6 on every
  8 by 8 block of the Worker's picture. `bitmap-upload`: an uploaded tile is not blank and equals its job's pixels by the bitmap path and, with `createImageBitmap` removed, by strips.
  `no-outside`: on a desk of 1440 by 900 and a phone of 375 by 760, at 9 pans of the overview, the world's bounds are the reach around the buildings, inside the plan's extent, the view's rect is inside them and, with the
  page's ground colour set to magenta, no pixel of the world is magenta.
  `night-flash`: the page's frames are run one at a time and each is read from a screenshot, over the opening, zooms, a pan, a flight and the switch of the light: no frame shows a
  day-coloured area at night, nor a dark one by day. It takes several minutes and is run by hand, as the other checks are.
  `bmark-outside`: the brackets of a marked building stand outside it by the gap an agent's have, whole, with their halo, on the desk and the phone, by day and at night; the same
  reading must fail with the mark clipped to the building's box. On the desk the painted frames of one mouse drag are read as well: the mark stays on its building.
- Offline tests of the statistics, the wheel-step rule, the trace reading and the injection: `scripts/tests/test_paint_measure.py`.
