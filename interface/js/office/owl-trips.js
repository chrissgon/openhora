// @ts-check
// The owl's trips (maintainer decision 1 of 2026-12-21): when the Reception hands work to an agent, the owl walks with an envelope to that agent, waits, and
// walks back to its perch; one trip at a time, at most QUEUE_CAP waiting, none under reduced motion. Pure: the stage's tick calls it with the actors and the
// clock; no timer, no DOM, no clock of its own.

/** How long the owl waits beside the receiver. */
export const DWELL_MS = 600;
/** Trips that may wait their turn; a delivery past them is dropped (a burst of work does not make a parade). */
export const QUEUE_CAP = 3;
/** Where the owl stands beside a receiver, from the receiver's figure point: to its right, its feet level with the agent's (31 - 24 = 7). */
export const BESIDE = Object.freeze({ x: 20, y: 7 });

/** @typedef {{ task: string, to: string }} Delivery */
/** @typedef {import("./stage.js").Actor} Actor */
/** @typedef {{ phase: "out" | "dwell" | "back", home: import("./stage.js").Point, until: number }} Trip */

/**
 * @returns {{ see: (deliveries: Delivery[] | undefined) => void, tick: (actors: Map<string, Actor>, now: number, reduced: boolean) => boolean }}
 */
export function createOwlTrips() {
  /** The task ids of the previous read: null before the first one (the page's first read shows the state, not a change). @type {Set<string> | null} */
  let seen = null;
  /** @type {Delivery[]} */
  let queue = [];
  /** @type {Trip | null} */
  let trip = null;

  /**
   * A read with no tasks (the status failed, or came back empty) is unknown, not "no tasks": the record stays, so the next good read does not make every open
   * task look new, and the first good read after a failed first one only seeds the record.
   * @param {Delivery[] | undefined} deliveries
   */
  function see(deliveries) {
    if (!deliveries || deliveries.length === 0) return;
    const ids = new Set(deliveries.map((d) => d.task));
    if (seen) {
      for (const delivery of deliveries) {
        if (seen.has(delivery.task) || queue.some((q) => q.task === delivery.task)) continue;
        if (queue.length < QUEUE_CAP) queue.push({ task: delivery.task, to: delivery.to });
      }
    }
    seen = ids;
  }

  /** @param {Actor} owl @returns {boolean} true when the target moved */
  function end(owl) {
    trip = null;
    const moved = owl.target.x !== owl.castAt.x || owl.target.y !== owl.castAt.y;
    owl.carrying = null;
    owl.target = { ...owl.castAt };
    return moved;
  }

  /** @param {Actor} owl */
  const arrived = (owl) => owl.walk === null && owl.at.x === owl.target.x && owl.at.y === owl.target.y;

  /**
   * @param {Map<string, Actor>} actors @param {number} now @param {boolean} reduced
   * @returns {boolean} true when the owl's target changed (the stage then starts its move loop)
   */
  function tick(actors, now, reduced) {
    const owl = actors.get("planning");
    if (!owl || owl.kind !== "owl") return false;
    if (reduced) {
      queue = [];
      if (!trip) return false;
      return end(owl);
    }
    if (trip && (owl.castAt.x !== trip.home.x || owl.castAt.y !== trip.home.y)) {
      // a read moved the perch: the trip is over, and the stage has already sent the owl to the new one
      trip = null;
      owl.carrying = null;
      return true;
    }
    if (!trip) {
      while (queue.length) {
        const next = /** @type {Delivery} */ (queue.shift());
        const receiver = actors.get(next.to);
        if (!receiver) continue;
        // the receiver's target, not where it is: the work that starts the trip is what sends it from the break room to its desk
        owl.target = { x: receiver.target.x + BESIDE.x, y: receiver.target.y + BESIDE.y };
        owl.carrying = "envelope";
        trip = { phase: "out", home: { ...owl.castAt }, until: 0 };
        return true;
      }
      return false;
    }
    if (trip.phase === "out" && arrived(owl)) {
      trip.phase = "dwell";
      trip.until = now + DWELL_MS;
      return false;
    }
    if (trip.phase === "dwell" && now >= trip.until) {
      trip.phase = "back";
      owl.carrying = null;
      owl.target = { ...owl.castAt };
      return true;
    }
    if (trip.phase === "back" && arrived(owl)) trip = null;
    return false;
  }

  return { see, tick };
}
