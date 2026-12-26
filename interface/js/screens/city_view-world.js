// @ts-check
// The city's world (CITY-WORLD, CW4; 3.2 to 3.4, 5, 6.1 and 6.4 to 6.8, 7.3, 8.3): one scene and one camera for the whole city and for every building in it. The
// ground is a set of tiles at the mip the zoom asks for, the buildings stand in rows each in a container of its own (its facade under its interior), and below
// the interior level the facades are the picture. Where the person zooms in, the interiors of the buildings in view are mounted over their facades and fade in.
//
// The layers of the camera layer, from the bottom: the ground tiles, the outside light's tiles, the buildings' containers. After it, in screen space, the building mark (CITY-LOOK 9, when a building wears it) and the labels. A
// building's container holds its facade (opaque, with its night tint) and, over it, the interior's wrapper (`createInterior`, isolated, `hidden` while asleep or
// not ready). The composite is (1 - a * r) * facade + a * r * interior, with `a` the zoom's fade and `r` the interior's readiness ramp (150 ms; at once under
// reduced motion), and a building whose interior is not ready shows its facade at every zoom.
//
// The screen holds no art: the painter it is given (`worldPainter`, over the paint service) makes every picture off the main thread, and the screen only places
// and uploads what comes back, a few at a time inside the frame's budget (6 ms: the first item always runs). A piece not painted yet shows its flat colour.

import { h } from "../dom.js";
import { buildingLabel } from "../blocks/world-labels.js";
import { WORLD_WORDS, brackets, placeAt } from "../blocks/world-marks.js";
import { createWorldTwin } from "../blocks/world-twin.js";
import { drawLightMap } from "../blocks/world-light.js";
import { attachInput, keyAction } from "../blocks/world-input.js";
import { createCameraControl } from "../office/camera-control.js";
import { INSET_GAP } from "../office/viewport.js";
import { createLoop } from "../office/loop.js";
import { buildingBox } from "../office/city/sizes.js";
import { createLighting, LIGHT_TILE, paintLightTile } from "../office/lighting.js";
import { isNeutral, rgbCss } from "../office/daylight.js";
import { ASLEEP_MAX, MOUNT_CAP, OVERVIEW_SEEN, SETTLE_MS, chunksOf, fadeOf, flyPath, keep, labelMode, levelsOf, mipOf, nearOf, overviewOf, reachOf, settledOf, wantedOf, zInt } from "../office/world-lod.js";
import { createInterior, browserClock } from "./building_view-interior.js";

/** The pictures of an interior nobody is in yet are painted after the view's tiles (their places in the queue start at 0) and before the ring's (100). */
const AHEAD_PRIORITY = 50;
/** Behind the ring (100 and on): the overview's own tiles, asked from inside a building. */
const IDLE_PRIORITY = 200;
/** A tile of the view less of which than this is on the screen is asked after the others. */
const SLIVER = 0.2;
/** Outside these shares of its own level an interior's tabs, names and bubbles are hidden (CITY-LOOK Z12). */
const FAR = Object.freeze({ lo: 0.6, hi: 1.6 });

/**
 * @typedef {import("./frame.js").Layout} Layout
 * @typedef {import("./building_view.js").Clock} Clock
 * @typedef {import("./building_view.js").BuildingWorld} BuildingWorld
 * @typedef {import("./building_view.js").WorldHandlers} WorldHandlers
 * @typedef {{ w: number, h: number, data: Uint8ClampedArray<ArrayBuffer> }} Pixels
 * @typedef {{ x: number, y: number, w: number, h: number }} Box
 * @typedef {{ id: string, x: number, y: number, w: number, h: number, b: { x: number, y: number }, wide: boolean, floors: number }} Footprint
 * @typedef {import("../office/city/plan.js").CityPlan} Plan
 * @typedef {{ h: number, ground: number, bay: number, winW: number, winH: number, doorX: number, doorW: number, yard: number, glass: readonly { x: number, y: number, w: number, h: number }[] }} FacadeGeo the facade's rows and columns in its own px (the art's `BUILDING`), the glass a ground-storey bay lights (from the bay's left edge and the storey's top), and the rows of back yard above the roof band (0 unless the facade's top is A2's)
 * @typedef {{ seed: number, floors: number, agents: number, w: number, bays: number, storeys: number[], nightBays: number[], geo: FacadeGeo }} FacadeData
 * What the world draws: the plan, the dress, the facades' data, the mounted interiors' worlds (with their key; `ahead` marks one only painted ahead) and the
 * projects' names.
 * @typedef {{ plan: Plan | null, dress: string | null, facades: Record<string, FacadeData>, interiors: Record<string, { key: string, world: BuildingWorld, ahead?: boolean }>,
 *   projects: { id: string, name: string, agents?: number, waiting?: boolean }[], light?: { mode: "auto" | "day" | "night", offset: number | null } }} WorldModel
 * The painter of the world (app/city-art.js `worldPainter`): each call resolves with a picture, or null when it was cancelled.
 * @typedef {{ caches: { interiors: { get: (k: string) => any, set: (k: string, v: any) => void, keep: (w: ReadonlySet<string>, m: number) => number } },
 *   fallbacks: { yard: () => string, wall: (seed: number) => string },
 *   keys: { tile: (plan: any, dress: string | null, tx: number, ty: number, m?: number) => string, facade: (spec: any) => string, interior: (dress: string | null, plan: { key: string }) => string },
 *   facade: (spec: any, priority?: number) => Promise<Pixels | null>, ground: (spec: any, priority?: number) => Promise<Pixels | null>, groundJob: (spec: any) => any, low: (spec: any, priority?: number) => Promise<Pixels | null>,
 *   lamps: (plan: any, dress: string | null, rect: { x: number, y: number, w: number, h: number }) => { x: number, y: number }[], fires: (plan: any, dress: string | null, rect: { x: number, y: number, w: number, h: number }) => { x: number, y: number }[], lampsReady: (plan: any, dress: string | null, rect: { x: number, y: number, w: number, h: number }, more: () => boolean) => boolean, interior: (dress: string | null, plan: any, priority?: number) => Promise<Pixels | null>, occluders: (dress: string | null, plan: any, priority?: number) => Promise<{ pieces?: any[] } | null> }} WorldPainter
 * What the mount gives the world: `onOpen` opens a building's route; `onFocus` tells the camera's focus change, and the focus before it (the settle read it, 6.2); `project` names the route's project (its building's interior is never detached, Z11); `pinned` says whether an overlay of the focused
 * project is open (the focus stays, 6.2); `onZoomedOut` that a zoom-out rested below the interior level while pinned (the mount closes the overlay); `onInteriors` and `onNear` the sets
 * of 5.3; `interiorHandlers` the routes an interior's clicks open, for a project.
 * @typedef {{ onOpen?: (id: string) => void, onFocus?: (id: string | null, before: string | null) => void, pinned?: () => boolean, project?: () => string | null, onZoomedOut?: () => void,
 *   onInteriors?: (change: { wanted: string[], near: string[] }) => void, onNear?: (ids: string[]) => void, interiorHandlers?: (id: string) => WorldHandlers,
 *   onLevel?: (level: number) => void }} WorldHooks
 */

/** The frame's budget for the work of one frame, in ms (8.3): the first item always runs. */
export const BUDGET_MS = 6;
/** What placing lamps may take of one frame, in ms: with the block it ends on it stays inside a light tile's 6 to 8. */
const LAMPS_MS = 3;
/** The interior's readiness ramp, in ms (3.4). */
export const READY_MS = 150;
/** A picture is uploaded in strips of at most this many pixels on a side (8.3). */
const STRIP = 512;
/** A light tile's canvas side in px: it covers `LIGHT_TILE / mip` world px (6.8). */
const LIGHT_PX = 512;
/**
 * The bytes the ground tiles' pictures and the pool's free canvases may hold together (CITY-LOOK Z7), by layout: the least recently used tile goes first, and the tiles of the
 * level the city rests at (inside its rest view and the ring) never go.
 */
const TILE_BUDGET = Object.freeze({ desk: 96 * 1024 * 1024, phone: 48 * 1024 * 1024 });
/** The canvases of each kind the pool keeps free (CITY-LOOK Z10): 512 by 512 ones by context kind, and 8 of any other size (a facade's). */
const POOL_CAP = Object.freeze({ "2d": 24, bitmaprenderer: 64, other: 8 });
/** A tile's side in px, as the paint service makes it. */
const TILE_SIDE = 512;
/** How far, in levels of a channel, the hour's colour may move before a light tile painted for another one is out of date enough to be put out (the clock's minutes move it by 3 at the most). */
const LIGHT_STEP = 4;
/** The facades' canvases kept, past the ones shown. */
const FACADE_MARGIN = 24;
/** The tint's resolution against the facade's px. */
const TINT_SCALE = 0.25;
/** The pictures kept for the interiors, by layout (8.3). */
const PICTURES_MAX = Object.freeze({ desk: 12, phone: 7 });
/** The label's size on the page, for the collision cull (the pill is 30 px tall), and the clamp of its width. */
const LABEL_H = 30;
const LABEL_W = Object.freeze({ min: 72, max: 200 });
/** The gap a name keeps from the screen's edge when its building is cut by it. */
const LABEL_EDGE = 6;
/** What a building's brackets take of its width at each end, in CSS px (6 of the corner, 1 of its halo): a name leaves it free, so that it covers none of those of a building whole in the view. */
const CORNER_W = 7;
/** The city lot's height below a building's footprint: the south edge the interior's label stands under (the lot's 592). */
const BELOW = 8;
/** The twin's heading over the other projects, in a building's interior mode (6.6). */
const OTHER_PROJECTS = "Other projects";

/**
 * Upload a picture into a canvas in strips of at most STRIP by STRIP pixels; each call does one strip. Returns a step: true while strips remain.
 * @param {HTMLCanvasElement} canvas @param {Pixels} px @param {any} ctx the canvas's 2d context
 */
function uploader(canvas, px, ctx) {
  const image = ctx && typeof ImageData !== "undefined" ? new ImageData(px.data, px.w, px.h) : null;
  const columns = Math.max(1, Math.floor((STRIP * STRIP) / Math.max(1, px.h)));
  let x = 0;
  return () => {
    if (!ctx || !image) return false;
    const w = Math.min(columns, px.w - x);
    ctx.putImageData(image, 0, 0, x, 0, w, px.h);
    x += w;
    return x < px.w;
  };
}

/** The 2D context of a canvas, or null (a canvas the page refuses, or a document with none). @param {HTMLCanvasElement} canvas */
function contextOf(canvas) {
  return typeof canvas.getContext === "function" ? canvas.getContext("2d") : null;
}

/** Free a canvas's memory. @param {HTMLCanvasElement} canvas */
function free(canvas) {
  canvas.width = 0;
  canvas.height = 0;
}

/**
 * The world's canvas pool (CITY-LOOK Z10). A canvas is taken by (kind, width, height), kind `2d` or `bitmaprenderer`, and keeps the context it first got: a canvas never changes
 * kind, and a pool entry keeps its context, so a warm pool makes no `getContext` call and no canvas. A canvas given back past the cap of its kind and size is set to 0 by 0 and
 * dropped. The pool belongs to one world and is emptied with it; the pictures in the page-level store are never in it.
 */
function createPool() {
  /** @type {Map<string, HTMLCanvasElement[]>} */
  const idle = new Map();
  /** @type {WeakMap<HTMLCanvasElement, { kind: string, ctx: any }>} */
  const made = new WeakMap();
  const keyOf = (/** @type {string} */ kind, /** @type {number} */ w, /** @type {number} */ h) => `${kind}:${w}x${h}`;
  const capOf = (/** @type {string} */ kind, /** @type {number} */ w, /** @type {number} */ h) => (w === TILE_SIDE && h === TILE_SIDE ? POOL_CAP[/** @type {"2d" | "bitmaprenderer"} */ (kind)] : POOL_CAP.other);
  let bytes = 0;
  let created = 0;
  return {
    /** Whether tiles are uploaded as bitmaps (set once the page's support is probed). */
    bitmap: false,
    /** @param {"2d" | "bitmaprenderer"} kind @param {number} w @param {number} h @returns {HTMLCanvasElement} */
    take(kind, w, h) {
      const list = idle.get(keyOf(kind, w, h));
      const have = list && list.pop();
      if (have) { bytes -= w * h * 4; return have; }
      const canvas = document.createElement("canvas");
      canvas.width = w;
      canvas.height = h;
      created += 1;
      made.set(canvas, { kind, ctx: typeof canvas.getContext === "function" ? canvas.getContext(kind) : null });
      return canvas;
    },
    /** The context a pooled canvas was made with, or null. @param {HTMLCanvasElement} canvas */
    ctxOf: (canvas) => (made.get(canvas) || { ctx: null }).ctx,
    /** Give a canvas back: kept free up to the cap, else freed. @param {HTMLCanvasElement} canvas */
    give(canvas) {
      const own = made.get(canvas);
      const w = canvas.width;
      const h = canvas.height;
      if (!own || !w || !h) { free(canvas); return; }
      const key = keyOf(own.kind, w, h);
      let list = idle.get(key);
      if (!list) idle.set(key, (list = []));
      if (list.length >= capOf(own.kind, w, h)) { free(canvas); return; }
      list.push(canvas);
      bytes += w * h * 4;
    },
    /** Free one idle canvas (the budget asks for room); false when none is idle. */
    shrink() {
      for (const [key, list] of idle) {
        const canvas = list.pop();
        if (!canvas) continue;
        bytes -= canvas.width * canvas.height * 4;
        free(canvas);
        if (!list.length) idle.delete(key);
        return true;
      }
      return false;
    },
    clear() {
      for (const list of idle.values()) for (const canvas of list) free(canvas);
      idle.clear();
      bytes = 0;
    },
    get bytes() { return bytes; },
    get idle() { let n = 0; for (const list of idle.values()) n += list.length; return n; },
    get created() { return created; },
  };
}

/**
 * The canvases a world keeps past its life, so that a visit to a building and back repaints nothing (M2): the ground tiles by key and the facades by key. A mount
 * holds one for the page; a world given none makes its own and frees it on dispose.
 * @returns {{ tiles: Map<string, HTMLCanvasElement>, facades: Map<string, HTMLCanvasElement> }}
 */
export function createStore() {
  return { tiles: new Map(), facades: new Map() };
}

/** Whether the element that holds the focus shows it (the keyboard's focus): a click's focus is not a mark, as in a building (building_view-interior.js). */
function keyboardFocus() {
  const at = /** @type {any} */ (document.activeElement);
  return !at || typeof at.matches !== "function" || Boolean(at.matches(":focus-visible"));
}

/** Whether two boxes meet. @param {Box} a @param {Box} b */
const meets = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

