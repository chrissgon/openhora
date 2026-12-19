"""Tests of the office's figures (interface/js/office/art/, look.js, poses.js, sprites.js), the ported characters of the art (ART1): every pose, direction
and frame draws a figure inside the painter's sheet; the same request gives the same pixels and the right view is the left one flipped; an agent's look is
a pure function of its name; the pose of each agent state and the frame of a pose at a moment; the licence notice of every ported file. No browser and no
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
EDGE_POSES = ["cheer/down", "cheer/left", "cheer/right", "cheer/up", "play/down", "play/up", "rps/left", "rps/right", "rps/up"]
# sha256 of the RGBA buffer of one fixed look, measured on the port: a later edit of the painter that changes a pixel changes one of these
GOLDEN = {
    "type/up/0": "333f9557fb8d1d2eabf50c427179044c9aa5dbf607da939e2c4dd725d4150e29",
    "type/up/1": "16ee0070dab4f6f04502694b559cad1e2136116e7079c8cf7ae2f622bb8cd7a6",
    "walk/down/2": "6f8d04e9bb50123bd1eba9ab06bfa441f2c66dd47597fdeb18598dfb2143d192",
    "walk/left/1": "427fff999df2c3f99451c87c6668a7365b8836a91bca8c7a4f09fb15deb00a22",
    "raise_hand/down/1": "30e11a91738238f88e6ab3f140ad60889517a427b8dd42b4f2fac7e7a731f986",
    "sit/up/0": "cab2a308d8ab689503177fc59b0023275c719195d47e2a41a8076c7c7472f427",
    "stand/down/0": "401c10ef57f4cf7bb62245f3ac1313408b7002a911cb37db1ebdfcc5c3b28b57",
}

SCRIPT = r"""
import { renderCharacter, POSE_FRAMES, POSE_DURATION, CHAR_W, CHAR_H, CHAR_AX, CHAR_AY } from "@JS@/office/art/character/render.js";
import { appearanceKey, HAIR_STYLES } from "@JS@/office/art/character/appearance.js";
import { HAIR } from "@JS@/office/art/character/hair.js";
import { TILE } from "@JS@/office/art/api.js";
import { lookFor, hueOf } from "@JS@/office/look.js";
import { fnv1a32 } from "@JS@/office/hash.js";
import { createHash } from "node:crypto";
import { fnv1a32 as fromModel } from "@JS@/office/office-model.js";
import { ANIMATED, frameAt, poseFor } from "@JS@/office/poses.js";
import { buildRoom } from "@JS@/office/room.js";
import { PathFinder } from "@JS@/office/astar.js";
import { createWalkers } from "@JS@/office/walk.js";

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
    look, hue: hueOf("engineering"), hash: [fnv1a32("engineering"), fromModel("engineering")],
    lists: [HAIR_STYLES.length], skirtOnM: NAMES.some((n) => { const l = lookFor(n); return l.look === "m" && l.bottomStyle === "skirt"; }),
    facial: NAMES.some((n) => { const l = lookFor(n); return l.look === "f" && l.facialHair !== "none"; }),
    conflicts: NAMES.filter((n) => { const l = lookFor(n); return (["cap", "beanie"].includes(l.accessory) && ["afro", "bun", "mohawk", "pigtails"].includes(l.hairStyle)) || (l.accessory === "bow" && ["bald", "buzz"].includes(l.hairStyle)); }) };
});

await section("poses", () => {
  const states = ["working", "ready", "off", "idle", "waiting"];
  const at = (state, atSeat, walking = false, walkDir = "left") => poseFor({ state, walking, atSeat, walkDir });
  const walkDuration = POSE_DURATION.walk;
  return {
    seated: Object.fromEntries(states.map((s) => [s, at(s, true)])),
    away: Object.fromEntries(states.map((s) => [s, at(s, false)])),
    walking: states.map((s) => at(s, false, true, "right")),
    animated: [...ANIMATED].sort(),
    frames: [0, walkDuration - 1, walkDuration, walkDuration * 3, walkDuration * 4, walkDuration * 9].map((ms) => frameAt("walk", ms, false)),
    typing: [0, POSE_DURATION.type, POSE_DURATION.type * 4].map((ms) => frameAt("type", ms, false)),
    still: [frameAt("stand", 99999, false), frameAt("sit", 99999, false), frameAt("wait", 99999, false)],
    reduced: ["walk", "type", "raise_hand"].map((p) => frameAt(p, 99999, true)),
    negative: frameAt("walk", -50, false),
  };
});

