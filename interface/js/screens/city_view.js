// @ts-check
// SCREEN-2, the City view (boards s2-c and s2-p): every project the service holds as one building of the city, labelled with its name, over the city's
// ground; the top bar, the left list on its Rooms tab, the decision toasts, the world controls (zoom out, zoom in, fit) and the bottom panel closed on its
// line on a computer; the phone shell with its icon bar, its spend row, its two zoom buttons and the feed's line on a phone. There is no follow bar and no
// agents' rail in the city. A building opens its project (`onOpen`); the keyboard reaches the buildings through the world's twin list "Projects", clipped
// until an entry holds the focus, and the building an entry names, or the one under the pointer, wears the brackets and its label the theme edge.
// The other states the boards list (UB-11c): loading (no building drawn until the read answers), one building, empty with no project (the sentence, the
// service's start line and its Copy field), the service unreachable (the band in the follow bar's place on a computer, the shell's notice on a phone; the
// city last read stays drawn) and the canvas not available (the line and the twin list "Projects" shown whole).
// The city is this screen's own world: the backdrop the caller gives is the building (SCREEN-3), which the city never draws. The world (city_view-world.js) is one
// scene and one camera for the whole city and for every building in it; the painter it is given makes every picture, and the screen imports none of the office's art.

import { h } from "../dom.js";
import { createWorldTwin } from "../blocks/world-twin.js";
import { canvasFallback, noProjectCard } from "../blocks/world-states.js";
import { NOTICE_WORDS } from "../blocks/toasts-model.js";
import { createDesktopFrame, createPhoneFrame } from "./frame.js";
import { createWorld } from "./city_view-world.js";
import { WORLD_WORDS } from "../blocks/world-marks.js";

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
 *   ground: (count: number, dress: string | null) => Pixels }} CityPainter the old city's art (it stays until CW6 removes it): the scale it is drawn at, the box of each lot and the pictures of a building and of the ground
 * @typedef {import("./city_view-world.js").WorldPainter} WorldPainter the world's painter: the paint service's pictures and the caches
 * @typedef {import("./city_view-world.js").FacadeData} FacadeData what a building's facade is drawn from
 * @typedef {import("./city_view-world.js").WorldHooks} WorldHooks
 */

/**
 * The city's states (s2-c, s2-p and their "Other states", drawn on UB-11c): `ready`, the default; `loading`, no building until the read answers; `empty`, the
 * service holds no project; `unreachable`, the band (the phone's notice) over the city last read; `no-canvas`, the line and the twin list in full.
 * @typedef {"ready" | "loading" | "empty" | "unreachable" | "no-canvas"} CityState
 */

/**
 * The screen's model: the city's state, its projects in the city's order, the building pointed at (or null), the service's start line (the empty state)
 * and the models of the chrome's blocks (a part the layout does not draw is not read).
 * @typedef {{
 *   state: CityState, projects: CityProject[], dress?: string | null, pointed?: string | null, startCommand?: string, plan?: import("./city_view-world.js").WorldModel["plan"],
 *   decor?: any[], interiors?: import("./city_view-world.js").WorldModel["interiors"], facades?: Record<string, FacadeData>, light?: import("./city_view-world.js").WorldModel["light"],
 *   top: TopModel, list: ListModel, toasts: ToastsModel, controls: { canEdit: boolean }, panel: PanelModel, phone: PhoneModel,
 * }} CityModel
 */

/**
 * The screen's handlers: the frame's (each block's), opening a project's building, and the clipboard and timer of the empty
 * state's Copy field (the tests replace them). Trying the service again is the terminal toast's, a handler of the toasts block.
 * @typedef {FrameHandlers & { onOpen?: (id: string) => void, copy?: Copier, later?: Later, world?: WorldHooks }} CityHandlers
 */

/** The line of the service unreachable (UB-11c): the terminal toast's sentence on a computer (the phone's names the address). */
export const UNREACHABLE = NOTICE_WORDS.unreachable;
/** The phone's list drawer: across the column, no handle, no way back to the city it stands in. */
const PHONE_LIST = Object.freeze({ drawer: true, back: false });

/**
 * The city's world: the one world of the camera (the ground, the buildings and, when zoomed in, their interiors), the twin list (clipped until it holds the focus)
 * and the place of the states' cards.
 * @param {Layout} layout
 * @param {{ onOpen: (id: string) => void, painter: WorldPainter, service?: { tick: () => void, busy: boolean }, hooks: WorldHooks, dpr?: () => number, glass?: (dress: string | null, plan: any) => any[], clock?: import("./building_view.js").Clock,
 *   cityRest?: { x: number, y: number, zoom: number } | null, view: { given?: { zoom: number, ox: number, oy: number } | null, measure?: () => import("../office/camera-control.js").Measure | null, store?: ReturnType<typeof import("./city_view-world.js").createStore> } }} options
 */
