// @ts-check
// SCREEN-2, the City view (boards s2-c and s2-p): every project the service holds as one building of the city, labelled with its name, over the city's
// ground; the top bar, the left list on its Rooms tab, the decision toasts, the world controls (zoom out, zoom in, fit) and the bottom panel closed on its
// line on a computer; the phone shell with its icon bar, its spend row, its two zoom buttons and the feed's line on a phone. There is no follow bar and no
// agents' rail in the city. A building opens its project (`onOpen`); the keyboard reaches the buildings through the world's twin list "Projects", clipped
// until an entry holds the focus, and the building an entry names, or the one under the pointer, wears the brackets and its label the theme edge.
// The other states the boards list (UB-11c): loading (no building drawn until the read answers), one building, empty with no project (the sentence, the
// service's start line and its Copy field), the service unreachable (the band in the follow bar's place on a computer, the shell's notice on a phone; the
// city last read stays drawn) and the canvas not available (the line and the twin list "Projects" shown whole).
// The city is this screen's own world: the backdrop the caller gives is the building (SCREEN-3), which the city never draws. The city's art (its ground, its
// lawn, its street and one building per project) is drawn by the city painter the caller gives, once for each picture and kept; the screen only places
// the canvases and imports none of the office's art.

import { h } from "../dom.js";
import { buildingLabel } from "../blocks/world-labels.js";
import { WORLD_WORDS, brackets, placeAt } from "../blocks/world-marks.js";
import { artCanvas } from "../blocks/pixel-art.js";
import { createWorldTwin } from "../blocks/world-twin.js";
import { canvasFallback, noProjectCard } from "../blocks/world-states.js";
import { note } from "../blocks/dialog.js";
import { createDesktopFrame, createPhoneFrame } from "./frame.js";

/**
 * @typedef {import("./frame.js").Layout} Layout
 * @typedef {import("./frame.js").Backdrop} Backdrop
 * @typedef {import("./frame.js").FrameHandlers} FrameHandlers
 * @typedef {import("./frame.js").LookOf} LookOf
 * @typedef {Parameters<ReturnType<typeof import("../blocks/topbar.js").createTopBar>["set"]>[0]} TopModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/left-list.js").createLeftList>["set"]>[0]} ListModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/toasts.js").createToasts>["set"]>[0]} ToastsModel
 * @typedef {import("../blocks/feed.js").PanelModel} PanelModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/phone-shell.js").createPhoneShell>["set"]>[0]} PhoneModel
 * @typedef {import("../blocks/copy.js").Copier} Copier
 * @typedef {import("../blocks/copy.js").Later} Later
 */

/**
 * A project of the city: one building. `floors` is the number of its area rooms (1 to 4; a project whose agents are not read has none, and one floor is
 * drawn); `agents` and `waiting` are what the twin list says of it when the picture cannot be drawn.
 * @typedef {{ id: string, name: string, floors?: number, agents?: number, waiting?: boolean }} CityProject
 */

/**
 * @typedef {{ w: number, h: number, data: Uint8ClampedArray<ArrayBuffer> }} Pixels
 * @typedef {{ x: number, y: number, w: number, h: number }} CityBox  in CSS px
 * @typedef {{ scale: number, lot: (i: number, project: CityProject) => CityBox, building: (i: number, project: CityProject, dress: string | null, lit?: number) => Pixels,
 *   ground: (count: number, dress: string | null) => Pixels }} CityPainter the city's art: the scale it is drawn at, the box of each lot and the pictures of a building and of the ground
 */

/**
 * The city's states (s2-c, s2-p and their "Other states", drawn on UB-11c): `ready`, the default; `loading`, no building until the read answers; `empty`, the
 * service holds no project; `unreachable`, the band (the phone's notice) over the city last read; `no-canvas`, the line and the twin list in full.
 * @typedef {"ready" | "loading" | "empty" | "unreachable" | "no-canvas"} CityState
 */

/**
 * The screen's model: the city's state, its projects in the city's order, the building pointed at (or null), the service's start line (the empty state) and
 * its address (the phone's notice), and the models of the chrome's blocks (a part the layout does not draw is not read).
 * @typedef {{
 *   state: CityState, projects: CityProject[], dress?: string | null, pointed?: string | null, startCommand?: string, address?: string,
 *   top: TopModel, list: ListModel, toasts: ToastsModel, controls: { canEdit: boolean }, panel: PanelModel, phone: PhoneModel,
 * }} CityModel
 */

/**
 * The screen's handlers: the frame's (each block's), opening a project's building, trying the service again, and the clipboard and timer of the empty
 * state's Copy field (the tests replace them).
 * @typedef {FrameHandlers & { onOpen?: (id: string) => void, onRetry?: () => void, copy?: Copier, later?: Later }} CityHandlers
 */

