// @ts-check
// The city's world (CITY-WORLD, CW4; 3.2 to 3.4, 5, 6.1 and 6.4 to 6.8, 7.3, 8.3): one scene and one camera for the whole city and for every building in it. The
// ground is a set of tiles at the mip the zoom asks for, the buildings stand in rows each in a container of its own (its facade under its interior), and below
// the interior level the facades are the picture. Where the person zooms in, the interiors of the buildings in view are mounted over their facades and fade in.
//
// The layers of the camera layer, from the bottom: the ground tiles, the outside light's tiles, the buildings' containers. After it, in screen space, the labels. A
// building's container holds its facade (opaque, with its night tint) and, over it, the interior's wrapper (`createInterior`, isolated, `hidden` while asleep or
// not ready). The composite is (1 - a * r) * facade + a * r * interior, with `a` the zoom's fade and `r` the interior's readiness ramp (150 ms; at once under
// reduced motion), and a building whose interior is not ready shows its facade at every zoom.
//
// The screen holds no art: the painter it is given (`worldPainter`, over the paint service) makes every picture off the main thread, and the screen only places
// and uploads what comes back, a few at a time inside the frame's budget (6 ms: the first item always runs). A piece not painted yet shows its flat colour.

import { h } from "../dom.js";
import { buildingLabel } from "../blocks/world-labels.js";
import { WORLD_WORDS, placeAt } from "../blocks/world-marks.js";
import { createWorldTwin } from "../blocks/world-twin.js";
import { drawLightMap } from "../blocks/world-light.js";
import { attachInput, keyAction } from "../blocks/world-input.js";
import { createCameraControl } from "../office/camera-control.js";
import { createLoop } from "../office/loop.js";
import { createLighting, LIGHT_TILE, paintLightTile } from "../office/lighting.js";
import { LEVELS, ASLEEP_MAX, LOT_PX, chunksOf, fadeOf, flyPath, keep, labelMode, mipOf, nearOf, settledOf, wantedOf, zInt } from "../office/world-lod.js";
import { createInterior, browserClock } from "./building_view-interior.js";

/**
 * @typedef {import("./frame.js").Layout} Layout
 * @typedef {import("./building_view.js").Clock} Clock
 * @typedef {import("./building_view.js").BuildingWorld} BuildingWorld
 * @typedef {import("./building_view.js").WorldHandlers} WorldHandlers
 * @typedef {{ w: number, h: number, data: Uint8ClampedArray<ArrayBuffer> }} Pixels
 * @typedef {{ x: number, y: number, w: number, h: number }} Box
 * @typedef {{ id: string, x: number, y: number, w: number, h: number, b: { x: number, y: number }, i: number, span: number, wide: boolean }} Footprint
 * @typedef {import("../office/city/plan.js").CityPlan} Plan
 * @typedef {{ seed: number, floors: number, agents: number, w: number, bays: number, storeys: number[], nightBays: number[] }} FacadeData
 * What the world draws: the plan, the decor, the dress, the facades' data, the mounted interiors' worlds (with their key; `ahead` marks one only painted ahead) and the
 * projects' names.
 * @typedef {{ plan: Plan | null, decor: any[], dress: string | null, facades: Record<string, FacadeData>, interiors: Record<string, { key: string, world: BuildingWorld, ahead?: boolean }>,
 *   projects: { id: string, name: string, agents?: number, waiting?: boolean }[], light?: { mode: "auto" | "day" | "night", offset: number | null } }} WorldModel
 * The painter of the world (app/city-art.js `worldPainter`): each call resolves with a picture, or null when it was cancelled.
 * @typedef {{ caches: { interiors: { get: (k: string) => any, set: (k: string, v: any) => void, keep: (w: ReadonlySet<string>, m: number) => number } },
 *   fallbacks: { lawn: (dress: string | null) => string, wall: (seed: number) => string },
 *   keys: { tile: (plan: any, decor: any, dress: string | null, tx: number, ty: number, m?: number) => string, facade: (spec: any) => string, interior: (dress: string | null, plan: { key: string }) => string },
 *   facade: (spec: any, priority?: number) => Promise<Pixels | null>, ground: (spec: any, priority?: number) => Promise<Pixels | null>, low: (spec: any, priority?: number) => Promise<Pixels | null>,
 *   interior: (dress: string | null, plan: any, priority?: number) => Promise<Pixels | null>, occluders: (dress: string | null, plan: any, priority?: number) => Promise<{ pieces?: any[] } | null> }} WorldPainter
 * @typedef {{ onOpen?: (id: string) => void, onFocus?: (id: string | null) => void, onInteriors?: (change: { wanted: string[], near: string[] }) => void,
 *   onNear?: (ids: string[]) => void, interiorHandlers?: (id: string) => WorldHandlers, onLevel?: (level: number) => void }} WorldHooks
 */

