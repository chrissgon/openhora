"""Tests of the office's figures (interface/js/office/art/, look.js, hash.js), the ported characters of the art (ART1): every pose, direction
and frame draws a figure inside the painter's sheet; the same request gives the same pixels and the right view is the left one flipped; an agent's look is
a pure function of its name; the licence notice of every ported file. The old office's poses and walkers are deleted with the old page (X-1). No browser and no
service: the pure modules run under node (the harness of the office's tests).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_art.py
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node

OFFICE = st.REPO / "interface" / "js" / "office"
ART = OFFICE / "art"

OFFICE_POSES = ["stand", "walk", "type", "raise_hand", "sit", "wait"]
EDGE_POSES = ["play/down", "play/up", "rps/left", "rps/right", "rps/up"]
# sha256 of the RGBA buffer of one fixed look, measured on the port and again with the 3 rows of headroom (WP-CHAT): a later edit of the painter that changes a pixel changes one of these
GOLDEN = {
    "type/up/0": "2a46c5dae05cf1b1cca3d6f5a240e01ad21acc647a4bb58f9228f88d12d31e54",
    "type/up/1": "60eda944032dfa4e9ffa9eedd952ea9eba747d9e35a4dd344a39c9becd3a18cc",
    "walk/down/2": "4cb63c546a72d73a422f40e5d7198b6db91919b8f01934a7faf52a3a9090c1f4",
    "walk/left/1": "5e5e7c81e123a902508d3b50ce750fd619063c7631942909b0b3c7ac906967c3",
    "raise_hand/down/1": "ef5bc37cb8e9bebeb193908822390f63f1f6985121be5f3035c38f5e3e1fe4e9",
    "sit/up/0": "6e038043bef1cf3f880bf39f07aad9de39a403cbaef8a2afc5d5ffcd1e4feb5b",
    "stand/down/0": "4a43a7d9c7c228cce000ef20dbe4466633d11da2d155b411b6573f47feff61b0",
}

SCRIPT = r"""
import { renderCharacter, POSE_FRAMES, POSE_DURATION, CHAR_W, CHAR_H, CHAR_AX, CHAR_AY, CHAR_TOP } from "@JS@/office/art/character/render.js";
import { appearanceKey, HAIR_STYLES } from "@JS@/office/art/character/appearance.js";
import { HAIR } from "@JS@/office/art/character/hair.js";
import { TILE } from "@JS@/office/art/api.js";
import { ramp, mix, luminance, parseColor } from "@JS@/office/art/core/color.js";
import { lookFor, hueOf } from "@JS@/office/look.js";
import { fnv1a32 } from "@JS@/office/hash.js";
import { createHash } from "node:crypto";

const out = { errors: [] };
async function section(name, fn) {
  try { out[name] = await fn(); } catch (e) { out.errors.push(`${name}: ${e && e.stack}`); }
}

const DIRS = ["down", "up", "left", "right"];
const NAMES = Array.from({ length: 30 }, (_, i) => ["planning", "engineering", "design", "marketing", "finance", "legal"][i % 6] + (i < 6 ? "" : `-${i}`));
const OFFICE_POSES = ["stand", "walk", "type", "raise_hand", "sit", "wait"];

const edgeTouch = (buf) => {
  let n = 0;
  for (let y = 0; y < buf.h; y++) for (let x = 0; x < buf.w; x++) if (buf.data[(y * buf.w + x) * 4 + 3] && (x === 0 || y === 0 || x === buf.w - 1 || y === buf.h - 1)) n++;
  return n;
};

await section("frames", () => {
  const look = lookFor("engineering");
  const res = { poses: Object.keys(POSE_FRAMES), count: 0, empty: [], badSize: [], edge: new Set(), anchors: new Set() };
  for (const pose of res.poses) for (const dir of DIRS) for (let frame = 0; frame < POSE_FRAMES[pose]; frame++) {
    const sprite = renderCharacter({ appearance: look, dir, pose, frame });
    const { buf } = sprite;
    res.count += 1;
    res.anchors.add(`${sprite.ax},${sprite.ay}`);
    if (buf.w !== CHAR_W || buf.h !== CHAR_H || buf.data.length !== CHAR_W * CHAR_H * 4) res.badSize.push(`${pose}/${dir}/${frame}`);
    if (buf.countOpaque() === 0) res.empty.push(`${pose}/${dir}/${frame}`);
    if (edgeTouch(buf) > 0) res.edge.add(`${pose}/${dir}`);
  }
  res.anchors = [...res.anchors];
  res.edge = [...res.edge].sort();
  res.constants = [CHAR_W, CHAR_H, CHAR_AX, CHAR_AY, TILE];
  res.durations = Object.keys(POSE_DURATION).length;
  return res;
});

