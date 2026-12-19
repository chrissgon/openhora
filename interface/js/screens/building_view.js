// @ts-check
// SCREEN-3, the building view, the main screen (boards s3-c, s3-p, the views s3-c-projects, s3-c-next, s3-c-spend, s3-c-places and the holiday frames
// s3-c-christmas to s3-c-winter): the shared frame (the top bar, the follow bar, the left list, the agent rail, the toasts, the world controls and the
// closed bottom panel on a computer; the phone shell on a phone) over the building, the world every other screen stands on.
// The building is this module's Backdrop (`buildingBackdrop`): the outside of the building painted by the art's own code (the caller gives the painter,
// so no art is drawn here), at 2 times, the camera on the break room and Marketing; the rooms' tabs (UB-11) on the rooms' top edges; the figures in the
// picture (UB-11, the renderer's figure in its state's pose with the label the bubble setting draws); a caption where the art the port lacks would stand;
// and the world's twin list, clipped until it holds the focus, naming every room and figure for the keyboard. Every screen gets the same building by
// passing this backdrop to its frame; only this screen redraws it, through its own `set`.
// The screen stores what its board changes on it and nothing else: the list's tab and whether the list is open, and which top bar popover is drawn
// open. Everything else is the caller's: a project chosen, the next project, a link to another screen go to the handlers.

import { h } from "../dom.js";
import { artCanvas } from "../blocks/pixel-art.js";
import { createFigure } from "../blocks/world-figure.js";
import { roomTab } from "../blocks/world-labels.js";
import { boardHint, missingArt, placeAt } from "../blocks/world-marks.js";
import { createWorldTwin } from "../blocks/world-twin.js";
import { createDesktopFrame, createPhoneFrame } from "./frame.js";

/**
 * @typedef {import("./frame.js").Backdrop} Backdrop
 * @typedef {import("./frame.js").Layout} Layout
 * @typedef {import("./frame.js").LookOf} LookOf
 * @typedef {import("./frame.js").FrameHandlers} FrameHandlers
 * @typedef {import("../office/art/character/appearance.js").Appearance} Appearance
 * @typedef {import("../blocks/pixel-art.js").FigureFrame} FigureFrame
 * @typedef {import("../blocks/world-labels.js").WorldState} WorldState
 * @typedef {import("../blocks/world-labels.js").BubbleSetting} BubbleSetting
 * @typedef {import("../blocks/world-twin.js").TwinEntry} TwinEntry
 */

/**
 * The date the building is dressed for (the art's own names: `june` is Festa Junina), or null for no dress.
 * @typedef {"christmas" | "halloween" | "carnival" | "june" | "spring" | "summer" | "autumn" | "winter"} Dress
 * @typedef {{ w: number, h: number, data: Uint8ClampedArray<ArrayBuffer> }} Pixels
 * @typedef {(dress: Dress | null) => Pixels} BuildingPainter the outside of the building for a date, in art pixels; the caller paints it
 * @typedef {{ x: number, y: number }} Point
 * @typedef {{ desk: Point, phone: Point }} Camera where the art's top left corner stands in the world, in CSS pixels, for each layout
 */

/**
 * A room: its twin entry, and its tab where the camera shows its top edge (`at`, in art pixels; null when the camera does not show it).
 * @typedef {{ id: string, name: string, agents: number, waiting?: boolean, opens?: boolean, at: Point | null }} WorldRoom
 */

/**
 * A figure: its twin entry, and where the picture draws it (`drawn`, in art pixels for the figure's top left corner; absent when the camera does not show it). Only a figure with a
 * look is drawn.
 * @typedef {{ id: string, name: string, state: WorldState, room: string, decisions?: number, look?: Appearance | null,
 *   step?: { kind: string, target?: string | null } | null, drawn?: FigureFrame & { at: Point } }} WorldFigure
 */

/**
 * A caption where art the port does not hold yet would stand, in art pixels: with a `size`, a dashed area of that size holding the caption (a part of
 * the building the art lacks); without one, the caption alone on a small card (a dress the art lacks).
 * @typedef {{ text: string, at: Point, size?: { w: number, h: number } }} WorldNote
 */

