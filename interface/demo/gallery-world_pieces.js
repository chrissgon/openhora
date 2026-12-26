// The gallery's section of the world pieces (UB-11, UB-11b, UB-11c): its fictional data and every state the boards draw, built once and drawn for the dark
// column and again for the light one. The figures are the renderer's own art (js/office/art); the art the port does not hold yet (rooms, desks, the icons
// over a head, the confetti, the rain cloud, the owl, the lock) is never drawn by hand: its place is captioned as missing.

import { h } from "../js/dom.js";
import { artCanvas, figureCanvas, keyFrames } from "../js/blocks/pixel-art.js";
import { cityPlan, LOT, partsOf, SIDEWALK } from "../js/office/city/plan.js";
import { blockDecor } from "../js/office/city/compose.js";
import { SIZES, buildingBox } from "../js/office/city/sizes.js";
import { PARK_TEMPLATES, GARDEN_TEMPLATES, gardenTemplate, parkTemplate } from "../js/office/city/templates.js";
import { BUILDING, facadeMetrics, litBaysOf, paintBuildingFacade } from "../js/office/art/city/facade.js";
import { ambientAt } from "../js/office/daylight.js";
import { CITY_DRESSES } from "../js/office/art/city/dresses.js";
import { TILE_PX, decorPiece, paintCityLow, paintGroundTile } from "../js/office/art/city/ground.js";
import { fountainPicture } from "../js/office/art/city/plaza.js";
import { halve, mipChain } from "../js/office/art/city/mip.js";
import { PixelBuf } from "../js/office/art/core/pixbuf.js";
import { renderCharacter } from "../js/office/art/character/render.js";
import { hash32 } from "../js/office/art/core/rng.js";
import * as OUTDOOR from "../js/office/art/decor/outdoor.js";
import { paintPiece } from "../js/office/art/decor/pieces.js";
import { entranceSign, flowerBed, hedge, lamp, pine, roundTree } from "../js/office/art/decor/kit.js";
import * as STREET from "../js/office/art/city/street.js";
import * as PROPS from "../js/office/art/city/props.js";
import { createFigure } from "../js/blocks/world-figure.js";
import { buildingLabel, heldBubble, nameLabel, roomTab, stepBubble } from "../js/blocks/world-labels.js";
import { WORLD_WORDS, boardHint, brackets, emptyCard, marker, missingArt, placeAt, worldHint } from "../js/blocks/world-marks.js";
import { canvasFallback, noProjectCard } from "../js/blocks/world-states.js";
import { createWorldTwin } from "../js/blocks/world-twin.js";
import { LOOKS } from "./gallery-data.js";

// --- the fictional data -----------------------------------------------------------------------------------------------------------

const WHO = {
  ada: { name: "Ada", look: LOOKS.ada },
  bruno: { name: "Bruno", look: LOOKS.bruno },
  clara: { name: "Clara", look: LOOKS.clara },
};

const WRITING = { kind: "writing", target: "site/pricing.html" };

// The missing art's captions: the boards' own words where they give them ("new art, not drawn yet",
// "drawn by the scene, not exported yet"), the same words for the pieces the port does not hold yet.
const MISSING = {
  desk: "desk art: not drawn yet",
  room: "room art: not drawn yet",
  owl: "owl: new art, not drawn yet",
  lock: "lock icon: new art, not drawn yet",
  icons: "icons over the head and confetti: not drawn yet",
  hourglass: "hourglass icon: not drawn yet",
  cloud: "rain cloud: not drawn yet",
  mark: "decision mark: drawn by the scene, not exported yet",
  areaRooms: "the empty area rooms: art not exported yet",
};

const ROOM = (id, name, agents, waiting = false) => ({ kind: "room", id, name, agents, waiting });
const FIG = (id, name, state, room, decisions = 0, look = null) => ({ kind: "figure", id, name, state, room, decisions, look });
const OBJ = (id, hint) => ({ kind: "object", id, hint });

// The building's twin list in the default layout's order: each room, then its figures, then its objects.
const BUILDING_TWIN = [
  ROOM("reception", "Reception", 1),
  FIG("reception", "Reception", "idle", "Reception"),
  OBJ("channel-telegram", "Open the Telegram channel"),
  OBJ("archive", "Open the Archive"),
  OBJ("control", "Open the control room"),
  ROOM("engineering", "Engineering", 1, true),
  FIG("ada", "Ada", "working", "Engineering", 1, LOOKS.ada),
  OBJ("board-engineering", boardHint("Engineering")),
  ROOM("marketing", "Marketing", 1, true),
  FIG("bruno", "Bruno", "waiting", "Marketing", 1, LOOKS.bruno),
];

const PROJECTS = [
  { kind: "project", id: "northwind-site", name: "Northwind site", agents: 4, waiting: true },
  { kind: "project", id: "harbor-app", name: "Harbor app", agents: 3, waiting: true },
  { kind: "project", id: "atlas-docs", name: "Atlas docs", agents: 2, waiting: true },
];

// --- the gallery's parts ----------------------------------------------------------------------------------------------------------

function cell(state, caption, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": state }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: caption }));
}

function sized(node, w, hgt) {
  node.style.setProperty("--wb-gal-w", `${w}px`);
  node.style.setProperty("--wb-gal-h", `${hgt}px`);
  return node;
}

/** A ground behind the pieces, w x hgt px, that clips them. */
function stage(w, hgt, ...pieces) {
  return sized(h("div", { class: "wb-gal-stage" }, ...pieces), w, hgt);
}

/** The place of a piece the art lacks (a room, a desk, a building): a dashed box with its caption; brackets go inside it. */
function area(x, y, w, hgt, caption, ...inside) {
  return placeAt(sized(h("div", { class: "wb-gal-area" }, caption ? missingArt(caption) : null, ...inside), w, hgt), x, y);
}

function strip(...pieces) {
  return h("div", { class: "wb-gal-strip" }, ...pieces);
}

function figure(who, pose, dir, model = {}) {
  const made = createFigure();
  made.set({ ...WHO[who], pose, dir, scale: 3, setting: "all", state: "idle", ...model });
  return made.el;
}

function at(node, x, y) {
  return placeAt(node, x, y);
}

/** Key frames of a pose at 4 times, each captioned with its frame and the time it starts. */
function frames(who, pose, dir, captionOf) {
  const { frames: list, cycleMs } = keyFrames(pose);
  return h("div", { class: "wb-gal-frames" }, ...list.map(({ frame, ms }) =>
    h("figure", { class: "wb-gal-frame" }, figureCanvas(WHO[who].look, { pose, dir, frame }, 4), h("p", { text: captionOf(frame, ms, cycleMs, list.length) }))));
}

const timed = (frame, ms) => `frame ${frame} · ${ms} ms`;

function drawerStandin(text) {
  return h("div", { class: "wb-gal-sdrawer", text });
}

function twin(title, entries, { focus = null, wrap = false } = {}) {
  const made = createWorldTwin({ onOpen: () => {}, clipped: false });
  made.set({ title, entries, wrap });
  if (focus) made.buttonOf(focus).classList.add("is-focus", "wb-gal-inset");
  return made.el;
}

// --- UB-11: the figure in each state --------------------------------------------------------------------------------------------

