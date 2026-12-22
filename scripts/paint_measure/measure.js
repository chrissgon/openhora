// The browser measure of CW2b (CITY-WORLD, 12): the time of each paint job in the Worker, of a 512 by 512 strip upload and of a light tile on the main thread.
// Not part of the interface: it is served beside it by a small static server that puts this file and measure.html at the root of the interface folder (so that the
// page's own Worker literal, "./js/app/paint-worker.js", resolves as it does in the product) and that stores what the page POSTs to /measure-result. See README.md.
//
// The page starts by itself (add ?manual=1 to wait for the button, ?reps=N for the repeats of each job, default 5). When it finishes it POSTs one JSON document to
// the page's own origin at /measure-result (the format is in README.md), shows it below and sets the document title to "measure done" (or "measure failed").
import { cityPlan, sliceOf } from "./js/office/city/plan.js";
import { planBuilding } from "./js/office/building/plan.js";
import { createPaintService } from "./js/app/paint-service.js";
import { drawLightMap } from "./js/blocks/world-light.js";

const params = new URLSearchParams(location.search);
const REPS = Math.max(1, Number(params.get("reps")) || 5);
const status = document.getElementById("status");
const out = document.getElementById("out");
const say = (text) => { status.textContent = text; };
const now = () => performance.now();

/** @param {number[]} xs */
function stats(xs) {
  const s = [...xs].sort((a, b) => a - b);
  const q = (p) => s[Math.min(s.length - 1, Math.floor(p * s.length))];
  const mean = s.reduce((a, b) => a + b, 0) / s.length;
  return { n: s.length, mean: round(mean), median: round(q(0.5)), p95: round(q(0.95)), min: round(s[0]), max: round(s[s.length - 1]) };
}
const round = (v) => Math.round(v * 1000) / 1000;

/** The smallest step the clock shows (Safari rounds `performance.now` to 1 ms): the cost of one call below it is measured over a batch. */
function clockStep() {
  let best = Infinity;
  for (let i = 0; i < 2000; i++) {
    const a = now();
    let b = now();
    while (b === a) b = now();
    best = Math.min(best, b - a);
  }
  return round(best);
}

const AREAS = ["design", "engineering", "marketing", "sales", "product", "finance", "legal", "support", "research", "ops", "hr", "qa", "data", "legal2", "cs", "it"];
const planOf = (n) => planBuilding(AREAS.slice(0, n).map((key) => ({ key, desks: 3 })));
const ids = Array.from({ length: 20 }, (_, i) => ({ id: `project-${i + 1}`, cols: [3, 4, 5, 6, 8][i % 5] }));
const city = cityPlan(ids);
/** The slice a ground job at the mip 1 carries (its 512 px window), and a low job's (its rect). */
const cut = (tx, ty) => sliceOf(city, { x: tx * 512, y: ty * 512, w: 512, h: 512 });
const christmas = "christmas";
const built = city.buildings[0];
const tileOf = (x, y) => [Math.floor(x / 512), Math.floor(y / 512)];
const [bx, by] = tileOf(built.x + 300, built.y + 480);