/**
 * The building's model: the project it belongs to, the date it is dressed for, the scale and camera of the art, its rooms and figures in the default
 * layout's order (each room, then its figures), the bubble setting and the captions of the art it lacks.
 * @typedef {{ project: string, dress: Dress | null, scale: 2 | 3 | 4, camera: Camera, rooms: WorldRoom[], figures: WorldFigure[], setting: BubbleSetting,
 *   notes?: WorldNote[] }} BuildingWorld
 */

/**
 * What a click in the world does: a room's tab or its twin entry opens the room's board, a figure (or its entry) opens the agent's drawer, a double-click
 * follows it.
 * @typedef {{ onRoom?: (id: string) => void, onAgent?: (id: string) => void, onFollow?: (id: string) => void }} WorldHandlers
 */

/** Where the twin list stands in the world while it holds the focus, for each layout (right of the left list on a computer, under the bars on a phone). */
const TWIN_AT = { desk: { x: 380, y: 140 }, phone: { x: 16, y: 260 } };

const none = () => {};

/** @type {WeakMap<HTMLElement, { set: (world: BuildingWorld) => void }>} */
const live = new WeakMap();

/**
 * The building in one layout: `{ el, set(world) }`. `el` fills the world; `set` draws a building model into it.
 * @param {{ layout: Layout, paint: BuildingPainter, handlers?: WorldHandlers }} options
 */
export function createBuildingWorld({ layout, paint, handlers = {} }) {
  const { onRoom = none, onAgent = none, onFollow = none } = handlers;
  const el = h("div", { class: `wb-scr-03-world is-${layout}`, "data-layout": layout });
  const twin = createWorldTwin({
    onOpen: (entry) => {
      if (entry.kind === "figure") onAgent(entry.id);
      else if (entry.kind === "room") onRoom(entry.id);
    },
  });
  const twinBox = placeAt(h("div", { class: "wb-scr-03-twin" }, twin.el), TWIN_AT[layout].x, TWIN_AT[layout].y);
  /** @type {Map<Dress | "plain", Pixels>} */
  const painted = new Map();

  /** @param {BuildingWorld} world */
  function set(world) {
    const key = world.dress || "plain";
    if (!painted.has(key)) painted.set(key, paint(world.dress));
    const camera = world.camera[layout];
    const at = (/** @type {Point} */ p) => ({ x: camera.x + p.x * world.scale, y: camera.y + p.y * world.scale });
    const art = placeAt(h("div", { class: "wb-scr-03-art", "data-dress": key }, artCanvas(/** @type {Pixels} */ (painted.get(key)), world.scale)), camera.x, camera.y);

    const tabs = world.rooms.filter((room) => room.at).map((room) => {
      const opens = room.opens !== false;
      const point = at(/** @type {Point} */ (room.at));
      const tab = placeAt(roomTab({ name: room.name, agents: room.agents, waiting: Boolean(room.waiting), opens }), point.x, point.y);
      tab.setAttribute("data-room", room.id);
      if (opens) {
        tab.setAttribute("title", boardHint(room.name));
        tab.addEventListener("click", () => onRoom(room.id));
      }
      return tab;
    });

    // a figure is drawn by the renderer from its look; one with no look (the owl's art is new, not drawn yet) stays in the twin list only
    const figures = world.figures.filter((figure) => figure.drawn && figure.look).map((figure) => {
      const drawn = /** @type {FigureFrame & { at: Point }} */ (figure.drawn);
      const look = /** @type {Appearance} */ (figure.look);
      const made = createFigure({ onOpen: () => onAgent(figure.id), onFollow: () => onFollow(figure.id) });
      made.set({ name: figure.name, state: figure.state, look, step: figure.step || null, pose: drawn.pose, dir: drawn.dir,
        frame: drawn.frame, held: drawn.held, seated: drawn.seated, scale: world.scale, setting: world.setting });
      made.el.setAttribute("data-agent", figure.id);
      const point = at(drawn.at);
      return placeAt(made.el, point.x, point.y);
    });

    const notes = (world.notes || []).map((note) => {
      const point = at(note.at);
      // a gap is sized by an empty canvas inside its 1 px dashed border (the canvas's own width and height attributes: the script writes no size to a
      // style), so that the whole place is the missing art's size; the caption is laid over it
      const size = note.size;
      const inner = (/** @type {number} */ n) => Math.max(0, Math.round(n * world.scale) - 2);
      const sizer = size ? h("canvas", { class: "wb-scr-03-sizer", width: inner(size.w), height: inner(size.h), "aria-hidden": "true" }) : null;
      const caption = size ? h("div", { class: "wb-scr-03-caption" }, missingArt(note.text)) : missingArt(note.text);
      const box = h("div", { class: size ? "wb-scr-03-gap" : "wb-scr-03-note" }, sizer, caption);
      return placeAt(box, point.x, point.y);
    });

    /** @type {TwinEntry[]} */
    const entries = [];
    for (const room of world.rooms) {
      entries.push({ kind: "room", id: room.id, name: room.name, agents: room.agents, waiting: Boolean(room.waiting) });
      for (const figure of world.figures.filter((f) => f.room === room.name)) {
        entries.push({ kind: "figure", id: figure.id, name: figure.name, state: figure.state, room: figure.room, decisions: figure.decisions || 0, look: figure.look || null });
      }
    }
    twin.set({ title: world.project, entries });
    el.setAttribute("aria-label", `${world.project}, the building`);
    el.replaceChildren(art, ...tabs, ...figures, ...notes, twinBox);
  }

  const made = { el, set };
  live.set(el, made);
  return made;
}

