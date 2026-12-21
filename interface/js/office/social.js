// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/social/gathering.ts, client/src/world/social/social.ts and client/src/world/social/persona.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; only the kinds talk and pingpong; no bets, coins, wallets, floaters, events, emotes or late joining; personas keep sociability and skill only (no traits, bonds or catchphrases), so partnerScore is 1 + sociability + rng x 1.2 and the talk topic is a joke at 25%, else small talk (the source's trait, work and generic topics are not ported); the walk-over says its line with no coins; the gathering's rng is seeded by the host's id, the gathering's number and the second.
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

// The social life of idle figures: when two or more are idle they gather, for a table tennis match or a talk. This director picks the gathering and the
// partners, takes each one to its place (steps of the idle director's plan) and runs the script (lines, cheers, the score). The idle director calls update()
// on every frame. Pure: no DOM, no timer, no clock of its own.
import { hash32, mulberry32 } from "./art/core/rng.js";
import { POOLS, pick } from "./idle-lines.js";

/** @typedef {import("./stage.js").Actor} Actor */
/** @typedef {import("./idle-spots.js").IdleSpot} IdleSpot */
/** @typedef {import("./art/api.js").Dir} Dir */
/** @typedef {import("./art/api.js").Pose} Pose */
/** @typedef {import("./art/api.js").HeldItem} HeldItem */
/** @typedef {"talk" | "pingpong"} GatherKind */
/** @typedef {"player" | "watcher" | "talker"} Role */
/**
 * One member of a gathering: its spot, whether it arrived or left, the pose it keeps while the gathering lasts and a short action over it (a cheer, a laugh).
 * @typedef {{ id: string, role: Role, spot: string | null, arrived: boolean, left: boolean, pose: Pose, held: HeldItem, actPose: Pose | null, actHeld: HeldItem,
 *   actUntil: number }} Member
 */
/**
 * A gathering: its members, its phase (gather: walking to the places; run: the script; final: the farewell; ended: over), the spots it reserved (owner `g:<id>`),
 * the score and the lines it has still to say.
 * @typedef {{ id: number, kind: GatherKind, host: string, members: Member[], phase: "gather" | "run" | "final" | "ended", createdAt: number, startAt: number, until: number,
 *   nextAt: number, rng: () => number, score: [number, number], winner: string | null, loser: string | null, pool: string[], lastLine: string | null,
 *   lastSpeaker: string | null, pending: { id: string, at: number, text: string }[] }} Gathering
 */
/**
 * What the social director needs of the idle director: the spots, the actors, each actor's entry (its plan, its gathering and when its line ends), the draws,
 * and the three things it does to a figure: give it a plan, send it home, show it in a pose.
 * @typedef {{ spots: import("./spots.js").SpotRegistry, actors: () => Map<string, Actor>, entry: (id: string) => { plan: unknown, gathering: Gathering | null, sayUntil: number, nextAt: number } | undefined,
 *   rngAt: (key: string, now: number) => () => number, setPlan: (actor: Actor, steps: import("./idle.js").Step[], now: number) => void, dropPlan: (actor: Actor, now: number, home: boolean) => void,
 *   setAct: (actor: Actor, act: { pose: Pose, held: HeldItem, dir: Dir, seated: boolean } | null, depth: number | null) => void }} Host
 */

/** A gathering whose members have not all arrived by now gives up (or goes on with who is there). */
const GATHER_TIMEOUT_MS = 35000;
/** How long a line stays over a figure's head. */
export const SAY_MS = 2600;
/** Points that win a table tennis match. */
export const TARGET = 5;

/** The kinds: the fewest and the most members. */
const KINDS = Object.freeze({
  pingpong: { min: 2, max: 4, match: true },
  talk: { min: 2, max: 2, match: false },
});
/** The base weight of each kind when a figure picks one. */
const BASE = Object.freeze({ pingpong: 9, talk: 8 });

/** @param {() => number} rng @param {number} a @param {number} b */
function between(rng, a, b) {
  return a + rng() * (b - a);
}

/**
 * The probability that A wins a point against B, by their skill (0.15 to 0.85).
 * @param {number} skillA @param {number} skillB
 */
export function winChance(skillA, skillB) {
  return Math.max(0.15, Math.min(0.85, 0.5 + (skillA - skillB) * 0.6));
}

