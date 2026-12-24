// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/render/lighting.ts, client/src/world/sim/behavior.ts and client/src/world/render/renderer.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; the light map is a list of operations that a block paints, not a canvas; it is one multiply layer over the art, the pieces and the figures, and the dark of a room whose light is off is folded into it as a multiply by the shade colour, not laid over; lightLevel comes from sim/behavior.ts; a room is lit while a figure's feet are in it (no light switch, claims, shells or build animation); the break room is the presence-lit area, the Reception, the Archive and the control room are always lit; the street lamps are given by the top left of their picture and anchored at their foot; the time is checked when the wall minute changes, not every 4 s; drawGlows and the sunbeams are not ported; the frame loop is the interface's and the clock is given. Also: the corridor radiates no light onto a window (the source gives 1; it has no window here). Also: a scene of an interior drawn alone (`outside: false`) has no street lamps and a footprint's size, `spillOf` lists the window spill apart from the map, and `createLighting` may begin at a given ambient (`start`). Also: `paintLightTile` lists what falls in one tile of the city's outside light (CITY-WORLD, 6.8).
// MIT License
//
// Copyright (c) 2026 Márcio Junior // validate: allow english-only -- the copyright holder's name
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in all
// copies or substantial portions of the Software.
//
// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
// IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
// FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
// AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
// LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
// OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
// SOFTWARE.

// The light of the day and night cycle: a light map (the outside darkened and blued, the interiors lit, the halos of the lamps) that the view multiplies
// over the scene, and the controller that decides it: the hour and the mode, the fade of the ambient, and the light of each room by who is in it. The
// colours come from daylight.js (pure). Here the map is data, a list of operations that a block paints; the controller is given the clock and the frame.
//
// Cost: by full day with every room occupied nothing is drawn. Otherwise the map (half the picture's resolution) is only made again when its key changes
// (the ambient in steps, the light of the rooms), and the frame loop runs only while something moves.

import { TILE } from "./building/constants.js";
import { FURNITURE } from "./art/api.js";
import { OUTSIDE, outsideGeo } from "./art/decor/scenes.js";
import { lamp } from "./art/decor/kit.js";
import { SIZES } from "./city/sizes.js";
import { createLoop } from "./loop.js";
import { WHITE, ambientAt, ambientDistance, approachAmbient, effectiveHour, isNeutral, localHourOf, mixRgb, rgbCss } from "./daylight.js";

export { rgbCss };

/** @typedef {import("./daylight.js").Ambient} Ambient */
/** @typedef {import("./daylight.js").Rgb} Rgb */
/** @typedef {import("./daylight.js").DaylightMode} DaylightMode */
/** @typedef {import("./building/plan.js").Plan} Plan */
/** @typedef {{ x: number, y: number, w: number, h: number }} Rect */

/** Picture pixels per pixel of the light map. */
export const MAP_SCALE = 2;
/** The duration (ms) of the change when the setting or the hour changes. */
export const FADE_MS = 1_200;
export const LAMP_WARM = /** @type {Rgb} */ ([255, 236, 196]);
export const STREET_WARM = /** @type {Rgb} */ ([255, 214, 150]);
/** The light of a bonfire, warmer than a street lamp's. */
export const FIRE_WARM = /** @type {Rgb} */ ([255, 160, 80]);
export const SCREEN_COOL = /** @type {Rgb} */ ([196, 222, 255]);
/** The hour a world reads in Automatic when it has no zone or no wall clock: full day, the neutral light. */
export const NO_CLOCK_HOUR = 12;
/** A room first seen takes its state at once: its light changed this long ago (ms), long past a flicker. */
const SETTLED_MS = 10_000;
/** The longest step of the fades (ms). */
const STEP_CAP_MS = 250;
/** The shade colour of a room whose light is off. */
const SHADE = /** @type {Rgb} */ ([8, 12, 36]);