function createCity(layout, { onOpen, painter, service, hooks, dpr, glass, clock, cityRest, view }) {
  /** @type {CityModel | null} */
  let model = null;
  const world = createWorld({ layout, painter, ...(service ? { service } : {}), hooks: { ...hooks, onOpen }, ...(dpr ? { dpr } : {}), ...(glass ? { glass } : {}), ...(clock ? { clock } : {}), cityRest: cityRest || null, ...view });
  const fallbackTwin = createWorldTwin({ onOpen: (entry) => onOpen(entry.id), clipped: false });
  const state = h("div", { class: "wb-scr-02-state", hidden: true });
  const el = h("div", { class: `wb-scr-02-city is-${layout}`, "data-state": "ready" }, world.el, world.twinPlace, state);

  /** @type {{ command: string, el: HTMLElement } | null} */
  let card = null;
  /** @type {HTMLElement | null} */
  let fallback = null;
  /** @type {{ copy?: Copier, later?: Later }} */
  let clip = {};

  function draw() {
    if (!model) return;
    const { state: now, projects } = model;
    el.setAttribute("data-state", now);
    // the city's dress (the calendar's id): the painter dresses the ground and the facades with it
    if (model.dress) el.setAttribute("data-dress", model.dress);
    else el.removeAttribute("data-dress");
    const drawn = now === "ready" || now === "unreachable";
    world.set({
      plan: drawn && model.plan ? model.plan : null, decor: model.decor || [], dress: model.dress || null, facades: model.facades || {}, interiors: model.interiors || {},
      projects, ...(model.light ? { light: model.light } : {}),
    });
    world.twinPlace.hidden = !drawn;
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

  /** @param {CityModel} next @param {{ copy?: Copier, later?: Later }} copier */
  function set(next, copier) {
    model = next;
    clip = copier;
    draw();
  }

  return { el, set, world, twin: world.twin, fallbackTwin };
}

/**
 * The City view. On a computer it uses the desktop frame without the follow bar and the rail; on a phone the phone frame without the follow bar and the
 * agents' row (s2-p draws none of them), its toasts place holding the terminal toast alone, never a decision toast. `backdrop` is not drawn: the city's world is the screen's own.
 * @param {{ layout: Layout, backdrop: Backdrop, handlers?: CityHandlers, agentLook?: LookOf, painter: WorldPainter, service?: { tick: () => void, busy: boolean }, dpr?: () => number, glass?: (dress: string | null, plan: any) => any[],
 *   clock?: import("./building_view.js").Clock, cityRest?: { x: number, y: number, zoom: number } | null,
 *   view?: { given?: { zoom: number, ox: number, oy: number } | null, measure?: () => import("../office/camera-control.js").Measure | null, store?: ReturnType<typeof import("./city_view-world.js").createStore> } }} options
 */
export function createScreen({ layout, handlers = {}, agentLook, painter, service, dpr, glass, clock, cityRest, view = {} }) {
  if (!painter) throw new Error("the city needs its painter");
  const none = () => {};
  const onOpen = handlers.onOpen || none;
  const city = createCity(layout, { onOpen, painter, ...(service ? { service } : {}), hooks: handlers.world || {}, view, ...(dpr ? { dpr } : {}), ...(glass ? { glass } : {}), ...(clock ? { clock } : {}), cityRest: cityRest || null });
  const cityBackdrop = () => city.el;
  const copier = { ...(handlers.copy ? { copy: handlers.copy } : {}), ...(handlers.later ? { later: handlers.later } : {}) };

  if (layout === "phone") {
    // the icon bar's List button opens the list as a drawer and the spend row every meter in the sheet (the frame's `opens`, as SCREEN-26 draws them)
    // the drawer spans the column with no handle, and the city's list has no way back to the city
    const frame = createPhoneFrame({ backdrop: cityBackdrop, parts: { follow: false, rail: false }, handlers, agentLook, opens: true, listLayout: PHONE_LIST });
    frame.el.classList.add("wb-scr-02-phone");
    /** @param {CityModel} model */
    function set(model) {
      frame.setPhone(model.phone);
      if (frame.list) frame.list.set({ ...model.list, open: true });
      if (frame.panel) frame.panel.set(model.panel);
      if (frame.toasts) frame.toasts.set({ ...model.toasts, items: [] });   // s2-p draws no decision toasts: only the terminal toast shows
      frame.shell.setDim(model.state === "unreachable");
      city.set(model, copier);
    }
    return { el: frame.el, set, frame, city };
  }

  // in the city the list starts with its counters: "Back to the city" leads nowhere here (s2-c)
  const frame = createDesktopFrame({ backdrop: cityBackdrop, parts: { follow: false, rail: false }, handlers, agentLook, listLayout: { back: false } });
  frame.el.classList.add("wb-scr-02-desk");
  /** @param {CityModel} model */
  function set(model) {
    if (frame.top) frame.top.set(model.top);
    if (frame.list) frame.list.set(model.list);
    if (frame.toasts) frame.toasts.set(model.toasts);
    if (frame.controls) frame.controls.set(model.controls);
    if (frame.panel) { frame.panel.set(model.panel); frame.setPanel(model.panel.view); }
    city.set(model, copier);
  }
  return { el: frame.el, set, frame, city };
}
