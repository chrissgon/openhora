"""Tests of the office's building layout (WP-1b): the ported room builders of Habblaud carry their notice, `planBuilding` puts the fixed rooms and the
areas in their slots, one row of up to four desks per area room (decision 8 of 2026-12-21), every desk, idle spot, board and the Reception desk is reachable
from the corridor, removed desks take their furniture, the break room holds the kitchen counter, and the modules are pure. No browser and no service: the
pure modules run under node (the harness of the office's tests).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_building.py
"""
from __future__ import annotations

import re

import pytest

import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node

BUILDING = st.REPO / "interface" / "js" / "office" / "building"
PORTED = ["builder.js", "constants.js", "core.js", "corridor.js", "geometry.js", "room.js", "types.js"]

SCRIPT = r"""
import { planBuilding } from "@JS@/office/building/plan.js";

const out = { errors: [] };
async function section(name, fn) {
  try { out[name] = await fn(); } catch (e) { out.errors.push(`${name}: ${e && e.stack}`); }
}
const rooms = (plan) => plan.rooms.map((r) => ({ role: r.role, key: r.key, rect: r.layout.rect, lit: r.lit, marker: r.marker, desks: r.desks.length }));

await section("three", () => {
  const plan = planBuilding([{ key: "design", desks: 1 }, { key: "engineering", desks: 2 }, { key: "marketing", desks: 4 }]);
  const inside = (spot, rect) => spot.tx >= rect.x && spot.ty >= rect.y && spot.tx < rect.x + rect.w && spot.ty < rect.y + rect.h;
  const areaRooms = plan.rooms.filter((r) => r.role === "area");
  return {
    cols: plan.cols, w: plan.w, h: plan.h, rooms: rooms(plan),
    allInside: areaRooms.every((r) => r.desks.every((d) => inside(d, r.layout.rect))),
    rows: areaRooms.map((r) => [...new Set(r.desks.map((d) => d.ty))].length),
    columns: areaRooms.map((r) => new Set(r.desks.map((d) => d.tx)).size),
    deskKinds: areaRooms.map((r) => r.layout.furniture.filter((f) => f.kind === "desk").length),
    islandPieces: areaRooms.map((r) => r.layout.furniture.filter((f) => f.kind === "desk_back" || f.kind === "office_chair_front").length),
    boards: areaRooms.map((r) => r.board && r.board.kind),
    px: plan.rooms.map((r) => r.px),
    receptionDesk: plan.receptionDesk,
  };
});

await section("empty", () => {
  const plan = planBuilding([]);
  return { cols: plan.cols, rooms: rooms(plan).filter((r) => r.role === "area") };
});

function reach(plan) {
  const { w, h, cells } = plan.cells;
  const start = { x: Math.floor(w / 2), y: 14 };
  const seen = new Uint8Array(w * h);
  const queue = [start];
  seen[start.y * w + start.x] = 1;
  while (queue.length) {
    const { x, y } = queue.shift();
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const nx = x + dx, ny = y + dy;
      if (nx < 0 || ny < 0 || nx >= w || ny >= h || seen[ny * w + nx] || cells[ny * w + nx] === 0) continue;
      seen[ny * w + nx] = 1;
      queue.push({ x: nx, y: ny });
    }
  }
  const ok = (tx, ty) => seen[ty * w + tx] === 1;
  const misses = [];
  for (const r of plan.rooms) {
    for (const d of r.desks) if (!ok(d.tx, d.ty)) misses.push(`desk ${d.id}`);
    if (r.board && !ok(r.board.tx, r.board.ty)) misses.push(`board ${r.board.id}`);
  }
  for (const s of plan.idle) if (!ok(s.tx, s.ty)) misses.push(`idle ${s.id}`);
  const rd = plan.rooms[0].layout.furniture.find((f) => f.kind === "reception_desk");
  if (!ok(rd.tx + 1, rd.ty + 1)) misses.push("reception desk front");
  return { start: cells[start.y * w + start.x], misses };
}

await section("reach", () => {
  const res = {};
  for (const n of [0, 1, 3, 7]) {
    const areas = Array.from({ length: n }, (_, i) => ({ key: `area-${i}`, desks: (i % 4) + 1 }));
    res[n] = reach(planBuilding(areas));
  }
  return res;
});

await section("removed", () => {
  const plan = planBuilding([{ key: "design", desks: 1 }, { key: "ops", desks: 0 }, { key: "full", desks: 9 }]);
  const [design, ops, full] = plan.rooms.filter((r) => r.role === "area");
  const summary = (r) => ({
    deskSpots: r.layout.spots.filter((s) => s.kind === "desk").length,
    desks: r.layout.furniture.filter((f) => f.kind === "desk").length,
    chairs: r.layout.furniture.filter((f) => f.kind === "office_chair").length,
    dangling: r.layout.spots.filter((s) => s.kind === "desk" && !r.layout.furniture.some((f) => f.id === s.furnitureId) ).length,
    lit: r.lit,
  });
  const again = planBuilding([{ key: "design", desks: 1 }, { key: "ops", desks: 0 }, { key: "full", desks: 9 }]);
  return {
    design: summary(design), ops: summary(ops), full: summary(full),
    same: JSON.stringify(plan.rooms.map((r) => r.layout)) === JSON.stringify(again.rooms.map((r) => r.layout)),
    sameKey: plan.key === again.key,
  };
});

await section("break", () => {
  const plan = planBuilding([{ key: "design", desks: 1 }]);
  const lounge = plan.rooms.find((r) => r.role === "break").layout;
  const count = (kind) => lounge.furniture.filter((f) => f.kind === kind).length;
  return {
    arcade: count("arcade"), bookshelf: count("bookshelf"), binder: count("binder_shelf"),
    fridge: count("fridge"), sink: count("counter_sink"), coffee: count("coffee_machine"), counter: count("counter"),
    idle: plan.idle.length, idleKinds: [...new Set(plan.idle.map((s) => s.kind))].sort(),
  };
});

console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def got(tmp_path_factory):
    result = run_node(tmp_path_factory.mktemp("office-building"), SCRIPT)
    assert result["errors"] == [], "\n".join(result["errors"])
    return result


def test_every_ported_building_file_carries_its_notice():
    portuguese = re.compile(r"[\u00e3\u00f5\u00e7\u00c3\u00d5\u00c7]|(?<!\w)(?:n\u00e3o|voc\u00ea|is" + "so|p" + r"ra|est\u00e1|tamb\u00e9m)(?!\w)", re.IGNORECASE)
    for name in PORTED:
        path = BUILDING / name
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        assert lines[0] == "// @ts-check", name
        assert lines[1].startswith("// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/") and "MIT License, Copyright (c) 2026" in lines[1], name
        assert "validate: allow english-only" in lines[1], name
        assert lines[2].startswith("// Changes: TypeScript types moved into JSDoc, comments translated to English"), name
        for needle in ("// MIT License", "Permission is hereby granted, free of charge", "The above copyright notice and this permission notice shall be included in all",
                       'THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND', "// SOFTWARE."):
            assert any(needle in line for line in lines), f"{name}: {needle}"
        assert not re.search(r"https?://", text), f"{name} names a host: the source is named, never linked"
        body = [line for line in lines if "validate: allow english-only" not in line]
        assert not any(portuguese.search(line) for line in body), f"{name} holds Portuguese"
        assert not re.search(r"[\xe0-\xff]", "\n".join(body)), f"{name} holds an accented letter outside the copyright holder's name"
    for name in ("rooms.js", "cells.js", "plan.js"):
        lines = (BUILDING / name).read_text(encoding="utf-8").splitlines()
        assert lines[0] == "// @ts-check" and lines[1].startswith("// ") and "Ported from" not in lines[1], f"{name} is new code, with no port header"


@needs_node
def test_the_plan_puts_the_fixed_rooms_and_the_areas_in_their_slots(got):
    t = got["three"]
    assert (t["cols"], t["w"], t["h"]) == (4, 1024, 464)
    rects = {(r["role"], r["key"]): (r["rect"]["x"], r["rect"]["y"], r["rect"]["w"], r["rect"]["h"]) for r in t["rooms"]}
    assert rects[("reception", "reception")] == (0, 0, 16, 12)
    assert [rects[k] for k in (("archive", None), ("control", None), ("break", None))] == [(0, 17, 16, 12), (16, 0, 16, 12), (16, 17, 16, 12)]
    assert rects[("area", "design")] == (32, 0, 16, 12) and rects[("area", "engineering")] == (32, 17, 16, 12) and rects[("area", "marketing")] == (48, 0, 16, 12)
    assert rects[("corridor", None)] == (0, 12, 64, 5)
    assert [r["desks"] for r in t["rooms"] if r["role"] == "area"] == [1, 2, 4, 0]  # the last is the unused slot (WP-1e)
    assert t["allInside"] is True
    assert t["rows"] == [1, 1, 1, 0], "the desk spots of each area room share one row (decision 8)"
    assert t["columns"] == [1, 2, 4, 0], "marketing's four desks have four different columns"
    assert t["deskKinds"] == [1, 2, 4, 0] and t["islandPieces"] == [0, 0, 0, 0], "Habblaud's island of desks is gone"
    assert all(b == "whiteboard" for b in t["boards"])
    assert t["px"][0] == {"x": 0, "y": 0, "w": 256, "h": 192}
    assert 0 < t["receptionDesk"]["x"] < 256 and 0 < t["receptionDesk"]["y"] < 192


@needs_node
def test_a_building_with_no_area_has_two_dark_rooms_with_markers(got):
    e = got["empty"]
    assert e["cols"] == 3 and len(e["rooms"]) == 2
    for r in e["rooms"]:
        assert r["lit"] is False and r["desks"] == 0 and r["key"] is None
        assert r["marker"] is not None and set(r["marker"]) == {"x", "y"}


@needs_node
def test_every_seat_and_spot_reaches_its_rooms_door_and_the_corridor(got):
    for n, res in got["reach"].items():
        assert res["start"] != 0, f"{n} areas: the corridor's middle cell is free"
        assert res["misses"] == [], f"{n} areas: {res['misses']}"


@needs_node
def test_removed_desks_take_their_furniture_and_the_plan_is_deterministic(got):
    r = got["removed"]
    assert r["design"] == {"deskSpots": 1, "desks": 1, "chairs": 1, "dangling": 0, "lit": True}
    assert r["ops"]["deskSpots"] == 0 and r["ops"]["desks"] == 0 and r["ops"]["chairs"] == 0 and r["ops"]["lit"] is False
    assert r["full"]["deskSpots"] == 4 and r["full"]["desks"] == 4 and r["full"]["chairs"] == 4, "more than four desks is four"
    assert r["same"] is True and r["sameKey"] is True


@needs_node
def test_the_break_room_holds_the_counter_and_no_arcade(got):
    b = got["break"]
    assert b["arcade"] == 0 and b["bookshelf"] == 0 and b["binder"] == 0
    assert (b["fridge"], b["sink"], b["coffee"], b["counter"]) == (1, 1, 2, 1)
    assert b["idle"] == 44, b["idleKinds"]
    assert b["idleKinds"] == ["stand"], "the plan's idle spots are the homes of the idle figures (WP-IDLE); the objects are the idle life's own spots (idle-spots.js)"


def test_the_building_modules_are_pure():
    for path in sorted(BUILDING.glob("*.js")):
        text = path.read_text(encoding="utf-8")
        code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("//"))
        for banned in ("document", "window.", "fetch", "setInterval", "setTimeout"):
            assert banned not in code, f"{path.name} names {banned}"
        for line in code.splitlines():
            m = re.match(r"\s*import .* from [\"'](.+?)[\"']", line)
            if m:
                assert not re.search(r"/(app|screens|blocks)/", m.group(1)), f"{path.name} imports {m.group(1)}"
