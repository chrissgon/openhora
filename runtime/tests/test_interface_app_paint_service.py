"""Tests of the paint service and its Worker (CITY-WORLD, CW2b): `interface/js/app/paint-service.js`, `paint-worker.js` and the world's painter in
`city-art.js` (`worldPainter`). No browser: the service runs under Node with a stub Worker that runs the real job table and moves its answers with
`structuredClone(..., { transfer })`, so a transferred buffer really ends up with `byteLength` 0 on the sender's side. The browser measure is
`scripts/paint_measure/`.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_paint_service.py
"""
from __future__ import annotations

import re

import pytest
import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node
from test_interface_files import strip_js

APP = st.REPO / "interface" / "js" / "app"
JS = st.REPO / "interface" / "js"

HEAD = r"""
import { createPaintService, SILENCE_MS } from "@JS@/app/paint-service.js";
import { handle, runJob, KINDS } from "@JS@/app/paint-worker.js";
import { createPictureCache, sliceOf, worldPainter } from "@JS@/app/city-art.js";
import { cityPlan } from "@JS@/office/city/plan.js";
import { planBuilding } from "@JS@/office/building/plan.js";
import { paintBuildingFacade } from "@JS@/office/art/city/facade.js";
import { paintGroundTile } from "@JS@/office/art/city/ground.js";

// a stub Worker that runs the real job table: the message and the answer are cloned as a browser clones them, the answer with its buffers transferred
const made = [];
class StubWorker {
  constructor(o = {}) { this.o = o; this.listeners = {}; this.terminated = false; this.taken = []; this.sent = []; made.push(this); }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  emit(type, data) { for (const fn of this.listeners[type] || []) fn({ data }); }
  terminate() { this.terminated = true; }
  postMessage(message) {
    const m = structuredClone(message);
    this.taken.push(m.job.kind);
    if (this.o.silent) return;
    queueMicrotask(() => {
      if (this.terminated) return;
      handle(m, (answer, transfer) => {
        this.sent.push(answer);
        this.emit("message", structuredClone(answer, { transfer: transfer || [] }));
      });
      if (this.o.errorAfter !== undefined && this.taken.length >= this.o.errorAfter) this.emit("error", {});
    });
  }
}
const stubs = (o) => ({ worker: true, spawn: () => new StubWorker(o) });
const tick = () => new Promise((r) => setTimeout(r, 0));
const plan = planBuilding([{ key: "design", desks: 1 }, { key: "engineering", desks: 2 }]);
const city = cityPlan([{ id: "alpha", cols: 3 }, { id: "bravo", cols: 5 }]);
const small = (seed = 3) => ({ kind: "facade", w: 768, seed, floors: 1, lit: [], m: 1 / 16, dress: null });
"""


@needs_node
def test_the_inline_service_runs_jobs_in_priority_order_and_drops_a_cancelled_one(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const svc = createPaintService({ worker: false });
const order = [];
const a = svc.paint(small(1), 5).then((r) => { order.push("a"); return r; });
const b = svc.paint(small(2), 1).then((r) => { order.push("b"); return r; });
const c = svc.paint(small(3), 3);
const d = svc.paint(small(4), 3).then((r) => { order.push("d"); return r; });
const e = svc.paint(small(5), 3).then((r) => { order.push("e"); return r; });
const cancelled = svc.cancel(c.id);
const ras = await Promise.all([a, b, d, e]);
const rc = await c;
const again = svc.cancel(c.id);
const pic = ras[0];
console.log(JSON.stringify({ order, cancelled, again, rc, size: [pic.w, pic.h], bytes: pic.data.byteLength, inline: svc.inline, workers: svc.workers, pending: svc.pending }));
""")
    assert out["order"] == ["b", "e", "d", "a"], "the lower priority number first, the same priority newest first (Z4: the latest destination is asked after the ones it left behind)"
    assert out["cancelled"] is True and out["rc"] is None and out["again"] is False, "a cancelled job never starts and resolves with null"
    assert out["size"] == [48, 29] and out["bytes"] == 48 * 29 * 4
    assert out["inline"] is True and out["workers"] == 0 and out["pending"] == 0


@needs_node
def test_buffers_are_transferred_and_two_identical_jobs_both_come_back_whole(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const svc = createPaintService({ ...stubs(), cores: 2 });
const r1 = await svc.paint({ kind: "interior", dress: null, plan }, 0);
const w = made[0];
const sent = w.sent[0].result;
const r2 = await svc.paint({ kind: "interior", dress: null, plan }, 0);
// every kind twice in a row: none comes back empty, so the Worker holds nothing it transferred
const twice = {};
const jobs = {
  interior: { kind: "interior", dress: "christmas", plan },
  occluders: { kind: "occluders", dress: "christmas", plan },
  facade: { kind: "facade", w: 768, seed: 5, floors: 2, lit: [1], m: 0.5, dress: "christmas" },
  ground: { kind: "ground", tx: 0, ty: 0, slice: sliceOf(city, { x: 0, y: 0, w: 512, h: 512 }), dress: null },
  low: { kind: "low", slice: sliceOf(city, { x: 0, y: 0, w: 1024, h: 512 }), dress: null, m: 0.25, rect: { x: 0, y: 0, w: 1024, h: 512 } },
};
for (const k of KINDS) {
  const a = await svc.paint(jobs[k]), b = await svc.paint(jobs[k]);
  const bytes = (r) => r.pieces ? r.pieces.reduce((n, p) => n + p.buf.data.byteLength, 0) : r.data.byteLength;
  twice[k] = [bytes(a), bytes(b)];
}
console.log(JSON.stringify({ sentAfter: sent.data.buffer.byteLength, first: r1.data.byteLength, second: r2.data.byteLength, size: [r1.w, r1.h, plan.w, plan.h], twice, workers: svc.workers, one: made.length }));
""")
    assert out["sentAfter"] == 0, "the Worker's own copy is detached after posting: the buffer was transferred, not copied"
    assert out["first"] > 0 and out["second"] > 0, "two identical interior jobs in a row both return pixels (the Worker keeps no cache)"
    assert out["size"][:2] == out["size"][2:], "the interior is the plan's own size"
    assert all(a > 0 and b > 0 for a, b in out["twice"].values()), out["twice"]
    assert out["workers"] == 1 and out["one"] == 1