/** The jobs measured: a name, what it is, and the job. */
const JOBS = [
  ...[2, 6, 10, 16].map((n) => ({ name: `interior ${n} areas`, job: { kind: "interior", dress: null, plan: planOf(n) } })),
  ...[6, 16].map((n) => ({ name: `occluders ${n} areas`, job: { kind: "occluders", dress: null, plan: planOf(n) } })),
  ...[3, 5, 8, 13].map((c) => ({ name: `facade ${c} columns m=1`, job: { kind: "facade", w: c * 256, seed: 7, floors: 3, lit: [1, 3], m: 1, dress: null } })),
  { name: "facade 5 columns m=1/4", job: { kind: "facade", w: 1280, seed: 7, floors: 3, lit: [1, 3], m: 0.25, dress: null } },
  { name: "facade 5 columns m=1 christmas", job: { kind: "facade", w: 1280, seed: 7, floors: 3, lit: [1, 3], m: 1, dress: christmas } },
  { name: "ground tile, plaza", job: { kind: "ground", tx: 0, ty: 0, slice: cut(0, 0), dress: null } },
  { name: "ground tile, in front of a building", job: { kind: "ground", tx: bx, ty: by, slice: cut(bx, by), dress: null } },
  { name: "ground tile, plaza, christmas", job: { kind: "ground", tx: 0, ty: 0, slice: cut(0, 0), dress: christmas } },
  { name: "low 1/4, 2048 by 1024", job: { kind: "low", slice: sliceOf(city, { x: -512, y: -256, w: 2048, h: 1024 }), dress: null, m: 0.25, rect: { x: -512, y: -256, w: 2048, h: 1024 } } },
  { name: "low 1/16, 8192 by 4096", job: { kind: "low", slice: sliceOf(city, { x: -2048, y: -1024, w: 8192, h: 4096 }), dress: null, m: 1 / 16, rect: { x: -2048, y: -1024, w: 8192, h: 4096 } } },
];

/** One Worker, spoken to directly (the page's own literal): each answer carries the painter's own time (`ms`). */
function openWorker() {
  const worker = new Worker("./js/app/paint-worker.js", { type: "module" });
  let seq = 0;
  const waiting = new Map();
  worker.addEventListener("message", (e) => { const w = waiting.get(e.data.id); if (w) { waiting.delete(e.data.id); w.resolve(e.data); } });
  worker.addEventListener("error", (e) => { for (const w of waiting.values()) w.reject(new Error("worker error: " + (e.message || "unknown"))); waiting.clear(); });
  const ask = (job) => new Promise((resolve, reject) => {
    const id = ++seq;
    waiting.set(id, { resolve, reject });
    worker.postMessage({ id, job });
  });
  return { ask, close: () => worker.terminate() };
}

const bytesOf = (r) => (r.pieces ? r.pieces.reduce((n, p) => n + p.buf.data.byteLength, 0) : r.data.byteLength);

async function measureJobs() {
  const w = openWorker();
  const rows = {};
  for (const { name, job } of JOBS) {
    say(`job: ${name}`);
    await w.ask(job); // warm-up: the modules and the first paint
    const inWorker = [];
    const roundTrip = [];
    let bytes = 0;
    for (let i = 0; i < REPS; i++) {
      const t = now();
      const answer = await w.ask(job);
      roundTrip.push(now() - t);
      if (answer.error) throw new Error(`${name}: ${answer.error}`);
      inWorker.push(answer.ms);
      bytes = bytesOf(answer.result);
    }
    rows[name] = { kind: job.kind, bytes, reps: REPS, worker_ms: stats(inWorker), round_trip_ms: stats(roundTrip) };
  }
  w.close();
  return rows;
}

/** The queue of 8.3: a fling that stops in a 9-building view with nothing painted ahead, through the service with 1 or 2 Workers. */
async function measureQueue(cores) {
  const svc = createPaintService({ worker: true, cores });
  const t0 = now();
  const done = {};
  const mark = (name) => (r) => { done[name] = round(now() - t0); return r; };
  const jobs = [];
  for (let i = 0; i < 9; i++) jobs.push(svc.paint({ kind: "facade", w: 1280, seed: i, floors: 3, lit: [1], m: 1, dress: null }, 1).then(mark("facades")));
  const tiles = [];
  for (let ty = 0; ty < 5; ty++) for (let tx = 0; tx < 6; tx++) tiles.push([tx, ty]);
  for (const [tx, ty] of tiles) jobs.push(svc.paint({ kind: "ground", tx, ty, slice: cut(tx, ty), dress: null }, 2).then(mark("ground")));
  for (let i = 0; i < 9; i++) jobs.push(svc.paint({ kind: "interior", dress: null, plan: planOf(6) }, 3).then(mark("interiors")));
  await Promise.all(jobs);
  const workers = svc.workers;
  const inline = svc.inline;
  svc.dispose();
  return { cores, workers_started_were: cores >= 4 ? 2 : 1, inline_at_end: inline, workers_at_end: workers, jobs: jobs.length, last_facade_ms: done.facades, last_ground_ms: done.ground, total_ms: done.interiors };
}