/**
 * The light level (0 to 1) of the animation of a room's light turning on or off. On: a few flickers before it holds. Off: a slight tremble and a fade of
 * about 0.6 s.
 * @param {boolean} on
 * @param {number} elapsedMs
 * @returns {number}
 */
export function lightLevel(on, elapsedMs) {
  const e = Math.max(0, elapsedMs);
  if (on) {
    if (e < 70) return 0.75;
    if (e < 160) return 0.1;
    if (e < 220) return 0.9;
    if (e < 330) return 0.25;
    return Math.min(1, 0.25 + (e - 330) / 220);
  }
  if (e < 60) return 0.55;
  if (e < 120) return 0.95;
  return Math.max(0, 0.95 * (1 - (e - 120) / 480));
}

/**
 * @typedef {object} LightRoom
 * @property {string} id the room's key, or break, reception, archive, control, corridor, empty-<i>
 * @property {"area" | "unlit" | "presence" | "lit" | "corridor"} kind
 * @property {Rect} rect in picture pixels
 * @property {Rect} shade the part of the rectangle the room's own light covers (the rectangle when the layout has none)
 * @property {boolean} south whether the room stands in the south row
 * @property {{ ax: number, ay: number }[]} floorLamps
 * @property {{ ax: number, ay: number }[]} machines
 */

/**
 * @typedef {object} LightScene
 * @property {number} w the picture's size
 * @property {number} h
 * @property {{ x: number, y: number, w: number, h: number }} building the interior's rectangle in the picture
 * @property {LightRoom[]} rooms
 * @property {{ x: number, y: number }[]} lamps the street lamps' feet
 * @property {{ cx: number, top: boolean, room: string }[]} windows
 * @property {boolean} [outside] false for a scene of an interior drawn alone (the world's): no street lamps, and no window spill in its map (`spillOf` lists it for
 *   the outside light); absent or true is the whole picture's scene
 */

/** @type {{ w: number, h: number } | null} */
let lampSize = null;

/** The street lamp's size, read once from the art. @returns {{ w: number, h: number }} */
function lampBox() {
  if (!lampSize) {
    const l = lamp();
    lampSize = { w: l.w, h: l.h };
  }
  return lampSize;
}

/**
 * What the light needs of a building, in picture pixels (building pixels plus `origin`). Pure. With `outside: false` (an interior drawn alone, the world's) the
 * scene has no street lamps, and is sized to the footprint (`plan.w` by `plan.h`) when the plan is real.
 * @param {{ plan: Plan | null, origin: { x: number, y: number }, size: { w: number, h: number }, outside?: boolean }} options
 * @returns {LightScene}
 */