function figures(col) {
  col.append(
    cell("ub-11/fig-working", "Working · pose type, at its seat, faces up (its back to the room), screen code · with its name label and its step bubble (setting all)",
      stage(264, 264, at(figure("ada", "type", "up", { state: "working", step: WRITING }), 96, 120), at(missingArt(MISSING.desk), 52, 236))),
    cell("ub-11/fig-type-frames", "Key frames of type, Ada facing up: 4 frames × 120 ms (render.js POSE_DURATION.type), then frame 0 again at 480 ms; under reduced motion frame 0 only",
      frames("ada", "type", "up", timed)),
    cell("ub-11/fig-wait-stages", "The waiting animation as key frames: the stage changes with the time waited (agents REQ-14), each stage over the wait pose's 2 frames × 480 ms (design system, Motion); the wait's end plays the confetti; under reduced motion a still image of the stage and no confetti",
      h("div", { class: "wb-gal-frames" },
        h("figure", { class: "wb-gal-frame" }, figureCanvas(LOOKS.clara, { pose: "wait", dir: "up" }, 3), h("p", { text: "hourglass · from 0" })),
        h("figure", { class: "wb-gal-frame" }, figureCanvas(LOOKS.clara, { pose: "wait", dir: "up", held: "popcorn" }, 3), h("p", { text: "popcorn · from 3 min" })),
        h("figure", { class: "wb-gal-frame" }, figureCanvas(LOOKS.clara, { pose: "sleep", dir: "up" }, 3), h("p", { text: "doze · from 25 min" })),
        h("figure", { class: "wb-gal-frame" }, figureCanvas(LOOKS.clara, { pose: "raise_hand", dir: "up", seated: true }, 3), h("p", { text: "the end: Clara raises her hand, the star, and the confetti 500 ms in" }))),
      missingArt(MISSING.icons)),
    cell("ub-11/fig-failed", "After a failed run · the figure keeps its state's pose, screen alert; the rain cloud over it for a few seconds is the renderer's art; the label sits above it",
      stage(264, 264, at(figure("ada", "sit", "up", { state: "idle" }), 96, 120), at(missingArt(MISSING.cloud), 64, 236))),
    cell("ub-11/fig-walk-frames", "Walking, in any state · pose walk, the way it walks (here down), 4 tiles a second along its path: 4 frames × 140 ms (POSE_DURATION.walk)",
      frames("ada", "walk", "down", timed)),
    cell("ub-11/fig-owl-wing", "The owl's raised wing while a decision of the reception waits: the same amber mark as the raised hand · new art: the raise-wing frame of the owl's sprite, its right wing up beside its head",
      stage(264, 264, area(54, 120, 156, 99, MISSING.owl), at(nameLabel({ name: "Reception", state: "waiting" }), 132, 116))),
    cell("ub-11/fig-waiting", "Waiting for you · pose raise_hand, standing at the room's board, faces down (towards the person) · no bubble until OPEN-23 is answered",
      stage(264, 264, at(figure("bruno", "raise_hand", "down", { state: "waiting" }), 96, 120))),
    cell("ub-11/fig-hand-frames", "Key frames of raise_hand, Bruno facing down: 2 frames × 320 ms (POSE_DURATION.raise_hand), the arm raised then waving",
      frames("bruno", "raise_hand", "down", (frame, ms, cycle, n) => (frame === n - 1 ? `${timed(frame, ms)}, then frame 0 at ${cycle} ms` : timed(frame, ms)))),
    cell("ub-11/fig-queued", "Queued · pose wait, at its seat, faces up, screen progress · the waiting stage's icon over the head is the renderer's own art, shown in every setting (agents REQ-100); the label sits above it",
      stage(264, 264, at(figure("clara", "wait", "up", { state: "queued" }), 96, 120), at(missingArt(MISSING.hourglass), 58, 236))),
    cell("ub-11/fig-idle-wander", "Idle, at rest at its place in the break room · pose stand, faces down · frame 0, still; between rests it uses the room's objects or plays and talks with an idle colleague",
      stage(264, 264, at(figure("clara", "stand", "down", { state: "idle" }), 96, 120))),
    cell("ub-11/fig-idle-seat", "Idle · pose sit, at its seat, faces up, screen idle · frame 0, still",
      stage(264, 264, at(figure("clara", "sit", "up", { state: "idle" }), 96, 120), at(missingArt(MISSING.desk), 52, 236))),
    cell("ub-11/fig-off", "Off · pose sit, at a dark desk (screen off)",
      stage(264, 264, at(figure("ada", "sit", "up", { state: "off" }), 96, 120), at(missingArt(MISSING.desk), 52, 236))),
    cell("ub-11/fig-held", "Held · pose wait, at its seat · the “!” bubble with the held word is the interface's speech bubble (settings all and important)",
      stage(264, 264, at(figure("ada", "wait", "up", { state: "held" }), 96, 120))),
    cell("ub-11/fig-not-accepted", "Not accepted (the project's state) · the real idle figure at half opacity (opacity 0.5) and the pixel lock icon beside its head (new art in the world icons' own style, 3x; agents REQ-17, decided 2026-11-29)",
      stage(264, 264, at(figure("clara", "sit", "up", { state: "not-accepted", dim: true }), 96, 120), at(missingArt(MISSING.lock), 40, 236))),
    cell("ub-11/fig-raised-over", "The raised hand over another state · Ada works and has 1 open decision: pose type, the word working; the decision mark (3 × 3 art px, amber) is drawn by the scene: not exported yet",
      stage(264, 264, at(figure("ada", "type", "up", { state: "working", step: WRITING }), 96, 120), at(missingArt(MISSING.mark), 16, 236))),
    cell("ub-11/fig-reception", "The reception: the owl seated at the Reception desk, never walking; it blinks and glances in an 8 s cycle (still under reduced motion) · the desk is the renderer's; the owl is new art, drawn in the renderer's icon format with the avatar's head: its idle frame, behind the desk (blink, glance left and glance right are frames of the same 26 × 24 sprite)",
      stage(264, 264, area(54, 120, 156, 99, MISSING.owl), at(nameLabel({ name: "Reception", state: "idle" }), 132, 116))),
  );
}

// --- UB-11: the name label and the short bubble ------------------------------------------------------------------------------

function labels(col) {
  col.append(
    cell("ub-11/label-working", "Working", strip(nameLabel({ ...WHO.ada, state: "working" }))),
    cell("ub-11/label-reception", "The reception's label: the owl's avatar (new art) and “Reception”", strip(nameLabel({ name: "Reception", state: "idle" }), missingArt(MISSING.owl))),
    cell("ub-11/label-waiting", "Waiting for you", strip(nameLabel({ ...WHO.bruno, state: "waiting" }))),
    cell("ub-11/label-held", "Held", strip(nameLabel({ ...WHO.clara, state: "held" }))),
    cell("ub-11/label-not-accepted", "Not accepted", strip(nameLabel({ ...WHO.ada, state: "not-accepted" }))),
    cell("ub-11/label-long", "A long name: cut with an ellipsis at the label's 160 px; the whole name is in the twin list's entry",
      strip(nameLabel({ name: "Clara-the-design-and-accessibility-reviewer", look: LOOKS.clara, state: "idle" }))),
  );
}

function bubbles(col) {
  col.append(
    cell("ub-11/bubble-held", "Held: “!” and the held word, the interface's speech bubble", strip(heldBubble())),
    cell("ub-11/bubble-writing", "Writing a file", strip(stepBubble(WRITING))),
    cell("ub-11/bubble-command", "A command, cut with an ellipsis at the bubble's 240 px (the runtime already cut it at 80 characters)",
      strip(stepBubble({ kind: "running a check", target: "npm test -- --reporter=dot site/pricing.spec.js site/plans.spec.js" }))),
    cell("ub-11/bubble-no-target", "No target (waiting for a reply)", strip(stepBubble({ kind: "waiting for a reply" }))),
    cell("ub-11/bubble-reading", "Reading a file", strip(stepBubble({ kind: "reading", target: "docs/brief.md" }))),
    cell("ub-11/bubble-redacted", "A command after the credential scan: the secret reads as the scan's marker", strip(stepBubble({ kind: "running a check", target: "./check.sh --key <redacted model API key>" }))),
    cell("ub-11/bubble-looking-up", "Looking up, with no file or command", strip(stepBubble({ kind: "looking up" }))),
    cell("ub-11/bubble-reviewing", "Reviewing a file", strip(stepBubble({ kind: "reviewing", target: "docs/plan.md" }))),
    cell("ub-11/bubble-generic", "A kind outside the closed list: the generic word", strip(stepBubble({ kind: "drafting", target: "site/pricing.html" }))),
    cell("ub-11/bubble-asking", "No target (asking a colleague): the kind alone", strip(stepBubble({ kind: "asking a colleague" }))),
  );
}

// --- UB-11: the bubble setting, and choosing a figure ---------------------------------------------------------------------------

/** Three rooms of the default layout, each shown by its desk scene: Ada working in Engineering, Bruno waiting at the Marketing board, Clara queued in Design. */
function threeRooms(setting) {
  return stage(592, 250,
    area(16, 42, 144, 192, MISSING.room), at(roomTab({ name: "Engineering", agents: 1 }), 16, 42),
    area(200, 42, 192, 192, MISSING.room), at(roomTab({ name: "Marketing", agents: 1, waiting: true }), 200, 42),
    area(432, 42, 144, 192, MISSING.room), at(roomTab({ name: "Design", agents: 1 }), 432, 42),
    at(figure("ada", "type", "up", { state: "working", step: WRITING, setting }), 52, 120),
    at(figure("bruno", "raise_hand", "down", { state: "waiting", setting }), 260, 100),
    at(figure("clara", "wait", "up", { state: "queued", setting }), 468, 120));
}

function settings(col) {
  col.append(
    cell("ub-11/setting-all", "all: every name label and every bubble; Bruno has no bubble until OPEN-23 is answered; Clara's hourglass is the renderer's art and shows in every setting", threeRooms("all")),
    cell("ub-11/setting-none", "none: no name label and no bubble; the room tabs, the poses and the art's icons stay", threeRooms("none")),
    cell("ub-11/setting-important", "important (the default at every width): only the figures that wait for you, are held, had a failed run or are the reception on a step (a held figure's “!” bubble shows here, drawn in the figure states)", threeRooms("important")),
  );
}

