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
// On a computer the screen draws the building's states (flows.md SCREEN-3 "States"; world-layout REQ-14, EDGE-14, EDGE-22, EDGE-37): loading (no world
// until the read answers), empty (no area agent: the rooms the caller's world holds, its dashed markers and the sentence, no command), not accepted (the
// world last read dimmed; the accept command and Copy are the terminal toast's, in the toasts stack at the bottom right), the service unreachable (the world
// last read; the terminal toast with Try again), the canvas not available (the line and the twin list in full) and an unknown project (the band and the camera
// controls alone). The unknown project's band stands in the follow bar's place. On a phone the states are the phone layout's (SCREEN-26), so this screen's phone
// frame draws the model as ready.

import { h } from "../dom.js";
import { NO_PROJECT } from "../format.js";
import { createCameraControl } from "../office/camera-control.js";
import { attachInput, keyAction } from "../blocks/world-input.js";
import { WORLD_WORDS, inviteCard } from "../blocks/world-marks.js";
import { createWorldTwin } from "../blocks/world-twin.js";
import { canvasFallback, noProjectCard } from "../blocks/world-states.js";
import { note } from "../blocks/dialog.js";
import { NOTICE_WORDS } from "../blocks/toasts-model.js";
import { createDesktopFrame, createPhoneFrame } from "./frame.js";
import { browserClock, createInterior, twinEntries } from "./building_view-interior.js";