export function lightSceneOf({ plan, origin, size, outside = true }) {
  // a hand-made world may hold no plan, or a stub of one with no rooms: it is lit as the default building with no rooms
  const real = Boolean(plan && Array.isArray(plan.rooms) && typeof plan.w === "number" && typeof plan.h === "number");
  const geo = plan && real ? outsideGeo(plan.w, plan.h) : { OUTSIDE };
  const box = lampBox();
  const lamps = !outside ? [] : [...geo.OUTSIDE.upperLamps, ...geo.OUTSIDE.lowerLamps].map((l) => ({ x: l.x + box.w / 2, y: l.y + box.h - 2 }));
  /** @type {LightRoom[]} */
  const rooms = [];
  /** @type {LightScene["windows"]} */
  const windows = [];
  const bw = plan && real ? plan.w : 0;
  const bh = plan && real ? plan.h : 0;
  let empties = 0;
  for (const room of plan && real ? plan.rooms : []) {
    const rect = { x: room.px.x + origin.x, y: room.px.y + origin.y, w: room.px.w, h: room.px.h };
    const sh = room.layout.shade;
    const shade = sh ? { x: sh.x + origin.x, y: sh.y + origin.y, w: sh.w, h: sh.h } : rect;
    /** @type {LightRoom["kind"]} */
    let kind = "lit";
    let id = String(room.role);
    if (room.role === "area") {
      kind = room.key !== null && room.lit ? "area" : "unlit";
      id = room.key !== null ? room.key : `empty-${empties++}`;
    } else if (room.role === "break") kind = "presence";
    else if (room.role === "corridor") kind = "corridor";
    /** @type {LightRoom} */
    const entry = { id, kind, rect, shade, south: rect.y + rect.h >= origin.y + bh && rect.y !== origin.y, floorLamps: [], machines: [] };
    for (const f of room.layout.furniture) {
      if (f.kind !== "floor_lamp" && f.kind !== "vending_machine") continue;
      const fp = FURNITURE[f.kind].footprint;
      const at = { ax: (f.tx + fp.w / 2) * TILE + (f.dx ?? 0) + origin.x, ay: (f.ty + fp.h) * TILE + (f.dy ?? 0) + origin.y };
      (f.kind === "floor_lamp" ? entry.floorLamps : entry.machines).push(at);
    }
    for (const it of room.layout.wallItems) if (it.kind === "window") windows.push({ cx: it.cx + origin.x, top: rect.y === origin.y, room: id });
    rooms.push(entry);
  }
  const fitted = !outside && real ? { w: bw, h: bh } : size;
  return { w: fitted.w, h: fitted.h, building: { x: origin.x, y: origin.y, w: bw, h: bh }, rooms, lamps, windows, ...(outside ? {} : { outside: false }) };
}

/**
 * @typedef {object} LightMap
 * @property {number} w picture pixels
 * @property {number} h
 * @property {boolean} neutral multiplying by this map changes nothing
 * @property {Rgb} fill the outside's colour: the lawn, the trees, the street, the patio and every pixel no room covers
 * @property {{ x: number, y: number, w: number, h: number, rgb: Rgb }[]} rects
 * @property {{ x: number, y: number, w: number, h: number, alpha: number }[]} vignettes
 * @property {{ rgb: Rgb, size: number, cx: number, cy: number, w: number, h: number, alpha: number }[]} halos
 */

/**
 * What a room's level is when the controller has not reached it yet.
 * @param {LightRoom} room
 * @param {Record<string, number>} levels
 * @returns {number}
 */
function levelOf(room, levels) {
  const v = levels[room.id];
  if (typeof v === "number") return v;
  return room.kind === "area" ? 1 : room.kind === "presence" ? 0 : 1;
}

/**
 * A room's colour in the map. The dark of an area room whose light is off is folded in as a multiply by the shade colour (a multiply layer cannot hold a
 * fill laid over).
 * @param {LightRoom} room
 * @param {number} level
 * @param {Ambient} amb
 * @returns {Rgb}
 */
function areaColor(room, level, amb) {
  switch (room.kind) {
    case "area": {
      const lit = mixRgb(WHITE, amb.inside, level);
      const dark = mixRgb(WHITE, SHADE, (1 - level) * (0.74 + 0.1 * amb.night));
      return [Math.round((lit[0] * dark[0]) / 255), Math.round((lit[1] * dark[1]) / 255), Math.round((lit[2] * dark[2]) / 255)];
    }
    case "unlit":
      return WHITE;
    case "presence":
      return mixRgb(amb.dim, amb.inside, level);
    case "lit":
      return amb.inside;
    default:
      return mixRgb(amb.inside, amb.dim, 0.18);
  }
}

/**
 * The halos the lit windows of a scene throw outside: on the lawn to the north of a top window, and on the hedge and the pavement to the south of a room of the
 * south row, in the scene's own pixels. Empty by day. `state` is what the light's `state()` gives (its ambient and its rooms' levels). This is what the map of a
 * whole picture adds, and what an interior drawn alone gives to the outside light.
 * @param {LightScene} scene
 * @param {{ ambient: Ambient, levels: Record<string, number> }} state
 * @returns {LightMap["halos"]}
 */