/** The Engineering room with Ada at its seat; she stands high enough (y 80, 102 px tall) that the room's missing-art caption at its foot stays clear. */
function engineering(x, { marked = false, tab = {} } = {}) {
  return [area(x, 42, 144, 192, MISSING.room), at(roomTab({ name: "Engineering", agents: 1, ...tab }), x, 42),
    at(figure("ada", "type", "up", { state: "working", setting: "none", marked }), x + 36, 80)];
}

function choosing(col) {
  col.append(
    cell("ub-11/figure-hover", "1 · The pointer over Ada: the cursor becomes a pointer and the figure wears the brackets (the interface's selection mark)",
      stage(264, 250, ...engineering(60, { marked: true }))),
    cell("ub-11/figure-click", "2 · A click on Ada (anywhere but a raised hand) opens her drawer at the right; the figure stays as it was",
      stage(668, 250, ...engineering(60), drawerStandin("Ada’s drawer (Block 8), 380 px"))),
    cell("ub-11/figure-focus", "Focus-visible on a figure: Tab reaches the world's twin list (drawn here, since it holds the focus); Up and Down move between its entries in the default layout's order: each room, then its figures, then its objects (Reception, the owl, its objects, Archive, control room, Engineering, Ada, ...); the focused entry has the ring and its figure the brackets; Enter opens the drawer. The entry's accessible name is “Ada, working, in Engineering”",
      stage(552, 440, ...engineering(340, { marked: true }), at(twin("Northwind site", BUILDING_TWIN, { focus: BUILDING_TWIN[6] }), 16, 16))),
  );
}

// --- UB-11b: a room and its tab --------------------------------------------------------------------------------------------------

function rooms(col) {
  const room = (x, y, w, hgt, ...inside) => area(x, y, w, hgt, MISSING.room, ...inside);
  col.append(
    cell("ub-11/room-lit", "A lit room, the renderer's sample room in day light: four desks along the top wall (one for each parallel slot), the board, a break-room corner; the export's sample seats three figures in it (Ada working, Bruno waiting for you at the board, Clara queued), while the product draws one figure per agent at the first desk of its room (design system, figures drawn); the tab: name, 3 agents, the amber dot (Bruno waits)",
      stage(608, 442, room(16, 42, 576, 384), at(roomTab({ name: "Engineering", agents: 3, waiting: true }), 16, 42),
        at(figure("ada", "type", "up", { state: "working", setting: "none" }), 80, 150),
        at(figure("bruno", "raise_hand", "down", { state: "waiting", setting: "none" }), 268, 110),
        at(figure("clara", "wait", "up", { state: "queued", setting: "none" }), 420, 150))),
    cell("ub-11/tab-selected", "A room's tab selected: its board is open in the drawer; the tab's edge takes the theme colour",
      stage(668, 250, ...engineering(60, { tab: { selected: true } }), drawerStandin("Engineering board (SCREEN-15), 380 px"))),
    cell("ub-11/room-empty", "An empty room (here as if Design had none): the renderer's room theme 3 with its desk and chair and nobody, the dashed marker where the agent would sit and the empty state's card; its lights are off, and the lights-off shadow is from the renderer, not exported yet",
      stage(224, 262, room(16, 42, 192, 204), at(marker(), 88, 192), at(emptyCard(WORLD_WORDS.emptyRoom), 40, 60), at(roomTab({ name: "Design", agents: 0 }), 16, 42))),
    cell("ub-11/break-room", "The break room: idle agents wander here (Clara by the sofa); its tab opens nothing, so it has no hover and no hint",
      stage(224, 298, room(16, 42, 192, 240), at(roomTab({ name: "Break room", agents: 1, opens: false, hover: true }), 16, 42),
        at(figure("clara", "stand", "down", { state: "idle", setting: "none" }), 76, 140))),
    cell("ub-11/tab-hover", "A room's tab under the pointer: the sunken fill, the hint, and brackets round the room",
      stage(264, 288, room(60, 80, 144, 192, brackets()), at(roomTab({ name: "Engineering", agents: 1, hover: true }), 60, 80),
        at(figure("ada", "type", "up", { state: "working", setting: "none" }), 96, 158), at(worldHint(boardHint("Engineering")), 132, 46))),
    cell("ub-11/room-focus", "A room with the keyboard's focus: the focus is on the room's entry in the twin list (shown, since it holds the focus); the room wears the brackets and the hint",
      stage(552, 440, room(340, 80, 144, 192, brackets()), at(roomTab({ name: "Engineering", agents: 1 }), 340, 80),
        at(figure("ada", "type", "up", { state: "working", setting: "none" }), 376, 158), at(worldHint(boardHint("Engineering")), 412, 46),
        at(twin("Northwind site", BUILDING_TWIN, { focus: BUILDING_TWIN[5] }), 16, 16))),
    cell("ub-11/tab-alone", "Tab alone: name and count", strip(roomTab({ name: "Engineering", agents: 1 }))),
    cell("ub-11/tab-selected-alone", "Selected", strip(roomTab({ name: "Engineering", agents: 1, selected: true }))),
    cell("ub-11/tab-long", "A long room name: cut with an ellipsis at the tab's 200 px; the whole name in the twin list (world-layout EDGE-4)",
      strip(roomTab({ name: "Customer Success and Documentation", agents: 2, waiting: true }))),
    cell("ub-11/tab-dot", "With the amber dot", strip(roomTab({ name: "Marketing", agents: 1, waiting: true }))),
    cell("ub-11/tab-hover-alone", "Under the pointer", strip(roomTab({ name: "Engineering", agents: 1, hover: true }))),
    cell("ub-11/tab-reception", "The Reception's tab", strip(roomTab({ name: "Reception", agents: 1 }))),
    cell("ub-11/tab-empty", "An empty room's tab", strip(roomTab({ name: "Design", agents: 0 }))),
  );
}

// --- UB-11b: the building in the city -----------------------------------------------------------------------------------------

// A building of the city: the facade over a footprint of 896 px and four floors, at the mip 1/8. Four floors have no back yard, so the picture is the
// building's box (`buildingBox`, 112 by 58 at this mip): the brackets go round the building and its label sits on the roof, as the world draws them.
// The building stands with its foot at y + 100.
const CITY = Object.freeze({ w: 896, floors: 4, m: 1 / 8 });
const CITY_BOX = buildingBox({ x: 0, y: 0, w: CITY.w }, CITY.floors);
const CITY_W = CITY_BOX.w * CITY.m;
const CITY_H = CITY_BOX.h * CITY.m;
const roofOf = (y) => y + 100 - CITY_H;

function cityBuilding(x, y, id, ...inside) {
  const art = artCanvas(once(`city-building|${id}`, () => paintBuildingFacade({ ...CITY, seed: seedOf(id) })), 1);
  return placeAt(sized(h("div", { class: "wb-gal-bld" }, art, ...inside), CITY_W, CITY_H), x + 24, roofOf(y));
}

// The label of the building at (x, y): its foot is at the middle of the roof.
function cityLabel(x, y, label) {
  return at(label, x + 24 + CITY_W / 2, roofOf(y));
}

function city(selected, { width = 632, left = 0, withTwin = false } = {}) {
  const pieces = PROJECTS.map(({ id, name }, i) => {
    const x = left + 24 + i * 200;
    return [cityBuilding(x, 90, id, selected === name ? brackets() : null), cityLabel(x, 90, buildingLabel({ name, selected: selected === name }))];
  }).flat();
  const focus = withTwin ? PROJECTS.find((p) => p.name === selected) : null;
  return stage(width, 232, ...pieces,
    withTwin ? at(twin(WORLD_WORDS.projects, PROJECTS.map(({ kind, id, name }) => ({ kind, id, name })), { focus: { kind: focus.kind, id: focus.id } }), 16, 16) : null);
}

function buildings(col) {
  col.append(
    cell("ub-11/city-default", "Default: one building per project, labelled with its name", city(null)),
    cell("ub-11/city-hover", "Under the pointer: Harbor app's label takes the theme edge and its building the brackets; a click moves the camera in and opens its building (world-layout REQ-56)", city("Harbor app")),
    cell("ub-11/city-focus", "With the keyboard's focus: the city's twin list “Projects” (today's words) shows while it holds the focus; Atlas docs is focused, so its label and building are marked; Enter opens it",
      city("Atlas docs", { width: 904, left: 272, withTwin: true })),
    cell("ub-11/blabel-alone", "Label alone", strip(buildingLabel({ name: "Northwind site" }))),
    cell("ub-11/blabel-selected", "Under the pointer or the focus", strip(buildingLabel({ name: "Harbor app", selected: true }))),
    cell("ub-11/blabel-long", "A long project name, cut at 200 px", strip(buildingLabel({ name: "Northwind site for the spring launch and the partner portal" }))),
  );
}