@needs_node
def test_a_worker_that_fails_moves_every_job_inline_for_the_page_s_life(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const warns = [];
const svc = createPaintService({ ...stubs({ errorAfter: 1 }), cores: 2, warn: (m) => warns.push(m) });
const first = svc.paint(small(1), 0);
const second = svc.paint(small(2), 0);
const r1 = await first;                 // the Worker answers it, then fires `error`
await tick();
const w = made[0];
const afterError = { terminated: w.terminated, inline: svc.inline, workers: svc.workers, pending: svc.pending, warns: warns.length };
let ran = [];
let settled = false;
second.then(() => { settled = true; });
await tick();
const notBeforeTick = settled;           // inline work is paced by the page's frame, not run on its own
ran.push(svc.tick());
await tick();
await tick();
ran.push(svc.tick());
const r2 = await second;
const third = svc.paint(small(3), 0);   // the next job resolves inline too
await tick();
const third0 = svc.tick(), third1 = svc.tick();
const r3 = await third;
console.log(JSON.stringify({ afterError, notBeforeTick, ran, r1: r1.data.byteLength > 0, r2: r2.data.byteLength > 0, r3: r3.data.byteLength > 0, third: [third0, third1], warns, workersEver: made.length, taken: w.taken.length }));
""")
    assert out["afterError"] == {"terminated": True, "inline": True, "workers": 0, "pending": 1, "warns": 1}, out["afterError"]
    assert out["notBeforeTick"] is False, "after a failure one job runs per frame, never on its own"
    assert out["r1"] and out["r2"] and out["r3"], "the pending job is re-run inline, and the next one resolves inline"
    assert out["ran"][0] is True or out["ran"][1] is True
    assert out["warns"] == ["painting moved to the page"], "one warning, once"
    assert out["workersEver"] == 1 and out["taken"] == 2, "no Worker is started again"


@needs_node
def test_ten_seconds_of_silence_is_a_failure(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
let t = 0;
const warns = [];
const svc = createPaintService({ ...stubs({ silent: true }), cores: 1, now: () => t, warn: (m) => warns.push(m) });
const p = svc.paint(small(1), 0);
await tick();
for (t = 0; t < SILENCE_MS; t += 500) svc.tick();    // frames every 500 ms: no gap
const before = { workers: svc.workers, warns: warns.length };
t = SILENCE_MS; svc.tick();
const after = { workers: svc.workers, warns: warns.length, terminated: made[0].terminated };
await tick();
let n = 0;
for (let i = 0; i < 5 && n < 1; i++) { if (svc.tick()) n++; await tick(); }
const r = await p;
console.log(JSON.stringify({ before, after, ms: SILENCE_MS, ran: n, ok: r.data.byteLength > 0 }));
""")
    assert out["ms"] == 10000
    assert out["before"] == {"workers": 1, "warns": 0}
    assert out["after"] == {"workers": 0, "warns": 1, "terminated": True}
    assert out["ran"] == 1 and out["ok"], "the job nobody answered is re-run inline"


