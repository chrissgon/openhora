// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/social/gathering.ts, client/src/world/social/social.ts and client/src/world/social/persona.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; only the kinds talk and pingpong; no bets, coins, wallets, floaters, events or late joining; personas come from persona.js (traits, no bonds or catchphrases); the talk speaks in threads of idle-lines.js (an opener, a reply of that opener, its answer), its topic from the speaker's traits at 65%, else a joke at 20% or chat; the emotes are emoji; a talk ends with a farewell pair and a member called away hears a goodbye; the other player reacts to a point at 25%; the walk-over says its line with no coins; the gathering's rng is seeded by the host's id, the gathering's number and the second.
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
import { EMOTES, INVITES, POOLS, THREADS, fill, greetingOf, pick, pickThread } from "./idle-lines.js";
import { TOPIC_OF, partnerScore, personaFor, pickKind } from "./persona.js";

/** @typedef {import("./stage.js").Actor} Actor */
/** @typedef {import("./idle-spots.js").IdleSpot} IdleSpot */
/** @typedef {import("./art/api.js").Dir} Dir */
/** @typedef {import("./art/api.js").Pose} Pose */
/** @typedef {import("./art/api.js").HeldItem} HeldItem */
/** @typedef {"talk" | "pingpong"} GatherKind */
/** @typedef {"player" | "watcher" | "talker"} Role */
/** @typedef {import("./idle-lines.js").Thread} Thread */
/** @typedef {import("./idle-lines.js").Invite} Invite */
/** One thing a member does at a time after the opener: say a line, show an emote, take a short pose. @typedef {{ who: "speaker" | "listener", guest?: number, at: number, text?: string, emote?: string, emoteMs?: number, pose?: Pose, poseMs?: number }} Cue */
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
 *   lastSpeaker: string | null, used: Set<string>, pending: { id: string, at: number, text?: string, emote?: string, emoteMs?: number, pose?: Pose, poseMs?: number }[] }} Gathering
 */
/**
 * What the social director needs of the idle director: the spots, the actors, each actor's entry (its plan, its gathering and when its line ends), the draws,
 * and the three things it does to a figure: give it a plan, send it home, show it in a pose.
 * @typedef {{ spots: import("./spots.js").SpotRegistry, actors: () => Map<string, Actor>,
 *   entry: (id: string) => { plan: unknown, gathering: Gathering | null, sayUntil: number, sayAt: number, emoteUntil: number, nextAt: number } | undefined,
 *   rngAt: (key: string, now: number) => () => number,
 *   setPlan: (actor: Actor, steps: import("./idle.js").Step[], now: number) => void,
 *   dropPlan: (actor: Actor, now: number, home: boolean) => void,
 *   setAct: (actor: Actor, act: { pose: Pose, held: HeldItem, dir: Dir, seated: boolean } | null, depth: number | null) => void,
 *   setEmote: (actor: Actor, emoji: string, ms: number, now: number) => void,
 *   hour: () => number | null }} Host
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
 * The topic a speaker talks about: one of its own traits' topics at 65% (the first draw), else a joke at 20%, else small talk.
 * @param {{ traits: readonly string[] }} persona @param {() => number} rng
 * @returns {import("./idle-lines.js").Topic}
 */
export function topicOf(persona, rng) {
  /** @type {string[]} */
  const topics = [];
  for (const t of persona.traits) if (Object.prototype.hasOwnProperty.call(TOPIC_OF, t)) topics.push(TOPIC_OF[t]);
  if (topics.length && rng() < 0.65) return /** @type {import("./idle-lines.js").Topic} */ (topics[Math.floor(rng() * topics.length)]);
  return rng() < 0.2 ? "jokes" : "chat";
}

/**
 * The script of one thread, in ms after its opener: the speaker's opener; a question is always answered by the listener; a joke gets a laugh (and a reply at
 * 80%); a statement a reply at 70%, else the listener's emote; and the speaker answers the reply (its `then`) always when the reply asks something, else at 50%.
 * @param {Thread} thread @param {() => number} rng
 * @returns {Cue[]}
 */