await section("walkers", () => {
  const room = buildRoom(["planning", "engineering", "design", "marketing"]);
  const finder = new PathFinder(room.grid);
  const agents = [{ name: "planning", state: "working" }, { name: "engineering", state: "ready" }, { name: "design", state: "idle" }, { name: "marketing", state: "waiting" }];
  const res = {};
  const shape = (list) => list.map((p) => [p.name, p.pose, p.dir]);
  const walkers = createWalkers(room, finder);
  walkers.retarget(agents, { reduced: false });
  res.placed = shape(walkers.positions());
  res.animating = walkers.animating();
  // time passes: a typing figure and a waving one change frames, a seated idle one does not
  const frames = { planning: new Set(), marketing: new Set(), design: new Set() };
  for (let t = 0; t < 40; t++) {
    walkers.advance(60, 0, () => 0);
    for (const p of walkers.positions()) if (frames[p.name]) frames[p.name].add(p.frame);
  }
  res.frames = Object.fromEntries(Object.entries(frames).map(([k, v]) => [k, [...v].sort()]));
  // the one that waits is sent to its seat: it walks (four frames in turn) and sits when it gets there
  agents[3].state = "idle";
  walkers.retarget(agents, { reduced: false });
  res.walkPose = walkers.positions()[3].pose;
  const seen = new Set();
  for (let t = 0; t < 200 && walkers.moving(); t++) { walkers.advance(40, 0, () => 0); seen.add(walkers.positions()[3].frame); }
  res.walkFrames = [...seen].sort();
  res.arrived = shape(walkers.positions())[3];
  res.stillNow = walkers.animating();
  // reduced motion: the same states, every frame 0, nothing animates, and a figure that waits is placed at once
  const calm = createWalkers(room, finder);
  agents[3].state = "waiting";
  calm.retarget(agents, { reduced: true });
  for (let t = 0; t < 40; t++) calm.advance(60, 0, () => 0);
  res.reduced = { frames: calm.positions().map((p) => p.frame), animating: calm.animating(), poses: calm.positions().map((p) => p.pose) };
  // the toggle: a figure that animated is held when reduced motion is turned on
  const toggled = createWalkers(room, finder);
  toggled.retarget(agents, { reduced: false });
  for (let t = 0; t < 8; t++) toggled.advance(70, 0, () => 0);
  res.beforeToggle = toggled.animating();
  toggled.setReduced(true);
  res.afterToggle = [toggled.animating(), toggled.positions().map((p) => p.frame)];
  // the phases differ: two typists are not in step
  const two = buildRoom(["a", "b", "c", "d", "e", "f"]);
  const typists = createWalkers(two, new PathFinder(two.grid));
  typists.retarget(["a", "b", "c", "d", "e", "f"].map((name) => ({ name, state: "working" })), { reduced: false });
  typists.advance(10, 0, () => 0);
  res.phases = new Set(typists.positions().map((p) => p.frame)).size;
  return res;
});

// golden hashes: the sha256 of the RGBA buffer of a few frames of one fixed look, so that an edit of the painter cannot change a pixel unnoticed
await section("golden", () => {
  const look = { skin: "#f1c9a5", hair: "#6b4226", hairStyle: "side_part", eyes: "#2f5f8f", top: "#39aac6", topAccent: "#94cddb", topStyle: "hoodie", bottom: "#3c4354",
    shoes: "#20222a", accessory: "glasses", accessoryColor: "#3b6fb5", lanyard: null, look: "f", facialHair: "none", bottomStyle: "pants" };
  const hash = (pose, dir, frame) => createHash("sha256").update(renderCharacter({ appearance: look, dir, pose, frame }).buf.data).digest("hex");
  return Object.fromEntries([["type", "up", 0], ["type", "up", 1], ["walk", "down", 2], ["walk", "left", 1], ["raise_hand", "down", 1], ["sit", "up", 0], ["stand", "down", 0]]
    .map(([pose, dir, frame]) => [`${pose}/${dir}/${frame}`, hash(pose, dir, frame)]));
});