@needs_node
def test_with_four_cores_two_workers_take_jobs_with_two_one_does_and_either_failing_moves_both(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const four = createPaintService({ ...stubs(), cores: 4 });
const ps = [1, 2, 3, 4].map((i) => four.paint(small(i), i));
const two4 = made.length;
await Promise.all(ps);
const spread = made.map((w) => w.taken.length);
made.length = 0;
const two = createPaintService({ ...stubs(), cores: 2 });
await Promise.all([1, 2, 3].map((i) => two.paint(small(i), i)));
const one = { workers: two.workers, made: made.length, taken: made[0].taken.length };
made.length = 0;
const warns = [];
const pair = createPaintService({ ...stubs(), cores: 8, warn: (m) => warns.push(m) });
const first = pair.paint(small(1));
await first;
const before = pair.workers;
made[1].emit("error", {});      // the Worker that is idle fails: the other ends with it
const after = { workers: pair.workers, inline: pair.inline, terminated: made.map((w) => w.terminated), warns: warns.length };
const none = createPaintService({ worker: true, cores: 8, spawn: null });
const noWorker = { workers: none.workers, inline: none.inline };
const pn = none.paint(small(1));
await tick();
const ran = none.tick();
const r = await pn;
// a spawn that throws: one warning, inline and paced (m1)
const w2 = [];
const bad = createPaintService({ worker: true, cores: 8, spawn: () => { throw new Error("no"); }, warn: (m) => w2.push(m) });
const pb = bad.paint(small(1));
await tick();
const notYet = bad.pending;
bad.tick();
const rb = await pb;
console.log(JSON.stringify({ two4, spread, one, before, after, noWorker, ran, ok: r.data.byteLength > 0, bad: { warns: w2, inline: bad.inline, notYet, ok: rb.data.byteLength > 0 } }));
""")
    assert out["two4"] == 2 and all(n > 0 for n in out["spread"]) and sum(out["spread"]) == 4, "two Workers share the jobs"
    assert out["one"] == {"workers": 1, "made": 1, "taken": 3}
    assert out["before"] == 2 and out["after"] == {"workers": 0, "inline": True, "terminated": [True, True], "warns": 1}
    assert out["noWorker"] == {"workers": 0, "inline": True} and out["ok"] and out["ran"] is True, "a page with no Worker is inline and paced by its frames"
    assert out["bad"] == {"warns": ["painting moved to the page"], "inline": True, "notYet": 1, "ok": True}, "a Worker that cannot start is a failure: one warning, then paced inline"


@needs_node
def test_a_cancelled_job_a_worker_took_has_its_answer_dropped_and_dispose_ends_everything(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const svc = createPaintService({ ...stubs({ silent: true }), cores: 1 });
const a = svc.paint(small(1)), b = svc.paint(small(2));
svc.cancel(a.id);
const ra = await a;
svc.dispose();
const rb = await b;
const late = await svc.paint(small(3));
console.log(JSON.stringify({ ra, rb, late, terminated: made[0].terminated, pending: svc.pending }));
""")
    assert out == {"ra": None, "rb": None, "late": None, "terminated": True, "pending": 0}