await section("same", () => {
  const look = lookFor("design");
  const request = { appearance: look, dir: "left", pose: "walk", frame: 2 };
  const a = renderCharacter(request), b = renderCharacter({ ...request });
  const right = renderCharacter({ ...request, dir: "right" });
  let flipped = true;
  for (let y = 0; y < CHAR_H; y++) for (let x = 0; x < CHAR_W; x++) for (let c = 0; c < 4; c++) {
    if (right.buf.data[(y * CHAR_W + x) * 4 + c] !== a.buf.data[(y * CHAR_W + (CHAR_W - 1 - x)) * 4 + c]) flipped = false;
  }
  const front = renderCharacter({ ...request, dir: "down" });
  return { same: Buffer.compare(Buffer.from(a.buf.data), Buffer.from(b.buf.data)) === 0, flipped, anchor: [a.ax, a.ay, right.ax, right.ay],
    differentFromFront: Buffer.compare(Buffer.from(a.buf.data), Buffer.from(front.buf.data)) !== 0 };
});

await section("hair", () => ({ styles: [...HAIR_STYLES], templates: Object.keys(HAIR).sort(), drawn: HAIR_STYLES.map((hairStyle) => {
  const look = { ...lookFor("planning"), hairStyle };
  return [hairStyle, renderCharacter({ appearance: look, dir: "down", pose: "stand", frame: 0 }).buf.countOpaque() > 0];
}) }));

await section("look", () => {
  const keys = NAMES.map((n) => appearanceKey(lookFor(n)));
  const again = NAMES.map((n) => appearanceKey(lookFor(n)));
  const look = lookFor("engineering");
  return { keys: keys.length, distinct: new Set(keys).size, deterministic: keys.every((k, i) => k === again[i]), names: new Set(NAMES).size,
    look, hue: hueOf("engineering"), hash: fnv1a32("engineering"),
    lists: [HAIR_STYLES.length], skirtOnM: NAMES.some((n) => { const l = lookFor(n); return l.look === "m" && l.bottomStyle === "skirt"; }),
    facial: NAMES.some((n) => { const l = lookFor(n); return l.look === "f" && l.facialHair !== "none"; }),
    conflicts: NAMES.filter((n) => { const l = lookFor(n); return (["cap", "beanie"].includes(l.accessory) && ["afro", "bun", "mohawk", "pigtails"].includes(l.hairStyle)) || (l.accessory === "bow" && ["bald", "buzz"].includes(l.hairStyle)); }) };
});

// golden hashes: the sha256 of the RGBA buffer of a few frames of one fixed look, so that an edit of the painter cannot change a pixel unnoticed
await section("golden", () => {
  const look = { skin: "#f1c9a5", hair: "#6b4226", hairStyle: "side_part", eyes: "#2f5f8f", top: "#39aac6", topAccent: "#94cddb", topStyle: "hoodie", bottom: "#3c4354",
    shoes: "#20222a", accessory: "glasses", accessoryColor: "#3b6fb5", lanyard: null, look: "f", facialHair: "none", bottomStyle: "pants" };
  const hash = (pose, dir, frame) => createHash("sha256").update(renderCharacter({ appearance: look, dir, pose, frame }).buf.data).digest("hex");
  return Object.fromEntries([["type", "up", 0], ["type", "up", 1], ["walk", "down", 2], ["walk", "left", 1], ["raise_hand", "down", 1], ["sit", "up", 0], ["stand", "down", 0]]
    .map(([pose, dir, frame]) => [`${pose}/${dir}/${frame}`, hash(pose, dir, frame)]));
});

// closed eyes read as closed on every skin: a 3 px "u" lid in an ink that contrasts with the skin (WP-CHAT)
await section("eyes", () => {
  const rows = {};
  for (const [name, skin] of [["light", "#f6d7bd"], ["medium", "#b9835a"], ["dark", "#3a2218"], ["darker", "#24150e"]]) {
    const look = { ...lookFor("design"), skin, facialHair: "none" };
    const base = ramp(skin, 0.07).base;
    const ink = luminance(skin) >= 0.38 ? mix(base, "#1d1826", 0.7) : mix(base, "#f4ecdf", 0.8);
    const [ir, ig, ib] = parseColor(ink);
    const find = (pose, dir, frame) => {
      const { buf } = renderCharacter({ appearance: look, dir, pose, frame });
      const hits = [];
      for (let y = 0; y < buf.h; y++) for (let x = 0; x < buf.w; x++) {
        const i = (y * buf.w + x) * 4;
        if (buf.data[i + 3] === 255 && buf.data[i] === ir && buf.data[i + 1] === ig && buf.data[i + 2] === ib) hits.push([x, y]);
      }
      return hits;
    };
    rows[name] = { sleep: find("sleep", "down", 0), sleepSide: find("sleep", "left", 1), stretch: find("stretch", "down", 0), open: find("stand", "down", 0), back: find("sleep", "up", 0),
      contrast: Math.abs(luminance(ink) - luminance(base)), inkLighter: luminance(ink) > luminance(base) };
  }
  return rows;
});