console.log(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def got(tmp_path_factory):
    result = run_node(tmp_path_factory.mktemp("office-art"), SCRIPT)
    assert result["errors"] == [], "\n".join(result["errors"])
    return result


@needs_node
def test_every_pose_direction_and_frame_draws_a_figure_inside_the_24_by_34_sheet(got):
    f = got["frames"]
    assert len(f["poses"]) == 20 and f["durations"] == 20, "the twenty poses of the painter, each with its frame count and its duration"
    assert f["count"] == 4 * (2 + 4 + 4 + 2 + 4 + 15 * 2) == 184, "four directions of every frame of every pose"
    assert f["constants"] == [24, 34, 12, 31, 16], "the sheet and the anchor are the painter's"
    assert f["anchors"] == ["12,31"], "every frame, the right view included, has the anchor at the centre of the feet"
    assert f["empty"] == [] and f["badSize"] == [], "no frame is empty and none is of another size"
    assert f["edge"] == EDGE_POSES, "only these poses of the painter reach the border of the sheet (as in the source); the six the office uses never do"
    assert not {e.split("/")[0] for e in f["edge"]} & set(OFFICE_POSES)


@needs_node
def test_the_same_request_gives_the_same_pixels_and_the_right_view_is_the_left_one_flipped(got):
    s = got["same"]
    assert s["same"] is True and s["flipped"] is True and s["differentFromFront"] is True
    assert s["anchor"] == [12, 31, 12, 31]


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
    assert k["hash"][0] == k["hash"][1], "office-model.js hands out the one hash"
    assert k["hue"] == k["hash"][0] % 360, "the agent's hue is what it always was: the hash modulo 360"
    look = k["look"]
    assert re.fullmatch(r"#[0-9a-f]{6}", look["top"]) and look["lanyard"] is None and look["look"] in ("f", "m")
    assert k["skirtOnM"] is False and k["facial"] is False and k["conflicts"] == [], "the combinations the painter's own editor avoids are avoided"


@needs_node
def test_each_agent_state_has_its_pose_and_only_the_poses_that_tell_something_animate(got):
    p = got["poses"]
    assert p["seated"] == {"working": {"pose": "type", "dir": "up"}, "ready": {"pose": "wait", "dir": "up"}, "off": {"pose": "sit", "dir": "up"},
                           "idle": {"pose": "sit", "dir": "up"}, "waiting": {"pose": "raise_hand", "dir": "down"}}
    assert p["away"]["idle"] == {"pose": "stand", "dir": "down"} and p["away"]["working"]["pose"] == "type" and p["away"]["waiting"]["pose"] == "raise_hand"
    assert all(w == {"pose": "walk", "dir": "right"} for w in p["walking"]), "on its way, whatever the state"
    assert p["animated"] == ["raise_hand", "type", "walk"]
    assert p["frames"] == [0, 0, 1, 3, 0, 1], "walk: four frames, each for POSE_DURATION.walk"
    assert p["typing"] == [0, 1, 0]
    assert p["still"] == [0, 0, 0], "a pose that does not tell anything holds frame 0"
    assert p["reduced"] == [0, 0, 0] and p["negative"] == 0, "reduced motion holds frame 0"


@needs_node
def test_the_figures_take_the_pose_of_their_state_walk_four_frames_and_hold_frame_0_under_reduced_motion(got):
    w = got["walkers"]
    assert w["placed"] == [["planning", "type", "up"], ["engineering", "wait", "up"], ["design", "sit", "up"], ["marketing", "raise_hand", "down"]]
    assert w["animating"] is True
    assert w["frames"]["planning"] == [0, 1, 2, 3] and w["frames"]["marketing"] == [0, 1], "a typist's four frames and a waving hand's two go round"
    assert w["frames"]["design"] == [0], "a seated idle figure does not animate"
    assert w["walkPose"] == "walk" and w["walkFrames"] == [0, 1, 2, 3]
    assert w["arrived"] == ["marketing", "sit", "up"] and w["stillNow"] is True, "it sits at its seat (the others still type and wave)"
    assert w["reduced"]["frames"] == [0, 0, 0, 0] and w["reduced"]["animating"] is False and w["reduced"]["poses"] == ["type", "wait", "sit", "raise_hand"]
    assert w["beforeToggle"] is True and w["afterToggle"] == [False, [0, 0, 0, 0]], "turning reduced motion on holds every figure at frame 0 at once"
    assert w["phases"] >= 2, "figures of one pose are not in step"


def test_every_ported_file_names_its_source_commit_and_licence_keeps_the_notice_and_is_english():
    files = sorted(p for p in ART.rglob("*.js") if p.parent.name != "decor")  # decor/ (UB-22) is new code, not ported: test_interface_blocks_world_dress.py
    assert [p.relative_to(ART).as_posix() for p in files] == ["api.js", "character/appearance.js", "character/hair.js", "character/render.js", "core/color.js", "core/pixbuf.js", "core/sprite.js"]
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
