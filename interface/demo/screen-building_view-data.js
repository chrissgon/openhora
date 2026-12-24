// @ts-check
// The fictional data of SCREEN-3's frames that the shared chrome (screens-data.js) does not hold: the building of Northwind site as the boards' camera
// shows it (the break room and Marketing, Bruno at the board raising his hand), the next project (Harbor app: Ada and Clara, no tracked request, a review
// waiting), the words the holiday frames give the art the port lacks, and the models of the building's states (loading, no area agent, not accepted, the
// service unreachable, the canvas not available, an unknown project). Every name is made up; nothing is fetched.

import { CHROME, PROJECT, PROJECTS, agentLook } from "./screens-data.js";

/** @typedef {import("../js/screens/building_view.js").BuildingWorld} BuildingWorld */
/** @typedef {import("../js/screens/building_view.js").BuildingModel} BuildingModel */
/** @typedef {import("../js/screens/building_view.js").Dress} Dress */
/** @typedef {import("../js/screens/building_view.js").Camera} Camera */

/** The rooms' tabs on the art (UB-31's outside of the building: the break room from x 310, Marketing from x 670, their top edge at y 0). */
const BREAK_ROOM = { x: 310, y: 0 };
const MARKETING = { x: 670, y: 0 };
/** Bruno at the Marketing board, left of the first desk. */
const AT_THE_BOARD = { x: 672, y: 36 };

/**
 * The cameras: the default frame's break room tab where s3-c draws it (386, 338), the holidays' where their boards do (428, 470), the phone's with Marketing
 * in its column. Only the break room's tab is placed by the boards: Marketing's tab and Bruno follow the ported art's own geometry (Marketing from art x 670,
 * at 2 times), so they stand right of where the boards' mock-up rooms put them (s3-c: the tab at 777 px, Bruno at 897 px).
 */
const CAMERA = { desk: { x: -234, y: 338 }, phone: { x: -1110, y: 324 } };
const HOLIDAY_CAMERA = { desk: { x: -192, y: 470 }, phone: { x: -1110, y: 324 } };

const look = (/** @type {string} */ name) => agentLook(name) || null;

/** The floors above the break room and Marketing: the art the port holds is the outside of the building and its lower row only. */
const ABOVE = { text: "Reception, Engineering (Ada) and Design (Clara): building art not exported yet", at: { x: 310, y: -200 }, size: { w: 690, h: 184 } };

/** @type {BuildingWorld} */
export const NORTHWIND_WORLD = {
  project: PROJECT.name, dress: null, scale: 2, camera: CAMERA, setting: "important", notes: [ABOVE],
  rooms: [
    { id: "reception", name: "Reception", agents: 1, at: null },
    { id: "engineering", name: "Engineering", agents: 1, waiting: true, at: null },
    { id: "marketing", name: "Marketing", agents: 1, waiting: true, at: MARKETING },
    { id: "design", name: "Design", agents: 1, at: null },
    { id: "break-room", name: "Break room", agents: 0, opens: false, at: BREAK_ROOM },
  ],
  figures: [
    { id: "reception", name: "Reception", state: "idle", room: "Reception" },
    { id: "ada", name: "Ada", state: "working", room: "Engineering", decisions: 1, look: look("ada"), step: { kind: "writing", target: "site/pricing.html" } },
    { id: "bruno", name: "Bruno", state: "waiting", room: "Marketing", decisions: 1, look: look("bruno"), drawn: { pose: "raise_hand", dir: "down", at: AT_THE_BOARD } },
    { id: "clara", name: "Clara", state: "idle", room: "Design", look: look("clara") },
  ],
};

/** @type {BuildingWorld} */
export const HARBOR_WORLD = {
  project: "Harbor app", dress: null, scale: 2, camera: CAMERA, setting: "important",
  notes: [{ ...ABOVE, text: "Reception, Engineering (Ada) and Design (Clara): Harbor app's building art not exported yet" }],
  rooms: [
    { id: "reception", name: "Reception", agents: 1, at: null },
    { id: "engineering", name: "Engineering", agents: 1, at: null },
    { id: "marketing", name: "Marketing", agents: 0, at: MARKETING },
    { id: "design", name: "Design", agents: 1, waiting: true, at: null },
    { id: "break-room", name: "Break room", agents: 0, opens: false, at: BREAK_ROOM },
  ],
  figures: [
    { id: "reception", name: "Reception", state: "idle", room: "Reception" },
    { id: "ada", name: "Ada", state: "working", room: "Engineering", look: look("ada"), step: { kind: "writing", target: "app/signin.html" } },
    { id: "clara", name: "Clara", state: "waiting", room: "Design", decisions: 1, look: look("clara") },
  ],
};

