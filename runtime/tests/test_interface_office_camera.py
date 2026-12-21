"""Tests of the building's camera (WP-7, ported from Habblaud, commit faa1a01): the licence notices of the four ported files and that the office modules hold no
timer, clock or DOM; the camera's arithmetic (`camera.js`, which has no test file at its source, so the cases are written here); the pure part of `viewport.js`
with the cases of `viewport.test.ts`; the camera's driving (`camera-control.js`: the overview at a whole step, the boards' frame, a follow and what ends it,
the double-click guard, ensureVisibleSoon, a room, the move-in, the input's face and the phone's sheet); the stage's camera hook; and the pieces' scales 1 to 6.
`sameSelection` of `viewport.ts` is not ported (there is no selection model). Offline: Node and a fake clock.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_camera.py
"""
from __future__ import annotations

import re

import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node
from test_interface_blocks import run_node as run_blocks_node
from test_interface_files import strip_js

OFFICE = st.REPO / "interface" / "js" / "office"
BLOCKS = st.REPO / "interface" / "js" / "blocks"
CSS = st.REPO / "interface" / "css" / "blocks.css"

# ---- 1. the ports

PORTS = {
    "camera.js": (OFFICE, "client/src/world/camera.ts"),
    "viewport.js": (OFFICE, "client/src/ui/viewport.ts"),
    "camera-control.js": (OFFICE, "client/src/world/index.ts"),
    "world-input.js": (BLOCKS, "client/src/world/input.ts"),
}
TIMERS = ("setInterval", "setTimeout", "Date.now", "new Date(", "document", "window", "requestAnimationFrame", "getBoundingClientRect", "performance")


def test_the_ports_keep_their_licence_notice():
    portuguese = re.compile(r"[\u00e3\u00f5\u00e7\u00c3\u00d5\u00c7]|(?<!\w)(?:n\u00e3o|voc\u00ea|is" + "so|p" + r"ra|est\u00e1|tamb\u00e9m)(?!\w)", re.IGNORECASE)
    for name, (folder, source) in PORTS.items():
        text = (folder / name).read_text(encoding="utf-8")
        lines = text.splitlines()
        assert lines[0] == "// @ts-check" and text.count("// @ts-check") == 1, name
        assert lines[1].startswith("// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, "), name
        assert source in lines[1] and "MIT License, Copyright (c) 2026" in lines[1], name
        assert "validate: allow english-only" in lines[1], "the copyright holder's name is the one thing that is not English"
        assert lines[2].startswith("// Changes:"), name
        for needle in ("// MIT License", "Permission is hereby granted, free of charge", "The above copyright notice and this permission notice shall be included in all",
                       'THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND', "// SOFTWARE."):
            assert any(needle in line for line in lines), f"{name}: {needle}"
        assert not re.search(r"https?://", text), f"{name}: the source is named, never linked"
        body = [line for line in lines if "validate: allow english-only" not in line]
        assert not any(portuguese.search(line) for line in body), f"{name} holds Portuguese"
        assert not re.search(r"[\xe0-\xff]", "\n".join(body)), f"{name}: an accented letter outside the copyright holder's name"
    for name in ("camera.js", "viewport.js", "camera-control.js"):
        code = strip_js((OFFICE / name).read_text(encoding="utf-8"))
        for word in TIMERS:
            assert word not in code, f"{name} holds {word}"
    code = strip_js((BLOCKS / "world-input.js").read_text(encoding="utf-8"))
    for word in ("setTimeout", "Date.now", "performance.now", "window.addEventListener"):
        assert word not in code, f"world-input.js holds {word}"

    def imports(name: str) -> set[str]:
        code = re.sub(r"/\*.*?\*/|//[^\n]*", "", (OFFICE / name).read_text(encoding="utf-8"), flags=re.S)
        return set(re.findall(r"""(?:\bfrom\s*|^import\s+)["']([^"']+)["']""", code, flags=re.M))

    assert imports("camera.js") == {"./art/api.js"}
    assert imports("viewport.js") == set()
    assert imports("camera-control.js") == {"./art/api.js", "./camera.js", "./viewport.js"}


# ---- 2. the camera's arithmetic

