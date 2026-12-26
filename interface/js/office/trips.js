// @ts-check
// The trips of the building (maintainer decisions 1 and 4 of 2026-12-21): a walker walks an item to a receiver, stands a moment, hands it over and walks
// back to its place. One trip at a time per walker, queues with caps, none under reduced motion. Used by the owl's trips (owl-trips.js) and the agents'
// hand-overs (handovers.js); each says which offers are new. Pure: the stage's tick calls it with the actors and the clock; no timer, no DOM, no clock of
// its own.

/** @typedef {import("./stage.js").Actor} Actor */
/** @typedef {import("./stage.js").Point} Point */
/** @typedef {import("./art/api.js").Dir} Dir */
/** @typedef {"envelope" | "box"} Item */
/** @typedef {{ key: string, to: string, carrying: Item }} Offer */
/** @typedef {{ phase: "out" | "dwell" | "back", key: string, to: string, cast: Point, dest: Point, until: number, face: Dir }} Trip */
/** @typedef {{ queue: (Offer & { age: number | null })[], trip: Trip | null, prev: number | null, prevFree: boolean }} Entry */

/**
 * The direction from `from` toward `to`, by the larger axis.
 * @param {Point} from @param {Point} to @returns {Dir}
 */
export function toward(from, to) {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  if (Math.abs(dx) >= Math.abs(dy)) return dx < 0 ? "left" : "right";
  return dy < 0 ? "up" : "down";
}

/** @param {Actor} actor */
const atRest = (actor) => actor.walk === null && actor.at.x === actor.target.x && actor.at.y === actor.target.y;

/**
 * @param {{ kind: "agent" | "owl", dwellMs: number, queueCap: number, maxRunning: number, waitingCap: number, ttlMs: number, faces: boolean, keeps?: boolean,
 *   destOf: (walker: Actor, receiver: Actor, place: Point) => Point, anchorOf: (actor: Actor) => Point }} options
 *   `keeps`: a read that moves the walker's own place does not end its trip; it walks on and comes back to the new place
 *   `place` is where the receiver will be: its `target`, or its `castAt` while it is on a trip of its own
 * @returns {{ offer: (walker: string, offer: Offer) => boolean, tick: (actors: Map<string, Actor>, now: number, reduced: boolean) => boolean,
 *   clear: (actors: Map<string, Actor>) => void, counts: () => { running: number, waiting: number } }}
 */