@needs_node
def test_the_painter_gives_jobs_that_paint_what_the_painters_paint(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const svc = createPaintService({ worker: false });
const wp = worldPainter(svc);
const same = (a, b) => a.w === b.w && a.h === b.h && Buffer.compare(Buffer.from(a.data), Buffer.from(b.data)) === 0;
const win = { x: 0, y: 0, w: 512, h: 512 };
const cut = sliceOf(city, win);
const tile = await wp.ground({ plan: city, dress: null, tx: 0, ty: 0 });
const direct = paintGroundTile({ tx: 0, ty: 0, slice: city, dress: null });
const far = await wp.ground({ plan: city, dress: null, tx: 9, ty: 9 });
const facade = await wp.facade({ w: 768, seed: 5, floors: 2, lit: [0, 2], m: 0.5, dress: "christmas" });
const facadeDirect = paintBuildingFacade({ w: 768, seed: 5, floors: 2, lit: [0, 2], m: 0.5, dress: "christmas" });
const low = await wp.low({ plan: city, dress: null, m: 0.25, tx: 0, ty: 0 });
const occ = await wp.occluders(null, plan);
const k0 = wp.keys.tile(city, null, 0, 0), k1 = wp.keys.tile(city, null, 0, 0), k2 = wp.keys.tile(city, "christmas", 0, 0), k3 = wp.keys.tile(city, null, 1, 0, 0.5);
// a plan with another project far from tile (0, 0) leaves its key alone; a change under the tile changes it
const wider = cityPlan([{ id: "alpha", cols: 3 }, { id: "bravo", cols: 5 }, { id: "charlie", cols: 3 }, { id: "delta", cols: 8 }, { id: "echo", cols: 3 }]);
const solo = cityPlan([]);
const bf = city.buildings[0], btx = Math.floor(bf.x / 512), bty = Math.floor(bf.y / 512);
const kw = wp.keys.tile(solo, null, btx, bty), kb = wp.keys.tile(city, null, btx, bty), k00 = wp.keys.tile(solo, null, 0, 0);
const f0 = wp.keys.tile(city, null, 40, 40), fw = wp.keys.tile(wider, null, 40, 40);
const cache = createPictureCache({ free: (v) => { v.freed = true; } });
const items = [1, 2, 3, 4, 5, 6].map((i) => ({ i }));
items.forEach((v, i) => cache.set("k" + i, v));
const evicted = cache.keep(new Set(["k4", "k5"]), 1);
const left = cache.keys();
console.log(JSON.stringify({
  sliceSmaller: cut.blocks.length < city.blocks.length || city.blocks.length === 1, keySame: cut.key === city.key,
  tileSame: same(tile, direct), tileSize: [tile.w, tile.h], farSize: [far.w, far.h],
  facadeSame: same(facade, facadeDirect), lowSize: [low.w, low.h],
  pieces: occ.pieces.length, pieceKeys: Object.keys(occ.pieces[0]).sort(), pieceBuf: occ.pieces[0].buf.w > 0,
  keys: [k0 === k1, k0 !== k2, k0 !== k3, kb !== kw, f0 === fw, k0.split("|").length], evicted, left, freed: items.map((v) => Boolean(v.freed)),
  ids: [wp.keys.facade({ dress: "x", id: "a", seed: 9, entranceX: 300, lit: [2, 1], w: 768, floors: 2, m: 0.5 }), wp.keys.interior(null, { key: "k" })],
  // CL3 (MJ-G): the footprint's world origin is in the key of a facade that has a back yard (A2: 1 to 3 floors), and in no other
  at: [wp.keys.facade({ id: "a", w: 768, floors: 2, x: 64, y: 32 }), wp.keys.facade({ id: "a", w: 768, floors: 2, x: 64, y: 656 }), wp.keys.facade({ id: "a", w: 768, floors: 4, x: 64, y: 32 }), wp.keys.facade({ id: "a", w: 768, floors: 4, x: 64, y: 656 })],
}));
""")
    assert out["tileSame"], "a ground job given the slice of the city paints the tile the whole plan paints"
    assert out["tileSize"] == [512, 512] and out["farSize"] == [512, 512]
    assert out["facadeSame"] and out["lowSize"] == [512, 512]
    assert out["pieces"] > 0 and out["pieceBuf"] and {"id", "ay", "x", "y", "buf"} <= set(out["pieceKeys"])
    assert out["keys"][:5] == [True] * 5, "the key follows the dress, the tile and the mip, changes with what is under the tile and ignores what is not"
    assert out["keys"][5] == 4
    assert out["evicted"] == 3 and out["left"] == ["k3", "k4", "k5"] and out["freed"] == [True, True, True, False, False, False], "the oldest not in view go first, and are freed"
    assert out["ids"] == ["x|a|9|300|1,2|768|2|0.5|0,0", "plain|k"]
    assert out["at"][0] != out["at"][1], "a building a replan moves is painted again: its yard's lawn is painted at its world origin"
    assert out["at"][2] == out["at"][3], "a facade with no yard (four floors) does not depend on where it stands"


def imports_of(path):
    """The files a module of the page imports by a relative path, resolved."""
    text = path.read_text(encoding="utf-8")
    out = []
    for m in re.finditer(r'^\s*(?:import|export)\b[^;]*?\bfrom\s*["\'](\.[^"\']+)["\']|^\s*import\s*["\'](\.[^"\']+)["\']', text, re.M):
        out.append((path.parent / (m.group(1) or m.group(2))).resolve())
    return out


def graph(start):
    seen, todo = {}, [start.resolve()]
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen[p] = imports_of(p)
        todo.extend(seen[p])
    return seen


def test_the_workers_import_graph_holds_no_page_object_and_no_office_module_imports_the_app():
    files = graph(APP / "paint-worker.js")
    assert len(files) > 20, "the graph is walked (the painters and the art)"
    page = re.compile(r"\b(document|HTMLElement|HTMLCanvasElement|CanvasRenderingContext2D|localStorage|sessionStorage|navigator|requestAnimationFrame|OffscreenCanvas)\b|\bwindow\.|\bglobalThis\.window\b|\blocation\.|\bnew\s+Image\b")
    for path in files:
        text = strip_js(path.read_text(encoding="utf-8"))
        text = re.sub(r"'(?:[^'\\\n]|\\.)*'|\"(?:[^\"\\\n]|\\.)*\"|`(?:[^`\\]|\\.)*`", "''", text)
        assert not page.search(text), f"{path.relative_to(JS)} (in the Worker's import graph) names a page object: {page.search(text).group(0)}"
        assert str(path).startswith(str(JS)), f"{path} is outside interface/js"
    for path in sorted((JS / "office").rglob("*.js")):
        assert "/app/" not in "".join(f"/{p.relative_to(JS)}" for p in imports_of(path) if p.is_relative_to(JS)).replace("/office/", "/"), f"{path.relative_to(JS)} imports app/"
    names = {p.relative_to(JS).as_posix() for p in files}
    assert "app/dress.js" in names and "office/art/city/ground.js" in names and "office/building/paint.js" in names
    assert not any(n.startswith(("screens/", "blocks/")) for n in names), "the Worker reaches no screen and no block"


def test_the_service_names_the_worker_by_its_one_literal_and_keeps_no_timer_and_no_cache():
    service = strip_js((APP / "paint-service.js").read_text(encoding="utf-8"))
    assert 'new Worker("./js/app/paint-worker.js", { type: "module" })' in (APP / "paint-service.js").read_text(encoding="utf-8")
    assert not re.search(r"\bset(?:Timeout|Interval)\b|\bdocument\b|\bwindow\b", service), "the page's loop is the clock: the service has no timer and no page object"
    worker = strip_js((APP / "paint-worker.js").read_text(encoding="utf-8"))
    assert not re.search(r"\bnew\s+(?:Map|WeakMap|Set)\b(?!\s*\(\s*\))|\bnew\s+Map\b|\bWeakMap\b", worker.replace("new Set()", "")), "the Worker keeps no cache (R2-M2)"
    # CL2a amends R2-M2: the Worker keeps no picture buffers; compose.js holds one bounded memo of plain data (a block's items, never a picture)
    compose = strip_js((JS / "office" / "city" / "compose.js").read_text(encoding="utf-8"))
    assert not re.search(r"\b(?:ImageData|PixelBuf|ArrayBuffer|Uint8(?:Clamped)?Array|OffscreenCanvas)\b", compose), "compose.js retains no picture buffer"
    assert "MEMO_BYTES = 2 * 1024 * 1024" in compose, "the block memo is bounded (2 MB)"
    art = strip_js((APP / "city-art.js").read_text(encoding="utf-8"))
    assert not re.search(r"\bdocument\b|\bwindow\b|createElement", art), "city-art.js holds no document: the screen makes the canvases"


@needs_node
def test_cancelling_a_job_a_worker_took_keeps_the_worker_busy_until_it_answers_and_never_trips_the_silence(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
// a serial Worker that takes 400 ms of the fake clock for each job, and counts what it holds
let t = 0;
const inbox = [];
let maxHeld = 0, done = 0;
class Serial extends StubWorker {
  postMessage(message) {
    const m = structuredClone(message);
    inbox.push(m);
    maxHeld = Math.max(maxHeld, inbox.length);
    this.drainSoon();
  }
  drainSoon() {
    if (this.busy) return;
    this.busy = true;
    const next = () => {
      const m = inbox[0];
      if (!m) { this.busy = false; return; }
      this.finishAt = t + 400;
      this.pendingMsg = m;
    };
    next();
  }
  // the fake clock reaches the job's end: answer it
  advance() {
    if (this.pendingMsg && t >= this.finishAt) {
      const m = this.pendingMsg;
      this.pendingMsg = null;
      inbox.shift();
      done++;
      handle(m, (answer, transfer) => this.emit("message", structuredClone(answer, { transfer: transfer || [] })));
      this.busy = false;
      this.drainSoon();
    }
  }
}
const warns = [];
const svc = createPaintService({ worker: true, cores: 2, now: () => t, spawn: () => new Serial(), warn: (m) => warns.push(m) });
let last = null, taken = svc.paint(small(0), 0);
for (let frame = 0; frame < 125; frame++) {          // 2 s of frames at 16 ms, each cancels the taken job and asks for a new one
  t += 16;
  made[0].advance();
  svc.cancel(taken.id);
  taken = svc.paint(small(frame + 1), 0);
  svc.tick();
}
last = taken;
for (let frame = 0; frame < 1000 && svc.busy; frame++) { t += 16; made[0].advance(); svc.tick(); await tick(); }
const r = await last;
console.log(JSON.stringify({ maxHeld, warns, inline: svc.inline, workers: svc.workers, lastOk: r !== null && r.data.byteLength > 0, busy: svc.busy }));
""")
    assert out["maxHeld"] == 1, "a Worker never holds more than one job, however many are cancelled"
    assert out["warns"] == [] and out["inline"] is False and out["workers"] == 1
    assert out["lastOk"] and out["busy"] is False


