// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/camera.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; private fields are plain properties (the camera control reads `anim` and `freeZoom`); ZOOM_MIN and ZOOM_MAX of client/src/world/constants.ts are defined here and TILE is read from ./art/api.js; the zoom levels are the whole steps 1 to 6 only (no half levels, no device-pixel levels); for a camera built with an explicit set of levels (the city's world) `levels()` returns that set from `lowest()` up (the first level whose whole view fits inside the bounds), the clamps use its ends, the clamp keeps the whole view inside the bounds with the panels' margins left out, `hold` raises a zoom or a move's end under the lowest level after the view or the bounds changed, and, when the set holds a level below 1, snapping and stepping compare in log2, a move interpolates the zoom in log2 and may follow a path of waypoints (a flight of three segments); every camera built without levels is unchanged; a move lands exactly on its target (CITY-LOOK Z2) and `clampedAt` is `clamp`'s pure form; `retargetTo` (the wheel's step on a log camera) starts the new move from the last frame with the running move's speed, lasts at least 160 ms and one more for each level of distance, and caps the zoom's change per frame at half a level (CITY-LOOK Z8).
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

// 2D camera: a centre (world pixels) and a zoom (CSS pixels per world pixel), with smooth transitions,
// sharp zoom levels and a pixel-aligned offset.
import { TILE } from "./art/api.js";

/** Zoom allowed (CSS pixels per world pixel). */
export const ZOOM_MIN = 1;
export const ZOOM_MAX = 6;

/** @typedef {{ x: number, y: number, w: number, h: number }} Bounds */

/** Margins (CSS px) of the overview: floating pills above the rooms, the kerb below, the sides. */
export const OVERVIEW_MARGIN = { top: 34, bottom: 10, side: 16 };

/**
 * The overview's frame: the building from 1.5 tiles above the north wall (signs and tall items) to the south kerb (hedge and pavement), inside the
 * free area (outside the UI's panels). Returns the zoom that fits, the world point to centre, and how far (CSS px) that point sits below the centre of
 * the free area (the top and bottom margins differ). Pure.
 * @param {Bounds} building @param {number} viewW @param {number} viewH @param {{ top: number, right: number, bottom: number, left: number }} insets
 * @returns {{ zoom: number, cx: number, cy: number, dy: number }}
 */
export function overviewFrame(building, viewW, viewH, insets) {
  const m = OVERVIEW_MARGIN;
  const r = { x: building.x - TILE / 2, y: building.y - 1.5 * TILE, w: building.w + TILE, h: building.h + 3.5 * TILE };
  const freeW = Math.max(80, viewW - insets.left - insets.right - 2 * m.side);
  const freeH = Math.max(80, viewH - insets.top - insets.bottom - m.top - m.bottom);
  return { zoom: Math.min(freeW / r.w, freeH / r.h), cx: r.x + r.w / 2, cy: r.y + r.h / 2, dy: (m.top - m.bottom) / 2 };
}

/** The slope of `ease` at t. @param {number} t */
const easeSlope = (t) => (t < 0.5 ? 12 * t * t : 3 * Math.pow(-2 * t + 2, 2));
/** The most the zoom of a carried move changes in one frame, in levels (log2): never a whole level in one frame (CITY-LOOK Z8). */
export const CARRY_FRAME_MAX = 0.5;
/** A gap between two frames at or above this (ms) is not a frame: the cap does not apply and the move may land. */
const CARRY_GAP_MAX = 250;
/** A carried move's longest slope at its start, in shares of its distance per share of its time (monotone up to 3). */
const CARRY_SLOPE_MAX = 3;
/**
 * The progress of a carried move at time t in 0..1: a cubic from 0 to 1 that leaves with slope m0 and arrives with slope 0, so a retarget keeps the speed the move had.
 * @param {number} t @param {number} m0
 */
