// @ts-check
// The building's walking: a mover for the stage (WP-2's `Mover` seam) that follows A* paths over the plan's walk cells, and the wander of idle figures
// in the break room. Pure: no DOM, no timer; the stage's frame loop calls it.
import { BLOCKED, FREE, SEAT, WalkGrid, PathFinder } from "./astar.js";
import { FOOT_DX, FOOT_DY, TILE, WALK_SPEED } from "./building/constants.js";
import { hash32, mulberry32 } from "./art/core/rng.js";
import { BLOCKED as CELL_BLOCKED, FREE as CELL_FREE, SEAT as CELL_SEAT } from "./building/cells.js";

/** @typedef {import("./stage.js").Actor} Actor */
/** @typedef {import("./stage.js").Point} Point */
/** @typedef {import("./building/cells.js").Cells} Cells */

// the plan's cell values and the path finder's are the same numbers, so a plan's cells fill the grid as they are
if (BLOCKED !== CELL_BLOCKED || FREE !== CELL_FREE || SEAT !== CELL_SEAT) throw new Error("the plan's walk cells and the path finder's disagree");

/** Tiles a second: Habblaud's 3.2 (`WALK_SPEED` is 3.2 * TILE pixels a second; decision 12 of 2026-12-21). */
export const SPEED = WALK_SPEED / TILE;
/** An idle figure at rest about this long gets up (the old page's WANDER_MS); each rests between half and one and a half of it. */
export const WANDER_MS = 8000;
/** The longest step of one frame, so that a tab that slept does not jump a figure through walls. */
export const MAX_STEP_MS = 100;

/**
 * The walk grid of a plan's cells.
 * @param {Cells} cells
 * @returns {WalkGrid}
 */
export function gridOf(cells) {
  const grid = new WalkGrid(cells.w, cells.h);
  for (let i = 0; i < cells.cells.length; i++) grid.set(i % cells.w, Math.floor(i / cells.w), cells.cells[i]);
  return grid;
}

/**
 * @typedef {{ goal: Point, points: Point[], i: number, last: number }} Walk   a path made for one target: the figure points to go through, the next one, and the clock of the last step
 */

/**
 * The mover of the stage. `anchorOf` gives the foot point inside a figure's box (an agent's is its picture's anchor).
 * @param {{ reduced: () => boolean, anchorOf: (actor: Actor) => Point }} deps
 */
