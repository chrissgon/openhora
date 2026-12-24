// @ts-check
// The building's persistent scene: one actor per figure id, kept across the view's reads, and the frame loop that animates their poses. The stage knows
// no DOM: it is given a function that makes a figure, a function that places an element, and the browser's animation frame and clock, so a test runs it
// with a fake clock. Seams for the next packages, named and not built: the mover (walking), the view (the camera), the owl's kind, a carried item.

import { createLoop } from "./loop.js";
import { ANIMATED, frameAt, phaseOf } from "./poses.js";

/**
 * @typedef {"agent" | "owl"} ActorKind   the owl is a figure of its own kind (its art: maintainer decision 3); WP-2 draws agents only
 * @typedef {{ x: number, y: number }} Point
 * @typedef {{ id: string, kind: ActorKind, model: object, pose: import("./poses.js").Pose, at: Point, carrying?: "envelope" | "box" | null, wander?: boolean, reach?: Point, depth?: number, room?: string }} Cast
 *   one figure as the view gives it; `wander` marks an idle figure the idle life may take to the room's objects and back (false: it has a task); `reach` is where a colleague stands to hand this figure something, as a figure point (an agent's); without it, the hand-overs stand beside; `room` is the agent's area key (the idle life takes the shelf, the window and the decor of its own room); `depth` is the figure's sort line while it stands at its cast point (a seat's own, just after its furniture), in art pixels: without it, or once the figure has moved off the point, the line is where its feet are (`place`'s third argument says which)
 * @typedef {{ el: HTMLElement, set: (model: object) => void, setFrame: (frame: number) => void, slots?: () => (import("./overlay.js").HeadSlots | null), arrange?: (place: import("./overlay.js").HeadPlace | undefined) => void, rescale?: (scale: number) => void }} Figure
 *   `slots` and `arrange` are the figure's head placement (WP-CHAT): its sizes and offsets for the layout, and the classes the layout chose; `rescale` takes another scale in place (CITY-LOOK Z13)
 * @typedef {{ id: string, kind: ActorKind, figure: Figure, model: string, pose: import("./poses.js").Pose, poseSince: number, phase: number, frameShown: number,
 *   at: Point, target: Point, castAt: Point, placedAt: Point | null, carrying: "envelope" | "box" | null, walk: import("./art/api.js").Dir | null,
 *   walkShown: import("./art/api.js").Dir | null, carryingShown: "envelope" | "box" | null, wander: boolean, cast: object,
 *   face: import("./art/api.js").Dir | null, faceShown: import("./art/api.js").Dir | null, onTrip: boolean, reach: Point | null, depth: number | null,
 *   room: string | null, act: { pose: import("./poses.js").Pose, held: import("./art/api.js").HeldItem, dir: import("./art/api.js").Dir, seated: boolean } | null, actShown: object | null,
 *   carry: import("./art/api.js").HeldItem, carryShown: import("./art/api.js").HeldItem, say: string | null, sayShown: string | null, emote: string | null, emoteShown: string | null, run: boolean, runShown: boolean,
 *   spotDepth: number | null, depthShown: number | null }} Actor
 *   The idle life's fields (idle.js): `act` is the pose an idle figure shows at rest (at a spot: a drink, a seat, a match), `carry` what it holds while it walks, `say` the line over
 *   its head, `emote` the emoji in the round mini-bubble beside it, `run` whether it runs (the way back to its desk, far away), and `spotDepth` the sort line of the spot it stands at; each `...Shown` is the value its figure was last set with
 *   (`depthShown`: the sort line it was last placed at).
 *   `face` is the way an agent on a trip stands while it hands its item over (faceShown: the one its figure was last set with), and a trip (`onTrip`) takes the figure off its idle activity; `reach` is the cast's.
 *   `castAt` is the last point a cast gave (a cast that gives the same point again leaves an idle figure's target alone); `walk` is the direction the
 *   mover is walking it (null at rest) and `walkShown` the one its figure was last set with (and `carryingShown` the item it was last set carrying: the owl's trips change `carrying` with no read); `cast` is the model object the view gave
 * @typedef {(actor: Actor, now: number) => boolean} Mover
 *   Moves `actor.at` toward `actor.target` (the stage copies every point it is given, so `at`, `target` and the caller's point are three objects and a mover may change `at` in place); returns true while it is still moving. The stage's seam for walking (WP-3): an agent walks between its places;
 *   the owl walks from the Reception to a receiving agent with an envelope and walks back (decision 1), and a delegating agent walks to the receiver with
 *   an envelope or a box (decision 4). No lines or trails are drawn between rooms (decision 4). The default is none: every move snaps.
 * @typedef {{ scale: number, origin: Point }} View   where art pixel (0, 0) stands in CSS pixels, and CSS pixels per art pixel (the seam for WP-7's camera)
 */