export function scriptThread(thread, rng) {
  /** @type {Cue[]} */
  const cues = [{ who: "speaker", at: 0, text: thread.opener, pose: "talk", poseMs: 1700 }];
  /** @type {{ reply: import("./idle-lines.js").Reply, at: number } | null} */
  let said = null;
  /** @param {number} at */
  const reply = (at) => {
    const r = thread.replies[Math.floor(rng() * thread.replies.length)];
    cues.push({ who: "listener", at, text: r.text, pose: "talk", poseMs: 1400 });
    said = { reply: r, at };
  };
  if (thread.kind === "question") reply(1200);
  else if (thread.kind === "joke") {
    cues.push({ who: "listener", at: 300, emote: EMOTES.laugh, emoteMs: 1300, pose: "laugh", poseMs: 1600 });
    if (rng() < 0.8) reply(1100);
  } else if (rng() < 0.7) reply(1200);
  else cues.push({ who: "listener", at: 300, ...(thread.emote ? { emote: thread.emote, emoteMs: 1300 } : {}) });
  const heard = /** @type {{ reply: import("./idle-lines.js").Reply, at: number } | null} */ (said);
  if (heard && heard.reply.then && (heard.reply.text.includes("?") || rng() < 0.5)) cues.push({ who: "speaker", at: heard.at + 1400, text: heard.reply.then, pose: "talk", poseMs: 1400 });
  return cues;
}

/**
 * The script of an invitation: the host's opener, then each guest's line 650 ms after the one before it (the players or talkers first, then the watchers: a
 * player or talker answers with a reply of the invitation, a watcher with a line of the watchers' pool), and the host's answer to the first guest's reply.
 * The opener keeps its `{name}`: the director fills it.
 * @param {Invite} invite @param {() => number} rng @param {number} guests the players or talkers besides the host @param {number} watchers
 * @returns {Cue[]}
 */