ARITHMETIC = r"""
import { Camera, ease, overviewFrame, ZOOM_MIN, ZOOM_MAX } from "@JS@/office/camera.js";
const out = {};
const wide = { x: -100000, y: -100000, w: 200000, h: 200000 };
const mk = (over = {}) => { const c = new Camera(); c.setView(800, 600, 1); c.bounds = { ...wide }; Object.assign(c, over); return c; };
let c = mk();
out.limits = [ZOOM_MIN, ZOOM_MAX];
out.levels = c.levels();
out.snap = [c.snapZoom(2.4), c.snapZoom(2.5), c.snapZoom(2.6), c.snapZoom(2.9, "down"), c.snapZoom(2.1, "up"), c.snapZoom(0.3, "down"), c.snapZoom(9)];
c.zoom = 2; out.step2 = [c.stepZoom(1), c.stepZoom(-1)];
c.zoom = 6; out.step6 = c.stepZoom(1);
// zoomAt
c = mk({ x: 500, y: 300, zoom: 2, bounds: { x: 0, y: 0, w: 800, h: 600 } });
c.zoomAt(4, 600, 400, 0, false);
out.zoomAt = { x: c.x, y: c.y, zoom: c.zoom, free: c.freeZoom, screen: c.worldToScreen(600, 350) };
// animateTo
c = mk({ x: 500, y: 300, zoom: 2, bounds: { x: 0, y: 0, w: 10000, h: 10000 } });
c.animateTo(700, 300, 4, 0);
c.update(200, null, 0); out.half = { zoom: c.zoom, x: c.x, animating: c.animating };
c.update(400, null, 0); out.end = { zoom: c.zoom, x: c.x, animating: c.animating };
out.ease = ease(0.25);
// the clamp
const insets = { top: 72, right: 0, bottom: 218, left: 322 };
c = mk({ zoom: 2, insets: { ...insets }, bounds: { x: 0, y: 0, w: 100, h: 50 } });
c.clamp(); out.small = { x: c.x, y: c.y, screen: c.worldToScreen(50, 25) };
c = mk({ zoom: 2, insets: { ...insets }, bounds: { x: 0, y: 0, w: 1000, h: 1000 } });
c.x = 0; c.clamp(); const low = c.x; c.x = 5000; c.clamp(); out.big = [low, c.x];
// the follow's approach
c = mk({ x: 0, y: 0, zoom: 2 });
c.update(0, { x: 100, y: 0 }, 0.1); out.follow = [c.x, 100 * (1 - Math.exp(-0.6))];
// panBy
c = mk({ x: 0, y: 0, zoom: 2 });
c.panBy(10, -20); out.pan = [c.x, c.y];
// settle
c = mk({ x: 0, y: 0, zoom: 2 });
c.zoomAt(2.6, 400, 300, 0, false); const free = c.zoom; c.settle(0); const animating = c.animating; c.update(160, null, 0);
out.settle = { free, animating, zoom: c.zoom };
// overviewFrame and centerFor
const f = overviewFrame({ x: 0, y: 0, w: 960, h: 292 }, 1440, 900, insets);
out.frame = { zoom: f.zoom, expected: 1086 / 976, cx: f.cx, cy: f.cy, dy: f.dy };
c = mk({ insets: { ...insets } });
out.centerFor = c.centerFor(100, 50, 2);
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_camera_port_keeps_habblauds_arithmetic(tmp_path):
    o = run_node(tmp_path, ARITHMETIC)
    assert o["limits"] == [1, 6]
    assert o["levels"] == [1, 2, 3, 4, 5, 6], "the whole steps only: one art pixel is a whole number of CSS pixels at rest"
    assert o["snap"] == [2, 2, 3, 2, 3, 1, 6], "nearest (a tie keeps the first), down, up, below the first level and above the last"
    assert o["step2"] == [3, 1] and o["step6"] == 6
    z = o["zoomAt"]
    assert (z["x"], z["y"], z["zoom"], z["free"]) == (550, 325, 4, True)
    assert z["screen"] == {"x": 600, "y": 400}, "the point under the cursor stays put"
    assert o["half"] == {"zoom": 3, "x": 600, "animating": True} and o["end"] == {"zoom": 4, "x": 700, "animating": False}
    assert o["ease"] == 0.0625
    assert o["small"] == {"x": -30.5, "y": 61.5, "screen": {"x": 561, "y": 227}}, "a building smaller than the free area is centred in it"
    assert o["big"] == [39, 800], "a bigger one keeps the free area inside it"
    assert abs(o["follow"][0] - o["follow"][1]) < 1e-3
    assert o["pan"] == [-5, 10], "a drag of (10, -20) CSS pixels at zoom 2"
    assert o["settle"] == {"free": 2.6, "animating": True, "zoom": 3}
    f = o["frame"]
    assert abs(f["zoom"] - f["expected"]) < 1e-9 and (f["cx"], f["cy"], f["dy"]) == (480, 150, 12)
    assert o["centerFor"] == {"x": 19.5, "y": 86.5}


# ---- 3. the viewport's pure part: the cases of viewport.test.ts

VIEWPORT = r"""
import { computeInsets, sameInsets, isVisible, INSET_GAP, MIN_FREE, CAMERA_SETTLE_MS, DBLCLICK_GUARD_MS } from "@JS@/office/viewport.js";
const desktop = { vw: 1440, vh: 900, topBottom: 64, sideRight: 314, drawerLeft: 1050, drawerTop: 74, drawerSheet: false, feedOpenH: 200, feedClosedH: 38, feedMargin: 10 };
const g = INSET_GAP;
const out = {};
out.g = g;
out.desktop = computeInsets(desktop, { sidebar: true, feed: true, drawer: false, narrow: false });
out.drawer = computeInsets(desktop, { sidebar: false, feed: false, drawer: true, narrow: false });
out.narrow = computeInsets(desktop, { sidebar: true, feed: false, drawer: false, narrow: true }).left;
const phone = { ...desktop, vw: 390, vh: 844, topBottom: 108, drawerLeft: 8, drawerTop: 346, drawerSheet: true, feedOpenH: 371, feedMargin: 8 };
const ins = computeInsets(phone, { sidebar: false, feed: false, drawer: true, narrow: true });
out.phone = ins; out.phoneFree = 844 - ins.top - ins.bottom;
const tiny = { ...desktop, vw: 700, vh: 360 };
const t = computeInsets(tiny, { sidebar: true, feed: true, drawer: true, narrow: false });
out.tiny = { free: [700 - t.left - t.right, 360 - t.top - t.bottom], left: t.left, right: t.right };
const a = { top: 72, right: 0, bottom: 218, left: 322 };
out.same = [sameInsets(a, { ...a, left: 322.4 }), sameInsets(a, { ...a, right: 398 }), sameInsets(null, a)];
const none = { top: 0, right: 0, bottom: 0, left: 0 };
out.visible = [isVisible({ x: 10, y: 10 }, none, 100, 100), isVisible({ x: 10, y: 10 }, { ...none, left: 20 }, 100, 100), isVisible(null, none, 100, 100)];
out.consts = [CAMERA_SETTLE_MS, DBLCLICK_GUARD_MS, MIN_FREE];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_viewport_port_passes_the_cases_of_its_source(tmp_path):
    o = run_node(tmp_path, VIEWPORT)
    g = o["g"]
    assert o["desktop"] == {"top": 64 + g, "left": 314 + g, "right": 0, "bottom": 200 + 10 + g}, "desktop: top bar, open side bar and open feed"
    assert o["drawer"] == {"top": 64 + g, "left": 0, "right": 1440 - 1050 + g, "bottom": 38 + 10 + g}, "the open drawer counts at the right; the closed feed still takes its strip"
    assert o["narrow"] == 0, "a narrow screen: the side bar is overlaid and does not count"
    assert o["phone"] == {"top": 108 + g, "left": 0, "right": 0, "bottom": 844 - 346 + g}, "phone: the drawer is a bottom sheet and counts below, not at the right"
    assert o["phoneFree"] >= o["consts"][2], "the strip above the sheet stays usable"
    assert all(v >= o["consts"][2] - 1 for v in o["tiny"]["free"]) and o["tiny"]["left"] > 0 and o["tiny"]["right"] > 0, "a window too small: the panels yield to a minimum area"
    assert o["same"] == [True, False, False], "sameInsets ignores differences under 1 px"
    assert o["visible"] == [True, False, False]
    assert o["consts"][:2] == [480, 380]


