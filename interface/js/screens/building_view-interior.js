// @ts-check
// The interior of a building: the picture of its rooms, the pieces of the floor laid over it, the rooms' tabs, the figures that walk and work in it, the idle life, the
// owl's trips and the hand-overs, the light of the day and night cycle, and the twin list that names every room and figure for the keyboard. It is the building view's
// world less the camera and the input: `createBuildingWorld` (the building view) wraps one of these with its camera and its pointer, and the city's world mounts one in each
// building's container. It draws what the caller's painter gives (the picture of the whole building for the wrapper, the interior alone for the world), at the
// whole zoom the camera names, in the building's own pixels (the origin the model gives is where the interior stands in that picture).
// What the camera does is the caller's: the interior asks it through three hooks (`hooks.camera`, the camera's reads and commands; `hooks.frames`, the camera's step in
// each frame of the stage; `hooks.figures`, what a figure's opening tells it) and holds none. With no hooks it draws at the model's scale and moves nothing.

import { decorIn, figureSpots } from "../office/idle-spots.js";
import { h } from "../dom.js";
import { syncChildren } from "../blocks/children.js";
import { artCanvas, rescaleArt } from "../blocks/pixel-art.js";
import { createFigure, createSizes } from "../blocks/world-figure.js";
import { createOwl } from "../blocks/world-owl.js";
import { createWorldLight } from "../blocks/world-light.js";
import { createStage } from "../office/stage.js";
import { createMover } from "../office/walk.js";
import { createIdle } from "../office/idle.js";
import { layoutHeads } from "../office/overlay.js";
import { createOwlTrips } from "../office/owl-trips.js";
import { createLighting, lightSceneOf, rgbCss, spillOf } from "../office/lighting.js";
import { createHandovers } from "../office/handovers.js";
import { roomTab } from "../blocks/world-labels.js";
import { boardHint, brackets, marker, missingArt, placeAt, FIGURE_FOOT, zOf } from "../blocks/world-marks.js";
import { createWorldTwin } from "../blocks/world-twin.js";

/**
 * @typedef {import("./building_view.js").Layout} Layout
 * @typedef {import("./building_view.js").Clock} Clock
 * @typedef {import("./building_view.js").Pixels} Pixels
 * @typedef {import("./building_view.js").Point} Point
 * @typedef {import("./building_view.js").FloorPainter} FloorPainter
 * @typedef {import("./building_view.js").BuildingWorld} BuildingWorld
 * @typedef {import("./building_view.js").WorldHandlers} WorldHandlers
 * @typedef {import("../office/art/character/appearance.js").Appearance} Appearance
 * @typedef {import("../blocks/pixel-art.js").FigureFrame} FigureFrame
 * @typedef {import("../blocks/world-twin.js").TwinEntry} TwinEntry
 * @typedef {import("../office/daylight.js").Ambient} Ambient
 */

