# The paint measure (CW2b)

The browser measure the spec of CITY-WORLD asks of CW2b: the time of each paint job in the Worker, of a 512 by 512 strip upload and of a light tile on the main
thread. It is a tool, not part of the interface: nothing under `interface/` loads it, and the built demo does not carry it.

## Running it

`measure.html` and `measure.js` must be served from the root of the interface folder (so that `./js/app/paint-worker.js`, the product's own Worker literal,
resolves as in the product), with a server that stores what the page POSTs to `/measure-result`. Any static server that maps these two files to the root and
accepts the POST does. The page starts by itself; `?reps=N` sets the repeats of each job (default 5) and `?manual=1` waits for a button.

When it finishes it POSTs one JSON document (content type `application/json`) to `/measure-result` on its own origin, shows the same text on the page, and sets
the document title to `measure done` (`measure failed` when a step threw; the document still posts).

## The result (`format` 1)

```
{ "format": 1, "ok": true|false, "started": ISO, "finished": ISO, "reps": N, "errors": [text],
  "env": { "user_agent", "hardware_concurrency", "device_pixel_ratio", "clock_step_ms", "page" },
  "jobs": { "<name>": { "kind", "bytes", "reps", "worker_ms": S, "round_trip_ms": S } },
  "queue": { "one_worker": Q, "two_workers": Q },
  "strip": { "strip_512x512_per_call_ms": S, "strip_512x512_batch_mean_ms": S,
             "interior_strip_512x464_dirty_rect_batch_mean_ms": S, "strip_512x512_forced_by_readback_ms": S },
  "light_tile": { "stand_in", "per_call_ms": S, "batch_mean_ms": S, "forced_by_readback_ms": S },
  "verdict": { "strip_512_batch_mean_ms", "strip_512_forced_median_ms", "strip_over_4_ms": true|false } }
S = { "n", "mean", "median", "p95", "min", "max" }   (milliseconds)
Q = { "cores", "workers_started_were", "inline_at_end", "workers_at_end", "jobs",
      "last_facade_ms", "last_ground_ms", "total_ms" }   (a 9-building fling: 9 facades, 30 ground tiles, 9 interiors, priorities in that order)
```

`worker_ms` is the painter's own time inside the Worker; `round_trip_ms` adds the message, the clone of the job and the transfer of the picture. `clock_step_ms`
is the smallest step of `performance.now` (Safari shows 1 ms), which is why a strip is also timed over batches of 50 and why a forced variant, a 1 by 1
`getImageData` after each strip that makes the browser finish what it queued, is reported. The light tile is a stand-in (24 halos with `lighten` and one
`multiply` on a 512 by 512 canvas), since `drawLightMap` of CW3 is not in this pull request's base.

The stop rule of CW2b is `verdict.strip_over_4_ms`.
