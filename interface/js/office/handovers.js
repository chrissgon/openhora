// @ts-check
// The agents' hand-overs (maintainer decision 4 of 2026-12-21; world-layout REQ-102, conversations REQ-57, EDGE-25, EDGE-26; ADR-0703): when an agent sends a
// message to another, the sender walks to the receiver with an envelope (a question, a request, a notice) or a box (a delivery), stands a moment facing
// it, hands the item over and walks back. The envelope and the box are the character renderer's held items, standing in for ART-ENVELOPE. Pure, as trips.js.
import { DWELL_MS } from "./owl-trips.js";
import { createTrips } from "./trips.js";

/** Where the sender stands, from the receiver's figure point: to its right, feet level (both are agents: the same anchor). */
export const BESIDE_AGENT = Object.freeze({ x: 20, y: 0 });
/** Hand-overs that may wait per sender; one past them is dropped, as the owl's are. */
export const SENDER_QUEUE = 3;
/** Senders walking at once. */
export const MAX_WALKING = 4;
/** Hand-overs waiting in all. */
export const ALL_WAITING = 8;
/** An offer is dropped after waiting this long with its sender free to start (at rest, on no trip); time the sender is busy does not count, so a late walk does not trail its feed line but a long walk to the desk does not lose it. */
export const OFFER_TTL_MS = 10000;

/** @typedef {{ id: number, from: string, to: string, carrying: "envelope" | "box" }} Handover */

/**
 * @param {{ anchorOf: (actor: import("./stage.js").Actor) => import("./stage.js").Point }} options
 * @returns {{ see: (handovers: Handover[] | undefined) => void, tick: (actors: Map<string, import("./stage.js").Actor>, now: number, reduced: boolean) => boolean,
 *   clear: (actors: Map<string, import("./stage.js").Actor>) => void, counts: () => { running: number, waiting: number } }}
 */
export function createHandovers({ anchorOf }) {
  const engine = createTrips({
    kind: "agent",
    dwellMs: DWELL_MS,
    queueCap: SENDER_QUEUE,
    maxRunning: MAX_WALKING,
    waitingCap: ALL_WAITING,
    ttlMs: OFFER_TTL_MS,
    faces: true,
    anchorOf,
    destOf: (_walker, receiver, place) => (receiver.reach ? { ...receiver.reach } : { x: place.x + BESIDE_AGENT.x, y: place.y + BESIDE_AGENT.y }),
  });
  /** The highest message id seen: null before the first read (old messages never replay, ADR-0703). @type {number | null} */
  let highest = null;

  /**
   * A missing read (undefined) leaves the record alone. Of the new messages of one read each sender walks once, to the receiver of its newest (EDGE-26).
   * @param {Handover[] | undefined} list
   */
  function see(list) {
    if (list === undefined) return;
    const ids = list.map((h) => h.id).filter((id) => Number.isFinite(id));
    const top = ids.length ? Math.max(...ids) : -Infinity;
    if (highest === null) {
      highest = top;
      return;
    }
    const floor = highest;
    /** @type {Map<string, Handover>} */
    const newest = new Map();
    for (const h of list) {
      if (!Number.isFinite(h.id) || h.id <= floor) continue;
      const kept = newest.get(h.from);
      if (!kept || h.id > kept.id) newest.set(h.from, h);
    }
    for (const h of [...newest.values()].sort((a, b) => a.id - b.id)) engine.offer(h.from, { key: String(h.id), to: h.to, carrying: h.carrying });
    highest = Math.max(highest, top);
  }

  return { see, tick: engine.tick, clear: engine.clear, counts: engine.counts };
}