export function createMover({ reduced, anchorOf }) {
  /** @type {WalkGrid | null} */
  let grid = null;
  /** @type {PathFinder | null} */
  let finder = null;
  /** @type {Point} */
  let origin = { x: 0, y: 0 };
  /** @type {Map<string, Walk>} */
  const paths = new Map();
  /** @type {number[]} */
  const out = [];

  /**
   * @param {Cells} cells
   * @param {Point} at the building's top left corner in picture pixels
   */
  function setGrid(cells, at) {
    grid = gridOf(cells);
    finder = new PathFinder(grid);
    origin = { x: at.x, y: at.y };
    paths.clear();
  }

  /** @param {Actor} actor @param {Point} p the foot point of a figure standing at `p` */
  const foot = (actor, p) => {
    const a = anchorOf(actor);
    return { x: p.x + a.x - origin.x, y: p.y + a.y - origin.y };
  };
  /** @param {Point} q */
  const tileOf = (q) => ({ tx: Math.floor(q.x / TILE), ty: Math.floor(q.y / TILE) });

  /**
   * The path of an actor to its target, or null when there is none (the figure then snaps: it never stands stuck).
   * @param {Actor} actor @param {number} now
   * @returns {Walk | null}
   */
  function pathOf(actor, now) {
    if (!grid || !finder) return null;
    const a = anchorOf(actor);
    const s = tileOf(foot(actor, actor.at));
    const g = tileOf(foot(actor, actor.target));
    let gx = g.tx;
    let gy = g.ty;
    if (!grid.walkable(gx, gy)) {
      const near = grid.nearestWalkable(gx, gy);
      if (!near) return null;
      gx = near.x;
      gy = near.y;
    }
    if (!finder.find(s.tx, s.ty, gx, gy, out)) return null;
    /** @type {Point[]} */
    const points = [];
    for (let k = 0; k < out.length; k += 2) {
      points.push({ x: out[k] * TILE + FOOT_DX - a.x + origin.x, y: out[k + 1] * TILE + FOOT_DY - a.y + origin.y });
    }
    points.push({ ...actor.target });
    return { goal: { ...actor.target }, points, i: 0, last: now };
  }

  /**
   * Move `actor.at` toward `actor.target` along its path; true while it is still on its way.
   * @param {Actor} actor @param {number} now
   * @returns {boolean}
   */
  function mover(actor, now) {
    if (reduced() || !grid || (actor.at.x === actor.target.x && actor.at.y === actor.target.y)) {
      actor.walk = null;
      paths.delete(actor.id);
      return false;
    }
    let path = paths.get(actor.id);
    if (!path || path.goal.x !== actor.target.x || path.goal.y !== actor.target.y) {
      const made = pathOf(actor, now);
      if (!made) {
        actor.walk = null;
        paths.delete(actor.id);
        return false;
      }
      path = made;
      paths.set(actor.id, path);
    }
    let left = (SPEED * TILE * Math.min(now - path.last, MAX_STEP_MS)) / 1000;
    path.last = now;
    let x = actor.at.x;
    let y = actor.at.y;
    const first = path.points[path.i];
    let dx = first.x - x;
    let dy = first.y - y;
    while (path.i < path.points.length) {
      const p = path.points[path.i];
      const ddx = p.x - x;
      const ddy = p.y - y;
      const dist = Math.hypot(ddx, ddy);
      if (dist > 0) {
        dx = ddx;
        dy = ddy;
      }
      if (dist <= left) {
        x = p.x;
        y = p.y;
        left -= dist;
        path.i += 1;
      } else {
        x += (ddx / dist) * left;
        y += (ddy / dist) * left;
        left = 0;
        break;
      }
    }
    actor.at = { x, y };
    if (path.i >= path.points.length) {
      actor.at = { ...actor.target };
      actor.walk = null;
      paths.delete(actor.id);
      return false;
    }
    actor.walk = Math.abs(dx) >= Math.abs(dy) ? (dx < 0 ? "left" : "right") : dy < 0 ? "up" : "down";
    return true;
  }

  return { mover, setGrid };
}

/**
 * The wander of idle figures: a resting one gets up after its rest and takes a free spot of the break room. `seed` is the project's id.
 * @param {{ seed: string, spots: Point[] }} deps
 */
export function createWander({ seed, spots }) {
  const random = mulberry32(hash32(seed));
  let list = spots.map((s) => ({ x: s.x, y: s.y }));
  /** @type {Map<string, number>} */
  const restUntil = new Map();

  /** @param {Point[]} next */
  function setSpots(next) {
    list = next.map((s) => ({ x: s.x, y: s.y }));
  }

  /**
   * @param {Map<string, Actor>} actors @param {number} now @param {boolean} reduced
   * @returns {boolean} true when a target changed
   */
  function tick(actors, now, reduced) {
    if (reduced) return false;
    for (const id of [...restUntil.keys()]) if (!actors.has(id)) restUntil.delete(id);
    let changed = false;
    for (const actor of actors.values()) {
      // a figure on a trip (a hand-over) is the trips' own: the wander never moves it
      const resting = actor.wander && !actor.onTrip && !actor.walk && actor.at.x === actor.target.x && actor.at.y === actor.target.y;
      if (!resting) {
        restUntil.delete(actor.id);
        continue;
      }
      const until = restUntil.get(actor.id);
      if (until === undefined) {
        restUntil.set(actor.id, now + WANDER_MS * (0.5 + random()));
        continue;
      }
      if (now < until) continue;
      const free = list.filter((s) => {
        for (const other of actors.values()) {
          if ((other.target.x === s.x && other.target.y === s.y) || (other.at.x === s.x && other.at.y === s.y)) return false;
        }
        return true;
      });
      if (free.length === 0) {
        restUntil.set(actor.id, now + WANDER_MS * (0.5 + random()));
        continue;
      }
      const pick = free[Math.min(free.length - 1, Math.floor(random() * free.length))];
      actor.target = { x: pick.x, y: pick.y };
      restUntil.delete(actor.id);
      changed = true;
    }
    return changed;
  }

  return { tick, setSpots };
}
