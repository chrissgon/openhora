// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/index.ts (its camera part) and client/src/ui/viewport.ts (FreeArea's double-click guard and ensureVisibleSoon). MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; the world's closure is one factory per building view, given its clock, reduced motion, its figures and what to write; minZoom stays 1 and the overview always takes the whole step under the fit (world-layout REQ-7, NFR-7: the source lowers minZoom to 0.25 and keeps a fractional fit above 82 % of a step); a character's point is the stage's foot point less 12, and ensureVisibleSoon measures it (the source measures the head and takes an intent, which nothing here passes); a measure frames again only when the size or the insets changed, and a change of the bottom inset alone on the phone's sheet only clamps; the loop's plan change is replan; tick returns without an update when nothing moves (no clamp on an idle frame); the loop's dt is the stage's frames'; the guard and ensureVisibleSoon, timed by setTimeout in the source, are timed by the frames, the guard begins only when no drawer was open, nothing is measured while it holds, and the selection is the drawer's agent; added: the page's layer (pieces at a whole zoom, the layer scaled by the rest), rest (a move lands before the person takes the camera), reduced motion (every move lands at once), the city's move-in, the boards' given frame, and the input's camera face.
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

import { TILE } from "./art/api.js";
import { Camera, overviewFrame, ZOOM_MIN } from "./camera.js";
import { CAMERA_SETTLE_MS, DBLCLICK_GUARD_MS, isVisible, sameInsets } from "./viewport.js";

/** @typedef {import("./camera.js").Bounds} Bounds */
/** @typedef {{ top: number, right: number, bottom: number, left: number }} Insets */
/**
 * The world's size and the insets its panels cover, in CSS pixels. `sheet` marks the phone, whose bottom inset is its sheet's (decision 16).
 * @typedef {{ w: number, h: number, insets: Insets, sheet?: boolean }} Measure
 */
/** Habblaud's offset, and the layer's scale over the pieces' whole zoom. @typedef {{ ox: number, oy: number, scale: number }} LayerTransform */
/** A stage actor, as far as the camera reads it. @typedef {{ at: { x: number, y: number }, kind: string }} Figure */

/** The overview's and a focus's move (index.ts:125, :159, :173). */
export const FOCUS_MS = 420;
/** The move-in starts at this share of the overview's zoom (new). */
export const START_SCALE = 0.5;
/** A frame that moved a follow less than this (CSS pixels) has settled it: no more frames for it (new). */
export const SETTLED_PX = 0.05;
/** A time past the end of any move: `update` at it lands the move (reduced motion, new). */
const END = Number.MAX_SAFE_INTEGER;

/**
 * The camera of one building view.
 * - `apply(t)` writes the layer's transform; `rezoom(level)` places the pieces at a new whole zoom; `marked(id)` names the followed figure (null: none);
 * - `frames()` asks the stage for frames; `remeasure()` measures the world again;
 * - `figures()` is the stage's actors; `footOf(figure)` is a figure's foot point in art pixels; `selected()` is the agent whose drawer is open (null: none).
 * @param {{ now: () => number, reduced: () => boolean, apply: (t: LayerTransform) => void, rezoom: (level: number) => void, marked: (id: string | null) => void,
 *   frames: () => void, remeasure: () => void, minZoom?: number, figures: () => Map<string, Figure>, footOf: (f: Figure) => { x: number, y: number },
 *   selected: () => string | null }} deps
 */
