// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/sim/spots.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; findFreeGroup without rng takes the first free group, not a random one (no Math.random).
//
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

// The spots of the idle life with their reservations (one occupant per spot) and the search for a free one. Pure: no DOM, no timer.

/** @typedef {import("./idle-spots.js").IdleSpot} IdleSpot */

export class SpotRegistry {
  constructor() {
    /** @type {Map<string, IdleSpot>} */
    this.spots = new Map();
    /** @type {Map<string, string>} */
    this.owners = new Map();
    /** @type {Map<string, IdleSpot[]>} */
    this.byKind = new Map();
    /** @type {Map<string, IdleSpot[]>} */
    this.byGroup = new Map();
  }

  /**
   * Replace the set of spots, keeping the reservations of those that still exist. Returns the reservations that were lost.
   * @param {Iterable<IdleSpot>} spots
   * @returns {{ spotId: string, owner: string }[]}
   */
  setSpots(spots) {
    this.spots.clear();
    this.byKind.clear();
    this.byGroup.clear();
    for (const s of spots) {
      this.spots.set(s.id, s);
      let list = this.byKind.get(s.kind);
      if (!list) this.byKind.set(s.kind, (list = []));
      list.push(s);
      if (s.group) {
        let g = this.byGroup.get(s.group);
        if (!g) this.byGroup.set(s.group, (g = []));
        g.push(s);
      }
    }
    /** @type {{ spotId: string, owner: string }[]} */
    const lost = [];
    for (const [spotId, owner] of [...this.owners]) {
      if (!this.spots.has(spotId)) {
        lost.push({ spotId, owner });
        this.owners.delete(spotId);
      }
    }
    return lost;
  }

  /** @param {string | null | undefined} id @returns {IdleSpot | undefined} */
  get(id) {
    return id ? this.spots.get(id) : undefined;
  }

  /** @returns {IterableIterator<IdleSpot>} */
  all() {
    return this.spots.values();
  }

  /** @param {string} kind @returns {readonly IdleSpot[]} */
  ofKind(kind) {
    return this.byKind.get(kind) ?? [];
  }

  /** @param {string} group @returns {readonly IdleSpot[]} */
  group(group) {
    return this.byGroup.get(group) ?? [];
  }

  /** @param {string} id @returns {string | undefined} */
  ownerOf(id) {
    return this.owners.get(id);
  }

  /** @param {string} id @param {string} [by] @returns {boolean} */
  isFree(id, by) {
    const o = this.owners.get(id);
    return o === undefined || o === by;
  }

  /** @param {string} id @param {string} by @returns {boolean} */
  reserve(id, by) {
    if (!this.spots.has(id) || !this.isFree(id, by)) return false;
    this.owners.set(id, by);
    return true;
  }

  /** @param {string | null | undefined} id @param {string} by */
  release(id, by) {
    if (id && this.owners.get(id) === by) this.owners.delete(id);
  }

  /** @param {string} by */
  releaseAll(by) {
    for (const [id, o] of [...this.owners]) if (o === by) this.owners.delete(id);
  }

  /**
   * The spots reserved by someone.
   * @param {string} by
   * @returns {string[]}
   */
  reservedBy(by) {
    /** @type {string[]} */
    const out = [];
    for (const [id, o] of this.owners) if (o === by) out.push(id);
    return out;
  }

  /**
   * A free spot of a kind, the nearest to `near` (Manhattan distance in tiles), optionally filtered. With `rng`, it draws among the 3 nearest to vary the
   * destination.
   * @param {string} kind
   * @param {{ near?: { tx: number, ty: number }, filter?: (s: IdleSpot) => boolean, by?: string, rng?: () => number }} [opts]
   * @returns {IdleSpot | null}
   */
  findFree(kind, opts = {}) {
    const list = this.byKind.get(kind);
    if (!list) return null;
    /** @type {{ s: IdleSpot, d: number }[]} */
    const cands = [];
    for (const s of list) {
      if (!this.isFree(s.id, opts.by)) continue;
      if (opts.filter && !opts.filter(s)) continue;
      const d = opts.near ? Math.abs(s.tx - opts.near.tx) + Math.abs(s.ty - opts.near.ty) : 0;
      cands.push({ s, d });
    }
    if (!cands.length) return null;
    cands.sort((a, b) => a.d - b.d);
    if (opts.rng) return cands[Math.floor(opts.rng() * Math.min(3, cands.length))].s;
    return cands[0].s;
  }

  /**
   * A group (a pair) of a kind that is entirely free: its spots. With `rng` it draws among the free groups; without, it takes the first.
   * @param {string} kind
   * @param {{ rng?: () => number, filter?: (g: readonly IdleSpot[]) => boolean }} [opts]
   * @returns {readonly IdleSpot[] | null}
   */
  findFreeGroup(kind, opts = {}) {
    /** @type {(readonly IdleSpot[])[]} */
    const groups = [];
    const seen = new Set();
    for (const s of this.byKind.get(kind) ?? []) {
      if (!s.group || seen.has(s.group)) continue;
      seen.add(s.group);
      const g = this.group(s.group);
      if (g.length < 2 || !g.every((x) => this.isFree(x.id))) continue;
      if (opts.filter && !opts.filter(g)) continue;
      groups.push(g);
    }
    if (!groups.length) return null;
    if (!opts.rng) return groups[0];
    return groups[Math.min(groups.length - 1, Math.floor(opts.rng() * groups.length))];
  }
}
