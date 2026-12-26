// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/index.ts (its camera part) and client/src/ui/viewport.ts (FreeArea's double-click guard and ensureVisibleSoon). MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; the world's closure is one factory per building view, given its clock, reduced motion, its figures and what to write; minZoom stays 1 and the overview always takes the whole step under the fit (world-layout REQ-7, NFR-7: the source lowers minZoom to 0.25 and keeps a fractional fit above 82 % of a step); a character's point is the stage's foot point less 12, and ensureVisibleSoon measures it (the source measures the head and takes an intent, which nothing here passes); a measure frames again only when the size or the insets changed, and a change of the bottom inset alone on the phone's sheet only clamps; the loop's plan change is replan; tick returns without an update when nothing moves (no clamp on an idle frame); the loop's dt is the stage's frames'; the guard and ensureVisibleSoon, timed by setTimeout in the source, are timed by the frames, the guard begins only when no drawer was open, nothing is measured while it holds, and the selection is the drawer's agent; added: the page's layer (pieces at a whole zoom, the layer scaled by the rest), rest (a move lands before the person takes the camera), reduced motion (every move lands at once), the boards' given frame, and the input's camera face; for a camera built with `levels` (the city's world): the explicit set of rest levels, the placed level held while the camera moves (a move to its end, a pinch until the zoom is over four times away: CITY-LOOK Z12), a move's end clamped before its path is made, a zoom never under the lowest level whose view fits in the bounds (the overview's level), the bounds given by the world, a home target (the city, a building or an agent) framed through `frameOf` and re-applied by fit, start, replan and measure, flights given by `flyPath`, the `moved` flag, the last rest below the interior level (seeded by `start` or `setCityRest`), `rehome`; a move the camera starts by itself ends a free zoom that has not settled, and at rest the placed level and the city's kept rest are levels of the set; every camera built without levels is unchanged; `release`, the wheel's take of the camera that lands no move (CITY-LOOK Z8).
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
/** A frame that moved a follow less than this (CSS pixels) has settled it: no more frames for it (new). */
export const SETTLED_PX = 0.05;
/** How many times the zoom may leave the placed level in a pinch before the world is placed again (CITY-LOOK Z12). */
const HOLD = 4;
/** A time past the end of any move: `update` at it lands the move (reduced motion, new). */
const END = Number.MAX_SAFE_INTEGER;

/**
 * The camera of one building view.
 * - `apply(t)` writes the layer's transform; `rezoom(level)` places the pieces at a new whole zoom; `marked(id)` names the followed figure (null: none);
 * - `frames()` asks the stage for frames; `remeasure()` measures the world again;
 * - `figures()` is the stage's actors; `footOf(figure)` is a figure's foot point in art pixels; `selected()` is the agent whose drawer is open (null: none).
 * With `levels` (the city's world, new) the camera rests only at a level of that set, `bounds()` gives the world's bounds, `frameOf(target)` turns a home target
 * (`{ kind: "city" }`, `{ kind: "building", id }` or `{ kind: "agent", project, agent }`) into a rect in world px or null, `zInt` is the interior level (a
 * building's frame never goes below it) and `flyPath(from, to, view, levels)` gives a flight's waypoints and duration.
 * @typedef {{ kind: "city" } | { kind: "building", id: string } | { kind: "agent", project: string, agent: string }} HomeTarget
 * @typedef {{ x: number, y: number, zoom: number }} CameraPoint
 * @param {{ now: () => number, reduced: () => boolean, apply: (t: LayerTransform) => void, rezoom: (level: number) => void, marked: (id: string | null) => void,
 *   frames: () => void, remeasure: () => void, minZoom?: number, figures: () => Map<string, Figure>, footOf: (f: Figure) => { x: number, y: number },
 *   selected: () => string | null, levels?: readonly number[], bounds?: () => Bounds, frameOf?: (target: HomeTarget) => Bounds | null, zInt?: number,
 *   flyPath?: (from: CameraPoint, to: CameraPoint, view: { w: number, h: number }, levels: readonly number[]) => { points: { x: number, y: number, zoom: number, u: number }[], dur: number } }} deps
 */