export function spillOf(scene, state) {
  /** @type {LightMap["halos"]} */
  const halos = [];
  const n = state.ambient.night;
  if (n < 0.12) return halos;
  const k = Math.min(1, (n - 0.12) / 0.5);
  /** @type {Map<string, number>} how much light a room throws out of its windows */
  const radiated = new Map();
  for (const room of scene.rooms) {
    const level = levelOf(room, state.levels);
    radiated.set(room.id, room.kind === "area" ? level : room.kind === "presence" ? 0.4 + 0.6 * level : room.kind === "lit" ? 1 : 0);
  }
  /** @param {number} cx @param {number} cy @param {number} w @param {number} h @param {number} a */
  const halo = (cx, cy, w, h, a) => {
    if (a > 0.01) halos.push({ rgb: STREET_WARM, size: 64, cx, cy, w, h, alpha: Math.min(1, a) });
  };
  const top = scene.building.y;
  for (const w of scene.windows) {
    const l = radiated.get(w.room) || 0;
    if (w.top && l >= 0.3) halo(w.cx, top - 12, 58, 30, 0.55 * k * l);
  }
  for (const room of scene.rooms) {
    const l = radiated.get(room.id) || 0;
    if (!room.south || room.kind === "corridor" || l < 0.3) continue;
    for (const fx of [0.25, 0.75]) halo(room.rect.x + room.rect.w * fx, top + scene.building.h + 16, 96, 30, 0.35 * k * l);
  }
  return halos;
}

/**
 * The light map of a scene for an ambient and the rooms' levels.
 * @param {LightScene} scene
 * @param {Ambient} amb
 * @param {Record<string, number>} levels
 * @returns {LightMap}
 */
export function lightMapOf(scene, amb, levels) {
  const n = amb.night;
  /** @type {LightMap} */
  const map = { w: scene.w, h: scene.h, neutral: false, fill: amb.outside, rects: [], vignettes: [], halos: [] };
  for (const room of scene.rooms) {
    const level = levelOf(room, levels);
    const sized = room.shade.w !== room.rect.w || room.shade.h !== room.rect.h || room.shade.x !== room.rect.x || room.shade.y !== room.rect.y;
    if (sized) map.rects.push({ ...room.rect, rgb: mixRgb(amb.inside, amb.dim, 0.18) });
    map.rects.push({ ...room.shade, rgb: areaColor(room, level, amb) });
    const glow = (room.kind === "area" || room.kind === "presence" ? level : room.kind === "lit" ? 1 : 0) * n;
    if (glow > 0.05) map.vignettes.push({ ...room.shade, alpha: Math.min(1, glow) });
  }
  map.neutral = isNeutral(amb) && scene.rooms.every((r) => r.kind !== "area" || levelOf(r, levels) >= 1);
  if (n < 0.12) return map;
  const k = Math.min(1, (n - 0.12) / 0.5);
  /** @param {Rgb} rgb @param {number} size @param {number} cx @param {number} cy @param {number} w @param {number} h @param {number} a */
  const halo = (rgb, size, cx, cy, w, h, a) => {
    if (a > 0.01) map.halos.push({ rgb, size, cx, cy, w, h, alpha: Math.min(1, a) });
  };
  for (const room of scene.rooms) {
    if (room.kind === "unlit") continue;
    const level = levelOf(room, levels);
    // in the rooms with a light of their own, only while it is on; the common rooms keep their lamps and machines on
    if (room.kind === "area" && level < 0.3) continue;
    const a = room.kind === "area" ? k * level : k;
    for (const f of room.floorLamps) halo(LAMP_WARM, 64, f.ax, f.ay - 6, 92, 66, a);
    for (const m of room.machines) halo(SCREEN_COOL, 48, m.ax, m.ay + 4, 52, 34, 0.9 * a);
  }
  for (const l of scene.lamps) {
    halo(STREET_WARM, 64, l.x, l.y + 6, 120, 84, k);
    halo(STREET_WARM, 64, l.x, l.y - 30, 30, 24, 0.7 * k);
  }
  // the light of the windows falls on the lawn to the north and on the hedge and the pavement to the south (an interior drawn alone leaves it to the outside light)
  if (scene.outside !== false) map.halos.push(...spillOf(scene, { ambient: amb, levels }));
  return map;
}

