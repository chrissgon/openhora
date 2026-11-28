// @ts-check
// Where each agent is and how it gets there: pure, no document, no clock of its own (the caller gives the time and the random numbers).
// An agent that works, is queued or is off sits at its seat; one that waits for the person stands at the board; an idle one sits until it
// wanders. A walk is the A* port's path, followed at SPEED tiles a second; with no path, or with reduced motion, the figure is set on its place at once.
// Each figure also has its pose (poses.js maps the agent's state to it) and the time it has been in it, which gives the frame to draw.

import { fnv1a32 } from "./hash.js";
import { ANIMATED, frameAt, poseFor } from "./poses.js";

/**
 * @typedef {import("./room.js").Room} Room
 * @typedef {import("./room.js").Tile} Tile
 * @typedef {"down" | "up" | "left" | "right"} Dir
 * @typedef {{find(sx: number, sy: number, gx: number, gy: number, out: number[]): boolean}} Finder  a PathFinder over the room's grid
 * @typedef {{name: string, state: string}} WalkAgent
 * @typedef {import("./art/api.js").Pose} Pose
 * @typedef {{name: string, x: number, y: number, path: number[], target: Tile | null, dir: Dir, restMs: number, state: string, home: Tile,
 *   wanderAfter: number, pose: Pose, poseMs: number, phase: number}} Walker
 * @typedef {{name: string, x: number, y: number, dir: Dir, pose: Pose, frame: number}} Figure
 */

export const SPEED = 4;               // tiles a second
export const WANDER_MS = 8000;        // an idle figure at rest this long gets up
const PHASE_MS = 1000;                // each figure's clock starts at its own phase, under this, so that figures of one pose are not in step
export const WANDER_TICK_MS = 1000;   // how often the view lets time pass for figures at rest (each rests its own time, between half and one and a half WANDER_MS)

/**
 * The tile an agent belongs on: its seat (index = the seat's number), or the board for one that waits (waitingIndex = its turn among them).
 * @param {{state: string}} agent
 * @param {number} index
 * @param {Room} room
 * @param {number} waitingIndex
 * @returns {Tile}
 */
export function placeOf(agent, index, room, waitingIndex) {
  const seat = room.seats[index].seat;
  if (agent.state === "waiting" && room.board.length) return room.board[waitingIndex % room.board.length];
  return seat;
}

/**
 * A generator of numbers in [0, 1) from a seed (mulberry32): the view seeds it with the project's hash so that a reload does not move the figures.
 * @param {number} seed
 * @returns {() => number}
 */