/** The band of the service unreachable (UB-11c), in the follow bar's place on a computer. */
export const UNREACHABLE = "The service could not be reached. Is it still running?";
/** The phone's list drawer: across the column, no handle, no way back to the city it stands in. */
const PHONE_LIST = Object.freeze({ drawer: true, back: false });

/**
 * The city's world: the ground, one building per project with its label, the twin list (clipped until it holds the focus) and the place of the states'
 * cards.
 * @param {Layout} layout
 * @param {{ onOpen: (id: string) => void, painter: CityPainter }} handlers
 */
function createCity(layout, { onOpen, painter }) {
  /** @type {CityModel | null} */
  let model = null;
  /** @type {string | null} */
  let pointed = null;
  const ground = h("div", { class: "wb-scr-02-ground", "aria-hidden": "true" });
  const buildings = h("div", { class: "wb-scr-02-blds" });
  const twin = createWorldTwin({ onOpen: (entry) => onOpen(entry.id), onFocusEntry: (entry) => point(entry ? entry.id : null) });
  const fallbackTwin = createWorldTwin({ onOpen: (entry) => onOpen(entry.id), clipped: false });
  const twinPlace = h("div", { class: "wb-scr-02-twin" }, twin.el);
  const state = h("div", { class: "wb-scr-02-state", hidden: true });
  const el = h("div", { class: `wb-scr-02-city is-${layout}`, "data-state": "ready" }, ground, buildings, twinPlace, state);

  /** @type {{ command: string, el: HTMLElement } | null} */
  let card = null;
  /** @type {HTMLElement | null} */
  let fallback = null;
  /** @type {{ copy?: Copier, later?: Later }} */
  let clip = {};

  /** @type {Map<string, { box: HTMLElement, project: CityProject, lot: CityBox, canvas: HTMLCanvasElement }>} */
  let drawnBuildings = new Map();
  /** The canvases made, by building key, so that a redraw reuses them. @type {Map<string, HTMLCanvasElement>} */
  const canvases = new Map();
  /** The ground's key (lot count and dress): the canvas is replaced only when it changes. @type {string | null} */
  let groundKey = null;

  /**
   * A building's box: a button at its lot, holding the painter's picture of the building and its label centred over the box's top edge, so that the label
   * opens the building too. `mark` gives it its picture, its label and, while it is pointed at, the brackets.
   * @param {CityProject} project
   * @param {CityBox} slot
   */
  function building(project, slot) {
    const box = h("button", { type: "button", class: "wb-scr-02-bld", tabindex: "-1", "aria-label": `Open ${project.name}`, title: project.name });
    box.addEventListener("click", () => onOpen(project.id));
    // a mouse marks the building; a touch never does (a tap's emulated mouse events would leave the mark behind)
    box.addEventListener("pointerenter", (/** @type {PointerEvent} */ e) => { if (e && e.pointerType === "mouse") point(project.id); });
    box.addEventListener("pointerleave", () => point(null));
    return placeAt(box, slot.x, slot.y);
  }

  /** Each building's label, with the theme edge and the brackets on the one pointed at; the boxes stay, so the pointer never leaves one by a redraw. */
  function mark() {
    for (const { box, project, lot, canvas } of drawnBuildings.values()) {
      const marked = pointed === project.id;
      box.classList.toggle("is-pointed", marked);
      // the label carries a class of the screen's own, so that the phone's stylesheet caps its width without naming the block's classes
      const label = placeAt(buildingLabel({ name: project.name, selected: marked }), lot.w / 2, -2);
      label.classList.add("wb-scr-02-blabel");
      box.replaceChildren(canvas, label, ...(marked ? [brackets()] : []));
    }
  }

  function draw() {
    if (!model) return;
    const { state: now, projects } = model;
    el.setAttribute("data-state", now);
    // the city's dress (the calendar's id): the painter dresses the ground and the facades with it
    if (model.dress) el.setAttribute("data-dress", model.dress);
    else el.removeAttribute("data-dress");
    const drawn = now === "ready" || now === "unreachable";
    const count = drawn ? projects.length : 0;
    const dress = model.dress || null;
    if (now === "no-canvas") {
      ground.replaceChildren();
      groundKey = null;
    } else {
      const key = Math.min(count, 16) + "|" + (dress || "");
      if (key !== groundKey) {
        groundKey = key;
        ground.replaceChildren(artCanvas(painter.ground(count, dress), painter.scale));
      }
    }
    const used = new Set();
    drawnBuildings = new Map((drawn ? projects : []).map((project, i) => {
      const lot = painter.lot(i, project);
      const key = project.id + "|" + (project.floors || 1) + "|" + (i % 2) + "|" + (dress || "");
      used.add(key);
      let canvas = canvases.get(key);
      if (!canvas) {
        canvas = artCanvas(painter.building(i, project, dress), painter.scale);
        canvases.set(key, canvas);
      }
      return [project.id, { box: building(project, lot), project, lot, canvas }];
    }));
    for (const key of [...canvases.keys()]) if (!used.has(key)) canvases.delete(key);
    buildings.replaceChildren(...[...drawnBuildings.values()].map((b) => b.box));
    mark();
    twinPlace.hidden = !drawn;
    twin.set({ title: WORLD_WORDS.projects, entries: projects.map(({ id, name }) => ({ kind: "project", id, name })) });
    if (now === "empty") {
      const command = model.startCommand || "";
      if (!card || card.command !== command) card = { command, el: noProjectCard({ command, ...clip }) };
      if (card.el.parentNode !== state) state.replaceChildren(card.el);
    } else if (now === "no-canvas") {
      fallbackTwin.set({ title: WORLD_WORDS.projects, entries: projects.map(({ id, name, agents, waiting }) => ({ kind: "project", id, name, agents, waiting })) });
      if (!fallback) fallback = canvasFallback("city", fallbackTwin.el);
      if (fallback.parentNode !== state) state.replaceChildren(fallback);
    } else {
      state.replaceChildren();
    }
    state.hidden = now !== "empty" && now !== "no-canvas";
  }

  /** The building under the pointer or named by the focused twin entry. @param {string | null} id */
  function point(id) {
    if (id === pointed) return;
    pointed = id;
    mark();
  }

  /** @param {CityModel} next @param {{ copy?: Copier, later?: Later }} copier */
  function set(next, copier) {
    model = next;
    clip = copier;
    pointed = next.pointed === undefined ? pointed : next.pointed;
    draw();
  }

  return { el, set, twin, fallbackTwin, pointed: () => pointed };
}

