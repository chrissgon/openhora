// @ts-check
// SCREEN-3's frames on the screens page: the building view on a computer (s3-c) and a phone (s3-p), its six states on a computer (loading, no area
// agent, not accepted, the service unreachable, the canvas not available, an unknown project), its four views (the list of projects open, the next
// project, the spend popover open, the list on its Places tab) and its eight holiday frames. The world is this screen's own building, painted by the art's
// code (js/office/art/decor/): the page's placeholder backdrop is not used here. In the default frames the controls work in memory: the project switcher,
// the next-project button and a project's header in the list draw that project's building (Northwind site or Harbor app), and the list's tabs and handle
// are the screen's own. The data is fictional (screen-building_view-data.js); nothing is fetched.

import { buildingBackdrop, createScreen } from "../js/screens/building_view.js";
import { createScreen as createDrawerScreen } from "../js/screens/agent_drawer.js";
import { outside } from "../js/office/art/decor/scenes.js";
import { paintPiece } from "../js/office/art/decor/pieces.js";
import { CHROME, agentLook } from "./screens-data.js";
import { BY_PROJECT, HARBOR, HOLIDAYS, NORTHWIND, NOT_ACCEPTED_DRAWER, STATES, holidayWorld } from "./screen-building_view-data.js";
import { adaDrawer, CHAT_MEMORIES } from "./screen-agent_drawer-data.js";

/** @typedef {import("../js/screens/building_view.js").BuildingModel} BuildingModel */
/** @typedef {import("../js/screens/building_view.js").BuildingWorld} BuildingWorld */
/** @typedef {import("../js/screens/building_view.js").BuildingPainter} BuildingPainter */
/** @typedef {import("../js/screens/building_view.js").BuildingHandlers} BuildingHandlers */

/** @type {Map<string, ReturnType<BuildingPainter>>} */
const painted = new Map();

/** The outside of the building for a date (UB-31's picture), or plain with no date; each painted once for the page. @type {BuildingPainter} */
export function paintBuilding(dress) {
  const key = dress || "plain";
  let pixels = painted.get(key);
  if (!pixels) {
    pixels = dress ? paintPiece(`building.${dress}`) : outside(null);
    painted.set(key, pixels);
  }
  return pixels;
}

/**
 * One frame of the screen, drawn with `model`.
 * @param {"desk" | "phone"} layout
 * @param {BuildingModel} model
 * @param {BuildingHandlers} [handlers]
 */
function draw(layout, model, handlers = {}) {
  const world = /** @type {BuildingWorld} */ (model.world);
  const screen = createScreen({ layout, backdrop: buildingBackdrop({ world, paint: paintBuilding }), handlers, agentLook });
  screen.set(model);
  return screen;
}

/**
 * The default frame with its controls working in memory: choosing a project, the next-project button and a row of another project draw that project, and a project's header opens or closes its group.
 * @param {"desk" | "phone"} layout
 * @param {BuildingModel} first
 * @param {(model: BuildingModel) => BuildingModel} [adapt]
 */
function liveFrame(layout, first, adapt = (m) => m) {
  let current = first;
  /** @type {{ set: (model: BuildingModel) => void } | null} */
  let screen = null;
  const show = (/** @type {string} */ id) => {
    const next = BY_PROJECT[id];
    if (!next || !screen) return;
    current = next;
    group = undefined;
    screen.set(shown());
  };
  /** The group the person opened or closed with a header; none given, the shown project's (agents REQ-58). @type {string | null | undefined} */
  let group;
  const shown = () => {
    const model = adapt(current);
    return group === undefined ? model : { ...model, list: { ...model.list, group } };
  };
  const nextId = () => (current === NORTHWIND ? HARBOR : NORTHWIND).top.selected || "";
  /** @type {BuildingHandlers} */
  const handlers = {
    top: { onChoose: show, onSwap: () => show(nextId()) },
    list: {
      onGroup: (id) => { if (!screen) return; const open = group === undefined ? current.list.chosen : group; group = open === id ? null : id; screen.set(shown()); },
      onAgent: (_name, id) => show(id),
      onPlace: (id) => show(id),
    },
    phone: { onChoose: show, onNext: () => show(nextId()) },
  };
  const made = draw(layout, adapt(first), handlers);
  screen = made;
  return made.el;
}

/**
 * The building not accepted with Ada's drawer open in its frame (the screenshot's case): the agent drawer's screen puts the drawer in the building frame's
 * overlay place, and the terminal toast stands 16 px left of it.
 */
function notAcceptedWithDrawer() {
  const screen = draw("desk", NOT_ACCEPTED_DRAWER);
  const drawer = createDrawerScreen({ layout: "desk", agentLook, frame: /** @type {NonNullable<ReturnType<typeof createScreen>["frame"]>} */ (screen.frame) });
  drawer.set({ drawer: adaDrawer("Now"), chatMemories: CHAT_MEMORIES });
  return screen.el;
}

/** The phone board draws no toast. @param {BuildingModel} model @returns {BuildingModel} */
const onPhone = (model) => ({ ...model, toasts: { ...CHROME.toasts, items: [] } });

/** A popover drawn open stays open: no click elsewhere on the page closes it. */
const still = { top: { outsideClose: false } };

/** @type {import("./screens.js").FramesOf} */
export function frames() {
  /** @type {Record<string, { el: HTMLElement, caption: string }>} */
  const out = {
    "s3-c": { el: liveFrame("desk", NORTHWIND), caption: "1440 px, default" },
    "s3-p": { el: liveFrame("phone", NORTHWIND, onPhone), caption: "390 px, default" },
  };
  for (const [id, caption, model] of STATES) {
    out[id] = { el: draw("desk", model).el, caption };
    if (id === "s3-c-not-accepted") out["s3-c-not-accepted-drawer"] = { el: notAcceptedWithDrawer(), caption: "1440 px, not accepted with Ada's drawer open" };
  }
  Object.assign(out, {
    "s3-c-projects": { el: draw("desk", { ...NORTHWIND, open: "projects" }, still).el, caption: "1440 px, the list of projects open" },
    "s3-c-next": { el: draw("desk", HARBOR).el, caption: "1440 px, the next project (Harbor app)" },
    "s3-c-spend": { el: draw("desk", { ...NORTHWIND, open: "spend" }, still).el, caption: "1440 px, the spend popover open" },
    "s3-c-places": { el: draw("desk", { ...NORTHWIND, list: { ...NORTHWIND.list, tab: "places" } }).el, caption: "1440 px, the list on its Places tab" },
  });
  for (const [id, dress, name, costume] of HOLIDAYS) {
    out[id] = { el: draw("desk", { ...NORTHWIND, world: holidayWorld(dress, name, costume) }).el, caption: `1440 px · ${name}` };
  }
  return out;
}