export function createCameraControl(deps) {
  const camera = new Camera();
  /** @type {Bounds | null} */
  let building = null;
  // index.ts:80-81
  let userMoved = false;
  let framed = false;
  /** @type {{ zoom: number, ox: number, oy: number } | null} the boards' frame: kept on every measure until the person moves (new) */
  let given = null;
  let measured = false;
  let placed = 0;
  let written = "";
  let lastNow = 0;
  /** @type {{ until: number, id: string } | null} the double-click guard (viewport.ts:223-238) */
  let guard = null;
  /** @type {{ at: number, id: string } | null} ensureVisibleSoon's check (viewport.ts:246-258) */
  let check = null;
  /** the trackpad pinch's settle (input.ts:233-235), timed by the frames */
  let settleAt = 0;

  /** the whole zoom the pieces stand at: a move's end, the pinch's start, or the zoom itself */
  const level = () => (camera.anim ? camera.anim.tz : camera.freeZoom ? placed : camera.zoom);

  /** a whole zoom, or 1/2 where the camera may go below 1 (the phone) */
  const restLevel = (/** @type {number} */ v) => Number.isInteger(v) || (v === 0.5 && camera.minZoom === 0.5);

  function write() {
    const lv = level();
    if (lv !== placed && restLevel(lv)) { placed = lv; deps.rezoom(lv); }
    const t = camera.transform();
    const out = { ox: t.ox, oy: t.oy, scale: placed ? camera.zoom / placed : 1 };
    const key = `${out.ox}|${out.oy}|${out.scale}`;
    if (key === written) return;
    written = key;
    deps.apply(out);
  }

  /** after a call that may start a move: land it at once under reduced motion, write, ask for frames while anything moves */
  function after() {
    if (deps.reduced() && camera.animating) camera.update(END, null, 0);
    write();
    if (camera.animating || camera.follow !== null) deps.frames();
  }

  /** land a running move at its end before the person takes the camera: the zoom never rests at a fraction (new; review M4, see "Answer to the review") */
  function rest() {
    const a = camera.anim;
    if (camera.animating && a) { camera.x = a.tx; camera.y = a.ty; camera.zoom = a.tz; camera.stop(); camera.clamp(); }
  }

  /** the boards' frame, at the current view size (new) */
  function placeGiven() {
    const g = /** @type {{ zoom: number, ox: number, oy: number }} */ (given);
    camera.zoom = g.zoom;
    camera.x = (camera.viewW / 2 - g.ox) / g.zoom;
    camera.y = (camera.viewH / 2 - g.oy) / g.zoom;
  }

  /** @param {string | null} id */
  function setFollow(id) {
    if (camera.follow === id) return;
    camera.follow = id;
    deps.marked(id);
  }

  /** a figure's point: 12 px above its feet (index.ts:158, :307) @param {Figure} f */
  const pointOf = (f) => { const p = deps.footOf(f); return { x: p.x, y: p.y - 12 }; };

  /** FreeArea's endGuard: ensureVisibleSoon's check starts @param {number} now */
  function endGuard(now) {
    const id = /** @type {{ id: string }} */ (guard).id;
    guard = null;
    check = { at: now + CAMERA_SETTLE_MS, id };
  }

  // index.ts:103-109
  function updateBounds() {
    const b = /** @type {Bounds} */ (building);
    camera.bounds = { x: b.x - 7 * TILE, y: b.y - 6 * TILE, w: b.w + 14 * TILE, h: b.h + 18 * TILE };
    camera.minZoom = deps.minZoom || ZOOM_MIN;    // the source: Math.min(1, Math.max(0.25, camera.fitZoom(b, 16))); REQ-7 floors it at 1, and the phone at 1/2 (maintainer, 2026-12-21)
    if (!given) camera.clamp();
  }

  // index.ts:111-120
  function overviewTarget() {
    const f = overviewFrame(/** @type {Bounds} */ (building), camera.viewW, camera.viewH, camera.insets);
    const fit = Math.max(camera.minZoom, f.zoom);
    const snapped = camera.snapZoom(fit, "down");
    const z = Math.min(snapped, 4);               // the source keeps `fit` when the step under it is below 82 % of it; REQ-7 keeps the whole step
    const c = camera.centerFor(f.cx, f.cy, z);
    return { x: c.x, y: c.y - f.dy / z, zoom: z };
  }

  // index.ts:122-133
  /** @param {boolean} animate */
  function overview(animate) {
    given = null;
    setFollow(null);
    const o = overviewTarget();
    if (animate) camera.animateTo(o.x, o.y, o.zoom, deps.now(), FOCUS_MS);
    else {
      camera.stop();
      camera.x = o.x;
      camera.y = o.y;
      camera.zoom = o.zoom;
      camera.clamp();
    }
    after();
  }

  // index.ts:153-161
  /** @param {string} id @param {{ follow?: boolean }} [opts] */
  function focusAgent(id, opts = {}) {
    const ch = deps.figures().get(id);
    if (!ch) return;
    userMoved = true;
    given = null;
    // a whole-step target: the source's `camera.zoom` is a fraction during a move or a pinch's free zoom, and the pieces only stand at whole zooms (WP-7 review B1)
    const zoom = Math.max(camera.anim ? camera.anim.tz : camera.snapZoom(camera.zoom), camera.snapZoom(3));
    camera.freeZoom = false;
    settleAt = 0;
    const p = pointOf(ch);
    const c = camera.centerFor(p.x, p.y, zoom);
    camera.animateTo(c.x, c.y, zoom, deps.now(), FOCUS_MS);
    setFollow(opts.follow ? id : null);
    lastNow = deps.now();
    after();
  }

  // index.ts:163-174 (the room's rectangle is given, in art pixels)
  /** @param {Bounds} r */
  function focusRoom(r) {
    userMoved = true;
    given = null;
    setFollow(null);
    const rect = { x: r.x, y: r.y - 8, w: r.w, h: r.h + 16 };
    const fit = camera.fitZoom(rect, 40);
    const zoom = Math.min(4, Math.max(camera.minZoom, camera.snapZoom(fit, "down")));
    const c = camera.centerFor(rect.x + rect.w / 2, rect.y + rect.h / 2, zoom);
    camera.animateTo(c.x, c.y, zoom, deps.now(), FOCUS_MS);
    after();
  }

  // index.ts:176-179
  /** @param {number} steps @param {number} [sx] @param {number} [sy] */
  function zoomStep(steps, sx = camera.viewW / 2, sy = camera.viewH / 2) {
    userMoved = true;
    given = null;
    camera.zoomAt(camera.stepZoom(steps), sx, sy, deps.now(), true);
    after();
  }

  // index.ts:236-240 (the input's `interact`)
  function interact() {
    rest();
    userMoved = true;
    given = null;
    setFollow(null);
    camera.stop();
    write();
  }

  return {
    /** the ported camera, for a test */
    camera,
    level,
    following: () => camera.follow,
    focusAgent,
    focusRoom,
    zoomStep,
    interact,
    /** the fit button and the 0 key (index.ts:401-404) */
    fit() { userMoved = false; if (building && measured) overview(true); },
    /** Escape's step: end the follow; true when one was running */
    unfollow() { const was = camera.follow !== null; setFollow(null); return was; },

    /**
     * The first view of a project (another project starts over: decision 5).
     * @param {Bounds} nextBuilding @param {{ zoom: number, ox: number, oy: number } | null} nextGiven the boards' frame @param {number} fallbackZoom
     */
    start(nextBuilding, nextGiven, fallbackZoom) {
      building = nextBuilding;
      userMoved = false;
      framed = false;
      setFollow(null);
      camera.stop();
      camera.freeZoom = false;
      given = nextGiven ? { ...nextGiven } : null;
      updateBounds();
      if (given) { placeGiven(); write(); return; }
      if (measured) { framed = true; overview(false); return; }
      // nothing measured yet (Node's fake document): zoom `fallbackZoom` at the layer's origin; the first measure frames it (new)
      camera.zoom = fallbackZoom;
      camera.x = camera.viewW / (2 * fallbackZoom);
      camera.y = camera.viewH / (2 * fallbackZoom);
      write();
    },

    /**
     * The plan changed in the same project (index.ts:296-301, the source's `cols` change; review M5): new bounds, and the overview again only while the
     * person has not moved the camera.
     * @param {Bounds} next
     */
    replan(next) {
      building = next;
      updateBounds();
      if (given || !measured) return;
      if (!userMoved) overview(true);
      else { camera.clamp(); write(); }
    },

    /**
     * A measure of the world (null: not measurable): the source's resize (index.ts:97-98) and setViewInsets (index.ts:419-425). Nothing is measured while
     * the double-click guard holds (viewport.ts:223-245); a measure after its end ends it (a view that draws no frames).
     * @param {Measure | null} m
     */
    measure(m) {
      if (guard) {
        if (deps.now() < guard.until) return;
        endGuard(deps.now());
      }
      if (!m) return;
      const prev = measured ? camera.insets : null;
      const sized = m.w !== camera.viewW || m.h !== camera.viewH;
      const changed = sized || !sameInsets(prev, m.insets);
      // the phone's sheet: only the bottom inset moved (decision 16)
      const sheetOnly = Boolean(m.sheet) && !sized && prev !== null && prev.top === m.insets.top && prev.right === m.insets.right && prev.left === m.insets.left;
      camera.setView(m.w, m.h, 1);
      camera.insets = { ...m.insets };
      measured = true;
      if (!building) return;
      if (given) { placeGiven(); write(); return; }                  // the boards' frame keeps its offset at any size (review minor 2)
      if (!framed) { framed = true; overview(false); return; }
      if (!changed) return;
      updateBounds();
      if (camera.follow !== null) { deps.frames(); return; }        // the next frame centres the figure in the new free area
      if (!userMoved && !sheetOnly) { overview(true); return; }
      write();
    },

    /**
     * A press on a figure (FreeArea's beginGuard): begun only when no drawer was open before it (the source's `!prev && sel`).
     * @param {string} id
     */
    guard(id) {
      if (deps.selected() !== null) return;
      guard = { until: deps.now() + DBLCLICK_GUARD_MS, id };
      check = null;
      deps.frames();
    },
    /** whether the guard holds now */
    guarding: () => guard !== null,

    /** The city's move-in (new): from half the overview's zoom to it, the overview's move. */
    moveIn() {
      if (!building || !measured) return;
      given = null;
      const o = overviewTarget();
      camera.stop();
      camera.x = o.x;
      camera.y = o.y;
      camera.zoom = o.zoom * START_SCALE;
      camera.animateTo(o.x, o.y, o.zoom, deps.now(), FOCUS_MS);
      after();
    },

    /** What attachInput drives (input.ts's `camera`): each call writes the layer after it. */
    input: {
      get zoom() { return camera.zoom; },
      /** @param {number} dx @param {number} dy */
      panBy(dx, dy) { rest(); camera.panBy(dx, dy); write(); },
      /** @param {number} z @param {number} sx @param {number} sy @param {number} _now @param {boolean} animate */
      zoomAt(z, sx, sy, _now, animate) { camera.zoomAt(z, sx, sy, deps.now(), animate); if (animate) after(); else write(); },
      /** @param {number} _now */
      settle(_now) { camera.settle(deps.now()); after(); },
      /** the trackpad pinch settles at `t` unless another wheel event comes first (input.ts:233-235) @param {number} t */
      settleAt(t) { settleAt = t; deps.frames(); },
    },

    /**
     * One frame (index.ts:305-307, and FreeArea's timers): end the guard and measure again, run ensureVisibleSoon, settle a trackpad pinch, end a follow
     * whose figure is gone, and run the camera's update. Returns true while anything still needs frames.
     * @param {Map<string, Figure>} figures @param {number} now
     */
    tick(figures, now) {
      const dt = lastNow ? Math.min(0.1, Math.max(0, (now - lastNow) / 1000)) : 1 / 60;
      lastNow = now;
      if (guard && now >= guard.until) { endGuard(now); deps.remeasure(); }
      if (check && now >= check.at) {
        const id = check.id;
        check = null;
        const ch = figures.get(id);
        if (ch && camera.follow === null && deps.selected() === id && !isVisible(camera.worldToScreen(pointOf(ch).x, pointOf(ch).y), camera.insets, camera.viewW, camera.viewH)) {
          focusAgent(id, { follow: false });
        }
      }
      if (settleAt && now >= settleAt) { settleAt = 0; camera.settle(now); }
      const waiting = Boolean(guard || check || settleAt);
      const followCh = camera.follow ? figures.get(camera.follow) : undefined;
      if (camera.follow && !followCh) setFollow(null);                 // index.ts:306: the figure left; the camera stays
      if (!camera.animating && !followCh) return waiting;              // nothing moves: no update, no clamp (a board's frame stays)
      const x0 = camera.x, y0 = camera.y;
      const p = followCh ? pointOf(followCh) : null;
      camera.update(now, p ? camera.centerFor(p.x, p.y, camera.zoom) : null, deps.reduced() ? 1000 : dt);
      if (deps.reduced() && camera.animating) camera.update(END, null, 0);
      write();
      const moved = Math.hypot(camera.x - x0, camera.y - y0) * camera.zoom > SETTLED_PX;
      return waiting || camera.animating || moved;
    },
  };
}