/**
 * @typedef {{ sociability: number, skill: number }} Persona
 */
/** @type {Map<string, Persona>} */
const personas = new Map();

/** @param {number} v */
function clamp(v) {
  return Math.max(0.05, Math.min(0.95, v));
}

/**
 * The persona of an agent: its sociability (how much it wants company) and its skill (its luck at games), from its id alone, so the same agent is the same
 * person in every browser.
 * @param {string} id
 * @returns {Persona}
 */
export function personaFor(id) {
  const hit = personas.get(id);
  if (hit) return hit;
  const r = mulberry32(hash32(id));
  const made = { sociability: clamp(0.45 + r() * 0.3), skill: clamp(0.3 + r() * 0.4) };
  if (personas.size > 500) personas.clear();
  personas.set(id, made);
  return made;
}

/**
 * The kind a figure picks among the possible ones (`avail[k]` true): by the base weights.
 * @param {() => number} rng @param {Partial<Record<GatherKind, boolean>>} avail
 * @returns {GatherKind | null}
 */
export function pickKind(rng, avail) {
  const kinds = /** @type {GatherKind[]} */ (/** @type {string[]} */ (Object.keys(BASE)).filter((k) => /** @type {Record<string, boolean | undefined>} */ (avail)[k]));
  let total = 0;
  for (const k of kinds) total += BASE[k];
  if (total <= 0) return null;
  let r = rng() * total;
  for (const k of kinds) {
    r -= BASE[k];
    if (r < 0) return k;
  }
  return kinds[kinds.length - 1] ?? null;
}

/**
 * How good a colleague is as a partner: a base, its sociability and a little chance.
 * @param {Persona} persona @param {() => number} rng
 */
export function partnerScore(persona, rng) {
  return 1 + persona.sociability + rng() * 1.2;
}

/** @param {Gathering} g */
export const ownerTag = (g) => `g:${g.id}`;
/** @param {Gathering} g */
const active = (g) => g.members.filter((m) => !m.left);
/** @param {Gathering} g */
const players = (g) => g.members.filter((m) => m.role === "player" && !m.left);

/**
 * @param {Host} host
 */