/**
 * What the camera tells and does for an interior. `level` is the whole zoom the camera names (a fraction, or 0, makes the interior keep the zoom it has), `following` the
 * agent the camera follows, `guard` a figure's click that must not stop the follow, and `focusAgent`, `focusRoom` and `unfollow` the moves the interior asks for (a drawer
 * that opened, a room's frame, the tour). `sync` is called by each `set`, after the interior has kept its plan and before it draws: `fresh` is another project (the
 * camera starts over), `replanned` the same project with another plan (the person's view is kept), `building` the rectangle the camera frames and `given` the board's
 * first frame, or null.
 * @typedef {{ level?: () => number, following?: () => string | null, focusAgent?: (id: string, how: { follow: boolean }) => void, focusRoom?: (rect: { x: number, y: number, w: number, h: number }) => void,
 *   unfollow?: () => void, sync?: (change: { fresh: boolean, replanned: boolean, building: { x: number, y: number, w: number, h: number }, given: { zoom: number, ox: number, oy: number } | null, scale: number }) => void }} CameraHooks
 * @typedef {{ opened?: (id: string) => void }} FigureHooks the agent's figure was opened (before the handler of the caller runs)
 * @typedef {{ tick?: (actors: Map<string, import("../office/stage.js").Actor>, now: number) => boolean }} FrameHooks the camera's step, in each frame of the stage: true while it still moves
 * @typedef {{ camera?: CameraHooks, frames?: FrameHooks, figures?: FigureHooks }} InteriorHooks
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

/** @returns {Clock} the browser's own clock; with no animation frame (the tests' fake document) the figures stand on their first frame */
export function browserClock() {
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


/**
 * An interior in one layout: `{ el, set(world), ... }`. `el` fills the world (or the building's container); `set` draws a building model into it. `shown` says whether the
 * interior is on the page for the person: while it says no, or after `sleep`, the stage draws no frame (`wake` starts it again). `outside` is false for an interior drawn
 * alone (the world's), whose light has no street lamps and no spill (`spill()` gives the spill to the outside light); `start` is the ambient its light begins at;
 * `twin: false` leaves the twin list out of `el` (a world of many interiors has one list, 6.6) and gives `el` the class `is-interior`, which `place` also gives it.
 * @param {{ layout: Layout, paint: FloorPainter, handlers?: WorldHandlers, clock?: Clock, shown?: () => boolean, hooks?: InteriorHooks, outside?: boolean, start?: Ambient, twin?: boolean }} options
 */
export function createInterior({ layout, paint, handlers = {}, clock = browserClock(), shown = () => true, hooks = {}, outside = true, start, twin: twinList = true }) {
  const camera = {
    level: () => 0, following: () => null, focusAgent: none, focusRoom: none, unfollow: none, sync: none,
    ...hooks.camera,
  };
  const frames = { tick: () => false, ...hooks.frames };
  const figures = { opened: none, ...hooks.figures };
  /** the stage sleeps while this is set (`sleep`); `wake` clears it */
  let asleep = false;
  const { onRoom = none, onAgent = none, onFollow = none, onCard = none } = handlers;
  // tabindex -1: the owl's wing may hold the focus when it goes, and the focus then comes here (the twin list is the keyboard route to the Reception)
  const el = h("div", { class: `wb-scr-03-world is-${layout}${twinList ? "" : " is-interior"}`, "data-layout": layout, tabindex: "-1" });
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
  /** what `el` holds: the layer, and the twin list unless the interior is one of many in a world (`twin: false`: the world has one list) */
  const parts = twinList ? [cam, twinBox] : [cam];
  el.replaceChildren(...parts);

  /** the sizes of the heads' parts, for every figure of this interior: a new one places the heads again before the page paints */
  const sizes = createSizes(() => stage.relayout());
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
  /** @type {string | null} the agent whose drawer is open (the mount says) */
  let selected = null;
  /** the agent whose drawer just opened, whose figure is not drawn yet: the follow starts when it is (none drawn: no follow, nothing thrown) @type {string | null} */
  let followDue = null;
  function followSelected() {
    if (!followDue || !stage.actors.has(followDue)) return;
    const id = followDue;
    followDue = null;
    camera.focusAgent(id, { follow: true });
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
    ...(start ? { start } : {}), raf: clock.raf, caf: clock.caf, now: clock.now, reduced: clock.reduced,
    hidden: () => asleep || !shown() || Boolean(clock.hidden && clock.hidden()),
    footOf: (a) => footOf(a),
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
      if (asleep || !shown()) return false;
      if (/** @type {any} */ (el).isConnected === false || el.closest(".wb-scr-03-away")) return false;
      for (const actor of stage.actors.values()) if (!el.contains(actor.figure.el)) return false;
      return true;
    },
    makeFigure: (cast) => {
      if (cast.kind === "owl") {
        const owl = createOwl({ onOpen: () => { figures.opened(cast.id); onAgent(cast.id); }, onWing: () => wing(cast.id), onFocusLost: () => el.focus({ preventScroll: true }) });
        pointable(owl.el, cast.id);
        marks.set(cast.id, owl.mark);
        return { el: owl.el, set: owl.set, setFrame: owl.setFrame, rescale: owl.rescale };
      }
      const made = createFigure({ onOpen: () => { figures.opened(cast.id); onAgent(cast.id); }, onFollow: () => {}, sizes });
      made.el.setAttribute("data-agent", cast.id);
      pointable(made.el, cast.id);
      marks.set(cast.id, made.mark);
      return { el: made.el, set: (model) => made.set(/** @type {import("../blocks/world-figure.js").FigureModel} */ (model)), setFrame: made.setFrame, slots: made.slots, arrange: made.arrange, rescale: made.rescale };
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
    camera: (actors, now) => frames.tick(actors, now),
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
    const followedId = camera.following();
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
  /** the art element, kept while its dress and plan stay the same (the dress-and-plan key) */
  let artKey = "";
  /** @type {HTMLElement | null} */
  let artEl = null;
  let viewZoom = 0;
  /** the notes and the markers of the last draw, for `rescale` @type {{ el: HTMLElement, at: Point, size: { w: number, h: number } | null, sizer: HTMLElement | null }[]} */
  let standing = [];
  /** a gap's side inside its 1 px dashed border @param {number} n @param {number} z */
  const sizerOf = (n, z) => Math.max(0, Math.round(n * z) - 2);
  /** the zoom the container placed the interior at (`place`), or null while none did: then the camera's level decides @type {number | null} */
  let placed = null;

  /**
   * The idle life's spots: the world's own, or, for a world made before its pictures (`decorLater`), found from the pieces the Worker painted, never painted here (Z13).
   * @param {BuildingWorld} world
   */
  const spotsOf = (world) => (world.decorLater && world.plan && paint.occluders
    ? figureSpots(world.plan, decorIn(world.plan, paint.occluders(world.dress, world.plan)), world.origin || { x: 0, y: 0 }) : world.idleSpots || []);

  /** @param {BuildingWorld} world */
  function set(world) {
    // the layer is back if a clear or a caller took it out (review B1)
    if (!el.contains(cam)) el.replaceChildren(...parts);
    if (world.cells && world.origin && world.plan && world.plan.key !== gridKey) {
      gridKey = world.plan.key;
      walk.setGrid(world.cells, world.origin);
    }
    // the idle life's spots follow the plan and the dress (the date's decor stands where the dress puts it)
    const nextSpotsKey = `${world.plan ? world.plan.key : "none"}|${world.dress || "plain"}`;
    if (nextSpotsKey !== spotsKey) {
      spotsKey = nextSpotsKey;
      idle.setSpots(spotsOf(world), world.origin || { x: 0, y: 0 });
    }
    if (world.seed && world.seed !== seed) {
      // a new project's open tasks and messages are its state, not a change: no trip walks (decision 12), and the same agent ids of the last one are let go
      trips.clear(stage.actors);
      handovers.clear(stage.actors);
      idle.clear(stage.actors);
      trips = createOwlTrips();
      handovers = createHandovers({ anchorOf });
      seed = world.seed;
      idle = createIdle({ spots: spotsOf(world), origin: world.origin || { x: 0, y: 0 }, hour: clock.hour || (() => null) });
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
      lastScene = lightSceneOf({ plan: world.plan || null, origin: world.origin || { x: 0, y: 0 }, size: buf, ...(outside ? {} : { outside: false }) });
      lights.setScene(lastScene);
    }
    const given = fresh && world.camera ? { zoom: world.scale, ox: world.camera[layout].x, oy: world.camera[layout].y } : null;
    camera.sync({ fresh, replanned, building, given, scale: world.scale });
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
    const lv = camera.level();
    const z = placed !== null ? placed : (Number.isInteger(lv) && lv >= 1) || (lv === 0.5 && layout === "phone") ? lv : viewZoom || world.scale;   // a fraction never reaches the art (WP-7 review B1)
    const at = (/** @type {Point} */ p) => ({ x: p.x * z, y: p.y * z });
    const dressKey = world.dress || "plain";
    if (!artEl || artKey !== currentKey) {
      artKey = currentKey;
      artEl = placeAt(h("div", { class: "wb-scr-03-art", "data-dress": dressKey }, artCanvas(/** @type {Pixels} */ (painted.get(currentKey)), z)), 0, 0);
    } else {
      rescaleArt(/** @type {HTMLCanvasElement} */ (/** @type {unknown} */ (artEl.children[0])), z);
    }
    if (viewZoom !== z) { viewZoom = z; stage.setView({ scale: z, origin: { x: 0, y: 0 } }); }
    const followed = camera.following();

    const tabs = world.rooms.filter((room) => room.at).map((room) => {
      const opens = room.opens !== false;
      const point = at(/** @type {Point} */ (room.at));
      const tab = placeAt(roomTab({ name: room.name, agents: room.agents, waiting: Boolean(room.waiting), opens }), point.x, point.y);
      tab.setAttribute("data-room", room.id);
      // the room's own size at the placed zoom, for the tour: the tab hangs above the room's top edge and starts at its left edge, so the room is the box below it.
      // A property of the node, not an attribute: the page's DOM is what it was
      if (room.size) { const rc = rectOf(room); /** @type {any} */ (tab).roomSize = { w: rc.w * z, h: rc.h * z }; }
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
          model: { frame: figure.decisions ? "raise" : drawn.pose === "type" ? "type" : "idle", scale: z, decisions: figure.decisions || 0, marked: figure.id === followed }, ...(figure.reach ? { reach: figure.reach } : {}) };
      }
      const look = /** @type {Appearance} */ (figure.look);
      return { id: figure.id, kind: /** @type {"agent"} */ ("agent"), pose: drawn.pose, at: drawn.at, wander: Boolean(drawn.wander), ...(drawn.depth !== undefined ? { depth: drawn.depth } : {}), ...(figure.roomId ? { room: figure.roomId } : {}),
        model: { name: figure.name, state: figure.state, look, step: figure.step || null, pose: drawn.pose, dir: drawn.dir,
          held: drawn.held, seated: drawn.seated, scale: z, setting: world.setting, costume: figure.costume ?? null, marked: figure.id === followed } };
    });
    const figures = stage.sync(casts);

    standing = [];
    const notes = (world.notes || []).map((note) => {
      const point = at(note.at);
      // a gap is sized by an empty canvas inside its 1 px dashed border (the canvas's own width and height attributes: the script writes no size to a
      // style), so that the whole place is the missing art's size; the caption is laid over it
      const size = note.size;
      const inner = (/** @type {number} */ n) => sizerOf(n, z);
      const sizer = size ? h("canvas", { class: "wb-scr-03-sizer", width: inner(size.w), height: inner(size.h), "aria-hidden": "true" }) : null;
      const caption = size ? h("div", { class: "wb-scr-03-caption" }, missingArt(note.text)) : missingArt(note.text);
      const box = h("div", { class: size ? "wb-scr-03-gap" : "wb-scr-03-note" }, sizer, caption);
      standing.push({ el: box, at: note.at, size: size || null, sizer });
      return placeAt(box, point.x, point.y);
    });

    // the dashed markers where a part the building lacks would stand (the empty state's area rooms)
    const markers = (world.markers || []).map((p) => {
      const point = at(p);
      const dashed = marker();
      dashed.classList.add("wb-scr-03-marker");
      standing.push({ el: dashed, at: p, size: null, sizer: null });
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
    syncChildren(cam, [/** @type {HTMLElement} */ (artEl), ...pieces, ...tabs, ...figures, ...notes, ...markers, layer.sky, layer.map]);
    // the new figures are in the page now and can be measured: their heads are placed once, before the frame is painted
    stage.relayout();
    // a redraw drops what the pointer was over (its nodes are new) and keeps what the twin list's focus names; a figure that left drops its mark
    tabsById = new Map(world.rooms.filter((room) => room.at).map((room, i) => [room.id, tabs[i]]));
    for (const id of [...marks.keys()]) if (!stage.actors.has(id)) marks.delete(id);
    pointed.room = null;
    showMarks();
  }


  /**
   * Bring what is drawn to another zoom in place (CITY-LOOK Z13): no node is made, moved or read, only classes, custom properties and the figures' own scale change.
   * @param {number} z
   */
  function rescale(z) {
    const world = /** @type {BuildingWorld} */ (lastWorld);
    viewZoom = z;
    rescaleArt(/** @type {HTMLCanvasElement} */ (/** @type {unknown} */ (/** @type {HTMLElement} */ (artEl).children[0])), z);
    for (const o of occluded) {
      rescaleArt(/** @type {HTMLCanvasElement} */ (o.el.children[0]), z);
      o.el.style.setProperty("--wb-x", `${o.x * z}px`);
      o.el.style.setProperty("--wb-y", `${o.y * z}px`);
    }
    for (const room of world.rooms) {
      const tab = tabsById.get(room.id);
      if (!tab || !room.at) continue;
      placeAt(tab, room.at.x * z, room.at.y * z);
      if (room.size) { const rc = rectOf(room); /** @type {any} */ (tab).roomSize = { w: rc.w * z, h: rc.h * z }; }
    }
    for (const n of standing) {
      placeAt(n.el, n.at.x * z, n.at.y * z);
      if (n.sizer && n.size) { n.sizer.setAttribute("width", String(sizerOf(n.size.w, z))); n.sizer.setAttribute("height", String(sizerOf(n.size.h, z))); }
    }
    layer.place(z);
    stage.rescale({ scale: z, origin: { x: 0, y: 0 } });
    showMarks();
  }

  /** the camera's frame for the factor the wrapper is scaled by below the half zoom (R3-M3): 1 at the half zoom and above */
  let factor = 1;
  /** @param {number} n */
  const toArt = (n) => n / ((viewZoom || 1) * factor);
  /** @param {{ x: number, y: number }} point @param {boolean} container */
  const artPoint = (point, container) => (container ? { x: toArt(point.x), y: toArt(point.y) } : point);

  /** the scene the light was last given: the spill is listed from it @type {import("../office/lighting.js").LightScene | null} */
  let lastScene = null;
  /** a figure's feet in the picture's pixels (the camera follows them) @param {{ at: Point }} f */
  const footOf = (f) => { const o = anchorOf(/** @type {any} */ (f)); return { x: f.at.x + o.x, y: f.at.y + o.y }; };

  const made = {
    el,
    /** the camera's layer: the art and every piece are its children; for the wrapper (one interior, its own camera), which puts the camera's transform on it */
    cam,
    set,
    /** `stage` is the scene's actors and counts, for a test that watches a figure walk */
    stage: { actors: stage.actors, stats: stage.stats },
    /**
     * Put the interior in its container (the world's `place`): `p` is the container's zoom and `a` the opacity (custom properties `--wb-int-a` and `--wb-int-s`, which the
     * `.is-interior` rule reads). The pieces are drawn at `p`, never below the half zoom; below it they stay placed at the half zoom and the interior is scaled by `p / 0.5` (its
     * box stays footprint times `p`); `pick`, `figurePoint` and `roomFrame` divide by that factor. A hidden interior keeps its last `p`. Once placed, the camera's level no longer
     * decides the zoom (the wrapper, which never places, still follows its camera).
     * @param {number} p @param {number} a
     */
    place: (p, a, q = Math.max(p, 0.5)) => {
      const zoom = q;
      factor = p / zoom;
      el.classList.add("is-interior");
      el.style.setProperty("--wb-int-a", String(a));
      el.style.setProperty("--wb-int-s", String(factor));
      if (placed !== zoom) {
        placed = zoom;
        if (lastWorld) rescale(zoom);
      }
    },
    /**
     * What a point is over: a figure by the element the event's target is in, else the room under the point, else null (the twin list is never a hit). `w` is a point in art
     * pixels, or, with `container`, in the container's pixels (divided by the zoom placed and by the scale below the half zoom).
     * @param {unknown} target @param {{ x: number, y: number }} w @param {boolean} [container]
     * @returns {{ type: "agent" | "room", id: string } | null}
     */
    pick: (target, w, container = false) => {
      if (twinBox.contains(/** @type {any} */ (target))) return null;
      for (const a of stage.actors.values()) if (a.figure.el.contains(/** @type {any} */ (target))) return { type: "agent", id: a.id };
      const room = roomAt(artPoint(w, container));
      return room ? { type: "room", id: room.id } : null;
    },
    /** for the wrapper (one interior, its own camera): whether a node is in the twin list (the keyboard route, which no pointer gesture of the camera starts in) @param {unknown} target */
    inTwin: (target) => twinBox.contains(/** @type {any} */ (target)),
    /**
     * Where a drawn figure's feet stand, in art pixels (in the container's pixels with `container`), or null when it is not drawn.
     * @param {string} id @param {boolean} [container]
     */
    figurePoint: (id, container = false) => {
      const actor = stage.actors.get(id);
      if (!actor) return null;
      const p = footOf(/** @type {any} */ (actor));
      return container ? { x: p.x * (viewZoom || 1) * factor, y: p.y * (viewZoom || 1) * factor } : p;
    },
    /** the room's rectangle in art pixels (in the container's pixels with `container`), or null when the room has none @param {string} id @param {boolean} [container] */
    roomFrame: (id, container = false) => {
      const room = lastWorld && lastWorld.rooms.find((r) => r.id === id);
      if (!room || !room.at || !room.size) return null;
      const r = rectOf(room);
      const k = container ? (viewZoom || 1) * factor : 1;
      return { x: r.x * k, y: r.y * k, w: r.w * k, h: r.h * k };
    },
    /** the figure's foot point as the camera reads it @param {{ at: Point }} f */
    footOf,
    twinEntries: () => (lastWorld ? twinEntries(lastWorld) : []),
    /** the halos the lit windows throw out of the interior, in its own pixels (the outside light draws them), empty by day and while no world is drawn */
    spill: () => (lastWorld && lastScene ? spillOf(lastScene, lights.state()) : []),
    /** the agent whose drawer is open (ensureVisibleSoon reads it) @param {string | null} id */
    select: (id) => {
      const prev = selected;
      selected = id;
      if (id === prev) return;                                  // a redraw or a poll names the same agent: nothing starts (world-layout REQ-8: once per opening)
      stage.relayout();                                         // the drawer's figure comes first in the layout
      if (id) { followDue = id; followSelected(); }
      else { followDue = null; camera.unfollow(); stage.relayout(); }   // the drawer closed: the follow ends, the camera stays
    },
    selected: () => selected,
    /** for the wrapper (one interior, its own camera): whether a world is drawn */
    drawn: () => Boolean(lastWorld),
    /** move to a room by its area key or its name (decision 10); false when there is none @param {string} keyOrName */
    showRoom: (keyOrName) => {
      const room = lastWorld && (lastWorld.rooms.find((r) => r.id === keyOrName) || lastWorld.rooms.find((r) => r.name === keyOrName));
      if (!room || !room.at || !room.size) return false;
      camera.focusRoom(rectOf(room));
      return true;
    },
    /** move the camera to an agent's figure without following it (the tour); false when the figure is not drawn @param {string} id */
    showAgent: (id) => {
      if (!stage.actors.has(id)) return false;
      camera.focusAgent(id, { follow: false });
      return true;
    },
    /** the stage draws frames again (the interior is shown, or its frame came back) */
    wake: () => { asleep = false; lights.hide(Boolean(clock.hidden && clock.hidden())); stage.wake(); },
    /** the stage and the light draw no frame until `wake`: the interior is out of the person's sight */
    sleep: () => { asleep = true; lights.hide(true); },
    /** the heads are placed again (the figure that is followed comes first) */
    relayout: () => stage.relayout(),
    /** for the wrapper (one interior, its own camera): the camera moves, and the stage draws frames until it says it stopped */
    glide: () => stage.glide(),
    /** draw again with the camera's level now (a zoom step, a mark) */
    redraw: () => { if (lastWorld) draw(); },
    /** force a table tennis match or a talk among idle figures (a test, a trial by hand) @param {"pingpong" | "talk"} kind @param {string[]} ids */
    forceIdle: (kind, ids) => idle.force(kind, ids, clock.now()),
    dispose: () => { if (sizes) sizes.dispose(); stage.dispose(); lights.dispose(); },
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
    /** no world for this route (the phone before the projects answer, an unknown project): the layer empties and stays attached (review B1) */
    clear: () => { cam.replaceChildren(); layer.hide(); el.style.setProperty("--wb-light-outside", "transparent"); sceneKey = ""; lastScene = null; roomRing = null; tabsById = new Map(); pointed.agent = pointed.room = focused.agent = focused.room = null; twin.set({ title: "", entries: [] }); lastWorld = null; lastPlanKey = ""; },
  };
  return made;
}
