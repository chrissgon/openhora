// @ts-check
// The world of the new page (D-12 of the interface plan): a project's building as SCREEN-3's `buildingBackdrop` takes it (`BuildingWorld`), built from
// the project's answers, its painter (the outside of the building the art's own code paints, js/office/art/decor/scenes.js), each agent's look
// (js/office/look.js) and the route a room's tab opens. Pure: no document, no client, no storage; the shell and the mounts call it on each reload.
//
// What the world holds (world-layout REQ-1, REQ-4, REQ-35, REQ-82): the Reception, the Archive, the control room, one room per area in the configuration's
// order and the shared break room, in that order (the twin list's); each room with its agents and an amber dot while a decision of it waits; one figure
// per agent, in its area's room, with its state (activity REQ-42's precedence, the chrome's `agentStates`), its open decisions and its look.
//
// Grounding (D-4): the art the port holds is the outside of the building and its lower row only (the break room and one area room, which the art draws as
// Marketing). So the area room of `marketing`, or else the first area, stands in the art's area room and the break room in its own; every other room has
// no tab on the art and is named in the caption "building art not exported yet" over the floors above, as the screens page draws it. A figure is drawn
// only where the art holds its place: at a desk or the board of the art's area room, and an idle agent of any area in the break room (REQ-59); the others
// stay in the twin list. The world is this default whatever the stored layout (G-27, REQ-35, REQ-83) holds: the port draws the art's fixed rooms. Its
// dress is the clock's (G-6, `dressOf`): the holiday of the project's language on the runtime's date, or none while the clock or the configuration is
// not read (no season: the clock's zone gives no hemisphere the page can tell). A working figure carries its newest step (the doing-now read, G-24).

import { PLANNING, RECEPTION, agentStates, areasOf, isAccepted, newestSteps, shownName } from "./models/chrome.js";
import { dressOn } from "../blocks/world-dress-date.js";
import { OBJECT_RULES, controlHash, objectHash } from "./routes.js";
import { lookFor } from "../office/look.js";
import { outside } from "../office/art/decor/scenes.js";

/**
 * @typedef {import("../screens/building_view.js").BuildingWorld} BuildingWorld
 * @typedef {import("../screens/building_view.js").BuildingPainter} BuildingPainter
 * @typedef {import("../screens/building_view.js").Camera} Camera
 * @typedef {import("../screens/building_view.js").Dress} Dress
 * @typedef {import("../screens/building_view.js").Pixels} Pixels
 * @typedef {import("../screens/building_view.js").Point} Point
 * @typedef {import("../screens/building_view.js").WorldRoom} WorldRoom
 * @typedef {import("../screens/building_view.js").WorldFigure} WorldFigure
 * @typedef {import("../screens/building_view.js").WorldNote} WorldNote
 * @typedef {import("../blocks/world-labels.js").BubbleSetting} BubbleSetting
 * @typedef {import("../blocks/world-labels.js").WorldState} WorldState
 * @typedef {import("../office/art/character/appearance.js").Appearance} Appearance
 * @typedef {import("./models/chrome.js").ProjectEntry} ProjectEntry
 * @typedef {import("./models/chrome.js").ProjectReads} ProjectReads
 * @typedef {import("./models/chrome.js").AgentRow} AgentRow
 */

/** The ids of the rooms that are not a board: none passes the board route's rule, so no area key can take one (REQ-4: each opens its own panel or nothing). */
export const ROOM_IDS = Object.freeze({ archive: "place:archive", control: "place:control", breakRoom: "place:break-room" });

/** The rooms' names as the tabs and the twin list show them (REQ-4). */
export const ROOM_NAMES = Object.freeze({ archive: "Archive", control: "Control room", breakRoom: "Break room" });

/** The scale of the art and its camera for each layout: the screens' default frames (s3-c, s3-p), the break room's tab where the boards draw it. */
export const SCALE = 2;
/** @type {Camera} */
export const CAMERA = Object.freeze({ desk: Object.freeze({ x: -234, y: 338 }), phone: Object.freeze({ x: -1110, y: 324 }) });

/**
 * The art's geometry, in art pixels (scenes.js `building`): the break room from x 310 and the area room from x 670, their top edges at y 0; the area room's
 * desks at x 700 to 910 (every 70) on the rows y 60 and 160; the break room's table round (480, 170) and its counter along y 20 to 44. A figure's point is
 * its top left corner (the figure is 24 by 34, its feet at row 31).
 */
