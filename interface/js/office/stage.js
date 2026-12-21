// @ts-check
// The building's persistent scene: one actor per figure id, kept across the view's reads, and the frame loop that animates their poses. The stage knows
// no DOM: it is given a function that makes a figure, a function that places an element, and the browser's animation frame and clock, so a test runs it
// with a fake clock. Seams for the next packages, named and not built: the mover (walking), the view (the camera), the owl's kind, a carried item.

import { createLoop } from "./loop.js";
import { ANIMATED, frameAt, phaseOf } from "./poses.js";

/**
 * @typedef {"agent" | "owl"} ActorKind   the owl is a figure of its own kind (its art: maintainer decision 3); WP-2 draws agents only
 * @typedef {{ x: number, y: number }} Point
 * @typedef {{ id: string, kind: ActorKind, model: object, pose: import("./poses.js").Pose, at: Point, carrying?: "envelope" | "box" | null }} Cast   one figure as the view gives it
 * @typedef {{ el: HTMLElement, set: (model: any) => void, setFrame: (frame: number) => void }} Figure
 * @typedef {{ id: string, kind: ActorKind, figure: Figure, model: string, pose: import("./poses.js").Pose, poseSince: number, phase: number, frameShown: number,
 *   at: Point, target: Point, placedAt: Point | null, carrying: "envelope" | "box" | null }} Actor
 * @typedef {(actor: Actor, now: number) => boolean} Mover
 *   Moves `actor.at` toward `actor.target` (the stage copies every point it is given, so `at`, `target` and the caller's point are three objects and a mover may change `at` in place); returns true while it is still moving. The stage's seam for walking (WP-3): an agent walks between its places;
 *   the owl walks from the Reception to a receiving agent with an envelope and walks back (decision 1), and a delegating agent walks to the receiver with
 *   an envelope or a box (decision 4). No lines or trails are drawn between rooms (decision 4). The default is none: every move snaps.
 * @typedef {{ scale: number, origin: Point }} View   where art pixel (0, 0) stands in CSS pixels, and CSS pixels per art pixel (the seam for WP-7's camera)
 */

/**
 * @param {{ raf: (fn: (t: number) => void) => number, caf: (h: number) => void, now: () => number, reduced: () => boolean, hidden?: () => boolean,
 *   alive?: () => boolean, makeFigure: (cast: Cast) => Figure, place: (el: HTMLElement, point: Point) => void, mover?: Mover, view: View }} deps
 */
export function createStage(deps) {
  /** @type {Map<string, Actor>} */
  const actors = new Map();
  let view = deps.view;
  let renders = 0;
  let repaints = 0;

  /** @param {Point} p */
  const toCss = (p) => ({ x: view.origin.x + p.x * view.scale, y: view.origin.y + p.y * view.scale });

  /** @param {Actor} actor */
  function placeActor(actor) {
    deps.place(actor.figure.el, toCss(actor.at));
    actor.placedAt = { x: actor.at.x, y: actor.at.y };
  }

  /** Move every actor that has a mover and still moves; true while one does. @param {number} now */
  function moveAll(now) {
    let moving = false;
    for (const actor of actors.values()) {
      if (deps.mover && deps.mover(actor, now)) moving = true;
      else actor.at = { ...actor.target };
      const p = actor.placedAt;
      if (!p || p.x !== actor.at.x || p.y !== actor.at.y) placeActor(actor);
    }
    return moving;
  }

  /** @param {number} _t */
  function render(_t) {
    if (deps.alive && !deps.alive()) {
      loop.stop("poses");
      loop.stop("move");
      return;
    }
    renders += 1;
    const now = deps.now();
    const reduced = deps.reduced();
    for (const actor of actors.values()) {
      const f = frameAt(/** @type {any} */ (actor.pose), now - actor.poseSince, reduced, actor.phase);
      if (f !== actor.frameShown) {
        actor.figure.setFrame(f);
        actor.frameShown = f;
        repaints += 1;
      }
    }
    if (loop.isActive("move") && !moveAll(now)) loop.stop("move");
  }

  const loop = createLoop({ raf: deps.raf, caf: deps.caf, render, hidden: deps.hidden, reduced: deps.reduced });

  /**
   * Make or update the actor of each cast, drop the others, place what is new or moved and start or stop the animation of poses.
   * @param {Cast[]} casts
   * @returns {HTMLElement[]} the figures' elements in the casts' order
   */
  function sync(casts) {
    const now = deps.now();
    const seen = new Set();
    /** @type {HTMLElement[]} */
    const els = [];
    for (const cast of casts) {
      seen.add(cast.id);
      let actor = actors.get(cast.id);
      if (!actor) {
        actor = { id: cast.id, kind: cast.kind, figure: deps.makeFigure(cast), model: "", pose: cast.pose, poseSince: now, phase: phaseOf(cast.id),
          frameShown: -1, at: { ...cast.at }, target: { ...cast.at }, placedAt: null, carrying: null };
        actors.set(cast.id, actor);
      }
      const key = JSON.stringify(cast.model);
      if (key !== actor.model) {
        actor.figure.set(cast.model);
        actor.model = key;
        actor.frameShown = 0;
      }
      if (cast.pose !== actor.pose) {
        actor.pose = cast.pose;
        actor.poseSince = now;
      }
      actor.target = { ...cast.at };
      actor.carrying = cast.carrying ?? null;
      els.push(actor.figure.el);
    }
    for (const id of [...actors.keys()]) if (!seen.has(id)) actors.delete(id);
    settle(now);
    return els;
  }

  /** @param {number} now */
  function settle(now) {
    let moving = false;
    for (const actor of actors.values()) {
      if (deps.mover && deps.mover(actor, now)) moving = true;
      else actor.at = { ...actor.target };
      const p = actor.placedAt;
      if (!p || p.x !== actor.at.x || p.y !== actor.at.y) placeActor(actor);
    }
    if (moving && !loop.isActive("move")) loop.start("move");
    const animated = [...actors.values()].some((a) => ANIMATED.has(a.pose));
    if (animated && !deps.reduced()) {
      if (!loop.isActive("poses")) loop.start("poses", { ambient: true });
    } else {
      loop.stop("poses");
    }
  }

  /** The camera's seam (WP-7): store the view and place every actor again. @param {View} next */
  function setView(next) {
    view = next;
    for (const actor of actors.values()) placeActor(actor);
  }

  function stats() {
    return { renders, repaints, running: loop.isActive("poses") };
  }

  function dispose() {
    loop.dispose();
    actors.clear();
  }

  return { sync, setView, actors, stats, dispose };
}