/** The side of the city's outside light tile, in world px: a 512 px canvas at a quarter of the resolution (CITY-WORLD, 6.8). */
export const LIGHT_TILE = 2048;

/**
 * What falls in one tile of the city's outside light (CITY-WORLD, 6.8, R2-M3): the ambient fill, the halos of the street lamps and of the bonfires, the window spill under each
 * shown interior's lit windows and the glow on the pavement under each lit window of a facade that is not hidden. Pure: it lists, and `drawLightMap`
 * (blocks/world-light.js) draws the list on the main thread. `scene` is `{ ambient, lamps, fires, spill, glows }` in world px (a lamp or a bonfire is its foot, `fires` may be left out, the halos are
 * `spillOf`'s, moved to the world); `tile` is its rectangle `{ x, y, w, h }`, and the halos in the list are relative to its corner. Empty by day: no halo.
 * @param {{ ambient: Ambient, lamps: { x: number, y: number }[], fires?: { x: number, y: number }[], spill: LightMap["halos"], glows: LightMap["halos"] }} scene
 * @param {{ x: number, y: number, w: number, h: number }} tile
 * @returns {{ w: number, h: number, fill: Rgb, rects: LightMap["rects"], vignettes: LightMap["vignettes"], halos: LightMap["halos"] }}
 */
export function paintLightTile(scene, tile) {
  const amb = scene.ambient;
  /** @type {LightMap["halos"]} */
  const halos = [];
  /** @param {LightMap["halos"][number]} hl */
  const add = (hl) => {
    if (hl.alpha <= 0.01) return;
    if (hl.cx + hl.w / 2 < tile.x || hl.cx - hl.w / 2 > tile.x + tile.w || hl.cy + hl.h / 2 < tile.y || hl.cy - hl.h / 2 > tile.y + tile.h) return;
    halos.push({ ...hl, cx: hl.cx - tile.x, cy: hl.cy - tile.y });
  };
  if (amb.night >= 0.12) {
    const k = Math.min(1, (amb.night - 0.12) / 0.5);
    // a lamp is its foot; the head glow sits on the kit lamp's head (3 px under the top of the picture) and the pool on the ground at its foot (CITY-LOOK, M1)
    const head = SIZES.lamp.ay - 3;
    for (const l of scene.lamps) {
      add({ rgb: STREET_WARM, size: 64, cx: l.x, cy: l.y + 2, w: 120, h: 84, alpha: Math.min(1, k) });
      add({ rgb: STREET_WARM, size: 64, cx: l.x, cy: l.y - head, w: 30, h: 24, alpha: Math.min(1, 0.7 * k) });
    }
    // a bonfire's own light, by the lamps' rule of when and how much: a small core on its flames and a pool on the boards. The pool overlaps those of the patio's two
    // posts; the fire reads as its own light by its colour and its core (still, never flickering)
    for (const f of scene.fires || []) {
      add({ rgb: FIRE_WARM, size: 64, cx: f.x, cy: f.y - 4, w: 88, h: 60, alpha: Math.min(1, k) });
      add({ rgb: FIRE_WARM, size: 64, cx: f.x, cy: f.y - 13, w: 36, h: 30, alpha: Math.min(1, k) });
    }
    for (const hl of scene.spill) add(hl);
    for (const hl of scene.glows) add(hl);
  }
  return { w: tile.w, h: tile.h, fill: amb.outside, rects: [], vignettes: [], halos };
}