async function measureStrip() {
  const strip = new ImageData(512, 512);
  for (let i = 0; i < strip.data.length; i += 4) { strip.data[i] = i & 255; strip.data[i + 1] = (i >> 8) & 255; strip.data[i + 2] = 90; strip.data[i + 3] = 255; }
  const wide = new ImageData(3328, 464);
  for (let i = 0; i < wide.data.length; i += 4) { wide.data[i] = (i >> 2) & 255; wide.data[i + 1] = 120; wide.data[i + 2] = (i >> 10) & 255; wide.data[i + 3] = 255; }
  const canvas = document.createElement("canvas");
  canvas.width = 3328;
  canvas.height = 464;
  document.body.append(canvas);
  const ctx = canvas.getContext("2d");
  const N = 200;
  const BATCH = 50;
  const one = [];
  for (let i = 0; i < 20; i++) ctx.putImageData(strip, 0, 0); // warm-up
  for (let i = 0; i < N; i++) { const t = now(); ctx.putImageData(strip, (i % 6) * 512 % 2816, 0); one.push(now() - t); }
  const batches = [];
  for (let b = 0; b < 10; b++) { const t = now(); for (let i = 0; i < BATCH; i++) ctx.putImageData(strip, (i % 6) * 512 % 2816, 0); batches.push((now() - t) / BATCH); }
  // a strip of a 13-column interior (3328 by 464): the dirty rect names 512 by 464 of it, as the upload in strips does
  const dirty = [];
  for (let b = 0; b < 10; b++) { const t = now(); for (let i = 0; i < BATCH; i++) ctx.putImageData(wide, 0, 0, (i % 6) * 512, 0, 512, 464); dirty.push((now() - t) / BATCH); }
  // the upload forced out: after each strip a 1 by 1 read back makes the browser finish what it queued (the GPU part of the cost that `now()` cannot see at composite)
  const forced = [];
  for (let i = 0; i < 40; i++) { const t = now(); ctx.putImageData(strip, (i % 6) * 512 % 2816, 0); ctx.getImageData(0, 0, 1, 1); forced.push(now() - t); }
  const dirtyForced = [];
  for (let i = 0; i < 40; i++) { const t = now(); ctx.putImageData(wide, 0, 0, (i % 6) * 512, 0, 512, 464); ctx.getImageData(0, 0, 1, 1); dirtyForced.push(now() - t); }
  canvas.remove();
  return {
    strip_512x512_per_call_ms: stats(one),
    strip_512x512_batch_mean_ms: stats(batches),
    interior_strip_512x464_dirty_rect_batch_mean_ms: stats(dirty),
    strip_512x512_forced_by_readback_ms: stats(forced),
    interior_strip_512x464_dirty_rect_forced_by_readback_ms: stats(dirtyForced),
  };
}