/**
 * The City view. On a computer it uses the desktop frame without the follow bar and the rail; on a phone the phone frame without the follow bar, the
 * agents' row and the toasts (s2-p draws none of them). `backdrop` is not drawn: the city's world is the screen's own.
 * @param {{ layout: Layout, backdrop: Backdrop, handlers?: CityHandlers, agentLook?: LookOf, painter: CityPainter }} options
 */
export function createScreen({ layout, handlers = {}, agentLook, painter }) {
  if (!painter) throw new Error("the city needs its painter");
  const none = () => {};
  const onOpen = handlers.onOpen || none;
  const onRetry = handlers.onRetry || none;
  const city = createCity(layout, { onOpen, painter });
  const cityBackdrop = () => city.el;
  const copier = { ...(handlers.copy ? { copy: handlers.copy } : {}), ...(handlers.later ? { later: handlers.later } : {}) };

  if (layout === "phone") {
    // the icon bar's List button opens the list as a drawer and the spend row every meter in the sheet (the frame's `opens`, as SCREEN-26 draws them)
    // the drawer spans the column with no handle, and the city's list has no way back to the city
    const frame = createPhoneFrame({ backdrop: cityBackdrop, parts: { follow: false, rail: false, toasts: false }, handlers, agentLook, opens: true, listLayout: PHONE_LIST });
    frame.el.classList.add("wb-scr-02-phone");
    /** @param {CityModel} model */
    function set(model) {
      frame.setPhone(model.phone);
      if (frame.list) frame.list.set({ ...model.list, open: true });
      if (frame.panel) frame.panel.set(model.panel);
      frame.shell.setNotice(model.state === "unreachable" ? { kind: "unreachable", address: model.address || "" } : null);
      city.set(model, copier);
    }
    return { el: frame.el, set, frame, city };
  }

  // in the city the list starts with its counters: "Back to the city" leads nowhere here (s2-c)
  const frame = createDesktopFrame({ backdrop: cityBackdrop, parts: { follow: false, rail: false }, handlers, agentLook, listLayout: { back: false } });
  frame.el.classList.add("wb-scr-02-desk");
  const retry = h("button", { type: "button", class: "pui-btn pui-outline pui-surface", text: "Try again" });
  retry.addEventListener("click", () => onRetry());
  const band = h("div", { class: "wb-scr-02-band" }, note("error", UNREACHABLE), retry);

  /** @param {CityModel} model */
  function set(model) {
    if (frame.top) frame.top.set(model.top);
    if (frame.list) frame.list.set(model.list);
    if (frame.toasts) frame.toasts.set(model.toasts);
    if (frame.controls) frame.controls.set(model.controls);
    if (frame.panel) { frame.panel.set(model.panel); frame.setPanel(model.panel.view); }
    const unreachable = model.state === "unreachable";
    frame.el.classList.toggle("wb-scr-02-banded", unreachable);
    frame.setOverlay(unreachable ? band : null, "free");
    city.set(model, copier);
  }
  return { el: frame.el, set, frame, city };
}