export { twinEntries };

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
 * The date the building is dressed for, or null for no dress: a dress id of the calendar (DRESS-1's `office/dress/calendar.js`); the eight ids the art
 * draws today are christmas, halloween, carnival, june (Festa Junina), spring, summer, autumn, winter.
 * @typedef {string} Dress
 * @typedef {{ w: number, h: number, data: Uint8ClampedArray<ArrayBuffer> }} Pixels
 * @typedef {(dress: Dress | null, plan?: import("../office/building/plan.js").Plan) => Pixels} BuildingPainter the building for a date and a plan, in art pixels; the caller paints it (with no plan: the stand-in)
 * @typedef {BuildingPainter & { occluders?: (dress: Dress | null, plan: import("../office/building/plan.js").Plan) => import("../office/building/paint.js").Occluder[],
 *   glass?: (dress: Dress | null, plan: import("../office/building/plan.js").Plan) => import("../office/building/paint.js").Glass[] }} FloorPainter a painter that also gives each piece of the floor as a picture of its own (`occluders`): a figure that stands higher than a piece is drawn behind it; and each window's glass (`glass`), where the view lays the sky
 * @typedef {{ x: number, y: number }} Point
 * @typedef {{ desk: Point, phone: Point }} Camera where the art's top left corner stands in the world, in CSS pixels, for each layout
 */

/**
 * A room: its twin entry, and its tab where the camera shows its top edge (`at`, in art pixels; null when the camera does not show it).
 * @typedef {{ id: string, name: string, agents: number, waiting?: boolean, opens?: boolean, at: Point | null, size?: { w: number, h: number } }} WorldRoom
 */

/**
 * A figure: its twin entry, and where the picture draws it (`drawn`, in art pixels for the figure's top left corner; absent when the camera does not show it). Only a figure with a
 * look is drawn, or the Reception's owl (`kind: "owl"`, drawn from the canvas art). `costume` is the renderer's costume of the day's dress (DRESS-1). The owl's
 * `oldestCard` is the id of the oldest decision of the Reception (its raised wing opens it) and its `deliveries` are the open tasks of other agents (its trips).
 * The owl's `drawn.pose` is `type` while the Reception works (at its keyboard, behind the desk) and `sit` otherwise (on it).
 * @typedef {{ id: string, name: string, state: WorldState, room: string, decisions?: number, look?: Appearance | null, kind?: "agent" | "owl",
 *   oldestCard?: number | null, deliveries?: { task: string, to: string }[], reach?: Point,
 *   step?: { kind: string, target?: string | null } | null, costume?: string | null, roomId?: string, drawn?: FigureFrame & { at: Point, wander?: boolean, depth?: number } }} WorldFigure
 */

/**
 * A caption where art the port does not hold yet would stand, in art pixels: with a `size`, a dashed area of that size holding the caption (a part of
 * the building the art lacks); without one, the caption alone on a small card (a dress the art lacks).
 * @typedef {{ text: string, at: Point, size?: { w: number, h: number } }} WorldNote
 */

/**
 * The building's model: the project it belongs to, the date it is dressed for, the scale and camera of the art, its rooms and figures in the default
 * layout's order (each room, then its figures), the bubble setting, the captions of the art it lacks and the dashed markers where a part the building
 * lacks would stand (the area rooms of a project with no area agent), in art pixels.
 * @typedef {{ project: string, dress: Dress | null, scale: 2 | 3 | 4, camera?: Camera, building?: { x: number, y: number, w: number, h: number }, rooms: WorldRoom[], figures: WorldFigure[], setting: BubbleSetting,
 *   notes?: WorldNote[], markers?: Point[], plan?: import("../office/building/plan.js").Plan, notDrawn?: number, origin?: Point,
 *   cells?: import("../office/building/cells.js").Cells, idle?: Point[], idleSpots?: import("../office/idle-spots.js").IdleSpot[], decorLater?: boolean, seed?: string,
 *   handovers?: { id: number, from: string, to: string, carrying: "envelope" | "box" }[], light?: { mode: "auto" | "day" | "night", offset: number | null } }} BuildingWorld
 * `camera` is the boards' fixed first frame; the live page leaves it out and starts at the overview. `building` is the building in art pixels (the whole art
 * when left out). `plan` is the interior the world was made from (a hand-made world has none); `notDrawn` is the number of agents the picture left out past its cap. The
 * walking fields are optional like the plan (a hand-made world has none, and then nobody walks): `origin` is the building's top left corner in the picture,
 * `cells` the plan's walk cells, `idle` the break room's homes as figure points, `idleSpots` the objects of the idle life as figure points (office/idle.js) and `seed` the project's id.
 * `handovers` are today's newest messages between agents (the feed day read), which the senders walk (WP-4). `light` is the day and night setting and the runtime's zone
 * (`offset` in minutes from UTC, null until the clock read answers): with none, or in Automatic with no zone or no wall clock, the world is drawn by day.
 */

/**
 * What a click in the world does: a room's tab or its twin entry opens the room's board, a figure (or its entry) opens the agent's drawer, a double-click
 * follows it, and the owl's raised wing opens the Reception's oldest decision.
 * @typedef {{ onRoom?: (id: string) => void, onAgent?: (id: string) => void, onFollow?: (id: string) => void, onCard?: (decision: number) => void }} WorldHandlers
 */

const none = () => {};

/**
 * The clock the building's scene runs on: the browser's animation frame and its cancel, the time in ms, whether motion is reduced (read each time it is
 * asked), whether the page is hidden, the hour of the viewer's own clock (0 to 23: only the greeting of a talk reads it) and the instant in ms since the epoch (`wall`: the
 * day and night reads it; a fake clock has none, so a test never depends on the wall clock). The default is the browser's own; a test gives a fake one.
 * @typedef {{ raf: (fn: (t: number) => void) => number, caf: (h: number) => void, now: () => number, reduced: () => boolean, hidden?: () => boolean, hour?: () => number | null,
 *   wall?: () => number }} Clock
 */

/** @type {WeakMap<HTMLElement, { set: (world: BuildingWorld) => void }>} */
const live = new WeakMap();

/**
 * The building in one layout: `{ el, set(world) }`. `el` fills the world; `set` draws a building model into it. The building is one `createInterior` (its picture, its
 * figures, its light and its twin list) with the camera and the pointer put on it: the camera's layer is the interior's own.
 * @param {{ layout: Layout, paint: FloorPainter, handlers?: WorldHandlers, clock?: Clock }} options
 */
export function createBuildingWorld({ layout, paint, handlers = {}, clock = browserClock() }) {
  const { onFollow = none } = handlers;
  /** @type {() => import("../office/camera-control.js").Measure | null} the frame's measure; none until a mount gives one */
  let measure = () => null;
  /** @type {ReturnType<typeof createInterior>} */
  let interior;
  const control = createCameraControl({
    minZoom: layout === "phone" ? 0.5 : 1,   // the phone's one extra level, 1/2, so that the fit shows the whole building (maintainer, 2026-12-21)
    now: clock.now,
    reduced: clock.reduced,
    apply: (t) => {
      interior.cam.style.setProperty("--wb-cam-x", `${t.ox}px`);
      interior.cam.style.setProperty("--wb-cam-y", `${t.oy}px`);
      interior.cam.style.setProperty("--wb-cam-s", String(t.scale));
    },
    rezoom: () => interior.redraw(),
    marked: () => interior.redraw(),
    frames: () => interior.glide(),
    remeasure: () => control.measure(measure()),
    figures: () => /** @type {any} */ (interior.stage.actors),
    footOf: (f) => interior.footOf(/** @type {any} */ (f)),
    selected: () => interior.selected(),
  });
  interior = createInterior({
    layout, paint, handlers, clock,
    hooks: {
      camera: {
        level: () => control.level(),
        following: () => control.following(),
        focusAgent: (id, how) => control.focusAgent(id, how),
        focusRoom: (rect) => control.focusRoom(rect),
        unfollow: () => control.unfollow(),
        sync: ({ fresh, replanned, building, given, scale }) => {
          if (fresh) {
            control.measure(measure());
            control.start(building, given, scale);
          } else if (replanned) control.replan(building);
        },
      },
      frames: { tick: (actors, now) => control.tick(/** @type {any} */ (actors), now) },
      figures: { opened: (id) => control.guard(id) },
    },
  });
  const { el } = interior;
  /** the focus is on the world (its figures and tabs, not the twin list) or nowhere */
  const panScope = (/** @type {any} */ target) => {
    if (!target || target.tagName === "BODY" || target.tagName === "HTML") return true;
    if (interior.inTwin(target)) return false;
    return target === el || el.contains(target);
  };
  const detachInput = attachInput(el, control.input, {
    // the twin list is the keyboard route and scrolls by itself: no drag, wheel or double-click of the camera starts in it (review minor 11)
    ignore: (target) => interior.inTwin(target),
    // a figure by the element it holds; else the room under the point (index.ts:183-199)
    pick: (e, at) => interior.pick(e.target, control.camera.screenToWorld(at.x, at.y)),
    click: () => {},                                   // the figures and the tabs click by themselves
    doubleClick: (hit) => {                            // index.ts:226-232
      if (hit && hit.type === "agent") { control.focusAgent(hit.id, { follow: true }); interior.relayout(); onFollow(hit.id); }
      else if (hit && hit.type === "room") { const frame = interior.roomFrame(hit.id); if (frame) control.focusRoom(frame); }
    },
    hover: () => {},
    interact: () => control.interact(),
    // the wheel lets the follow go and lands no move (CITY-LOOK Z8); without it a wheel on a building's own world would have nothing to call
    release: () => control.release(),
    overview: () => control.fit(),
    zoomStep: (steps, sx, sy) => control.zoomStep(steps, sx, sy),
  }, { now: clock.now });

  const made = {
    el,
    set: (/** @type {BuildingWorld} */ world) => interior.set(world),
    /** `stage` is the scene's actors and counts, for a test that watches a figure walk */
    stage: interior.stage,
    wake: () => interior.wake(),
    /** force a table tennis match or a talk among idle figures (a test, a trial by hand) @param {"pingpong" | "talk"} kind @param {string[]} ids */
    forceIdle: (kind, ids) => interior.forceIdle(kind, ids),
    dispose: () => { detachInput(); interior.dispose(); },
    /** the light now: the hour, the mode, the ambient, each room's level and whether the light is changing (a test reads it) */
    light: () => interior.light(),
    /** how many times the light map was painted and how many panes were built since the view was made (a test: a steady world repaints no light) */
    lightStats: () => interior.lightStats(),
    /** the page's clock ticked: when the wall's minute changed, the hour is read again (the page has one clock, the watcher's: no timer of its own) */
    pulse: () => interior.pulse(),
    /** the frame's measure (WP-7); measured at once and again by `reframe` */
    setMeasure: (/** @type {typeof measure} */ fn) => { measure = fn; control.measure(measure()); },
    /** measure again: a resize, a panel, the phone's sheet, the end of a page draw */
    reframe: () => control.measure(measure()),
    /** no world for this route (the phone before the projects answer, an unknown project): the layer empties and stays attached (review B1) */
    clear: () => interior.clear(),
    /** the agent whose drawer is open (ensureVisibleSoon reads it) @param {string | null} id */
    select: (id) => interior.select(id),
    zoomBy: (/** @type {number} */ steps) => control.zoomStep(steps),
    fit: () => control.fit(),
    follow: (/** @type {string} */ id) => control.focusAgent(id, { follow: true }),
    unfollow: () => control.unfollow(),
    following: () => control.following(),
    /** move to a room by its area key or its name (decision 10); false when there is none @param {string} keyOrName */
    showRoom: (keyOrName) => interior.showRoom(keyOrName),
    /** move the camera to an agent's figure without following it (the tour); false when the figure is not drawn @param {string} id */
    showAgent: (id) => interior.showAgent(id),
    /** a key press for the camera (the page's keydown listener, through the mount) @param {any} e @param {unknown} target */
    key: (e, target) => {
      const a = keyAction(e, target);
      if (!a) return null;
      // the arrows and W, A, S, D are the camera's only with the focus on the world or nowhere (the body): never on a link or button of the drawer, a panel, the list or the twin list (WP-7 review)
      if ("pan" in a && !panScope(target)) return null;
      if ("pan" in a) { control.interact(); control.input.panBy(a.pan[0], a.pan[1]); }
      else if ("zoom" in a) control.zoomStep(a.zoom);
      else control.fit();
      if (typeof e.preventDefault === "function") e.preventDefault();
      return a;
    },
    control,
  };
  live.set(el, made);
  return made;
}

/**
 * The building as a Backdrop: each call draws a new building in the layout asked for. Every screen's frame takes it; this screen redraws it through
 * its own `set` (`model.world`).
 * @param {{ world: BuildingWorld, paint: FloorPainter, handlers?: WorldHandlers }} options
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
 * The building's states on a computer (flows.md SCREEN-3 "States", after the city's `CityState`): `ready`, the default; `loading`, no world until the read
 * answers; `empty`, no area agent (the caller's world holds the corridor, the Reception, the Archive, the control room and the break room alone, with its
 * markers) and the sentence; `not-accepted`, the world last read dimmed (the terminal toast, in the toasts, holds the accept command and Copy); `unreachable`, the
 * world last read (the terminal toast holds Try again); `no-canvas`, the line and the twin list in full; `unknown-project`, the band and the camera controls alone.
 * @typedef {"ready" | "loading" | "empty" | "not-accepted" | "unreachable" | "no-canvas" | "unknown-project"} BuildingState
 */

/**
 * The sentences of the states (world-layout EDGE-22, REQ-14 and EDGE-14: the first two are the terminal toast's, `NOTICE_WORDS`) and the empty state's
 * (WORLD_WORDS, the boards' words).
 */
export const BUILDING_WORDS = Object.freeze({
  unreachable: NOTICE_WORDS.unreachable,
  notAccepted: NOTICE_WORDS.notAccepted,
  unknownProject: NO_PROJECT,
  noAreaAgent: WORLD_WORDS.noAreaAgent,
});

/**
 * The screen's model: the frame's parts as the blocks take them, the building (redrawn when the backdrop is this module's), the top bar's popover
 * drawn open (the list of projects, the spend popover) or none and the building's state (none is `ready`).
 * @typedef {Parameters<ReturnType<typeof import("../blocks/topbar.js").createTopBar>["set"]>[0]} TopModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/left-list.js").createLeftList>["set"]>[0]} ListModel
 * @typedef {import("../blocks/follow-bar-model.js").FollowModel} FollowModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/agent-rail.js").createAgentRail>["set"]>[0]} RailModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/toasts.js").createToasts>["set"]>[0]} ToastsModel
 * @typedef {import("../blocks/feed.js").PanelModel} PanelModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/phone-shell.js").createPhoneShell>["set"]>[0]} PhoneModel
 * @typedef {{ top: TopModel, list: ListModel, follow: FollowModel, rail: RailModel, toasts: ToastsModel, controls: { canEdit: boolean }, panel: PanelModel,
 *   phone: PhoneModel, world?: BuildingWorld, open?: "projects" | "spend" | null, state?: BuildingState, place?: "city" | "building",
 *   invite?: { text: string, link?: { label: string, href: string, onOpen?: () => void } } | false | null,
 *   city?: { projects: { id: string, name: string, agents?: number, waiting?: boolean }[], startCommand?: string } }} BuildingModel
 * The world base (CITY-WORLD 7.5) gives `place`: `"city"` away from a project (the follow bar and the rail are away, the list's back control is off, and the states are the
 * city's: `empty` is no project at all, with the service's start line, `no-canvas` the twin list of the projects, in `city`), `"building"` at one. With a place the world is
 * drawn by the caller (no `world`), the dim of a project not accepted is the caller's, and an unknown project's band stands over the world, which stays.
 */

/**
 * The screen's handlers: the frame's (each block's, the toasts' among them: the terminal toast's Try again, Copy and close), and what the twin list drawn in
 * full opens (the canvas not available: a room's board, an agent's drawer).
 * @typedef {FrameHandlers & { world?: WorldHandlers, onOpen?: (id: string) => void, copy?: import("../blocks/copy.js").Copier, later?: import("../blocks/copy.js").Later }} BuildingHandlers
 * `onOpen` opens a project's building (the city's twin list), `copy` and `later` are the clipboard and timer of the empty state's Copy field (the tests replace them).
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
 * @param {{ layout: Layout, backdrop: Backdrop, handlers?: BuildingHandlers, agentLook?: LookOf }} options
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

  // what each part was last drawn from: a set draws again only the parts whose model changed, so a change of the chrome (a preference, the spend, the
  // list) neither closes an open popover nor rebuilds the world's tabs and figures under the focus
  /** @type {Record<string, string>} */
  const drawn = {};
  /** @param {string} part @param {unknown} value @returns {boolean} */
  const fresh = (part, value) => {
    const key = JSON.stringify(value === undefined ? null : value);
    if (drawn[part] === key) return false;
    drawn[part] = key;
    return true;
  };

  /** @param {BuildingModel} model */
  function redraw(model) {
    if (!model.world || !fresh("world", model.world)) return;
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
      if (fresh("phone", model.phone)) frame.setPhone(model.phone);
      if (frame.follow && fresh("follow", model.follow)) frame.follow.set(model.follow);
      if (fresh("list", model.list)) { list = { ...model.list, open: true }; drawList(); }
      if (frame.rail && fresh("rail", model.rail)) frame.rail.set(model.rail);
      if (frame.toasts && fresh("toasts", model.toasts)) frame.toasts.set(model.toasts);
      if (frame.panel && fresh("panel", model.panel)) frame.panel.set(model.panel);
      redraw(model);
    };
    return { el, set, frame };
  }

  const frame = createDesktopFrame({ backdrop: keep, handlers: frameHandlers, agentLook });
  listBlock = frame.list;
  const el = frame.el;
  el.classList.add("wb-scr-03-screen");
  const states = drawStates(frame, handlers);
  /** @param {BuildingModel} model */
  const set = (model) => {
    const top = frame.top;
    if (top) {
      if (fresh("top", model.top)) top.set(model.top);
      // a popover is closed or opened only by a model that names one (`open`, a board's view): the live page's model names none, so a set never
      // closes the popover the person opened
      if (model.open !== undefined && fresh("open", model.open)) {
        top.closePopovers();
        const button = model.open ? opener(top.el, model.open) : null;
        if (button && button.getAttribute("aria-expanded") !== "true") button.click();
      }
    }
    if (frame.follow && fresh("follow", model.follow)) {
      frame.follow.set(model.follow);
      frame.el.classList.toggle("has-follow", Boolean(model.follow.request));   // no tracked request: the follow bar is hidden and the list and rail move up
    }
    if (fresh("list", [model.list, model.place || null])) { list = { ...model.list, ...(model.place ? { back: model.place === "building" } : {}) }; drawList(); }
    if (frame.rail && fresh("rail", model.rail)) frame.rail.set(model.rail);
    if (frame.toasts && fresh("toasts", model.toasts)) frame.toasts.set(model.toasts);
    if (frame.controls && fresh("controls", model.controls)) frame.controls.set(model.controls);
    if (frame.panel && fresh("panel", model.panel)) { frame.panel.set(model.panel); frame.setPanel(model.panel.view); }
    redraw(model);
    states.set(model);
  };
  return { el, set, frame };
}