/** How many frames a stage waits for its host to be attached to the page before it sleeps (about 5 seconds of the ambient rate). */
export const ATTACH_FRAMES = 150;

/**
 * @param {{ raf: (fn: (t: number) => void) => number, caf: (h: number) => void, now: () => number, reduced: () => boolean, hidden?: () => boolean,
 *   alive?: () => boolean, attaching?: () => boolean, makeFigure: (cast: Cast) => Figure, place: (el: HTMLElement, point: Point, depth: number | null) => void, mover?: Mover, view: View,
 *   tick?: (actors: Map<string, Actor>, now: number) => boolean, camera?: (actors: Map<string, Actor>, now: number) => boolean,
 *   layout?: (actors: Map<string, Actor>) => void }} deps
 *   `tick` is a hook the frame loop calls (WP-IDLE's idle life): it returns true when it changed an actor's target. `attaching` says the figures' host is not in
 *   the page yet (a view is made and set before its frame is attached): a frame that finds it so waits, up to ATTACH_FRAMES frames, with its loops armed,
 *   instead of putting them to sleep for good (a stage that slept is woken only by the next read of the view, which may be far off). `camera` is the
 *   camera's frame (WP-7): runs after the moves; true while it still moves. `layout` places the figures' heads (WP-CHAT): it runs at the end of a frame in which a
 *   figure was placed, redrawn or the view changed, and at once on `relayout()`
 */