/** The real light tile: `drawLightMap` (blocks/world-light.js, the function the world's light tiles use) over a 512 by 512 canvas, with 24 halos, 8 lit rectangles and 4 vignettes. */
async function measureLightTile() {
  const items = {
    w: 512, h: 512, fill: [38, 42, 70],
    rects: Array.from({ length: 8 }, (_, i) => ({ x: (i * 53) % 400, y: (i * 71) % 400, w: 96, h: 64, rgb: [255, 236, 196] })),
    vignettes: Array.from({ length: 4 }, (_, i) => ({ x: (i % 2) * 256, y: Math.floor(i / 2) * 256, w: 256, h: 256, alpha: 0.6 })),
    halos: Array.from({ length: 24 }, (_, i) => ({ rgb: i % 3 ? [255, 214, 150] : [255, 236, 196], size: 64, alpha: 0.8, cx: (i * 97) % 512, cy: (i * 61) % 512, w: 96 + (i % 4) * 32, h: 96 + (i % 4) * 32 })),
  };
  const tile = document.createElement("canvas");
  tile.width = tile.height = 512;
  const ctx = tile.getContext("2d");
  const paint = () => drawLightMap(ctx, items, 1);
  for (let i = 0; i < 10; i++) paint();
  const one = [];
  for (let i = 0; i < 60; i++) { const t = now(); paint(); one.push(now() - t); }
  const batch = [];
  for (let b = 0; b < 10; b++) { const t = now(); for (let i = 0; i < 10; i++) paint(); batch.push((now() - t) / 10); }
  const forced = [];
  for (let i = 0; i < 40; i++) { const t = now(); paint(); ctx.getImageData(0, 0, 1, 1); forced.push(now() - t); }
  return { real: "drawLightMap, 24 halos + 8 rects + 4 vignettes on a 512x512 canvas", per_call_ms: stats(one), batch_mean_ms: stats(batch), forced_by_readback_ms: stats(forced) };
}

async function run() {
  const started = new Date().toISOString();
  const result = { format: 1, ok: true, started, reps: REPS, errors: [] };
  result.env = {
    user_agent: navigator.userAgent,
    hardware_concurrency: navigator.hardwareConcurrency || null,
    device_pixel_ratio: window.devicePixelRatio,
    clock_step_ms: clockStep(),
    page: location.href,
  };
  const step = async (name, fn) => {
    try {
      result[name] = await fn();
    } catch (e) {
      result.ok = false;
      result.errors.push(`${name}: ${e && e.message ? e.message : e}`);
    }
  };
  await step("jobs", measureJobs);
  await step("queue", async () => ({ one_worker: await measureQueue(2), two_workers: await measureQueue(4) }));
  await step("strip", measureStrip);
  await step("light_tile", measureLightTile);
  result.finished = new Date().toISOString();
  const strip = result.strip;
  const light = result.light_tile;
  // the stop rule reads every statistic that can run over: the means of the batches and the p95 (and the max of the batch) of the calls forced out by a readback
  result.verdict = strip
    ? {
        strip_512_batch_mean_ms: strip.strip_512x512_batch_mean_ms.mean,
        strip_512_forced_p95_ms: strip.strip_512x512_forced_by_readback_ms.p95,
        dirty_rect_strip_batch_mean_ms: strip.interior_strip_512x464_dirty_rect_batch_mean_ms.mean,
        dirty_rect_strip_forced_p95_ms: strip.interior_strip_512x464_dirty_rect_forced_by_readback_ms.p95,
        light_tile_batch_mean_ms: light ? light.batch_mean_ms.mean : null,
        light_tile_forced_p95_ms: light ? light.forced_by_readback_ms.p95 : null,
        strip_over_4_ms: [strip.strip_512x512_batch_mean_ms.mean, strip.strip_512x512_forced_by_readback_ms.p95, strip.interior_strip_512x464_dirty_rect_batch_mean_ms.mean, strip.interior_strip_512x464_dirty_rect_forced_by_readback_ms.p95].some((v) => v > 4),
      }
    : { strip_over_4_ms: null };
  return result;
}

async function main() {
  let result;
  try {
    result = await run();
  } catch (e) {
    result = { format: 1, ok: false, errors: [String(e && e.stack ? e.stack : e)] };
  }
  const text = JSON.stringify(result, null, 2);
  out.textContent = text;
  say("posting the result");
  try {
    const r = await fetch("/measure-result", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(result) });
    say(`result posted (${r.status})`);
  } catch (e) {
    say(`the result could not be posted: ${e}`);
  }
  document.title = result.ok ? "measure done" : "measure failed";
}

if (params.get("manual")) {
  const b = document.createElement("button");
  b.textContent = "run";
  b.addEventListener("click", () => { b.disabled = true; void main(); });
  document.body.insertBefore(b, out);
  say("press run");
} else {
  void main();
}