# ---- 4 to 6. the driving

RIG = r"""
import { createCameraControl } from "@JS@/office/camera-control.js";
import { Camera, overviewFrame } from "@JS@/office/camera.js";
let T = 1000;
const INSETS = { top: 72, right: 0, bottom: 218, left: 322 };
const ZERO = { top: 0, right: 0, bottom: 0, left: 0 };
function rig() {
  const rec = { apply: [], rezoom: [], marked: [], frames: 0, remeasure: 0 };
  const st = { reduced: false, selected: null, figures: new Map(), m: null };
  const c = createCameraControl({
    now: () => T, reduced: () => st.reduced, apply: (t) => rec.apply.push({ ...t }), rezoom: (l) => rec.rezoom.push(l), marked: (id) => rec.marked.push(id),
    frames: () => { rec.frames += 1; }, remeasure: () => { rec.remeasure += 1; if (st.m) c.measure(st.m); },
    figures: () => st.figures, footOf: (f) => ({ x: f.at.x + 12, y: f.at.y + 31 }), selected: () => st.selected,
  });
  const run = (ms, step = 16) => { const out = []; for (let t = 0; t < ms; t += step) { T += step; out.push(c.tick(st.figures, T)); } return out; };
  return { c, rec, st, run };
}
const near = (a, b, e = 1e-6) => Math.abs(a - b) < e;
const overviewAfterClamp = (building, m) => {
  const cam = new Camera(); cam.setView(m.w, m.h, 1); cam.insets = { ...m.insets };
  cam.bounds = { x: building.x - 112, y: building.y - 96, w: building.w + 224, h: building.h + 288 };
  const f = overviewFrame(building, m.w, m.h, m.insets);
  const z = Math.min(cam.snapZoom(Math.max(1, f.zoom), "down"), 4);
  const cc = cam.centerFor(f.cx, f.cy, z);
  cam.x = cc.x; cam.y = cc.y - f.dy / z; cam.zoom = z; cam.clamp();
  return { x: cam.x, y: cam.y, zoom: z };
};
"""

