// @ts-check
// The world of the new page (D-12 of the interface plan): a project's building as SCREEN-3's `buildingBackdrop` takes it (`BuildingWorld`), built from
// the project's answers, its painter (the outside of the building the art's own code paints, js/office/art/decor/scenes.js), each agent's look
// (js/office/look.js) and the route a room's tab opens. Pure: no document, no client, no storage; the shell and the mounts call it on each reload.
//
// What the world holds (world-layout REQ-1, REQ-4, REQ-35, REQ-82): the Reception, the Archive, the control room, one room per area in the configuration's
// order and the shared break room, in that order (the twin list's); each room with its agents and an amber dot while a decision of it waits; one figure
// per agent, in its area's room, with its state (activity REQ-42's precedence, the chrome's `agentStates`), its open decisions and its look.
//
// The building is the plan's (office/building/plan.js `planBuilding`): the interior of Habblaud's port, one room per area in the configuration's order, each
// with a desk per parallel slot of its agents (up to four, in one row), inside the outside of the art (office/art/decor/scenes.js). Every room has its tab at its
// place in the picture. A figure is drawn at its room's desk (working, queued, held, off), at the board (waiting) or, when idle, in the break room (REQ-59);
// past `MAX_FIGURES` drawn figures the rest keep their twin entries only, and `notDrawn` says how many. The world is this plan whatever the stored layout (G-27,
// REQ-35, REQ-83) holds. Its dress is the clock's (G-6, `dressOf`): the holiday of the project's language on the runtime's date, or none while the clock or the
// configuration is not read (no season: the clock's zone gives no hemisphere the page can tell). A working figure carries its newest step (the doing-now read, G-24).

import { PLANNING, RECEPTION, agentStates, areasOf, isAccepted, newestSteps, shownName } from "./models/chrome.js";
import { openRows } from "./models/card.js";
import { OWL_LOOK } from "../blocks/bust.js";
import { dressOn } from "../blocks/world-dress-date.js";
import { OBJECT_RULES, controlHash, objectHash } from "./routes.js";
import { lookFor } from "../office/look.js";
import { planBuilding } from "../office/building/plan.js";
import { decorOf } from "./dress.js";
import { figureSpots } from "../office/idle-spots.js";

/**
 * @typedef {import("../screens/building_view.js").BuildingWorld} BuildingWorld
 * @typedef {import("../screens/building_view.js").BuildingPainter} BuildingPainter
 * @typedef {import("../screens/building_view.js").Dress} Dress
 * @typedef {import("../screens/building_view.js").Pixels} Pixels
 * @typedef {import("../screens/building_view.js").Point} Point
 * @typedef {import("../screens/building_view.js").WorldRoom} WorldRoom
 * @typedef {import("../screens/building_view.js").WorldFigure} WorldFigure
 * @typedef {import("../blocks/world-labels.js").BubbleSetting} BubbleSetting
 * @typedef {import("../blocks/world-labels.js").WorldState} WorldState
 * @typedef {import("../office/art/character/appearance.js").Appearance} Appearance
 * @typedef {import("./models/chrome.js").ProjectEntry} ProjectEntry
 * @typedef {import("./models/chrome.js").ProjectReads} ProjectReads
 * @typedef {import("./models/chrome.js").AgentRow} AgentRow
 * @typedef {import("../office/building/plan.js").Plan} Plan
 * @typedef {import("../office/building/plan.js").PlanRoom} PlanRoom
 * @typedef {import("../office/building/types.js").SpotDef} SpotDef
 */

/** The ids of the rooms that are not a board: none passes the board route's rule, so no area key can take one (REQ-4: each opens its own panel or nothing). */
export const ROOM_IDS = Object.freeze({ archive: "place:archive", control: "place:control", breakRoom: "place:break-room" });

/** The rooms' names as the tabs and the twin list show them (REQ-4). */
export const ROOM_NAMES = Object.freeze({ archive: "Archive", control: "Control room", breakRoom: "Break room" });