@needs_node
def test_the_silence_counts_only_while_frames_run(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
let t = 0;
const warns = [];
const svc = createPaintService({ ...stubs({ silent: true }), cores: 1, now: () => t, warn: (m) => warns.push(m) });
const p = svc.paint(small(1));
svc.tick();
t += 16; svc.tick();
t += 60000;                    // the page is frozen: no frame, and the Worker is frozen with it
svc.tick();                    // the first frame after the thaw
const afterThaw = { warns: warns.length, workers: svc.workers, busy: svc.busy };
let ticks = 0;
for (let i = 0; i < 300; i++) { t += 16; svc.tick(); ticks++; }          // 4.8 s of frames: still within 10 s
const within = { warns: warns.length, workers: svc.workers };
for (let i = 0; i < 400; i++) { t += 16; svc.tick(); }                   // past 10 s of frames: now a failure
const past = { warns: warns.length, workers: svc.workers };
// a Worker that was idle a long time: the silence starts with the job, not with the old frames
let u = 0;
const idle = createPaintService({ ...stubs({ silent: true }), cores: 1, now: () => u, warn: () => {} });
idle.tick(); u += 16; idle.tick(); u += 3600000;
idle.paint(small(2)); u += 16; idle.tick(); u += 5000; idle.tick();
console.log(JSON.stringify({ afterThaw, within, past, idleWorkers: idle.workers }));
""")
    assert out["afterThaw"] == {"warns": 0, "workers": 1, "busy": True}, "a page that was frozen for a minute does not fail its Worker on the first frame"
    assert out["within"] == {"warns": 0, "workers": 1}
    assert out["past"] == {"warns": 1, "workers": 0}, "10 s of frames with no answer is a failure"
    assert out["idleWorkers"] == 1


@needs_node
def test_a_job_that_cannot_be_cloned_fails_alone_and_a_failed_import_rejects_every_pending_job(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
class Strict extends StubWorker {
  postMessage(message) { structuredClone(message); super.postMessage(message); }
}
const svc = createPaintService({ worker: true, cores: 2, spawn: () => new Strict() });
const bad = svc.paint({ kind: "facade", w: 768, seed: 1, floors: 1, lit: [], m: 1 / 16, dress: () => 1 });
const good = svc.paint(small(2));
let badError = null;
try { await bad; } catch (e) { badError = e.name; }
const g = await good;
console.log(JSON.stringify({ badError, goodOk: g.data.byteLength > 0, workers: svc.workers, inline: svc.inline }));
""")
    assert out["badError"] == "DataCloneError" and out["goodOk"] and out["workers"] == 1 and out["inline"] is False, "one job that cannot be sent never moves the page inline"