/** The holiday frames: their id, the art's name of the date, the index board's caption and what of the boards' dress the port does not draw in the building yet. */
export const HOLIDAYS = /** @type {const} */ ([
  ["s3-c-christmas", "christmas", "Christmas", "santa hats"],
  ["s3-c-halloween", "halloween", "Halloween", "witch hat, vampire costume and pumpkin hat"],
  ["s3-c-carnival", "carnival", "Carnival", "masks and necklaces"],
  ["s3-c-junina", "june", "Festa Junina", "straw hats"],
  ["s3-c-spring", "spring", "Spring", "flower crowns"],
  ["s3-c-summer", "summer", "Summer", "sunglasses"],
  ["s3-c-autumn", "autumn", "Autumn", "orange beanies"],
  ["s3-c-winter", "winter", "Winter", "scarves"],
]);

/**
 * Northwind's building dressed for a date: the outside of the building is the art's own dressed picture; the rooms' dress and the figures' costumes are
 * not drawn on the building's rooms and posed figures yet, so a caption stands in the break room.
 * @param {Dress} dress
 * @param {string} name
 * @param {string} costume
 * @returns {BuildingWorld}
 */
export function holidayWorld(dress, name, costume) {
  const text = `The rooms' ${name} dress and the figures' ${costume}: not drawn in the building yet`;
  return { ...NORTHWIND_WORLD, dress, camera: HOLIDAY_CAMERA, notes: [ABOVE, { text, at: { x: 330, y: 100 } }] };
}

/** Northwind site, the boards' default: the shared chrome and the building. */
/** @type {BuildingModel} */
export const NORTHWIND = { ...CHROME, world: NORTHWIND_WORLD, open: null };

const HARBOR_ID = PROJECTS[1].id;

/** Harbor app's spend today: $0.64, main-key at 47 %. */
const HARBOR_CREDENTIALS = [
  { name: "main-key", unit: /** @type {const} */ ("usd"), usdRecorded: 0.47, usdReserved: 0, runs: 0, limit: 1 },
  { name: "team-plan", unit: /** @type {const} */ ("runs"), usdRecorded: 0.17, usdReserved: 0, runs: 5, limit: 12 },
];

/** Harbor app, the next project (s3-c-next): its own agents, spend, list, rail, toast and feed; no tracked request. The phone's shell names it and its spend too. */
/** @type {BuildingModel} */
export const HARBOR = {
  ...CHROME,
  top: { ...CHROME.top, selected: HARBOR_ID, credentials: HARBOR_CREDENTIALS },
  phone: { ...CHROME.phone, selected: HARBOR_ID, credentials: HARBOR_CREDENTIALS },
  follow: { request: null, open: 0, steps: [], now: [] },
  list: {
    ...CHROME.list, chosen: HARBOR_ID, counters: { rooms: 7, agents: 3, working: 1 },
    projects: [
      PROJECTS[0],
      { ...PROJECTS[1], places: CHROME.list.projects[0].places, areas: [
        { name: "Reception", agents: [{ name: "Reception", state: "idle", reception: true, runs: 0, cap: 4 }] },
        { name: "Engineering", agents: [{ name: "Ada", state: "working", activity: "writing app/signin.html", runs: 2, cap: 4 }] },
        { name: "Design", agents: [{ name: "Clara", state: "waiting", activity: "waiting for a reply", decisions: 1, runs: 1, cap: 4 }] },
      ] },
      PROJECTS[2],
    ],
  },
  rail: {
    project: "Harbor app", selected: null,
    agents: [
      { id: "reception", room: "reception", state: "idle" },
      { id: "ada", room: "engineering", area: "Engineering", state: "working", task: { id: 7, number: 7, title: "Build the sign-in page" },
        step: { icon: "pencil", word: "writing", target: "app/signin.html" } },
      { id: "clara", room: "design", area: "Design", state: "waiting", decisions: 1 },
    ],
  },
  toasts: { items: [{ id: 52, project: HARBOR_ID, projectName: "Harbor app", kind: "review", agent: "clara", createdAt: "2026-12-17T11:20:00Z" }], closed: [], shifted: false },
  panel: {
    ...CHROME.panel, newCount: 2,
    feed: {
      ...CHROME.panel.feed,
      lines: [
        { id: "h1", time: "10:42", kind: "doing", agent: "Ada", area: "Engineering", state: "working", text: "writing app/signin.html" },
        { id: "h2", time: "10:30", kind: "decision", agent: "Clara", area: "Design", state: "waiting", text: "opened · review · The sign-in screens" },
      ],
    },
  },
  world: HARBOR_WORLD,
  open: null,
};

/** The project a choice leads to, by id: the two the boards draw. */
/** @type {Record<string, BuildingModel>} */
export const BY_PROJECT = { [PROJECT.id]: NORTHWIND, [HARBOR_ID]: HARBOR };

/** The command the service gives with its 412 for Northwind site (the `next` of the refusal). */
export const ACCEPT_COMMAND = `openhora accept-config --project ${PROJECT.id}`;
/** The same refusal's `next` as the real service writes it, with the configuration's hash: long, so that the toast shows it wrapped onto lines. */
export const ACCEPT_COMMAND_LONG = `python3 /home/demo/openhora/runtime/cli.py accept-config --project /home/demo/northwind-site --sha256 bf7be128c7d4dc05da04c62f93c864bf00620d58d53613b228ba8085440cf858`;

