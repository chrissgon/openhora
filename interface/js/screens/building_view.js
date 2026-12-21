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
// world last read dimmed, the band with the accept command and Copy, no accept control), the service unreachable (the band with Try again over the world
// last read), the canvas not available (the line and the twin list in full) and an unknown project (the band and the camera controls alone). A band stands
// in the follow bar's place. On a phone the states are the phone layout's (SCREEN-26), so this screen's phone frame draws the model as ready.

import { h } from "../dom.js";
import { artCanvas, rescaleArt } from "../blocks/pixel-art.js";
import { createFigure } from "../blocks/world-figure.js";
import { createOwl } from "../blocks/world-owl.js";
import { createWorldLight } from "../blocks/world-light.js";
import { createStage } from "../office/stage.js";
import { createCameraControl } from "../office/camera-control.js";
import { attachInput, keyAction } from "../blocks/world-input.js";
import { createMover } from "../office/walk.js";
import { createIdle } from "../office/idle.js";
import { layoutHeads } from "../office/overlay.js";
import { createOwlTrips } from "../office/owl-trips.js";
import { createLighting, lightSceneOf, rgbCss } from "../office/lighting.js";
import { createHandovers } from "../office/handovers.js";
import { roomTab } from "../blocks/world-labels.js";
import { WORLD_WORDS, boardHint, brackets, emptyCard, marker, missingArt, placeAt, FIGURE_FOOT, zOf } from "../blocks/world-marks.js";
import { createWorldTwin } from "../blocks/world-twin.js";
import { canvasFallback } from "../blocks/world-states.js";
import { createCopyField } from "../blocks/copy.js";
import { note } from "../blocks/dialog.js";
import { UNREACHABLE } from "./city_view.js";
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
 * @typedef {import("../blocks/copy.js").Copier} Copier
 * @typedef {import("../blocks/copy.js").Later} Later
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
 *   cells?: import("../office/building/cells.js").Cells, idle?: Point[], idleSpots?: import("../office/idle-spots.js").IdleSpot[], seed?: string,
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

/** Where the twin list stands in the world while it holds the focus, for each layout (right of the left list on a computer, under the bars on a phone). */
const TWIN_AT = { desk: { x: 380, y: 140 }, phone: { x: 16, y: 260 } };

const none = () => {};

/**
 * The twin list's entries of a building, in the default layout's order: each room, then its figures.
 * @param {BuildingWorld} world
 * @returns {TwinEntry[]}
 */
export function twinEntries(world) {
  /** @type {TwinEntry[]} */
  const entries = [];
  if (world.notDrawn && world.notDrawn > 0) {
    entries.push({ kind: "building", id: "building", name: world.project, agents: world.figures.filter((f) => f.drawn && f.kind !== "owl").length, notDrawn: world.notDrawn });
  }
  for (const room of world.rooms) {
    entries.push({ kind: "room", id: room.id, name: room.name, agents: room.agents, waiting: Boolean(room.waiting) });
    for (const figure of world.figures.filter((f) => f.room === room.name)) {
      entries.push({ kind: "figure", id: figure.id, name: figure.name, state: figure.state, room: figure.room, decisions: figure.decisions || 0, look: figure.look || null });
    }
  }
  return entries;
}

/**
 * The clock the building's scene runs on: the browser's animation frame and its cancel, the time in ms, whether motion is reduced (read each time it is
 * asked), whether the page is hidden, the hour of the viewer's own clock (0 to 23: only the greeting of a talk reads it) and the instant in ms since the epoch (`wall`: the
 * day and night reads it; a fake clock has none, so a test never depends on the wall clock). The default is the browser's own; a test gives a fake one.
 * @typedef {{ raf: (fn: (t: number) => void) => number, caf: (h: number) => void, now: () => number, reduced: () => boolean, hidden?: () => boolean, hour?: () => number | null,
 *   wall?: () => number }} Clock
 */

/** @returns {Clock} the browser's own clock; with no animation frame (the tests' fake document) the figures stand on their first frame */
function browserClock() {
  const g = /** @type {any} */ (globalThis);
  const frames = typeof g.requestAnimationFrame === "function" && typeof g.cancelAnimationFrame === "function";
  return {
    raf: frames ? (fn) => g.requestAnimationFrame(fn) : () => 0,
    caf: frames ? (handle) => g.cancelAnimationFrame(handle) : () => {},
    now: () => (g.performance ? g.performance.now() : 0),
    reduced: () => Boolean(g.matchMedia && g.matchMedia("(prefers-reduced-motion: reduce)").matches),
    hidden: () => false,
    hour: () => new Date().getHours(),
    wall: () => Date.now(),
  };
}

/** @type {WeakMap<HTMLElement, { set: (world: BuildingWorld) => void }>} */
const live = new WeakMap();

/**
 * The building in one layout: `{ el, set(world) }`. `el` fills the world; `set` draws a building model into it.
 * @param {{ layout: Layout, paint: FloorPainter, handlers?: WorldHandlers, clock?: Clock }} options
 */