/** The building's top left corner in the picture (the outside's west and north margins, `OUT_MARGIN`): the plan's points add it. */
export const ORIGIN = Object.freeze({ x: 320, y: 256 });

/** The art's default zoom: the camera's first view where the world cannot be measured (WP-7). */
export const SCALE = 2;

/** The most figures the picture draws (world-layout REQ-12); the others keep their twin entries. */
export const MAX_FIGURES = 24;

/** The figure's anchor in its picture, in art pixels (`office/art/character/render.js`): a spot is where its feet stand. */
const CHAR_AX = 12;
const CHAR_AY = 34;
/** The owl's feet stand this many art pixels into the Reception desk's top surface (open decision 13 of 2026-12-21: on the desk, not behind it). */
const PERCH_SINK = 3;
/** The owl's box (`office/carried.js` `OWL_BOX`) puts its feet on row 24; its width is 26, so its feet are at column 13. */
const OWL_AX = 13;
const OWL_AY = 24;
/** A task of these states is no work a receiver has to do. */
const SETTLED = new Set(["done", "failed", "cancelled"]);
/** The empty state's dashed marker is 24 art pixels high (48 CSS pixels at scale 2): its bottom edge stands on the desk's spot. */
const MARKER_H = 24;

/** @template T @param {T[] | null | undefined} list @returns {T[]} */
const listOf = (list) => (Array.isArray(list) ? list : []);

/**
 * The look of an agent's figure and bust: the office's look of its name (`lookFor`, the same for every caller whatever the case it gives the name in), or
 * none for the reception, whose owl has no character look (its figure is drawn from the maintainer's canvas art, `kind: "owl"`).
 * @param {string} agent the service name, or the name a row shows
 * @returns {Appearance | undefined}
 */
export function characterLook(agent) {
  const key = String(agent || "").toLowerCase();
  if (!key || key === PLANNING || key === RECEPTION.key) return undefined;
  return lookFor(key);
}

/**
 * The look an avatar draws: the character look of an agent, or the owl's marker for the reception (`bust` draws the owl from it).
 * @param {string} agent
 * @returns {Appearance | undefined}
 */