export function createSocial(host) {
  /** @type {Set<Gathering>} */
  const gatherings = new Set();
  let seq = 1;

  /** @param {string} id @returns {Actor | undefined} */
  const actorOf = (id) => host.actors().get(id);
  /** @param {Member} m */
  const charOf = (m) => actorOf(m.id);
  /** @param {Actor} actor */
  const shownName = (actor) => {
    const name = actor.cast && /** @type {{ name?: unknown }} */ (actor.cast).name;
    return typeof name === "string" && name ? name : undefined;
  };

  /**
   * An actor that may join a gathering now: idle, not on a trip, with no plan, at rest on its home.
   * @param {Actor} actor
   */
  function canJoin(actor) {
    const e = host.entry(actor.id);
    if (!e || !actor.wander || actor.onTrip || e.plan || e.gathering) return false;
    return actor.walk === null && actor.at.x === actor.castAt.x && actor.at.y === actor.castAt.y;
  }

  /** @param {Actor} actor @returns {Actor[]} */
  function candidates(actor) {
    /** @type {Actor[]} */
    const out = [];
    for (const c of host.actors().values()) if (c !== actor && canJoin(c)) out.push(c);
    return out;
  }

  /** Is anyone free for a gathering with `actor`? @param {Actor} actor */
  function hasCompany(actor) {
    for (const c of host.actors().values()) if (c !== actor && canJoin(c)) return true;
    return false;
  }

  /** @param {Actor} actor @param {string} spotId */
  const free = (actor, spotId) => host.spots.isFree(spotId, actor.id);

  /**
   * The places for `n` members of a gathering (null: no free place now): the seats in the order of the members, and every spot the gathering reserves.
   * @param {GatherKind} kind @param {number} n @param {Actor} actor @param {() => number} [rng] the draw among the free pairs of a talk (the first free one without)
   * @returns {{ seats: IdleSpot[], pool: IdleSpot[] } | null}
   */
  function plan(kind, n, actor, rng) {
    const spots = host.spots;
    if (kind === "pingpong") {
      const g = spots.findFreeGroup("pingpong", { filter: (grp) => grp.every((s) => free(actor, s.id)) });
      if (!g) return null;
      const watch = spots.ofKind("watch").filter((s) => free(actor, s.id));
      if (n > 2 + watch.length) return null;
      return { seats: [...g, ...watch].slice(0, n), pool: [...g, ...watch] };
    }
    const g = spots.findFreeGroup("talk", { ...(rng ? { rng } : {}), filter: (grp) => grp.every((s) => free(actor, s.id)) });
    if (!g) return null;
    return { seats: [...g], pool: [...g] };
  }

  /**
   * `actor` wants company: start a gathering with free colleagues, if there is a place for one.
   * @param {Actor} actor @param {number} now
   * @returns {boolean} true when a gathering started
   */
  function tryInitiate(actor, now) {
    if (!canJoin(actor)) return false;
    const cands = candidates(actor);
    /** @type {Partial<Record<GatherKind, boolean>>} */
    const avail = {};
    for (const k of /** @type {GatherKind[]} */ (["pingpong", "talk"])) {
      if (cands.length < KINDS[k].min - 1) continue;
      avail[k] = Boolean(plan(k, KINDS[k].min, actor));
    }
    const kind = pickKind(host.rngAt(actor.id, now), avail);
    return kind ? start(kind, actor, cands, now, false) : false;
  }

  /**
   * Force a gathering (for a test and a trial by hand): the figures of `ids` get up, go to their homes at once, and the first hosts a gathering with the others.
   * @param {GatherKind} kind @param {string[]} ids @param {number} now
   * @returns {boolean}
   */
  function force(kind, ids, now) {
    const pool = ids.map((id) => actorOf(id)).filter((a) => a !== undefined);
    for (const a of /** @type {Actor[]} */ (pool)) {
      const e = host.entry(a.id);
      if (!a.wander || a.onTrip || !e) continue;
      if (e.plan || e.gathering) host.dropPlan(a, now, false);
      // the home at once: the debug route puts the figure on its place
      a.at = { ...a.castAt };
      a.target = { ...a.castAt };
      a.walk = null;
      host.setAct(a, null, null);
      a.carry = "none";
    }
    const ready = /** @type {Actor[]} */ (pool).filter((a) => canJoin(a));
    if (ready.length < 2) return false;
    const [host0, ...rest] = ready;
    return start(kind, host0, rest, now, true);
  }

  /**
   * @param {GatherKind} kind @param {Actor} hostActor @param {Actor[]} cands @param {number} now @param {boolean} forced
   * @returns {boolean}
   */
  function start(kind, hostActor, cands, now, forced) {
    const info = KINDS[kind];
    const rng = host.rngAt(hostActor.id, now);
    let want = info.min - 1;
    // a watcher from the start, sometimes
    if (!forced && kind === "pingpong" && rng() < 0.3) want += 1;
    want = Math.max(0, Math.min(want, cands.length, info.max - 1));
    const ranked = cands.map((c) => ({ c, s: partnerScore(personaFor(c.id), rng) })).sort((a, b) => b.s - a.s);
    const chosen = ranked.slice(0, want).map((x) => x.c);
    if (chosen.length + 1 < info.min) return false;
    const places = plan(kind, chosen.length + 1, hostActor, rng);
    if (!places) return false;
    const id = seq++;
    /** @type {Gathering} */
    const g = {
      id, kind, host: hostActor.id, members: [], phase: "gather", createdAt: now, startAt: 0, until: 0, nextAt: 0,
      rng: mulberry32(hash32(`g:${hostActor.id}:${id}|${Math.floor(now / 1000)}`)), score: [0, 0], winner: null, loser: null, pool: [], lastLine: null, lastSpeaker: null, pending: [],
    };
    const tag = ownerTag(g);
    for (const s of places.pool) if (host.spots.reserve(s.id, tag)) g.pool.push(s.id);
    const everyone = [hostActor, ...chosen];
    everyone.forEach((c, i) => {
      /** @type {Role} */
      const role = info.match ? (i < 2 ? "player" : "watcher") : "talker";
      g.members.push(member(c, role, places.seats[i] ?? null));
    });
    gatherings.add(g);
    for (const m of g.members) dispatch(g, m, /** @type {Actor} */ (charOf(m)), now);
    invite(g, hostActor, chosen, now);
    return true;
  }

  /** @param {Actor} c @param {Role} role @param {IdleSpot | null} spot @returns {Member} */
  function member(c, role, spot) {
    return { id: c.id, role, spot: spot ? spot.id : null, arrived: false, left: false, pose: "stand", held: "none", actPose: null, actHeld: "none", actUntil: 0 };
  }

  /**
   * The invitation (who called) and each guest's acceptance, a little later.
   * @param {Gathering} g @param {Actor} hostActor @param {Actor[]} guests @param {number} now
   */
  function invite(g, hostActor, guests, now) {
    const rng = g.rng;
    const first = guests[0];
    const vars = { name: first ? shownName(first) : undefined };
    say(hostActor, pick(g.kind === "pingpong" ? POOLS.invitePingpong : POOLS.inviteTalk, rng, vars), now);
    guests.forEach((c, i) => g.pending.push({ id: c.id, at: now + 900 + i * 650, text: pick(POOLS.accept, rng) }));
  }

  /**
   * Put a member on its way to its place; the plan then holds the gathering's step and the way home.
   * @param {Gathering} g @param {Member} m @param {Actor} actor @param {number} now
   */
  function dispatch(g, m, actor, now) {
    const e = host.entry(actor.id);
    if (e) e.gathering = g;
    const spot = m.spot ? host.spots.get(m.spot) : undefined;
    /** @type {import("./idle.js").Step[]} */
    const steps = [];
    if (spot) steps.push({ t: "go", spot, carry: "none" });
    steps.push({ t: "gather", g, spot: spot || null });
    steps.push({ t: "go", spot: "home", carry: "none" });
    host.setPlan(actor, steps, now);
  }

  /**
   * The pose of a member while its gathering lasts. Returns true when it is to leave (the gathering is over).
   * @param {Actor} actor @param {Gathering} g @param {IdleSpot | null} spot @param {number} now
   */
  function stepGather(actor, g, spot, now) {
    const m = g.members.find((x) => x.id === actor.id);
    if (!m || m.left || g.phase === "ended") return true;
    m.arrived = true;
    /** @type {Pose} */
    let pose;
    /** @type {HeldItem} */
    let held;
    if (m.actPose && now < m.actUntil) [pose, held] = [m.actPose, m.actHeld];
    else if (g.phase === "gather") [pose, held] = ["stand", "none"];
    else [pose, held] = [m.pose, m.held];
    host.setAct(actor, { pose, held, dir: spot ? spot.dir : "down", seated: spot ? spot.seated : false }, spot ? spot.depth : null);
    return false;
  }

  /**
   * The plan of `actor` was dropped (work called, a trip took it): it leaves its gathering.
   * @param {Actor} actor @param {number} now
   */
  function leave(actor, now) {
    const e = host.entry(actor.id);
    const g = e ? e.gathering : null;
    if (e) e.gathering = null;
    if (!g || g.phase === "ended") return;
    const m = g.members.find((x) => x.id === actor.id);
    if (!m || m.left) return;
    m.left = true;
    g.pending = g.pending.filter((p) => p.id !== actor.id);
    const rest = active(g);
    if (!rest.length) return end(g, now);
    if (g.phase === "gather") {
      // still on the way to its place: with no quorum, the gathering is undone
      const need = KINDS[g.kind].match ? 2 : KINDS[g.kind].min;
      const left = KINDS[g.kind].match ? players(g).length : rest.length;
      if (left < need) end(g, now);
      return;
    }
    if (g.phase !== "run") return;
    if (KINDS[g.kind].match && m.role === "player") {
      const other = players(g)[0];
      const oc = other ? charOf(other) : undefined;
      if (oc && other) {
        say(oc, pick(POOLS.walkover, g.rng), now);
        act(other, "cheer", "none", 1600, now);
      }
      g.phase = "final";
      g.until = now + 1800;
      return;
    }
    if (rest.length < Math.max(1, KINDS[g.kind].min) || rest.length < 2) {
      g.phase = "final";
      g.until = now + 1200;
    }
  }

  /**
   * Leaving for a task or a trip: tell the others.
   * @param {Actor} actor @param {number} now
   */
  function calledAway(actor, now) {
    const e = host.entry(actor.id);
    if (!e || !e.gathering || e.gathering.phase === "ended") return;
    say(actor, pick(POOLS.called, host.rngAt(actor.id, now)), now);
  }

  /** @param {Gathering} g @param {number} now */
  function end(g, now) {
    if (g.phase === "ended") return;
    g.phase = "ended";
    const tag = ownerTag(g);
    for (const id of g.pool) host.spots.release(id, tag);
    g.pool.length = 0;
    // whoever was still on the way goes straight home
    for (const m of g.members) {
      if (m.left || m.arrived) continue;
      const c = charOf(m);
      const e = c ? host.entry(c.id) : undefined;
      if (c && e && e.gathering === g) {
        e.gathering = null;
        host.dropPlan(c, now, true);
      }
    }
  }

  /** End everything (the tab came back from the background). @param {number} now */
  function reset(now) {
    for (const g of gatherings) end(g, now);
    gatherings.clear();
    for (const a of host.actors().values()) {
      const e = host.entry(a.id);
      if (e) e.gathering = null;
    }
  }

  /** Per frame: the lines due, the phase of each gathering and its next beat. @param {number} now */
  function update(now) {
    for (const g of [...gatherings]) {
      if (g.phase === "ended") {
        gatherings.delete(g);
        continue;
      }
      if (g.pending.length) flushPending(g, now);
      if (g.phase === "gather") {
        checkStart(g, now);
        continue;
      }
      if (g.phase === "final") {
        if (now >= g.until) end(g, now);
        continue;
      }
      if (now >= g.nextAt) beat(g, now);
    }
  }

  /** @param {Gathering} g @param {number} now */
  function flushPending(g, now) {
    let n = 0;
    for (const p of g.pending) {
      if (now < p.at) {
        g.pending[n++] = p;
        continue;
      }
      const c = actorOf(p.id);
      if (c) say(c, p.text, now);
    }
    g.pending.length = n;
  }

  /** @param {Gathering} g @param {number} now */
  function checkStart(g, now) {
    const need = g.members.filter((m) => !m.left && m.role !== "watcher");
    const ready = need.filter((m) => m.arrived);
    if (ready.length === need.length && ready.length >= KINDS[g.kind].min) return begin(g, now);
    if (now - g.createdAt < GATHER_TIMEOUT_MS) return;
    end(g, now);
  }

  /** @param {Gathering} g @param {number} now */
  function begin(g, now) {
    g.phase = "run";
    g.startAt = now;
    g.nextAt = now + 900;
    const rng = g.rng;
    for (const m of active(g)) basePose(g, m);
    if (g.kind === "talk") {
      g.until = now + between(rng, 10000, 18000);
      g.nextAt = now + 400;
    } else g.nextAt = now + between(rng, 1800, 3000);
  }

  /** The pose of each member while the gathering runs. @param {Gathering} g @param {Member} m */
  function basePose(g, m) {
    if (g.kind === "pingpong" && m.role === "player") [m.pose, m.held] = ["play", "paddle"];
    else [m.pose, m.held] = ["stand", "none"];
  }

  /** @param {Gathering} g @param {number} now */
  function beat(g, now) {
    if (g.kind === "pingpong") beatPingPong(g, now);
    else beatChat(g, now);
  }

  /** @param {Gathering} g @param {number} now */
  function beatPingPong(g, now) {
    const rng = g.rng;
    const ps = players(g);
    if (ps.length < 2) {
      g.phase = "final";
      g.until = now + 1000;
      return;
    }
    g.nextAt = now + between(rng, 2200, 3800);
    const [a, b] = ps;
    const pa = charOf(a);
    const pb = charOf(b);
    const aWins = rng() < winChance(pa ? personaFor(pa.id).skill : 0.5, pb ? personaFor(pb.id).skill : 0.5);
    const i = aWins ? 0 : 1;
    g.score[i]++;
    const scorer = aWins ? a : b;
    const other = aWins ? b : a;
    if (g.score[i] >= TARGET) return finishMatch(g, scorer, other, now);
    const c = charOf(scorer);
    if (c && rng() < 0.6) {
      const mine = g.score[i];
      const theirs = g.score[1 - i];
      say(c, rng() < 0.5 ? `${mine} × ${theirs}` : pick(POOLS.point, rng, {}, g.lastLine), now);
    }
    for (const w of active(g).filter((m) => m.role === "watcher")) {
      if (rng() < 0.4) {
        act(w, "cheer", "none", 1200, now);
        const wc = charOf(w);
        if (wc && c && rng() < 0.4) say(wc, pick(POOLS.cheer, rng, { name: shownName(c) }), now);
      }
    }
  }

  /** The end of a match: the winner cheers, the loser sulks, the others react. @param {Gathering} g @param {Member} w @param {Member} l @param {number} now */
  function finishMatch(g, w, l, now) {
    const rng = g.rng;
    const cw = charOf(w);
    const cl = charOf(l);
    g.winner = w.id;
    g.loser = l.id;
    act(w, "cheer", "paddle", 3000, now);
    act(l, "sulk", "none", 3000, now);
    const [sa, sb] = g.score;
    if (cw) say(cw, pick(POOLS.final, rng, { a: Math.max(sa, sb), b: Math.min(sa, sb) }), now);
    if (cl) g.pending.push({ id: cl.id, at: now + 1000, text: pick(POOLS.lose, rng) });
    for (const m of active(g)) if (m.role === "watcher") act(m, rng() < 0.5 ? "cheer" : "laugh", "none", 1800, now);
    g.phase = "final";
    g.until = now + 3400;
  }

  /**
   * What the speaker says: a joke at 25%, else small talk (never a line twice in a row).
   * @param {Gathering} g
   * @returns {{ line: string, joke: boolean }}
   */
  function topicLine(g) {
    const joke = g.rng() < 0.25;
    return { line: pick(joke ? POOLS.jokes : POOLS.smalltalk, g.rng, {}, g.lastLine), joke };
  }

  /** @param {Gathering} g @param {number} now */
  function beatChat(g, now) {
    const rng = g.rng;
    const ms = active(g);
    if (ms.length < 2 || now >= g.until) {
      g.phase = "final";
      g.until = now + 900;
      return;
    }
    g.nextAt = now + between(rng, 2400, 4200);
    // who speaks: not the last one; the more sociable speaks more
    const pool = ms.filter((m) => m.id !== g.lastSpeaker);
    let speaker = pool[0];
    let best = -1;
    for (const m of pool) {
      const s = personaFor(m.id).sociability + rng();
      if (s > best) {
        best = s;
        speaker = m;
      }
    }
    const c = charOf(speaker);
    if (!c) return;
    const { line, joke } = topicLine(g);
    g.lastSpeaker = speaker.id;
    act(speaker, "talk", "none", 1700, now);
    say(c, line, now);
    const listeners = ms.filter((m) => m !== speaker);
    const lm = listeners[Math.min(listeners.length - 1, Math.floor(rng() * listeners.length))];
    if (joke) {
      for (const m of listeners) act(m, "laugh", "none", 1600, now);
      if (lm) g.pending.push({ id: lm.id, at: now + 800, text: pick(POOLS.laugh, rng) });
    } else if (rng() < 0.45 && lm) {
      g.pending.push({ id: lm.id, at: now + 1100, text: pick(POOLS.react, rng) });
    }
  }

  /**
   * Show a line over a figure for a while; the idle director clears it.
   * @param {Actor} actor @param {string} text @param {number} now
   */
  function say(actor, text, now) {
    actor.say = text;
    const e = host.entry(actor.id);
    if (e) {
      e.sayUntil = now + SAY_MS;
      if (e.gathering) e.gathering.lastLine = text;
    }
  }

  /** A short action over a member's base pose. @param {Member} m @param {Pose} pose @param {HeldItem} held @param {number} ms @param {number} now */
  function act(m, pose, held, ms, now) {
    m.actPose = pose;
    m.actHeld = held;
    m.actUntil = now + ms;
  }

  /** @param {string} id @returns {Gathering | null} */
  function gatheringOf(id) {
    const e = host.entry(id);
    return e ? e.gathering : null;
  }

  return { gatherings, canJoin, hasCompany, tryInitiate, force, start, invite, dispatch, plan, leave, calledAway, end, reset, update, flushPending, checkStart, begin,
    basePose, beatPingPong, finishMatch, beatChat, topicLine, say, act, stepGather, gatheringOf, ownerTag };
}