// --- UB-11b: each part alone ----------------------------------------------------------------------------------------------------

function parts(col) {
  const still = (who) => figureCanvas(LOOKS[who], { pose: "stand", dir: "down" }, 4);
  const hovered = twin("", [ROOM("marketing", "Marketing", 1, true), FIG("bruno", "Bruno", "waiting", "Marketing", 1, LOOKS.bruno),
    OBJ("board-engineering", boardHint("Engineering")), FIG("ada", "Ada", "working", "Engineering", 1, LOOKS.ada)]);
  const rows = [...hovered.querySelectorAll("button")];
  rows[3].classList.add("wb-gal-hover");
  col.append(
    cell("ub-11/part-clara", "Clara · stand, down, frame 0", still("clara")),
    cell("ub-11/part-ada", "Ada · stand, down, frame 0", still("ada")),
    cell("ub-11/part-bruno", "Bruno · stand, down, frame 0", still("bruno")),
    cell("ub-11/part-not-accepted", "Not accepted: the idle figure at half opacity and the pixel lock icon (new art, 3x)",
      stage(140, 160, at(figure("clara", "sit", "up", { state: "not-accepted", dim: true, scale: 4, setting: "none" }), 22, 16), at(missingArt(MISSING.lock), 0, 136))),
    cell("ub-11/part-brackets", "Brackets: the interface's selection mark", stage(140, 168, at(figure("ada", "stand", "down", { scale: 4, setting: "none", marked: true }), 22, 16))),
    cell("ub-11/part-marker", "Dashed marker", stage(80, 80, at(marker(), 16, 16))),
    cell("ub-11/part-empty-card", "Empty state card", strip(emptyCard(WORLD_WORDS.emptyRoom))),
    cell("ub-11/part-owl", "The owl", strip(missingArt(MISSING.owl))),
    cell("ub-11/part-twin-rows", "Twin rows alone: a room, a figure with a decision, an object, under the pointer", h("div", { class: "wb-gal-w260" }, ...rows)),
    cell("ub-11/part-twin-list", "The twin list alone, focus on Ada", twin("Northwind site", BUILDING_TWIN, { focus: BUILDING_TWIN[6] })),
  );
}

// --- UB-11c: the world's states -------------------------------------------------------------------------------------------------

function world(...pieces) {
  return h("div", { class: "wb-gal-world" }, ...pieces);
}

function states(col) {
  const officeTwin = [FIG("reception", "Reception", "idle", "Reception"), FIG("ada", "Ada", "working", "Engineering", 1, LOOKS.ada),
    FIG("bruno", "Bruno", "waiting", "Marketing", 1, LOOKS.bruno), FIG("clara", "Clara", "idle", "Design", 0, LOOKS.clara), OBJ("archive", "Open the Archive"), OBJ("control", "Open the control room")];
  const crowd = [{ kind: "building", id: "northwind-site", name: "Northwind site", agents: 26, notDrawn: 2 }, FIG("reception", "Reception", "idle", "Reception"),
    FIG("ada", "Ada", "working", "Engineering", 1, LOOKS.ada), FIG("bruno", "Bruno", "waiting", "Marketing", 1, LOOKS.bruno)];
  const tab = (name, agents) => at(roomTab({ name, agents }), 40, 120);
  col.append(
    cell("ub-11/city-no-project", "Empty, no project: “The service has no project. Start it with --project <folder>.” with the service’s start line and Copy; no guide is drawn, the top bar keeps only the brand, the inbox icon (“Waiting for you, nothing waits”), settings and help",
      world(at(noProjectCard({ command: "openhora serve --project northwind-site" }), 162, 120))),
    cell("ub-11/city-one-building", "One building: the one project the service holds, labelled with its name; the list holds it alone, and the swap button “Go to the next project” is not drawn (one project)",
      world(cityBuilding(272, 150, "northwind-site"), cityLabel(272, 150, buildingLabel({ name: "Northwind site" })))),
    cell("ub-11/city-no-canvas", "Error, canvas not available: a line, “This browser cannot draw the city. Every project is listed below.”, and the twin list “Projects” with one entry for each building (Up and Down move between them, Enter opens one)",
      world(at(canvasFallback("city", twin(WORLD_WORDS.projects, PROJECTS, { focus: PROJECTS[0] })), 132, 24))),
    cell("ub-11/building-no-area-agent", "Empty, no area agent: the corridor, Reception, Archive, control room and break room alone, dashed markers where the area rooms would stand, and the sentence “This project has no area agents in its configuration.”; the rail and the list hold the Reception alone; no command fills this place, so the sentence stands alone. (This state’s art is not exported yet: the building shown is the full one)",
      world(h("p", { class: "wb-gal-stage-label", text: MISSING.areaRooms }), at(roomTab({ name: "Reception", agents: 1 }), 40, 90), at(roomTab({ name: "Break room", agents: 0, opens: false }), 40, 300),
        at(marker(), 420, 80), at(marker(), 560, 80), at(marker(), 420, 260), at(emptyCard(WORLD_WORDS.noAreaAgent, { width: 220 }), 400, 160))),
    cell("ub-11/building-not-accepted", "Not accepted: the world last read dimmed, the terminal toast at the bottom right (“Configuration not accepted”, “Accept it in the terminal: copy the command and run it there.”, Dismiss and Copy), and no accept control; every state mark takes the not-accepted mark, the room tabs and figure labels are not drawn, and “Edit the office” is not drawn (UB-19b draws the same toast on the phone)",
      world(h("div", { class: "wb-blk-wp-dim" },
        at(figure("ada", "type", "up", { state: "not-accepted", setting: "none" }), 160, 150),
        at(figure("bruno", "raise_hand", "down", { state: "not-accepted", setting: "none" }), 360, 130),
        at(figure("clara", "sit", "up", { state: "not-accepted", setting: "none" }), 560, 150)))),
    cell("ub-11/office-no-canvas", "Error, canvas not available: a line, “This browser cannot draw the office. Every agent is listed below.”, and the twin list with one entry for each agent and each place",
      world(at(canvasFallback("office", twin("Northwind site", officeTwin, { focus: officeTwin[0] })), 132, 24))),
    cell("ub-11/more-than-24", "More than 24 agents: the first 24 are drawn and the rooms of the others are drawn empty; the twin list is open on the building’s entry, which says “2 more agents are not drawn; they are listed below.”",
      world(at(twin("Northwind site", crowd, { focus: crowd[0], wrap: true }), 200, 24))),
    cell("ub-11/reception-no-channel", "The Reception with no channel: a dashed marker where the channel object would stand and the card “No channel is set up yet.” in the room (the channel objects are not exported yet)",
      world(tab("Reception", 1), at(marker(), 380, 260), at(emptyCard(WORLD_WORDS.noChannel, { width: 180 }), 320, 150))),
    cell("ub-11/archive-no-source", "The Archive with no source: a dashed marker where the source object would stand and the card “No source yet. Add one with New source.” in the room (the Archive room is not exported yet; the camera is on the room beside the Reception)",
      world(tab("Archive", 0), at(marker(), 380, 260), at(emptyCard(WORLD_WORDS.noSource, { width: 200 }), 310, 150))),
  );
}

/** The section's states, in order: the figure states, the labels, the bubbles, the setting, choosing a figure, the rooms, the city, each part alone, the world's states. */
export function ub11(col) {
  figures(col);
  labels(col);
  bubbles(col);
  settings(col);
  choosing(col);
  rooms(col);
  buildings(col);
  parts(col);
  states(col);
}

// --- UB-32: the city world's art (CITY-WORLD, CW2a): the gallery stop ---------------------------------------------------------------
// The kit pieces at the kit sizes beside a person, a built lot in every dress with its base rects, the facade over a footprint in the garden lots, the plaza and the
// fountain, a ground tile, the mip chain and the dress's pieces. Every picture is painted by the art's own code once and shared by both columns.

const kept = new Map();
function once(key, make) {
  if (!kept.has(key)) kept.set(key, make());
  return kept.get(key);
}

const CITY_PROJECTS = [{ id: "northwind-site", cols: 5 }, { id: "harbor-app", cols: 3 }, { id: "atlas-docs", cols: 8 }];
const seedOf = (id) => hash32(id);