/**
 * Everything that changes the map, in discrete steps (so that it is not made again every frame).
 * @param {LightScene} scene
 * @param {Ambient} amb
 * @param {Record<string, number>} levels
 * @returns {string}
 */
export function lightKeyOf(scene, amb, levels) {
  const c = (/** @type {Rgb} */ v) => `${Math.round(v[0])},${Math.round(v[1])},${Math.round(v[2])}`;
  let key = `${Math.round(amb.night * 200)}|${c(amb.outside)}|${c(amb.inside)}|${c(amb.dim)}`;
  for (const room of scene.rooms) if (room.kind === "area" || room.kind === "presence") key += `|${room.id}:${Math.round(levelOf(room, levels) * 24)}`;
  return key;
}

/**
 * The light of a world: the hour, the fade of the ambient and the light of each room.
 * `footOf(actor)` gives a figure's feet in picture pixels; `changed({ map, sky })` is called when the map's key or the sky's minute changed. `start` is the ambient
 * to begin at (an interior mounted while the world's light is changing begins at the world's ambient, and fades to its own target with it); with none, the light
 * begins at the no-clock hour's ambient and its first clock sets the target at once.
 * @template A
 * @param {{ raf: (fn: (t: number) => void) => number, caf: (h: number) => void, now: () => number, reduced: () => boolean, hidden?: () => boolean,
 *   footOf: (actor: A) => { x: number, y: number }, changed: (what: { map?: boolean, sky?: boolean }) => void, start?: Ambient }} deps
 */