export function createStage(deps) {
  /** @type {Map<string, Actor>} */
  const actors = new Map();
  let view = deps.view;
  let renders = 0;
  let repaints = 0;
  let attachWait = 0;
  let rendering = false;
  let deferred = false;
  /** Whether a head moved or changed since the last layout (WP-CHAT). */
  let layoutDue = false;
  let disposed = false;

  /** @param {Point} p */
  const toCss = (p) => ({ x: view.origin.x + p.x * view.scale, y: view.origin.y + p.y * view.scale });

  /**
   * The sort line a figure is drawn at now: the sort line of the spot its idle activity stands at (a seat, a table's end, a machine) while it stands there; else its
   * cast's, while it stands where the cast put it; else null, and the line is where its feet are.
   * @param {Actor} actor @returns {number | null}
   */
  function effectiveDepth(actor) {
    if (actor.spotDepth !== null && actor.at.x === actor.target.x && actor.at.y === actor.target.y) return actor.spotDepth;
    return actor.depth !== null && actor.at.x === actor.castAt.x && actor.at.y === actor.castAt.y ? actor.depth : null;
  }

  /** @param {Actor} actor */
  function placeActor(actor) {
    const depth = effectiveDepth(actor);
    deps.place(actor.figure.el, toCss(actor.at), depth);
    layoutDue = true;
    actor.placedAt = { x: actor.at.x, y: actor.at.y };
    actor.depthShown = depth;
  }

  /** Move every actor that has a mover and still moves; true while one does. @param {number} now */
  function moveAll(now) {
    let moving = false;
    for (const actor of actors.values()) {
      if (deps.mover && deps.mover(actor, now)) moving = true;
      else {
        actor.at = { ...actor.target };
        actor.walk = null;
        actor.run = false;
      }
      const p = actor.placedAt;
      if (!p || p.x !== actor.at.x || p.y !== actor.at.y || effectiveDepth(actor) !== actor.depthShown) placeActor(actor);
    }
    return moving;
  }

  /**
   * What the figure draws: the cast's model, or the walk pose while the actor walks; the owl's also says what it carries, and it types only at its own place: standing
   * anywhere else (beside the agent it hands an envelope to) it is the idle owl, with no chair and no keyboard. @param {Actor} actor @returns {object}
   */
  const shown = (actor) => {
    let base = actor.cast;
    if (actor.kind === "owl") {
      const away = actor.at.x !== actor.castAt.x || actor.at.y !== actor.castAt.y;
      base = { ...base, carrying: actor.carrying, ...(away && /** @type {{ frame?: string }} */ (base).frame === "type" ? { frame: "idle" } : {}) };
    } else {
      if (actor.carrying) base = { ...base, held: actor.carrying, handing: actor.carrying };
      if (actor.say) base = { ...base, say: actor.say };
      if (actor.emote) base = { ...base, emote: actor.emote };
    }
    if (actor.walk) {
      const walking = { ...base, pose: actor.run ? "run" : "walk", dir: actor.walk, seated: false };
      return actor.carry !== "none" && !actor.carrying ? { ...walking, held: actor.carry } : walking;
    }
    if (actor.kind !== "owl" && actor.face) return { ...base, pose: "stand", dir: actor.face, seated: false };
    if (actor.kind !== "owl" && actor.act) return { ...base, pose: actor.act.pose, dir: actor.act.dir, held: actor.act.held, seated: actor.act.seated };
    return base;
  };
  /** @param {Actor} actor @returns {import("./poses.js").Pose} */
  const shownPose = (actor) => (actor.walk ? (actor.run ? "run" : "walk") : actor.kind !== "owl" && actor.face ? "stand" : actor.kind !== "owl" && actor.act ? actor.act.pose : actor.pose);

  /**
   * Set the figure again when what it shows changed (minor 2: its right frame at once). With `inPlace`, the change is one the figure takes on itself (another scale: Z13): it is
   * called in place of `set`, and the frame shown stays.
   * @param {Actor} actor @param {number} now @param {() => void} [inPlace]
   */
  function redraw(actor, now, inPlace) {
    const model = shown(actor);
    const key = JSON.stringify(model);
    actor.walkShown = actor.walk;
    actor.carryingShown = actor.carrying;
    actor.faceShown = actor.face;
    actor.actShown = actor.act;
    actor.sayShown = actor.say;
    actor.emoteShown = actor.emote;
    actor.carryShown = actor.carry;
    actor.runShown = actor.run;
    if (key === actor.model) return;
    layoutDue = true;
    actor.model = key;
    if (inPlace) { inPlace(); return; }
    actor.figure.set(model);
    const f = frameAt(shownPose(actor), now - actor.poseSince, deps.reduced(), actor.phase);
    if (f !== 0) {
      actor.figure.setFrame(f);
      repaints += 1;
    }
    actor.frameShown = f;
  }

  /**
   * A figure whose walk began, turned or ended is drawn in its new pose (a frame stringifies a model only here). With `all`, every figure is set again if its
   * model changed: that is a read of the view (`sync`), the one other time a model is stringified.
   * @param {number} now @param {boolean} [all]
   */
  function redrawChanged(now, all = false) {
    for (const actor of actors.values()) {
      if (actor.walk !== actor.walkShown || actor.face !== actor.faceShown || actor.act !== actor.actShown || actor.run !== actor.runShown) actor.poseSince = now;
      // the trips change what the owl carries with no read, and the idle life changes a line or what a figure holds: it is drawn again, and its pose clock stays
      else if (!all && actor.carrying === actor.carryingShown && actor.say === actor.sayShown && actor.emote === actor.emoteShown && actor.carry === actor.carryShown) continue;
      redraw(actor, now);
    }
  }

  /** The idle life's hook: true when it moved a target, which starts the move loop. @param {number} now */
  function tickAll(now) {
    if (deps.tick && deps.tick(actors, now) && !loop.isActive("move")) loop.start("move");
  }

  /** @param {number} _t */
  function render(_t) {
    if (deps.alive && !deps.alive()) {
      if (deps.attaching && deps.attaching() && attachWait < ATTACH_FRAMES) {
        attachWait += 1;
        return;
      }
      loop.stop("poses");
      loop.stop("move");
      loop.stop("camera");
      return;
    }
    attachWait = 0;
    renders += 1;
    const now = deps.now();
    const reduced = deps.reduced();
    // the poses loop runs while any figure has an animated pose, and a standing figure is animated (`stand` has 2 frames): the idle life's tick is called
    // here while idle figures stand, with no timer of its own
    tickAll(now);
    if (loop.isActive("move") && !moveAll(now)) loop.stop("move");
    if (deps.camera) {
      // the camera may redraw the view (a new level, a follow that ended), and the redraw syncs: its settle waits for the hook's end (review minor 13)
      rendering = true;
      const busy = deps.camera(actors, now);
      rendering = false;
      if (busy) { if (!loop.isActive("camera")) loop.start("camera"); }
      else loop.stop("camera");
      if (deferred) { deferred = false; settle(now, false); }
    }
    redrawChanged(now);
    for (const actor of actors.values()) {
      const f = frameAt(shownPose(actor), now - actor.poseSince, reduced, actor.phase);
      if (f !== actor.frameShown) {
        actor.figure.setFrame(f);
        actor.frameShown = f;
        repaints += 1;
      }
    }
    runLayout();
  }

  /** Place the heads when something that moves them changed since the last time. */
  function runLayout() {
    if (!layoutDue || !deps.layout) return;
    layoutDue = false;
    deps.layout(actors);
  }

  const loop = createLoop({ raf: deps.raf, caf: deps.caf, render, hidden: deps.hidden, reduced: deps.reduced });

  /**
   * Make or update the actor of each cast, drop the others, place what is new or moved and start or stop the animation of poses.
   * @param {Cast[]} casts
   * @returns {HTMLElement[]} the figures' elements in the casts' order
   */
  function sync(casts) {
    const now = deps.now();
    attachWait = 0;
    const seen = new Set();
    /** @type {HTMLElement[]} */
    const els = [];
    for (const cast of casts) {
      seen.add(cast.id);
      let actor = actors.get(cast.id);
      if (!actor) {
        actor = { id: cast.id, kind: cast.kind, figure: deps.makeFigure(cast), model: "", pose: cast.pose, poseSince: now, phase: phaseOf(cast.id),
          frameShown: -1, at: { ...cast.at }, target: { ...cast.at }, castAt: { ...cast.at }, placedAt: null, carrying: null, walk: null, walkShown: null,
          carryingShown: null, wander: false, cast: cast.model, face: null, faceShown: null, onTrip: false, reach: null, depth: null,
          room: null, act: null, actShown: null, carry: "none", carryShown: "none", say: null, sayShown: null, emote: null, emoteShown: null, run: false, runShown: false, spotDepth: null, depthShown: null };
        actors.set(cast.id, actor);
      }
      actor.cast = cast.model;
      if (cast.pose !== actor.pose) {
        actor.pose = cast.pose;
        actor.poseSince = now;
      }
      // only a cast that moved retargets: an unchanged one leaves an idle figure where it went
      if (cast.at.x !== actor.castAt.x || cast.at.y !== actor.castAt.y) {
        actor.target = { ...cast.at };
        actor.castAt = { ...cast.at };
      }
      actor.depth = cast.depth === undefined ? null : cast.depth;
      actor.room = cast.room === undefined ? null : cast.room;
      actor.wander = Boolean(cast.wander);
      actor.reach = cast.reach ? { ...cast.reach } : null;
      if (cast.carrying !== undefined) actor.carrying = cast.carrying;
      els.push(actor.figure.el);
    }
    for (const id of [...actors.keys()]) if (!seen.has(id)) actors.delete(id);
    if (rendering) deferred = true; else settle(now);
    return els;
  }

  /** @param {number} now @param {boolean} [hooks] false: no tick and no camera (a settle deferred inside a frame) */
  function settle(now, hooks = true) {
    // the tick comes first: the idle life takes back the target a read gave to a figure that is busy (or drops its activity for a task), before the mover looks at it
    const ticked = Boolean(hooks && deps.tick && deps.tick(actors, now));
    const moving = moveAll(now);
    redrawChanged(now, true);
    if ((moving || ticked) && !loop.isActive("move")) loop.start("move");
    if (hooks && deps.camera && deps.camera(actors, now) && !loop.isActive("camera")) loop.start("camera");
    const animated = [...actors.values()].some((a) => ANIMATED.has(a.pose) || a.walk || a.face || a.act);
    if (animated && !deps.reduced()) {
      if (!loop.isActive("poses")) loop.start("poses", { ambient: true });
    } else {
      loop.stop("poses");
    }
    runLayout();
  }

  /**
   * The one that attached the host says so: the wait for it starts over and the loops start again if they slept (the bounded wait of `attaching` is only a
   * fallback; a host attached late, or returned from away, is woken here). Cheap while the loops run.
   */
  function wake() {
    attachWait = 0;
    if (deps.alive && !deps.alive()) return;
    layoutDue = true;   // the host is attached now: the heads are measured again
    if (!loop.isActive("poses") && !loop.isActive("move")) settle(deps.now());
  }

  /** The camera's seam (WP-7): store the view and place every actor again. @param {View} next */
  function setView(next) {
    view = next;
    layoutDue = true;
    for (const actor of actors.values()) placeActor(actor);
  }

  /**
   * The view's scale changed and nothing else did (CITY-LOOK Z13): each figure takes the scale in place and is placed again, with no model set and no node made.
   * A figure without `rescale`, or one whose pose or item changed since it was last set, is set whole.
   * @param {View} next
   */
  function rescale(next) {
    view = next;
    const now = deps.now();
    for (const actor of actors.values()) {
      const current = actor.walk === actor.walkShown && actor.face === actor.faceShown && actor.act === actor.actShown && actor.run === actor.runShown
        && actor.carrying === actor.carryingShown && actor.carry === actor.carryShown && actor.say === actor.sayShown && actor.emote === actor.emoteShown;
      actor.cast = { ...actor.cast, scale: next.scale };
      const take = actor.figure.rescale;
      redraw(actor, now, current && take ? () => take(next.scale) : undefined);
      placeActor(actor);
    }
    relayout();
  }

  /** The camera moves (WP-7): draw frames until it says it stopped. A view not alive draws none; `wake` starts it later. */
  function glide() {
    if (deps.alive && !deps.alive()) return;
    if (!loop.isActive("camera")) loop.start("camera");
  }

  function stats() {
    return { renders, repaints, running: loop.isActive("poses"), walking: [...actors.values()].filter((a) => a.walk).length };
  }

  /**
   * Place the heads now, with no frame (a view just put its figures in the page and can measure them; a mark or the drawer changed the priorities).
   * Runs under reduced motion and for figures that stand still too.
   */
  function relayout() {
    layoutDue = false;
    if (!disposed && deps.layout) deps.layout(actors);
  }

  /**
   * The point `place` was given for an actor: its position in CSS pixels, rounded as the world's placement rounds it.
   * @param {Actor} actor @returns {Point}
   */
  function cssOf(actor) {
    const p = toCss(actor.at);
    return { x: Math.round(p.x), y: Math.round(p.y) };
  }

  function dispose() {
    disposed = true;
    loop.dispose();
    actors.clear();
  }

  return { sync, setView, rescale, wake, glide, actors, stats, relayout, cssOf, dispose };
}