/**
 * The city's world: `{ el, set, ... }` (7.5). `el` fills the screen's backdrop; `set(model)` draws what the model says.
 * `service` is the paint service's `tick` and `busy` (paced work runs from the world's own frames, while the service is busy).
 * @param {{ layout: Layout, painter: WorldPainter, service?: { tick: () => void, busy: boolean, cancel?: (id: number) => void }, hooks?: WorldHooks, clock?: Clock, dpr?: () => number, glass?: (dress: string | null, plan: any) => any[],
 *   cityRest?: { x: number, y: number, zoom: number } | null, given?: { zoom: number, ox: number, oy: number } | null, store?: ReturnType<typeof createStore>, tileBudget?: number,
 *   measure?: () => import("../office/camera-control.js").Measure | null }} options (`given` is a board's fixed first frame; `measure` the frame's measure from the start; `store` the
 *   canvases kept past this world; `tileBudget` the bytes the tiles may hold, for a test: the layout's by default)
 */
export function createWorld({ layout, painter, service = { tick() {}, busy: false }, hooks = {}, clock = browserClock(), dpr = () => 1, glass = () => [], cityRest = null, given = null, store: given_store = undefined, measure: measureFrom = undefined, tileBudget = undefined }) {
  const ownStore = !given_store;
  const store = given_store || createStore();
  const desk = layout === "phone" ? "phone" : "desk";
  /** @type {WorldModel} */
  let model = { plan: null, dress: null, facades: {}, interiors: {}, projects: [] };
  /** @type {Plan | null} */
  let plan = null;
  let p = 1;
  let a = 0;
  /** @type {"city" | "interior"} */
  let mode = "city";
  /** @type {string | null} */
  let focus = null;
  /** The building under the mouse, and the one whose twin entry holds the keyboard's focus: kept apart, so that a mouse leaving clears its own only (CITY-LOOK 9). @type {string | null} */
  let pointed = null;
  /** @type {string | null} */
  let focused = null;
  /** Where the mouse stands on the world, or null (off it, dragging, a touch): the building under it is read again once the camera rests. @type {{ x: number, y: number } | null} */
  let mouseAt = null;
  /** The view `pointed` was last read in; empty: read it again at the next frame at rest. */
  let pickedIn = "";
  let measure = measureFrom || (() => /** @type {import("../office/camera-control.js").Measure | null} */ (null));
  let disposed = false;
  let lightDirty = true;
  let lastMounted = "";
  let lastNear = "";
  let restFrom = -1;
  let level = 1;
  /** The focus the camera is flying to: a project, null for the city, undefined when no flight of the route's is running (6.3 step 6). @type {string | null | undefined} */
  let flying = undefined;
  /** A target whose frame is not in the plan yet: the first plan that holds it is framed with a jump (M9). @type {import("../office/camera-control.js").HomeTarget | null} */
  let pendingTarget = null;
  /** The agent (key `project/agent`) a route asked to follow while its interior was not mounted: the follow starts when its figure is found. @type {string | null} */
  let pendingFollow = null;
  /** The agent whose drawer is open: `{ project, agent }`; its interior selects it when it mounts. @type {{ project: string, agent: string } | null} */
  let selection = null;
  /** The project of the agent last followed, so that both interiors redraw when the follow moves (the marks). @type {string | null} */
  let followedProject = null;
  /** The project dimmed (not accepted: its footprint, 7.5), or null. @type {string | null} */
  let dimmed = null;
  /** The agent target already framed on its figure (once per target). */
  let rehomedFor = "";
  /** Whether the mount was told that a zoom-out rested below the interior level while an overlay was open (once per rest). */
  let unpinAsked = false;

  const cam = h("div", { class: "wb-scr-03-cam" });
  const groundLayer = h("div", { class: "wb-scr-02-ground", "aria-hidden": "true" });
  const lightLayer = h("div", { class: "wb-scr-02-lights", "aria-hidden": "true" });
  const blds = h("div", { class: "wb-scr-02-blds" });
  // under every tile, the flat lawn, and under every light tile the hour's colour: what is not painted yet still looks like the city, by day and by night (CITY-LOOK 6)
  const lawnBack = h("div", { class: "wb-scr-02-back", "aria-hidden": "true" });
  const lightBack = h("div", { class: "wb-scr-02-back" });
  lightLayer.append(lightBack);
  cam.append(lawnBack, groundLayer, lightLayer, blds);
  const labelLayer = h("div", { class: "wb-scr-02-labels" });
  const twin = createWorldTwin({ onOpen: (entry) => openEntry(entry), onFocusEntry: (entry) => { focused = entry && entry.kind === "project" && keyboardFocus() ? entry.id : null; loop.requestRender(); } });
  const twinPlace = h("div", { class: "wb-scr-02-twin" }, twin.el);
  const el = h("div", { class: `wb-scr-02-world is-${layout}` }, cam, labelLayer);

  /** The footprint of a building by id. @param {string} id */
  const footOf = (id) => (plan ? plan.buildings.find((f) => f.id === id) || null : null);

  // --- the light: the city's own ambient, by the setting and the clock -------------------------------------------------------------------------------------
  const lights = createLighting({
    raf: clock.raf, caf: clock.caf, now: clock.now, reduced: clock.reduced, hidden: clock.hidden, footOf: () => ({ x: 0, y: 0 }),
    changed: () => { lightDirty = true; loop.requestRender(); },
  });
  const ambient = () => lights.state().ambient;

  // --- the camera ------------------------------------------------------------------------------------------------------------------------------------------
  /** The one building mark (CITY-LOOK 9): the corner brackets round the marked building. @type {HTMLElement | null} */
  let bmark = null;
  /** The box the mark was last given, on the screen. */
  let bmarkAt = "";
  /** Give the mark the box of its building as the camera shows it now. @param {Footprint} f */
  function placeMark(f) {
    if (!bmark) return;
    const c = control.camera;
    const box = boxOf(f);
    const s = c.worldToScreen(box.x, box.y);
    const at = [s.x, s.y, box.w * c.zoom, box.h * c.zoom];
    if (at.join() === bmarkAt) return;
    bmarkAt = at.join();
    for (const [i, name] of ["--wb-x", "--wb-y", "--wb-w", "--wb-h"].entries()) bmark.style.setProperty(name, `${at[i]}px`);
  }
  /** @param {import("../office/camera-control.js").HomeTarget} target @returns {Box | null} */
  function frameOf(target) {
    if (!plan) return null;
    if (target.kind === "city") {
      // the overview (CC): the first projects at the lowest level, as many as are at least half seen
      const c = control.camera, i = c.insets, lo = c.lowest();
      return overviewOf(plan, { w: Math.max(80, c.viewW - i.left - i.right) / lo, h: Math.max(80, c.viewH - i.top - i.bottom) / lo });
    }
    const id = target.kind === "building" ? target.id : target.project;
    const f = footOf(id);
    if (!f) return null;
    if (target.kind === "agent") {
      const at = figureAt(`${id}/${target.agent}`);
      return at ? { x: at.at.x, y: at.at.y, w: 1, h: 1 } : null;
    }
    const lot = plan.lots.find((l) => l.kind === "built" && l.project === f.id);
    return { x: f.x, y: f.y, w: f.w, h: lot ? lot.y + lot.h - f.y : f.h };
  }
  /** A figure's key in the world: `project/agent` (M15). @param {string} project @param {string} agent */
  const keyOf = (project, agent) => `${project}/${agent}`;
  /** The project of a figure's key. @param {string} key */
  const projectOf = (key) => key.slice(0, Math.max(0, key.indexOf("/")));

  /**
   * A figure of a mounted, awake interior as the camera reads it: its foot in world px (the footprint's corner plus the foot in the interior's own px, which are the world's at
   * the placed zoom), or undefined when the interior is not mounted or the figure is not drawn.
   * @param {string} key @returns {{ at: { x: number, y: number }, kind: string } | undefined}
   */
  function figureAt(key) {
    const at = key.indexOf("/");
    if (at < 1) return undefined;
    const id = key.slice(0, at);
    const m = mountedOf.get(id);
    const f = footOf(id);
    if (!m || !m.interior || m.hidden || !f) return undefined;
    const pt = m.interior.figurePoint(key.slice(at + 1));
    return pt ? { at: { x: f.x + pt.x, y: f.y + pt.y }, kind: "agent" } : undefined;
  }
  /** The figures the camera follows and looks up, as a map by key: a lookup, since only the followed, the selected and the asked figure matter. */
  const figureMap = /** @type {Map<string, any>} */ (/** @type {unknown} */ ({ get: figureAt }));
  /** The agent the camera follows in a project, or null (a follow in another project is no follow here). @param {string} project */
  const followingIn = (project) => { const k = control.following(); return k && projectOf(k) === project ? k.slice(project.length + 1) : null; };
  /** The agent whose drawer is open, as the camera reads it (a key) or null. */
  const selectedKey = () => (selection ? keyOf(selection.project, selection.agent) : null);

  const control = createCameraControl({
    now: clock.now, reduced: clock.reduced, levels: levelsOf(desk), zInt: zInt(desk), flyPath, frameOf,
    // the reach around the buildings, inside the city's own edge (CC): the camera never shows what is outside it, nor goes far from the buildings
    bounds: () => (plan ? reachOf(plan, { w: control.camera.viewW, h: control.camera.viewH }, levelsOf(desk)) : { x: 0, y: 0, w: 800, h: 600 }),
    apply: (t) => {
      cam.style.setProperty("--wb-cam-x", `${t.ox}px`);
      cam.style.setProperty("--wb-cam-y", `${t.oy}px`);
      cam.style.setProperty("--wb-cam-s", String(t.scale));
      // the mark stands on the screen, and a pan writes the layer in its pointer event, a frame or more before the world draws: it moves here, with the layer
      const marked = bmark && bmark.parentElement ? footOf(bmark.getAttribute("data-project") || "") : null;
      if (marked) placeMark(marked);
      moveLabels();
      loop.requestRender();
    },
    rezoom: (l) => { level = l; p = l; replace = true; if (hooks.onLevel) hooks.onLevel(l); loop.requestRender(); },
    // the followed figure's mark and its priority are the interior's: the interiors of the follow before and after redraw
    marked: (key) => {
      const next = key ? projectOf(key) : null;
      for (const id of new Set([followedProject, next])) { const m = id ? mountedOf.get(id) : null; if (m && m.interior) m.interior.redraw(); }
      followedProject = next;
    },
    frames: () => loop.requestRender(),
    remeasure: () => control.measure(measure()),
    figures: () => figureMap,
    footOf: (f) => ({ x: /** @type {any} */ (f).at.x, y: /** @type {any} */ (f).at.y }),
    selected: selectedKey,
  });
  if (cityRest) control.setCityRest(cityRest);
  /** a placed level changed: every piece is placed again at the frame's start */
  let replace = true;

  // --- the loop --------------------------------------------------------------------------------------------------------------------------------------------
  const loop = createLoop({ raf: clock.raf, caf: clock.caf, render: (t) => frame(t), hidden: clock.hidden, reduced: clock.reduced });
  let movedAt = 0;
  /** The camera's x, y and zoom of the last frame, and when they last changed (the ring is asked after SETTLE_MS of rest, Z5). */
  let viewSig = "";
  let viewMovedAt = -Infinity;
  let lastFailsKey = "";
  /** @type {unknown} */
  let lastFailsPlan = null;

  // --- the ground and the light tiles ----------------------------------------------------------------------------------------------------------------------
  /** @typedef {{ el: HTMLElement, canvas: HTMLCanvasElement | null, tx: number, ty: number, m: number, side: number }} Tile */
  /** @type {Map<string, Tile>} the tiles attached: the live view's at the placed level's mip, and (while moving) the cached ones of the destination and the ones still shown from before */
  const tiles = new Map();
  /** @type {Map<string, Tile>} the previous level's tiles, scaled, shown over the new ones until they are painted (8.3: no blank ground, M1) */
  const under = new Map();
  /** @type {Map<string, HTMLCanvasElement>} the tiles' canvases kept past their attachment (the store's, M2) */
  const kept = store.tiles;
  /** @type {Map<string, { el: HTMLElement, canvas: HTMLCanvasElement, tx: number, ty: number, side: number, drawn: boolean, rgb: readonly number[] }>} the light tiles, by `side:tx,ty`; `rgb` is the colour of the hour a tile was painted for */
  const lightTiles = new Map();
  /** The tile jobs in the air, by tile key (CITY-LOOK Z4): the service's job id, to cancel it, and whether its picture has come back (then only the upload is left). @type {Map<string, { id: number | null, resolved: boolean }>} */
  const jobs = new Map();
  /** How many times each key failed (a throw, a rejection) since the plan, the dress or the placed level changed: at two it is not asked again (Z3). @type {Map<string, number>} */
  const fails = new Map();
  /** The 1/2 tiles to make on the main thread from their four kept 1:1 children, by key (Z6): they are never asked from the Worker. @type {Map<string, { tx: number, ty: number }>} */
  const halves = new Map();
  /** When each kept tile was last used, in uses: the least recently used goes first when the budget is over (Z7). @type {Map<string, number>} */
  const used = new Map();
  let usedTick = 0;
  /** @type {{ step: () => boolean, done: () => void }[]} the uploads left, each a strip step (true while strips remain) and what to do when it is in */
  const uploads = [];
  /** The bitmaps being decoded (`createImageBitmap`), which are uploads still to come. */
  let decoding = 0;
  /** The canvases tiles, halves, light tiles and facades are made on (Z10). */
  const pool = createPool();
  const dressed = () => model.dress;

  /**
   * Whether tiles can be uploaded as bitmaps (Z10): the page has `createImageBitmap` and a `bitmaprenderer` context, and a bitmap drawn by `transferFromImageBitmap` can be read back through
   * `drawImage` into a 2d canvas (the 1/2 tiles are made that way, Z6). Probed once, when the world is made; the answer comes a moment later, and until then (and wherever it fails) the strips are used.
   */
  function probeBitmaps() {
    if (typeof createImageBitmap !== "function" || typeof ImageData === "undefined" || typeof document.createElement !== "function") return;
    try {
      const probe = document.createElement("canvas");
      const ctx = /** @type {any} */ (typeof probe.getContext === "function" ? probe.getContext("bitmaprenderer") : null);
      if (!ctx || typeof ctx.transferFromImageBitmap !== "function") return;
      createImageBitmap(new ImageData(new Uint8ClampedArray([255, 0, 0, 255]), 1, 1)).then((bitmap) => {
        ctx.transferFromImageBitmap(bitmap);
        const back = document.createElement("canvas");
        back.width = 1;
        back.height = 1;
        const g = back.getContext("2d");
        if (!g) return;
        g.drawImage(probe, 0, 0);
        const px = g.getImageData(0, 0, 1, 1).data;
        pool.bitmap = px[0] > 200 && px[3] > 200;
      }).catch(() => {});
    } catch {
      // no bitmap path on this page: the strips
    }
  }
  probeBitmaps();

  /** Make the tile's element. @param {number} tx @param {number} ty @param {number} m @param {number} side @returns {Tile} */
  function tileBox(tx, ty, m, side) {
    const box = h("div", { class: "wb-scr-02-tile", "data-mip": String(m) });
    box.style.setProperty("background-color", painter.fallbacks.yard());
    return { el: box, canvas: null, tx, ty, m, side };
  }

  /** The tile's key: the plan's blocks, lots and buildings that meet its window, the dress, the tile and the mip (M10). @param {number} tx @param {number} ty @param {number} m */
  const tileKey = (tx, ty, m) => (plan ? painter.keys.tile(plan, dressed(), tx, ty, m) : `${tx},${ty},${m}`);

  /** Mark a kept tile as used now. @param {string} key */
  const touch = (key) => { used.set(key, ++usedTick); };

  /** The bytes the kept tiles and the pool's free canvases hold. */
  const bytesHeld = () => { let n = pool.bytes; for (const c of kept.values()) n += c.width * c.height * 4; return n; };

  /** The camera's last rest while its home target was the whole city (the overview), kept for Z7. @type {{ x: number, y: number, zoom: number } | null} */
  let overviewAt = null;
  /** @type {{ plan: unknown, key: string, keys: Set<string> } | null} */
  let restMemo = null;
  /**
   * The keys that are never evicted on the desk, and last on the phone (Z7, ruling W2-64): the tiles of the level the city last rested at (`control.cityRest()`) and of the overview level (the camera's last rest at the city's own
   * view), each inside the view it rested with, at that level's mip. On the desk both with their ring; on the phone, whose budget cannot hold two rings, only the one the camera stands at.
   * @returns {Set<string>}
   */
  function restKeys() {
    const rests = [control.cityRest(), overviewAt].filter((r) => r && r.zoom > 0);
    const c = control.camera;
    const stands = rests.map((r) => Boolean(r) && !c.anim && c.zoom === r?.zoom && Math.abs(c.x - r.x) < 0.5 && Math.abs(c.y - r.y) < 0.5);
    const rings = stands.map((here) => (desk === "desk" || here ? 1 : 0));
    const memoKey = rests.map((r, i) => `${r && r.x}|${r && r.y}|${r && r.zoom}|${rings[i]}`).join(";") + `|${c.viewW}|${c.viewH}|${dpr()}|${dressed()}`;
    if (restMemo && restMemo.plan === plan && restMemo.key === memoKey) return restMemo.keys;
    const keys = new Set();
    restMemo = { plan, key: memoKey, keys };
    if (!plan) return keys;
    for (const [i, rest] of rests.entries()) {
      if (!rest) continue;
      const at = { x0: rest.x - c.viewW / 2 / rest.zoom, y0: rest.y - c.viewH / 2 / rest.zoom, x1: rest.x + c.viewW / 2 / rest.zoom, y1: rest.y + c.viewH / 2 / rest.zoom };
      const chunks = chunksOf(at, rest.zoom, dpr(), rings[i]);
      for (const t of chunks.tiles) keys.add(tileKey(t.tx, t.ty, chunks.m));
    }
    return keys;
  }

  /** Bring the bytes under the budget (Z7): the pool's free canvases first, then the least recently used kept tile that is not shown and not the rest level's; on the phone the rest level's that are not shown go last. */
  function shrink() {
    const budget = tileBudget ?? TILE_BUDGET[desk];
    if (bytesHeld() <= budget) return;
    const shown = new Set([...tiles.values(), ...under.values()].map((t) => t.canvas));
    let keep = restKeys();
    while (bytesHeld() > budget) {
      if (pool.shrink()) continue;
      let victim = null;
      let oldest = Infinity;
      for (const [key, canvas] of kept) {
        if (keep.has(key) || shown.has(canvas) || jobs.has(key)) continue;
        const at = used.get(key) || 0;
        if (at < oldest) { oldest = at; victim = key; }
      }
      if (victim === null) {
        // only what is shown and what is kept for the rests is left: a large screen in the phone layout cannot hold both rests' views beside its own, so the oldest of them goes too
        if (!keep.size || desk !== "phone") return;
        keep = new Set();
        continue;
      }
      const canvas = /** @type {HTMLCanvasElement} */ (kept.get(victim));
      kept.delete(victim);
      used.delete(victim);
      pool.give(canvas);
    }
  }

  /** A tile's picture is in: kept, used now, and the budget kept. @param {string} key @param {HTMLCanvasElement} canvas */
  function keepTile(key, canvas) {
    kept.set(key, canvas);
    touch(key);
    // shown before the budget is kept, so that the tile that just came is never the one that goes
    if (tiles.get(key)) showTile(key);
    shrink();
  }

  /**
   * Upload a picture (a job's answer) and call `done(canvas)` in the frame its last strip, or its bitmap, is in. Tiles go by the bitmap path when the page supports it (`createImageBitmap`
   * of the picture off the frame, then `transferFromImageBitmap` on a pooled `bitmaprenderer` canvas in the next frame); everything else, and a page without support, by strips of a
   * pooled 2d canvas within the frame's budget (Z10).
   * @param {Pixels} px @param {boolean} asBitmap @param {(canvas: HTMLCanvasElement) => void} done
   */
  function upload(px, asBitmap, done) {
    const strips = () => {
      const canvas = pool.take("2d", px.w, px.h);
      uploads.push({ step: uploader(canvas, px, pool.ctxOf(canvas)), done: () => done(canvas) });
    };
    if (!asBitmap || !pool.bitmap) { strips(); return; }
    decoding += 1;
    createImageBitmap(new ImageData(px.data, px.w, px.h)).then((bitmap) => {
      decoding -= 1;
      if (disposed) { if (typeof bitmap.close === "function") bitmap.close(); return; }
      /** @type {HTMLCanvasElement | null} */
      let canvas = null;
      uploads.push({
        step: () => {
          canvas = pool.take("bitmaprenderer", px.w, px.h);
          const ctx = pool.ctxOf(canvas);
          if (ctx && typeof ctx.transferFromImageBitmap === "function") ctx.transferFromImageBitmap(bitmap);
          return false;
        },
        done: () => done(/** @type {HTMLCanvasElement} */ (canvas)),
      });
      loop.requestRender();
    }, () => {
      decoding -= 1;
      if (disposed) return;
      strips();
      loop.requestRender();
    });
  }

  /**
   * Ask for a ground or low tile's picture, once (Z3). A painter that throws on the spot resets the tile and never aborts the frame; a key that failed twice is not asked again until the plan,
   * the dress or the placed level changes. A 1/2 tile whose four 1:1 children are kept is made from them and never asked from the Worker (Z6).
   * @param {string} key @param {number} tx @param {number} ty @param {number} m @param {number} priority
   */
  function askTile(key, tx, ty, m, priority) {
    if (!plan || kept.has(key) || jobs.has(key) || halves.has(key)) return;
    if ((fails.get(key) || 0) >= 2) return;
    if (m === 0.5 && halfFromCache(key, tx, ty)) return;
    const spec = { plan, dress: dressed(), tx, ty };
    /** @type {Promise<Pixels | null> & { id?: number }} */
    let job;
    try {
      job = m >= 0.5 ? painter.ground({ ...spec, m: /** @type {1 | 0.5} */ (m) }, priority) : painter.low({ ...spec, m }, priority);
    } catch {
      fails.set(key, (fails.get(key) || 0) + 1);
      return;
    }
    const jid = job.id;
    const entry = { id: typeof jid === "number" ? jid : null, resolved: false };
    jobs.set(key, entry);
    job.then((px) => {
      entry.resolved = true;
      // a cancelled job (the camera left it behind) answers null; its key is free to be asked again
      if (!px || disposed) { if (jobs.get(key) === entry) jobs.delete(key); return; }
      upload(px, true, (canvas) => {
        if (jobs.get(key) === entry) jobs.delete(key);
        keepTile(key, canvas);
        if (tiles.get(key)) showTile(key);
        loop.requestRender();
      });
      // the upload waits for a frame, and one asked alone at rest may answer when none is due
      loop.requestRender();
    }, () => {
      if (jobs.get(key) !== entry) return;
      jobs.delete(key);
      fails.set(key, (fails.get(key) || 0) + 1);
    });
  }

  /** Cancel every tile job that has not come back and is not in `allowed` (Z4): what the camera left behind is never painted. @param {Set<string>} allowed */
  function cancelJobs(allowed) {
    for (const [key, entry] of jobs) {
      if (entry.resolved || allowed.has(key)) continue;
      jobs.delete(key);
      if (entry.id !== null && typeof service.cancel === "function") service.cancel(entry.id);
    }
  }

  /**
   * A 1/2 tile `(tx, ty)` has the 1:1 children `(2tx + i, 2ty + j)`: when all four are kept it is queued to be made from them (Z6) and this is true.
   * @param {string} key @param {number} tx @param {number} ty
   */
  function halfFromCache(key, tx, ty) {
    if (halves.has(key)) return true;
    for (let j = 0; j < 2; j++) for (let i = 0; i < 2; i++) if (!kept.has(tileKey(2 * tx + i, 2 * ty + j, 1))) return false;
    halves.set(key, { tx, ty });
    return true;
  }

  /**
   * Make one queued 1/2 tile from its four kept children, `drawImage` of each into a quarter of a pooled 2d canvas (Z6), at most one a frame, a move included; the scaled children show
   * until then. Returns whether one was made.
   */
  function makeHalf() {
    for (const [key, at] of halves) {
      halves.delete(key);
      if (kept.has(key)) continue;
      /** @type {HTMLCanvasElement[]} */
      const kids = [];
      for (let j = 0; j < 2; j++) for (let i = 0; i < 2; i++) { const c = kept.get(tileKey(2 * at.tx + i, 2 * at.ty + j, 1)); if (c && c.width === TILE_SIDE) kids.push(c); }
      // a child left since it was queued: the next sync asks the Worker for the tile (the cold path)
      if (kids.length < 4) continue;
      const canvas = pool.take("2d", TILE_SIDE, TILE_SIDE);
      const ctx = /** @type {any} */ (pool.ctxOf(canvas));
      if (!ctx) { pool.give(canvas); continue; }
      ctx.imageSmoothingEnabled = true;
      ctx.imageSmoothingQuality = "high";
      kids.forEach((kid, n) => { ctx.drawImage(kid, 0, 0, TILE_SIDE, TILE_SIDE, (TILE_SIDE / 2) * (n % 2), (TILE_SIDE / 2) * Math.floor(n / 2), TILE_SIDE / 2, TILE_SIDE / 2); });
      for (let j = 0; j < 2; j++) for (let i = 0; i < 2; i++) touch(tileKey(2 * at.tx + i, 2 * at.ty + j, 1));
      keepTile(key, canvas);
      if (tiles.get(key)) showTile(key);
      return true;
    }
    return false;
  }

  /** Put a tile's canvas in its box. @param {string} key */
  function showTile(key) {
    const t = tiles.get(key);
    const canvas = kept.get(key);
    if (t && canvas && t.canvas !== canvas) {
      t.canvas = canvas;
      t.el.replaceChildren(canvas);
      // a painted tile stands over an unpainted one and over the previous level's, finer over coarser; the ground layer is a stacking context of its own (its rule's
      // `isolation: isolate`), so this z-index orders the tiles among themselves and never lifts one over the light tiles or a building's container
      t.el.style.setProperty("z-index", String(2 + Math.max(0, 5 + Math.round(Math.log2(t.m)))));
    }
  }

  /** The level the world will rest at: the running move's end, else the placed one. */
  const endLevel = () => { const at = control.camera.anim; return at ? at.tz : p; };

  /** The view a camera at the world point `(x, y)` and the level `z` shows, in world px. @param {number} x @param {number} y @param {number} z */
  const viewAt = (x, y, z) => { const c = control.camera; return { x0: x - c.viewW / 2 / z, y0: y - c.viewH / 2 / z, x1: x + c.viewW / 2 / z, y1: y + c.viewH / 2 / z }; };

  /** The view the camera will rest at: the running move's end (held to the bounds), else the present one. */
  function restView() {
    const c = control.camera;
    const a = c.anim;
    if (!a) return viewAt(c.x, c.y, c.zoom);
    const at = c.clampedAt(a.tx, a.ty, a.tz);
    return viewAt(at.x, at.y, a.tz);
  }

  /** How many world px² of a footprint or a tile a view shows. @param {{ x: number, y: number, w: number, h: number }} b @param {{ x0: number, y0: number, x1: number, y1: number }} v */
  const areaIn = (b, v) => Math.max(0, Math.min(b.x + b.w, v.x1) - Math.max(b.x, v.x0)) * Math.max(0, Math.min(b.y + b.h, v.y1) - Math.max(b.y, v.y0));

  /** The view in world px: the whole element, and the free area. @returns {{ view: { x0: number, y0: number, x1: number, y1: number }, free: { x0: number, y0: number, x1: number, y1: number } }} */
  function views() {
    const c = control.camera;
    const z = c.zoom;
    const x0 = c.x - c.viewW / 2 / z;
    const y0 = c.y - c.viewH / 2 / z;
    const view = { x0, y0, x1: c.x + c.viewW / 2 / z, y1: c.y + c.viewH / 2 / z };
    const free = { x0: c.x + (-c.viewW / 2 + c.insets.left) / z, y0: c.y + (-c.viewH / 2 + c.insets.top) / z, x1: c.x + (c.viewW / 2 - c.insets.right) / z, y1: c.y + (c.viewH / 2 - c.insets.bottom) / z };
    return { view, free };
  }

  /** What the backs were last placed for. */
  let backAt = "";
  /**
   * The two backs cover the whole city and a little around it, and are placed again only with the plan, the placed level or the view's size. They never follow the view: the camera is written at once
   * while the world draws at 30 frames a second in the rest after a pan, so a back placed for the view comes a frame late.
   */
  function placeBacks() {
    const c = control.camera;
    const e = control.bounds();
    const lo = c.lowest();
    const mx = c.viewW / lo / 4;
    const my = c.viewH / lo / 4;
    const key = `${p}|${e.x}|${e.y}|${e.w}|${e.h}|${mx}|${my}`;
    if (key === backAt) return;
    backAt = key;
    for (const back of [lawnBack, lightBack]) {
      back.style.setProperty("left", `${(e.x - mx) * p}px`);
      back.style.setProperty("top", `${(e.y - my) * p}px`);
      back.style.setProperty("width", `${(e.w + 2 * mx) * p}px`);
      back.style.setProperty("height", `${(e.h + 2 * my) * p}px`);
    }
  }

  /** The box of a tile in world px. @param {Tile} t */
  const boxOfTile = (t) => ({ x: t.tx * t.side, y: t.ty * t.side, w: t.side, h: t.side });

  /** Place a tile's element at the placed level, when it is not placed at it. @param {Tile} t @param {boolean} [styled] the mip's class too */
  function placeTile(t, styled = true) {
    if (t.el.getAttribute("data-p") === String(p)) return;
    t.el.style.setProperty("left", `${t.tx * t.side * p}px`);
    t.el.style.setProperty("top", `${t.ty * t.side * p}px`);
    t.el.style.setProperty("width", `${t.side * p}px`);
    t.el.style.setProperty("height", `${t.side * p}px`);
    if (styled) t.el.className = `wb-scr-02-tile ${mipOf(p, dpr()).cls}`;
    t.el.setAttribute("data-p", String(p));
  }

  /**
   * The ground (CITY-LOOK Z1, Z4, Z5). The mip is the placed level's, never the live zoom's. The tiles asked are the **destination**: the view of the move's clamped target (its tx, ty and tz)
   * at the target's mip, asked once, by rank (the tiles of the buildings at least half seen, the rest, the slivers) and then nearest its centre first, and again whenever the target changes (the jobs outside the destination and what is attached are cancelled); in a pinch, the live
   * view at the placed level's mip; at rest, the live view, and its ring one tile out once the camera has rested for SETTLE_MS. No ring is asked while moving.
   * Every tile the live view meets stays attached while the camera moves (a tile that has its picture is attached the frame its upload is in, over the previous mip's tiles kept scaled), and
   * where neither exists the lawn colour shows: no part of the view a tile covered is uncovered before rest. At rest the tiles of other mips give way to the live view's, and stay,
   * scaled, until the new ones are painted.
   * @param {{ x0: number, y0: number, x1: number, y1: number }} view @param {number} restMs how long the view has stood still
   * @returns {boolean} whether the ring waits for the rest to be long enough (the frames must go on)
   */
  function syncTiles(view, restMs) {
    if (!plan) { groundLayer.replaceChildren(); tiles.clear(); under.clear(); cancelJobs(new Set()); halves.clear(); return false; }
    const cam = control.camera;
    const gesture = cam.animating || cam.freeZoom;
    const ratio = dpr();
    const here = chunksOf(view, p, ratio, 0);
    const ahead = cam.anim ? restView() : view;
    const dest = cam.anim ? chunksOf(ahead, cam.anim.tz, ratio, 0) : here;
    const centre = { x: (ahead.x0 + ahead.x1) / 2, y: (ahead.y0 + ahead.y1) / 2 };
    const viewBox = { x: view.x0, y: view.y0, w: view.x1 - view.x0, h: view.y1 - view.y0 };
    /** @type {Set<string>} the keys the jobs in the air are allowed to be for */
    const allowed = new Set();

    // ask: the destination's tiles that are not kept: those that meet a building at least half in the view, then the rest, then the slivers, each nearest the target's centre first
    const wanted = [];
    for (const s of dest.tiles) {
      const key = tileKey(s.tx, s.ty, dest.m);
      allowed.add(key);
      if (kept.has(key)) touch(key);
      else wanted.push({ s, key });
    }
    if (wanted.length) {
      const side = dest.side;
      const run = plan.buildings.filter((f) => areaIn(f, ahead) >= OVERVIEW_SEEN * f.w * f.h);
      /** @param {{ tx: number, ty: number }} s */
      const rank = (s) => {
        const box = { x: s.tx * side, y: s.ty * side, w: side, h: side };
        if (run.some((f) => areaIn(f, { x0: box.x, y0: box.y, x1: box.x + side, y1: box.y + side }) > 0)) return 0;
        return areaIn(box, ahead) < SLIVER * side * side ? 2 : 1;
      };
      const far = (/** @type {{ tx: number, ty: number }} */ s) => Math.hypot((s.tx + 0.5) * side - centre.x, (s.ty + 0.5) * side - centre.y);
      wanted.sort((q, r) => rank(q.s) - rank(r.s) || far(q.s) - far(r.s));
      wanted.forEach((e, order) => askTile(e.key, e.s.tx, e.s.ty, dest.m, order));
    }
    // the ring, at rest and only after SETTLE_MS: asked and kept, never attached until the view reaches it
    let ringWait = false;
    let ringAsked = 0;
    if (!gesture) {
      // at rest with the whole city as the home target: this view is the overview, whose tiles Z7 keeps
      const home = control.home();
      if (home && home.kind === "city") overviewAt = { x: cam.x, y: cam.y, zoom: cam.zoom };
      const ring = chunksOf(view, p, ratio, 1);
      const inner = here;
      const side = ring.side;
      /** @type {{ s: { tx: number, ty: number }, key: string }[]} */
      const outer = [];
      for (const s of ring.tiles) {
        if (s.tx >= inner.tx0 && s.tx <= inner.tx1 && s.ty >= inner.ty0 && s.ty <= inner.ty1) continue;
        const key = tileKey(s.tx, s.ty, ring.m);
        allowed.add(key);
        if (kept.has(key)) touch(key);
        else outer.push({ s, key });
      }
      // the view's tiles are used after its ring: on the way to another level and back, what goes first under the budget is the ring, not what the person was looking at
      for (const s of inner.tiles) {
        const key = tileKey(s.tx, s.ty, ring.m);
        if (kept.has(key)) touch(key);
      }
      if (outer.length) {
        if (restMs >= SETTLE_MS) {
          outer.sort((q, r) => Math.hypot((q.s.tx + 0.5) * side - centre.x, (q.s.ty + 0.5) * side - centre.y) - Math.hypot((r.s.tx + 0.5) * side - centre.x, (r.s.ty + 0.5) * side - centre.y));
          // only what the budget holds beside what is pinned (the view, the tiles shown, the rest levels' and the ring already kept): a ring that does not fit would evict itself and be asked again, for ever
          const budget = tileBudget ?? TILE_BUDGET[desk];
          const shown = new Set([...tiles.values(), ...under.values()].map((t) => t.canvas));
          const rests = restKeys();
          let pinned = jobs.size * TILE_SIDE * TILE_SIDE * 4;
          for (const [k, c] of kept) if (allowed.has(k) || rests.has(k) || shown.has(c)) pinned += c.width * c.height * 4;
          const room = Math.floor((budget - pinned) / (TILE_SIDE * TILE_SIDE * 4));
          outer.slice(0, Math.max(0, room)).forEach((e, order) => { ringAsked += 1; askTile(e.key, e.s.tx, e.s.ty, ring.m, order + 100); });
        } else ringWait = true;
      }
      // a pointer held down is a gesture to the painting ahead: letting it go asks for a frame
      if (!wanted.length && !ringAsked && !held.size && p >= zInt(desk)) {
        if (restMs >= SETTLE_MS) paintAhead(allowed);
        else ringWait = true;   // the frames go on until the rest is long enough
      }
    }

    // attach: the live view's tiles at the placed mip (at rest even where no picture has come: the flat colour), and, while moving, only those that have their picture
    /** @type {Set<string>} */
    const live = new Set();
    /** @param {typeof here} set @param {boolean} onlyMet */
    const attach = (set, onlyMet) => {
      for (const s of set.tiles) {
        const key = tileKey(s.tx, s.ty, set.m);
        if (!onlyMet) live.add(key);
        let t = tiles.get(key);
        if (!t) {
          const painted = kept.has(key);
          if (!painted && gesture) continue;
          if (onlyMet && !meets({ x: s.tx * set.side, y: s.ty * set.side, w: set.side, h: set.side }, viewBox)) continue;
          const old = under.get(key);
          if (old) { old.el.remove(); under.delete(key); }
          t = tileBox(s.tx, s.ty, set.m, set.side);
          tiles.set(key, t);
          groundLayer.append(t.el);
        }
        if (kept.has(key)) showTile(key);
        placeTile(t);
      }
    };
    attach(here, false);
    if (dest !== here) attach(dest, true);
    for (const [key, t] of tiles) {
      if (live.has(key)) continue;
      if (gesture) {
        // while moving a tile stays while the live view meets it
        if (!meets(boxOfTile(t), viewBox)) { t.el.remove(); tiles.delete(key); } else placeTile(t);
        continue;
      }
      // at rest the live view's tiles are the picture: a painted one that gave way stays, scaled, over the new ones until they are painted
      tiles.delete(key);
      if (t.canvas) { under.set(key, t); t.el.style.setProperty("z-index", "1"); } else t.el.remove();
    }
    for (const [key, u] of under) {
      const box = boxOfTile(u);
      const covers = [...tiles.values()].filter((t) => meets(box, boxOfTile(t)));
      // one that nothing covers yet waits for the rest (the destination's tiles may only be on their way); one out of sight, or covered by painted tiles, goes
      if (!meets(box, viewBox) || (covers.length > 0 ? covers.every((t) => t.canvas) : !gesture)) { u.el.remove(); under.delete(key); continue; }
      placeTile(u, false);
    }
    for (const key of tiles.keys()) allowed.add(key);
    for (const key of under.keys()) allowed.add(key);
    cancelJobs(allowed);
    for (const key of halves.keys()) if (!allowed.has(key)) halves.delete(key);
    return ringWait;
  }

  /**
   * From inside a building, at rest and with the view and its ring in: the overview's own tiles, so that the way out finds them painted. One job at a time, behind
   * every other: a move of the person cancels it (it is no longer allowed) and a hidden tab, which draws no frame, asks no other. Only what the budget holds beside
   * what is pinned.
   * @param {Set<string>} allowed the keys the jobs and the kept tiles are pinned by; the overview's join them
   */
  function paintAhead(allowed) {
    const cam = control.camera;
    const lo = cam.lowest();
    // none where the page's own thread paints (a Worker that failed, or none to be had): nothing is painted there before it is needed
    if (lo >= p || /** @type {{ paced?: boolean }} */ (service).paced) return;
    const r = /** @type {Box} */ (frameOf({ kind: "city" }));
    const to = cam.centerFor(r.x + r.w / 2, r.y + r.h / 2, lo);
    const at = cam.clampedAt(to.x, to.y, lo);
    const far = chunksOf(viewAt(at.x, at.y, lo), lo, dpr(), 0);
    /** @type {{ s: { tx: number, ty: number }, key: string } | null} */
    let next = null;
    let flying = false;
    for (const s of far.tiles) {
      const key = tileKey(s.tx, s.ty, far.m);
      allowed.add(key);
      if (jobs.has(key)) flying = true;
      else if (!next && !kept.has(key) && !halves.has(key) && (fails.get(key) || 0) < 2) next = { s, key };
    }
    if (!next || flying) return;
    const rests = restKeys();
    const shown = new Set([...tiles.values(), ...under.values()].map((t) => t.canvas));
    let pinned = (jobs.size + 1) * TILE_SIDE * TILE_SIDE * 4;
    for (const [k, c] of kept) if (allowed.has(k) || rests.has(k) || shown.has(c)) pinned += c.width * c.height * 4;
    if (pinned > (tileBudget ?? TILE_BUDGET[desk])) return;
    askTile(next.key, next.s.tx, next.s.ty, far.m, IDLE_PRIORITY);
    // one made from its kept children has no job whose answer would draw the next frame
    if (halves.has(next.key)) loop.requestRender();
  }

  // --- the light tiles (3.4, 6.8) ----------------------------------------------------------------------------------------------------------------------------
  /** The world px a light tile covers at the live mip: its canvas stays 512 px. */
  const lightSide = () => LIGHT_TILE / mipOf(p, dpr()).m;
  /** @type {Set<string>} the light tiles to repaint */
  const stale = new Set();
  let lastNeutral = true;
  let lightBackColour = "";
  let lastSceneKey = "";

  /** The pavement's glow under each lit ground-storey window of the facades that are shown (3.6, 6.8), in world px. @returns {any[]} */
  function glowsOf() {
    /** @type {any[]} */
    const glows = [];
    const night = ambient().night;
    if (night < 0.12) return glows;
    const k = Math.min(1, (night - 0.12) / 0.5);
    for (const [id, m] of mountedOf) {
      const f = footOf(id);
      const data = model.facades[id];
      if (!f || !data || m.facade.hidden) continue;
      const door = [data.geo.doorX - 14, data.geo.doorX + data.geo.doorW + 14];
      for (const bay of data.nightBays) {
        const x = bay * data.geo.bay + 6;
        if (x + 52 > door[0] && x < door[1]) continue;
        glows.push({ rgb: [255, 214, 140], size: 64, cx: f.x + x + 26, cy: f.y + f.h + 16, w: 96, h: 30, alpha: 0.35 * k });
      }
    }
    return glows;
  }

  /** The scene of the outside light: the ambient, the street lamps and the windows' spill of the mounted interiors, in world px. */
  function lightScene() {
    /** @type {any[]} */
    const spill = [];
    for (const [id, m] of mountedOf) {
      const f = footOf(id);
      if (!f || !m.interior || m.hidden) continue;
      for (const hl of m.interior.spill()) spill.push({ ...hl, cx: hl.cx + f.x, cy: hl.cy + f.y });
    }
    return { ambient: ambient(), lamps: /** @type {{ x: number, y: number }[]} */ ([]), spill, glows: glowsOf() };
  }

  /** Attach, place and detach the light tiles the view meets, every frame (cheap style writes, M3); a new tile waits to be drawn, and is made only at rest, from the pool (Z11). @param {{ x0: number, y0: number, x1: number, y1: number }} view @param {boolean} atRest */
  function placeLight(view, atRest) {
    const neutral = isNeutral(ambient());
    lightLayer.hidden = neutral;
    if (lastNeutral && !neutral) lightDirty = true;
    lastNeutral = neutral;
    if (!plan || neutral) return;
    const dark = rgbCss(ambient().outside);
    if (dark !== lightBackColour) { lightBackColour = dark; lightBack.style.setProperty("background-color", dark); }
    const out = ambient().outside;
    const side = lightSide();
    const x0 = Math.floor(view.x0 / side);
    const x1 = Math.floor(view.x1 / side);
    const y0 = Math.floor(view.y0 / side);
    const y1 = Math.floor(view.y1 / side);
    const wanted = new Set();
    for (let ty = y0; ty <= y1; ty++) {
      for (let tx = x0; tx <= x1; tx++) {
        const key = `${side}:${tx},${ty}`;
        wanted.add(key);
        if (lightTiles.has(key) || !atRest) continue;
        const canvas = pool.take("2d", LIGHT_PX, LIGHT_PX);
        const box = h("div", { class: "wb-scr-02-light" }, canvas);
        lightLayer.append(box);
        lightTiles.set(key, { el: box, canvas, tx, ty, side, drawn: false, rgb: out });
        stale.add(key);
      }
    }
    // a tile of another mip stays, scaled, until the new ones are drawn (while moving none is made, so they all stay while the view meets them)
    const settled = [...lightTiles].filter(([k, t]) => t.side === side && wanted.has(k)).every(([, t]) => t.drawn);
    for (const [key, t] of lightTiles) {
      const keepIt = wanted.has(key) || (t.side !== side && (!atRest || !settled) && meets({ x: t.tx * t.side, y: t.ty * t.side, w: t.side, h: t.side }, { x: view.x0, y: view.y0, w: view.x1 - view.x0, h: view.y1 - view.y0 }));
      if (!keepIt) { t.el.remove(); pool.give(t.canvas); lightTiles.delete(key); stale.delete(key); continue; }
      // only a tile painted for this hour is seen (a pooled canvas holds an old picture until then); the back's flat colour stands where none is
      t.el.classList.toggle("is-lit", t.drawn && t.rgb.every((v, i) => Math.abs(v - out[i]) <= LIGHT_STEP));
      if (t.el.getAttribute("data-p") !== String(p)) {
        t.el.style.setProperty("left", `${t.tx * t.side * p}px`);
        t.el.style.setProperty("top", `${t.ty * t.side * p}px`);
        t.el.style.setProperty("width", `${t.side * p}px`);
        t.el.style.setProperty("height", `${t.side * p}px`);
        t.el.setAttribute("data-p", String(p));
      }
    }
  }

  /**
   * Repaint one light tile that is out of date, on the main thread with `drawLightMap`: the nearest the centre first. Only at rest, and never while the light is still changing (the next step would
   * put the tile out again: the back's colour and the facades' tint carry the change). Returns whether more wait.
   */
  function paintLight() {
    if (!plan || lightLayer.hidden) return false;
    if (lights.state().busy) return true;
    const scene = lightScene();
    const sceneKey = scene.ambient.night >= 0.12 ? JSON.stringify([scene.spill, scene.glows]) : "";
    if (sceneKey !== lastSceneKey) { lastSceneKey = sceneKey; lightDirty = true; }
    if (lightDirty) { for (const [key, t] of lightTiles) if (t.side === lightSide()) stale.add(key); lightDirty = false; }
    const next = [...stale].find((key) => lightTiles.has(key));
    if (!next) return false;
    const t = /** @type {NonNullable<ReturnType<typeof lightTiles.get>>} */ (lightTiles.get(next));
    const at = { x: t.tx * t.side, y: t.ty * t.side, w: t.side, h: t.side };
    const lit = scene.ambient.night >= 0.12;
    // lamps never placed before are placed first, over as many frames as they need, and the tile is drawn in the frame after: until then the hour's flat colour stands in its place
    const from = clock.now();
    let placed = false;
    const more = () => clock.now() - from < LAMPS_MS && (placed = true);
    if (lit && (!painter.lampsReady(/** @type {Plan} */ (plan), dressed(), at, more) || placed)) return true;
    stale.delete(next);
    const ctx = pool.ctxOf(t.canvas) || contextOf(t.canvas);
    if (ctx) drawLightMap(ctx, paintLightTile({ ...scene, lamps: lit ? painter.lamps(/** @type {Plan} */ (plan), dressed(), at) : [], fires: lit ? painter.fires(/** @type {Plan} */ (plan), dressed(), at) : [] }, at), LIGHT_PX / t.side);
    // the halos come up over the back, whose colour the tile's own ground is; over a tile of another level that still shows, they are there at once
    const over = [...lightTiles.values()].some((o) => o !== t && o.side !== t.side && o.drawn && meets({ x: o.tx * o.side, y: o.ty * o.side, w: o.side, h: o.side }, { x: t.tx * t.side, y: t.ty * t.side, w: t.side, h: t.side }));
    if (!t.drawn) t.el.classList.toggle("is-over", over);
    t.drawn = true;
    t.rgb = scene.ambient.outside;
    t.el.classList.add("is-lit");
    return stale.size > 0;
  }

  // --- the buildings ---------------------------------------------------------------------------------------------------------------------------------------
  /**
   * @typedef {{ id: string, box: HTMLElement, facade: HTMLElement, canvas: HTMLCanvasElement | null, facadeKey: string, asked: string, interior: ReturnType<typeof createInterior> | null,
   *   lit: number[], key: string, ready: boolean, readyAt: number, asleep: boolean, hidden: boolean, wrap: HTMLElement | null, drawnKey: string, r: number, shown: boolean, tint: HTMLCanvasElement, tintKey: string, waited: number, q: number, jobId?: number | null }} Mounted
   */
  /** @type {Map<string, Mounted>} every building with a container, mounted or not */
  const mountedOf = new Map();
  /** @type {string[]} the ids last wanted, most recent first (7.3) */
  let recent = [];
  /** @type {Set<string>} the interiors whose pictures are asked for */
  const asked = new Set();
  /** The pictures of an interior, from the picture caches. @param {string | null} dress @param {{ key: string }} pl */
  const pictureKey = (dress, pl) => painter.keys.interior(dress, pl);

  /** @param {string} id */
  function container(id) {
    let m = mountedOf.get(id);
    if (m) return m;
    const box = h("div", { class: "wb-scr-02-bld", "data-project": id });
    const facade = h("div", { class: "wb-scr-02-facade", "aria-hidden": "true" });
    const tint = /** @type {HTMLCanvasElement} */ (h("canvas", { class: "wb-scr-02-tint", "aria-hidden": "true" }));
    box.append(facade, tint);
    m = { id, box, facade, canvas: null, facadeKey: "", asked: "", lit: [], interior: null, key: "", ready: false, readyAt: 0, asleep: true, hidden: true, wrap: null, drawnKey: "", r: 0, shown: true, tint, tintKey: "", waited: 0, q: 1 };
    mountedOf.set(id, m);
    return m;
  }

  /** The facade's picture, asked for at the mip of the live level and drawn when it comes; a picture kept in the store (a visit back) is shown at once. @param {Mounted} m @param {Footprint} f @param {number} priority */
  function facadeOf(m, f, priority) {
    const data = model.facades[f.id];
    if (!data) return;
    // lit windows are painted lit at night (3.6); by day none. `nightBays` is the rule of every building, ready or not (W2-100)
    const lit = ambient().night >= 0.12 ? data.nightBays : [];
    // while a move runs, the mip of its end: the picture is there when the camera rests (CITY-LOOK Z12)
    const mip = mipOf(endLevel(), dpr()).m;
    const spec = { dress: dressed(), id: f.id, seed: data.seed, lit, w: f.w, floors: data.floors, m: mip, x: f.x, y: f.y };
    const key = painter.keys.facade(spec);
    if (key === m.asked) return;
    // a facade job the new key supersedes is cancelled, whether the new picture is shown already, kept, or still to be asked (CITY-LOOK Z4)
    if (typeof m.jobId === "number" && typeof service.cancel === "function") service.cancel(m.jobId);
    m.jobId = null;
    if (key === m.facadeKey) { m.asked = key; return; }
    const have = store.facades.get(key);
    if (have && have.width > 0) {
      m.asked = key;
      m.canvas = have;
      m.facadeKey = key;
      m.lit = lit;
      m.facade.replaceChildren(have);
      m.facade.style.setProperty("background", "");
      return;
    }
    // as a tile's key: one that failed twice is not asked again until the plan, the dress or the placed level changes
    if ((fails.get(`facade|${key}`) || 0) >= 2) return;
    m.asked = key;
    const job = painter.facade({ ...spec, entranceX: undefined }, priority);
    const jid = /** @type {any} */ (job).id;
    m.jobId = typeof jid === "number" ? jid : null;
    job.then((px) => {
      if (!px || disposed || m.asked !== key) return;
      upload(px, false, (canvas) => {
        if (m.asked !== key) { free(canvas); return; }
        store.facades.delete(key);
        store.facades.set(key, canvas);
        m.canvas = canvas;
        m.facadeKey = key;
        m.lit = lit;
        loop.requestRender();
        m.facade.replaceChildren(canvas);
        // the picture is opaque, so the colours shown while it was not painted are cleared and none can show through (8.2)
        m.facade.style.setProperty("background", "");
        // the facades kept past the ones shown: the oldest is freed
        if (store.facades.size > mountedOf.size + FACADE_MARGIN) {
          const shown = new Set([...mountedOf.values()].map((x) => x.canvas));
          for (const [k, c] of store.facades) {
            if (store.facades.size <= mountedOf.size + FACADE_MARGIN) break;
            if (shown.has(c)) continue;
            store.facades.delete(k);
            free(c);
          }
        }
      });
      loop.requestRender();
    }, () => { fails.set(`facade|${key}`, (fails.get(`facade|${key}`) || 0) + 1); if (m.asked === key) m.asked = ""; });
  }

  /**
   * The facade's night tint (6.8): the ambient's outside colour (as the ground's light tiles wear it), multiplied over the facade picture, with the rects of the windows that
   * the picture shown has lit cut out so that they stay warm (a picture painted for the day, or none yet, has none: its glass is dark like the wall). A canvas at a quarter of the facade's px, drawn again when the colour or the lit set changes; none while the ambient is neutral.
   * @param {Mounted} m @param {Footprint} f
   */
  function drawTint(m, f) {
    const data = model.facades[f.id];
    const amb = ambient();
    if (!data || isNeutral(amb)) { m.tintKey = ""; return; }
    const lit = m.lit;
    const key = `${rgbCss(amb.outside)}|${lit.join(",")}|${f.w}|${data.floors}`;
    if (key === m.tintKey) return;
    m.tintKey = key;
    const w = Math.ceil(f.w * TINT_SCALE);
    const hh = Math.ceil(data.geo.h * TINT_SCALE);
    if (m.tint.width !== w) m.tint.width = w;
    if (m.tint.height !== hh) m.tint.height = hh;
    const ctx = contextOf(m.tint);
    if (!ctx) return;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, w, hh);
    ctx.fillStyle = rgbCss(amb.outside);
    ctx.fillRect(0, 0, w, hh);
    const g = data.geo;
    ctx.setTransform(TINT_SCALE, 0, 0, TINT_SCALE, 0, 0);
    for (const bay of lit) {
      for (const top of data.storeys) ctx.clearRect(bay * g.bay + 18, top + 20, g.winW, g.winH);
      const x = bay * g.bay + 6;
      if (!(x + 52 > g.doorX - 14 && x < g.doorX + g.doorW + 14)) for (const q of g.glass) ctx.clearRect(bay * g.bay + q.x, g.ground + q.y, q.w, q.h);
    }
    ctx.setTransform(1, 0, 0, 1, 0, 0);
  }

  /** The interior's pictures and its pieces, asked once for a key; resolves into the picture cache. @param {string} id @param {{ key: string, world: BuildingWorld }} entry @param {number} priority */
  function askInterior(id, entry, priority) {
    const world = entry.world;
    if (!world.plan) return;
    const key = pictureKey(world.dress ? String(world.dress) : null, world.plan);
    if (painter.caches.interiors.get(key) || asked.has(key) || (fails.get(`interior|${key}`) || 0) >= 2) return;
    asked.add(key);
    const dress = world.dress ? String(world.dress) : null;
    Promise.all([painter.interior(dress, world.plan, priority), painter.occluders(dress, world.plan, priority)]).then(([px, occ]) => {
      asked.delete(key);
      if (!px || disposed) return;
      painter.caches.interiors.set(key, { px, pieces: occ && occ.pieces ? occ.pieces : [] });
      loop.requestRender();
    }, () => { asked.delete(key); fails.set(`interior|${key}`, (fails.get(`interior|${key}`) || 0) + 1); });
  }

  /** The painter an interior is made with: the pictures the service made, kept in the cache, never painted on the main thread. */
  const paint = Object.assign(
    (/** @type {any} */ dress, /** @type {any} */ pl) => {
      const got = painter.caches.interiors.get(pictureKey(dress ? String(dress) : null, pl));
      return got ? got.px : { w: 1, h: 1, data: new Uint8ClampedArray(4) };
    },
    {
      occluders: (/** @type {any} */ dress, /** @type {any} */ pl) => {
        const got = painter.caches.interiors.get(pictureKey(dress ? String(dress) : null, pl));
        return got ? got.pieces : [];
      },
      glass,
    },
  );

  /** Whether the interior of a building has its pictures. @param {{ key: string, world: BuildingWorld }} entry */
  function pictured(entry) {
    const world = entry.world;
    return Boolean(world.plan && painter.caches.interiors.get(pictureKey(world.dress ? String(world.dress) : null, world.plan)));
  }

  /** Make or update the interior of a building that is wanted and pictured; one `set` per frame. @param {Mounted} m @param {{ key: string, world: BuildingWorld }} entry */
  function mountInterior(m, entry) {
    if (!m.interior) {
      const id = m.id;
      const interior = createInterior({
        layout: desk, paint, handlers: hooks.interiorHandlers ? hooks.interiorHandlers(id) : {}, clock, twin: false, outside: false, start: ambient(),
        shown: () => !m.asleep,
        hooks: {
          // the one camera of the world, seen from one interior: its figures are `project/agent`, its rooms are the footprint's (6.4)
          camera: {
            following: () => followingIn(id),
            focusAgent: (agent, how) => control.focusAgent(keyOf(id, agent), how),
            focusRoom: (rect) => { const f = footOf(id); if (f) control.focusRoom({ x: f.x + rect.x, y: f.y + rect.y, w: rect.w, h: rect.h }); },
            unfollow: () => { if (followingIn(id) !== null) control.unfollow(); },
          },
          figures: { opened: (agent) => control.guard(keyOf(id, agent)) },
        },
      });
      interior.el.classList.add("wb-scr-02-int");
      m.interior = interior;
      m.wrap = interior.el;
      m.box.append(interior.el);
      // placed before it draws, so that the pieces are made once, at the zoom they stand at
      m.q = Math.max(endLevel(), 0.5);
      interior.place(p, 0, m.q);
    }
    if (m.key !== entry.key) {
      m.key = entry.key;
      m.interior.set(entry.world);
      if (model.light) lights.setClock(model.light, clock.wall ? clock.wall() : null);
      // the fade from the outside belongs to the first time an interior is shown: one already shown changes in place, or every answer that changed would flash the facade (W2-145)
      if (!m.ready) m.readyAt = clock.now();
      m.ready = true;
      m.drawnKey = entry.key;
      // the list was drawn before this interior held its world: only here is what it names there (a new world, never a frame)
      if (m.id === focus) drawTwin();
      // the drawer's agent of this project is selected as the interior comes, which follows it (REQ-8)
      if (selection && selection.project === m.id) { m.hidden = false; m.interior.select(selection.agent); }
    }
  }

  // --- the frame -------------------------------------------------------------------------------------------------------------------------------------------
  /** @type {Map<string, HTMLElement>} */
  const labelEls = new Map();
  /** The projects' names by id (CITY-LOOK 6.4), made again only for another list of projects. @type {{ of: unknown, at: Map<string, string> }} */
  let names = { of: null, at: new Map() };

  /** The names on the page as the last drawn frame chose them, and the zoom it chose them at. @type {{ zoom: number, at: Map<string, { f: Footprint, above: boolean, width: number }> }} */
  const named = { zoom: 0, at: new Map() };

  /** The view less what the panels cover (the names' free area, W2-146): the margins' gap given back above and below, the edge kept at the sides. */
  function freeArea() {
    const c = control.camera, i = c.insets;
    return { x0: i.left + LABEL_EDGE, x1: c.viewW - i.right - LABEL_EDGE, y0: Math.max(0, i.top - INSET_GAP), y1: Math.min(c.viewH, c.viewH - i.bottom + INSET_GAP) };
  }

  /**
   * Where a building's name stands on the screen now, on one of its two places: 8 px under its foot, or directly over its top (the roof in the city, the whole footprint inside, where the
   * rooms fill it). Null when the whole name does not fit there in the free area: it is never moved over its building. x is centred on the part of the building in that area.
   * @param {Footprint} f @param {number} width @param {boolean} above @returns {Box | null}
   */
  function nameBox(f, width, above) {
    const c = control.camera;
    const z = c.zoom;
    const a = freeArea();
    const top = mode === "city" ? boxOf(f).y : f.y;
    const y = above ? (top - c.y) * z + c.viewH / 2 - LABEL_H : (f.y + f.h - c.y) * z + c.viewH / 2 + BELOW;
    const left = (f.x - c.x) * z + c.viewW / 2;
    const from = Math.max(left, a.x0), to = Math.min(left + f.w * z, a.x1);
    // half a px of room for the arithmetic: a name that stands exactly on a limit is on it
    if (from >= to || width > a.x1 - a.x0 + 0.5 || y < a.y0 - 0.5 || y + LABEL_H > a.y1 + 0.5) return null;
    const x = Math.min(Math.max((from + to) / 2 - width / 2, a.x0), a.x1 - width);
    return { x, y, w: width, h: LABEL_H };
  }

  /** Write a name's place. @param {HTMLElement} label @param {Box} box @param {boolean} above */
  const placeName = (label, box, above) => { placeAt(label, Math.round(box.x + box.w / 2), Math.round(above ? box.y + LABEL_H : box.y)); };

  /**
   * The names go with the camera's layer: a pan writes the layer in its pointer event, a frame or more before the world draws. Which names are shown, and on which side, is still the drawn
   * frame's to say (`drawLabels`); a zoom changes the widths, so it waits for that frame.
   */
  function moveLabels() {
    if (named.zoom !== control.camera.zoom) return;
    for (const [id, n] of named.at) {
      const label = labelEls.get(id);
      if (!label) continue;
      const box = nameBox(n.f, n.width, n.above);
      // hidden by `visibility`: the block's own rule sets `display`, which beats the `hidden` attribute
      label.style.setProperty("visibility", box ? "" : "hidden");
      if (box) placeName(label, box, n.above);
    }
  }

  /** The labels, in screen space: culled by collision in the plan's order, the focused or pointed one first (3.2, 6.7). */
  function drawLabels() {
    named.at.clear();
    if (!plan) { labelLayer.replaceChildren(); labelEls.clear(); return; }
    const c = control.camera;
    const z = c.zoom;
    const viewBox = { x: 0, y: 0, w: c.viewW, h: c.viewH };
    const area = freeArea();
    if (names.of !== model.projects) names = { of: model.projects, at: new Map(model.projects.map((q) => [q.id, q.name])) };
    mode = labelMode(a, mode);
    const order = [...plan.buildings];
    const first = focus || pointed || focused;
    if (first) order.sort((s, u) => (u.id === first ? 1 : 0) - (s.id === first ? 1 : 0));
    /** @type {Box[]} */
    const taken = [];
    const shown = new Set();
    // the buildings' own facades on the screen: a label that would cover another building is dropped (6.5), the focused or pointed one excepted
    const onScreen = (/** @type {Box} */ b) => ({ x: (b.x - c.x) * z + c.viewW / 2, y: (b.y - c.y) * z + c.viewH / 2, w: b.w * z, h: b.h * z });
    const feet = new Map(plan.buildings.map((f) => [f.id, onScreen(f)]));
    const walls = new Map(plan.buildings.map((f) => [f.id, onScreen(boxOf(f))]));
    for (const f of order) {
      const foot = /** @type {Box} */ (feet.get(f.id));
      // a building wholly off the screen has no name; one on it has a name while one of its two places is free (W2-146)
      if (!meets(foot, viewBox)) continue;
      const name = names.at.get(f.id) ?? f.id;
      // the width is the name's, capped by the building's width on the screen (72 at the least) and by the clamp, and never wider than the free area; the rest is an ellipsis (CSS)
      const width = Math.min(area.x1 - area.x0, LABEL_W.max, Math.max(LABEL_W.min, Math.min(name.length * 8 + 36, f.w * z - 2 * CORNER_W)));
      const top = mode === "city";
      // the side the mode asks for, then the other: the first where the name covers no other facade and no other name. With no such side at its width, both again at the
      // narrowest (CC: neighbours stand close, and a short name may stand where the whole one reaches over one)
      /** @type {{ above: boolean, box: Box, width: number } | null} */
      let put = null;
      const narrow = Math.min(width, LABEL_W.min);
      for (const w of width > narrow ? [width, narrow] : [width]) {
        for (const above of top ? [true, false] : [false, true]) {
          const box = nameBox(f, w, above);
          if (!box) continue;
          if (taken.some((t) => meets(t, box))) continue;
          if (f.id !== first && plan.buildings.some((g) => g.id !== f.id && meets(box, /** @type {Box} */ (walls.get(g.id))))) continue;
          put = { above, box, width: w };
          break;
        }
        if (put) break;
      }
      if (!put) continue;
      const { box } = put;
      taken.push(box);
      named.at.set(f.id, { f, above: put.above, width: put.width });
      shown.add(f.id);
      let label = labelEls.get(f.id);
      if (!label || label.getAttribute("data-sig") !== name) {
        label = buildingLabel({ name });
        label.classList.add("wb-scr-02-blabel");
        label.setAttribute("data-sig", name);
        label.setAttribute("data-project", f.id);
        const old = labelEls.get(f.id);
        if (old) old.remove();
        labelEls.set(f.id, label);
      }
      label.classList.toggle("is-below", !put.above);
      label.style.setProperty("visibility", "");
      label.style.setProperty("max-width", `${put.width}px`);
      placeName(label, box, put.above);
      if (label.parentNode !== labelLayer) labelLayer.append(label);
    }
    named.zoom = z;
    for (const [id, label] of labelEls) if (!shown.has(id)) { label.remove(); labelEls.delete(id); }
  }

  /** The twin list: the projects in the plan's order in the city mode; in the interior mode the focused building's entries, then the other projects. */
  function drawTwin() {
    if (!plan) { twinPlace.hidden = true; focused = null; return; }
    twinPlace.hidden = false;
    const projects = plan.buildings.map((f) => model.projects.find((q) => q.id === f.id)).filter(Boolean);
    const others = projects.map((q) => /** @type {any} */ ({ kind: "project", id: q && q.id, name: q && q.name }));
    const m = focus ? mountedOf.get(focus) : null;
    if (mode === "interior" && focus && m && m.interior) {
      const rest = others.filter((e) => e.id !== focus);
      twin.set({ title: (model.projects.find((q) => q.id === focus) || { name: focus }).name,
        entries: [...m.interior.twinEntries(), ...(rest.length ? [{ kind: "object", id: "other-projects", hint: OTHER_PROJECTS }] : []), ...rest] });
    } else {
      twin.set({ title: WORLD_WORDS.projects, entries: others });
    }
    // an entry that left the list took the focus with it, and a removed button may tell nobody
    if (focused && !twin.buttonOf({ kind: "project", id: focused, name: "" })) focused = null;
  }

  /** @param {any} entry */
  function openEntry(entry) {
    if (entry.kind === "project" && hooks.onOpen) hooks.onOpen(entry.id);
    else if (focus && hooks.interiorHandlers) {
      const handlers = hooks.interiorHandlers(focus);
      if (entry.kind === "room" && handlers.onRoom) handlers.onRoom(entry.id);
      else if (entry.kind === "figure" && handlers.onAgent) handlers.onAgent(entry.id);
    }
  }

  /** @param {string | null} id */
  function point(id) {
    if (id === pointed) return;
    pointed = id;
    loop.requestRender();
  }

  /** The building under a point of the screen, or the one whose interior holds what is under it. @param {{ x: number, y: number }} at @returns {string | null} */
  function projectAt(at) {
    const hit = pick(null, at);
    return hit ? hit.project || hit.id : null;
  }

  /** Whether the outside of a building is what is drawn: no interior of it is on the page, or none of it shows yet. @param {Mounted} m */
  const outsideShown = (m) => !m.interior || m.hidden || a * m.r === 0;

  /** The footprint of a building that is on the page and whose outside is drawn (with `whatever`, drawn or not), or null. @param {string | null | undefined} id @param {boolean} [whatever] */
  function outsideOf(id, whatever = false) {
    const f = id ? footOf(id) : null;
    const m = f ? mountedOf.get(f.id) : null;
    return f && m && m.box.parentElement && (whatever || outsideShown(m)) ? f : null;
  }

  /** The label's theme edge: the first of pointed and focused whose outside is drawn, so that it goes where the corners go; else pointed or focused, so that an open one keeps it. */
  function markLabel() {
    const edge = [pointed, focused].find((id) => outsideOf(id)) || pointed || focused;
    for (const [id, label] of labelEls) label.classList.toggle("is-selected", id === edge);
  }

  /**
   * Put the mark on the building pointed at, else the focused one, else the one a flight goes to: the first of them whose outside is what is drawn; on none otherwise. On the phone the
   * building a flight goes to comes first and wears it for the whole flight, whatever its interior shows (W2-125): a tap says which building it took until the camera lands on it.
   * It stands on the screen, between the camera's layer and the labels: the building's container clips, and the brackets stand a little outside the box they are put in, as on an
   * agent (the ring of the block); outside the camera's scale that gap and the corners keep their size at every zoom, in a move too.
   */
  function drawMark() {
    for (const f of [desk === "phone" ? outsideOf(flying, true) : null, ...[pointed, focused, flying].map((id) => outsideOf(id))]) {
      if (!f) continue;
      const mark = bmark || (bmark = h("div", { class: "wb-scr-02-bmark", "aria-hidden": "true" }, brackets()));
      placeMark(f);
      if (mark.getAttribute("data-project") !== f.id) mark.setAttribute("data-project", f.id);
      if (!mark.parentElement) el.insertBefore(mark, labelLayer);
      return;
    }
    if (bmark) bmark.remove();
  }

  /**
   * The focus, read from a settled camera (6.2). An overlay of the focused project pins it: pans and settles change nothing, but a zoom-out that rests below the interior
   * level asks the mount to close the overlay, once (6.3, R2-m3). `restMs` is how long the camera has rested.
   * @param {number} restMs
   */
  function readFocus(restMs) {
    const c = control.camera;
    const pinned = hooks.pinned ? hooks.pinned() : false;
    const following = control.following();
    const out = pinned && c.zoom < zInt(desk) - 1e-6 && Boolean(focus);
    if (out && restMs >= SETTLE_MS) {
      // the flag stays: the next settle, once the overlay is closed, clears the focus
      if (!unpinAsked) { unpinAsked = true; if (hooks.onZoomedOut) hooks.onZoomedOut(); }
      return;
    }
    if (!out) unpinAsked = false;
    const read = settledOf({
      restMs, moved: true, z: c.zoom, layout: desk, centre: { x: c.x, y: c.y }, buildings: plan ? plan.buildings : [], focus, pinned,
      following: following ? projectOf(following) : null,
    });
    if (!read.read) return;
    control.clearMoved();
    if (read.focus !== focus) { const before = focus; focus = read.focus; if (hooks.onFocus) hooks.onFocus(focus, before); }
    if (c.zoom < zInt(desk)) control.setCityRest({ x: c.x, y: c.y, zoom: c.zoom });
    drawTwin();
  }

  /** One frame (6.2, 8.3). @param {number} t */
  function frame(t) {
    if (disposed) return;
    const start = clock.now();
    const moving = control.tick(figureMap, t);
    const c = control.camera;
    // fingers on a pinch are a move too (W2-51), though nothing animates: the focus is not read, nothing is prefetched and no light is painted
    const under = moving || c.freeZoom;
    const z = c.zoom;
    const wasA = a;
    a = fadeOf(z, desk);
    const { view, free: freeView } = views();
    const busy = service.busy;
    if (busy) service.tick();

    // the camera's placed level changed: every piece is placed again
    const redo = replace;
    replace = false;
    const mount = plan ? plan.buildings : [];
    // under a mouse that stands still the camera moves the buildings: the one under it is read again at rest (CITY-LOOK 9)
    const viewNow = `${c.x}|${c.y}|${z}|${c.viewW}|${c.viewH}`;
    if (mouseAt && !moving && viewNow !== pickedIn) { pickedIn = viewNow; pointed = projectAt(mouseAt); }
    // labels first (the budget's first item), then the rest while it lasts
    drawLabels();
    const spent = () => clock.now() - start >= BUDGET_MS;

    // tiles: the view's signature tells how long it has stood still (the first frame is not a move); a new plan, dress or placed level lets the keys that failed be asked again (Z3)
    const sig3 = `${c.x}|${c.y}|${z}`;
    if (viewSig === "") viewSig = sig3;
    else if (sig3 !== viewSig) { viewSig = sig3; viewMovedAt = t; }
    const failsKey = `${p}|${dressed()}`;
    if (failsKey !== lastFailsKey || plan !== lastFailsPlan) { lastFailsKey = failsKey; lastFailsPlan = plan; fails.clear(); }
    const ringWait = syncTiles(view, t - viewMovedAt);
    makeHalf();

    // buildings: containers for those near the view, their facades asked for, their pieces placed
    const near = nearOf(mount, view);
    const seen = restView();
    const nearSet = new Set(near);
    for (const f of mount) {
      const m = mountedOf.get(f.id);
      if (!nearSet.has(f.id)) {
        if (m && m.box.parentNode) { m.box.remove(); }
        continue;
      }
      const own = container(f.id);
      if (!own.box.parentNode) blds.append(own.box);
      if (redo || own.box.getAttribute("data-placed") !== String(p)) {
        own.box.style.setProperty("left", `${f.x * p}px`);
        own.box.style.setProperty("top", `${f.y * p}px`);
        own.box.style.setProperty("width", `${f.w * p}px`);
        own.box.style.setProperty("height", `${f.h * p}px`);
        own.box.setAttribute("data-placed", String(p));
      }
      own.box.classList.toggle("is-dim", dimmed === f.id);
      const data = model.facades[f.id];
      if (data) {
        // until the picture is attached: the lawn over the yard rows (A2), the wall under them; cleared at the attach (8.2)
        if (!own.canvas) {
          own.facade.style.setProperty("--wb-wall", painter.fallbacks.wall(data.seed));
          own.facade.style.setProperty("--wb-yard", `${data.geo.yard * p}px`);
          own.facade.style.setProperty("background", `linear-gradient(${painter.fallbacks.yard()} 0 var(--wb-yard), var(--wb-wall) 0)`);
        }
        own.box.setAttribute("data-floors", String(data.floors));
      }
      facadeOf(own, f, areaIn(f, seen) > 0 ? 0 : AHEAD_PRIORITY);
      drawTint(own, f);
    }

    // interiors: the wanted ones are mounted, kept asleep or disposed; those near are painted ahead
    // the set is the geometry's, whatever the model holds yet: the mount holds the reads of the ids it is told, so a plan that came after the first frame still mounts (B1)
    const wanted = wantedOf(mount, freeView, a, desk);
    const kept3 = keep(recent, wanted, ASLEEP_MAX);
    recent = kept3.recent;
    for (const id of kept3.dispose) {
      const m = mountedOf.get(id);
      if (m && m.interior) { m.interior.dispose(); m.interior.el.remove(); m.interior = null; m.wrap = null; m.key = ""; m.ready = false; }
    }
    const signature = `${kept3.awake.join(",")}|${kept3.asleep.join(",")}`;
    if (signature !== lastMounted) { lastMounted = signature; if (hooks.onInteriors) hooks.onInteriors({ wanted: kept3.awake, near }); }
    // at once only when the level the camera goes to shows an interior
    const shows = fadeOf(endLevel(), desk) > 0;
    for (const [id, entry] of Object.entries(model.interiors)) askInterior(id, entry, shows && kept3.awake.includes(id) ? 0 : AHEAD_PRIORITY);
    let created = 0;
    for (const id of kept3.awake) {
      const entry = model.interiors[id];
      const m = mountedOf.get(id);
      if (!entry || !m || !pictured(entry)) continue;
      // the frame's budget holds a new mount too: one a frame, and only while the budget lasts (it waits three frames at the most, so it is never starved)
      if (!m.interior) {
        // on the way out to a level that shows no interior, none is made
        if (fadeOf(endLevel(), desk) === 0 && moving) continue;
        if (created > 0 || (spent() && m.waited < 3)) { m.waited += 1; loop.requestRender(); continue; }
        created += 1;
      } else if (spent()) continue;
      m.waited = 0;
      m.asleep = false;
      mountInterior(m, entry);
    }
    for (const id of kept3.asleep) {
      const m = mountedOf.get(id);
      if (m && m.interior) { m.asleep = true; m.interior.sleep(); }
    }
    let redone = 0;
    let placeLeft = false;
    for (const [id, m] of mountedOf) {
      const f = footOf(id);
      if (!f || !m.interior || !m.wrap) continue;
      const awake = kept3.awake.includes(id);
      if (awake && m.asleep) { m.asleep = false; m.interior.wake(); }
      const reduced = clock.reduced();
      const ramp = reduced || a === 0 ? (m.ready ? 1 : 0) : m.ready ? Math.min(1, (clock.now() - m.readyAt) / READY_MS) : 0;
      m.r = ramp;
      m.hidden = !awake || !m.ready;
      m.wrap.hidden = m.hidden;
      // an asleep interior's wrapper is out of its box, so the page keeps no layer for it; the focused building's stays (Z11)
      if (!awake && (hooks.project ? hooks.project() : focus) !== id) { if (m.wrap.parentElement) m.wrap.remove(); }
      else if (!m.wrap.parentElement) m.box.append(m.wrap);
      m.interior.el.classList.toggle("is-fading", a * ramp > 0 && a * ramp < 1);
      // an interior stands at a level of its own (Z13): the one it was mounted for, kept while the camera moves and brought to the rest's afterwards, in place; its wrapper's scale is the rest
      const rested = Math.max(p, 0.5);
      if (!moving && m.q !== rested && (redone === 0 || !spent())) { m.q = rested; redone += 1; }
      if (!moving && m.q !== rested) placeLeft = true;
      if (m.wrap.getAttribute("data-q") !== String(m.q)) {
        m.box.style.setProperty("--wb-int-w", `${f.w * m.q}px`);
        m.box.style.setProperty("--wb-int-h", `${f.h * m.q}px`);
        m.wrap.setAttribute("data-q", String(m.q));
      }
      if (!m.hidden) m.interior.place(p, a * ramp, m.q);
      // its tabs, names and bubbles are drawn for its own level: far from it they are hidden, and come back at rest
      const far = z / m.q < FAR.lo || z / m.q > FAR.hi;
      if (far !== m.wrap.classList.contains("is-far")) m.wrap.classList.toggle("is-far", far);
      // the facade stays visible until the interior covers it fully; a not-ready building shows it at every zoom
      m.facade.hidden = !m.hidden && a * ramp >= 1 && !moving && !redo;
    }
    for (const [, m] of mountedOf) m.tint.hidden = m.facade.hidden || isNeutral(ambient());
    const readyMoving = [...mountedOf.values()].some((m) => m.interior && !m.hidden && m.r < 1 && a > 0 && !clock.reduced());
    if (!wasA && a > 0) lightDirty = true;

    // at rest at the half interior level, the buildings near the view (up to the cap) are prefetched and painted ahead, once per rest (5.1, 5.2); on the first move away they are let go
    if (!under && restFrom !== movedAt) {
      restFrom = movedAt;
      const atHalf = Math.abs(z - zInt(desk) / 2) < 1e-6;
      const ids = atHalf ? near.slice(0, MOUNT_CAP[desk]) : [];
      const sig = ids.join(",");
      if (sig !== lastNear) { lastNear = sig; if (hooks.onNear) hooks.onNear(ids); }
    } else if (under && lastNear !== "") { lastNear = ""; if (hooks.onNear) hooks.onNear([]); }

    // a flight the route asked for ends with the camera's animation, whatever ended it: the focus is then the target, and nobody is told (6.3 step 6)
    if (flying !== undefined && !moving && !pendingTarget) {
      focus = flying;
      flying = undefined;
      control.clearMoved();
      drawTwin();
    }
    drawMark();
    markLabel();
    // an agent's target waits for its figure (its interior mounts after the camera arrives): the camera is framed again once it is there, with no flag set (6.1)
    const home = control.home();
    if (home && home.kind === "agent" && !moving && rehomedFor !== keyOf(home.project, home.agent) && figureAt(keyOf(home.project, home.agent))) {
      rehomedFor = keyOf(home.project, home.agent);
      control.rehome({ animate: false });
    }
    // a follow the route asked for before the figure's interior was mounted starts once the figure is found, whether or not the home target is still the agent
    if (pendingFollow && !moving && figureAt(pendingFollow)) { const k = pendingFollow; pendingFollow = null; control.focusAgent(k, { follow: true }); }

    // the focus: read once the camera has rested for SETTLE_MS after a move, and never during a flight of the route's (6.2)
    if (control.moved() && !under && flying === undefined) readFocus(t - movedAt);
    if (under) movedAt = t;
    else if (!movedAt) movedAt = t;

    // the light: the tiles are placed every frame (cheap); one is drawn at most per frame, never during a move
    placeBacks();
    placeLight(view, !under);
    let lightLeft = false;
    if (!under && !spent() && !redo) lightLeft = paintLight();
    else if (lightDirty && !under) lightLeft = true;

    // uploads, nearest first, while the budget lasts (the first always runs)
    let first = true;
    while (uploads.length && (first || !spent())) {
      first = false;
      const item = uploads[0];
      if (!item.step()) { uploads.shift(); item.done(); }
    }

    // caches: the interiors' pictures are the ones of the model plus a margin, up to 12 on the desk and 7 on the phone (8.3)
    const pictures = new Set();
    for (const [, entry] of Object.entries(model.interiors)) if (entry.world.plan) pictures.add(pictureKey(entry.world.dress ? String(entry.world.dress) : null, entry.world.plan));
    painter.caches.interiors.keep(pictures, Math.max(0, PICTURES_MAX[desk] - pictures.size));
    // a canvas given back to the pool this frame (a light tile let go, a half) counts against the tiles' budget as much as a kept tile does
    shrink();

    // the loop entries: moving or waiting work is a frame on every browser frame, the settle is ambient. The service's busy flag is read after this frame's work: a job
    // posted in it holds the entries too
    const busyNow = service.busy || busy;
    if (moving || placeLeft || uploads.length || decoding || halves.size || busyNow || lightLeft || readyMoving || control.following() !== null) loop.start("move");
    else loop.stop("move");
    // no standing loop under a pinch: each of its moves asks for its own frame, drawn at once, where an ambient one would hold it to the ambient rate
    if ((control.moved() && !under) || ringWait) loop.start("settle", { ambient: true });
    else loop.stop("settle");
    if (busyNow) loop.start("paint");
    else loop.stop("paint");
  }

  // --- the pointer -----------------------------------------------------------------------------------------------------------------------------------------
  /** The footprint under a world point, or null. @param {{ x: number, y: number }} w */
  function footprintAt(w) {
    return (plan && plan.buildings.find((f) => w.x >= f.x && w.x < f.x + f.w && w.y >= f.y && w.y < f.y + f.h)) || null;
  }

  /**
   * The building a world point is on at the city level: its box without the yard rows (A2), not the footprint (8.2). In the interior mode the footprint is used.
   * @param {{ x: number, y: number }} w
   */
  function buildingAt(w) {
    if (!plan) return null;
    return plan.buildings.find((f) => {
      const box = boxOf(f);
      return w.x >= box.x && w.x < box.x + box.w && w.y >= box.y && w.y < box.y + box.h;
    }) || null;
  }

  /** A building's box at the city level: the footprint without the yard rows (A2) when its facade is known, else the whole footprint. @param {{ x: number, y: number, w: number, h: number, id: string }} f */
  function boxOf(f) {
    const data = model.facades[f.id];
    return data ? { ...buildingBox(f, data.floors), id: f.id } : f;
  }

  /**
   * What a point is over (3.4, R3-M3): a figure or a room of a mounted, ready interior, else a building (a not-ready building at interior level included), else null.
   * @param {unknown} target @param {{ x: number, y: number }} at screen
   * @returns {{ type: "agent" | "room" | "building", id: string, project?: string } | null}
   */
  function pick(target, at) {
    const w = control.camera.screenToWorld(at.x, at.y);
    const f = a > 0 ? footprintAt(w) : buildingAt(w);
    if (!f) return null;
    const m = mountedOf.get(f.id);
    if (m && m.interior && !m.hidden && a > 0) {
      const hit = m.interior.pick(target, { x: (w.x - f.x) * p, y: (w.y - f.y) * p }, true);
      if (hit) return { ...hit, project: f.id };
    }
    return { type: "building", id: f.id };
  }

  /** The person took the camera: a flight of the route's no longer decides the focus, and the settle reads it afresh (6.2). */
  function taken() {
    // an interrupted flight of the route's leaves its target as the focus, so a settle below the building level tells the route (m2)
    if (flying !== undefined) focus = flying;
    flying = undefined;
    pendingTarget = null;
    pendingFollow = null;
    movedAt = clock.now();
    loop.requestRender();
  }

  /**
   * A double click or a double tap (6.4): a building is flown to and opened; an agent is framed and followed, and its drawer opens; a room is framed; empty ground goes to the overview.
   * @param {{ type: string, id: string, project?: string } | null} hit
   */
  function doubleClick(hit) {
    if (!hit) { goOverview(); return; }
    if (hit.type === "building") { flyTo({ kind: "building", id: hit.id }); if (hooks.onOpen) hooks.onOpen(hit.id); return; }
    const project = hit.project;
    const m = project ? mountedOf.get(project) : null;
    if (!project || !m || !m.interior) return;
    if (hit.type === "agent") {
      control.focusAgent(keyOf(project, hit.id), { follow: true });
      m.interior.relayout();
      taken();
      const handlers = hooks.interiorHandlers ? hooks.interiorHandlers(project) : {};
      if (handlers.onFollow) handlers.onFollow(hit.id);
    } else if (hit.type === "room") {
      const f = footOf(project);
      const r = m.interior.roomFrame(hit.id);
      if (f && r) { control.focusRoom({ x: f.x + r.x, y: f.y + r.y, w: r.w, h: r.h }); taken(); }
    }
  }

  /**
   * To the whole city: the fit button, `0` and a double tap or click on empty ground. From inside a building with no overlay the route is told at once, as Back to the city tells it, and
   * not when the camera has settled: what the building's page keeps over the world (its follow bar) goes while the camera moves, so the overview is framed once, in the city's own free area.
   */
  function goOverview() {
    // a flight of the route's that this interrupts leaves its target as the focus, as `taken` does, so that the route is told
    if (flying !== undefined) focus = flying;
    pendingFollow = null;
    const before = focus;
    control.fit();
    flying = undefined;
    if (before !== null && !(hooks.pinned && hooks.pinned())) {
      flying = null;
      focus = null;
      if (hooks.onFocus) hooks.onFocus(null, before);
      drawTwin();
    }
    loop.requestRender();
  }

  /** The box's middle of the building in view nearest the middle of the area no panel covers (a building there: 0 away; a tie: the plan's order); null with no building in view. */
  function nearestMiddle() {
    const c = control.camera, i = c.insets, x = c.x + (i.left - i.right) / 2 / c.zoom, y = c.y + (i.top - i.bottom) / 2 / c.zoom;
    const w = c.viewW / c.zoom / 2, h = c.viewH / c.zoom / 2;
    let best = null, least = Infinity;
    for (const f of plan ? plan.buildings : []) {
      const b = boxOf(f), d = Math.hypot(Math.max(b.x - x, 0, x - b.x - b.w), Math.max(b.y - y, 0, y - b.y - b.h));
      if (b.x + b.w <= c.x - w || b.x >= c.x + w || b.y + b.h <= c.y - h || b.y >= c.y + h) continue;
      if (d < least) [best, least] = [{ x: b.x + b.w / 2, y: b.y + b.h / 2 }, d];
    }
    return best;
  }

  /** The move the last "+" started towards a place, while it runs. @type {unknown} */
  let aim = null;
  /** The move that goes on to where a flight to a project ends: the wheel's steps in it keep that end (W2-147). @type {import("../office/camera.js").Camera["anim"]} */
  let onFlight = null;
  /** When the wheel last took the camera: events this close together are one gesture, which keeps the flight it began in even if that one has landed. */
  let releasedAt = -Infinity;
  const WHEEL_GESTURE_MS = 250;

  /** Where a move ends, as the point of the world in the middle of the free area. @param {NonNullable<import("../office/camera.js").Camera["anim"]>} move */
  function endOf(move) {
    const i = control.camera.insets;
    return { x: move.tx + (i.left - i.right) / 2 / move.tz, y: move.ty + (i.top - i.bottom) / 2 / move.tz };
  }

  /** @param {number} steps @param {{ x: number, y: number }} to @param {boolean} [inFlight] */
  function onTowards(steps, to, inFlight = typeof flying === "string" || (onFlight !== null && control.camera.anim === onFlight)) {
    control.stepTowards(steps, to.x, to.y);
    aim = control.camera.anim;
    if (inFlight) onFlight = control.camera.anim;
  }

  /**
   * The zoom buttons and keys. From the overview, "+" goes to the building nearest the middle, which may be a street or a garden (W2-126; on the phone too, W2-157). In a flight to a project, and in a move a "+"
   * started, "+" goes on to where that move ends, one level further in. Every other step is the camera's own.
   * @param {number} steps
   */
  function stepBy(steps) {
    const c = control.camera, move = c.anim;
    // a step out ends the wish to follow an agent whose figure was not there yet
    if (steps < 0) pendingFollow = null;
    const to = steps > 0 && move && (flying || move === aim) ? endOf(move)
      : steps > 0 && !c.animating && Math.abs(c.zoom - c.lowest()) < 1e-6 ? nearestMiddle() : null;
    if (to) onTowards(steps, to); else control.zoomStep(steps);
    if (flying !== undefined) focus = flying;
    flying = undefined;
  }

  /** Whether the pointer's building is the one the camera is inside (a click on its floor, off a figure or a room, opens nothing). @param {string} id */
  const inside = (id) => id === focus && a > 0.5;

  /** The pointers held down on the world, pressed and not moved too. @type {Set<number>} */
  const held = new Set();
  el.addEventListener("pointerdown", (/** @type {PointerEvent} */ e) => { if (e.button === 0 || e.pointerType !== "mouse") { held.add(e.pointerId); loop.requestRender(); } });
  for (const type of ["pointerup", "pointercancel", "pointerleave"]) el.addEventListener(type, (/** @type {any} */ e) => { if (held.delete(e.pointerId)) loop.requestRender(); });

  const detach = attachInput(el, control.input, {
    ignore: (target) => twin.el.contains(/** @type {any} */ (target)),
    pick: (e, at) => /** @type {any} */ (pick(e.target, at)),
    click: (/** @type {any} */ hit) => { if (hit && hit.type === "building" && hooks.onOpen && !inside(hit.id)) hooks.onOpen(hit.id); },
    doubleClick: (/** @type {any} */ hit) => doubleClick(hit),
    hover: (x, y, on) => { mouseAt = on ? { x, y } : null; point(mouseAt ? projectAt(mouseAt) : null); },
    // a drag carries the world with the mouse and tells no position: the mark stays on the building it holds until the mouse moves again
    interact: () => { mouseAt = null; control.interact(); onFlight = null; taken(); },
    // the wheel lands no move: one that was a flight to a project is remembered, so that its steps go on to where that flight ends
    release: () => {
      const project = typeof flying === "string", t = clock.now();
      control.release();
      taken();
      if (project) onFlight = control.camera.anim;
      // any other move running is something else the person asked, also in the middle of the gesture
      else if ((control.camera.anim || t - releasedAt > WHEEL_GESTURE_MS) && control.camera.anim !== onFlight) onFlight = null;
      releasedAt = t;
    },
    overview: goOverview,
    zoomStep: (steps, sx, sy) => {
      if (sx !== undefined && sy !== undefined && !el.classList.contains("is-dragging")) mouseAt = { x: sx, y: sy };
      // in a flight to a project the wheel goes on to its end, that many levels in or out, not about the pointer (W2-147)
      // `release` has just said whether the flight's end still holds; a step with no place (not the wheel's) is not asked
      if (onFlight && sx !== undefined) { onTowards(steps, endOf(onFlight), true); return; }
      control.zoomStep(steps, sx, sy);
      flying = undefined;
    },
  }, { now: clock.now });

  /**
   * Fly the camera to a target the route names (6.3): a building's frame, the city, or an agent's figure. The focus becomes the target when the flight ends, by whatever end, and
   * nobody is told. A target the plan does not hold yet is pending: the first plan that holds it frames it with a jump (M9). Returns whether the camera was framed.
   * @param {import("../office/camera-control.js").HomeTarget} target @param {{ animate?: boolean }} [opts]
   */
  function flyTo(target, opts = {}) {
    flying = target.kind === "city" ? null : target.kind === "building" ? target.id : target.project;
    rehomedFor = "";
    pendingFollow = null;
    const framed = control.flyTo(target, opts);
    pendingTarget = !framed && (!plan || !frameOf(target)) ? target : null;
    // an agent whose interior is not mounted: the camera frames the building, and the follow starts when the figure is found (the frame loop)
    if (target.kind === "agent" && !figureAt(keyOf(target.project, target.agent))) pendingFollow = keyOf(target.project, target.agent);
    loop.requestRender();
    return framed;
  }

  /** the world's key: the plan's, so that a mount keeps the camera for the same city */
  const key = () => (plan ? plan.key : "");

  /** the focus is on the world (its figures and tabs, not the twin list) or nowhere @param {any} target */
  const panScope = (target) => {
    if (!target || target.tagName === "BODY" || target.tagName === "HTML") return true;
    if (twinPlace.contains(target)) return false;
    return target === el || el.contains(target);
  };

  /** The world's API (7.5). */
  const made = {
    el, twinPlace, twin, control,
    /** @param {WorldModel} next */
    set(next) {
      const dressChanged = next.dress !== model.dress || next.plan !== model.plan;
      model = next;
      const before = plan;
      plan = next.plan;
      pickedIn = "";   // a building may have moved, or its facade's data come: what the mouse is over is read again
      // the picture keys hold the plan and the dress, so a change makes new tiles and facades; the old ones show, scaled, until those are painted
      el.style.setProperty("--wb-world-lawn", painter.fallbacks.yard());
      lawnBack.style.setProperty("background-color", painter.fallbacks.yard());
      if (dressChanged) { stale.clear(); lightDirty = true; }
      if (plan && plan !== before) {
        if (!before) {
          control.measure(measure());
          control.start({ kind: "city" }, given, 0, { cityRest });
          // a target asked for before the plan came: framed at once, with no flight
          if (pendingTarget) { const t = pendingTarget; pendingTarget = null; if (!flyTo(t, { animate: false })) pendingTarget = t; }
        } else {
          // another plan of the same page: the home target is framed in its new place, else the camera keeps its offset within the focused footprint
          const old = focus ? before.buildings.find((f) => f.id === focus) : null;
          const now = focus ? plan.buildings.find((f) => f.id === focus) : null;
          control.replan(plan.extent, old && now ? { from: old, to: now } : null);
          control.measure(measure());
          if (pendingTarget) { const t = pendingTarget; pendingTarget = null; if (!flyTo(t, { animate: false })) pendingTarget = t; }
        }
        replace = true;
        // every mounted building, near or far, is placed and its interior sized again where the new plan puts it: the placed level alone would not say so
        for (const m of mountedOf.values()) { m.box.removeAttribute("data-placed"); if (m.wrap) m.wrap.removeAttribute("data-q"); }
      }
      if (next.light) lights.setClock(next.light, clock.wall ? clock.wall() : null);
      for (const [id, m] of mountedOf) if (!plan || !plan.buildings.some((f) => f.id === id)) { m.box.remove(); if (m.interior) m.interior.dispose(); mountedOf.delete(id); }
      drawTwin();
      loop.requestRender();
    },
    /** The frame's measure; measured at once and again by `reframe`. @param {typeof measure} fn */
    setMeasure(fn) { measure = fn; control.measure(measure()); loop.requestRender(); },
    reframe() { control.measure(measure()); loop.requestRender(); },
    fit() { goOverview(); },
    /** @param {number} steps */
    zoomBy(steps) { stepBy(steps); loop.requestRender(); },
    flyTo,
    backToCity() { flying = null; rehomedFor = ""; pendingTarget = null; pendingFollow = null; control.backToCity(); loop.requestRender(); },
    focus: () => focus,
    /** Dim a project's footprint (a project not accepted), or none. @param {string | null} id */
    setDim(id) { if (id === dimmed) return; dimmed = id; loop.requestRender(); },
    /** The focus the route names, set with nobody told (the camera is already there, or flies there). @param {string | null} id */
    setFocus(id) { focus = id; drawTwin(); },
    /** The focus is read at once from the camera where it rests (an overlay closed: the pin ends, 6.2); nothing while it moves or flies. */
    evaluate() {
      if (control.camera.animating || control.camera.freeZoom || flying !== undefined) return false;
      unpinAsked = false;
      const before = focus;
      readFocus(Infinity);
      return focus !== before;
    },
    /** The focus the route's flight is going to (a project, null for the city), or undefined when none runs. */
    flyingTo: () => flying,
    /** The agent the camera follows, or null (a key `project/agent`). */
    followingKey: () => control.following(),
    key: () => key,
    level: () => level,
    /**
     * The agent whose drawer is open, in a project (null: none): its interior selects it, which follows it (REQ-8); every other interior selects none. An interior that mounts
     * later selects it as it comes.
     * @param {string | null} project @param {string | null} agent
     */
    select(project, agent) {
      selection = project && agent ? { project, agent } : null;
      for (const [id, m] of mountedOf) if (m.interior) m.interior.select(selection && selection.project === id ? selection.agent : null);
    },
    /** Follow an agent's figure; one whose interior is not mounted yet is flown to, which frames it when it is. @param {string} project @param {string} agent */
    follow(project, agent) {
      const m = mountedOf.get(project);
      if (!m || !m.interior || !figureAt(keyOf(project, agent))) { flyTo({ kind: "agent", project, agent }); return; }
      control.focusAgent(keyOf(project, agent), { follow: true });
      m.interior.relayout();
      flying = undefined;
    },
    unfollow() { pendingFollow = null; return control.unfollow(); },
    following: () => control.following(),
    /** @param {string} project @param {string} room */
    showRoom(project, room) { const m = mountedOf.get(project); return Boolean(m && m.interior && m.interior.showRoom(room)); },
    /** @param {string} project @param {string} agent */
    showAgent(project, agent) { const m = mountedOf.get(project); return Boolean(m && m.interior && m.interior.showAgent(agent)); },
    pulse() { for (const m of mountedOf.values()) if (m.interior) m.interior.pulse(); if (model.light) lights.minute(clock.wall ? clock.wall() : null); },
    wake() { for (const m of mountedOf.values()) if (m.interior && !m.asleep) m.interior.wake(); loop.requestRender(); },
    clear() { for (const m of mountedOf.values()) if (m.interior) m.interior.clear(); },
    /** a key press for the camera: the arrows and W, A, S, D are the camera's only with the focus on the world or nowhere (never on a link or a button of a drawer, a panel or the list) @param {any} e @param {unknown} target */
    keyPress(e, target) {
      const act = keyAction(e, target);
      if (!act) return null;
      if ("pan" in act && !panScope(target)) return null;
      if ("pan" in act) { control.interact(); onFlight = null; taken(); control.input.panBy(act.pan[0], act.pan[1]); } else if ("zoom" in act) stepBy(act.zoom); else goOverview();
      if (typeof e.preventDefault === "function") e.preventDefault();
      loop.requestRender();
      return act;
    },
    pick,
    /** Mark a building as the mouse does (a board's frame, which has no mouse). @param {string | null} id */
    point,
    /** what a test reads: the fade, the mode, the placed level and the attached counts */
    stats: () => ({ a, mode, p, zoom: control.camera.zoom, x: control.camera.x, y: control.camera.y, following: control.following(), home: control.home(), focus, models: Object.keys(model.interiors).length, asked: asked.size, tiles: tiles.size, lights: lightTiles.size, under: under.size, lightsHidden: lightLayer.hidden, lightSide: lightSide(), mip: mipOf(p, dpr()).m, glows: glowsOf().length, mounted: [...mountedOf.values()].filter((m) => m.interior && !m.hidden).length, kept: [...mountedOf.values()].filter((m) => m.interior).length, uploads: uploads.length + decoding, restKept: (() => { const k = restKeys(); let n = 0; for (const key of k) if (kept.has(key)) n += 1; return [n, k.size]; })(), unpainted: [...tiles.values()].filter((t) => !t.canvas).length, jobs: jobs.size, keptTiles: kept.size, halves: halves.size, bytes: bytesHeld(), pool: pool.idle, poolMade: pool.created, bitmaps: pool.bitmap }),
    /** the attached ground tiles with their pictures, and the job that makes one (the harness's checks compare the two) */
    groundOf: () => ({
      tiles: [...tiles.values()].map((t) => ({ tx: t.tx, ty: t.ty, m: t.m, canvas: t.canvas })),
      job: (/** @type {number} */ tx, /** @type {number} */ ty, /** @type {number} */ m) => painter.groundJob({ plan: /** @type {Plan} */ (plan), dress: dressed(), tx, ty, m: /** @type {1 | 0.5} */ (m) }),
    }),
    /** the interior of a building, for a test and for the mount @param {string} id */
    interiorOf: (id) => { const m = mountedOf.get(id); return m ? m.interior : null; },
    /** the light now */
    light: () => lights.state(),
    dispose() {
      disposed = true;
      detach();
      loop.dispose();
      lights.dispose();
      for (const m of mountedOf.values()) if (m.interior) m.interior.dispose();
      // the light tiles are this world's: freed. The ground tiles' and facades' canvases are the store's: kept for the page when the mount gave one (a Back repaints nothing), freed when the world made its own
      for (const t of lightTiles.values()) free(t.canvas);
      lightTiles.clear();
      pool.clear();
      jobs.clear();
      halves.clear();
      uploads.length = 0;
      for (const m of mountedOf.values()) { m.canvas = null; if (m.tint) free(m.tint); }
      tiles.clear();
      under.clear();
      if (ownStore) {
        for (const c of store.tiles.values()) free(c);
        for (const c of store.facades.values()) free(c);
        store.tiles.clear();
        store.facades.clear();
      }
    },
  };
  return made;
}