export function createLighting({ raf, caf, now, reduced, hidden = () => false, footOf, changed, start }) {
  /** @type {LightScene} */
  let scene = { w: 0, h: 0, building: { x: 0, y: 0, w: 0, h: 0 }, rooms: [], lamps: [], windows: [] };
  /** @type {Map<string, { on: boolean, since: number, level: number, want: number, fresh: boolean }>} */
  let state = new Map();
  /** @type {{ mode: DaylightMode, offset: number | null }} */
  let light = { mode: "auto", offset: null };
  let hour = NO_CLOCK_HOUR;
  let minuteOf = Math.floor(NO_CLOCK_HOUR * 60);
  /** @type {Ambient | null} */
  let target = null;
  let ambient = start || ambientAt(NO_CLOCK_HOUR);
  let lastStep = now();
  let lastKey = "";
  let busy = false;
  const loop = createLoop({ raf, caf, render: () => step(), hidden, reduced });

  const levels = () => {
    /** @type {Record<string, number>} */
    const out = {};
    for (const [id, s] of state) out[id] = s.level;
    return out;
  };

  function wantsLoop() {
    if (reduced()) return false;
    if (target && ambient !== target) return true;
    const t = now();
    for (const room of scene.rooms) {
      const s = state.get(room.id);
      if (!s) continue;
      if (room.kind === "area" && t - s.since < 600) return true;
      if (room.kind === "presence" && s.level !== s.want) return true;
    }
    return false;
  }

  /** One step of the fades and the rooms at `now()`, then the loop is started or stopped and the map's key checked. */
  function step() {
    const t = now();
    const running = loop.isActive("light");
    // a step that wakes the controller moves nothing by time: the time since the last one is a pause, not a fade
    const dt = running ? Math.max(0, Math.min(STEP_CAP_MS, t - lastStep)) : 0;
    lastStep = t;
    const jump = reduced();
    for (const room of scene.rooms) {
      const s = state.get(room.id);
      if (!s) continue;
      if (room.kind === "area") s.level = jump ? (s.on ? 1 : 0) : lightLevel(s.on, t - s.since);
      else if (room.kind === "presence") {
        const k = jump ? 1 : Math.min(1, (dt / 1000) * 3.5);
        s.level = Math.abs(s.want - s.level) < 0.002 ? s.want : s.level + (s.want - s.level) * k;
        if (Math.abs(s.want - s.level) < 0.002) s.level = s.want;
      }
    }
    if (target && ambient !== target) {
      ambient = jump ? target : approachAmbient(ambient, target, (dt / FADE_MS) * 3);
      if (ambient !== target && ambientDistance(ambient, target) < 3) ambient = target;
    }
    busy = wantsLoop();
    if (busy && !running) loop.start("light");
    else if (!busy && running) loop.stop("light");
    const key = lightKeyOf(scene, ambient, levels());
    if (key !== lastKey) {
      lastKey = key;
      changed({ map: true });
    }
  }

  /** @param {{ mode: DaylightMode, offset: number | null }} next @param {number | null} wallMs */
  function hourOf(next, wallMs) {
    const local = wallMs === null || next.offset === null || !Number.isFinite(next.offset) ? NO_CLOCK_HOUR : localHourOf(wallMs, next.offset);
    return effectiveHour(next.mode, null, local);
  }

  /** @param {{ mode: DaylightMode, offset: number | null }} next @param {number | null} wallMs */
  function apply(next, wallMs) {
    const first = target === null;
    light = next;
    hour = hourOf(next, wallMs);
    target = ambientAt(hour);
    if ((first && !start) || reduced()) ambient = target;
    const m = Math.floor(hour * 60);
    if (m !== minuteOf) {
      minuteOf = m;
      changed({ sky: true });
    }
    step();
  }

  return {
    /** @param {LightScene} next */
    setScene(next) {
      const previous = state;
      state = new Map();
      for (const room of next.rooms) {
        if (room.kind !== "area" && room.kind !== "presence") continue;
        const kept = previous.get(room.id);
        state.set(room.id, kept || { on: room.kind === "area", since: now() - SETTLED_MS, level: room.kind === "area" ? 1 : 0, want: 0, fresh: true });
      }
      scene = next;
      lastKey = lightKeyOf(scene, ambient, levels());
      changed({ map: true, sky: true });
    },
    /** @param {{ mode: DaylightMode, offset: number | null }} next @param {number | null} wallMs */
    setClock(next, wallMs) {
      apply(next, wallMs);
    },
    /** @param {number | null} wallMs */
    minute(wallMs) {
      apply(light, wallMs);
    },
    /** @param {Iterable<A> | Map<string, A>} actors */
    see(actors) {
      let moved = false;
      const list = actors instanceof Map ? [...actors.values()] : [...actors];
      const feet = list.map((a) => footOf(a));
      const t = now();
      for (const room of scene.rooms) {
        const s = state.get(room.id);
        if (!s) continue;
        const r = room.shade;
        const inside = feet.some((p) => p.x >= r.x && p.y >= r.y && p.x < r.x + r.w && p.y < r.y + r.h);
        if (room.kind === "area") {
          if (s.fresh) {
            s.on = inside;
            s.since = t - SETTLED_MS;
            s.fresh = false;
            moved = true;
          } else if (inside !== s.on) {
            s.on = inside;
            s.since = t;
            moved = true;
          }
        } else {
          const want = inside ? 1 : 0;
          if (want !== s.want) moved = true;
          s.want = want;
          if (s.fresh) {
            s.level = s.want;
            s.fresh = false;
            moved = true;
          }
        }
      }
      // a steady scene allocates nothing per frame: a step is only needed when a room flipped or something is still fading
      if (moved || busy || loop.isActive("light")) step();
    },
    map: () => lightMapOf(scene, ambient, levels()),
    /** The map's key now (what `changed({ map })` was called for). */
    key: () => lastKey,
    state: () => ({ hour, mode: light.mode, ambient, levels: levels(), busy }),
    /** The light's loop stops scheduling frames while hidden (a sleeping interior) and draws one when it is shown again. @param {boolean} on */
    hide: (on) => loop.setHidden(on),
    dispose: () => loop.dispose(),
  };
}