const ART = Object.freeze({
  breakRoom: { x: 310, y: 0 },
  areaRoom: { x: 670, y: 0 },
  /** The desks' seats: a seated figure facing the desk, its back to the room. */
  seats: [700, 770, 840, 910].flatMap((x) => [60, 160].map((y) => ({ x: x + 4, y: y + 8 }))).sort((a, b) => a.y - b.y || a.x - b.x),
  /** Beside the board on the top wall, and left of the lower desks' row: where a waiting agent raises its hand. */
  board: [{ x: 672, y: 36 }, { x: 672, y: 136 }],
  /** Round the break room's table and along its counter: where an idle agent stands. */
  idle: [{ x: 420, y: 150 }, { x: 516, y: 150 }, { x: 468, y: 196 }, { x: 440, y: 104 }, { x: 496, y: 104 }, { x: 360, y: 52 }, { x: 560, y: 52 },
    { x: 360, y: 200 }],
  /** The floors above the lower row: the caption of the rooms the art lacks. */
  above: { at: { x: 310, y: -200 }, size: { w: 690, h: 184 } },
  /** The empty state's dashed markers: the art's area room and two places on the floors above. */
  markers: [{ x: 720, y: 60 }, { x: 440, y: -120 }, { x: 640, y: -120 }],
});

/** The area whose room the art draws (its stand-in is Marketing's). */
const ART_AREA = "marketing";

/** The words of the captions where the art the port lacks would stand. */
export const WORLD_NOTES = Object.freeze({
  missing: "building art not exported yet",
  empty: "The building with no area rooms: art not exported yet; the building shown is the full one",
});

/** @template T @param {T[] | null | undefined} list @returns {T[]} */
const listOf = (list) => (Array.isArray(list) ? list : []);

/**
 * The look of an agent's figure, avatar and bust: the office's look of its name (`lookFor`, the same for every caller whatever the case it gives the name
 * in), or none for the reception, whose owl the port does not draw yet (the blocks then draw their empty slot).
 * @param {string} agent the service name, or the name a row shows
 * @returns {Appearance | undefined}
 */
export function agentLook(agent) {
  const key = String(agent || "").toLowerCase();
  if (!key || key === PLANNING || key === RECEPTION.key) return undefined;
  return lookFor(key);
}

/** @type {Map<string, Pixels>} */
const painted = new Map();

/**
 * The outside of the building, plain (no dress) or dressed for a date, painted once for the page and kept.
 * @type {BuildingPainter}
 */
export function paintBuilding(dress) {
  const key = dress || "plain";
  let pixels = painted.get(key);
  if (!pixels) {
    pixels = /** @type {Pixels} */ (outside(/** @type {import("../office/art/decor/scenes.js").DressDate | null} */ (dress || null)));
    painted.set(key, pixels);
  }
  return pixels;
}

/**
 * The dress of the building on the runtime's day (world-layout REQ-48, REQ-49): the holiday of the project's language (the configuration read, G-1) on the
 * clock's local date (G-6), or null when the person turned seasons and holidays off, or the clock or the language is not read. No season: the clock gives
 * a zone and an offset, not a hemisphere.
 * @param {{ clock?: { now?: string, offset_minutes?: number } | null, language?: string | null, seasons?: boolean }} input
 * @returns {Dress | null}
 */
export function dressOf({ clock = null, language = null, seasons = true }) {
  if (!seasons || !clock || typeof clock.now !== "string" || !language) return null;
  const at = Date.parse(clock.now);
  if (!Number.isFinite(at)) return null;
  const local = new Date(at + (typeof clock.offset_minutes === "number" ? clock.offset_minutes : 0) * 60000);
  const dress = dressOn({ y: local.getUTCFullYear(), m: local.getUTCMonth() + 1, d: local.getUTCDate() }, { lang: language, hemisphere: null });
  return dress === "festa-junina" ? "june" : dress;
}

/**
 * The route a room's tab, or its twin entry, opens (REQ-4): the room's board for the Reception and an area, the Archive panel, the control room, and nothing
 * for the break room or an id no room of the world gives.
 * @param {string} project @param {string} id
 * @returns {string | null}
 */
export function roomHash(project, id) {
  if (id === ROOM_IDS.archive) return objectHash(project, "archive", "sources");
  if (id === ROOM_IDS.control) return controlHash(project);
  if (id === ROOM_IDS.breakRoom) return null;
  return OBJECT_RULES.board(id) ? objectHash(project, "board", id) : null;
}

