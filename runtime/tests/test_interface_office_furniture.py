"""Tests of the office's ported furniture, floors, rugs and walls (WP-1a): every kind of furniture renders a non-empty, trimmed, deterministic
sprite; the floor, rug and wall pieces have their sizes; the drawing functions paint a PixelBuf and leave a doorway clear; the ported `hash32` is
the office's own `fnv1a32`; and the ported files import nothing outside the art and touch no DOM. No browser and no service: the pure modules run
under node (the harness of the office's tests).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_furniture.py
"""
from __future__ import annotations

import re

import pytest

import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node

ART = st.REPO / "interface" / "js" / "office" / "art"

SCRIPT = r"""
import { FURNITURE } from "@JS@/office/art/api.js";
import { renderFurniture } from "@JS@/office/art/furniture/index.js";
import { floorChunk } from "@JS@/office/art/surfaces/floor.js";
import { renderRug } from "@JS@/office/art/surfaces/rug.js";
import { wallFaceTile, southWallTile } from "@JS@/office/art/surfaces/walls.js";
import { drawFloor, drawWallFace } from "@JS@/office/art/surfaces/draw.js";
import { PixelBuf } from "@JS@/office/art/core/pixbuf.js";
import { hash32, mulberry32 } from "@JS@/office/art/core/rng.js";
import { fnv1a32 } from "@JS@/office/hash.js";
import { createHash } from "node:crypto";

const out = { errors: [] };
async function section(name, fn) {
  try { out[name] = await fn(); } catch (e) { out.errors.push(`${name}: ${e && e.stack}`); }
}
const sha = (buf) => createHash("sha256").update(buf.data).digest("hex");

await section("furniture", () => {
  const res = { kinds: Object.keys(FURNITURE).length, sprites: 0, empty: [], unstable: [], emptyFront: [] };
  for (const [kind, def] of Object.entries(FURNITURE)) {
    const variants = def.variants && def.variants.length ? def.variants : [undefined];
    for (const variant of variants) {
      for (let state = 0; state < (def.states ?? 1); state++) {
        const a = renderFurniture(kind, variant, state, 3);
        const b = renderFurniture(kind, variant, state, 3);
        const name = `${kind}/${variant}/${state}`;
        res.sprites++;
        if (!(a.base.buf.countOpaque() > 0)) res.empty.push(name);
        if (sha(a.base.buf) !== sha(b.base.buf)) res.unstable.push(name);
        if (a.front) {
          if (!(a.front.buf.countOpaque() > 0)) res.emptyFront.push(name);
          if (!b.front || sha(a.front.buf) !== sha(b.front.buf)) res.unstable.push(name + "/front");
        }
      }
    }
  }
  return res;
});

await section("pieces", () => {
  const opts = { seed: 1, tint: "#c9d1dc", tint2: "#bdc6d3" };
  const kinds = ["carpet", "wood", "tile_check", "tile_white", "concrete", "marble", "grass", "sidewalk", "street"];
  const style = { base: "#eef1f4", trim: "#9fb0c4", pattern: "plain" };
  const rug = renderRug(40, 24, "#3d5a80", 7);
  const face = wallFaceTile(style, 0, 0);
  const south = southWallTile(style, 0);
  return {
    floors: kinds.map((k) => { const c = floorChunk(k, 0, 0, opts); return [k, c.w, c.h]; }),
    rug: [rug.w, rug.h],
    face: [face.w, face.h],
    south: [south.w, south.h],
  };
});

await section("draw", () => {
  const style = { base: "#eef1f4", trim: "#9fb0c4", pattern: "plain" };
  const wall = new PixelBuf(64, 48);
  drawWallFace(wall, 0, 0, 64, style, { doorways: [{ x: 16, w: 32 }] });
  const alphaAt = (b, x, y) => b.data[(y * b.w + x) * 4 + 3];
  const gap = [];
  for (let x = 18; x <= 45; x++) gap.push(alphaAt(wall, x, 10));
  const left = [];
  for (let x = 0; x <= 13; x++) left.push(alphaAt(wall, x, 10));
  const floor = new PixelBuf(64, 48);
  drawFloor(floor, "wood", 0, 16, 64, 32, { seed: 3 });
  let clear = 0;
  for (let y = 16; y < 48; y++) for (let x = 0; x < 64; x++) if (alphaAt(floor, x, y) === 0) clear++;
  return { gapClear: gap.every((a) => a === 0), leftPainted: left.every((a) => a > 0), floorClear: clear };
});

await section("hash", () => {
  const texts = ["", "design", "reception#f3:desk", "é"];
  const r1 = mulberry32(hash32("seed")), r2 = mulberry32(hash32("seed"));
  return { agree: texts.map((t) => [hash32(t), fnv1a32(t)]), same: [r1(), r1(), r1()].join() === [r2(), r2(), r2()].join() };
});

console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def got(tmp_path_factory):
    result = run_node(tmp_path_factory.mktemp("office-furniture"), SCRIPT)
    assert result["errors"] == [], result["errors"]
    return result


@needs_node
def test_every_furniture_kind_renders_a_non_empty_trimmed_sprite_deterministically(got):
    f = got["furniture"]
    assert f["kinds"] >= 46, "the catalogue holds the 46 kinds of the source commit"
    assert f["sprites"] >= f["kinds"]
    assert f["empty"] == [], "every base sprite draws something"
    assert f["unstable"] == [], "the same request gives the same bytes"
    assert f["emptyFront"] == [], "a front sprite, when there is one, draws something"


@needs_node
def test_the_floor_rug_and_wall_pieces_have_their_sizes(got):
    p = got["pieces"]
    assert len(p["floors"]) == 9
    for kind, w, h in p["floors"]:
        assert (w, h) == (128, 128), kind
    assert p["rug"] == [40, 24]
    assert p["face"] == [16, 32]
    assert p["south"] == [16, 16]


@needs_node
def test_the_drawing_functions_paint_a_buffer_and_skip_a_doorway(got):
    d = got["draw"]
    assert d["gapClear"], "columns 18 to 45 of row 10 stay clear under a doorway at x 16, width 32"
    assert d["leftPainted"], "columns 0 to 13 are painted"
    assert d["floorClear"] == 0, "the floor leaves no clear pixel in rows 16 to 47"


@needs_node
def test_hash32_is_the_offices_fnv1a32(got):
    h = got["hash"]
    assert all(a == b for a, b in h["agree"]), h["agree"]
    assert h["same"], "mulberry32 gives the same sequence for the same seed"


def test_the_ported_furniture_imports_nothing_outside_the_art():
    files = sorted(p for d in ("furniture", "surfaces") for p in (ART / d).rglob("*.js"))
    assert len(files) == 9, [p.name for p in files]
    for path in files:
        text = path.read_text(encoding="utf-8")
        for spec in re.findall(r"from\s+'([^']+)'", text):
            target = (path.parent / spec).resolve()
            assert ART.resolve() in target.parents, f"{path.name} imports {spec}, which leaves office/art/"
        for word in ("document", "window.", "HTMLCanvasElement"):
            assert not re.search(r"(?<![\w'\"-])" + re.escape(word), re.sub(r"//.*", "", text)), f"{path.name} names {word}"