export function scriptInvite(invite, rng, guests, watchers) {
  /** @type {Cue[]} */
  const cues = [{ who: "speaker", at: 0, text: invite.opener }];
  /** @type {string | null} */
  let last = null;
  for (let i = 0; i < guests + watchers; i++) {
    const at = 900 + 650 * i;
    if (i >= guests) {
      cues.push({ who: "listener", guest: i, at, text: pick(POOLS.watch, rng, {}, last) });
      continue;
    }
    const pool = invite.replies.filter((r) => r.text !== last);
    const r = (pool.length ? pool : invite.replies)[Math.floor(rng() * (pool.length ? pool.length : invite.replies.length))];
    last = r.text;
    cues.push({ who: "listener", guest: i, at, text: r.text });
    if (i === 0 && r.then && (r.text.includes("?") || rng() < 0.5)) cues.push({ who: "speaker", at: at + 1400, text: r.then });
  }
  return cues;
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
  /** The ids of the last 8 threads said (a talk avoids them): the social director outlives a gathering. @type {string[]} */
  const recent = [];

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
    const kind = pickKind(host.rngAt(actor.id, now), personaFor(actor.id), avail);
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
    // a watcher from the start, sometimes; a forced match takes every figure it was given, in the order given (the second plays, the others watch)
    if (forced && kind === "pingpong") want = info.max - 1;
    else if (!forced && kind === "pingpong" && rng() < 0.3) want += 1;
    want = Math.max(0, Math.min(want, cands.length, info.max - 1));
    const ranked = cands.map((c) => ({ c, s: partnerScore(kind, personaFor(c.id), rng) })).sort((a, b) => b.s - a.s);
    const chosen = forced ? cands.slice(0, want) : ranked.slice(0, want).map((x) => x.c);
    if (chosen.length + 1 < info.min) return false;
    const places = plan(kind, chosen.length + 1, hostActor, rng);
    if (!places) return false;
    const id = seq++;
    /** @type {Gathering} */
    const g = {
      id, kind, host: hostActor.id, members: [], phase: "gather", createdAt: now, startAt: 0, until: 0, nextAt: 0,
      rng: mulberry32(hash32(`g:${hostActor.id}:${id}|${Math.floor(now / 1000)}`)), score: [0, 0], winner: null, loser: null, pool: [], lastLine: null, lastSpeaker: null, used: new Set(), pending: [],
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
   * An invitation of the list whose opener can be filled, drawn by `rng` (the first one with no field when none can be).
   * @param {readonly Invite[]} list @param {() => number} rng @param {{ name?: string }} vars
   * @returns {Invite}
   */
  function pickInvite(list, rng, vars) {
    const n = list.length;
    const start = Math.floor(rng() * n);
    for (let i = 0; i < n; i++) {
      const it = list[(start + i) % n];
      if (fill(it.opener, vars) !== null) return it;
    }
    return list.find((it) => !/\{\w+\}/.test(it.opener)) ?? list[0];
  }

  /**
   * The invitation (who called, with its replies): a talk may open with a greeting by the viewer's hour, a match by a challenge when the host is competitive;
   * the guests' replies and the host's answer come later.
   * @param {Gathering} g @param {Actor} hostActor @param {Actor[]} guests @param {number} now
   */
  function invite(g, hostActor, guests, now) {
    const rng = g.rng;
    const first = guests[0];
    const name = first ? shownName(first) : undefined;
    const vars = { name };
    /** @type {Invite} */
    let it;
    const hour = host.hour();
    const greet = g.kind === "talk" ? greetingOf(hour) : null;
    if (g.kind === "talk" && greet && name && rng() < 0.35) it = INVITES.greet[greet];
    else if (g.kind === "pingpong" && name && personaFor(hostActor.id).traits.includes("competitive") && rng() < 0.5) it = pickInvite(INVITES.challenge, rng, vars);
    else it = pickInvite(g.kind === "pingpong" ? INVITES.pingpong : INVITES.talk, rng, vars);
    const players = g.kind === "pingpong" ? Math.min(1, guests.length) : guests.length;
    const cues = scriptInvite(it, rng, players, guests.length - players);
    for (const cue of cues) {
      const who = cue.who === "speaker" ? hostActor : guests[cue.guest ?? 0];
      if (!who) continue;
      const text = cue.text === undefined ? undefined : fill(cue.text, vars);
      if (text === null) continue;
      queue(g, who.id, { ...cue, ...(text === undefined ? {} : { text }) }, now);
    }
  }

  /**
   * Do a cue now, or keep it for its time: a line, an emote and a short pose of a member.
   * @param {Gathering} g @param {string} id @param {Cue} cue @param {number} now
   */
  function queue(g, id, cue, now) {
    const item = { id, at: now + cue.at, ...(cue.text === undefined ? {} : { text: cue.text }), ...(cue.emote === undefined ? {} : { emote: cue.emote, emoteMs: cue.emoteMs ?? 1300 }),
      ...(cue.pose === undefined ? {} : { pose: cue.pose, poseMs: cue.poseMs ?? 1400 }) };
    if (cue.at <= 0) perform(g, item, now);
    else g.pending.push(item);
  }

  /** @param {Gathering} g @param {Gathering["pending"][number]} p @param {number} now */
  function perform(g, p, now) {
    const c = actorOf(p.id);
    const m = g.members.find((x) => x.id === p.id);
    if (!c || (m && m.left)) return;
    if (p.text !== undefined) say(c, p.text, now);
    if (p.emote !== undefined) host.setEmote(c, p.emote, p.emoteMs ?? 1300, now);
    if (p.pose !== undefined && m) act(m, p.pose, m.held, p.poseMs ?? 1400, now);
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
    // a talk drops every line still to come, in any phase (the farewell's reply too), and a player who leaves a match takes the opponent's queued lines with it: nobody answers someone who left
    if (g.kind === "talk" || (KINDS[g.kind].match && m.role === "player")) g.pending = [];
    else g.pending = g.pending.filter((p) => p.id !== actor.id);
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
      g.until = now + 1600;
      if (g.kind === "talk" && rest[0]) g.pending.push({ id: rest[0].id, at: now + 700, text: pick(POOLS.bye, g.rng, {}, g.lastLine) });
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
    recent.length = 0;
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
    const due = [];
    for (const p of g.pending) {
      if (now < p.at) g.pending[n++] = p;
      else due.push(p);
    }
    g.pending.length = n;
    for (const p of due) perform(g, p, now);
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
      g.until = now + between(rng, 14000, 24000);
      // the first thread waits for the invitation's replies and answer to be said and read
      let last = 0;
      for (const p of g.pending) last = Math.max(last, p.at);
      for (const m of g.members) last = Math.max(last, host.entry(m.id)?.sayAt ?? 0);
      g.nextAt = last > 0 ? Math.max(now + 400, last + 1400 + 16) : now + 400;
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
    let said = false;
    if (c && rng() < 0.6) {
      const mine = g.score[i];
      const theirs = g.score[1 - i];
      say(c, rng() < 0.5 ? `${mine} × ${theirs}` : pick(POOLS.point, rng, {}, g.lastLine), now);
      said = true;
    }
    // the other player reacts to a point it lost, a little later
    if (said && rng() < 0.25 && charOf(other)) g.pending.push({ id: other.id, at: now + 700, text: pick(POOLS.pointAgainst, rng, {}, g.lastLine) });
    for (const w of active(g).filter((m) => m.role === "watcher")) {
      if (rng() < 0.4) {
        act(w, "cheer", "none", 1200, now);
        const wc = charOf(w);
        if (wc && c && rng() < 0.4) say(wc, pick(POOLS.cheer, rng, { name: shownName(c) }), now);
        else if (wc && rng() < 0.6) host.setEmote(wc, rng() < 0.5 ? EMOTES.star : EMOTES.clap, 1300, now);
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
    if (cw) {
      say(cw, pick(POOLS.final, rng, { a: Math.max(sa, sb), b: Math.min(sa, sb) }), now);
      host.setEmote(cw, EMOTES.trophy, 3000, now);
    }
    if (cl) g.pending.push({ id: cl.id, at: now + 1000, text: pick(POOLS.lose, rng) });
    for (const m of active(g)) {
      if (m.role !== "watcher") continue;
      const cheers = rng() < 0.5;
      act(m, cheers ? "cheer" : "laugh", "none", 1800, now);
      const wc = charOf(m);
      if (wc) host.setEmote(wc, cheers ? EMOTES.clap : EMOTES.laugh, 1800, now);
    }
    g.phase = "final";
    g.until = now + 3400;
  }

  /**
   * The farewell of a talk: the member who did not speak last says a goodbye and the other answers it a moment later; the talk is over after 2,800 ms.
   * @param {Gathering} g @param {Member[]} ms @param {number} now
   */
  function farewell(g, ms, now) {
    const rng = g.rng;
    const first = ms.find((m) => m.id !== g.lastSpeaker) ?? ms[0];
    const second = ms.find((m) => m !== first);
    const it = INVITES.farewell[Math.floor(rng() * INVITES.farewell.length)];
    queue(g, first.id, { who: "speaker", at: 0, text: it.opener, pose: "talk", poseMs: 1400 }, now);
    if (second) queue(g, second.id, { who: "listener", at: 1200, text: it.replies[Math.floor(rng() * it.replies.length)].text, pose: "talk", poseMs: 1400 }, now);
    g.phase = "final";
    g.until = now + 2800;
  }

  /** @param {Gathering} g @param {number} now */
  function beatChat(g, now) {
    const rng = g.rng;
    const ms = active(g);
    if (ms.length < 2) {
      g.phase = "final";
      g.until = now + 900;
      return;
    }
    if (now >= g.until) return farewell(g, ms, now);
    // who speaks: not the last one; the more sociable speaks more
    const pool = ms.filter((m) => m.id !== g.lastSpeaker);
    let speaker = pool[0];
    let best = -1;
    for (const m of pool) {
      const sc = personaFor(m.id).sociability + rng();
      if (sc > best) {
        best = sc;
        speaker = m;
      }
    }
    const c = charOf(speaker);
    if (!c) {
      g.nextAt = now + between(rng, 1800, 3000);
      return;
    }
    const avoid = new Set([...g.used, ...recent]);
    const topic = topicOf(personaFor(speaker.id), rng);
    const thread = pickThread(THREADS.filter((t) => t.topic === topic), rng, avoid) ?? pickThread(THREADS.filter((t) => t.topic === "chat"), rng, avoid);
    if (!thread) return farewell(g, ms, now);
    g.lastSpeaker = speaker.id;
    g.used.add(thread.id);
    recent.push(thread.id);
    if (recent.length > 8) recent.shift();
    const listener = ms.find((m) => m !== speaker) ?? speaker;
    const cues = scriptThread(thread, rng);
    for (const cue of cues) queue(g, cue.who === "speaker" ? speaker.id : listener.id, cue, now);
    let end = 0;
    let spoken = false;
    for (const cue of cues) {
      end = Math.max(end, cue.at);
      if (cue.who === "listener" && cue.text) spoken = true;
    }
    g.nextAt = now + (spoken ? end + between(rng, 1800, 3000) : between(rng, 2400, 3600));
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
      e.sayAt = now;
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
    basePose, beatPingPong, finishMatch, beatChat, say, act, stepGather, gatheringOf, ownerTag };
}