# The tile keys and the slices against the full plan, over the city of six projects, split so that each part stays well under run_node's limit on a loaded machine.
CITY_TILES = r"""
const svc = createPaintService({ worker: false });
const wp = worldPainter(svc);
const six = cityPlan(Array.from({ length: 6 }, (_, i) => ({ id: "p" + i, cols: 3 })));
const same = (a, b) => a.w === b.w && a.h === b.h && Buffer.compare(Buffer.from(a.data), Buffer.from(b.data)) === 0;
"""


@needs_node
@pytest.mark.parametrize("m", [0.5, 0.25, 0.0625])
def test_the_tile_keys_read_the_window_of_their_mip(tmp_path, m):
    out = run_node(tmp_path, HEAD + CITY_TILES + r"""
import { chunksOf } from "@JS@/office/world-lod.js";
const m = @M@;
const seven = cityPlan(Array.from({ length: 7 }, (_, i) => ({ id: "p" + i, cols: 3 })));
const view = { x0: six.extent.x, y0: six.extent.y, x1: six.extent.x + six.extent.w, y1: six.extent.y + six.extent.h };
const tiles = chunksOf(view, m, 1, 1).tiles.slice(0, 400);
let changedInside = 0, stale = 0, equalKeys = 0, n = 0;
const paintOf = async (plan, c) => (m === 0.5 ? await wp.ground({ plan, tx: c.tx, ty: c.ty, m }) : await wp.low({ plan, tx: c.tx, ty: c.ty, m }));
for (const c of tiles.filter((_, i) => i % Math.max(1, Math.floor(tiles.length / 30)) === 0)) {
  const a = wp.keys.tile(six, null, c.tx, c.ty, m), b = wp.keys.tile(seven, null, c.tx, c.ty, m);
  n++;
  if (a !== b) { changedInside++; continue; }
  equalKeys++;
  // a tile whose key did not change must paint the same pixels: the key reads the window the job paints
  if (!same(await paintOf(six, c), await paintOf(seven, c))) stale++;
}
console.log(JSON.stringify({ n, changedInside, equalKeys, stale }));
""".replace("@M@", str(m)))
    assert out["n"] > 4 and out["changedInside"] > 0 and out["equalKeys"] > 0, (m, out)
    assert out["stale"] == 0, f"a tile that keeps its key paints the same pixels, at m={m}: {out}"


SLICE_PARTS = 4


@needs_node
@pytest.mark.parametrize("part", range(SLICE_PARTS))
def test_the_slice_paints_what_the_full_plan_paints_at_every_tile_of_the_city(tmp_path, part):
    out = run_node(tmp_path, HEAD + CITY_TILES + r"""
// every tile of the city at 1:1, the edges and a tile off the plan; each part takes every @PARTS@th column, so the parts together take each column once
const ex = six.extent;
const x0 = Math.floor(ex.x / 512) - 1, x1 = Math.floor((ex.x + ex.w) / 512) + 1;
const y0 = Math.floor(ex.y / 512) - 1, y1 = Math.floor((ex.y + ex.h) / 512) + 1;
let tilesChecked = 0, tilesBad = 0;
for (let ty = y0; ty <= y1; ty++) {
  for (let tx = x0 + @PART@; tx <= x1; tx += @PARTS@) {
    const a = await wp.ground({ plan: six, tx, ty });
    const b = paintGroundTile({ tx, ty, slice: six, dress: null });
    tilesChecked++;
    if (!same(a, b)) tilesBad++;
  }
}
console.log(JSON.stringify({ tilesChecked, tilesBad, columns: x1 - x0 + 1, rows: y1 - y0 + 1 }));
""".replace("@PARTS@", str(SLICE_PARTS)).replace("@PART@", str(part)))
    assert out["tilesChecked"] == len(range(part, out["columns"], SLICE_PARTS)) * out["rows"] > 30, out
    assert out["tilesBad"] == 0, "every tile of the city and its edges is the full plan's tile"


@needs_node
def test_the_low_tiles_of_a_slice_are_the_full_plans(tmp_path):
    out = run_node(tmp_path, HEAD + CITY_TILES + r"""
const { paintCityLow } = await import("@JS@/office/art/city/ground.js");
let lowBad = 0, lowN = 0;
for (const [tx, ty] of [[-1, -1], [0, 0], [1, 0], [0, 1], [-2, 0]]) {
  const a = await wp.low({ plan: six, tx, ty, m: 0.25 });
  const b = paintCityLow(six, null, 0.25, { x: tx * 2048, y: ty * 2048, w: 2048, h: 2048 });
  lowN++;
  if (!same(a, b)) lowBad++;
}
console.log(JSON.stringify({ lowN, lowBad }));
""")
    assert out["lowN"] == 5 and out["lowBad"] == 0