export function createTrips(options) {
  const { kind, dwellMs, queueCap, maxRunning, waitingCap, ttlMs, faces, keeps = false, destOf, anchorOf } = options;
  /** @type {Map<string, Entry>} */
  const walkers = new Map();

  const waiting = () => {
    let n = 0;
    for (const entry of walkers.values()) n += entry.queue.length;
    return n;
  };

  /**
   * @param {string} walker @param {Offer} offer
   * @returns {boolean} true when queued
   */
  function offer(walker, offer) {
    const entry = walkers.get(walker);
    if (entry) {
      if (entry.trip && entry.trip.key === offer.key) return false;
      if (entry.queue.some((q) => q.key === offer.key)) return false;
      if (entry.queue.length >= queueCap) return false;
    }
    if (waiting() >= waitingCap) return false;
    const target = entry || { queue: [], trip: null, prev: null, prevFree: false };
    target.queue.push({ ...offer, age: null });
    if (!entry) walkers.set(walker, target);
    return true;
  }

  /** @param {Actor} actor @param {Entry} entry @returns {boolean} true when the target moved */
  function end(actor, entry) {
    entry.trip = null;
    actor.carrying = null;
    actor.face = null;
    actor.onTrip = false;
    const moved = actor.target.x !== actor.castAt.x || actor.target.y !== actor.castAt.y;
    actor.target = { ...actor.castAt };
    return moved;
  }

  /** @param {Actor} a @param {Point} p */
  const feet = (a, p) => ({ x: p.x + anchorOf(a).x, y: p.y + anchorOf(a).y });

  /**
   * @param {Map<string, Actor>} actors @param {number} now @param {boolean} reduced
   * @returns {boolean} true when a target changed (the stage then starts its move loop)
   */
  function tick(actors, now, reduced) {
    let changed = false;
    if (reduced) {
      for (const [id, entry] of walkers) {
        entry.queue = [];
        const actor = actors.get(id);
        if (entry.trip && actor && end(actor, entry)) changed = true;
      }
      return changed;
    }
    /** Who a running trip is still walking to: such a walker waits for the item. @type {Set<string>} */
    const awaited = new Set();
    let running = 0;
    for (const entry of walkers.values()) {
      if (!entry.trip) continue;
      running += 1;
      if (entry.trip.phase !== "back") awaited.add(entry.trip.to);
    }
    for (const [id, entry] of [...walkers]) {
      const actor = actors.get(id);
      if (!actor || actor.kind !== kind) {
        if (entry.trip) running -= 1;
        walkers.delete(id);
        continue;
      }
      // an offer ages only over the time its walker was free to start (at rest, on no trip): a walker busy walking, or on a trip, keeps its offers fresh
      const dt = entry.prev === null || !entry.prevFree ? 0 : now - entry.prev;
      for (const q of entry.queue) q.age = q.age === null ? 0 : q.age + dt;
      entry.queue = entry.queue.filter((q) => /** @type {number} */ (q.age) <= ttlMs);
      entry.prev = now;
      entry.prevFree = false;
      const trip = entry.trip;
      const moved = Boolean(trip) && (actor.castAt.x !== /** @type {Trip} */ (trip).cast.x || actor.castAt.y !== /** @type {Trip} */ (trip).cast.y);
      if (trip && moved && keeps) {
        // a read moved the place, and the stage has sent the walker there: it goes there on its way back, and until then keeps to its errand
        trip.cast = { ...actor.castAt };
        if (trip.phase !== "back") actor.target = { ...trip.dest };
        changed = true;
      } else if (trip && moved) {
        // a read moved the place: the trip is over, and the stage has already sent the walker to the new one
        entry.trip = null;
        running -= 1;
        actor.carrying = null;
        actor.face = null;
        actor.onTrip = false;
        changed = true;
        continue;
      }
      if (trip) {
        if (trip.phase === "out" && atRest(actor)) {
          trip.phase = "dwell";
          trip.until = now + dwellMs;
        } else if (trip.phase === "dwell" && now >= trip.until) {
          trip.phase = "back";
          actor.carrying = null;
          actor.face = null;
          actor.target = { ...actor.castAt };
          changed = true;
        } else if (trip.phase === "back" && atRest(actor)) {
          entry.trip = null;
          running -= 1;
          actor.onTrip = false;
        }
      }
      entry.prevFree = !entry.trip && atRest(actor);
      if (entry.trip || entry.queue.length === 0 || running >= maxRunning || !atRest(actor) || awaited.has(id)) continue;
      while (entry.queue.length) {
        const next = /** @type {Offer & { age: number | null }} */ (entry.queue.shift());
        const receiver = actors.get(next.to);
        if (!receiver) continue;
        const place = receiver.onTrip ? { ...receiver.castAt } : { ...receiver.target };
        const dest = destOf(actor, receiver, place);
        const face = toward(feet(actor, dest), feet(receiver, place));
        entry.trip = { phase: "out", key: next.key, to: next.to, cast: { ...actor.castAt }, dest: { ...dest }, until: 0, face };
        actor.target = dest;
        actor.carrying = next.carrying;
        actor.onTrip = true;
        if (faces) actor.face = face;
        awaited.add(next.to);
        running += 1;
        changed = true;
        break;
      }
    }
    return changed;
  }

  /** @param {Map<string, Actor>} actors */
  function clear(actors) {
    for (const [id, entry] of walkers) {
      const actor = actors.get(id);
      if (entry.trip && actor) end(actor, entry);
    }
    walkers.clear();
  }

  function counts() {
    let running = 0;
    for (const entry of walkers.values()) if (entry.trip) running += 1;
    return { running, waiting: waiting() };
  }

  return { offer, tick, clear, counts };
}