export function createCameraControl(deps) {
  const camera = new Camera(deps.levels || null);
  /** The city's world: a camera with an explicit set of levels (everything new below is only for it). */
  const world = Boolean(deps.levels && deps.levels.length);
  /** @type {Bounds | null} */
  let building = null;
  /** @type {HomeTarget | null} the world's home target: set by fit, flyTo and start, cleared by any input (6.1) */
  let homeTarget = null;
  /** set by any input and by the start of a fly, cleared by the settle that reads it (6.2) */
  let moved = false;
  /** @type {(CameraPoint & { home?: true }) | null} the last rest below the interior level in this page's life; `home` when it was the whole city's own view */
  let cityRest = null;
  /** the home target is not in the plan yet: it is pending, and the first plan that holds it is framed with a jump (M9) */
  let homePending = false;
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

  /**
   * The world's level while the camera moves (CITY-LOOK Z12): the placed one, so that nothing is placed again in the middle of a gesture. A move that knows its end keeps it to the end (the
   * end's tiles are asked at the end's own mip); a pinch, which knows none, lets it go once the zoom is over HOLD times away from it.
   * @returns {number}
   */
  function heldLevel() {
    if (!placed) return camera.snapZoom(camera.zoom);
    if (camera.anim) return placed;
    const ratio = camera.zoom / placed;
    return ratio >= 1 / HOLD - 1e-6 && ratio <= HOLD + 1e-6 ? placed : camera.snapZoom(camera.zoom);
  }

  /**
   * the whole zoom the pieces stand at: a move's end, the pinch's start, or the zoom itself; the world: the level held since the camera last rested, the zoom itself at rest
   */
  const level = () => (world ? (camera.anim || camera.freeZoom ? heldLevel() : restLevel(camera.zoom) ? camera.zoom : camera.snapZoom(camera.zoom)) : camera.anim ? camera.anim.tz : camera.freeZoom ? placed : camera.zoom);

  /** a whole zoom, or 1/2 where the camera may go below 1 (the phone); the world: a level of its set */
  const restLevel = (/** @type {number} */ v) => (world ? /** @type {readonly number[]} */ (deps.levels).includes(v) : Number.isInteger(v) || (v === 0.5 && camera.minZoom === 0.5));

  /** a move of the camera's own replaces a pinch that has not settled: nothing snaps it afterwards, and no placed level is held for it */
  function endFreeZoom() {
    settleAt = 0;
    camera.freeZoom = false;
  }

  /** a rest given from outside is kept as a level of the set, the nearest in log2 of the whole set: `start` may hand it over before the view is measured @param {CameraPoint & { home?: true }} p */
  function keepRest(p) {
    const off = (/** @type {number} */ z) => Math.abs(Math.log2(z / p.zoom));
    cityRest = { x: p.x, y: p.y, zoom: world ? /** @type {readonly number[]} */ (deps.levels).reduce((best, z) => (off(z) < off(best) ? z : best)) : p.zoom, ...(p.home ? { home: true } : {}) };
  }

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
    noteRest();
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
    if (world) camera.hold();                   // a board's frame of the city obeys the city's edge too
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
    if (world) {
      camera.bounds = deps.bounds ? deps.bounds() : camera.bounds;
      camera.minZoom = camera.lowest();
      if (!given) camera.hold();
      return;
    }
    const b = /** @type {Bounds} */ (building);
    camera.bounds = { x: b.x - 7 * TILE, y: b.y - 6 * TILE, w: b.w + 14 * TILE, h: b.h + 18 * TILE };
    camera.minZoom = deps.minZoom || ZOOM_MIN;    // the source: Math.min(1, Math.max(0.25, camera.fitZoom(b, 16))); REQ-7 floors it at 1, and the phone at 1/2 (maintainer, 2026-12-21)
    if (!given) camera.clamp();
  }

  /** the free area's size in CSS px */
  const freeSize = () => ({ w: Math.max(80, camera.viewW - camera.insets.left - camera.insets.right), h: Math.max(80, camera.viewH - camera.insets.top - camera.insets.bottom) });

  /**
   * Where a home target puts the camera (the world only): the level at or below the fit of its frame, inside the range of its kind, and the centre. Null when the
   * frame is not known yet (the target is not in the plan).
   * @param {HomeTarget} target
   * @returns {CameraPoint | null}
   */
  function homeView(target) {
    let r = deps.frameOf ? deps.frameOf(target) : null;
    // an agent whose figure is not known yet (its interior is not mounted): the building's frame, until `rehome` finds the figure
    const early = target.kind === "agent" && !r;
    if (early && deps.frameOf) r = deps.frameOf({ kind: "building", id: target.project });
    if (!r) return null;
    let zoom;
    if (target.kind === "city") zoom = camera.lowest();
    else if (target.kind === "agent" && !early) zoom = Math.max(camera.anim ? camera.anim.tz : camera.snapZoom(camera.zoom), camera.snapZoom(3));
    else {
      const down = camera.snapZoom(camera.fitZoom(r, 0), "down");
      zoom = Math.min(4, Math.max(deps.zInt || 1, down));
    }
    const c = camera.centerFor(r.x + r.w / 2, r.y + r.h / 2, zoom);
    return { x: c.x, y: c.y, zoom };
  }

  /**
   * Moves the camera to a point of the world: a flight along `flyPath` when it is given, else the plain move; no move at all (a jump) when `animate` is false.
   * @param {CameraPoint} v @param {boolean} animate
   */
  function goTo(v, animate) {
    if (world) {
      // the end is where the camera will really stand, so that the path and the tiles asked first are the end's
      const zoom = Math.max(v.zoom, camera.lowest());
      v = { ...camera.clampedAt(v.x, v.y, zoom), zoom };
    }
    if (!animate) {
      camera.stop();
      camera.x = v.x;
      camera.y = v.y;
      camera.zoom = v.zoom;
      camera.clamp();
      after();
      return;
    }
    const from = { x: camera.x, y: camera.y, zoom: camera.zoom };
    const free = freeSize();
    const fl = deps.flyPath ? deps.flyPath(from, v, free, camera.levels()) : null;
    if (fl) camera.animateTo(v.x, v.y, v.zoom, deps.now(), fl.dur, fl.points);
    else camera.animateTo(v.x, v.y, v.zoom, deps.now(), FOCUS_MS);
    after();
  }

  /** the home target again (the world only): true when it was applied @param {boolean} animate */
  function applyHome(animate) {
    if (!homeTarget) return false;
    const v = homeView(homeTarget);
    homePending = !v;
    if (!v) return false;
    given = null;
    goTo(v, animate);
    return true;
  }

  /** the world point under the free area's centre, to keep it through a measure */
  function freeCentre() {
    const i = camera.insets;
    return { x: camera.x + (i.left - i.right) / 2 / camera.zoom, y: camera.y + (i.top - i.bottom) / 2 / camera.zoom };
  }

  /** the person's input takes the camera: no home target any more, and the next settle may read the focus (the world only) */
  function takeInput() {
    if (!world) return;
    homeTarget = null;
    moved = true;
  }

  /** the mark of a rest that is the whole city's own view */
  const atHome = () => (homeTarget && homeTarget.kind === "city" ? { home: /** @type {true} */ (true) } : {});

  /** a rest below the interior level is remembered, for Back to the city */
  function noteRest() {
    if (world && !camera.animating && !camera.freeZoom && camera.zoom < (deps.zInt || 1) - 1e-6) cityRest = { x: camera.x, y: camera.y, zoom: camera.zoom, ...atHome() };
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
    takeInput();
    given = null;
    // a whole-step target: the source's `camera.zoom` is a fraction during a move or a pinch's free zoom, and the pieces only stand at whole zooms (WP-7 review B1)
    const zoom = Math.max(camera.anim ? camera.anim.tz : camera.snapZoom(camera.zoom), camera.snapZoom(3));
    endFreeZoom();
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
    takeInput();
    given = null;
    setFollow(null);
    const rect = { x: r.x, y: r.y - 8, w: r.w, h: r.h + 16 };
    const fit = camera.fitZoom(rect, 40);
    // the world never frames a room below the interior level (its rooms are drawn from there up)
    const zoom = Math.min(4, Math.max(camera.minZoom, world ? deps.zInt || 0 : 0, camera.snapZoom(fit, "down")));
    const c = camera.centerFor(rect.x + rect.w / 2, rect.y + rect.h / 2, zoom);
    endFreeZoom();
    camera.animateTo(c.x, c.y, zoom, deps.now(), FOCUS_MS);
    after();
  }

  // index.ts:176-179
  /** @param {number} steps @param {number} [sx] @param {number} [sy] */
  function zoomStep(steps, sx = camera.viewW / 2, sy = camera.viewH / 2) {
    userMoved = true;
    takeInput();
    given = null;
    endFreeZoom();
    camera.zoomAt(camera.stepZoom(steps), sx, sy, deps.now(), true, true);
    after();
  }

  /** `zoomStep` that ends with a point of the world in the middle of the area no panel covers, as far as the bounds allow (W2-126). @param {number} steps @param {number} x @param {number} y */
  function stepTowards(steps, x, y) {
    userMoved = true;
    takeInput();
    given = null;
    endFreeZoom();
    const zoom = camera.stepZoom(steps), c = camera.centerFor(x, y, zoom), v = camera.clampedAt(c.x, c.y, zoom);
    camera.animateTo(v.x, v.y, zoom, deps.now(), FOCUS_MS);
    after();
  }

  // index.ts:236-240 (the input's `interact`)
  function interact() {
    rest();
    userMoved = true;
    takeInput();
    given = null;
    setFollow(null);
    camera.stop();
    write();
  }

  /**
   * The wheel takes the camera without landing the move it is in (CITY-LOOK Z8): the follow and the home target are let go, the move keeps running, and the next step retargets it from
   * where it is (`stepZoom` reads the running move's target). `interact` is the drag's and the pinch's: it lands the move and stops it.
   */
  function release() {
    userMoved = true;
    takeInput();
    given = null;
    setFollow(null);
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
    stepTowards,
    interact,
    release,
    /** the fit button and the 0 key (index.ts:401-404) */
    fit() {
      userMoved = false;
      endFreeZoom();
      if (world) {
        homeTarget = { kind: "city" };
        moved = true;
        setFollow(null);
        if (measured) applyHome(true);
        return;
      }
      if (building && measured) overview(true);
    },
    /** Escape's step: end the follow; true when one was running */
    unfollow() { const was = camera.follow !== null; setFollow(null); return was; },

    /**
     * The first view of a project (another project starts over: decision 5).
     * @param {Bounds | HomeTarget} nextBuilding the building's bounds; in the world, the home target (the city when null)
     * @param {{ zoom: number, ox: number, oy: number } | null} nextGiven the boards' frame @param {number} fallbackZoom
     * @param {{ cityRest?: CameraPoint | null }} [opts] the world's last rest below the interior level, kept by the mount through a remount
     */
    start(nextBuilding, nextGiven, fallbackZoom, opts = {}) {
      if (world) {
        // the world's first view: a home target (the city when none is given); a deep link jumps, a first measure frames it
        homeTarget = nextBuilding && "kind" in nextBuilding ? nextBuilding : { kind: "city" };
        if (opts.cityRest) keepRest(opts.cityRest);
        userMoved = false;
        framed = false;
        setFollow(null);
        camera.stop();
        camera.freeZoom = false;
        given = nextGiven ? { ...nextGiven } : null;
        updateBounds();
        if (given) { placeGiven(); write(); return; }
        if (measured && applyHome(false)) { framed = true; return; }
        camera.zoom = Math.max(fallbackZoom, camera.lowest());
        camera.x = camera.viewW / (2 * camera.zoom);
        camera.y = camera.viewH / (2 * camera.zoom);
        camera.clamp();
        write();
        return;
      }
      building = /** @type {Bounds} */ (nextBuilding);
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
     * @param {{ from: Bounds | null, to: Bounds | null } | null} [change] the world only: the focused footprint before and after
     */
    replan(next, change = null) {
      if (world) {
        // the plan changed: the home target is framed again in its new place; with none, the camera keeps its offset within the focused footprint
        // the camera moves with the footprint before anything else: the new bounds would hold it at the old place's nearest edge first, and with a home target the
        // move to its new place then starts where the person already is
        if (!given && measured && change && change.from && change.to) { camera.x += change.to.x - change.from.x; camera.y += change.to.y - change.from.y; }
        updateBounds();
        if (given || !measured) return;
        if (homeTarget && applyHome(!homePending)) return;
        camera.clamp();
        write();
        return;
      }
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
      const keptPoint = world && measured ? freeCentre() : null;
      const sized = m.w !== camera.viewW || m.h !== camera.viewH;
      const changed = sized || !sameInsets(prev, m.insets);
      // the phone's sheet: only the bottom inset moved (decision 16)
      const sheetOnly = Boolean(m.sheet) && !sized && prev !== null && prev.top === m.insets.top && prev.right === m.insets.right && prev.left === m.insets.left;
      camera.setView(m.w, m.h, 1);
      camera.insets = { ...m.insets };
      measured = true;
      if (world) {
        updateBounds();
        if (given) { placeGiven(); write(); return; }
        if (!framed) { framed = true; if (!applyHome(false)) framed = false; else return; }
        if (!changed) return;
        if (camera.follow !== null) { deps.frames(); return; }
        if (homeTarget && !sheetOnly) { applyHome(true); return; }
        // no home target: the world point under the free area's centre stays there; the camera never switches to the city
        if (keptPoint) {
          const c = camera.centerFor(keptPoint.x, keptPoint.y, camera.zoom);
          camera.x = c.x;
          camera.y = c.y;
        }
        camera.clamp();
        write();
        return;
      }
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

    /** The world's home target (null once the person has taken the camera). */
    home: () => homeTarget,
    /** The world's `moved` flag (6.2): set by any input and by the start of a fly, cleared by the settle that reads it. */
    moved: () => moved,
    clearMoved() { moved = false; },
    /** The world's bounds now, as `deps.bounds` gave them (the city's: the reach around the buildings, CC). */
    bounds: () => ({ ...camera.bounds }),
    /** The last rest below the interior level in this page's life, or null. */
    cityRest: () => (cityRest ? { ...cityRest } : null),
    /** Seeds the last rest (the mount keeps it at module level and gives it back after a remount). @param {CameraPoint | null} p */
    setCityRest(p) { if (p) keepRest({ ...p, ...atHome() }); else cityRest = null; },
    /**
     * Applies the home target again, with no flag set (the world only): for a target whose frame was not known when it was given (an agent, until its interior is
     * mounted). The caller calls it when the interior becomes ready. True when it was applied.
     * @param {{ animate?: boolean }} [opts]
     */
    rehome(opts = {}) {
      if (!world || !homeTarget || !measured) return false;
      return applyHome(opts.animate !== false);
    },

    /**
     * A fly to a home target (the world only): the target becomes the home target, the flight starts (or the camera jumps), and `moved` is set. False when
     * the frame of the target is not known yet (the target is pending).
     * @param {HomeTarget} target @param {{ animate?: boolean }} [opts]
     */
    flyTo(target, opts = {}) {
      if (!world) return false;
      homeTarget = target;
      moved = true;
      userMoved = false;
      setFollow(null);
      endFreeZoom();
      return measured ? applyHome(opts.animate !== false) : false;
    },

    /** Back to the city (the world only): the last rest below the interior level in this page's life, else the fit. */
    backToCity() {
      if (!world) return;
      moved = true;
      userMoved = false;
      setFollow(null);
      endFreeZoom();
      // a rest that was the whole city's own view is that view again, wherever it stands now: the home target, so that a resize frames it
      if (cityRest && !cityRest.home && measured) { homeTarget = null; given = null; goTo({ ...cityRest }, true); return; }
      homeTarget = { kind: "city" };
      if (measured) applyHome(true);
    },

    /** What attachInput drives (input.ts's `camera`): each call writes the layer after it. */
    input: {
      get zoom() { return camera.zoom; },
      /** @param {number} dx @param {number} dy */
      panBy(dx, dy) { rest(); takeInput(); camera.panBy(dx, dy); write(); },
      /** @param {number} z @param {number} sx @param {number} sy @param {number} _now @param {boolean} animate */
      zoomAt(z, sx, sy, _now, animate) { takeInput(); camera.zoomAt(z, sx, sy, deps.now(), animate); if (animate) after(); else write(); },
      /** @param {number} _now */
      settle(_now) {
        takeInput();
        camera.settle(deps.now());
        after();
        deps.frames();   // under reduced motion the settle may land where the layer already is: nothing is written, and the world still has its rest to read
      },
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
      if (!camera.animating && !followCh) { noteRest(); return waiting; }  // nothing moves: no update, no clamp (a board's frame stays)
      const x0 = camera.x, y0 = camera.y;
      const p = followCh ? pointOf(followCh) : null;
      camera.update(now, p ? camera.centerFor(p.x, p.y, camera.zoom) : null, deps.reduced() ? 1000 : dt);
      if (deps.reduced() && camera.animating) camera.update(END, null, 0);
      write();
      noteRest();
      const shifted = Math.hypot(camera.x - x0, camera.y - y0) * camera.zoom > SETTLED_PX;
      return waiting || camera.animating || shifted;
    },
  };
}
