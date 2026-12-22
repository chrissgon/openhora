"""Tests of the paint service and its Worker (CITY-WORLD, CW2b): `interface/js/app/paint-service.js`, `paint-worker.js` and the world's painter in
`city-art.js` (`worldPainter`). No browser: the service runs under Node with a stub Worker that runs the real job table and moves its answers with
`structuredClone(..., { transfer })`, so a transferred buffer really ends up with `byteLength` 0 on the sender's side. The browser measure is
`scripts/paint_measure/`.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_paint_service.py
"""
from __future__ import annotations

import re

import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node
from test_interface_files import strip_js

APP = st.REPO / "interface" / "js" / "app"
JS = st.REPO / "interface" / "js"

HEAD = r"""
import { createPaintService, SILENCE_MS } from "@JS@/app/paint-service.js";
import { handle, runJob, KINDS } from "@JS@/app/paint-worker.js";
import { createPictureCache, sliceOf, worldPainter } from "@JS@/app/city-art.js";
import { cityDecor, cityPlan } from "@JS@/office/city/plan.js";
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
const decor = cityDecor(city, null);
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
    assert out["order"] == ["b", "d", "e", "a"], "the lower priority number first, the same priority in the order it came"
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
  ground: { kind: "ground", tx: 0, ty: 0, plan: city, decor, dress: null },
  low: { kind: "low", plan: city, decor, dress: null, m: 0.25, rect: { x: 0, y: 0, w: 1024, h: 512 } },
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
t = SILENCE_MS - 1; svc.tick();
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
const r = await none.paint(small(1));
console.log(JSON.stringify({ two4, spread, one, before, after, noWorker, ok: r.data.byteLength > 0 }));
""")
    assert out["two4"] == 2 and all(n > 0 for n in out["spread"]) and sum(out["spread"]) == 4, "two Workers share the jobs"
    assert out["one"] == {"workers": 1, "made": 1, "taken": 3}
    assert out["before"] == 2 and out["after"] == {"workers": 0, "inline": True, "terminated": [True, True], "warns": 1}
    assert out["noWorker"] == {"workers": 0, "inline": True} and out["ok"]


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
const cut = sliceOf(city, decor, win);
const tile = await wp.ground({ plan: city, decor, dress: null, tx: 0, ty: 0 });
const direct = paintGroundTile({ tx: 0, ty: 0, plan: city, decor });
const far = await wp.ground({ plan: city, decor, dress: null, tx: 9, ty: 9 });
const facade = await wp.facade({ w: 768, seed: 5, floors: 2, lit: [0, 2], m: 0.5, dress: "christmas" });
const facadeDirect = paintBuildingFacade({ w: 768, seed: 5, floors: 2, lit: [0, 2], m: 0.5, dress: "christmas" });
const low = await wp.low({ plan: city, decor, dress: null, m: 0.25, rect: { x: -256, y: -256, w: 1024, h: 512 } });
const occ = await wp.occluders(null, plan);
const k0 = wp.keys.tile(city, decor, null, 0, 0), k1 = wp.keys.tile(city, decor, null, 0, 0), k2 = wp.keys.tile(city, decor, "christmas", 0, 0), k3 = wp.keys.tile(city, decor, null, 1, 0, 0.5);
// a plan with another project far from tile (0, 0) leaves its key alone; a change under the tile changes it
const wider = cityPlan([{ id: "alpha", cols: 3 }, { id: "bravo", cols: 5 }, { id: "charlie", cols: 3 }, { id: "delta", cols: 8 }, { id: "echo", cols: 3 }]);
const solo = cityPlan([]);
const kw = wp.keys.tile(solo, cityDecor(solo, null), null, 0, 0);
const f0 = wp.keys.tile(city, decor, null, 40, 40), fw = wp.keys.tile(wider, cityDecor(wider, null), null, 40, 40);
const cache = createPictureCache({ free: (v) => { v.freed = true; } });
const items = [1, 2, 3, 4, 5, 6].map((i) => ({ i }));
items.forEach((v, i) => cache.set("k" + i, v));
const evicted = cache.keep(new Set(["k4", "k5"]), 1);
const left = cache.keys();
console.log(JSON.stringify({
  sliceSmaller: cut.plan.blocks.length < city.blocks.length || city.blocks.length === 1, decorSliced: cut.decor.length <= decor.length,
  tileSame: same(tile, direct), tileSize: [tile.w, tile.h], farSize: [far.w, far.h],
  facadeSame: same(facade, facadeDirect), lowSize: [low.w, low.h],
  pieces: occ.pieces.length, pieceKeys: Object.keys(occ.pieces[0]).sort(), pieceBuf: occ.pieces[0].buf.w > 0,
  keys: [k0 === k1, k0 !== k2, k0 !== k3, k0 !== kw, f0 === fw, k0.split("|").length], evicted, left, freed: items.map((v) => Boolean(v.freed)),
  ids: [wp.keys.facade({ dress: "x", id: "a", lit: [1, 2], w: 768, floors: 2, m: 0.5 }), wp.keys.interior(null, { key: "k" }), wp.keys.light(3, "ab", 1, 2)],
}));
""")
    assert out["tileSame"], "a ground job given the slice of the city paints the tile the whole plan paints"
    assert out["tileSize"] == [512, 512] and out["farSize"] == [512, 512]
    assert out["facadeSame"] and out["lowSize"] == [256, 128]
    assert out["pieces"] > 0 and out["pieceBuf"] and {"id", "ay", "x", "y", "buf"} <= set(out["pieceKeys"])
    assert out["keys"][:5] == [True] * 5, "the key follows the dress, the tile and the mip, changes with what is under the tile and ignores what is not"
    assert out["keys"][5] == 4
    assert out["evicted"] == 3 and out["left"] == ["k3", "k4", "k5"] and out["freed"] == [True, True, True, False, False, False], "the oldest not in view go first, and are freed"
    assert out["ids"] == ["x|a|1,2|768|2|0.5", "plain|k", "3|ab|1,2"]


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
    art = strip_js((APP / "city-art.js").read_text(encoding="utf-8"))
    assert not re.search(r"\bdocument\b|\bwindow\b|createElement", art), "city-art.js holds no document: the screen makes the canvases"