/**
 * The building's states on the computer frame: the unknown project's band in the follow bar's place, the state's place right of the list (the empty state's
 * sentence, the canvas line with the twin list in full), and the screen's classes, all in this screen's namespace: `wb-scr-03-dim` dims the world,
 * `wb-scr-03-banded` moves the list and the rail under the band, and `wb-scr-03-away` takes a part of the frame away (the world, the follow bar, the list, the
 * rail, the toasts, the bottom panel). The not-accepted and unreachable notices are not drawn here: they are the toasts block's terminal toast.
 * @param {ReturnType<typeof createDesktopFrame>} frame
 * @param {BuildingHandlers} handlers
 */
function drawStates(frame, handlers) {
  const el = frame.el;
  const { onRoom = none, onAgent = none } = handlers.world || {};
  const onOpen = handlers.onOpen || none;
  const band = h("div", { class: "wb-scr-03-band", hidden: true });
  const place = h("div", { class: "wb-scr-03-state", hidden: true });
  el.insertBefore(band, frame.overlay);
  el.insertBefore(place, frame.overlay);
  const fullTwin = createWorldTwin({
    clipped: false,
    onOpen: (entry) => {
      if (entry.kind === "figure") onAgent(entry.id);
      else if (entry.kind === "room") onRoom(entry.id);
    },
  });
  // the city's own: the projects' twin list drawn in full (the canvas not available) and the card of no project
  const cityTwin = createWorldTwin({ clipped: false, onOpen: (entry) => onOpen(entry.id) });
  /** @type {{ command: string, el: HTMLElement } | null} */
  let card = null;
  const clip = { ...(handlers.copy ? { copy: handlers.copy } : {}), ...(handlers.later ? { later: handlers.later } : {}) };
  const byClass = (/** @type {string} */ name) => /** @type {HTMLElement | null} */ (el.querySelector(`.${name}`));
  const parts = {
    world: frame.world, follow: byClass("wb-scr-follow"),
    project: [byClass("wb-scr-list"), frame.rail ? frame.rail.el : null, frame.toasts ? frame.toasts.el : null, byClass("wb-scr-panel")],
  };
  let bandOn = false;
  /** @type {string | null} */
  let placed = null;
  /** @type {HTMLElement | null} */
  let fallback = null;

  /** @param {HTMLElement | null} part @param {boolean} away */
  const away = (part, away) => { if (part) part.classList.toggle("wb-scr-03-away", away); };

  /** @param {BuildingState} state */
  function drawBand(state) {
    const now = state === "unknown-project";
    if (now === bandOn) return;
    bandOn = now;
    if (now) band.replaceChildren(note("error", BUILDING_WORDS.unknownProject)); else band.replaceChildren();
    band.hidden = !now;
  }

  /** @param {BuildingModel} model */
  function drawPlace(model) {
    const state = model.state || "ready";
    const city = model.place === "city";
    const world = model.world;
    // with a place the canvas refused is the whole world's (7.5): the twin lists every project, whichever place the route is at
    const listed = city || Boolean(model.place);
    // at a building the page promises every agent: the focused building's rooms and agents first, then the other projects under their own heading
    const withBuilding = listed && !city && Boolean(world);
    if (state === "no-canvas") {
      if (listed) cityTwin.set({ title: withBuilding ? WORLD_WORDS.otherProjects : WORLD_WORDS.projects, entries: ((model.city && model.city.projects) || []).map(({ id, name, agents, waiting }) => ({ kind: "project", id, name, agents, waiting })) });
      if (withBuilding) fullTwin.set({ title: world ? world.project : "", entries: world ? twinEntries(world) : [] });
      else if (!listed) fullTwin.set({ title: world ? world.project : "", entries: world ? twinEntries(world) : [] });
    }
    const command = city && state === "empty" ? (model.city && model.city.startCommand) || "" : "";
    // the building's next step (`invite`), in the same place; the empty state has its sentence with or without one
    const invite = !city && model.invite !== false && (state === "ready" || state === "empty") ? model.invite || (state === "empty" ? { text: BUILDING_WORDS.noAreaAgent } : null) : null;
    const sign = `${withBuilding ? "both" : listed ? "city" : "building"}|${state}|${command}|${invite ? `${invite.text}|${model.invite && model.invite.link ? model.invite.link.href : ""}` : ""}`;
    if (sign === placed) return;
    placed = sign;
    if (state === "empty" && city) {
      if (!card || card.command !== command) card = { command, el: noProjectCard({ command, ...clip }) };
      place.replaceChildren(card.el);
    } else if (invite) {
      place.replaceChildren(inviteCard(invite));
    } else if (state === "no-canvas") {
      if (withBuilding) {
        // made again each time: the city's twin moves between this and the city's fallback
        const both = canvasFallback("office", fullTwin.el);
        both.append(cityTwin.el);
        place.replaceChildren(both);
      } else if (listed) {
        place.replaceChildren(canvasFallback("city", cityTwin.el));
      } else {
        if (!fallback) fallback = canvasFallback("office", fullTwin.el);
        place.replaceChildren(fallback);
      }
    } else {
      place.replaceChildren();
    }
    place.hidden = state !== "empty" && state !== "no-canvas" && !invite;
  }

  /** @param {BuildingModel} model */
  function set(model) {
    const state = model.state || "ready";
    const banded = state === "unknown-project";
    const city = model.place === "city";
    el.setAttribute("data-state", state);
    // with a place the world is drawn by the caller (its project's dim is the caller's, and an unknown project's band stands over the world, which stays)
    el.classList.toggle("wb-scr-03-dim", state === "not-accepted" && !model.place);
    el.classList.toggle("wb-scr-03-banded", banded);
    away(parts.world, state === "no-canvas" || (!model.place && (state === "loading" || banded)));
    away(parts.follow, banded || city);
    away(frame.rail ? frame.rail.el : null, banded || city);
    for (const part of [parts.project[0], parts.project[2], parts.project[3]]) away(part, banded);
    drawBand(state);
    drawPlace(model);
  }

  return { set };
}