/** One picture with its caption, at a scale of the page's art (1 to 6, or 0.5). */
function pic(buf, scale, caption) {
  return h("figure", { class: "wb-gal-pic" }, artCanvas(buf, scale), h("p", { text: caption }));
}

function pics(...figs) {
  return h("div", { class: "wb-gal-pics" }, ...figs);
}

/** A facade of `cols` columns of 256 px, with half of its bays lit when `night`. */
function facadeOf(cols, floors, m = 1, night = false) {
  const w = cols * 256;
  const bays = w / 64;
  return once(`facade|${cols}|${floors}|${m}|${night}`, () => paintBuildingFacade({ w, seed: seedOf("northwind-site"), floors, lit: night ? litBaysOf(seedOf("northwind-site"), bays, bays / 4) : [], m }));
}

const TAG = (floors) => `${floors} floor${floors === 1 ? "" : "s"}, the roof above`;

function facadeSideBySide(col) {
  col.append(cell("ub-32/facade-side-by-side", "A3 · the facade's height is the project's floors (1 to 4) with the roof above (a roof band over the building's back yard), at 5 columns (1280 by 464 art px, shown at half size): a one-floor building shows the most roof and yard, a four-floor one the least",
    pics(...[1, 2, 3, 4].map((f) => pic(facadeOf(5, f), 0.5, TAG(f))))));
}

function facadeOptions(col) {
  const rows = (cols, scale, label) => pics(...[1, 2, 3, 4].map((f) => pic(facadeOf(cols, f), scale, `${label} · ${TAG(f)}`)));
  col.append(
    cell("ub-32/facade-3-columns", "3 columns (768 by 464 art px, at 1:1) with 1 to 4 floors", rows(3, 1, "3 columns")),
    cell("ub-32/facade-5-columns", "5 columns (1280 by 464, shown at half size) with 1 to 4 floors", rows(5, 0.5, "5 columns")),
    cell("ub-32/facade-8-and-13", "8 columns (2048 by 464) and 13 columns (3328 by 464), shown at half size, with 2 floors", pics(
      pic(facadeOf(8, 2), 0.5, "8 columns · 2 floors"), pic(facadeOf(13, 2), 0.5, "13 columns · 2 floors"))),
  );
}

function facadeMips(col) {
  const strip = (cols, floors, night) => pics(
    pic(facadeOf(cols, floors, 1, night), cols > 5 ? 0.5 : 1, `${cols} columns · 1:1 (shown at ${cols > 5 ? "half size" : "its size"})`),
    ...[1 / 2, 1 / 4, 1 / 8, 1 / 16].map((m) => pic(facadeOf(cols, floors, m, night), 1, `${m === 0.5 ? "1/2" : `1/${1 / m}`} · ${facadeOf(cols, floors, m, night).w} by ${facadeOf(cols, floors, m, night).h} px, at its own size`)));
  col.append(
    cell("ub-32/facade-mips-day", "The facade at each level, by day (the mip each city level shows): 3, 5 and 8 columns, 2 floors", h("div", { class: "wb-gal-pics-col" }, strip(3, 2, false), strip(5, 2, false), strip(8, 2, false))),
    cell("ub-32/facade-mips-night", "The same at night with half of the bays lit (every storey's window of a lit bay is warm)", h("div", { class: "wb-gal-pics-col" }, strip(3, 2, true), strip(5, 2, true), strip(8, 2, true))),
  );
}

/** The ten facade styles at 5 columns and 1 floor (the deepest roof and yard), each with 0, 4 and 8 eighths of its bays lit, at half size. */
function facadeStyles(col) {
  const bays = 20;
  const one = (seed, eighths) => once(`style|${seed}|${eighths}`, () => paintBuildingFacade({ w: 1280, seed, floors: 1, lit: litBaysOf(seed, bays, (bays * eighths) / 16) }));
  col.append(cell("ub-32/facade-styles", "A3 · the facade styles (brick, light brick, concrete, stucco, glass, dark brick, green panel, sandstone, navy, mint) at 5 columns and 1 floor, each with 0, 4 and 8 eighths of its bays lit, at half size: the roof on every style",
    h("div", { class: "wb-gal-pics-col" }, ...[0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map((seed) => pics(...[0, 4, 8].map((e) => pic(one(seed, e), 0.5, `style ${seed} · ${e} eighths lit`)))))));
}


// --- the facade's top (CITY-LOOK, CL3; A4) --------------------------------------------------------------------------------------

/** The crop of the December city around a building at 1:1: its ground tiles, its facade at its footprint (the picture the world shows), 160 px of the street each side. */
const CROP = { left: 160, top: 40, bottom: 120 };

/**
 * The ground and the facade of one building of a two-building city in the December dress, as the world shows them at the facade level: `paint` is the facade painter
 * (the gallery's own, or another tree's for a comparison), `floors` the building's floors, `night` the evening's tint with the lit bays' windows left warm. The lamps'
 * light pools are not drawn.
 * The options are `floors`, `night`, `index` (which of the two buildings), `cols` and `paint` (the facade painter).
 */
export function facadeTopCrop({ floors, night, index = 0, cols = 3, paint = paintBuildingFacade }) {
  return once(`crop|${floors}|${night}|${index}|${cols}|${paint === paintBuildingFacade}`, () => {
    const projects = [{ id: "harbor-app", cols }, { id: "atlas-docs", cols }];
    const plan = cityPlan(projects);
    const f = plan.buildings[index];
    const w = f.w + 2 * CROP.left;
    const h = BUILDING.h + CROP.top + CROP.bottom;
    const x0 = f.x - CROP.left;
    const y0 = f.y - CROP.top;
    const out = new PixelBuf(w, h);
    for (let ty = Math.floor(y0 / TILE_PX); ty <= Math.floor((y0 + h - 1) / TILE_PX); ty++) {
      for (let tx = Math.floor(x0 / TILE_PX); tx <= Math.floor((x0 + w - 1) / TILE_PX); tx++) out.draw(paintGroundTile({ tx, ty, slice: plan, dress: "christmas" }), tx * TILE_PX - x0, ty * TILE_PX - y0);
    }
    const seed = seedOf(f.id);
    const bays = f.w / BUILDING.bay;
    const lit = night ? litBaysOf(seed, bays, bays / 4) : [];
    const pic = paint({ w: f.w, seed, floors, lit, dress: "christmas", x: f.x, y: f.y });
    const at = { x: CROP.left, y: CROP.top };
    out.draw(pic, at.x, at.y);
    if (night) {
      // the evening: the ambient colour multiplied over the whole crop but the lit bays' windows, which stay warm (the world's night tint)
      const [r, g, b] = ambientAt(22.5).outside;
      const keep = new Uint8ClampedArray(pic.data);
      const m = facadeMetrics(f.w, floors, BUILDING.doorX);
      const warm = [];
      for (const bay of lit) {
        for (const sy of m.storeys) warm.push([bay * BUILDING.bay + 18, sy + 20, BUILDING.winW, BUILDING.winH]);
        const gx = bay * BUILDING.bay + 6;
        if (!(gx + 52 > m.doorX - 14 && gx < m.doorX + BUILDING.doorW + 14)) warm.push([gx, m.ground + 44, 52, 48]);
      }
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
        const k = (y * w + x) * 4;
        out.data[k] = (out.data[k] * r) / 255;
        out.data[k + 1] = (out.data[k + 1] * g) / 255;
        out.data[k + 2] = (out.data[k + 2] * b) / 255;
      }
      for (const [wx, wy, ww, wh] of warm) for (let y = wy; y < wy + wh; y++) for (let x = wx; x < wx + ww; x++) {
        const k = (y * pic.w + x) * 4;
        const o = ((y + at.y) * w + x + at.x) * 4;
        out.data[o] = keep[k];
        out.data[o + 1] = keep[k + 1];
        out.data[o + 2] = keep[k + 2];
      }
    }
    return out;
  });
}

function facadeTop(col) {
  const pair = (night, scale) => pics(
    pic(facadeTopCrop({ floors: 1, night, index: 0 }), scale, `1 floor · ${night ? "night" : "day"}`),
    pic(facadeTopCrop({ floors: 4, night, index: 1 }), scale, `4 floors · ${night ? "night" : "day"}`));
  col.append(cell("ub-32/facade-top", "The top of the facade (A4: a thin roof band, and above it the building's own back yard), in the December dress, for a 1-floor and a 4-floor building of 3 columns, by day and by night at 1/2 and the day at 1:1, and a 5-column row. A one-floor building is 252 rows of building and 212 of yard; a four-floor one has no band and ends at its cornice. The ground is the city's own; the lamps' pools of light are not drawn",
    h("div", { class: "wb-gal-pics-col" },
      pair(false, 0.5), pair(true, 0.5), pair(false, 1),
      pics(pic(paintBuildingFacade({ w: 1280, seed: seedOf("atlas-docs"), floors: 1, dress: "christmas", x: 0, y: 0 }), 0.5, "5 columns · 1 floor"),
        pic(paintBuildingFacade({ w: 1280, seed: seedOf("atlas-docs"), floors: 4, dress: "christmas", x: 0, y: 0 }), 0.5, "5 columns · 4 floors")))));
}