// no costume, hair or pose is cut at the top of the sheet: the topmost drawn row is 1 or more (WP-CHAT)
await section("top", () => {
  const worst = { row: 99, at: null, count: 0 };
  const names = ["planning", "engineering", "design", "marketing", "finance", "legal", "ops-3", "ops-4"];
  const styles = [...HAIR_STYLES];
  const looks = [...names.map((n) => lookFor(n)), ...styles.map((hairStyle) => ({ ...lookFor("design"), hairStyle }))];
  for (const costume of [undefined, "santa", "witch", "pumpkin", "vampire"]) for (const look of looks) for (const pose of Object.keys(POSE_FRAMES)) for (const dir of DIRS) for (let frame = 0; frame < POSE_FRAMES[pose]; frame++) {
    const { buf } = renderCharacter({ appearance: look, dir, pose, frame, ...(costume ? { costume } : {}) });
    worst.count += 1;
    let top = buf.h;
    for (let y = 0; y < buf.h && top === buf.h; y++) for (let x = 0; x < buf.w; x++) if (buf.data[(y * buf.w + x) * 4 + 3]) { top = y; break; }
    if (top < worst.row) { worst.row = top; worst.at = `${costume}/${look.hairStyle}/${pose}/${dir}/${frame}`; }
  }
  return worst;
});

console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def got(tmp_path_factory):
    result = run_node(tmp_path_factory.mktemp("office-art"), SCRIPT)
    assert result["errors"] == [], "\n".join(result["errors"])
    return result


@needs_node
def test_every_pose_direction_and_frame_draws_a_figure_inside_the_24_by_37_sheet(got):
    f = got["frames"]
    assert len(f["poses"]) == 20 and f["durations"] == 20, "the twenty poses of the painter, each with its frame count and its duration"
    assert f["count"] == 4 * (2 + 4 + 4 + 2 + 4 + 15 * 2) == 184, "four directions of every frame of every pose"
    assert f["constants"] == [24, 37, 12, 34, 16], "the sheet (34 rows of drawing under 3 of headroom) and the anchor are the painter's"
    assert f["anchors"] == ["12,34"], "every frame, the right view included, has the anchor at the centre of the feet"
    assert f["empty"] == [] and f["badSize"] == [], "no frame is empty and none is of another size"
    assert f["edge"] == EDGE_POSES, "only these poses of the painter reach the border of the sheet (as in the source); the six the office uses never do"
    assert not {e.split("/")[0] for e in f["edge"]} & set(OFFICE_POSES)


@needs_node
def test_the_same_request_gives_the_same_pixels_and_the_right_view_is_the_left_one_flipped(got):
    s = got["same"]
    assert s["same"] is True and s["flipped"] is True and s["differentFromFront"] is True
    assert s["anchor"] == [12, 34, 12, 34]


@needs_node
def test_rendered_frames_match_their_golden_hashes(got):
    assert got["golden"] == GOLDEN, "the painter's pixels changed: if that was meant, measure the hashes again and say so"


@needs_node
def test_every_hair_style_has_its_template_and_draws(got):
    h = got["hair"]
    assert len(h["styles"]) == 14 and h["templates"] == sorted(h["styles"])
    assert all(ok for _, ok in h["drawn"])


@needs_node
def test_a_look_is_a_pure_function_of_the_name_and_two_agents_usually_differ(got):
    k = got["look"]
    assert k["keys"] == 30 and k["names"] == 30 and k["deterministic"] is True
    assert k["distinct"] >= 20, f"{k['distinct']} looks for 30 names"
    assert k["hue"] == k["hash"] % 360, "the agent's hue is what it always was: the hash modulo 360"
    look = k["look"]
    assert re.fullmatch(r"#[0-9a-f]{6}", look["top"]) and look["lanyard"] is None and look["look"] in ("f", "m")
    assert k["skirtOnM"] is False and k["facial"] is False and k["conflicts"] == [], "the combinations the painter's own editor avoids are avoided"