export function createBuildingWorld({ layout, paint, handlers = {}, clock = browserClock() }) {
  const { onRoom = none, onAgent = none, onFollow = none, onCard = none } = handlers;
  // tabindex -1: the owl's wing may hold the focus when it goes, and the focus then comes here (the twin list is the keyboard route to the Reception)
  const el = h("div", { class: `wb-scr-03-world is-${layout}`, "data-layout": layout, tabindex: "-1" });
  // what the pointer is over and what the twin list's focus names (the brackets; a room's tab also takes the sunken fill): CSS-cheap, no redraw
  /** @type {{ agent: string | null, room: string | null }} */
  const pointed = { agent: null, room: null };
  /** @type {{ agent: string | null, room: string | null }} */
  const focused = { agent: null, room: null };
  const twin = createWorldTwin({
    onOpen: (entry) => {
      if (entry.kind === "figure") onAgent(entry.id);
      else if (entry.kind === "room") onRoom(entry.id);
    },
    onFocusEntry: (entry) => {
      // the keyboard's focus only (a click's focus is not a mark): the entry's :focus-visible says so
      const visible = Boolean(entry) && /** @type {any} */ (document.activeElement) && typeof /** @type {any} */ (document.activeElement).matches === "function"
        ? Boolean(/** @type {any} */ (document.activeElement).matches(":focus-visible")) : Boolean(entry);
      focused.agent = entry && entry.kind === "figure" && visible ? entry.id : null;
      focused.room = entry && entry.kind === "room" && visible ? entry.id : null;
      showMarks();
    },
  });
  const twinBox = placeAt(h("div", { class: "wb-scr-03-twin" }, twin.el), TWIN_AT[layout].x, TWIN_AT[layout].y);
  // the camera's layer (WP-7): the art and every piece placed over it move together; the twin list stays outside it
  const cam = h("div", { class: "wb-scr-03-cam" });
  el.replaceChildren(cam, twinBox);

  /** the focus is on the world (its figures and tabs, not the twin list) or nowhere */
  const panScope = (/** @type {any} */ target) => {
    if (!target || target.tagName === "BODY" || target.tagName === "HTML") return true;
    if (twinBox.contains(target)) return false;
    return target === el || el.contains(target);
  };
  /** each figure's `mark`, by its agent's id @type {Map<string, (on: boolean) => void>} */
  const marks = new Map();
  /** the brackets round the room under the pointer or named by the twin list's focus: one element, put over the room and taken off when none is marked @type {HTMLElement | null} */
  let roomRing = null;
  /** the tabs of the last draw, by room id @type {Map<string, HTMLElement>} */
  let tabsById = new Map();
  /** a mouse over a figure marks it; a touch never does (the pointer's own type, so a tap leaves no mark) @param {HTMLElement} node @param {string} id */
  function pointable(node, id) {
    node.addEventListener("pointerenter", (/** @type {any} */ e) => { if (e && e.pointerType === "mouse") { pointed.agent = id; showMarks(); } });
    node.addEventListener("pointerleave", () => { if (pointed.agent === id) { pointed.agent = null; showMarks(); } });
  }
  /** Put the marks where the state says: the brackets on a figure and a room, the sunken fill on its tab. Nothing is drawn again. */
  function showMarks() {
    for (const [id, mark] of marks) mark(id === pointed.agent || id === focused.agent);
    stage.relayout();
    const roomId = pointed.room || focused.room;
    const room = roomId && lastWorld ? lastWorld.rooms.find((r) => r.id === roomId && r.opens !== false && r.at && r.size) : null;
    for (const [id, tab] of tabsById) tab.classList.toggle("is-hover", Boolean(room) && id === pointed.room && tab.classList.contains("is-opens"));
    if (!room || !room.at || !room.size) {
      if (roomRing) roomRing.remove();
      return;
    }
    const z = viewZoom || 1;
    const ring = roomRing || (roomRing = h("div", { class: "wb-scr-03-roommark", "aria-hidden": "true" }, brackets()));
    placeAt(ring, room.at.x * z, room.at.y * z);
    ring.style.setProperty("--wb-w", `${room.size.w * z}px`);
    ring.style.setProperty("--wb-h", `${room.size.h * z}px`);
    if (ring.parentNode !== cam) cam.append(ring);
  }
  /** @type {() => import("../office/camera-control.js").Measure | null} the frame's measure; none until a mount gives one */
  let measure = () => null;
  /** @type {string | null} the agent whose drawer is open (the mount says) */
  let selected = null;
  let pendingMoveIn = false;
  const control = createCameraControl({
    minZoom: layout === "phone" ? 0.5 : 1,   // the phone's one extra level, 1/2, so that the fit shows the whole building (maintainer, 2026-12-21)
    now: clock.now,
    reduced: clock.reduced,
    apply: (t) => {
      cam.style.setProperty("--wb-cam-x", `${t.ox}px`);
      cam.style.setProperty("--wb-cam-y", `${t.oy}px`);
      cam.style.setProperty("--wb-cam-s", String(t.scale));
    },
    rezoom: () => { if (lastWorld) draw(); },
    marked: () => { if (lastWorld) draw(); },
    frames: () => stage.glide(),
    remeasure: () => control.measure(measure()),
    figures: () => /** @type {any} */ (stage.actors),
    footOf: (f) => { const a = anchorOf(/** @type {any} */ (f)); return { x: f.at.x + a.x, y: f.at.y + a.y }; },
    selected: () => selected,
  });
  const measureNow = () => measure();
  /** the agent whose drawer just opened, whose figure is not drawn yet: the follow starts when it is (none drawn: no follow, nothing thrown) @type {string | null} */
  let followDue = null;
  function followSelected() {
    if (!followDue || !stage.actors.has(followDue)) return;
    const id = followDue;
    followDue = null;
    control.focusAgent(id, { follow: true });
    stage.relayout();                                           // the followed figure's priority is 100 from now on
  }
  /** @type {Map<string, Pixels>} */
  const painted = new Map();
  /** the key painted before the current one: the two pictures kept (a dress changes at midnight, a plan with the agents) */
  let lastKey = "";
  let currentKey = "";
  /** the pieces of the floor laid over the art, kept for the key (`currentKey`) they were made for @type {{ el: HTMLElement, x: number, y: number }[]} */
  let occluded = [];
  let occludedKey = "";
  // the figures walk on the plan's cells (WP-3); the idle life is made again when the project changes
  // an agent's foot point is its picture's anchor; the owl's feet are row 24 of its box
  const anchorOf = (/** @type {import("../office/stage.js").Actor} */ actor) => (actor.kind === "owl" ? { x: 13, y: 24 } : { x: 12, y: 34 });
  const walk = createMover({ reduced: clock.reduced, anchorOf });
  let trips = createOwlTrips();
  let handovers = createHandovers({ anchorOf });
  // the light of the day and night cycle (WP-9): the sky in each window's glass, the light map over the picture and the ground's tint
  const layer = createWorldLight();
  const wallNow = () => (clock.wall ? clock.wall() : null);
  /** the wall's minute the hour was last read at (the page's clock calls `pulse`, which reads the hour again when it changed) @type {number | null} */
  let lastMinute = null;
  /** each window's glass of the plan drawn, in building pixels @type {import("../office/building/paint.js").Glass[]} */
  let glass = [];
  /** the key the light's scene was made for: `clear` empties it, so the same world set again brings the light back */
  let sceneKey = "";
  const lights = createLighting({
    raf: clock.raf, caf: clock.caf, now: clock.now, reduced: clock.reduced, ...(clock.hidden ? { hidden: clock.hidden } : {}),
    footOf: (a) => { const o = anchorOf(a); return { x: a.at.x + o.x, y: a.at.y + o.y }; },
    changed: (what) => repaint(what),
  });
  /**
   * What the light changed: the map (and the ground's tint) and the panes of sky. Nothing while no world is drawn (a clear, or the first `set` before its world is kept).
   * @param {{ map?: boolean, sky?: boolean }} what
   */
  function repaint(what) {
    if (!lastWorld) return;
    if (what.map) {
      const m = lights.map();
      layer.paintMap(m, lights.key());
      el.style.setProperty("--wb-light-outside", m.neutral ? "transparent" : rgbCss(m.fill));
    }
    if (what.sky) layer.setPanes({ glass, hour: lights.state().hour, dress: lastWorld.dress, origin: lastWorld.origin || { x: 0, y: 0 } });
  }
  /** the world last drawn: the wing reads its owl's oldest card from it @type {BuildingWorld | null} */
  let lastWorld = null;
  let lastPlanKey = "";
  /** @param {string} id */
  const wing = (id) => {
    const owl = lastWorld && lastWorld.figures.find((f) => f.id === id);
    if (owl && typeof owl.oldestCard === "number") onCard(owl.oldestCard);
    else onAgent(id);
  };
  let idle = createIdle({ spots: [], origin: { x: 0, y: 0 }, hour: clock.hour || (() => null) });
  let gridKey = "";
  let spotsKey = "";
  let seed = "";
  const stage = createStage({
    ...clock,
    // a view is made and set before its frame is attached to the page: until then its stage waits for it, it does not sleep
    attaching: () => /** @type {any} */ (el).isConnected === false,
    alive: () => {
      // the element is connected, no part of the frame that holds it is away, and every figure is still inside it (a loop never paints what nobody sees)
      if (/** @type {any} */ (el).isConnected === false || el.closest(".wb-scr-03-away")) return false;
      for (const actor of stage.actors.values()) if (!el.contains(actor.figure.el)) return false;
      return true;
    },
    makeFigure: (cast) => {
      if (cast.kind === "owl") {
        const owl = createOwl({ onOpen: () => { control.guard(cast.id); onAgent(cast.id); }, onWing: () => wing(cast.id), onFocusLost: () => el.focus() });
        pointable(owl.el, cast.id);
        marks.set(cast.id, owl.mark);
        return { el: owl.el, set: owl.set, setFrame: owl.setFrame };
      }
      const made = createFigure({ onOpen: () => { control.guard(cast.id); onAgent(cast.id); }, onFollow: () => {} });
      made.el.setAttribute("data-agent", cast.id);
      pointable(made.el, cast.id);
      marks.set(cast.id, made.mark);
      return { el: made.el, set: (model) => made.set(/** @type {import("../blocks/world-figure.js").FigureModel} */ (model)), setFrame: made.setFrame, slots: made.slots, arrange: made.arrange };
    },
    // a figure is sorted with the pieces of the floor by its foot line (`depth`: where its seat sorts it, else where its feet are)
    place: (node, p, depth) => {
      placeAt(node, p.x, p.y);
      node.style.setProperty("--wb-z", String(zOf(depth !== null ? depth : p.y / (viewZoom || 1) + FIGURE_FOOT, true)));
    },
    mover: walk.mover,
    // all three run every frame, never short-circuited: the idle life's, the owl's trips and the agents' hand-overs
    tick: (actors, now) => {
      const a = idle.tick(actors, now, clock.reduced());
      const b = trips.tick(actors, now, clock.reduced());
      const c = handovers.tick(actors, now, clock.reduced());
      lights.see(actors);                                      // the lights change no target
      return a || b || c;
    },
    camera: (actors, now) => control.tick(/** @type {any} */ (actors), now),
    layout: (actors) => layoutHeadsOf(actors),
    view: { scale: 2, origin: { x: 0, y: 0 } },
  });
  /** the last layout of the heads: a bubble keeps its lift while its line is the same @type {Map<string, import("../office/overlay.js").HeadPlace>} */
  let lastLayout = new Map();
  /**
   * Place every figure's head (the name label, the bubble, the emote) so that none covers another: every figure's sizes and offsets are read first, then the
   * layout chooses, then each figure writes its classes (reads before writes, so a frame forces one layout of the page at most).
   * @param {Map<string, import("../office/stage.js").Actor>} actors
   */
  function layoutHeadsOf(actors) {
    const followedId = control.following();
    /** @type {import("../office/overlay.js").HeadItem[]} */
    const items = [];
    /** @type {import("../office/stage.js").Actor[]} */
    const heads = [];
    for (const actor of actors.values()) {
      const sl = actor.figure.slots ? actor.figure.slots() : null;
      if (!sl || !actor.figure.arrange) continue;
      const css = stage.cssOf(actor);
      const top = actor.id === selected || actor.id === followedId ? 100 : actor.id === pointed.agent || actor.id === focused.agent ? 95 : 0;
      const kind = sl.bubble ? sl.bubble.kind : null;
      const bubblePrio = top || (kind === "held" || kind === "handing" ? 90 : kind === "step" ? 70 : 50);
      items.push({ id: actor.id, cx: css.x + sl.cx, hairY: css.y + sl.hairY, footY: css.y + sl.footY, side: sl.side, emoteDx: sl.emoteDx,
        label: sl.label ? { w: sl.label.w, h: sl.label.h, prio: top || (sl.important ? 90 : 40) } : null,
        bubble: sl.bubble ? { w: sl.bubble.w, h: sl.bubble.h, prio: bubblePrio, at: kind === "say" ? idle.sayAt(actor.id) : 0, say: kind === "say", chipW: sl.bubble.chipW, chipH: sl.bubble.chipH } : null,
        emote: sl.emote });
      heads.push(actor);
    }
    const result = layoutHeads(items, lastLayout);
    for (const actor of heads) /** @type {NonNullable<typeof actor.figure.arrange>} */ (actor.figure.arrange)(result.get(actor.id));
    lastLayout = result;
  }
  /** the room a world point stands in (input.ts's pick, for a room: index.ts:197-198) @param {{ x: number, y: number }} w */
  const roomAt = (w) => {
    const room = lastWorld && lastWorld.rooms.find((r) => r.at && r.size && w.x >= r.at.x && w.x < r.at.x + r.size.w && w.y >= r.at.y && w.y < r.at.y + r.size.h);
    return room ? room : null;
  };
  /** @param {{ at?: Point | null, size?: { w: number, h: number } }} room */
  const rectOf = (room) => ({ x: /** @type {Point} */ (room.at).x, y: /** @type {Point} */ (room.at).y, w: /** @type {any} */ (room.size).w, h: /** @type {any} */ (room.size).h });
  const detachInput = attachInput(el, control.input, {
    // the twin list is the keyboard route and scrolls by itself: no drag, wheel or double-click of the camera starts in it (review minor 11)
    ignore: (target) => twinBox.contains(/** @type {any} */ (target)),
    // a figure by the element it holds; else the room under the point (index.ts:183-199)
    pick: (e, at) => {
      if (twinBox.contains(/** @type {any} */ (e.target))) return null;
      for (const a of stage.actors.values()) if (a.figure.el.contains(/** @type {any} */ (e.target))) return { type: "agent", id: a.id };
      const room = roomAt(control.camera.screenToWorld(at.x, at.y));
      return room ? { type: "room", id: room.id } : null;
    },
    click: () => {},                                   // the figures and the tabs click by themselves
    doubleClick: (hit) => {                            // index.ts:226-232
      if (hit && hit.type === "agent") { control.focusAgent(hit.id, { follow: true }); stage.relayout(); onFollow(hit.id); }
      else if (hit && hit.type === "room") { const room = lastWorld && lastWorld.rooms.find((r) => r.id === hit.id); if (room && room.at && room.size) control.focusRoom(rectOf(room)); }
    },
    hover: () => {},
    interact: () => control.interact(),
    overview: () => control.fit(),
    zoomStep: (steps, sx, sy) => control.zoomStep(steps, sx, sy),
  }, { now: clock.now });
  /** the art element, kept while its dress and plan stay the same (the dress-and-plan key) */
  let artKey = "";
  /** @type {HTMLElement | null} */
  let artEl = null;
  let viewZoom = 0;

  /** @param {BuildingWorld} world */
  function set(world) {
    // the layer is back if a clear or a caller took it out (review B1)
    if (!el.contains(cam)) el.replaceChildren(cam, twinBox);
    if (world.cells && world.origin && world.plan && world.plan.key !== gridKey) {
      gridKey = world.plan.key;
      walk.setGrid(world.cells, world.origin);
    }
    // the idle life's spots follow the plan and the dress (the date's decor stands where the dress puts it)
    const nextSpotsKey = `${world.plan ? world.plan.key : "none"}|${world.dress || "plain"}`;
    if (nextSpotsKey !== spotsKey) {
      spotsKey = nextSpotsKey;
      idle.setSpots(world.idleSpots || [], world.origin || { x: 0, y: 0 });
    }
    if (world.seed && world.seed !== seed) {
      // a new project's open tasks and messages are its state, not a change: no trip walks (decision 12), and the same agent ids of the last one are let go
      trips.clear(stage.actors);
      handovers.clear(stage.actors);
      idle.clear(stage.actors);
      trips = createOwlTrips();
      handovers = createHandovers({ anchorOf });
      seed = world.seed;
      idle = createIdle({ spots: world.idleSpots || [], origin: world.origin || { x: 0, y: 0 }, hour: clock.hour || (() => null) });
      spotsKey = `${world.plan ? world.plan.key : "none"}|${world.dress || "plain"}`;
    }
    const dressKey = world.dress || "plain";
    const planKey = world.plan ? world.plan.key : "none";
    const key = `${dressKey}|${planKey}`;
    if (!painted.has(key)) painted.set(key, paint(world.dress, world.plan));
    if (key !== currentKey) {
      lastKey = currentKey;
      currentKey = key;
      for (const k of [...painted.keys()]) if (k !== currentKey && k !== lastKey) painted.delete(k);
    }
    const buf = /** @type {Pixels} */ (painted.get(currentKey));
    const building = world.building || { x: 0, y: 0, w: buf.w, h: buf.h };
    // another project starts its camera over; the same project with another plan keeps the person's view (decision 5, review M5)
    const fresh = !lastWorld || world.seed !== lastWorld.seed || world.project !== lastWorld.project;
    const replanned = !fresh && planKey !== lastPlanKey;
    lastWorld = world;
    lastPlanKey = planKey;
    // the light: the glass of the plan, then the hour (so the first panes already have one), then the scene (the rooms' light)
    const sceneChanged = sceneKey !== currentKey;
    if (sceneChanged) glass = paint.glass && world.plan ? paint.glass(world.dress, world.plan) : [];
    lights.setClock(world.light || { mode: "auto", offset: null }, wallNow());
    lastMinute = wallNow() === null ? null : Math.floor(/** @type {number} */ (wallNow()) / 60000);
    if (sceneChanged) {
      sceneKey = currentKey;
      lights.setScene(lightSceneOf({ plan: world.plan || null, origin: world.origin || { x: 0, y: 0 }, size: buf }));
    }
    if (fresh) {
      const given = world.camera ? { zoom: world.scale, ox: world.camera[layout].x, oy: world.camera[layout].y } : null;
      control.measure(measureNow());
      control.start(building, given, world.scale);
      if (pendingMoveIn) { pendingMoveIn = false; control.moveIn(); }
    } else if (replanned) {
      control.replan(building);
    }
    draw();
    followSelected();
    trips.see(world.figures.find((f) => f.kind === "owl")?.deliveries);
    handovers.see(world.handovers);
    twin.set({ title: world.project, entries: twinEntries(world) });
    el.setAttribute("aria-label", `${world.project}, the building`);
  }

  /** Place the art and every piece at the camera's whole zoom into the layer (the pieces are in art pixels times the zoom). */
  function draw() {
    const world = /** @type {BuildingWorld} */ (lastWorld);
    const lv = control.level();
    const z = (Number.isInteger(lv) && lv >= 1) || (lv === 0.5 && layout === "phone") ? lv : viewZoom || world.scale;   // a fraction never reaches the art (WP-7 review B1)
    const at = (/** @type {Point} */ p) => ({ x: p.x * z, y: p.y * z });
    const dressKey = world.dress || "plain";
    if (!artEl || artKey !== currentKey) {
      artKey = currentKey;
      artEl = placeAt(h("div", { class: "wb-scr-03-art", "data-dress": dressKey }, artCanvas(/** @type {Pixels} */ (painted.get(currentKey)), z)), 0, 0);
    } else {
      rescaleArt(/** @type {HTMLCanvasElement} */ (/** @type {unknown} */ (artEl.children[0])), z);
    }
    if (viewZoom !== z) { viewZoom = z; stage.setView({ scale: z, origin: { x: 0, y: 0 } }); }
    const followed = control.following();

    const tabs = world.rooms.filter((room) => room.at).map((room) => {
      const opens = room.opens !== false;
      const point = at(/** @type {Point} */ (room.at));
      const tab = placeAt(roomTab({ name: room.name, agents: room.agents, waiting: Boolean(room.waiting), opens }), point.x, point.y);
      tab.setAttribute("data-room", room.id);
      tab.classList.add("wb-scr-03-tab");
      if (opens) {
        tab.addEventListener("pointerenter", (/** @type {any} */ e) => { if (e && e.pointerType === "mouse") { pointed.room = room.id; showMarks(); } });
        tab.addEventListener("pointerleave", () => { if (pointed.room === room.id) { pointed.room = null; showMarks(); } });
        tab.setAttribute("title", boardHint(room.name));
        // a double click frames the room and opens no board (as world-figure.js's figure)
        tab.addEventListener("click", (/** @type {MouseEvent} */ event) => { if (!(event && event.detail > 1)) onRoom(room.id); });
      }
      return tab;
    });

    // a figure is drawn by the renderer from its look, and the owl from its canvas art; one with neither stays in the twin list only. The stage keeps
    // each figure's element by its agent's id: a change updates it, it is not rebuilt
    /** @type {import("../office/stage.js").Cast[]} */
    const casts = world.figures.filter((figure) => figure.drawn && (figure.look || figure.kind === "owl")).map((figure) => {
      const drawn = /** @type {FigureFrame & { at: Point, wander?: boolean, depth?: number }} */ (figure.drawn);
      if (figure.kind === "owl") {
        return { id: figure.id, kind: /** @type {"owl"} */ ("owl"), pose: drawn.pose, at: drawn.at, ...(drawn.depth !== undefined ? { depth: drawn.depth } : {}),
          model: { frame: figure.decisions ? "raise" : "idle", scale: z, decisions: figure.decisions || 0, marked: figure.id === followed }, ...(figure.reach ? { reach: figure.reach } : {}) };
      }
      const look = /** @type {Appearance} */ (figure.look);
      return { id: figure.id, kind: /** @type {"agent"} */ ("agent"), pose: drawn.pose, at: drawn.at, wander: Boolean(drawn.wander), ...(drawn.depth !== undefined ? { depth: drawn.depth } : {}), ...(figure.roomId ? { room: figure.roomId } : {}),
        model: { name: figure.name, state: figure.state, look, step: figure.step || null, pose: drawn.pose, dir: drawn.dir,
          held: drawn.held, seated: drawn.seated, scale: z, setting: world.setting, costume: figure.costume ?? null, marked: figure.id === followed } };
    });
    const figures = stage.sync(casts);

    const notes = (world.notes || []).map((note) => {
      const point = at(note.at);
      // a gap is sized by an empty canvas inside its 1 px dashed border (the canvas's own width and height attributes: the script writes no size to a
      // style), so that the whole place is the missing art's size; the caption is laid over it
      const size = note.size;
      const inner = (/** @type {number} */ n) => Math.max(0, Math.round(n * z) - 2);
      const sizer = size ? h("canvas", { class: "wb-scr-03-sizer", width: inner(size.w), height: inner(size.h), "aria-hidden": "true" }) : null;
      const caption = size ? h("div", { class: "wb-scr-03-caption" }, missingArt(note.text)) : missingArt(note.text);
      const box = h("div", { class: size ? "wb-scr-03-gap" : "wb-scr-03-note" }, sizer, caption);
      return placeAt(box, point.x, point.y);
    });

    // the dashed markers where a part the building lacks would stand (the empty state's area rooms)
    const markers = (world.markers || []).map((p) => {
      const point = at(p);
      const dashed = marker();
      dashed.classList.add("wb-scr-03-marker");
      return placeAt(dashed, point.x, point.y);
    });

    // the pieces of the floor, each over the figures that stand higher than it and under the ones that stand lower (the art under all of them)
    const origin = world.origin || { x: 0, y: 0 };
    if (occludedKey !== currentKey) {
      occludedKey = currentKey;
      occluded = world.plan && paint.occluders ? paint.occluders(world.dress, world.plan).map((o) => {
        const el = h("div", { class: "wb-scr-03-occ", "aria-hidden": "true" }, artCanvas(o.buf, z));
        el.style.setProperty("--wb-z", String(zOf(origin.y + o.ay, false)));
        return { el, x: origin.x + o.x, y: origin.y + o.y };
      }) : [];
    }
    const pieces = occluded.map((o) => {
      rescaleArt(/** @type {HTMLCanvasElement} */ (o.el.children[0]), z);
      // placed at the art's own scale, not rounded: at the phone's half zoom an odd pixel stays on the art under it
      placeAt(o.el, 0, 0);
      o.el.style.setProperty("--wb-x", `${o.x * z}px`);
      o.el.style.setProperty("--wb-y", `${o.y * z}px`);
      return o.el;
    });
    layer.place(z);
    cam.replaceChildren(/** @type {HTMLElement} */ (artEl), ...pieces, ...tabs, ...figures, ...notes, ...markers, layer.sky, layer.map);
    // the new figures are in the page now and can be measured: their heads are placed once, before the frame is painted
    stage.relayout();
    // a redraw drops what the pointer was over (its nodes are new) and keeps what the twin list's focus names; a figure that left drops its mark
    tabsById = new Map(world.rooms.filter((room) => room.at).map((room, i) => [room.id, tabs[i]]));
    for (const id of [...marks.keys()]) if (!stage.actors.has(id)) marks.delete(id);
    pointed.room = null;
    showMarks();
  }

  /** `stage` is the scene's actors and counts, for a test that watches a figure walk */
  const made = {
    el, set, stage: { actors: stage.actors, stats: stage.stats }, wake: () => stage.wake(),
    /** force a table tennis match or a talk among idle figures (a test, a trial by hand) @param {"pingpong" | "talk"} kind @param {string[]} ids */
    forceIdle: (kind, ids) => idle.force(kind, ids, clock.now()),
    dispose: () => { detachInput(); stage.dispose(); lights.dispose(); },
    /** the light now: the hour, the mode, the ambient, each room's level and whether the light is changing (a test reads it) */
    light: () => lights.state(),
    /** how many times the light map was painted and how many panes were built since the view was made (a test: a steady world repaints no light) */
    lightStats: () => layer.stats(),
    /** the page's clock ticked: when the wall's minute changed, the hour is read again (the page has one clock, the watcher's: no timer of its own) */
    pulse: () => {
      const wall = wallNow();
      if (!lastWorld || wall === null) return;
      const minute = Math.floor(wall / 60000);
      if (minute === lastMinute) return;
      lastMinute = minute;
      lights.minute(wall);
    },
    /** the frame's measure (WP-7); measured at once and again by `reframe` */
    setMeasure: (/** @type {typeof measure} */ fn) => { measure = fn; control.measure(measureNow()); },
    /** measure again: a resize, a panel, the phone's sheet, the end of a page draw */
    reframe: () => control.measure(measureNow()),
    /** no world for this route (the phone before the projects answer, an unknown project): the layer empties and stays attached (review B1) */
    clear: () => { cam.replaceChildren(); layer.hide(); el.style.setProperty("--wb-light-outside", "transparent"); sceneKey = ""; roomRing = null; tabsById = new Map(); pointed.agent = pointed.room = focused.agent = focused.room = null; twin.set({ title: "", entries: [] }); lastWorld = null; lastPlanKey = ""; },
    /** the agent whose drawer is open (ensureVisibleSoon reads it) @param {string | null} id */
    select: (id) => {
      const prev = selected;
      selected = id;
      if (id === prev) return;                                  // a redraw or a poll names the same agent: nothing starts (world-layout REQ-8: once per opening)
      stage.relayout();                                         // the drawer's figure comes first in the layout
      if (id) { followDue = id; followSelected(); }
      else { followDue = null; control.unfollow(); stage.relayout(); }   // the drawer closed: the follow ends, the camera stays
    },
    zoomBy: (/** @type {number} */ steps) => control.zoomStep(steps),
    fit: () => control.fit(),
    follow: (/** @type {string} */ id) => control.focusAgent(id, { follow: true }),
    unfollow: () => control.unfollow(),
    following: () => control.following(),
    /** move to a room by its area key or its name (decision 10); false when there is none @param {string} keyOrName */
    showRoom: (keyOrName) => {
      const room = lastWorld && (lastWorld.rooms.find((r) => r.id === keyOrName) || lastWorld.rooms.find((r) => r.name === keyOrName));
      if (!room || !room.at || !room.size) return false;
      control.focusRoom(rectOf(room));
      return true;
    },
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
    /** the city's move-in at the next first draw, or now */
    moveIn: () => { if (lastWorld) control.moveIn(); else pendingMoveIn = true; },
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
 * markers) and the sentence; `not-accepted`, the world last read dimmed and the band with the accept command (`command`) and Copy; `unreachable`, the band
 * with Try again over the world last read; `no-canvas`, the line and the twin list in full; `unknown-project`, the band and the camera controls alone.
 * @typedef {"ready" | "loading" | "empty" | "not-accepted" | "unreachable" | "no-canvas" | "unknown-project"} BuildingState
 */

/**
 * The bands' sentences (world-layout EDGE-22, REQ-14 and EDGE-14) and the empty state's (WORLD_WORDS, the boards' words).
 */
export const BUILDING_WORDS = Object.freeze({
  unreachable: UNREACHABLE,
  notAccepted: "The project's configuration is not accepted yet. Accept it in the terminal.",
  unknownProject: "The service has no such project.",
  noAreaAgent: WORLD_WORDS.noAreaAgent,
});

/**
 * The screen's model: the frame's parts as the blocks take them, the building (redrawn when the backdrop is this module's), the top bar's popover
 * drawn open (the list of projects, the spend popover) or none, the building's state (none is `ready`) and the accept command of `not-accepted`.
 * @typedef {Parameters<ReturnType<typeof import("../blocks/topbar.js").createTopBar>["set"]>[0]} TopModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/left-list.js").createLeftList>["set"]>[0]} ListModel
 * @typedef {import("../blocks/follow-bar-model.js").FollowModel} FollowModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/agent-rail.js").createAgentRail>["set"]>[0]} RailModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/toasts.js").createToasts>["set"]>[0]} ToastsModel
 * @typedef {import("../blocks/feed.js").PanelModel} PanelModel
 * @typedef {Parameters<ReturnType<typeof import("../blocks/phone-shell.js").createPhoneShell>["set"]>[0]} PhoneModel
 * @typedef {{ top: TopModel, list: ListModel, follow: FollowModel, rail: RailModel, toasts: ToastsModel, controls: { canEdit: boolean }, panel: PanelModel,
 *   phone: PhoneModel, world?: BuildingWorld, open?: "projects" | "spend" | null, state?: BuildingState, command?: string }} BuildingModel
 */

/**
 * The screen's handlers: the frame's (each block's), trying the service again (the unreachable band), what the twin list drawn in full opens (the canvas
 * not available: a room's board, an agent's drawer), and the clipboard and timer of the not-accepted band's Copy (the tests replace them).
 * @typedef {FrameHandlers & { onRetry?: () => void, world?: WorldHandlers, copy?: Copier, later?: Later }} BuildingHandlers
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
    if (fresh("list", model.list)) { list = { ...model.list }; drawList(); }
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
 * The building's states on the computer frame: the band in the follow bar's place, the state's place right of the list (the empty state's sentence, the
 * canvas line with the twin list in full), and the screen's classes, all in this screen's namespace: `wb-scr-03-dim` dims the world, `wb-scr-03-banded`
 * moves the list and the rail under the band, and `wb-scr-03-away` takes a part of the frame away (the world, the follow bar, the list, the rail, the
 * toasts, the bottom panel). The band and the place are drawn again only when what they hold changes, so a redraw never takes the focus from Try again
 * or Copy.
 * @param {ReturnType<typeof createDesktopFrame>} frame
 * @param {BuildingHandlers} handlers
 */
function drawStates(frame, handlers) {
  const el = frame.el;
  const onRetry = handlers.onRetry || none;
  const { onRoom = none, onAgent = none } = handlers.world || {};
  const clip = { ...(handlers.copy ? { copy: handlers.copy } : {}), ...(handlers.later ? { later: handlers.later } : {}) };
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
  const byClass = (/** @type {string} */ name) => /** @type {HTMLElement | null} */ (el.querySelector(`.${name}`));
  const parts = {
    world: frame.world, follow: byClass("wb-scr-follow"),
    project: [byClass("wb-scr-list"), frame.rail ? frame.rail.el : null, frame.toasts ? frame.toasts.el : null, byClass("wb-scr-panel")],
  };
  /** @type {string | null} */
  let bandKey = null;
  /** @type {BuildingState | null} */
  let placed = null;
  /** @type {HTMLElement | null} */
  let fallback = null;

  /** @param {HTMLElement | null} part @param {boolean} away */
  const away = (part, away) => { if (part) part.classList.toggle("wb-scr-03-away", away); };

  /** @param {BuildingState} state @param {string} command */
  function drawBand(state, command) {
    const key = state === "not-accepted" ? `${state}|${command}` : state;
    if (key === bandKey) return;
    bandKey = key;
    if (state === "unreachable") {
      const retry = h("button", { type: "button", class: "pui-btn pui-outline pui-surface wb-scr-03-retry", text: "Try again" });
      retry.addEventListener("click", () => onRetry());
      band.replaceChildren(note("error", BUILDING_WORDS.unreachable), retry);
    } else if (state === "not-accepted") {
      const field = createCopyField({ command, name: "Copy: accept the configuration", ...clip });
      band.replaceChildren(note("error", BUILDING_WORDS.notAccepted), h("div", { class: "wb-scr-03-cmd" }, field.el));
    } else if (state === "unknown-project") {
      band.replaceChildren(note("error", BUILDING_WORDS.unknownProject));
    } else {
      band.replaceChildren();
    }
    band.hidden = band.children.length === 0;
  }

  /** @param {BuildingState} state @param {BuildingWorld | undefined} world */
  function drawPlace(state, world) {
    if (state === "no-canvas") fullTwin.set({ title: world ? world.project : "", entries: world ? twinEntries(world) : [] });
    if (state === placed) return;
    placed = state;
    if (state === "empty") {
      place.replaceChildren(h("div", { role: "status" }, emptyCard(BUILDING_WORDS.noAreaAgent, { width: 220 })));
    } else if (state === "no-canvas") {
      if (!fallback) fallback = canvasFallback("office", fullTwin.el);
      place.replaceChildren(fallback);
    } else {
      place.replaceChildren();
    }
    place.hidden = state !== "empty" && state !== "no-canvas";
  }

  /** @param {BuildingModel} model */
  function set(model) {
    const state = model.state || "ready";
    const banded = state === "not-accepted" || state === "unreachable" || state === "unknown-project";
    el.setAttribute("data-state", state);
    el.classList.toggle("wb-scr-03-dim", state === "not-accepted");
    el.classList.toggle("wb-scr-03-banded", banded);
    away(parts.world, state === "loading" || state === "no-canvas" || state === "unknown-project");
    away(parts.follow, banded);
    for (const part of parts.project) away(part, state === "unknown-project");
    drawBand(state, model.command || "");
    drawPlace(state, model.world);
  }

  return { set };
}