/**
 * The building as a Backdrop: each call draws a new building in the layout asked for. Every screen's frame takes it; this screen redraws it through
 * its own `set` (`model.world`).
 * @param {{ world: BuildingWorld, paint: BuildingPainter, handlers?: WorldHandlers }} options
 * @returns {Backdrop}
 */
export function buildingBackdrop({ world, paint, handlers }) {
  return (layout) => {
    const made = createBuildingWorld({ layout, paint, handlers });
    made.set(world);
    return made.el;
  };
}

/**
 * The screen's model: the frame's parts as the blocks take them, the building (redrawn when the backdrop is this module's), and the top bar's popover
 * drawn open (the list of projects, the spend popover) or none.
 * @typedef {Parameters<ReturnType<typeof import("../blocks/topbar.js").createTopBar>["set"]>[0]} TopModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/left-list.js").createLeftList>["set"]>[0]} ListModel
 * @typedef {import("../blocks/follow-bar-model.js").FollowModel} FollowModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/agent-rail.js").createAgentRail>["set"]>[0]} RailModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/toasts.js").createToasts>["set"]>[0]} ToastsModel
 * @typedef {import("../blocks/feed.js").PanelModel} PanelModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/phone-shell.js").createPhoneShell>["set"]>[0]} PhoneModel
 * @typedef {{ top: TopModel, list: ListModel, follow: FollowModel, rail: RailModel, toasts: ToastsModel, controls: { canEdit: boolean }, panel: PanelModel,
 *   phone: PhoneModel, world?: BuildingWorld, open?: "projects" | "spend" | null }} BuildingModel
 */

/**
 * The button of the top bar that opens a popover: the project switcher's name (its list is a listbox) or the spend button (its popover is a dialog named
 * for the spend). The top bar opens a popover only from its button, so a screen that draws one open presses it.
 * @param {HTMLElement} bar
 * @param {"projects" | "spend"} which
 * @returns {HTMLElement | null}
 */
function opener(bar, which) {
  if (which === "projects") return /** @type {HTMLElement | null} */ (bar.querySelector('[aria-haspopup="listbox"]'));
  const dialogs = /** @type {HTMLElement[]} */ (Array.from(bar.querySelectorAll('[aria-haspopup="dialog"]')));
  return dialogs.find((button) => (button.getAttribute("aria-label") || "").startsWith("Spend")) || null;
}

