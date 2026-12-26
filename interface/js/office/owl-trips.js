// @ts-check
// The owl's trips (maintainer decision 1 of 2026-12-21): when the Reception hands work to an agent, the owl walks with an envelope to that agent, waits, and
// walks back to its place (on the desk, or behind it at work); one trip at a time, at most QUEUE_CAP waiting, none under reduced motion. Pure: the stage's tick calls it with the actors and the
// clock; no timer, no DOM, no clock of its own. The queue and the walk are the trip engine's (trips.js); this file says which task is new.

import { createTrips } from "./trips.js";

/** How long the owl waits beside the receiver. */
export const DWELL_MS = 600;
/** Trips that may wait their turn; a delivery past them is dropped (a burst of work does not make a parade). */
export const QUEUE_CAP = 3;
/** Where the owl stands beside a receiver, from the receiver's figure point: to its right, its feet level with the agent's (31 - 24 = 7). */
export const BESIDE = Object.freeze({ x: 20, y: 7 });

/** @typedef {{ task: string, to: string }} Delivery */
/** @typedef {import("./stage.js").Actor} Actor */

/**
 * @returns {{ see: (deliveries: Delivery[] | undefined) => void, tick: (actors: Map<string, Actor>, now: number, reduced: boolean) => boolean,
 *   clear: (actors: Map<string, Actor>) => void }}
 */
export function createOwlTrips() {
  const engine = createTrips({
    kind: "owl",
    dwellMs: DWELL_MS,
    queueCap: QUEUE_CAP,
    maxRunning: 1,
    waitingCap: QUEUE_CAP,
    ttlMs: Infinity,
    faces: false,
    keeps: true,   // the owl starts to work, or stops, while it is away: the envelope still arrives
    anchorOf: () => ({ x: 0, y: 0 }),
    destOf: (_walker, _receiver, place) => ({ x: place.x + BESIDE.x, y: place.y + BESIDE.y }),
  });
  /** The task ids of the previous read: null before the first one (the page's first read shows the state, not a change). @type {Set<string> | null} */
  let seen = null;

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
        if (seen.has(delivery.task)) continue;
        engine.offer("planning", { key: delivery.task, to: delivery.to, carrying: "envelope" });
      }
    }
    seen = ids;
  }

  return { see, tick: engine.tick, clear: engine.clear };
}