@needs_node
def test_the_half_ground_tile_is_halved_a_lower_one_is_refused_and_the_fallbacks_are_colours(tmp_path):
    out = run_node(tmp_path, HEAD + CITY_TILES + r"""
// the 1/2 ground tile is the halved 1:1 tiles
import { halve } from "@JS@/office/art/city/mip.js";
const h = await wp.ground({ plan: six, tx: 0, ty: 0, m: 0.5 });
const q = halve(paintGroundTile({ tx: 1, ty: 1, slice: six, dress: null }));
const half = [h.w, h.h, Array.from(h.data.slice(((256) * 512 + 256) * 4, ((256) * 512 + 256) * 4 + 4)).join() === Array.from(q.data.slice(0, 4)).join()];
let tooLow = null;
try { wp.ground({ plan: six, tx: 0, ty: 0, m: 0.25 }); } catch (e) { tooLow = e.message.length > 0; }
console.log(JSON.stringify({ half, tooLow, fall: [typeof wp.fallbacks.lawn(null), /^#|^rgb/.test(wp.fallbacks.lawn(null)), /^#/.test(wp.fallbacks.wall(7))] }));
""")
    assert out["half"] == [512, 512, True], "the 1/2 ground tile is its four 1:1 tiles halved"
    assert out["tooLow"] is True
    assert out["fall"] == ["string", True, True], "the flat colours of an unpainted lawn and wall"


@needs_node
def test_the_worker_interior_is_the_cached_interior_and_the_keys_agree_with_cw3(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
import { paintPlan, occludersOf } from "@JS@/app/dress.js";
const svc = createPaintService({ worker: false });
const wp = worldPainter(svc);
const viaJob = await svc.paint({ kind: "interior", dress: "christmas", plan });
const cached = paintPlan.interior("christmas", plan);
const same = viaJob.w === cached.w && viaJob.h === cached.h && Buffer.compare(Buffer.from(viaJob.data), Buffer.from(cached.data)) === 0;
const occ = await svc.paint({ kind: "occluders", dress: "christmas", plan });
const list = occludersOf("christmas", plan);
console.log(JSON.stringify({ same, pieces: [occ.pieces.length, list.length], ids: occ.pieces.map((p) => p.id).join() === list.map((p) => p.id).join(), key: wp.keys.interior("christmas", plan) === `christmas|${plan.key}`, busy: svc.busy }));
""")
    assert out["same"], "the Worker's interior bytes are the cached interior's"
    assert out["pieces"][0] == out["pieces"][1] and out["ids"]
    assert out["key"] and out["busy"] is False


@needs_node
def test_a_tile_key_moves_with_a_block_of_its_slice_and_with_nothing_outside_it_and_no_job_carries_decor(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const svc = createPaintService({ worker: false });
const wp = worldPainter(svc);
const mk = (floorsOfFirst) => cityPlan([{ id: "a", cols: 3, floors: floorsOfFirst }, { id: "b", cols: 4 }, { id: "c", cols: 5 }, { id: "d", cols: 3 }, { id: "e", cols: 8 }, { id: "f", cols: 3 }]);
const one = mk(1), two = mk(2);
const fa = one.buildings[0], fz = one.buildings[5];
const at = (f) => [Math.floor(f.x / 512), Math.floor(f.y / 512)];
const [ax, ay] = at(fa), [zx, zy] = at(fz);
const jobs = [];
const spy = { paint: (job, p) => { jobs.push(job); return svc.paint(job, p); }, cancel: (id) => svc.cancel(id) };
const sp = worldPainter(spy);
await sp.ground({ plan: one, tx: ax, ty: ay });
await sp.low({ plan: one, tx: 0, ty: 0, m: 0.25 });
console.log(JSON.stringify({
  inside: wp.keys.tile(one, null, ax, ay) !== wp.keys.tile(two, null, ax, ay),
  outside: wp.keys.tile(one, null, zx, zy) === wp.keys.tile(two, null, zx, zy),
  sameAgain: wp.keys.tile(one, null, ax, ay) === wp.keys.tile(mk(1), null, ax, ay),
  jobKeys: jobs.map((j) => Object.keys(j).sort()),
  sliceKeys: Object.keys(jobs[0].slice).sort(),
}));
""")
    assert out["inside"] and out["outside"] and out["sameAgain"], "a tile's key moves with a block of its slice (a building's floors) and with nothing outside it"
    assert all("decor" not in k and "plan" not in k and "slice" in k for k in out["jobKeys"]), "a Worker job carries a slice and no decor"
    assert "decor" not in out["sliceKeys"]