function facadeKinds(col) {
  const seed = seedOf("harbor-app");
  const one = (ground, cornice) => once(`kinds|${ground}|${cornice}`, () => paintBuildingFacade({ w: 768, seed, floors: 2, dress: null, kinds: { ground, cornice }, m: 0.5 }));
  const names = ["shopfront", "lobby", "arcade"];
  const cornices = ["flat", "dentil", "stepped"];
  col.append(cell("ub-32/facade-kinds", "The 3 ground storeys (shopfront, lobby, arcade) by the 3 cornices (flat, dentil, stepped), on one building of 3 columns and 2 floors, at 1/2",
    h("div", { class: "wb-gal-pics-col" }, ...[0, 1, 2].map((g) => pics(...[0, 1, 2].map((c) => pic(one(g, c), 1, `${names[g]} · ${cornices[c]}`)))))));
}

function decorSizes(col) {
  const figureBuf = figureBufOf();
  const rowOf = (kind, variant) => SIZES[variant ? `${kind}:${variant}` : kind];
  const piece = (kind, variant, art, seed, label) => {
    const r = rowOf(kind, variant);
    return pic(decorPiece(kind, variant, art, seed), 2, `${label} · ${r.w} by ${r.h}, foot ${r.ax}, ${r.ay}, base ${r.bw}`);
  };
  col.append(
    cell("ub-32/decor-sizes", "Each kit piece beside a person (24 by 37, at 2x), at the kit's own size and Habblaud's proportion (the tree 1.3 figures, the lamp 0.97): the picture is the kit's (the bench and the parasol Habblaud's), and each caption gives its size-table row (the box, the foot and the base the placer reads). The second line is the dressed variants: the Christmas and Halloween lamps, the Christmas sign, a tree in snow, a tree with its web, a snow pine, the two tombstones and the snow bank.",
      pics(pic(figureBuf, 2, "a person · 24 by 37"),
        piece("lamp", null, null, 1, "street lamp"), piece("tree", null, null, 1, "round tree"), piece("pine", null, null, 1, "pine"), piece("hedge", null, null, 1, "hedge"),
        piece("bench", null, null, 1, "bench"), piece("table", null, null, 0, "cafe table"), piece("parasol", null, null, 0, "patio umbrella")),
      pics(pic(figureBuf, 2, "a person · 24 by 37"),
        piece("lamp", "christmas", null, 1, "lamp, Christmas"), piece("lamp", "halloween", null, 1, "lamp, Halloween"), piece("sign", "christmas", null, 1, "sign, Christmas"),
        piece("tree", null, { snowBanks: true }, 3, "tree, snow with lights"), piece("tree", null, { last: true }, 2, "tree, web"), piece("pine", null, { snowBanks: true }, 1, "pine, snow"),
        piece("tombstone", null, null, 0, "tombstone, rounded"), piece("tombstone", null, null, 1, "tombstone, cross"), piece("snowBank", null, null, 1, "snow bank"))),
  );
}

/** Whether two pictures are the same pixels. */
const samePixels = (a, b) => a.w === b.w && a.h === b.h && a.data.every((v, i) => v === b.data[i]);

/**
 * Every piece of the city beside its source: the picture the city draws (`decorPiece`) on the left, the wireframes' drawing on the right where they have one (the
 * pieces of canvas UB-30, painted by the registry the wireframes were exported from, or the plain pieces of the outside picture UB-31), else Habblaud's picture
 * (the port itself), and a word that says whether the two are the same pixels. A piece that has neither is marked as the city's own.
 */
function pieceSources(col) {
  const WF30 = (id) => () => paintPiece(id, 0);
  /** [label, kind, variant, art, seed, source, from] */
  const rows = [
    ["street lamp", "lamp", null, null, 1, () => lamp(), "wireframes UB-31"],
    ["lamp, Christmas", "lamp", "christmas", null, 1, WF30("out.lamp-lights"), "wireframes UB-30"],
    ["lamp, Halloween", "lamp", "halloween", null, 1, WF30("out.lamp-halloween"), "wireframes UB-30"],
    ["round tree", "tree", null, null, 1, () => roundTree(), "wireframes UB-31"],
    ["tree, snow", "tree", null, { snowBanks: true }, 1, WF30("out.tree-snow"), "wireframes UB-30"],
    ["tree, lights", "tree", null, { snowBanks: true }, 3, WF30("out.tree-lights"), "wireframes UB-30"],
    ["tree, cobweb", "tree", null, { last: true }, 2, WF30("out.tree-cobweb"), "wireframes UB-30"],
    ["pine", "pine", null, null, 1, () => pine(), "wireframes UB-31"],
    ["pine, snow", "pine", null, { snowBanks: true }, 1, WF30("out.pine-snow"), "wireframes UB-30"],
    ["hedge", "hedge", null, null, 1, () => hedge(), "wireframes UB-31"],
    ["hedge, snow", "hedge", null, { snowBanks: true }, 1, WF30("out.hedge-snow"), "wireframes UB-30"],
    ["entrance sign", "sign", null, null, 1, () => entranceSign(), "wireframes UB-31"],
    ["sign, wreath", "sign", "christmas", null, 1, WF30("out.sign-wreath"), "wireframes UB-30"],
    ["flower bed", "flowers", null, null, 1, () => flowerBed(false), "wireframes UB-31"],
    ["snowman", "snowman", null, null, 1, WF30("winter.prop"), "wireframes UB-29"],
    ["pumpkin", "pumpkin", null, null, 1, WF30("halloween.pumpkin"), "wireframes UB-23"],
    ["path lantern", "lantern", null, null, 1, WF30("out.path-lantern"), "wireframes UB-30"],
    ["tombstone, rounded", "tombstone", null, null, 0, WF30("out.tomb-rounded"), "wireframes UB-30"],
    ["tombstone, cross", "tombstone", null, null, 1, WF30("out.tomb-cross"), "wireframes UB-30"],
    ["snow bank", "snowBank", null, null, 1, WF30("out.snow-bank"), "wireframes UB-30"],
    ["sunflower", "sunflower", null, null, 1, WF30("out.sunflower"), "wireframes UB-30"],
    ["bonfire", "bonfire", null, null, 1, WF30("june.bonfire"), "wireframes UB-25"],
    ["beach towel", "towel", null, null, 1, WF30("out.towel"), "wireframes UB-30"],
    ["entrance path", "path", null, null, 1, () => STREET.path(), "wireframes UB-31 (kit pavement)"],
    ["patio deck", "patio", null, null, 1, () => STREET.patio(), "wireframes UB-31 (deck boards)"],
    ["patio umbrella", "parasol", null, null, 1, () => STREET.umbrella(), "wireframes UB-31 (kit patioUmbrella)"],
    ["bench", "bench", null, null, 1, () => PROPS.bench(), "Habblaud props.ts"],
    ["cafe table", "table", null, null, 0, () => PROPS.cafeTable(0), "Habblaud props.ts"],
    ["bush", "bush", null, null, 1, () => PROPS.bush(1), "Habblaud props.ts"],
    ["rock", "rock", null, null, 1, () => PROPS.rock(1), "Habblaud props.ts"],
    ["fountain", "fountain", null, null, 1, () => fountainPicture(), "Habblaud ground.ts"],
    ["tuft of flowers", "tuft", null, null, 1, null, "the city's own (neither the wireframes nor Habblaud draw one)"],
  ];
  const figs = rows.flatMap(([label, kind, variant, art, seed, source, from]) => {
    const mine = decorPiece(kind, variant, art, seed);
    if (!source) return [pic(mine, 2, `${label} · ${from}`), pic(mine, 2, "no source picture")];
    const src = source();
    return [pic(mine, 2, `${label} · the city's picture`), pic(src, 2, `${from} · ${samePixels(mine, src) ? "the same pixels" : "different pixels"}`)];
  });
  col.append(cell("ub-32/piece-sources", "Each piece of the city beside its source (CITY-LOOK, the maintainer's decision of 2026-12-22: the pictures are the wireframes' drawings, and Habblaud's where the wireframes draw none): left, the picture the city paints; right, the wireframes' drawing (the registry that canvas UB-30 was exported from, or the plain pieces of the outside picture UB-31) or Habblaud's, with whether the two are the same pixels", pics(...figs)));
}