# The office's old poses of each agent state and its old walkers (poses.js, room.js, walk.js, office-model.js) were deleted with the old page (X-1): the new page
# draws a figure in its state's pose through the world figure block (js/blocks/world-figure.js) and its tests, and walks it with the restored astar.js (a port of Habblaud's
# path finder, tested in test_interface_office_walk.py) and the new walk.js.


def test_every_ported_file_names_its_source_commit_and_licence_keeps_the_notice_and_is_english():
    # decor/ (UB-22) is new code, not ported: test_interface_blocks_world_dress.py; city/ground.js is new code too, tested in test_interface_office_city.py (city/facade.js
    # and city/dresses.js are ports of Habblaud's facade and carry the header)
    new = {"city/ground.js", "city/mip.js", "city/street.js", "city/surface.js"}   # CITY-WORLD (CW2a): new code, tested in test_interface_office_city_world_art.py
    files = sorted(p for p in ART.rglob("*.js") if p.parent.name != "decor" and p.relative_to(ART).as_posix() not in new)
    assert [p.relative_to(ART).as_posix() for p in files] == ["api.js", "character/appearance.js", "character/hair.js", "character/render.js", "city/dresses.js", "city/facade.js", "city/plaza.js", "city/props.js", "core/color.js", "core/pixbuf.js", "core/rng.js", "core/sprite.js",
                                                                       "furniture/common.js", "furniture/index.js", "furniture/kit.js", "furniture/office.js", "furniture/wall.js", "surfaces/draw.js",
                                                                       "surfaces/floor.js", "surfaces/rug.js", "surfaces/walls.js", "theme.js", "window-view.js"]
    portuguese = re.compile(r"[\u00e3\u00f5\u00e7\u00c3\u00d5\u00c7]|(?<!\w)(?:n\u00e3o|voc\u00ea|is" + "so|p" + r"ra|est\u00e1|tamb\u00e9m)(?!\w)", re.IGNORECASE)
    for path in files:
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        assert lines[0] == "// @ts-check", path.name
        assert lines[1].startswith("// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, ") and "MIT License, Copyright (c) 2026" in lines[1]
        assert "validate: allow english-only" in lines[1], "the copyright holder's name is the one thing that is not English"
        for needle in ("// MIT License", "Permission is hereby granted, free of charge", "The above copyright notice and this permission notice shall be included in all",
                       'THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND', "// SOFTWARE."):
            assert any(needle in line for line in lines), f"{path.name}: {needle}"
        assert not re.search(r"https?://", text), f"{path.name} names a host: the source is named, never linked"
        body = [line for line in lines if "validate: allow english-only" not in line]
        assert not any(portuguese.search(line) for line in body), f"{path.name} holds Portuguese"
        assert not re.search(r"[\xe0-\xff]", "\n".join(body)), f"{path.name} holds an accented letter outside the copyright holder's name"
    # the pieces left behind stay behind
    assert not list(ART.rglob("*.png")) and not list(ART.rglob("*.ts")) and not list(ART.rglob("*.json"))
    assert not re.search(r"editorOptions|editorConflict|fitToOptions|\btr\(|appearanceFromSeed", "\n".join(p.read_text(encoding="utf-8") for p in files)), "the editor and the translations are not ported"


@needs_node
def test_closed_eyes_are_a_lid_that_reads_on_every_skin(got):
    for skin, row in got["eyes"].items():
        assert len(row["sleep"]) == 6 and len(row["stretch"]) == 6, f"{skin}: two eyes of three pixels"
        assert len(row["sleepSide"]) == 3, f"{skin}: one eye in the side view"
        assert row["open"] == [] and row["back"] == [], f"{skin}: open eyes do not use the lid's ink, and the back view shows no eyes"
        assert row["contrast"] > 0.25, f"{skin}: the lid is told from the skin"
        for hits in (row["sleep"], row["stretch"]):
            by_x = sorted(hits)
            for k in (0, 3):
                (x0, y0), (x1, y1), (x2, y2) = by_x[k:k + 3]
                assert (x1 - x0, x2 - x1) == (1, 1) and y0 == y2 == y1 - 1, f"{skin}: a lid is a u: its ends one row above its middle"
    assert got["eyes"]["light"]["inkLighter"] is False and got["eyes"]["dark"]["inkLighter"] is True, "darker than a light skin, lighter than a dark one"


@needs_node
def test_nothing_is_cut_at_the_top_of_the_sheet(got):
    top = got["top"]
    assert top["count"] > 5000
    assert top["row"] >= 1, f"the topmost drawn row of every costume, hair and pose frame is 1 or more: {top}"