@needs_node
def test_the_lamps_of_a_rect_hold_every_lamp_whose_halo_meets_it(tmp_path):
    """CL2a minor 2: the blocks are asked for the rect grown by the halo's reach (60 px sideways, 42 up and down), so no lamp near a tile's edge is missed."""
    out = run_node(tmp_path, HEAD + r"""
import { cityDecor } from "@JS@/office/city/compose.js";
const p = cityPlan(Array.from({ length: 9 }, (_, i) => ({ id: "q" + i, cols: 3 + (i % 5) })));
const painter = worldPainter(createPaintService({ worker: false }));
const lamps = cityDecor(p, null).filter((it) => it.kind === "lamp");
let s = 12345; const rnd = () => (s = (Math.imul(s, 1103515245) + 12345) >>> 0) / 2 ** 32;
let missed = 0, checked = 0;
for (let i = 0; i < 60; i++) {
  const side = [512, 1024, 2048][i % 3], b = p.blocks[Math.floor(rnd() * p.blocks.length)];
  const rect = { x: Math.round((b.x + (rnd() - 0.5) * 600) / 16) * 16, y: Math.round((b.y + (rnd() - 0.5) * 600) / 16) * 16, w: side, h: side };
  const got = new Set(painter.lamps(p, null, rect).map((l) => l.x + "," + l.y));
  for (const l of lamps) if (l.x + 60 > rect.x && l.x - 60 < rect.x + rect.w && l.y + 42 > rect.y && l.y - 42 < rect.y + rect.h) { checked++; if (!got.has(l.x + "," + l.y)) missed++; }
}
console.log(JSON.stringify({ missed, checked }));
""")
    assert out["checked"] > 50 and out["missed"] == 0


@needs_node
def test_one_painter_gives_each_plan_its_own_lamps(tmp_path):
    """Two plans hold blocks and projects of the same ids: the lamps the painter keeps for one are never given to the other."""
    out = run_node(tmp_path, HEAD + r"""
import { lampsOf } from "@JS@/office/city/compose.js";
const plans = [[3, 4, 5, 3, 8, 4], [9, 3, 12, 5, 3, 7, 6, 4]].map((cols) => cityPlan(cols.map((c, i) => ({ id: "p" + i, cols: c }))));
const painter = worldPainter(createPaintService({ worker: false }));
const text = (list) => list.map((l) => l.x + "," + l.y).sort().join(" ");
const want = plans.map((p) => text(p.blocks.flatMap((b) => lampsOf(p, b.b, null))));
const all = (p) => ({ x: p.extent.x - 2000, y: p.extent.y - 2000, w: p.extent.w + 4000, h: p.extent.h + 4000 });
const wrong = [0, 1, 0, 1].filter((i) => text(painter.lamps(plans[i], null, all(plans[i]))) !== want[i]);
console.log(JSON.stringify({ wrong, differ: want[0] !== want[1] }));
""")
    assert out["differ"] is True and out["wrong"] == [], out


@needs_node
def test_the_lamps_of_a_cold_city_compose_no_block(tmp_path):
    """A light tile is painted on the main thread: its lamps come from a lamps-only pass with its own small memo, never from the blocks' composition."""
    out = run_node(tmp_path, HEAD + r"""
import { composedBlocks } from "@JS@/office/city/compose.js";
import { LAMPS_KEPT } from "@JS@/app/city-art.js";
const p = cityPlan(Array.from({ length: 20 }, (_, i) => ({ id: "p" + i, cols: 3 + (i % 6) })));
const painter = worldPainter(createPaintService({ worker: false }));
let lamps = 0;
for (const dress of [null, "halloween"]) for (const [x, y] of [[-1, -1], [0, -1], [-1, 0], [0, 0]]) for (const side of [4096, 8192]) lamps += painter.lamps(p, dress, { x: x * side, y: y * side, w: side, h: side }).length;
console.log(JSON.stringify({ lamps, composed: composedBlocks(), kept: LAMPS_KEPT }));
""")
    assert out["lamps"] > 1000 and out["composed"] == 0, out
    # two views of the largest listed case, the phone at 1/4 and dpr 1 (44 and 52 blocks under two neighbouring light tiles)
    assert out["kept"] >= 2 * (44 + 52), out


@needs_node
def test_the_lamps_of_ground_not_seen_before_are_placed_a_part_at_a_time(tmp_path):
    """`lampsReady` places blocks while it is let, goes on where it stopped, and says when `lamps` needs no placing; the lamps are those of one call."""
    out = run_node(tmp_path, HEAD + r"""
import { composedBlocks } from "@JS@/office/city/compose.js";
const p = cityPlan(Array.from({ length: 6 }, (_, i) => ({ id: "p" + i, cols: 3 + i, floors: 1 + (i % 3) })));
const rect = { x: 0, y: -4096, w: 4096, h: 4096 };
const painter = worldPainter({ paint() {}, cancel() {} });
const calls = [];
for (let k = 0; k < 40; k++) { let n = 0; const done = painter.lampsReady(p, null, rect, () => ++n <= 4); calls.push([n, done]); if (done) break; }
let asked = 0;
const again = painter.lampsReady(p, null, rect, () => { asked++; return false; });
const text = (l) => JSON.stringify(l);
console.log(JSON.stringify({ calls, again, asked, composed: composedBlocks(), same: text(painter.lamps(p, null, rect)) === text(worldPainter({ paint() {}, cancel() {} }).lamps(p, null, rect)) }));
""")
    assert len(out["calls"]) > 2 and all(n == 5 and not done for n, done in out["calls"][:-1]), out["calls"]
    assert out["calls"][-1][1] is True and out["again"] is True and out["asked"] == 0, "once all are placed nothing is asked"
    assert out["same"] and out["composed"] == 0