export function seeded(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * The figures of a room: {retarget(agents, {reduced}), advance(dtMs, nowMs, random), positions(), moving()}. `finder` is a PathFinder over the room's grid.
 * agents: the drawn ones, in seat order: [{name, state}].
 * @param {Room} room
 * @param {Finder} finder
 */
export function createWalkers(room, finder) {
  /** @type {Map<string, Walker>} */
  const walkers = new Map();
  let reduced = false;
  /** @type {number[]} */
  const out = [];

  /** @param {Walker} walker @param {Tile} target */
  function place(walker, target) {
    walker.x = target.x;
    walker.y = target.y;
    walker.path = [];
    walker.target = target;
    walker.restMs = 0;
    settlePose(walker);
  }

  /** The pose and direction the figure's state and place ask for; a change of pose restarts its clock at the figure's own phase. */
  function settlePose(/** @type {Walker} */ walker) {
    const atSeat = walker.x === walker.home.x && walker.y === walker.home.y;
    const next = poseFor({ state: walker.state, walking: walker.path.length > 0, atSeat, walkDir: walker.dir });
    walker.dir = next.dir;
    if (next.pose !== walker.pose) {
      walker.pose = next.pose;
      walker.poseMs = walker.phase;
    }
  }

  /** How long this figure rests before it wanders: its own, from the random it was given (one WANDER_MS when it was given none). */
  const restFor = (/** @type {(() => number) | null} */ random) => (random ? WANDER_MS * (0.5 + random()) : WANDER_MS);

  /** @param {Walker} walker @param {Tile} target */
  function goTo(walker, target) {
    const same = walker.target && walker.target.x === target.x && walker.target.y === target.y;
    if (same) return;
    if (reduced) return place(walker, target);
    // a figure part-way along a step finishes it first, then takes the new path from that tile
    const keep = walker.path.length ? walker.path.slice(0, 2) : [];
    const from = keep.length ? { x: keep[0], y: keep[1] } : { x: Math.round(walker.x), y: Math.round(walker.y) };
    if (!finder.find(from.x, from.y, target.x, target.y, out)) return place(walker, target);
    walker.path = keep.concat(out);
    walker.target = target;
    walker.restMs = 0;
  }

  return {
    /**
     * Give each drawn agent its place for its state; a figure that already stands where it should is left alone (an idle one may be wandering).
     * @param {WalkAgent[]} agents
     * @param {{reduced?: boolean, random?: (() => number) | null}} [options]
     */
    retarget(agents, options = {}) {
      reduced = Boolean(options.reduced);
      const random = options.random || null;
      const names = new Set(agents.map((a) => a.name));
      for (const name of [...walkers.keys()]) if (!names.has(name)) walkers.delete(name);
      let waitingIndex = 0;
      agents.forEach((agent, index) => {
        const target = placeOf(agent, index, room, waitingIndex);
        if (agent.state === "waiting") waitingIndex += 1;
        let walker = walkers.get(agent.name);
        if (!walker) {
          walker = { name: agent.name, x: 0, y: 0, path: [], target: null, dir: "down", restMs: 0, state: agent.state, home: room.seats[index].seat,
            wanderAfter: restFor(random), pose: "stand", poseMs: 0, phase: fnv1a32(agent.name) % PHASE_MS };
          walkers.set(agent.name, walker);
          place(walker, target);
          return;
        }
        walker.home = room.seats[index].seat;
        const changed = walker.state !== agent.state;
        walker.state = agent.state;
        // an idle figure that is away from its seat because it wandered stays there until it rests long enough to return
        if (!(agent.state === "idle" && !changed)) goTo(walker, target);
        settlePose(walker);
      });
    },

    /**
     * Move every figure `dtMs` along its path (and let its pose's clock run); an idle figure at rest for WANDER_MS gets up (or goes back to its seat).
     * @param {number} dtMs
     * @param {number} nowMs
     * @param {() => number} random
     */
    advance(dtMs, nowMs, random) {
      for (const walker of walkers.values()) {
        walker.poseMs += dtMs;
        if (walker.path.length) {
          let budget = (SPEED * dtMs) / 1000;
          while (budget > 0 && walker.path.length) {
            const tx = walker.path[0];
            const ty = walker.path[1];
            const dx = tx - walker.x;
            const dy = ty - walker.y;
            const dist = Math.abs(dx) + Math.abs(dy);
            if (dx > 0) walker.dir = "right";
            else if (dx < 0) walker.dir = "left";
            else if (dy > 0) walker.dir = "down";
            else if (dy < 0) walker.dir = "up";
            if (dist <= budget) {
              walker.x = tx;
              walker.y = ty;
              walker.path.splice(0, 2);
              budget -= dist;
            } else {
              walker.x += Math.sign(dx) * budget;
              walker.y += Math.sign(dy) * budget;
              budget = 0;
            }
          }
          if (!walker.path.length) walker.restMs = 0;
          settlePose(walker);
          continue;
        }
        walker.restMs += dtMs;
        if (walker.state !== "idle" || reduced || walker.restMs < walker.wanderAfter || !room.wander.length) continue;
        const away = walker.x !== walker.home.x || walker.y !== walker.home.y;
        const target = away ? walker.home : room.wander[Math.floor(random() * room.wander.length)];
        walker.target = null;
        goTo(walker, target);
        settlePose(walker);
        walker.restMs = 0;
        walker.wanderAfter = restFor(random);
      }
    },

    /**
     * Reduced motion was turned on or off (a retarget sets it too): under it no frame of any figure runs.
     * @param {boolean} value
     */
    setReduced(value) {
      reduced = Boolean(value);
    },

    /** Put every figure on its place at once (reduced motion was turned on while some were walking). */
    settle() {
      for (const walker of walkers.values()) if (walker.path.length && walker.target) place(walker, walker.target);
    },

    /**
     * Every figure: [{name, x, y, dir, pose, frame}] (x and y in tiles, fractional while walking); the frame is 0 under reduced motion.
     * @returns {Figure[]}
     */
    positions() {
      return [...walkers.values()].map((w) => ({ name: w.name, x: w.x, y: w.y, dir: w.dir, pose: w.pose, frame: frameAt(w.pose, w.poseMs, reduced) }));
    },

    /** True while any figure has a path to follow. */
    moving() {
      return [...walkers.values()].some((w) => w.path.length > 0);
    },

    /** True while a frame of any figure changes by itself (it walks, types or waves; never under reduced motion): the loop runs only then. */
    animating() {
      return !reduced && [...walkers.values()].some((w) => w.path.length > 0 || ANIMATED.has(w.pose));
    },
  };
}