/** "a", "a and b", "a, b and c". @param {string[]} words */
function series(words) {
  return words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} and ${words[words.length - 1]}`;
}

/**
 * Where the art draws a figure, or nothing. An agent of the art's area room has its own home desk, by its place in the room's list (`home`, null past the
 * art's last desk): it types there while it works, waits its turn there while it is queued or held, sits there while it is off or not accepted, and raises
 * its hand there when it waits for the person and the board has no place left; an agent that waits for the person stands at the board while the board has a
 * place. An idle agent, of any room, stands in the break room (not a home: the walk back and forth is WP-3's). A state with no desk to draw it at is drawn
 * nowhere (the twin list holds it).
 * @param {WorldState} state @param {boolean} inArt the agent is of the art's area room
 * @param {Point | null} home the agent's own desk, or null
 * @param {{ board: number, idle: number }} taken the board and break room places already given, counted in place
 * @returns {WorldFigure["drawn"] | undefined}
 */
function placeOf(state, inArt, home, taken) {
  if (state === "idle") {
    const at = ART.idle[taken.idle];
    if (!at) return undefined;
    taken.idle += 1;
    return { pose: "stand", dir: taken.idle % 2 ? "down" : "left", at };
  }
  if (!inArt) return undefined;
  if (state === "waiting") {
    const at = ART.board[taken.board];
    if (at) {
      taken.board += 1;
      return { pose: "raise_hand", dir: "down", at };
    }
    return home ? { pose: "raise_hand", dir: "up", at: home } : undefined;
  }
  if (!home) return undefined;
  if (state === "working") return { pose: "type", dir: "up", at: home };
  if (state === "queued" || state === "held") return { pose: "wait", dir: "up", at: home };
  return { pose: "sit", dir: "up", seated: true, at: home };
}

/**
 * A project's building from its answers (`entry` from the projects list, `reads` the project's reads as the chrome takes them), or null while its agents
 * are not read (the building's loading state draws no world). A project with no area agent gives the empty state's building: the Reception, the Archive,
 * the control room and the break room alone, with the dashed markers where the area rooms would stand (EDGE-19).
 * @param {{ entry: ProjectEntry, reads?: ProjectReads | null, setting?: BubbleSetting, dress?: Dress | null }} input
 * @returns {BuildingWorld | null}
 */
export function worldOf({ entry, reads, setting = "important", dress = null }) {
  if (!reads || !reads.agents) return null;
  const agents = listOf(reads.agents.agents);
  const states = agentStates(reads, isAccepted(entry, reads));
  const decisions = listOf(reads.pending && Array.isArray(reads.pending.pending) ? reads.pending.pending : reads.status && reads.status.pending);
  const decisionsOf = (/** @type {string} */ name) => decisions.filter((d) => (typeof d.agent === "string" && d.agent ? d.agent : PLANNING) === name).length;
  const rooms = areasOf(agents, reads.configRead || null);
  const steps = newestSteps(reads);
  const reception = rooms.find((room) => room.reception);
  const areas = rooms.filter((room) => !room.reception);
  const inArt = areas.find((room) => room.key === ART_AREA) || areas[0] || null;

  /** @type {WorldRoom[]} */
  const worldRooms = [];
  /** @type {WorldFigure[]} */
  const figures = [];
  const taken = { board: 0, idle: 0 };
  /** @param {{ key: string, name: string, agents: AgentRow[] }} room @param {string} id @param {Point | null} at */
  const addRoom = (room, id, at) => {
    let waiting = false;
    for (const agent of room.agents) {
      const state = /** @type {WorldState} */ (states.get(agent.name) || "idle");
      const count = decisionsOf(agent.name);
      if (count > 0) waiting = true;
      const step = state === "working" ? steps.get(agent.name) : undefined;
      /** @type {WorldFigure} */
      const figure = { id: agent.name, name: shownName(agent.name), state, room: room.name, decisions: count, look: agentLook(agent.name) || null,
        step: step ? { kind: step.word, target: step.target || null } : null };
      const home = room === inArt ? ART.seats[room.agents.indexOf(agent)] || null : null;
      const drawn = figure.look ? placeOf(state, room === inArt, home, taken) : undefined;
      if (drawn) figure.drawn = drawn;
      figures.push(figure);
    }
    /** @type {WorldRoom} */
    const made = { id, name: room.name, agents: room.agents.length, at };
    if (waiting) made.waiting = true;
    if (!OBJECT_RULES.board(id) && id !== ROOM_IDS.archive && id !== ROOM_IDS.control) made.opens = false;
    worldRooms.push(made);
  };

  addRoom(reception || { key: RECEPTION.key, name: RECEPTION.name, agents: [] }, RECEPTION.key, null);
  addRoom({ key: ROOM_IDS.archive, name: ROOM_NAMES.archive, agents: [] }, ROOM_IDS.archive, null);
  addRoom({ key: ROOM_IDS.control, name: ROOM_NAMES.control, agents: [] }, ROOM_IDS.control, null);
  for (const area of areas) addRoom(area, area.key, area === inArt ? ART.areaRoom : null);
  addRoom({ key: ROOM_IDS.breakRoom, name: ROOM_NAMES.breakRoom, agents: [] }, ROOM_IDS.breakRoom, ART.breakRoom);
  // the idle figures were placed in the break room as their rooms came; the twin list keeps each in its own room

  const project = entry.name || entry.id;
  /** @type {BuildingWorld} */
  const world = { project, dress, scale: SCALE, camera: CAMERA, rooms: worldRooms, figures, setting };
  if (!areas.length) {
    world.notes = [{ text: WORLD_NOTES.empty, ...ART.above }];
    world.markers = ART.markers.map((p) => ({ ...p }));
    return world;
  }
  const lacking = worldRooms.filter((room) => !room.at).map((room) => {
    const names = figures.filter((f) => f.room === room.name && room.id !== RECEPTION.key).map((f) => f.name);
    return names.length ? `${room.name} (${series(names)})` : room.name;
  });
  world.notes = [{ text: `${series(lacking)}: ${WORLD_NOTES.missing}`, ...ART.above }];
  return world;
}
