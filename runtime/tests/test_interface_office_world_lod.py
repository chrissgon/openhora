"""Tests of the world's level of detail (CITY-WORLD, CW1): `office/world-lod.js`, pure functions with no clock, no storage and no page. The interior level (the desk's 1 and
the phone's 1/2, at any device pixel ratio: R15) and the crossfade's share in log2; the mip a piece is painted at and the class it is shown with, at every level and
ratio (dpr 0.9 equals 1: R3-m3); the label mode's hysteresis; the ground chunks in view; the interiors wanted for mounting (only footprints that meet the free view,
nearest first, capped at 6 on the desk and 3 on the phone) and the 1-lot margin that never mounts; the settle (400 ms, only after a move, the focus kept over a street,
null below the interior level, pinned); the keeping of mounted interiors (least recently wanted out); and a flight's path (log2 zoom, one or three segments,
durations between 420 and 900 ms). Offline: Node only.

CC adds where the camera goes (`reachOf`): inside the plan's extent, holding the view at the lowest level, every building centrable in the free area, and little beyond.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_world_lod.py
"""
from __future__ import annotations

import re

import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node
from test_interface_files import strip_js

SOURCE = st.REPO / "interface" / "js" / "office" / "world-lod.js"


def test_the_level_of_detail_is_pure_and_reads_no_device_ratio_for_the_interior_level():
    text = SOURCE.read_text(encoding="utf-8")
    assert text.splitlines()[0] == "// @ts-check" and not text.startswith("// Ported"), "new code, not a port"
    code = strip_js(text)
    for word in ("Math.random", "Date", "setTimeout", "setInterval", "document", "window", "performance", "localStorage", "devicePixelRatio", "import "):
        assert word not in code, f"world-lod.js holds {word}"
    assert not re.search(r"https?://", text)
    zint = re.search(r"export const zInt = [^\n]*", code)
    assert zint and "dpr" not in zint.group(0), "the interior level takes no ratio (R15)"