/** The ground of the lot of the first project of a plan at 1:1, with its facade, for a dress: the tiles under it, the facade where the footprint stands and the base rects outlined. */
function builtLot(cols, dress) {
  return once(`built|${cols}|${dress}`, () => {
    const plan = cityPlan([{ id: "northwind-site", cols }]);
    const f = plan.buildings[0];
    const lot = plan.lots.find((l) => l.project === f.id);
    const blk = plan.blocks.find((b) => b.b.x === f.b.x && b.b.y === f.b.y);
    const here = blockDecor(plan, blk.b, dress);
    const w = lot.w;
    const out = new PixelBuf(w, lot.h);
    for (let ty = Math.floor(lot.y / TILE_PX); ty <= Math.floor((lot.y + lot.h - 1) / TILE_PX); ty++) {
      for (let tx = Math.floor(lot.x / TILE_PX); tx <= Math.floor((lot.x + w - 1) / TILE_PX); tx++) out.draw(paintGroundTile({ tx, ty, slice: plan, dress }), tx * TILE_PX - lot.x, ty * TILE_PX - lot.y);
    }
    out.draw(paintBuildingFacade({ w: f.w, seed: seedOf("northwind-site"), floors: 2, lit: [], dress }), f.x - lot.x, f.y - lot.y);
    // the picture is the built parcel only: the counts are of what stands inside it (the patio and the summer hooks of the east garden are outside)
    const inLot = (it) => it.x >= lot.x && it.x < lot.x + lot.w && it.y >= lot.y && it.y < lot.y + lot.h;
    const shown = here.items.filter(inLot);
    for (const it of shown) {
      const r = SIZES[it.variant ? `${it.kind}:${it.variant}` : it.kind];
      if (!r || it.kind === "path" || it.kind === "patio") continue;
      const x = Math.round(it.x - r.bw / 2 - lot.x);
      const y = it.y - 3 - lot.y;
      out.rect(x, y, r.bw, 1, "#ff2fd2");
      out.rect(x, y + 5, r.bw, 1, "#ff2fd2");
      out.rect(x, y, 1, 6, "#ff2fd2");
      out.rect(x + r.bw - 1, y, 1, 6, "#ff2fd2");
    }
    return { buf: out, dropped: here.dropped.filter(inLot).length, placed: shown.length };
  });
}

function noOverlap(col) {
  const ids = [null, ...Object.keys(CITY_DRESSES)];
  col.append(
    cell("ub-32/no-overlap", "A built lot of 3 and of 8 columns in the plain dress and in each of the eight dresses of the calendar, at 1:1, with the base rect of every piece outlined in pink and the number of pieces the placer placed and dropped in the parcel (the picture is the built parcel only, the gardens and the patio are outside it): no two pieces meet, nothing stands on the entrance path but what belongs there, and a piece that has no free place is dropped, never drawn over another.",
      h("div", { class: "wb-gal-pics-col" }, ...[3, 8].flatMap((cols) => ids.map((id) => {
        const lot = builtLot(cols, id);
        return pics(pic(lot.buf, 1, `${cols} columns · ${id || "plain"} · ${lot.placed} placed, ${lot.dropped} dropped`));
      })))),
  );
}

function figureBufOf() {
  return once("figure", () => renderCharacter({ appearance: LOOKS.ada, dir: "down", pose: "stand", frame: 0 }).buf);
}

function cityOf() {
  return once("city", () => {
    const plan = cityPlan(CITY_PROJECTS);
    return { plan };
  });
}

/** The ground of one lot at 1:1, from its tiles, or at a mip from the low painter. */
function lotPicture(lot, m) {
  const { plan } = cityOf();
  return once(`lot|${lot.x}|${lot.y}|${m}`, () => {
    if (m !== 1) return paintCityLow(plan, null, m, { x: lot.x, y: lot.y, w: LOT.w, h: LOT.h });
    const out = new PixelBuf(LOT.w, LOT.h);
    for (let ty = Math.floor(lot.y / TILE_PX); ty <= Math.floor((lot.y + LOT.h - 1) / TILE_PX); ty++) {
      for (let tx = Math.floor(lot.x / TILE_PX); tx <= Math.floor((lot.x + LOT.w - 1) / TILE_PX); tx++) out.draw(paintGroundTile({ tx, ty, slice: plan, dress: null }), tx * TILE_PX - lot.x, ty * TILE_PX - lot.y);
    }
    return out;
  });
}

function plazaAndGround(col) {
  const { plan } = cityOf();
  const plaza = plan.lots.find((l) => l.kind === "plaza");
  const blk = plan.blocks[0];
  const tx = Math.floor((blk.x + blk.w + 16) / TILE_PX);
  const ty = Math.floor((blk.y + blk.h + 16) / TILE_PX);
  col.append(
    cell("ub-32/plaza-and-fountain", "The plaza lot (stone paving, the marble ring, the lawn beds, benches and lamps) with the fountain, at 1:1 and at 1/4, and the fountain alone at 3x (one still frame of the water)",
      pics(pic(lotPicture(plaza, 1), 1, "the plaza lot at 1:1"), pic(lotPicture(plaza, 1 / 4), 1, "1/4"), pic(fountainPicture(), 3, `fountain · ${SIZES.fountain.w} by ${SIZES.fountain.h}`))),
    cell("ub-32/ground-tile", "A ground tile (512 by 512): the corner where a block's south street meets the street to its east: the road with its middle dashes and a crossing, the sidewalk with its kerb, the walled lawn and its decor",
      pics(pic(once(`tile|${tx}|${ty}`, () => paintGroundTile({ tx, ty, slice: plan, dress: null })), 1, `tile ${tx}, ${ty}`))),
  );
}

/** A plan of `n` projects of `cols` columns, once. */
function planOf(n, cols) {
  return once(`plan|${n}|${cols}`, () => cityPlan(Array.from({ length: n }, (_, i) => ({ id: `p${i}`, cols }))));
}

/** The ground of a rect of a plan at 1:1, put together from its tiles, as the world paints it. */
function groundRect(plan, rect, dress = null) {
  return once(`ground|${plan.key}|${rect.x}|${rect.y}|${rect.w}|${rect.h}|${dress}`, () => {
    const out = new PixelBuf(rect.w, rect.h);
    for (let ty = Math.floor(rect.y / TILE_PX); ty <= Math.floor((rect.y + rect.h - 1) / TILE_PX); ty++) {
      for (let tx = Math.floor(rect.x / TILE_PX); tx <= Math.floor((rect.x + rect.w - 1) / TILE_PX); tx++) out.draw(paintGroundTile({ tx, ty, slice: plan, dress }), tx * TILE_PX - rect.x, ty * TILE_PX - rect.y);
    }
    return out;
  });
}

/** A block with its sidewalk, or a lot of it with the sidewalks north and south. */
const ringOf = (r, sides = true) => ({ x: r.x - (sides ? SIDEWALK : 0), y: r.y - SIDEWALK, w: r.w + (sides ? 2 * SIDEWALK : 0), h: r.h + 2 * SIDEWALK });
const halfOf = (key, buf) => once(`half|${key}`, () => halve(buf));

/** Two park blocks of each template from a real plan, one as the template is and one mirrored. */
function parkCases() {
  const plan = planOf(30, 3);
  return PARK_TEMPLATES.map((template) => ({
    plan,
    template,
    blocks: [false, true].map((mirrored) => plan.blocks.find((b) => b.kind === "park" && parkTemplate(b.b) === template && !!(partsOf(plan, b.b).lots[0].seed & 64) === mirrored)),
  }));
}

/** The 1152 px of a park block that show its template's heart, from the west edge (mirrored with the park). */
const PARK_CROP = Object.freeze({ promenade: 576, lake: 576, garden: 1152, grove: 1152, meadow: 1920 });

function parkRow(col) {
  const figs = parkCases().flatMap(({ plan, template, blocks }) => blocks.flatMap((blk, i) => {
    if (!blk) return [];
    const at = i ? blk.w - PARK_CROP[template] - 1152 : PARK_CROP[template];
    const crop = { x: blk.x + at, y: blk.y - SIDEWALK, w: 1152, h: blk.h + 2 * SIDEWALK };
    const name = `${template} · block ${blk.b.x}, ${blk.b.y}${i ? " · mirrored" : ""}`;
    return [pic(groundRect(plan, crop), 1, `${name} · 1152 px at 1:1`), pic(halfOf(`park|${template}|${i}`, groundRect(plan, ringOf(blk))), 1, `${name} · the whole block at 1/2`)];
  }));
  col.append(cell("ub-32/park-templates", "The five park templates (CITY-LOOK 3.3), each on two blocks of one plan, the second with its mirror bit set: 1152 px at 1:1, then the whole block at 1/2", h("div", { class: "wb-gal-pics-col" }, pics(...figs))));
}