/**
 * Northwind site with no area agent: the corridor, the Reception, the Archive, the control room and the break room alone, the Reception's agent, and a
 * dashed marker where each area room would stand (Marketing's place on the art, and the floors above). The art of this state is not exported yet: the
 * building shown is the full one, and a caption says so.
 * @type {BuildingWorld}
 */
export const EMPTY_WORLD = {
  project: PROJECT.name, dress: null, scale: 2, camera: CAMERA, setting: "important",
  notes: [{ ...ABOVE, text: "The building with no area rooms: art not exported yet; the building shown is the full one" }],
  markers: [{ x: 720, y: 60 }, { x: 440, y: -120 }, { x: 640, y: -120 }],
  rooms: [
    { id: "reception", name: "Reception", agents: 1, at: null },
    { id: "archive", name: "Archive", agents: 0, at: null },
    { id: "control", name: "Control room", agents: 0, at: null },
    { id: "break-room", name: "Break room", agents: 0, opens: false, at: BREAK_ROOM },
  ],
  figures: [{ id: "reception", name: "Reception", state: "idle", room: "Reception" }],
};

/** No tracked request: the follow bar is hidden. */
const NO_FOLLOW = { request: null, open: 0, steps: [], now: [] };
/** No toast. */
const NO_TOAST = { ...CHROME.toasts, items: [] };
/** The terminal toast of a project not accepted (the service's 412 gave the command) and of the service unreachable (on a computer: with Try again). */
const noticeOf = (/** @type {string} */ command) => ({ key: `not-accepted\n${PROJECT.id}\n${command}`, kind: /** @type {const} */ ("not-accepted"), command });
const UNREACHABLE_NOTICE = { key: "unreachable", kind: /** @type {const} */ ("unreachable"), address: null, retry: true };

/** The building's states, each as the frame the screens page draws: its id, its caption and its model. */
/** @type {ReadonlyArray<readonly [string, string, BuildingModel]>} */
export const STATES = [
  ["s3-c-loading", "1440 px, loading", {
    ...CHROME, state: "loading", world: NORTHWIND_WORLD, open: null, follow: NO_FOLLOW, toasts: NO_TOAST,
    top: { ...CHROME.top, inbox: { state: "loading", count: 0 } },
    list: { ...CHROME.list, state: "loading" },
    rail: { project: PROJECT.name, agents: null, selected: null },
    panel: { ...CHROME.panel, newCount: 0, feed: { ...CHROME.panel.feed, state: "loading", lines: [] } },
  }],
  ["s3-c-empty", "1440 px, empty: no area agent", {
    ...CHROME, state: "empty", world: EMPTY_WORLD, open: null, follow: NO_FOLLOW, toasts: NO_TOAST,
    top: { ...CHROME.top, inbox: { state: "ready", count: 0 } },
    list: {
      ...CHROME.list, counters: { rooms: 4, agents: 1, working: 0 },
      projects: [
        { ...CHROME.list.projects[0], areas: [{ name: "Reception", agents: [{ name: "Reception", state: "idle", reception: true, runs: 0, cap: 4 }] }] },
        PROJECTS[1], PROJECTS[2],
      ],
    },
    rail: { project: PROJECT.name, selected: null, agents: [{ id: "reception", room: "reception", state: "idle" }] },
    panel: { ...CHROME.panel, newCount: 0, feed: { ...CHROME.panel.feed, lines: [] } },
  }],
  ["s3-c-not-accepted", "1440 px, not accepted", {
    ...NORTHWIND, state: "not-accepted", controls: { canEdit: false }, toasts: { ...NO_TOAST, notice: noticeOf(ACCEPT_COMMAND) },
    world: { ...NORTHWIND_WORLD, figures: NORTHWIND_WORLD.figures.map((figure) => ({ ...figure, state: /** @type {const} */ ("not-accepted") })) },
    rail: { ...CHROME.rail, accepted: false },
    panel: { ...CHROME.panel, feed: { ...CHROME.panel.feed, notAccepted: { command: ACCEPT_COMMAND } } },
  }],
  ["s3-c-unreachable", "1440 px, error: the service unreachable", { ...NORTHWIND, state: "unreachable", toasts: { ...NO_TOAST, notice: UNREACHABLE_NOTICE } }],
  ["s3-c-no-canvas", "1440 px, error: canvas not available", { ...NORTHWIND, state: "no-canvas" }],
  ["s3-c-unknown", "1440 px, unknown project", {
    ...CHROME, state: "unknown-project", world: NORTHWIND_WORLD, open: null, follow: NO_FOLLOW, controls: { canEdit: false },
    top: { ...CHROME.top, selected: null },
  }],
];

/** The screenshot's case: not accepted with Ada's drawer open: the terminal toast stands 16 px left of the drawer, and nothing stands under the top bar. */
export const NOT_ACCEPTED_DRAWER = /** @type {BuildingModel} */ ({
  ...STATES[2][2], toasts: { ...NO_TOAST, shifted: true, notice: noticeOf(ACCEPT_COMMAND_LONG) },
  list: { ...NORTHWIND.list, selected: "Ada" }, rail: { ...NORTHWIND.rail, accepted: false, selected: "ada" },
});