const carried = (t, m0) => (t * t * t - 2 * t * t + t) * m0 + (-2 * t * t * t + 3 * t * t);
/** The slope of `carried`. @param {number} t @param {number} m0 */
const carriedSlope = (t, m0) => (3 * t * t - 4 * t + 1) * m0 + (-6 * t * t + 6 * t);
export const ease = (/** @type {number} */ t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

/**
 * The point of a flight's path at a share `k` of its eased progress: x and y linear, the zoom in log2, between the waypoints `{ x, y, zoom, u }` whose
 * `u` rise from 0 to 1 (new, only for a camera built with levels below 1). Pure.
 * @param {{ x: number, y: number, zoom: number, u: number }[]} path @param {number} k
 * @returns {{ x: number, y: number, zoom: number }}
 */
export function pathAt(path, k) {
  let i = 0;
  while (i < path.length - 2 && k > path[i + 1].u) i++;
  const a = path[i];
  const b = path[i + 1];
  const span = b.u - a.u;
  const f = span > 0 ? Math.max(0, Math.min(1, (k - a.u) / span)) : 1;
  return { x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f, zoom: a.zoom * Math.pow(b.zoom / a.zoom, f) };
}

/** A camera with levels keeps its whole view inside the bounds, whatever covers it. */
const NO_INSETS = Object.freeze({ top: 0, right: 0, bottom: 0, left: 0 });

export class Camera {
  /** @param {readonly number[] | null} [levels] the explicit set of rest levels (the city's world); none: the whole steps 1 to 6 and the phone's 1/2 */
  constructor(levels = null) {
    /** @type {number[] | null} */
    this.given = levels && levels.length ? [...levels].sort((p, q) => p - q) : null;
    /** Log2 snapping, stepping and moves: only for an explicit set that holds a level below 1 (the building's and the phone's cameras stay linear). */
    this.log = this.given !== null && this.given[0] < 1;
    this.x = 0;
    this.y = 0;
    this.zoom = 2;
    this.viewW = 800;
    this.viewH = 600;
    this.dpr = 1;
    /** Dynamic minimum zoom (lets big buildings be framed below 1x). */
    this.minZoom = ZOOM_MIN;
    /** @type {Bounds} */
    this.bounds = { x: 0, y: 0, w: 800, h: 600 };
    /** @type {string | null} */
    this.follow = null;
    /** Margins covered by the UI (CSS px): framings use only the free area. */
    this.insets = { top: 0, right: 0, bottom: 0, left: 0 };
    /** @type {{ fx: number, fy: number, fz: number, tx: number, ty: number, tz: number, t0: number, dur: number, log?: boolean, m0?: number, carry?: boolean, kPrev?: number, path?: { x: number, y: number, zoom: number, u: number }[] } | null} */
    this.anim = null;
    /** The time of the last frame `update` drew, or null. @type {number | null} */
    this.lastNow = null;
    /** A continuous zoom in progress (pinch); when it ends, it snaps to a sharp level. */
    this.freeZoom = false;
  }

  /** @param {number} w @param {number} h @param {number} dpr */
  setView(w, h, dpr) {
    this.viewW = Math.max(1, w);
    this.viewH = Math.max(1, h);
    this.dpr = dpr || 1;
  }

  get animating() {
    return this.anim !== null;
  }

  /**
   * Sharp zoom levels.
   * @returns {number[]}
   */
  levels() {
    if (this.given) {
      const lo = this.lowest();
      return this.given.filter((l) => l >= lo - 1e-6);
    }
    const min = Math.min(this.minZoom, ZOOM_MIN);
    const set = new Set();
    // the whole steps 1 to 6 only: one art pixel is a whole number of CSS pixels at rest (world-layout REQ-7, NFR-7)
    for (let k = ZOOM_MIN; k <= ZOOM_MAX; k++) set.add(k);
    const out = [...set].filter((z) => z >= min - 1e-6 && z <= ZOOM_MAX + 1e-6).sort((a, b) => a - b);
    if (!out.length || out[0] > min + 1e-6) out.unshift(min);
    return out;
  }

  /** @param {number} z @param {"nearest" | "down" | "up"} [dir] */
  snapZoom(z, dir = "nearest") {
    const lv = this.levels();
    if (dir === "down") {
      let best = lv[0];
      for (const l of lv) if (l <= z + 1e-6) best = l;
      return best;
    }
    if (dir === "up") {
      for (const l of lv) if (l >= z - 1e-6) return l;
      return lv[lv.length - 1];
    }
    let best = lv[0];
    if (this.log) {
      const lz = Math.log2(Math.max(z, 1e-6));
      for (const l of lv) if (Math.abs(Math.log2(l) - lz) < Math.abs(Math.log2(best) - lz)) best = l;
      return best;
    }
    for (const l of lv) if (Math.abs(l - z) < Math.abs(best - z)) best = l;
    return best;
  }

  /** The next level above or below the current zoom. @param {number} steps */
  stepZoom(steps) {
    const lv = this.levels();
    const cur = this.anim ? this.anim.tz : this.zoom;
    let i = 0;
    if (this.log) {
      const lc = Math.log2(Math.max(cur, 1e-6));
      for (let k = 0; k < lv.length; k++) if (Math.abs(Math.log2(lv[k]) - lc) < Math.abs(Math.log2(lv[i]) - lc)) i = k;
    } else {
      for (let k = 0; k < lv.length; k++) if (Math.abs(lv[k] - cur) < Math.abs(lv[i] - cur)) i = k;
    }
    return lv[Math.max(0, Math.min(lv.length - 1, i + steps))];
  }

  /**
   * The lowest level of an explicit set whose whole view fits inside the bounds (CITY-LOOK 6: a view never shows what is outside the city); the highest one when none does.
   * @returns {number}
   */
  lowest() {
    if (!this.given) return Math.min(this.minZoom, ZOOM_MIN);
    for (const l of this.given) if (this.viewW / l <= this.bounds.w + 1e-6 && this.viewH / l <= this.bounds.h + 1e-6) return l;
    return this.given[this.given.length - 1];
  }

  /**
   * Holds a camera with levels inside its bounds after the view or the bounds changed: a zoom below the lowest level jumps up to it, a move that ends below it ends there now, and the
   * centre is clamped. A camera without levels is only clamped.
   */
  hold() {
    if (this.given) {
      const lo = this.lowest();
      const a = this.anim;
      if (a && a.tz < lo - 1e-6) { this.anim = null; this.x = a.tx; this.y = a.ty; this.zoom = lo; }
      if (this.zoom < lo) this.zoom = lo;
    }
    this.clamp();
  }

  /** The lowest and the highest zoom a move may reach: the explicit set's ends, else the whole steps and the dynamic minimum. @returns {[number, number]} */
  range() {
    return this.given ? [this.lowest(), this.given[this.given.length - 1]] : [Math.min(this.minZoom, ZOOM_MIN), ZOOM_MAX];
  }

  /**
   * @param {number} x @param {number} y @param {number} zoom @param {number} now @param {number} [dur]
   * @param {{ x: number, y: number, zoom: number, u: number }[] | null} [path] waypoints from the start to the end (only for a log camera): a flight of three segments
   */
  animateTo(x, y, zoom, now, dur = 400, path = null) {
    const [lo, hi] = this.range();
    const tz = Math.max(lo, Math.min(hi, zoom));
    this.anim = { fx: this.x, fy: this.y, fz: this.zoom, tx: x, ty: y, tz, t0: now, dur };
    if (this.log) {
      this.anim.log = true;
      if (path && path.length > 1) this.anim.path = path.map((p) => ({ ...p }));
    }
  }

  /**
   * Retarget a log camera's running move without stopping it (the wheel's step, CITY-LOOK Z8): the new move starts from where the camera is, with the speed the old one had (so a burst
   * of steps is one smooth move), lasts `base` ms per level of distance (at least one), and never changes the zoom by more than CARRY_FRAME_MAX levels in a frame.
   * @param {number} x @param {number} y @param {number} zoom @param {number} now @param {number} base
   */
  retargetTo(x, y, zoom, now, base) {
    const [lo, hi] = this.range();
    const tz = Math.max(lo, Math.min(hi, zoom));
    const old = this.anim;
    // the new move starts at the last frame the camera drew, so the next frame goes on from there at the old speed (a start at the event's own time would lose that frame's step)
    const t0 = old && this.lastNow !== null && this.lastNow <= now ? this.lastNow : now;
    const dist = Math.log2(tz / Math.max(this.zoom, 1e-6));
    const dur = base * Math.max(1, Math.abs(dist));
    let m0 = 0;
    if (old && old.log && !old.path && Math.abs(dist) > 1e-9) {
      const t = Math.min(1, Math.max(0, (t0 - old.t0) / old.dur));
      const slope = old.m0 === undefined ? easeSlope(t) : carriedSlope(t, old.m0);
      const speed = (Math.log2(old.tz / old.fz) * slope) / old.dur;
      m0 = Math.max(0, Math.min(CARRY_SLOPE_MAX, (speed * dur) / dist));
    }
    this.animateTo(x, y, tz, t0, dur);
    if (this.anim) { this.anim.m0 = this.log ? m0 : undefined; this.anim.carry = this.log; this.anim.kPrev = 0; }
  }

  stop() {
    this.anim = null;
  }

  /** Drag: moves by the equivalent in CSS px. @param {number} dx @param {number} dy */
  panBy(dx, dy) {
    this.anim = null;
    this.x -= dx / this.zoom;
    this.y -= dy / this.zoom;
    this.clamp();
  }

  /** Zoom anchored at a screen point (CSS px). @param {number} newZoom @param {number} sx @param {number} sy @param {number} now @param {boolean} [animate] @param {boolean} [carry] keep the running move's speed (a log camera's wheel step) */
  zoomAt(newZoom, sx, sy, now, animate = true, carry = false) {
    const [lo, hi] = this.range();
    const z = Math.max(lo, Math.min(hi, newZoom));
    const wx = this.x + (sx - this.viewW / 2) / this.zoom;
    const wy = this.y + (sy - this.viewH / 2) / this.zoom;
    const nx = wx - (sx - this.viewW / 2) / z;
    const ny = wy - (sy - this.viewH / 2) / z;
    if (animate && carry && this.log) this.retargetTo(nx, ny, z, now, 160);
    else if (animate) this.animateTo(nx, ny, z, now, 160);
    else {
      this.anim = null;
      this.x = nx;
      this.y = ny;
      this.zoom = z;
      this.freeZoom = true;
      this.clamp();
    }
  }

  /** Snaps the continuous zoom (pinch) to the nearest sharp level. @param {number} now */
  settle(now) {
    if (!this.freeZoom) return;
    this.freeZoom = false;
    this.zoomAt(this.snapZoom(this.zoom), this.viewW / 2, this.viewH / 2, now, true);
  }

  /** @param {number} now @param {{ x: number, y: number } | null} followTarget @param {number} dt */
  update(now, followTarget, dt) {
    const gap = this.lastNow === null ? 0 : now - this.lastNow;
    this.lastNow = now;
    if (this.anim) {
      const a = this.anim;
      const t = Math.min(1, (now - a.t0) / a.dur);
      let k = a.m0 === undefined ? ease(t) : carried(t, a.m0);
      if (a.carry && gap < CARRY_GAP_MAX) {
        // never a whole level in one frame: the share moved in a frame is capped, and the move lands once its share is 1 (a long gap, a landing at once under reduced motion or a tab that was hidden, lands it)
        const room = CARRY_FRAME_MAX / Math.max(1e-6, Math.abs(Math.log2(a.tz / a.fz)));
        k = (a.kPrev || 0) + Math.max(-room, Math.min(room, k - (a.kPrev || 0)));
        a.kPrev = k;
      }
      if (a.path) {
        const p = pathAt(a.path, k);
        this.zoom = p.zoom;
        this.x = p.x;
        this.y = p.y;
      } else if (a.log) {
        this.zoom = a.fz * Math.pow(a.tz / a.fz, k);
        this.x = a.fx + (a.tx - a.fx) * k;
        this.y = a.fy + (a.ty - a.fy) * k;
      } else {
        this.zoom = a.fz + (a.tz - a.fz) * k;
        this.x = a.fx + (a.tx - a.fx) * k;
        this.y = a.fy + (a.ty - a.fy) * k;
      }
      if (t >= 1 && (!a.carry || gap >= CARRY_GAP_MAX || k >= 1 - 1e-9)) {
        // the move lands exactly (CITY-LOOK Z2): the log interpolation of the last frame can leave a hair short of the level (0.24999999999999997), which no level matches
        this.anim = null;
        this.zoom = a.tz;
        this.x = a.tx;
        this.y = a.ty;
        if (a.path) {
          const last = a.path[a.path.length - 1];
          this.x = last.x;
          this.y = last.y;
        }
      }
    } else if (followTarget) {
      const k = 1 - Math.exp(-dt * 6);
      this.x += (followTarget.x - this.x) * k;
      this.y += (followTarget.y - this.y) * k;
    }
    if (this.given) this.zoom = Math.max(this.zoom, this.lowest());
    this.clamp();
  }

  /** Keeps the free area (outside the UI's panels) inside the bounds, or, for a camera with levels, the whole view (the panels are over the city, never over nothing); what fits whole is centred. */
  clamp() {
    const c = this.clampedAt(this.x, this.y, this.zoom);
    this.x = c.x;
    this.y = c.y;
  }

  /**
   * Where the camera's centre would stand after `clamp` at the zoom `z`, for a centre (x, y): what a move's end really is (the world asks for the tiles of it first). Pure.
   * @param {number} x @param {number} y @param {number} z
   * @returns {{ x: number, y: number }}
   */
  clampedAt(x, y, z) {
    const b = this.bounds;
    const ins = this.given ? NO_INSETS : this.insets;
    const l = (-this.viewW / 2 + ins.left) / z;
    const r = (this.viewW / 2 - ins.right) / z;
    const t = (-this.viewH / 2 + ins.top) / z;
    const btm = (this.viewH / 2 - ins.bottom) / z;
    return {
      x: b.w <= r - l ? b.x + b.w / 2 - (l + r) / 2 : Math.max(b.x - l, Math.min(b.x + b.w - r, x)),
      y: b.h <= btm - t ? b.y + b.h / 2 - (t + btm) / 2 : Math.max(b.y - t, Math.min(b.y + b.h - btm, y)),
    };
  }

  /**
   * The transform for the context in device pixels, with a whole offset (no jitter).
   * @returns {{ scale: number, ox: number, oy: number }}
   */
  transform() {
    const scale = this.zoom * this.dpr;
    const ox = Math.round((this.viewW * this.dpr) / 2 - this.x * scale);
    const oy = Math.round((this.viewH * this.dpr) / 2 - this.y * scale);
    return { scale, ox, oy };
  }

  /** @param {number} wx @param {number} wy */
  worldToScreen(wx, wy) {
    const { scale, ox, oy } = this.transform();
    return { x: (wx * scale + ox) / this.dpr, y: (wy * scale + oy) / this.dpr };
  }

  /** @param {number} sx @param {number} sy */
  screenToWorld(sx, sy) {
    const { scale, ox, oy } = this.transform();
    return { x: (sx * this.dpr - ox) / scale, y: (sy * this.dpr - oy) / scale };
  }

  /** The zoom that frames a world rectangle with a margin (CSS px), inside the free area. @param {Bounds} r @param {number} [margin] */
  fitZoom(r, margin = 24) {
    const w = Math.max(80, this.viewW - this.insets.left - this.insets.right);
    const h = Math.max(80, this.viewH - this.insets.top - this.insets.bottom);
    return Math.min((w - margin * 2) / r.w, (h - margin * 2) / r.h);
  }

  /** The camera centre that puts the point (wx, wy) in the middle of the free area, for a given zoom. @param {number} wx @param {number} wy @param {number} zoom */
  centerFor(wx, wy, zoom) {
    return { x: wx - (this.insets.left - this.insets.right) / 2 / zoom, y: wy - (this.insets.top - this.insets.bottom) / 2 / zoom };
  }
}