/** The first garden of a plan of 30 projects of `cols` columns that a predicate takes: its plan and lot. The predicate reads the lot and its block. */
function gardenWhere(cols, test = (l, blk) => true) {
  const plan = planOf(30, cols);
  const lot = plan.lots.find((l) => l.kind === "garden" && test(l, plan.blocks[plan.index.get(`${l.b.x},${l.b.y}`)]));
  return lot ? { plan, lot } : null;
}

function gardenPic(found, label) {
  if (!found) return [];
  const { plan, lot } = found;
  return [pic(groundRect(plan, ringOf(lot, false)), 1, `${label} · ${lot.w} px · block ${lot.b.x}, ${lot.b.y} · 1:1`)];
}

function gardenRow(col) {
  // the garden at the street takes the four templates: 6 columns leave it 768 px, 8 leave one garden of 1312 whose patio keeps 290 and the template the rest
  const atStreet = (l, blk) => l.x + l.w === blk.x + blk.w;
  const templates = GARDEN_TEMPLATES.flatMap((template) => [6, 8].flatMap((cols) => gardenPic(gardenWhere(cols, (l, blk) => atStreet(l, blk) && gardenTemplate(l.b, true) === template), template)));
  // the lawns a patio leaves: 3 and 12 columns leave 320 px with the patio in it, 11 leave 576 and 10 leave a small lawn beside the patio
  const narrow = [
    ...gardenPic(gardenWhere(3), "the patio's lawn"), ...gardenPic(gardenWhere(11), "the patio's lawn"), ...gardenPic(gardenWhere(10), "lawn beside the patio"),
  ];
  const plan = planOf(30, 3);
  const square = plan.blocks.find((b) => b.kind === "square");
  col.append(cell("ub-32/gardens-square", "The four gardens (CITY-LOOK 3.4 and CC) on the garden at the street, without a patio and beside one, the lawns that hold a patio (320 and 576 px, and a small lawn beside it), and the square whole at 1/2: its two wings and the plaza",
    h("div", { class: "wb-gal-pics-col" }, pics(...templates), pics(...narrow), pics(pic(halfOf("square", groundRect(plan, ringOf(square))), 1, "the square at 1/2")))));
}

/** The lake of a block of a plan, cut out with its walk. */
function lakePic(plan, blk, label) {
  const walk = blockDecor(plan, blk.b, null).features.find((f) => f.f === "walk");
  const x0 = Math.min(...walk.outer.map(([cx, , rx]) => cx - rx)) - 8;
  const x1 = Math.max(...walk.outer.map(([cx, , rx]) => cx + rx)) + 8;
  const y0 = Math.min(...walk.outer.map(([, cy, , ry]) => cy - ry)) - 8;
  const y1 = Math.max(...walk.outer.map(([, cy, , ry]) => cy + ry)) + 8;
  const rect = { x: Math.floor(x0), y: Math.floor(y0), w: Math.ceil(x1 - x0), h: Math.ceil(y1 - y0) };
  return pic(groundRect(plan, rect), 1, label);
}

function pondRow(col) {
  // 12 lakes of different signatures from the garden lakes of one plan, all of one size, so the shapes compare: a building of 8 columns stands alone, with a lawn
  // wide enough for a lake at the street
  const plan = planOf(60, 8);
  const seen = new Set();
  const small = [];
  for (const blk of plan.blocks) {
    if (small.length >= 12) break;
    if (blk.kind !== "project") continue;
    const pond = blockDecor(plan, blk.b, null).features.find((f) => f.f === "pond");
    if (!pond || seen.has(pond.sig)) continue;
    seen.add(pond.sig);
    small.push(lakePic(plan, blk, `signature ${pond.sig}`));
  }
  const island = plan.blocks.find((b) => b.kind === "park" && blockDecor(plan, b.b, null).features.some((f) => f.f === "pond" && f.island.length));
  const large = island ? [lakePic(plan, island, "a park's large lake with its island")] : [];
  col.append(cell("ub-32/ponds", "The lakes (CITY-LOOK 3.5): 12 of the 25 shapes, captioned by their signature, each with its walk, reeds and rocks at 1:1, and one large lake with its island", h("div", { class: "wb-gal-pics-col" }, pics(...small), pics(...large))));
}

/** The deck of the first project's patio with 60 px around it, in the plain dress and each dress of the calendar. */
function patioRow(col) {
  const plan = cityPlan([{ id: "northwind-site", cols: 5 }]);
  const f = plan.buildings[0];
  const east = partsOf(plan, f.b).lots.find((l) => l.patio === f.id);
  const rect = { x: east.x - 60, y: f.y + f.h - 172 - 60, w: 260 + 120, h: 170 + 120 };
  const figs = [null, ...Object.keys(CITY_DRESSES)].map((id) => pic(groundRect(plan, rect, id), 1, `the patio · ${id || "plain"} · 1:1`));
  col.append(cell("ub-32/patio", "A project's patio (CITY-LOOK CL2c) with 60 px around it, at 1:1, in the plain dress and in each of the eight dresses of the calendar: a flower border at the back, two pairs of cafe tables, a lamp post on the inner side of each umbrella, a bench on the outer side and a planter border open in the middle. June adds the bonfire and the flag line, summer the towel", pics(...figs)));
}

function chains(col) {
  const strip = (label, buf) => pics(...mipChain(buf).map(({ m, buf: b }) => pic(b, m === 1 ? 1 : 2, `${label} · ${m === 1 ? "1" : `1/${1 / m}`} · ${b.w} by ${b.h}${m === 1 ? "" : ", shown at 2x"}`)));
  col.append(cell("ub-32/mip-chain", "The mip chain (1, 1/2, 1/4, 1/8, 1/16: each a 2 by 2 average of the one before, premultiplied by the alpha): a round tree, a pine and a 3-column facade", h("div", { class: "wb-gal-pics-col" },
    strip("round tree", decorPiece("tree", null, null, 1)), strip("pine", decorPiece("pine", null, null, 1)), strip("facade, 3 columns", facadeOf(3, 2)))));
}

const DRESS_ROWS = [["lamp", "christmas"], ["lamp", "halloween"], ["sign", "christmas"], ["lantern", null], ["snowman", null], ["bonfire", null], ["towel", null], ["sunflower", null], ["pumpkin", null], ["patioLine", null]];

function dresses(col) {
  const art = { snowBanks: true, lawn: "snow" };
  col.append(
    cell("ub-32/dress-pieces", "The dressed pieces and the dress items the size table lists, at 2x, each with its row: the Christmas and Halloween lamps at the kit's size, the Christmas sign, the Halloween path lantern, the snowman, the Halloween pumpkin, the June bonfire, the summer towel and sunflower, the June patio line (the patio hooks stand only beside a patio)",
      pics(...DRESS_ROWS.map(([kind, variant]) => pic(decorPiece(kind, variant, null, 1), 2, `${kind}${variant ? `:${variant}` : ""} · ${SIZES[variant ? `${kind}:${variant}` : kind].w} by ${SIZES[variant ? `${kind}:${variant}` : kind].h}`)),
        pic(decorPiece("tree", null, art, 3), 1, "a tree in snow, with its lights"), pic(OUTDOOR.treeIn("snow"), 2, "the kit's snow tree, 36 by 48 (for the size)"))),
    cell("ub-32/dress-facades", "The facade of a 3-column building in each of the eight dresses of the calendar: the hooks dress a facade of any width, at half size",
      pics(...Object.keys(CITY_DRESSES).map((id) => pic(once(`dress|${id}`, () => paintBuildingFacade({ w: 768, seed: seedOf("harbor-app"), floors: 2, lit: [], dress: id })), 0.5, id)))),
  );
}

/** The gallery's block of the city world's art (the gallery stop of CITY-WORLD's CW2a). */
/** The block's parts, in order: each draws its own cells, so that a test can draw them a few at a time (together they paint for most of a minute). */
export const CITY_WORLD_ART_PARTS = Object.freeze([
  facadeSideBySide, facadeOptions, facadeMips, facadeStyles, facadeTop, facadeKinds, decorSizes, pieceSources, noOverlap, plazaAndGround, parkRow, gardenRow, pondRow, patioRow, chains, dresses,
]);

export const CITY_WORLD_ART_BLOCK = {
  id: "ub-32",
  title: "UB-32 · City world art",
  draw(col) {
    for (const part of CITY_WORLD_ART_PARTS) part(col);
  },
};