LOD = r"""
import { levelsOf, SETTLE_MS, MOUNT_CAP, ASLEEP_MAX, TILE_PX, LOT_PX, zInt, fadeOf, mipOf, labelMode, chunksOf, wantedOf, nearOf, settledOf, keep, flyPath } from "@JS@/office/world-lod.js";
import { cityPlan } from "@JS@/office/city/plan.js";
const out = {};
out.levels = [[...levelsOf("desk")], [...levelsOf("phone")]];
const LEVELS = [1 / 16, 1 / 8, 1 / 4, 1 / 2, 1, 2, 3, 4, 5, 6];   // the mip rule's inputs, the levels under the cameras' lowest included
out.consts = [SETTLE_MS, MOUNT_CAP.desk, MOUNT_CAP.phone, ASLEEP_MAX, TILE_PX, LOT_PX.w, LOT_PX.h];
out.zInt = [zInt("desk"), zInt("phone")];
// the fade at four points for each layout: zero at half the interior level and below, one at it and above, in log2 between
out.fade = {};
for (const layout of ["desk", "phone"]) {
  const z = zInt(layout);
  out.fade[layout] = [z / 4, z / 2, z / Math.pow(2, 0.5), z * 0.75, z, z * 2].map((v) => Math.round(fadeOf(v, layout) * 1e6) / 1e6);
}
// the mip and the class, for every level and ratio
out.mip = {};
for (const dpr of [0.9, 1, 1.25, 2, 3]) out.mip[dpr] = LEVELS.map((p) => { const r = mipOf(p, dpr); return [r.m, r.cls]; });
out.mip4 = [mipOf(1 / 16, 4), mipOf(1 / 2, 4)].map((r) => [r.m, r.cls]);
out.pow2 = []; for (const dpr of [1, 1.25, 2, 3]) for (let p = 0.06; p < 7; p *= 1.07) { const r = mipOf(p, dpr); out.pow2.push([p, dpr, r.m, Math.log2(r.m) % 1 === 0, r.m <= 1, r.m <= 2 * p + 1e-9, r.rest >= 0.5 - 1e-9]); }
out.live = [mipOf(0.3, 1), mipOf(0.3, 2), mipOf(0.7, 1)].map((r) => [r.m, r.cls]);
// the label mode
out.label = [labelMode(0.1, "interior"), labelMode(0.3, "city"), labelMode(0.3, "interior"), labelMode(0.5, "city"), labelMode(0.49, "city"), labelMode(0.25, "interior"), labelMode(0.24, "interior")];
// the chunks: a tile is 512 device pixels at the mip
{
  const view = { x0: 0, y0: 0, x1: 1920, y1: 1080 };
  const c1 = chunksOf(view, 1, 1);
  const c2 = chunksOf(view, 1 / 4, 1);
  const c3 = chunksOf({ x0: -100, y0: -100, x1: 100, y1: 100 }, 1, 1, 1);
  out.chunks = { m1: [c1.m, c1.side, c1.tiles.length, c1.tx0, c1.tx1, c1.ty0, c1.ty1], m4: [c2.m, c2.side, c2.tiles.length], ring: [c3.tiles.length, c3.tx0, c3.tx1], key: c1.tiles[0].key };
  // during a pinch the live zoom picks the mip
  const live = [0.3, 0.45, 0.55, 0.9].map((z) => chunksOf(view, z, 1).m);
  out.liveMips = live;
  // the attached count stays within (view / 512 + 2) squared at the mip of the live zoom, over a pinch from 1/8 to 1
  let worst = 0;
  for (let z = 1 / 8; z <= 1; z *= 1.05) {
    const v = { x0: 3000, y0: 700, x1: 3000 + 1440 / z, y1: 700 + 900 / z };
    const c = chunksOf(v, z, 1);
    const bound = Math.pow((1440 / z / c.side) + 2, 2);
    worst = Math.max(worst, c.tiles.length / bound);
  }
  out.pinchWorst = worst;
}
// the plan the rest is measured on: 12 projects of 4 columns
const plan = cityPlan(Array.from({ length: 12 }, (_, i) => ({ id: "p" + i, cols: 4 })));
const foot = plan.buildings.map((b) => ({ id: b.id, x: b.x, y: b.y, w: b.w, h: b.h }));
const viewOf = (cx, cy, w, h) => ({ x0: cx - w / 2, y0: cy - h / 2, x1: cx + w / 2, y1: cy + h / 2 });
const centreOf = (f) => ({ x: f.x + f.w / 2, y: f.y + f.h / 2 });
const f0 = foot[0], f3 = foot[3];
{
  // wanted: none while the fade is zero; only footprints that meet the free view, nearest first
  const v = viewOf(centreOf(f0).x, centreOf(f0).y, 1920, 1080);
  const w = wantedOf(foot, v, 1, "desk");
  out.wanted = { none: wantedOf(foot, v, 0, "desk"), ids: w, first: w[0] === f0.id, meet: w.every((id) => { const f = foot.find((x) => x.id === id); return f.x < v.x1 && f.x + f.w > v.x0 && f.y < v.y1 && f.y + f.h > v.y0; }) };
  // every footprint in view is returned by a view big enough, up to the cap
  const wide = viewOf(centreOf(f0).x, centreOf(f0).y, 9000, 9000);
  out.cap = [wantedOf(foot, wide, 1, "desk").length, wantedOf(foot, wide, 1, "phone").length, foot.length];
  // 1920 x 1080 desk at z = 1, centred on any building: neighbours stand 384 px apart (CITY-LOOK CC), so up to four of this plan of 4 columns meet it, under the cap
  let most = 0;
  for (const f of foot) { const c = centreOf(f); most = Math.max(most, wantedOf(foot, viewOf(c.x, c.y, 1920, 1080), 1, "desk").length); }
  out.deskMost = most;
  // a wide project's interior is never mounted (2.2 step 3), however near
  const wideFoot = [{ ...f0, wide: true }, ...foot.slice(1)];
  out.wideWanted = wantedOf(wideFoot, viewOf(centreOf(f0).x, centreOf(f0).y, 1920, 1080), 1, "desk");
  // a phone mid-fade at z = 0.3 (390 x 660 CSS px): 4 mounted with the rest facades
  const pv = viewOf(centreOf(f3).x, centreOf(f3).y, 390 / 0.3, 660 / 0.3);
  const inView = foot.filter((f) => f.x < pv.x1 && f.x + f.w > pv.x0 && f.y < pv.y1 && f.y + f.h > pv.y0).length;
  out.phoneRow = { inView, mounted: wantedOf(foot, pv, fadeOf(0.3, "phone"), "phone").length, fade: fadeOf(0.3, "phone") > 0 };
  // the 1-lot margin: near holds buildings outside the view, and wanted never does
  const small = viewOf(centreOf(f0).x, centreOf(f0).y, 800, 500);
  const nearIds = nearOf(foot, small);
  const wantedIds = wantedOf(foot, small, 1, "desk");
  out.near = { near: nearIds.length, wanted: wantedIds.length, superset: wantedIds.every((id) => nearIds.includes(id)), first: nearIds[0] === f0.id };
}
// settled: 400 ms, only after a move, the focus kept over a street, null below the interior level, pinned
{
  const c0 = centreOf(f0), street = { x: c0.x, y: f0.y + f0.h + 50 };
  const base = { restMs: 500, moved: true, z: 1, layout: "desk", centre: c0, buildings: foot, focus: null };
  out.settled = {
    young: settledOf({ ...base, restMs: 399 }),
    old: settledOf({ ...base, restMs: 400 }),
    still: settledOf({ ...base, moved: false, focus: "p9" }),
    street: settledOf({ ...base, centre: street, focus: "p9" }),
    below: settledOf({ ...base, z: 0.5, focus: "p9" }),
    phone: settledOf({ ...base, z: 0.5, layout: "phone" }),
    phoneBelow: settledOf({ ...base, z: 0.25, layout: "phone", focus: "p0" }),
    pinned: settledOf({ ...base, focus: "p9", pinned: true }),
    other: settledOf({ ...base, focus: "p9" }),
    following: settledOf({ ...base, centre: street, focus: "p9", following: "p3" }),
    followingBelow: settledOf({ ...base, z: 0.5, focus: "p9", following: "p3" }),
    followingPinned: settledOf({ ...base, focus: "p9", pinned: true, following: "p3" }),
  };
}
// keep: least recently wanted out
{
  const a = keep([], ["a", "b", "c"]);
  const b = keep(a.recent, ["d", "b"]);
  const c = keep(b.recent, ["e"]);
  out.keep = { a, b, c };
  out.keepCap = keep(["x1", "x2", "x3", "x4", "x5"], ["y"], 2);
}
// flights
{
  const view = { w: 1440, h: 900 };
  const fits = flyPath({ x: 0, y: 0, zoom: 1 / 2 }, { x: 0, y: 0, zoom: 4 }, view, levelsOf("desk"));
  out.fly1 = { segments: fits.segments, points: fits.points.length, dur: fits.dur };
  const near = flyPath({ x: 0, y: 0, zoom: 2 }, { x: 200, y: 0, zoom: 2 }, view, levelsOf("desk"));
  out.fly2 = { segments: near.segments, dur: near.dur };
  // far apart at zoom 2: neither end shows the other, they fit together at a lower level: out, across, in
  const far = flyPath({ x: 0, y: 0, zoom: 2 }, { x: 3600, y: 1200, zoom: 2 }, view, levelsOf("desk"));
  out.fly3 = { segments: far.segments, zm: far.zm, zooms: far.points.map((p) => p.zoom), us: far.points.map((p) => Math.round(p.u * 1000) / 1000), dur: far.dur, ends: [far.points[0].x, far.points[3].x, far.points[2].x, far.points[1].x] };
  // both ends fit only at zm: from a building to the next across the plan
  const a = centreOf(f0), b = centreOf(foot[5]);
  const p = flyPath({ x: a.x, y: a.y, zoom: 1 }, { x: b.x, y: b.y, zoom: 1 }, view, levelsOf("desk"));
  out.fly4 = { segments: p.segments, zm: p.zm, dist: Math.hypot(a.x - b.x, a.y - b.y) };
  // durations always in [420, 900]
  const durs = [];
  let under = 0;
  // a flight never goes under the lowest level it is given, whichever end it starts from (the camera gives it the levels its view can use)
  for (const given of [levelsOf("desk"), levelsOf("phone"), levelsOf("desk").slice(1)]) {
    for (const z0 of given) for (const z1 of given) for (const d of [0, 100, 2000, 20000]) {
      const f = flyPath({ x: 0, y: 0, zoom: z0 }, { x: d, y: d / 2, zoom: z1 }, view, given);
      durs.push(f.dur);
      for (const q of f.points) if (q.zoom < given[0] - 1e-9) under += 1;
    }
  }
  out.under = under;
  out.durs = [Math.min(...durs), Math.max(...durs)];
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_interior_level_the_fade_and_the_mip_follow_the_levels_and_the_ratio(tmp_path):
    o = run_node(tmp_path, LOD)
    assert o["levels"] == [[0.5, 1, 2, 3, 4, 5, 6], [0.25, 0.5, 1, 2, 3, 4, 5, 6]], "the levels of the desk and of the phone (CITY-LOOK 6)"
    assert o["consts"] == [400, 6, 3, 3, 512, 1152, 592]
    assert o["zInt"] == [1, 0.5], "`zInt` is 1 on the desk and 1/2 on the phone, whatever the ratio (R15)"
    assert o["fade"]["desk"] == [0, 0, 0.5, 0.584963, 1, 1] and o["fade"]["phone"] == [0, 0, 0.5, 0.584963, 1, 1], "the fade in log2: 0 at half the interior level, 1 at it"
    ref = o["mip"]["1"]
    assert ref == [[0.0625, "is-x1"], [0.125, "is-x1"], [0.25, "is-x1"], [0.5, "is-x1"], [1, "is-x1"], [1, "is-x2"], [1, "is-x3"], [1, "is-x4"], [1, "is-x5"], [1, "is-x6"]]
    assert o["mip"]["0.9"] == ref, "a browser zoom under 100 % does not drop an octave (R3-m3)"
    assert o["mip"]["1.25"] == [[0.0625, "is-x1"], [0.125, "is-x1"], [0.25, "is-x1"], [0.5, "is-x1"], [1, "is-x1"], [1, "is-x2"], [1, "is-x3"], [1, "is-x4"], [1, "is-x5"], [1, "is-x6"]], "at 1.25, 1/2 still has a whole pixel to the pixel"
    assert o["mip"]["2"] == [[0.125, "is-xhalf"], [0.25, "is-xhalf"], [0.5, "is-xhalf"], [1, "is-xhalf"], [1, "is-x1"], [1, "is-x2"], [1, "is-x3"], [1, "is-x4"], [1, "is-x5"], [1, "is-x6"]]
    assert o["mip"]["3"] == [[0.125, "is-xhalf"], [0.25, "is-xhalf"], [0.5, "is-xhalf"], [1, "is-xhalf"], [1, "is-x1"], [1, "is-x2"], [1, "is-x3"], [1, "is-x4"], [1, "is-x5"], [1, "is-x6"]]
    assert o["mip4"] == [[0.125, "is-xhalf"], [1, "is-xhalf"]], "a piece is never shown below half a pixel to the pixel, even at a ratio of 4"
    assert o["live"] == [[0.25, "is-x1"], [0.5, "is-x1"], [0.5, "is-x1"]], "a live zoom during a pinch picks its mip the same way"
    assert o["pow2"] and all(row[3] and row[4] and row[5] and row[6] for row in o["pow2"]), "Z1: the mip is a power of two, at most 1, at most twice the placed level, so a piece is never shown below half a pixel to the pixel"
    assert o["label"] == ["city", "city", "interior", "interior", "city", "interior", "city"], "interior labels on at 0.5, off under 0.25, kept between"


@needs_node
def test_the_chunks_are_tiles_of_512_device_pixels_at_the_mip(tmp_path):
    o = run_node(tmp_path, LOD)
    c = o["chunks"]
    assert c["m1"][:2] == [1, 512], "at the mip 1 a tile covers 512 world px"
    assert c["m1"][2] == 12 and c["m1"][3:] == [0, 3, 0, 2], "1920 by 1080 meets 4 by 3 tiles"
    assert c["m4"][:2] == [0.25, 2048] and c["m4"][2] == 1, "at 1/4 a tile covers 2048 world px"
    assert c["ring"][0] == 16 and c["ring"][1:] == [-2, 1], "a ring of 1 grows the set by a tile on each side"
    assert c["key"] == "0,0,1"
    assert o["liveMips"] == [0.25, 0.25, 0.5, 0.5], "the live zoom's mip"
    assert o["pinchWorst"] <= 1, "the attached tile count stays within (view / 512 + 2) squared during a pinch"


@needs_node
def test_the_interiors_wanted_are_in_view_nearest_first_and_capped(tmp_path):
    o = run_node(tmp_path, LOD)
    w = o["wanted"]
    assert w["none"] == [] and w["first"] is True and w["meet"] is True and 1 <= len(w["ids"]) <= 6, "none while the fade is 0; else the footprints that meet the free view, nearest first"
    assert o["cap"][0] == 6 and o["cap"][1] == 3 and o["cap"][2] == 12, "at most 6 on the desk and 3 on the phone, beyond them facades"
    assert o["deskMost"] == 4, "a 1920 by 1080 view (the whole screen, not the free area) at the interior level meets at most 4 footprints of this plan (two neighbours of each row of a pair), under the cap of 6"
    assert "p0" not in o["wideWanted"] and len(o["wideWanted"]) >= 1, "a wide project is never wanted for mounting"
    r = o["phoneRow"]
    assert r["fade"] is True and r["inView"] >= 2 and r["mounted"] == min(3, r["inView"]), "a phone mid-fade at z = 0.3 mounts what it sees up to 3 (the cap of 3 is pinned by the wide view above, R2-M6)"
    n = o["near"]
    assert n["near"] > n["wanted"] and n["superset"] is True and n["first"] is True, "the 1-lot margin adds buildings that are prefetched and never mounted"


@needs_node
def test_the_settle_reads_the_focus_only_after_a_move_and_keeps_it_over_a_street(tmp_path):
    o = run_node(tmp_path, LOD)
    s = o["settled"]
    assert s["young"]["settled"] is False and s["young"]["read"] is False, "not settled before 400 ms"
    assert s["old"] == {"settled": True, "read": True, "focus": "p0"}, "settled at 400 ms: the centre is in a building, which becomes the focus"
    assert s["still"] == {"settled": True, "read": False, "focus": "p9"}, "a settle with no move changes nothing (R2-M5)"
    assert s["street"] == {"settled": True, "read": True, "focus": "p9"}, "over a street, a yard or a garden the focus is kept"
    assert s["below"] == {"settled": True, "read": True, "focus": None}, "below the interior level the focus is null"
    assert s["phone"]["focus"] == "p0" and s["phoneBelow"]["focus"] is None, "the phone's interior level is 1/2"
    assert s["pinned"] == {"settled": True, "read": True, "focus": "p9"}, "pinned: a pan changes nothing"
    assert s["other"]["focus"] == "p0"
    assert s["following"]["focus"] == "p3" and s["followingBelow"]["focus"] == "p3", "while following an agent the focus is that agent's building, wherever the centre is (6.2)"
    assert s["followingPinned"]["focus"] == "p9", "a pinned overlay still changes nothing"


@needs_node
def test_keeping_the_mounted_interiors_drops_the_least_recently_wanted(tmp_path):
    o = run_node(tmp_path, LOD)
    k = o["keep"]
    assert k["a"] == {"recent": ["a", "b", "c"], "awake": ["a", "b", "c"], "asleep": [], "dispose": []}
    assert k["b"]["awake"] == ["d", "b"] and k["b"]["asleep"] == ["a", "c"] and k["b"]["dispose"] == [] and k["b"]["recent"] == ["d", "b", "a", "c"]
    assert k["c"]["awake"] == ["e"] and k["c"]["asleep"] == ["d", "b", "a"] and k["c"]["dispose"] == ["c"], "up to 3 stay asleep, the least recently wanted is disposed"
    assert o["keepCap"]["asleep"] == ["x1", "x2"] and o["keepCap"]["dispose"] == ["x3", "x4", "x5"]


@needs_node
def test_a_flight_interpolates_the_zoom_in_log2_and_goes_out_across_and_in_when_the_ends_fit_only_lower(tmp_path):
    o = run_node(tmp_path, LOD)
    a = o["fly1"]
    assert a["segments"] == 1 and a["points"] == 2, "one segment from 1/2 to 4 (the log midpoint is checked through the camera, in test_interface_office_camera_world.py)"
    assert 420 <= a["dur"] <= 900
    assert o["fly2"]["segments"] == 1, "two close ends that both show each other are one segment"
    f = o["fly3"]
    assert f["segments"] == 3 and f["zm"] < 2 and f["zooms"] == [2, f["zm"], f["zm"], 2], "far ends: out to a common level, across, in"
    assert f["us"][0] == 0 and f["us"][3] == 1 and f["us"][0] < f["us"][1] < f["us"][2] < f["us"][3], "the shares of the time rise"
    assert f["ends"] == [0, 3600, 3600, 0], "the pan happens at the common level"
    assert 420 <= f["dur"] <= 900
    assert o["fly4"]["segments"] == 3 and o["fly4"]["zm"] < 1, "from a building to another across the plan at 1"
    assert o["durs"] == [420, 900], "durations stay within [420, 900] ms, and both ends are reached"
    assert o["under"] == 0, "no point of a flight is under the lowest level it was given"


# --- CC: where the camera goes ----------------------------------------------------------------------------------------------------------------------------------

REACH = r"""
import { levelsOf, reachOf, REACH_MARGIN } from "@JS@/office/world-lod.js";
import { cityPlan } from "@JS@/office/city/plan.js";
import { blockDecor } from "@JS@/office/city/compose.js";
const DESK = { top: 80, right: 60, bottom: 60, left: 354 }, PHONE = { top: 128, right: 0, bottom: 8, left: 0 };
const SIZES = [["desk", 1024, 640], ["desk", 1280, 720], ["desk", 1440, 900], ["desk", 1920, 1080], ["desk", 2560, 1440], ["phone", 390, 760], ["phone", 820, 1180], ["phone", 880, 1440], ["phone", 899, 2160]];
const COLS = [4, 3, 3, 5, 3, 4, 3, 3, 6, 3, 4, 3];
const list = (n, cols) => Array.from({ length: n }, (_, i) => ({ id: "p" + i, cols: cols(i), floors: 1 + i % 4 }));
const lowest = (box, w, h, levels) => levels.find((l) => w / l <= box.w + 1e-6 && h / l <= box.h + 1e-6);
const bad = [];
let seen = 0;
/** the most a size falls short of centring a building, world px */
const most = {};
for (const n of [0, 1, 3, 20, 60]) for (const [mix, cols] of [["threes", () => 3], ["mixed", (i) => COLS[i % COLS.length]], ["wide", () => 14]]) {
  const plan = cityPlan(list(n, cols)), e = plan.extent;
  for (const [layout, w, h] of SIZES) {
    const levels = levelsOf(layout), lo = lowest(e, w, h, levels), r = reachOf(plan, { w, h }, levels), ins = layout === "desk" ? DESK : PHONE;
    const at = `${mix} ${n} ${layout} ${w}x${h}`;
    seen++;
    if (!(r.x >= e.x && r.y >= e.y && r.x + r.w <= e.x + e.w && r.y + r.h <= e.y + e.h)) bad.push([at, "past the extent", r, e]);
    if (!(r.w >= w / lo - 1e-6 && r.h >= h / lo - 1e-6)) bad.push([at, "does not hold the view", r]);
    if (lowest(r, w, h, levels) !== lo) bad.push([at, "the lowest level changes", r]);
    for (const f of plan.buildings) {
      // the camera that brings the building's centre to the middle of the free area
      const x = f.x + f.w / 2 - (ins.left - ins.right) / 2 / lo, y = f.y + f.h / 2 - (ins.top - ins.bottom) / 2 / lo;
      const short = { west: r.x + w / lo / 2 - x, east: x - (r.x + r.w - w / lo / 2), north: r.y + h / lo / 2 - y, south: y - (r.y + r.h - h / lo / 2) };
      const edge = { west: r.x === e.x, east: r.x + r.w === e.x + e.w, north: r.y === e.y, south: r.y + r.h === e.y + e.h };
      // the plan's extent may end the camera first: then only there, over the first row or under the last, and the building's centre still stands in the free area
      for (const side of Object.keys(short)) if (short[side] > 1e-6) {
        const k = `${w}x${h} ${side}`;
        most[k] = Math.max(most[k] ?? 0, Math.round(short[side]));
        if (!(edge[side] && short[side] * lo < (h - ins.top - ins.bottom) / 2)) bad.push([at, "a building the camera cannot centre", f.id, side, short[side], r]);
      }
    }
  }
}
// three projects on the usual desk: little beyond the buildings
const small = [() => 3, (i) => [4, 3, 3][i]].map((cols) => reachOf(cityPlan(list(3, cols)), { w: 1440, h: 900 }, levelsOf("desk")));
// there is water to see: a lake, or the square's block with its fountain
const dry = [];
for (const [mix, cols] of [["threes", () => 3], ["fours", () => 4], ["fives", () => 5], ["eights", () => 8], ["thirteens", () => 13], ["mixed", (i) => COLS[i % COLS.length]]]) for (let n = 1; n <= 20; n++) {
  const plan = cityPlan(list(n, cols)), r = reachOf(plan, { w: 1440, h: 900 }, levelsOf("desk"));
  const inside = (x, y) => x > r.x && x < r.x + r.w && y > r.y && y < r.y + r.h;
  const water = plan.blocks.filter((q) => q.x < r.x + r.w && q.x + q.w > r.x && q.y < r.y + r.h && q.y + q.h > r.y)
    .some((q) => (q.kind === "square" && inside(q.x + q.w / 2, q.y + q.h / 2)) || blockDecor(plan, q.b, null).features.some((f) => f.f === "pond" && f.parts.some(([x, y]) => inside(x, y))));
  if (!water) dry.push([mix, n]);
}
console.log(JSON.stringify({ margin: REACH_MARGIN, seen, bad: bad.slice(0, 5), count: bad.length, most, small, dry }));
"""


@needs_node
def test_the_camera_reaches_every_building_and_little_beyond(tmp_path):
    """CC: the camera's bounds are the box of the buildings' centres, half a view and a margin around it, never past the plan's extent. The extent wins: where it ends
    before a building reaches the middle of the free area (tall windows on the phone's layout, the first and the last rows), the camera stops at it, with the building in view."""
    o = run_node(tmp_path, REACH)
    assert o["margin"] == 368 and o["seen"] == 5 * 3 * 9, o["seen"]
    assert o["count"] == 0, o["bad"]
    # tall phone layouts only, at 1/4: 24, 154 and 514 CSS px over the first row, 18 and 378 under the last
    assert o["most"] == {"820x1180 north": 96, "880x1440 north": 616, "880x1440 south": 72, "899x2160 north": 2056, "899x2160 south": 1512}, o["most"]
    for r in o["small"]:
        assert r["w"] <= 4800 and r["h"] <= 3300, f"three projects at 1440 x 900: {r}"
    assert o["dry"] == [], "a lake or the square's fountain is inside the reach"


# --- CC: what the overview frames -------------------------------------------------------------------------------------------------------------------------------

OVERVIEW = r"""
import { OVERVIEW_SEEN, overviewOf } from "@JS@/office/world-lod.js";
import { cityPlan } from "@JS@/office/city/plan.js";
const COLS = [4, 3, 3, 5, 3, 4, 3, 3, 6, 3, 4, 3];
const box = (all) => { const x = Math.min(...all.map((f) => f.x)), y = Math.min(...all.map((f) => f.y)); return { x, y, w: Math.max(...all.map((f) => f.x + f.w)) - x, h: Math.max(...all.map((f) => f.y + f.h)) - y }; };
/** the share of a building inside a free area centred on a box */
const share = (f, b, free) => Math.max(0, Math.min(f.x + f.w, b.x + b.w / 2 + free.w / 2) - Math.max(f.x, b.x + b.w / 2 - free.w / 2))
  * Math.max(0, Math.min(f.y + f.h, b.y + b.h / 2 + free.h / 2) - Math.max(f.y, b.y + b.h / 2 - free.h / 2)) / (f.w * f.h);
const bad = [], lengths = new Set();
for (const n of [1, 2, 3, 6, 20]) for (const [mix, cols] of [["threes", () => 3], ["mixed", (i) => COLS[i % COLS.length]], ["wide", () => 14]]) {
  const plan = cityPlan(Array.from({ length: n }, (_, i) => ({ id: "p" + i, cols: cols(i), floors: 1 + i % 4 })));
  for (const free of [{ w: 2052, h: 1520 }, { w: 3012, h: 1880 }, { w: 1560, h: 2496 }, { w: 1180, h: 640 }, { w: 3000, h: 300 }, { w: 200, h: 100 }]) {
    const got = overviewOf(plan, free), all = plan.buildings, at = `${mix} ${n} ${free.w}x${free.h}`;
    // the longest run with that box: a later building may stand inside the box of the earlier ones
    const k = all.map((_, i) => i + 1).findLast((i) => JSON.stringify(box(all.slice(0, i))) === JSON.stringify(got));
    if (k === undefined) { bad.push([at, "not the box of a run of first buildings", got]); continue; }
    lengths.add(k);
    if (k > 1 && !all.slice(0, k).every((f) => share(f, got, free) >= OVERVIEW_SEEN - 1e-9)) bad.push([at, "a building of the run is less than half seen", k]);
    if (k < all.length && all.slice(0, k + 1).every((f) => share(f, box(all.slice(0, k + 1)), free) >= OVERVIEW_SEEN - 1e-9)) bad.push([at, "one more would still be half seen", k]);
  }
}
const one = cityPlan([{ id: "a", cols: 3 }, { id: "b", cols: 3 }]), none = cityPlan([]);
const first = { x: one.buildings[0].x, y: one.buildings[0].y, w: one.buildings[0].w, h: one.buildings[0].h };
console.log(JSON.stringify({ seen: OVERVIEW_SEEN, bad, lengths: lengths.size, small: overviewOf(one, { w: 100, h: 100 }), first, none: overviewOf(none, { w: 2000, h: 1500 }), home: none.home }));
"""


@needs_node
def test_the_overview_frames_the_longest_run_of_first_projects_each_at_least_half_seen(tmp_path):
    o = run_node(tmp_path, OVERVIEW)
    assert o["seen"] == 0.5 and o["bad"] == [], o["bad"][:6]
    assert o["lengths"] >= 4, "runs of several lengths were visited"
    assert o["small"] == o["first"], "a free area too small for the first building still frames it"
    assert o["none"] == o["home"], "with no project, the plan's home"