/**
 * SCREEN-3. `options.backdrop` is the world: this module's `buildingBackdrop` (then `set` redraws it with `model.world`) or the caller's.
 * @param {{ layout: Layout, backdrop: Backdrop, handlers?: FrameHandlers, agentLook?: LookOf }} options
 */
export function createScreen({ layout, backdrop, handlers = {}, agentLook }) {
  /** @type {HTMLElement[]} */
  const worlds = [];
  const keep = (/** @type {Layout} */ l) => { const world = backdrop(l); worlds.push(world); return world; };
  /** @type {ListModel | null} */
  let list = null;
  /** @type {{ set: (model: ListModel) => void } | null} */
  let listBlock = null;
  const drawList = () => { if (listBlock && list) listBlock.set(list); };

  const listHandlers = {
    ...handlers.list,
    /** @param {"rooms" | "places"} tab */
    onTab: (tab) => {
      if (list) { list = { ...list, tab }; drawList(); }
      if (handlers.list && handlers.list.onTab) handlers.list.onTab(tab);
    },
    onToggleList: () => {
      if (list) { list = { ...list, open: list.open === false }; drawList(); }
      if (handlers.list && handlers.list.onToggleList) handlers.list.onToggleList();
    },
  };
  const frameHandlers = { ...handlers, list: listHandlers };

  /** @param {BuildingModel} model */
  function redraw(model) {
    if (!model.world) return;
    for (const world of worlds) {
      const made = live.get(world);
      if (made) made.set(model.world);
    }
  }

  if (layout === "phone") {
    // on a phone the list is a drawer across the column that the frame opens and closes from the icon bar (and Escape), with no handle and no way back
    // to the city, as SCREEN-26 draws it (s26-p-list); the spend row opens every meter in the sheet (the frame's `opens`)
    const phoneHandlers = { ...frameHandlers, list: { ...listHandlers, onToggleList: () => { if (handlers.list && handlers.list.onToggleList) handlers.list.onToggleList(); } } };
    const frame = createPhoneFrame({ backdrop: keep, handlers: phoneHandlers, agentLook, opens: true, listLayout: { drawer: true, back: false } });
    listBlock = frame.list;
    const el = frame.el;
    el.classList.add("wb-scr-03-screen");
    /** @param {BuildingModel} model */
    const set = (model) => {
      list = { ...model.list, open: true };
      frame.setPhone(model.phone);
      if (frame.follow) frame.follow.set(model.follow);
      drawList();
      if (frame.rail) frame.rail.set(model.rail);
      if (frame.toasts) frame.toasts.set(model.toasts);
      if (frame.panel) frame.panel.set(model.panel);
      redraw(model);
    };
    return { el, set, frame };
  }

  const frame = createDesktopFrame({ backdrop: keep, handlers: frameHandlers, agentLook });
  listBlock = frame.list;
  const el = frame.el;
  el.classList.add("wb-scr-03-screen");
  /** @param {BuildingModel} model */
  const set = (model) => {
    list = { ...model.list };
    const top = frame.top;
    if (top) {
      top.set(model.top);
      top.closePopovers();
      const button = model.open ? opener(top.el, model.open) : null;
      if (button && button.getAttribute("aria-expanded") !== "true") button.click();
    }
    if (frame.follow) {
      frame.follow.set(model.follow);
      frame.el.classList.toggle("has-follow", Boolean(model.follow.request));   // no tracked request: the follow bar is hidden and the list and rail move up
    }
    drawList();
    if (frame.rail) frame.rail.set(model.rail);
    if (frame.toasts) frame.toasts.set(model.toasts);
    if (frame.controls) frame.controls.set(model.controls);
    if (frame.panel) { frame.panel.set(model.panel); frame.setPanel(model.panel.view); }
    redraw(model);
  };
  return { el, set, frame };
}