/** The frame's budget for the work of one frame, in ms (8.3): the first item always runs. */
export const BUDGET_MS = 6;
/** The interior's readiness ramp, in ms (3.4). */
export const READY_MS = 150;
/** A picture is uploaded in strips of at most this many pixels on a side (8.3). */
const STRIP = 512;
/** The light tiles' resolution against world px. */
const LIGHT_SCALE = 0.25;
/** The ground tiles kept past the attached ones, in tiles. */
const TILE_MARGIN = 12;
/** The label's size on the page, for the collision cull, and the clamp of its width. */
const LABEL_H = 22;
const LABEL_W = Object.freeze({ min: 72, max: 200 });
/** The city lot's height below a building's footprint: the south edge the interior's label stands under (the lot's 592). */
const BELOW = 8;

/** @param {Pixels} px @returns {HTMLCanvasElement | null} a canvas holding no pixels yet, of the picture's size */
function blank(px) {
  const canvas = document.createElement("canvas");
  canvas.width = px.w;
  canvas.height = px.h;
  return canvas;
}

/**
 * Upload a picture into a canvas in strips of at most STRIP by STRIP pixels; each call does one strip. Returns a step: true while strips remain.
 * @param {HTMLCanvasElement} canvas @param {Pixels} px
 */
function uploader(canvas, px) {
  const ctx = contextOf(canvas);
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

/** Whether two boxes meet. @param {Box} a @param {Box} b */
const meets = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

/**
 * The city's world: `{ el, set, ... }` (7.5). `el` fills the screen's backdrop; `set(model)` draws what the model says.
 * `service` is the paint service's `tick` and `busy` (paced work runs from the world's own frames, while the service is busy).
 * @param {{ layout: Layout, painter: WorldPainter, service?: { tick: () => void, busy: boolean }, hooks?: WorldHooks, clock?: Clock, dpr?: () => number, glass?: (dress: string | null, plan: any) => any[],
 *   cityRest?: { x: number, y: number, zoom: number } | null, given?: { zoom: number, ox: number, oy: number } | null,
 *   measure?: () => import("../office/camera-control.js").Measure | null }} options (`given` is a board's fixed first frame; `measure` the frame's measure from the start)
 */
export function createWorld({ layout, painter, service = { tick() {}, busy: false }, hooks = {}, clock = browserClock(), dpr = () => 1, glass = () => [], cityRest = null, given = null, measure: measureFrom = undefined }) {
  const desk = layout === "phone" ? "phone" : "desk";
  /** @type {WorldModel} */
  let model = { plan: null, decor: [], dress: null, facades: {}, interiors: {}, projects: [] };
  /** @type {Plan | null} */
  let plan = null;
  let p = 1;
  let a = 0;
  /** @type {"city" | "interior"} */
  let mode = "city";
  /** @type {string | null} */
  let focus = null;
  /** @type {string | null} */
  let pointed = null;
  let measure = measureFrom || (() => /** @type {import("../office/camera-control.js").Measure | null} */ (null));
  let disposed = false;
  let lightDirty = true;
  let lastMounted = "";
  let lastNear = "";
  let restFrom = -1;
  let level = 1;

  const cam = h("div", { class: "wb-scr-03-cam" });
  const groundLayer = h("div", { class: "wb-scr-02-ground", "aria-hidden": "true" });
  const lightLayer = h("div", { class: "wb-scr-02-lights", "aria-hidden": "true" });
  const blds = h("div", { class: "wb-scr-02-blds" });
  cam.append(groundLayer, lightLayer, blds);
  const labelLayer = h("div", { class: "wb-scr-02-labels" });
  const twin = createWorldTwin({ onOpen: (entry) => openEntry(entry), onFocusEntry: (entry) => point(entry && entry.kind === "project" ? entry.id : null) });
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
  /** @param {import("../office/camera-control.js").HomeTarget} target @returns {Box | null} */
  function frameOf(target) {
    if (!plan) return null;
    if (target.kind === "city") return { x: plan.extent.x - 80, y: plan.extent.y - 80, w: plan.extent.w + 160, h: plan.extent.h + 160 };
    const id = target.kind === "building" ? target.id : target.project;
    const f = footOf(id);
    if (!f) return null;
    if (target.kind === "agent") {
      const mounted = mountedOf.get(id);
      const at = mounted && mounted.interior ? mounted.interior.figurePoint(target.agent, true) : null;
      return at ? { x: f.x + at.x / p, y: f.y + at.y / p, w: 1, h: 1 } : null;
    }
    const lot = plan.lots.find((l) => l.b.x === f.b.x && l.b.y === f.b.y && l.i === f.i);
    return { x: f.x, y: f.y, w: f.w, h: lot ? lot.y + LOT_PX.h - f.y : f.h };
  }
  const control = createCameraControl({
    now: clock.now, reduced: clock.reduced, levels: LEVELS, zInt: zInt(desk), flyPath, frameOf,
    bounds: () => {
      const e = plan ? plan.extent : { x: 0, y: 0, w: 800, h: 600 };
      return { x: e.x - 160, y: e.y - 160, w: e.w + 320, h: e.h + 320 };
    },
    apply: (t) => {
      cam.style.setProperty("--wb-cam-x", `${t.ox}px`);
      cam.style.setProperty("--wb-cam-y", `${t.oy}px`);
      cam.style.setProperty("--wb-cam-s", String(t.scale));
      loop.requestRender();
    },
    rezoom: (l) => { level = l; p = l; replace = true; if (hooks.onLevel) hooks.onLevel(l); loop.requestRender(); },
    marked: () => {},
    frames: () => loop.requestRender(),
    remeasure: () => control.measure(measure()),
    figures: () => new Map(),
    footOf: (f) => ({ x: /** @type {any} */ (f).at ? /** @type {any} */ (f).at.x : 0, y: /** @type {any} */ (f).at ? /** @type {any} */ (f).at.y : 0 }),
    selected: () => null,
  });
  if (cityRest) control.setCityRest(cityRest);
  /** a placed level changed: every piece is placed again at the frame's start */
  let replace = true;

  // --- the loop --------------------------------------------------------------------------------------------------------------------------------------------
  const loop = createLoop({ raf: clock.raf, caf: clock.caf, render: (t) => frame(t), hidden: clock.hidden, reduced: clock.reduced });
  let movedAt = 0;

  // --- the ground and the light tiles ----------------------------------------------------------------------------------------------------------------------
  /** @type {Map<string, { el: HTMLElement, canvas: HTMLCanvasElement | null, tx: number, ty: number, m: number, asked: boolean }>} */
  const tiles = new Map();
  /** @type {Map<string, HTMLCanvasElement>} the tiles' canvases kept past their attachment */
  const kept = new Map();
  /** @type {Map<string, { el: HTMLElement, canvas: HTMLCanvasElement, tx: number, ty: number }>} */
  const lightTiles = new Map();
  /** The ring's tiles asked for and not kept yet. @type {Set<string>} */
  const asking = new Set();
  /** @type {(() => boolean)[]} the strips left to upload, nearest the centre first */
  const uploads = [];
  const dressed = () => model.dress;

  /** Make the tile's element. @param {number} tx @param {number} ty @param {number} m */
  function tileBox(tx, ty, m) {
    const box = h("div", { class: "wb-scr-02-tile", "data-mip": String(m) });
    box.style.setProperty("background-color", painter.fallbacks.lawn(dressed()));
    return { el: box, canvas: null, tx, ty, m, asked: false };
  }

  /** Ask for a ground or low tile's picture, once. @param {string} key @param {{ tx: number, ty: number, m: number, asked: boolean, el: HTMLElement, canvas: HTMLCanvasElement | null }} t @param {number} priority */
  function askTile(key, t, priority) {
    if (t.asked || !plan) return;
    t.asked = true;
    const spec = { plan, decor: model.decor, dress: dressed(), tx: t.tx, ty: t.ty };
    const job = t.m >= 0.5 ? painter.ground({ ...spec, m: /** @type {1 | 0.5} */ (t.m) }, priority) : painter.low({ ...spec, m: t.m }, priority);
    job.then((px) => {
      asking.delete(key);
      if (!px || disposed) return;
      const canvas = blank(px);
      if (!canvas) return;
      kept.set(key, canvas);
      uploads.push(uploader(canvas, px));
      pending.push(() => { if (tiles.get(key)) showTile(key); });
      loop.requestRender();
    }, () => { t.asked = false; asking.delete(key); });
  }
  /** @type {(() => void)[]} done-callbacks of the uploads, run when their strips are all in */
  const pending = [];

  /** Put a tile's canvas in its box. @param {string} key */
  function showTile(key) {
    const t = tiles.get(key);
    const canvas = kept.get(key);
    if (t && canvas && t.canvas !== canvas) {
      t.canvas = canvas;
      t.el.replaceChildren(canvas);
    }
  }

  /** The tile's key: the plan's blocks, lots and decor that meet its window, the dress, the tile and the mip (M10). @param {number} tx @param {number} ty @param {number} m */
  const tileKey = (tx, ty, m) => (plan ? painter.keys.tile(plan, model.decor, dressed(), tx, ty, m) : `${tx},${ty},${m}`);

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

  /** The tiles the view meets at the live zoom's mip, ring 1, attached and asked for; the rest detached (a canvas past the margin freed). @param {{ x0: number, y0: number, x1: number, y1: number }} view @param {number} z */
  function syncTiles(view, z) {
    if (!plan) { groundLayer.replaceChildren(); tiles.clear(); return; }
    const chunks = chunksOf(view, z, dpr(), 1);
    // the pieces attached are the tiles the view meets (at most (view / side + 2) a side); the ring around them is asked for and kept, never attached
    const inner = chunksOf(view, z, dpr(), 0);
    const wanted = new Set();
    const side = chunks.side;
    const centre = { x: (view.x0 + view.x1) / 2, y: (view.y0 + view.y1) / 2 };
    const ordered = [...chunks.tiles].sort((s, u) => Math.hypot((s.tx + 0.5) * side - centre.x, (s.ty + 0.5) * side - centre.y) - Math.hypot((u.tx + 0.5) * side - centre.x, (u.ty + 0.5) * side - centre.y));
    ordered.forEach((spec, order) => {
      const key = tileKey(spec.tx, spec.ty, chunks.m);
      wanted.add(key);
      const attached = spec.tx >= inner.tx0 && spec.tx <= inner.tx1 && spec.ty >= inner.ty0 && spec.ty <= inner.ty1;
      let t = tiles.get(key);
      if (!attached) {
        // the ring: its picture is asked for and kept, the tile is attached when the view reaches it
        if (t) { t.el.remove(); tiles.delete(key); }
        if (!kept.has(key) && !asking.has(key)) {
          asking.add(key);
          const ghost = { el: h("div"), canvas: null, tx: spec.tx, ty: spec.ty, m: chunks.m, asked: false };
          askTile(key, ghost, order + 100);
          ghost.asked = true;
        }
        return;
      }
      if (!t) {
        t = tileBox(spec.tx, spec.ty, chunks.m);
        tiles.set(key, t);
        groundLayer.append(t.el);
        showTile(key);
      }
      if (!kept.has(key)) askTile(key, t, order);
      else showTile(key);
      if (replace || !t.el.getAttribute("data-placed")) {
        const at = spec.tx * side * p;
        const to = spec.ty * side * p;
        t.el.style.setProperty("left", `${at}px`);
        t.el.style.setProperty("top", `${to}px`);
        t.el.style.setProperty("width", `${side * p}px`);
        t.el.style.setProperty("height", `${side * p}px`);
        t.el.className = `wb-scr-02-tile ${mipOf(p, dpr()).cls}`;
        t.el.setAttribute("data-placed", "");
      }
    });
    for (const [key, t] of tiles) if (!wanted.has(key)) { t.el.remove(); tiles.delete(key); }
    // the canvases kept: the attached set plus a margin; the oldest past it is freed
    if (kept.size > wanted.size + TILE_MARGIN) {
      for (const [key, canvas] of kept) {
        if (kept.size <= wanted.size + TILE_MARGIN) break;
        if (wanted.has(key)) continue;
        kept.delete(key);
        free(canvas);
      }
    }
    // the placed level changed: every attached tile is re-placed with the new `p` on the next frame
  }

  // --- the light tiles (3.4, 6.8) ----------------------------------------------------------------------------------------------------------------------------
  /** The scene of the outside light: the ambient, the street lamps and the windows' spill of the mounted interiors, in world px. */
  function lightScene() {
    const lamps = model.decor.filter((it) => it.kind === "lamp").map((it) => ({ x: it.x, y: it.y }));
    /** @type {any[]} */
    const spill = [];
    /** @type {any[]} */
    const glows = [];
    for (const [id, m] of mountedOf) {
      const f = footOf(id);
      if (!f || !m.interior || m.hidden) continue;
      for (const hl of m.interior.spill()) spill.push({ ...hl, cx: hl.cx + f.x, cy: hl.cy + f.y });
    }
    return { ambient: ambient(), lamps, spill, glows };
  }

  /** Repaint one light tile that is out of date, on the main thread with `drawLightMap`: the nearest the centre first. @param {{ x0: number, y0: number, x1: number, y1: number }} view */
  function paintLight(view) {
    if (!plan) return false;
    const x0 = Math.floor(view.x0 / LIGHT_TILE) - 0;
    const x1 = Math.floor(view.x1 / LIGHT_TILE);
    const y0 = Math.floor(view.y0 / LIGHT_TILE);
    const y1 = Math.floor(view.y1 / LIGHT_TILE);
    const scene = lightScene();
    const wanted = new Set();
    const list = [];
    for (let ty = y0; ty <= y1; ty++) for (let tx = x0; tx <= x1; tx++) list.push({ tx, ty });
    for (const { tx, ty } of list) {
      const key = `${tx},${ty}`;
      wanted.add(key);
      let t = lightTiles.get(key);
      if (!t) {
        const canvas = document.createElement("canvas");
        canvas.width = Math.ceil(LIGHT_TILE * LIGHT_SCALE);
        canvas.height = Math.ceil(LIGHT_TILE * LIGHT_SCALE);
        const box = h("div", { class: "wb-scr-02-light" }, canvas);
        box.style.setProperty("left", `${tx * LIGHT_TILE * p}px`);
        box.style.setProperty("top", `${ty * LIGHT_TILE * p}px`);
        box.style.setProperty("width", `${LIGHT_TILE * p}px`);
        box.style.setProperty("height", `${LIGHT_TILE * p}px`);
        box.setAttribute("data-placed", String(p));
        lightLayer.append(box);
        t = { el: box, canvas, tx, ty };
        lightTiles.set(key, t);
        stale.add(key);
      } else if (t.el.getAttribute("data-placed") !== String(p)) {
        t.el.style.setProperty("left", `${tx * LIGHT_TILE * p}px`);
        t.el.style.setProperty("top", `${ty * LIGHT_TILE * p}px`);
        t.el.style.setProperty("width", `${LIGHT_TILE * p}px`);
        t.el.style.setProperty("height", `${LIGHT_TILE * p}px`);
        t.el.setAttribute("data-placed", String(p));
      }
    }
    for (const [key, t] of lightTiles) if (!wanted.has(key)) { t.el.remove(); free(t.canvas); lightTiles.delete(key); stale.delete(key); }
    if (lightDirty) { for (const key of lightTiles.keys()) stale.add(key); lightDirty = false; }
    const next = [...stale].find((key) => lightTiles.has(key));
    if (!next) return false;
    stale.delete(next);
    const t = /** @type {NonNullable<ReturnType<typeof lightTiles.get>>} */ (lightTiles.get(next));
    const ctx = contextOf(t.canvas);
    if (ctx) drawLightMap(ctx, paintLightTile(scene, { x: t.tx * LIGHT_TILE, y: t.ty * LIGHT_TILE, w: LIGHT_TILE, h: LIGHT_TILE }), LIGHT_SCALE);
    return stale.size > 0;
  }
  /** @type {Set<string>} the light tiles to repaint */
  const stale = new Set();

  // --- the buildings ---------------------------------------------------------------------------------------------------------------------------------------
  /**
   * @typedef {{ id: string, box: HTMLElement, facade: HTMLElement, canvas: HTMLCanvasElement | null, facadeKey: string, asked: string, interior: ReturnType<typeof createInterior> | null,
   *   key: string, ready: boolean, readyAt: number, asleep: boolean, hidden: boolean, wrap: HTMLElement | null, drawnKey: string, r: number, shown: boolean, tint: HTMLElement }} Mounted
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
    const tint = h("div", { class: "wb-scr-02-tint", "aria-hidden": "true" });
    box.append(facade, tint);
    m = { id, box, facade, canvas: null, facadeKey: "", asked: "", interior: null, key: "", ready: false, readyAt: 0, asleep: true, hidden: true, wrap: null, drawnKey: "", r: 0, shown: true, tint };
    mountedOf.set(id, m);
    return m;
  }

  /** The facade's picture, asked for at the mip of the live level and drawn when it comes. @param {Mounted} m @param {Footprint} f @param {number} priority */
  function facadeOf(m, f, priority) {
    const data = model.facades[f.id];
    if (!data) return;
    const night = ambient().night >= 0.12;
    const lit = night && !m.ready ? data.nightBays : night ? data.nightBays : [];
    const mip = mipOf(p, dpr()).m;
    const spec = { dress: dressed(), id: f.id, seed: data.seed, lit, w: f.w, floors: data.floors, m: mip };
    const key = painter.keys.facade(spec);
    if (key === m.facadeKey || key === m.asked) return;
    m.asked = key;
    painter.facade({ ...spec, entranceX: undefined }, priority).then((px) => {
      if (!px || disposed || m.asked !== key) return;
      const canvas = blank(px);
      if (!canvas) return;
      const old = m.canvas;
      uploads.push(uploader(canvas, px));
      pending.push(() => {
        if (m.asked !== key) { free(canvas); return; }
        m.canvas = canvas;
        m.facadeKey = key;
        m.facade.replaceChildren(canvas);
        if (old) free(old);
      });
      loop.requestRender();
    }, () => { if (m.asked === key) m.asked = ""; });
  }

  /** The interior's pictures and its pieces, asked once for a key; resolves into the picture cache. @param {string} id @param {{ key: string, world: BuildingWorld }} entry @param {number} priority */
  function askInterior(id, entry, priority) {
    const world = entry.world;
    if (!world.plan) return;
    const key = pictureKey(world.dress ? String(world.dress) : null, world.plan);
    if (painter.caches.interiors.get(key) || asked.has(key)) return;
    asked.add(key);
    const dress = world.dress ? String(world.dress) : null;
    Promise.all([painter.interior(dress, world.plan, priority), painter.occluders(dress, world.plan, priority)]).then(([px, occ]) => {
      asked.delete(key);
      if (!px || disposed) return;
      painter.caches.interiors.set(key, { px, pieces: occ && occ.pieces ? occ.pieces : [] });
      loop.requestRender();
    }, () => { asked.delete(key); });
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
      const interior = createInterior({
        layout: desk, paint, handlers: hooks.interiorHandlers ? hooks.interiorHandlers(m.id) : {}, clock, twin: false, outside: false, start: ambient(),
        shown: () => !m.asleep, hooks: {},
      });
      interior.el.classList.add("wb-scr-02-int");
      m.interior = interior;
      m.wrap = interior.el;
      m.box.append(interior.el);
    }
    if (m.key !== entry.key) {
      m.key = entry.key;
      m.interior.set(entry.world);
      if (model.light) lights.setClock(model.light, clock.wall ? clock.wall() : null);
      m.ready = false;
      m.readyAt = clock.now();
      m.ready = true;
      m.drawnKey = entry.key;
    }
  }

  // --- the frame -------------------------------------------------------------------------------------------------------------------------------------------
  /** @type {Map<string, HTMLElement>} */
  const labelEls = new Map();

  /** The labels, in screen space: culled by collision in the plan's order, the focused or pointed one first (3.2, 6.7). */
  function drawLabels() {
    if (!plan) { labelLayer.replaceChildren(); labelEls.clear(); return; }
    const c = control.camera;
    const z = c.zoom;
    const viewBox = { x: 0, y: 0, w: c.viewW, h: c.viewH };
    mode = labelMode(a, mode);
    const order = [...plan.buildings];
    const first = focus || pointed;
    if (first) order.sort((s, u) => (u.id === first ? 1 : 0) - (s.id === first ? 1 : 0));
    /** @type {Box[]} */
    const taken = [];
    const shown = new Set();
    for (const f of order) {
      const name = (model.projects.find((q) => q.id === f.id) || { name: f.id }).name;
      const width = Math.min(LABEL_W.max, Math.max(LABEL_W.min, name.length * 8 + 36));
      const top = mode === "city";
      const sx = (f.x + f.w / 2 - c.x) * z + c.viewW / 2;
      const sy = ((top ? f.y : f.y + f.h) - c.y) * z + c.viewH / 2 + (top ? 0 : BELOW);
      const box = { x: sx - width / 2, y: top ? sy - LABEL_H : sy, w: width, h: LABEL_H };
      if (!meets(box, viewBox)) continue;
      if (taken.some((t) => meets(t, box))) continue;
      taken.push(box);
      shown.add(f.id);
      let label = labelEls.get(f.id);
      const marked = pointed === f.id;
      const sig = `${name}|${marked}`;
      if (!label || label.getAttribute("data-sig") !== sig) {
        label = buildingLabel({ name, selected: marked });
        label.classList.add("wb-scr-02-blabel");
        label.setAttribute("data-sig", sig);
        label.setAttribute("data-project", f.id);
        const old = labelEls.get(f.id);
        if (old) old.remove();
        labelEls.set(f.id, label);
      }
      label.classList.toggle("is-below", !top);
      label.style.setProperty("max-width", `${width}px`);
      placeAt(label, Math.round(sx), Math.round(sy));
      if (label.parentNode !== labelLayer) labelLayer.append(label);
    }
    for (const [id, label] of labelEls) if (!shown.has(id)) { label.remove(); labelEls.delete(id); }
  }

  /** The twin list: the projects in the plan's order in the city mode; in the interior mode the focused building's entries, then the other projects. */
  function drawTwin() {
    if (!plan) { twinPlace.hidden = true; return; }
    twinPlace.hidden = false;
    const projects = plan.buildings.map((f) => model.projects.find((q) => q.id === f.id)).filter(Boolean);
    const others = projects.map((q) => /** @type {any} */ ({ kind: "project", id: q && q.id, name: q && q.name }));
    const m = focus ? mountedOf.get(focus) : null;
    if (mode === "interior" && focus && m && m.interior) {
      twin.set({ title: (model.projects.find((q) => q.id === focus) || { name: focus }).name, entries: [...m.interior.twinEntries(), ...others.filter((e) => e.id !== focus)] });
    } else {
      twin.set({ title: WORLD_WORDS.projects, entries: others });
    }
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

  /** One frame (6.2, 8.3). @param {number} t */
  function frame(t) {
    if (disposed) return;
    const start = clock.now();
    const moving = control.tick(new Map(), t);
    const c = control.camera;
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
    // labels first (the budget's first item), then the rest while it lasts
    drawLabels();
    const spent = () => clock.now() - start >= BUDGET_MS;

    // tiles
    syncTiles(view, z);

    // buildings: containers for those near the view, their facades asked for, their pieces placed
    const near = nearOf(mount, view);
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
        own.box.style.setProperty("--wb-int-w", `${f.w * Math.max(p, 0.5)}px`);
        own.box.style.setProperty("--wb-int-h", `${f.h * Math.max(p, 0.5)}px`);
        own.box.setAttribute("data-placed", String(p));
      }
      const data = model.facades[f.id];
      if (data) {
        own.facade.style.setProperty("background-color", painter.fallbacks.wall(data.seed));
        own.box.setAttribute("data-floors", String(data.floors));
      }
      facadeOf(own, f, 0);
      own.tint.style.setProperty("opacity", String(Math.min(0.6, ambient().night * 0.6)));
    }

    // interiors: the wanted ones are mounted, kept asleep or disposed; those near are painted ahead
    const wanted = wantedOf(mount, freeView, a, desk).filter((id) => model.interiors[id]);
    const kept3 = keep(recent, wanted, ASLEEP_MAX);
    recent = kept3.recent;
    for (const id of kept3.dispose) {
      const m = mountedOf.get(id);
      if (m && m.interior) { m.interior.dispose(); m.interior.el.remove(); m.interior = null; m.wrap = null; m.key = ""; m.ready = false; }
    }
    const signature = `${kept3.awake.join(",")}|${kept3.asleep.join(",")}`;
    if (signature !== lastMounted) { lastMounted = signature; if (hooks.onInteriors) hooks.onInteriors({ wanted: kept3.awake, near }); }
    for (const [id, entry] of Object.entries(model.interiors)) askInterior(id, entry, kept3.awake.includes(id) ? 0 : 5);
    for (const id of kept3.awake) {
      const entry = model.interiors[id];
      const m = mountedOf.get(id);
      if (!entry || !m || !pictured(entry)) continue;
      if (spent() && m.interior) continue;
      m.asleep = false;
      mountInterior(m, entry);
    }
    for (const id of kept3.asleep) {
      const m = mountedOf.get(id);
      if (m && m.interior) { m.asleep = true; m.interior.sleep(); }
    }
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
      if (!m.hidden) m.interior.place(p, a * ramp);
      // the facade stays visible until the interior covers it fully; a not-ready building shows it at every zoom
      m.facade.hidden = !m.hidden && a * ramp >= 1 && !moving && !replace;
      m.tint.hidden = m.facade.hidden;
    }
    const readyMoving = [...mountedOf.values()].some((m) => m.interior && !m.hidden && m.r < 1 && a > 0 && !clock.reduced());
    if (!wasA && a > 0) lightDirty = true;

    // the near buildings, at rest: their reads are held for the paint-ahead (once per rest)
    if (!moving && restFrom !== movedAt) {
      restFrom = movedAt;
      const sig = near.join(",");
      if (sig !== lastNear) { lastNear = sig; if (hooks.onNear) hooks.onNear(near); }
    }

    // the focus: read once the camera has rested for SETTLE_MS after a move
    if (control.moved() && !moving) {
      const rest = t - movedAt;
      const read = settledOf({
        restMs: rest, moved: true, z, layout: desk, centre: { x: c.x, y: c.y }, buildings: mount, focus,
        following: null,
      });
      if (read.read) {
        control.clearMoved();
        if (read.focus !== focus) { focus = read.focus; if (hooks.onFocus) hooks.onFocus(focus); }
        const rested = control.camera;
        if (rested.zoom < zInt(desk)) control.setCityRest({ x: rested.x, y: rested.y, zoom: rested.zoom });
        drawTwin();
      }
    }
    if (moving) movedAt = t;
    else if (!movedAt) movedAt = t;

    // the light: one tile at most per frame, never during a move
    let lightLeft = false;
    if (!moving && !spent() && !replace) lightLeft = paintLight(view);
    else if (lightDirty && !moving) lightLeft = true;

    // uploads, nearest first, while the budget lasts (the first always runs)
    let first = true;
    while (uploads.length && (first || !spent())) {
      first = false;
      const step = uploads[0];
      if (!step()) { uploads.shift(); const done = pending.shift(); if (done) done(); }
    }

    // caches: the interiors' pictures are the mounted plus the asleep ones plus a margin
    const pictures = new Set();
    for (const [, entry] of Object.entries(model.interiors)) if (entry.world.plan) pictures.add(pictureKey(entry.world.dress ? String(entry.world.dress) : null, entry.world.plan));
    painter.caches.interiors.keep(pictures, 6);

    // the loop entries: moving or waiting work is a frame on every browser frame, the settle is ambient
    if (moving || uploads.length || busy || lightLeft || readyMoving) loop.start("move");
    else loop.stop("move");
    if (control.moved()) loop.start("settle", { ambient: true });
    else loop.stop("settle");
    if (busy) loop.start("paint");
    else loop.stop("paint");
  }

  // --- the pointer -----------------------------------------------------------------------------------------------------------------------------------------
  /** The footprint under a world point, or null. @param {{ x: number, y: number }} w */
  function footprintAt(w) {
    return (plan && plan.buildings.find((f) => w.x >= f.x && w.x < f.x + f.w && w.y >= f.y && w.y < f.y + f.h)) || null;
  }

  /**
   * What a point is over (3.4, R3-M3): a figure or a room of a mounted, ready interior, else a building (a not-ready building at interior level included), else null.
   * @param {unknown} target @param {{ x: number, y: number }} at screen
   * @returns {{ type: "agent" | "room" | "building", id: string, project?: string } | null}
   */
  function pick(target, at) {
    const w = control.camera.screenToWorld(at.x, at.y);
    const f = footprintAt(w);
    if (!f) return null;
    const m = mountedOf.get(f.id);
    if (m && m.interior && !m.hidden && a > 0) {
      const hit = m.interior.pick(target, { x: (w.x - f.x) * p, y: (w.y - f.y) * p }, true);
      if (hit) return { ...hit, project: f.id };
    }
    return { type: "building", id: f.id };
  }

  const detach = attachInput(el, control.input, {
    ignore: (target) => twin.el.contains(/** @type {any} */ (target)),
    pick: (e, at) => /** @type {any} */ (pick(e.target, at)),
    click: (/** @type {any} */ hit) => { if (hit && hit.type === "building" && hooks.onOpen) hooks.onOpen(hit.id); },
    doubleClick: (/** @type {any} */ hit) => { if (hit && hit.type === "building") flyTo({ kind: "building", id: hit.id }); },
    hover: (x, y, on) => { if (!on) { point(null); return; } const h2 = pick(null, { x, y }); point(h2 ? h2.id : null); },
    interact: () => { control.interact(); movedAt = clock.now(); loop.requestRender(); },
    overview: () => control.backToCity(),
    zoomStep: (steps, sx, sy) => control.zoomStep(steps, sx, sy),
  }, { now: clock.now });

  /** @param {import("../office/camera-control.js").HomeTarget} target */
  function flyTo(target) {
    control.flyTo(target);
    loop.requestRender();
  }

  /** the world's key: the plan's, so that a mount keeps the camera for the same city */
  const key = () => (plan ? plan.key : "");

  /** The world's API (7.5). */
  const made = {
    el, twinPlace, twin, control,
    /** @param {WorldModel} next */
    set(next) {
      const dressChanged = next.dress !== model.dress || next.plan !== model.plan || next.decor !== model.decor;
      model = next;
      const before = plan;
      plan = next.plan;
      if (dressChanged) { for (const t of tiles.values()) t.asked = false; for (const [k, c] of kept) { free(c); kept.delete(k); } for (const t of tiles.values()) { t.canvas = null; t.el.replaceChildren(); } stale.clear(); lightDirty = true; }
      if (plan && plan !== before) {
        control.measure(measure());
        control.start({ kind: "city" }, given, 0.25, { cityRest });
        replace = true;
      }
      if (next.light) lights.setClock(next.light, clock.wall ? clock.wall() : null);
      for (const [id, m] of mountedOf) if (!plan || !plan.buildings.some((f) => f.id === id)) { m.box.remove(); if (m.interior) m.interior.dispose(); mountedOf.delete(id); }
      drawTwin();
      loop.requestRender();
    },
    /** The frame's measure; measured at once and again by `reframe`. @param {typeof measure} fn */
    setMeasure(fn) { measure = fn; control.measure(measure()); loop.requestRender(); },
    reframe() { control.measure(measure()); loop.requestRender(); },
    fit() { control.backToCity(); loop.requestRender(); },
    /** @param {number} steps */
    zoomBy(steps) { control.zoomStep(steps); loop.requestRender(); },
    flyTo,
    backToCity() { control.backToCity(); loop.requestRender(); },
    focus: () => focus,
    key: () => key,
    level: () => level,
    /** @param {string} project @param {string} agent */
    select(project, agent) { const m = mountedOf.get(project); if (m && m.interior) m.interior.select(agent); },
    /** @param {string} project @param {string} agent */
    follow(project, agent) { const m = mountedOf.get(project); if (m && m.interior) { m.interior.select(agent); flyTo({ kind: "agent", project, agent }); } },
    unfollow() { control.unfollow(); },
    following: () => control.following(),
    /** @param {string} project @param {string} room */
    showRoom(project, room) { const m = mountedOf.get(project); return Boolean(m && m.interior && m.interior.showRoom(room)); },
    /** @param {string} project @param {string} agent */
    showAgent(project, agent) { const m = mountedOf.get(project); return Boolean(m && m.interior && m.interior.showAgent(agent)); },
    pulse() { for (const m of mountedOf.values()) if (m.interior) m.interior.pulse(); if (model.light) lights.minute(clock.wall ? clock.wall() : null); },
    wake() { for (const m of mountedOf.values()) if (m.interior && !m.asleep) m.interior.wake(); loop.requestRender(); },
    clear() { for (const m of mountedOf.values()) if (m.interior) m.interior.clear(); },
    /** a key press for the camera @param {any} e @param {unknown} target */
    keyPress(e, target) {
      const act = keyAction(e, target);
      if (!act) return null;
      if ("pan" in act) { control.interact(); control.input.panBy(act.pan[0], act.pan[1]); } else if ("zoom" in act) control.zoomStep(act.zoom); else control.backToCity();
      if (typeof e.preventDefault === "function") e.preventDefault();
      loop.requestRender();
      return act;
    },
    pick,
    /** what a test reads: the fade, the mode, the placed level and the attached counts */
    stats: () => ({ a, mode, p, zoom: control.camera.zoom, models: Object.keys(model.interiors).length, asked: asked.size, tiles: tiles.size, lights: lightTiles.size, mounted: [...mountedOf.values()].filter((m) => m.interior && !m.hidden).length, uploads: uploads.length }),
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
      for (const c of kept.values()) free(c);
      kept.clear();
    },
  };
  return made;
}