FRAMING = RIG + r"""
const out = {};
const B = { x: 320, y: 256, w: 960, h: 292 };
const M = { w: 1440, h: 900, insets: { ...INSETS } };
{
  const { c, rec, run, st } = rig();
  c.start(B, null, 2);
  out.start = { rezoom: [...rec.rezoom], apply: [...rec.apply] };
  out.bounds = c.camera.bounds;
  c.measure(M);
  const want = overviewAfterClamp(B, M);
  out.framed = { level: c.level(), x: c.camera.x, y: c.camera.y, zoom: c.camera.zoom, want, animating: c.camera.animating };
  // refit until moved
  const M2 = { w: 1440, h: 900, insets: { top: 72, right: 400, bottom: 218, left: 322 } };
  c.measure(M2);
  out.refit = { animating: c.camera.animating, dur: c.camera.anim && c.camera.anim.dur };
  run(480);
  out.refitDone = { animating: c.camera.animating, wantX: overviewAfterClamp(B, M2).x, x: c.camera.x };
  c.zoomStep(1); run(200);
  const zoomed = c.camera.zoom, xs = c.camera.x;
  c.measure({ w: 1440, h: 900, insets: { top: 72, right: 0, bottom: 218, left: 322 } });
  out.moved = { animating: c.camera.animating, zoom: c.camera.zoom, zoomBefore: zoomed, x: c.camera.x, xBefore: xs };
  c.fit(); out.fit = c.camera.animating; run(480);
  c.measure({ w: 1440, h: 900, insets: { top: 72, right: 300, bottom: 218, left: 322 } });
  out.afterFit = c.camera.animating;
}
{
  // the boards' frame
  const { c, rec, run } = rig();
  c.start(B, { zoom: 2, ox: -234, oy: 338 }, 2);
  out.given = rec.apply[rec.apply.length - 1];
  c.measure({ w: 1200, h: 800, insets: { ...ZERO } });
  const t = c.camera.transform();
  out.givenAfter = { ox: t.ox, oy: t.oy, applies: rec.apply.length };
  const n = rec.apply.length; run(160);
  out.givenTicks = rec.apply.length - n;
  c.zoomStep(1);
  out.givenTaken = c.camera.animating;
}
{
  // a plan change
  const { c, run } = rig();
  c.start(B, null, 2); c.measure(M);
  const wider = { x: 320, y: 256, w: 1500, h: 292 };
  c.replan(wider);
  out.replan = { animating: c.camera.animating, tx: c.camera.anim && c.camera.anim.tx, wantX: overviewAfterClamp(wider, M).x };
  run(480);
  c.zoomStep(1); run(200);
  const z = c.camera.zoom;
  c.replan({ x: 320, y: 256, w: 1100, h: 292 });
  out.replanMoved = { animating: c.camera.animating, zoom: c.camera.zoom, zoomBefore: z };
}
{
  // reduced motion
  const { c, st, run } = rig();
  c.start(B, null, 2); c.measure(M);
  c.zoomStep(1); run(200);
  const from = c.camera.zoom;
  const at = T;
  c.fit();
  const dur = c.camera.anim.dur;
  run(208); const mid = c.camera.zoom; run(224);
  out.motion = { from, mid, end: c.camera.zoom, animating: c.camera.animating, dur };
  c.zoomStep(1); run(200); st.reduced = true;
  c.fit();
  out.reduced = { animating: c.camera.animating, zoom: c.camera.zoom, want: overviewAfterClamp(B, M).zoom };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_control_frames_the_overview_at_a_whole_step_and_keeps_a_boards_frame(tmp_path):
    o = run_node(tmp_path, FRAMING)
    assert o["start"]["rezoom"] == [2] and o["start"]["apply"] == [{"ox": 0, "oy": 0, "scale": 1}], "before any measure: the fallback zoom at the layer's origin"
    assert o["bounds"] == {"x": 208, "y": 160, "w": 1184, "h": 580}, "the building and 7 tiles at each side, 6 above, 12 below (index.ts:105)"
    f = o["framed"]
    assert f["level"] == 1 and f["animating"] is False, "the first measure frames the building without a move, at the whole step under the fit"
    assert abs(f["x"] - f["want"]["x"]) < 1e-9 and abs(f["y"] - f["want"]["y"]) < 1e-9 and f["zoom"] == f["want"]["zoom"] == 1
    assert abs(f["want"]["y"] - 523) < 1e-9, "the free height is larger than the bounds at level 1: the clamp centres the building vertically (review M1)"
    assert o["refit"] == {"animating": True, "dur": 420}, "until the person moves the camera, a change of the free area frames again, with a move"
    assert o["refitDone"]["animating"] is False and abs(o["refitDone"]["x"] - o["refitDone"]["wantX"]) < 1e-9
    m = o["moved"]
    assert m["animating"] is False and m["zoom"] == m["zoomBefore"] and m["zoom"] > 1, "after the person zoomed, a change only clamps"
    assert o["fit"] is True and o["afterFit"] is True, "fit resets it: a changed measure frames again"
    assert o["given"] == {"ox": -234, "oy": 338, "scale": 1}, "the boards' frame"
    assert o["givenAfter"]["ox"] == -234 and o["givenAfter"]["oy"] == 338, "a measure of another size keeps the boards' offset (review minor 2)"
    assert o["givenTicks"] == 0, "ticks change nothing while the boards' frame stands"
    assert o["givenTaken"] is True, "a zoom step takes the camera"
    assert o["replan"]["animating"] is True and abs(o["replan"]["tx"] - o["replan"]["wantX"]) < 1e-9, "a plan change while not moved frames the new overview (review M5)"
    assert o["replanMoved"]["animating"] is False and o["replanMoved"]["zoom"] == o["replanMoved"]["zoomBefore"], "after the person moved it, a plan change only clamps"
    mo = o["motion"]
    assert mo["from"] > mo["mid"] > mo["end"] == 1 and mo["animating"] is False and mo["dur"] == 420, "a fit moves over 420 ms"
    assert o["reduced"]["animating"] is False and o["reduced"]["zoom"] == o["reduced"]["want"], "under reduced motion a move lands in the call"


FOLLOW = RIG + r"""
const out = {};
const B = { x: 0, y: 0, w: 4000, h: 4000 };
const M = { w: 800, h: 600, insets: { ...ZERO } };
const ada = () => ({ at: { x: 500, y: 400 }, kind: "agent" });
const setup = (reduced = false) => {
  const r = rig();
  r.st.reduced = reduced;
  r.st.figures.set("ada", ada());
  r.c.start(B, null, 2); r.c.measure(M);
  return r;
};
{
  const { c, rec, run, st } = setup();
  c.focusAgent("ada", { follow: true });
  out.marked = [...rec.marked];
  out.target = { tz: c.camera.anim.tz, dur: c.camera.anim.dur };
  run(16 * 60);
  const s = c.camera.worldToScreen(512, 419);
  out.centred = [s.x, s.y];
  const ticks = run(16 * 60);
  out.still = ticks.slice(-10);
  const n = rec.apply.length; run(160); out.stillApplies = rec.apply.length - n;
  st.figures.get("ada").at.x += 40;
  const first = c.tick(st.figures, (T += 16));
  const rest = run(16 * 200);
  out.walk = { first, settledAfter: rest.indexOf(false), last: rest[rest.length - 1] };
  const s2 = c.camera.worldToScreen(512 + 40, 419);
  out.centred2 = [s2.x, s2.y];
  c.interact();
  out.interact = { following: c.following(), marked: [...rec.marked] };
  // EDGE-18
  c.focusAgent("ada", { follow: true }); run(16 * 40);
  const x = c.camera.x, y = c.camera.y;
  st.figures.delete("ada");
  const gone = c.tick(st.figures, (T += 16));
  out.gone = { busy: gone, following: c.following(), still: c.camera.x === x && c.camera.y === y };
}
{
  const { c, run } = setup();
  c.focusAgent("ada", { follow: true }); run(16 * 40);
  c.zoomStep(1);
  out.survives = c.following();
  run(200);
  c.fit();
  out.fitEnds = c.following();
}
{
  const { c, st, run } = setup(true);
  c.focusAgent("ada", { follow: true });
  const s = c.camera.worldToScreen(512, 419);
  out.reducedFocus = { animating: c.camera.animating, zoom: c.camera.zoom, screen: [s.x, s.y] };
  st.figures.get("ada").at.x += 60;
  c.tick(st.figures, (T += 16));
  const s2 = c.camera.worldToScreen(512 + 60, 419);
  out.reducedFollow = [s2.x, s2.y];
}
// rest(): a move that the person takes lands at its end
for (const how of ["interact", "pan"]) {
  const { c, run } = setup();
  c.zoomStep(1);
  const t0 = T; while (T < t0 + 80) run(16, 16);
  const mid = c.camera.zoom;
  if (how === "interact") c.interact(); else c.input.panBy(10, 0);
  out["rest_" + how] = { mid, level: c.level(), integer: Number.isInteger(c.level()), zoom: c.camera.zoom, animating: c.camera.animating };
}
// B1 of the review: a follow during a running step above 3, or during a pinch's free zoom, targets a whole step and nothing throws
for (const how of ["step", "pinch"]) {
  const { c, run } = setup();
  c.zoomStep(1); run(500); c.zoomStep(1); run(500);          // 2 -> 3 -> 4
  let error = null;
  try {
    if (how === "step") { c.zoomStep(1); run(80); }
    else { c.interact(); c.input.zoomAt(4.6, 400, 300, T, false); }
    const mid = c.camera.zoom;
    c.focusAgent("ada", { follow: true });
    const target = c.camera.anim ? c.camera.anim.tz : null;
    run(16 * 60);
    out["follow_" + how] = { mid, target, level: c.level(), zoom: c.camera.zoom, whole: Number.isInteger(c.level()) && Number.isInteger(c.camera.zoom), free: c.camera.freeZoom };
  } catch (e) { error = String(e); }
  out["follow_" + how + "_error"] = error;
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_control_follows_like_focus_agent_and_lets_go(tmp_path):
    o = run_node(tmp_path, FOLLOW)
    assert o["marked"] == ["ada"]
    assert o["target"] == {"tz": 3, "dur": 420}, "the move goes to the larger of the current zoom and 3, over 420 ms"
    assert abs(o["centred"][0] - 400) <= 1 and abs(o["centred"][1] - 300) <= 1, "the figure's point (its foot less 12) is centred"
    assert o["still"] == [False] * 10 and o["stillApplies"] == 0, "no frame is drawn while nothing moves (NFR-3)"
    w = o["walk"]
    assert w["first"] is True and w["settledAfter"] > 0 and w["last"] is False, "a figure that walked is followed until it is centred again"
    assert abs(o["centred2"][0] - 400) <= 1 and abs(o["centred2"][1] - 300) <= 1
    assert o["interact"] == {"following": None, "marked": ["ada", None]}, "the person's own move ends the follow"
    assert o["gone"] == {"busy": False, "following": None, "still": True}, "EDGE-18: the figure left; the camera stays where it is"
    assert o["survives"] == "ada" and o["fitEnds"] is None, "a zoom step keeps the follow (decision 8); fit ends it"
    assert o["reducedFocus"]["animating"] is False and o["reducedFocus"]["zoom"] == 3
    assert all(abs(a - b) <= 1 for a, b in zip(o["reducedFocus"]["screen"], [400, 300])), "under reduced motion the focus lands in the call"
    assert all(abs(a - b) < 1e-6 for a, b in zip(o["reducedFollow"], [400, 300])), "and the follow lands on its first tick"
    for how in ("interact", "pan"):
        r = o["rest_" + how]
        assert 1 < r["mid"] < 2, "the move was running at a fraction"
        assert r["integer"] is True and r["zoom"] == 2 and r["animating"] is False, f"{how}: the zoom rests at the step's target (review M4)"
    for how in ("step", "pinch"):
        assert o[f"follow_{how}_error"] is None
        f = o[f"follow_{how}"]
        assert f["mid"] != int(f["mid"]), f"{how}: the camera was at a fraction when the follow began"
        assert f["target"] == f["level"] == f["zoom"] and f["target"] >= 3 and f["target"] >= int(f["mid"]) and f["whole"] is True and f["free"] is False, \
            f"{how}: a follow during a move or a free zoom targets a whole step (review B1) {f}"


GUARD = RIG + r"""
const out = {};
const B = { x: 0, y: 0, w: 4000, h: 4000 };
const M = { w: 800, h: 600, insets: { ...ZERO } };
const setup = (at = { x: 500, y: 400 }) => {
  const r = rig();
  r.st.figures.set("ada", { at, kind: "agent" });
  r.c.start(B, null, 2); r.c.measure(M);
  return r;
};
{
  const { c, rec, run, st } = setup();
  c.guard("ada");
  const t0 = T;
  out.guarding = c.guarding();
  const ticks = run(360, 20);
  out.during = { all: ticks.every(Boolean), remeasure: rec.remeasure, at: T - t0 };
  const last = run(20, 20);
  out.ended = { busy: last[0], guarding: c.guarding(), remeasure: rec.remeasure };
}
{
  const { c, st } = setup();
  st.selected = "ada";
  c.guard("bob");
  out.noGuard = c.guarding();
}
{
  // a measure during the guard moves nothing; the refit comes with the frame that ends it
  const { c, rec, run, st } = setup();
  c.guard("ada");
  st.m = { w: 800, h: 600, insets: { top: 0, right: 300, bottom: 0, left: 0 } };
  const n = rec.apply.length;
  c.measure(st.m); run(300, 20);
  out.duringGuard = { applies: rec.apply.length - n, animating: c.camera.animating };
  run(100, 20);
  out.afterGuard = { remeasure: rec.remeasure, animating: c.camera.animating, right: c.camera.insets.right };
}
{
  // no frames: a measure made at or after the end ends the guard
  const { c } = setup();
  c.guard("ada");
  T += 400;
  c.measure(M);
  out.lateMeasure = c.guarding();
}
// ensureVisibleSoon
for (const [name, at, selected] of [["outside", { x: 3900, y: 3900 }, "ada"], ["inside", null, "ada"], ["none", { x: 3900, y: 3900 }, null]]) {
  const { c, run, st } = setup(at || undefined);
  st.figures.set("ada", { at: at || { x: c.camera.x - 12, y: c.camera.y - 19 }, kind: "agent" });
  c.guard("ada");
  st.selected = selected;
  run(860, 20);
  out["visible_" + name] = { animating: c.camera.animating, following: c.following() };
}
// a room
{
  const { c, run } = setup();
  const room = { x: 100, y: 100, w: 200, h: 100 };
  c.focusRoom(room);
  const a = c.camera.anim;
  const probe = new Camera(); probe.setView(800, 600, 1); probe.minZoom = 1;
  const z = Math.min(4, Math.max(1, probe.snapZoom(probe.fitZoom({ x: 100, y: 92, w: 200, h: 116 }, 40), "down")));
  const cc = probe.centerFor(200, 150, z);
  out.room = { dur: a.dur, tz: a.tz, want: z, tx: a.tx, ty: a.ty, wantC: cc };
}
// the move-in
{
  const { c, rec, run } = setup();
  const before = rec.apply.length;
  c.moveIn();
  out.moveIn = { first: rec.apply[before].scale, rezoom: rec.rezoom[rec.rezoom.length - 1], level: c.level() };
  run(210); const mid = rec.apply[rec.apply.length - 1].scale;
  run(220);
  out.moveInSeries = { mid, end: rec.apply[rec.apply.length - 1].scale, animating: c.camera.animating };
}
{
  // reduced motion: the move-in lands at the overview in the call, so no apply ever carries the half scale
  const r = rig();
  r.st.reduced = true;
  r.st.figures.set("ada", { at: { x: 500, y: 400 }, kind: "agent" });
  r.c.start(B, null, 2); r.c.measure(M);
  r.c.moveIn();
  out.moveInReduced = { scales: r.rec.apply.map((a) => a.scale), animating: r.c.camera.animating };
}
// the input's face
{
  const { c, rec, run } = setup();
  const placed = c.level();
  c.input.zoomAt(3.4, 400, 300, 0, false);
  out.face = { scale: rec.apply[rec.apply.length - 1].scale, want: 3.4 / placed, free: c.camera.freeZoom };
  c.input.settle(0); run(200);
  out.faceSettle = { level: c.level(), scale: rec.apply[rec.apply.length - 1].scale, free: c.camera.freeZoom };
}
{
  const { c, run } = setup();
  c.input.zoomAt(3.4, 400, 300, 0, false);
  const at = T + 180;
  c.input.settleAt(at);
  run(160, 20);
  const early = { free: c.camera.freeZoom, animating: c.camera.animating };
  run(20, 20);
  out.settleAt = { early, atTime: T >= at, free: c.camera.freeZoom, animating: c.camera.animating };
}
// the phone's sheet
{
  const { c, rec, run } = rig();
  c.start(B, null, 2);
  const P = (bottom, top = 92) => ({ w: 390, h: 844, insets: { top, right: 0, bottom, left: 0 }, sheet: true });
  c.measure(P(92));
  c.measure(P(300));
  out.sheet = { animating: c.camera.animating, bottom: c.camera.insets.bottom };
  c.measure(P(300, 140));
  out.sheetTop = c.camera.animating;
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_control_guards_the_double_click_runs_ensure_visible_moves_to_a_room_and_moves_in(tmp_path):
    o = run_node(tmp_path, GUARD)
    assert o["guarding"] is True
    assert o["during"]["all"] is True and o["during"]["remeasure"] == 0, "the guard asks for frames until its end"
    assert o["ended"] == {"busy": True, "guarding": False, "remeasure": 1}, "it ends at the frame at or after 380 ms, and the world is measured again once"
    assert o["noGuard"] is False, "a press with a drawer already open begins no guard"
    assert o["duringGuard"] == {"applies": 0, "animating": False}, "nothing is measured while the guard holds"
    assert o["afterGuard"]["remeasure"] == 1 and o["afterGuard"]["right"] == 300 and o["afterGuard"]["animating"] is True, "the refit comes with the frame that ends it"
    assert o["lateMeasure"] is False, "a view that draws no frames ends the guard in a later measure"
    assert o["visible_outside"] == {"animating": True, "following": None}, "a drawer's agent outside the free area is brought into view, with no follow"
    assert o["visible_inside"]["animating"] is False and o["visible_none"]["animating"] is False
    r = o["room"]
    assert r["dur"] == 420 and r["tz"] == r["want"], "a room is framed at the whole step under its fit, over 420 ms"
    assert abs(r["tx"] - r["wantC"]["x"]) < 1e-9 and abs(r["ty"] - r["wantC"]["y"]) < 1e-9
    m = o["moveIn"]
    assert m["first"] == 0.5 and m["rezoom"] == m["level"], "the move-in starts at half the overview's zoom"
    s = o["moveInSeries"]
    assert 0.5 < s["mid"] < 1 and s["end"] == 1 and s["animating"] is False
    assert set(o["moveInReduced"]["scales"]) == {1} and o["moveInReduced"]["animating"] is False, "under reduced motion it jumps"
    assert o["face"]["scale"] == o["face"]["want"] and o["face"]["free"] is True, "a free zoom scales the layer over the placed level"
    assert o["faceSettle"]["level"] == 3 and o["faceSettle"]["scale"] == 1 and o["faceSettle"]["free"] is False
    assert o["settleAt"]["early"] == {"free": True, "animating": False} and o["settleAt"]["animating"] is True and o["settleAt"]["free"] is False
    assert o["sheet"] == {"animating": False, "bottom": 300}, "the phone's sheet moved: the view is kept and only clamped (decision 16)"
    assert o["sheetTop"] is True, "a change of the top inset frames again while not moved"


# ---- 7. the stage's camera hook

STAGE = r"""
let T = 0; const frames = []; const raf = (fn) => { frames.push(fn); return frames.length; }; const caf = () => {};
const tick = (ms) => { T += ms; const run = frames.splice(0); for (const fn of run) fn(T); };
import { createStage } from "@JS@/office/stage.js";
const out = {};
const calls = [];
let moving = false, alive = true, reenter = null, ticks = 0;
const make = (extra = {}) => createStage({
  raf, caf, now: () => T, reduced: () => false, alive: () => alive, makeFigure: (cast) => ({ el: { id: cast.id }, set() {}, setFrame() {} }), place: () => {},
  view: { scale: 2, origin: { x: 0, y: 0 } }, tick: () => { ticks += 1; return false; },
  camera: (a, now) => { calls.push(now); if (reenter) { const f = reenter; reenter = null; f(); } return moving; }, ...extra,
});
const casts = [{ id: "ada", kind: "agent", model: {}, pose: "game", at: { x: 1, y: 1 } }];   // a pose that does not animate (`read` does since WP-IDLE, `sleep` since WP-CHAT)
const stage = make();
stage.sync(casts);
out.afterSync = calls.length;
out.idle = frames.length;
moving = true; stage.glide();
const before = calls.length;
out.scheduled = frames.length;
for (let i = 0; i < 10; i++) tick(16);
out.ran = calls.length - before;
moving = false; tick(16); tick(16);
out.stopped = frames.length;
// not alive: glide schedules nothing
alive = false;
const stage2 = make();
moving = false;
const n = frames.length;
stage2.glide();
out.notAlive = frames.length - n;
alive = true;
// a redraw inside the frame does not run the wander's tick again
frames.length = 0;
const stage3 = make();
stage3.sync(casts);
moving = true; stage3.glide();
reenter = () => { stage3.sync(casts); };
const t0 = ticks;
tick(16);
out.tickInFrame = ticks - t0;
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_stage_runs_the_camera_while_it_moves_and_draws_no_frame_without_a_move(tmp_path):
    o = run_node(tmp_path, STAGE)
    assert o["afterSync"] >= 1, "the camera hook runs when the view settles"
    assert o["idle"] == 0, "a still view with a pose that does not animate schedules no frame"
    assert o["scheduled"] >= 1 and o["ran"] == 10, "glide() draws frames, and the camera runs on each"
    assert o["stopped"] == 0, "the camera says it stopped: its loop stops after one last frame and nothing is scheduled"
    assert o["notAlive"] == 0, "a view not alive draws none"
    assert o["tickInFrame"] == 1, "a redraw inside the camera's hook does not run the wander's tick a second time (review minor 13)"


# ---- 8. the pieces at 1 to 6

PIECES = r"""
import "@FAKE@";
import { artCanvas, rescaleArt, SCALES } from "@JS@/blocks/pixel-art.js";
const buf = { data: new Uint8ClampedArray(4), w: 1, h: 1 };
const paint = () => {};
const out = { scales: [...SCALES] };
const one = artCanvas(buf, 1, { paint }), six = artCanvas(buf, 6, { paint });
out.cls = [one.getAttribute("class"), six.getAttribute("class")];
const c = artCanvas(buf, 2, { paint });
rescaleArt(c, 5);
out.rescaled = c.getAttribute("class");
let thrown = null;
try { rescaleArt(c, 7); } catch (e) { thrown = e.message; }
out.thrown = thrown;
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_piece_is_shown_at_one_to_six_times_and_rescaled_in_place(tmp_path):
    o = run_blocks_node(tmp_path, PIECES)
    assert o["scales"] == [0.5, 1, 2, 3, 4, 5, 6], "1 to 6, and 1/2 for the phone (maintainer, 2026-12-21)"
    assert o["cls"] == ["wb-blk-art is-x1", "wb-blk-art is-x6"]
    assert o["rescaled"] == "wb-blk-art is-x5"
    assert o["thrown"] == "a piece is shown at 1 to 6 times its size"
    css = CSS.read_text(encoding="utf-8")
    for rule in (".wb-blk-art.is-x1 { zoom: 1; }", ".wb-blk-art.is-x5 { zoom: 5; }", ".wb-blk-art.is-x6 { zoom: 6; }"):
        assert rule in css, rule