export function agentLook(agent) {
  const key = String(agent || "").toLowerCase();
  if (key && (key === PLANNING || key === RECEPTION.key)) return OWL_LOOK;
  return characterLook(agent);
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

/** How many message lines of the feed day read the world passes on (the world is stringified on every read). */
export const HANDOVER_WINDOW = 20;

/**
 * The hand-overs of the feed day read (ADR-0703: the feed's message lines drive the walk): the newest HANDOVER_WINDOW message lines by id, each
 * `{ id, from, to, carrying }`, a delivery carried as a box and any other kind as an envelope (conversations REQ-57); undefined while the read is not there.
 * @param {unknown} feed the `feed-day` answer
 * @returns {{ id: number, from: string, to: string, carrying: "envelope" | "box" }[] | undefined}
 */
export function handoversOf(feed) {
  const lines = feed && typeof feed === "object" ? /** @type {{ lines?: unknown }} */ (feed).lines : undefined;
  if (!Array.isArray(lines)) return undefined;
  /** @type {{ id: number, from: string, to: string, carrying: "envelope" | "box" }[]} */
  const out = [];
  for (const line of lines) {
    if (!line || typeof line !== "object" || line.kind !== "message") continue;
    const { agent, receiver, id } = line;
    if (typeof agent !== "string" || !agent || agent === PLANNING) continue;
    if (typeof receiver !== "string" || !receiver || receiver === agent) continue;
    if (!Number.isFinite(Number(id))) continue;
    out.push({ id: Number(id), from: agent, to: receiver, carrying: line.message_kind === "delivery" ? "box" : "envelope" });
  }
  out.sort((a, b) => a.id - b.id);
  return out.slice(-HANDOVER_WINDOW);
}

/**
 * The point a figure's top left corner takes for a spot of the plan.
 * @param {{ x: number, y: number }} spot
 * @param {Point} [o] the building's top left corner in the picture
 * @returns {Point}
 */
const pointOf = (spot, o = ORIGIN) => ({ x: o.x + spot.x - CHAR_AX, y: o.y + spot.y - CHAR_AY });
/** The sort line of a figure standing at a spot, in art pixels: the spot's own (a seat sorts just after its furniture), else where its feet stand (`office/building/depth.js`). */
const depthOf = (/** @type {SpotDef} */ spot, /** @type {Point} */ o = ORIGIN) => o.y + (spot.sortY ?? spot.y);

/**
 * Where the plan draws a figure, or nothing. An agent of an area room has its own home desk (`home`, by its place in the room's list; null past the room's last
 * desk): it types there while it works, waits its turn there while it is queued or held, sits there while it is off or not accepted, and raises its hand there
 * when it waits for the person and the board has no place left; an agent that waits for the person stands at its room's board while the board is free. An idle
 * agent, of any room, rests at the next free home of the break room (`plan.idle`): from there the idle life (office/idle.js) takes it to the room's objects, to a match or a talk
 * and back, and a task sends it to its desk. A state with no spot to draw it at is drawn nowhere (the twin list holds it).
 * @param {WorldState} state
 * @param {SpotDef | null} home the agent's own desk of its room, or null
 * @param {SpotDef | null} board the room's board, or null when another agent has it
 * @param {SpotDef | null} idle the next free home of the break room, or null
 * @param {Point} [o] the building's top left corner in the picture
 * @returns {{ drawn: WorldFigure["drawn"] | undefined, board: boolean, idle: boolean }} the figure's place, and which shared spot it took
 */
function placeOf(state, home, board, idle, o = ORIGIN) {
  const none = { drawn: undefined, board: false, idle: false };
  if (state === "idle") return idle ? { drawn: { pose: "stand", dir: idle.dir, at: pointOf(idle, o), depth: depthOf(idle, o), wander: true }, board: false, idle: true } : none;
  if (state === "waiting") {
    if (board) return { drawn: { pose: "raise_hand", dir: "up", at: pointOf(board, o), depth: depthOf(board, o) }, board: true, idle: false };
    return home ? { drawn: { pose: "raise_hand", dir: home.dir, seated: true, at: pointOf(home, o), depth: depthOf(home, o) }, board: false, idle: false } : none;
  }
  if (!home) return none;
  const at = pointOf(home, o);
  const depth = depthOf(home, o);
  if (state === "working") return { drawn: { pose: "type", dir: home.dir, seated: true, at, depth }, board: false, idle: false };
  if (state === "queued" || state === "held") return { drawn: { pose: "wait", dir: home.dir, seated: true, at, depth }, board: false, idle: false };
  return { drawn: { pose: "sit", dir: home.dir, seated: true, at, depth }, board: false, idle: false };
}

/**
 * The desks an area room has (world-layout REQ-12): one per parallel slot, the most of its agents' `max_parallel` (read as a number, 1 when absent), and at
 * least one per agent (a room several agents share), from 1 to 4; none for a room with no agent (the room is drawn dark). Never the sum of the `max_parallel`.
 * @param {{ agents: AgentRow[] }} room
 * @returns {number}
 */
function deskCount(room) {
  if (!room.agents.length) return 0;
  const most = Math.max(...room.agents.map((a) => (typeof a.max_parallel === "number" && Number.isFinite(a.max_parallel) ? a.max_parallel : 1)));
  return Math.min(4, Math.max(1, Math.floor(Math.max(most, room.agents.length))));
}

/**
 * A project's building from its answers (`entry` from the projects list, `reads` the project's reads as the chrome takes them), or null while its agents
 * are not read (the building's loading state draws no world). A project with no area agent gives the empty state's building: the Reception, the Archive,
 * the control room and the break room alone, with the dashed markers where the area rooms would stand (EDGE-19).
 * `origin` is the building's top left corner in the picture: the plan's points add it. The default is `ORIGIN`, the building drawn in the whole picture; the world's
 * interiors, which are drawn alone, give `{ x: 0, y: 0 }`.
 * @param {{ entry: ProjectEntry, reads?: ProjectReads | null, setting?: BubbleSetting, dress?: Dress | null, origin?: Point, painted?: boolean }} input
 * @returns {BuildingWorld | null}
 */
export function worldOf({ entry, reads, setting = "important", dress = null, origin = ORIGIN, painted = true }) {
  if (!reads || !reads.agents) return null;
  const agents = listOf(reads.agents.agents);
  const states = agentStates(reads, isAccepted(entry, reads));
  const decisions = listOf(reads.pending && Array.isArray(reads.pending.pending) ? reads.pending.pending : reads.status && reads.status.pending);
  const decisionsOf = (/** @type {string} */ name) => decisions.filter((d) => (typeof d.agent === "string" && d.agent ? d.agent : PLANNING) === name).length;
  const rooms = areasOf(agents, reads.configRead || null);
  const steps = newestSteps(reads);
  const reception = rooms.find((room) => room.reception);
  const areas = rooms.filter((room) => !room.reception);
  if (new Set(areas.map((room) => room.key)).size !== areas.length) throw new Error("two areas share a key: a room's id is `area:<key>`");
  const plan = planBuilding(areas.map((room) => ({ key: room.key, desks: deskCount(room) })));
  /** @param {PlanRoom["role"]} role @returns {PlanRoom} */
  const roleRoom = (role) => /** @type {PlanRoom} */ (plan.rooms.find((room) => room.role === role));
  /** @param {PlanRoom} room @returns {Point} */
  const placeOfRoom = (room) => ({ x: origin.x + room.px.x, y: origin.y + room.px.y });

  /** @type {WorldRoom[]} */
  const worldRooms = [];
  /** The tasks of other agents that are open: what the Reception handed out (the owl's trips, WP-6); undefined while the status is not read. @type {{ task: string, to: string }[] | undefined} */
  const deliveries = reads.status && Array.isArray(reads.status.requests) ? [] : undefined;
  for (const request of listOf(reads.status && reads.status.requests)) {
    for (const task of listOf(request && request.tasks)) {
      if (task && typeof task.agent === "string" && task.agent !== PLANNING && !SETTLED.has(String(task.state))) /** @type {{ task: string, to: string }[]} */ (deliveries).push({ task: String(task.id), to: task.agent });
    }
  }
  /** The id of the oldest decision of the Reception (a row with no agent is the Reception's, `decisionsOf`'s rule), or null. */
  const oldest = /** @type {{ id: number, agent?: unknown }[]} */ (openRows({ pending: decisions })).find((row) => (typeof row.agent === "string" && row.agent ? row.agent : PLANNING) === PLANNING);
  /** @type {WorldFigure[]} */
  const figures = [];
  const taken = { idle: 0, drawn: 0, notDrawn: 0 };
  /** @param {{ key: string, name: string, agents: AgentRow[] }} room @param {string} id @param {PlanRoom} planRoom */
  const addRoom = (room, id, planRoom) => {
    let waiting = false;
    let boardTaken = false;
    room.agents.forEach((agent, index) => {
      const state = /** @type {WorldState} */ (states.get(agent.name) || "idle");
      const count = decisionsOf(agent.name);
      if (count > 0) waiting = true;
      const step = state === "working" ? steps.get(agent.name) : undefined;
      /** @type {WorldFigure} */
      const figure = { id: agent.name, name: shownName(agent.name), state, room: room.name, roomId: id, decisions: count, look: characterLook(agent.name) || null,
        step: step ? { kind: step.word, target: step.target || null } : null };
      if (agent.name === PLANNING) {
        // the Reception's agent is the owl: at its keyboard behind the desk while it works, on the desk in every other state, and there with its wing raised while a
        // decision of its waits, even as it works. It is not counted among the drawn agents (REQ-12)
        figure.kind = "owl";
        const works = state === "working" && count === 0;
        const feet = works ? plan.receptionSeat : { x: plan.receptionDesk.x, y: plan.receptionDesk.y + PERCH_SINK };
        figure.drawn = { pose: works ? "type" : "sit", dir: "down", at: { x: origin.x + feet.x - OWL_AX, y: origin.y + feet.y - OWL_AY }, depth: origin.y + plan.receptionLine };
        figure.oldestCard = oldest ? oldest.id : null;
        // where an agent stands to hand the Reception something: the row under its desk, as an agent's figure point (WP-4)
        figure.reach = { x: origin.x + plan.receptionFront.x - CHAR_AX, y: origin.y + plan.receptionFront.y - CHAR_AY };
        if (deliveries) figure.deliveries = deliveries;
      } else if (figure.look) {
        const place = placeOf(state, planRoom.role === "area" ? planRoom.desks[index] || null : null, planRoom.role === "area" && !boardTaken ? planRoom.board : null,
          plan.idle[taken.idle] || null, origin);
        if (place.drawn) {
          if (taken.drawn >= MAX_FIGURES) taken.notDrawn += 1;
          else {
            taken.drawn += 1;
            if (place.board) boardTaken = true;
            if (place.idle) taken.idle += 1;
            figure.drawn = place.drawn;
          }
        } else taken.notDrawn += 1;
      }
      figures.push(figure);
    });
    /** @type {WorldRoom} */
    const made = { id, name: room.name, agents: room.agents.length, at: placeOfRoom(planRoom), size: { w: planRoom.px.w, h: planRoom.px.h } };
    if (waiting) made.waiting = true;
    if (!OBJECT_RULES.board(id) && id !== ROOM_IDS.archive && id !== ROOM_IDS.control) made.opens = false;
    worldRooms.push(made);
  };

  addRoom(reception || { key: RECEPTION.key, name: RECEPTION.name, agents: [] }, RECEPTION.key, roleRoom("reception"));
  addRoom({ key: ROOM_IDS.archive, name: ROOM_NAMES.archive, agents: [] }, ROOM_IDS.archive, roleRoom("archive"));
  addRoom({ key: ROOM_IDS.control, name: ROOM_NAMES.control, agents: [] }, ROOM_IDS.control, roleRoom("control"));
  for (const area of areas) {
    addRoom(area, area.key, /** @type {PlanRoom} */ (plan.rooms.find((room) => room.role === "area" && room.key === area.key)));
  }
  addRoom({ key: ROOM_IDS.breakRoom, name: ROOM_NAMES.breakRoom, agents: [] }, ROOM_IDS.breakRoom, roleRoom("break"));
  // the idle figures were placed in the break room as their rooms came; the twin list keeps each in its own room

  const project = entry.name || entry.id;
  /** @type {BuildingWorld} */
  const world = { project, dress, scale: SCALE, building: { x: origin.x, y: origin.y, w: plan.w, h: plan.h }, rooms: worldRooms, figures, setting, plan, origin: { x: origin.x, y: origin.y }, cells: plan.cells,
    idle: plan.idle.map((spot) => pointOf(spot, origin)), idleSpots: figureSpots(plan, painted ? decorOf(dress, plan) : new Map(), origin), ...(painted ? {} : { decorLater: true }),
    seed: entry.id };
  const handovers = handoversOf(reads.feedDay);
  if (handovers) world.handovers = handovers;
  if (taken.notDrawn > 0) world.notDrawn = taken.notDrawn;
  if (!areas.length) {
    world.markers = plan.rooms.filter((room) => room.marker).map((room) => {
      const m = /** @type {{ x: number, y: number }} */ (room.marker);
      return { x: origin.x + m.x - CHAR_AX, y: origin.y + m.y - MARKER_H };
    });
  }
  return world;
}
