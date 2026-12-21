// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/social/persona.ts, client/src/world/social/gathering.ts and shared/world/protocol.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; the traits are ten of the source's fourteen, renamed in English (competitive, games, shows, coffee, jokes, sport, shy, naps, calm, reading): bets, thrift, gossip and vanity are not ported, nor bonds and catchphrases; the persona is drawn from mulberry32(hash32(id)) in place of the seed mix; only the weights of the activities and the gathering kinds this office has are kept; partnerScore has no bond term.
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

// The personalities of the building's figures: each agent has two or three traits, drawn from its id alone (the same agent is the same person in every
// browser), which change what it prefers to do alone, which gathering it asks for, whom it asks and what it talks about. Pure: no DOM, no timer, no clock.
import { hash32, mulberry32 } from "./art/core/rng.js";
import { IDLE_WEIGHTS } from "./idle.js";

/** @typedef {"competitive" | "games" | "shows" | "coffee" | "jokes" | "sport" | "shy" | "naps" | "calm" | "reading"} Trait */
/** @typedef {{ traits: Trait[], sociability: number, skill: number }} Persona */
/** @typedef {"talk" | "pingpong"} GatherKind */

/** The traits, in this order: the draw depends on it. */
export const TRAITS = Object.freeze(/** @type {Trait[]} */ (["competitive", "games", "shows", "coffee", "jokes", "sport", "shy", "naps", "calm", "reading"]));
/** The pairs of traits that do not go together in one person. */
export const CLASHES = Object.freeze([["shy", "jokes"], ["sport", "naps"], ["calm", "competitive"]]);

/** The base weight of each gathering kind when a figure picks one. */
export const BASE = Object.freeze({ pingpong: 9, talk: 8 });

/** How much each trait multiplies the want of each solo outing (only an outing the weights hold is multiplied). */
const SOLO_K = Object.freeze(/** @type {Record<string, Record<string, number>>} */ ({
  coffee: { coffee: 3 },
  reading: { shelf: 3, phone: 1.6, window: 1.2 },
  naps: { lounge: 2.5 },
  sport: { stretch: 2.5, water: 1.5 },
  calm: { window: 2.5, stretch: 1.5 },
  games: { phone: 1.4 },
  shy: { window: 1.5, shelf: 1.5, phone: 1.5 },
  shows: { phone: 1.5, lounge: 1.3 },
}));

/** How much each trait multiplies the want of each gathering kind. */
const TRAIT_K = Object.freeze(/** @type {Record<string, Record<string, number>>} */ ({
  sport: { pingpong: 3 },
  competitive: { pingpong: 1.8 },
  jokes: { talk: 1.5 },
  shy: { talk: 0.6, pingpong: 0.7 },
  naps: { pingpong: 0.6 },
  calm: { talk: 1.3, pingpong: 0.7 },
}));

/** The topic a trait talks about (a trait with none is not here). */
export const TOPIC_OF = Object.freeze(/** @type {Record<string, string>} */ ({
  coffee: "coffee", jokes: "jokes", sport: "sport", shows: "shows", games: "games", reading: "reading", calm: "calm",
}));

/** @type {Map<string, Persona>} */
const cache = new Map();

/** @param {number} v */
function clamp(v) {
  return Math.max(0.05, Math.min(0.95, v));
}

/**
 * Whether two traits do not go together.
 * @param {string} a @param {string} b
 */
function clash(a, b) {
  return CLASHES.some(([x, y]) => (x === a && y === b) || (x === b && y === a));
}

/**
 * The persona of an agent: two or three traits that do not clash, its sociability (how much it wants company) and its skill (its luck at games), from its
 * id alone.
 * @param {string} id
 * @returns {Persona}
 */
export function personaFor(id) {
  const hit = cache.get(id);
  if (hit) return hit;
  const r = mulberry32(hash32(id));
  const n = r() < 0.55 ? 2 : 3;
  /** @type {Trait[]} */
  const traits = [];
  for (let guard = 0; traits.length < n && guard < 40; guard++) {
    const t = TRAITS[Math.floor(r() * TRAITS.length) % TRAITS.length];
    if (traits.includes(t) || traits.some((o) => clash(o, t))) continue;
    traits.push(t);
  }
  let sociability = 0.45 + r() * 0.3;
  if (traits.includes("shy")) sociability -= 0.3;
  if (traits.includes("jokes")) sociability += 0.12;
  let skill = 0.3 + r() * 0.4;
  if (traits.includes("games")) skill += 0.2;
  if (traits.includes("sport")) skill += 0.15;
  if (traits.includes("naps")) skill -= 0.1;
  const made = { traits, sociability: clamp(sociability), skill: clamp(skill) };
  if (cache.size > 500) cache.clear();
  cache.set(id, made);
  return made;
}

/** @param {Persona} p @param {Trait} t */
export function hasTrait(p, t) {
  return p.traits.includes(t);
}

/**
 * The weights of the solo outings for a persona: a copy of `base` in which only an outing that `base` holds is multiplied, so an outing the caller left out
 * stays out.
 * @param {Persona} persona
 * @param {Readonly<Record<string, number>>} [base]
 * @returns {Record<string, number>}
 */
export function soloWeights(persona, base = IDLE_WEIGHTS) {
  /** @type {Record<string, number>} */
  const out = { ...base };
  for (const t of persona.traits) {
    const row = SOLO_K[t];
    if (!row) continue;
    for (const k of Object.keys(row)) if (Object.prototype.hasOwnProperty.call(out, k)) out[k] *= row[k];
  }
  return out;
}

/**
 * How much a persona wants a gathering kind.
 * @param {GatherKind} kind @param {Persona} persona
 */
export function kindWeight(kind, persona) {
  let w = BASE[kind];
  for (const t of persona.traits) w *= TRAIT_K[t]?.[kind] ?? 1;
  return w;
}

/**
 * The weighted draw among the gathering kinds possible now (`avail[k]` true).
 * @param {() => number} rng @param {Persona} persona @param {Partial<Record<GatherKind, boolean>>} avail
 * @returns {GatherKind | null}
 */
export function pickKind(rng, persona, avail) {
  const kinds = /** @type {GatherKind[]} */ (/** @type {string[]} */ (Object.keys(BASE)).filter((k) => /** @type {Record<string, boolean | undefined>} */ (avail)[k]));
  let total = 0;
  for (const k of kinds) total += kindWeight(k, persona);
  if (total <= 0) return null;
  let r = rng() * total;
  for (const k of kinds) {
    r -= kindWeight(k, persona);
    if (r < 0) return k;
  }
  return kinds[kinds.length - 1] ?? null;
}

/**
 * How good a colleague is as a partner for a gathering kind: its taste for it, its sociability and a little chance.
 * @param {GatherKind} kind @param {Persona} persona @param {() => number} rng
 */
export function partnerScore(kind, persona, rng) {
  return kindWeight(kind, persona) / BASE[kind] + persona.sociability + rng() * 1.2;
}
