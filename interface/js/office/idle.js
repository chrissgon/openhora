// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/sim/behavior.ts, client/src/world/sim/sim.ts and client/src/world/sim/steps.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; only the idle part: modeFor, screenModeFor, chooseSeat, lights, rooms, elevator, stalls, the light switch, overflow, delegate, deliver, leave, visitor, the shell gag, liveliness (normal only), the long-idle nap and the initial lounging are not ported; the outings bathroom, arcade and mirror are not ported and decor is added; window, shelf and decor take the figure's own room (shelf also the Archive), not any free one; the act icons coffee, music and idea are emoji emotes and star is not ported; the whiteboard glance is dropped; the cafe seats are the lounge seats; a step list of go, act and do over figure points, not tiles; the solo pick uses the persona's trait weights (persona.js); the sofa nap is back with the zzz as an emoji emote; every random draw is seeded by the actor's id and the second; the home is the cast's point in the break room, not a desk.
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

// The idle life of the building's figures: an idle figure rests at its place in the break room, and after its rest does something with the room's objects
// (a coffee, water, a snack, a seat, its phone, a stretch, a book, the window, the date's decor) or invites an idle colleague to a table tennis match or a
// talk. The director holds each figure's plan (a list of steps: go to a spot, act a pose there, do a small thing), reserves the spots it uses, and drops the
// plan the frame a task or a trip takes the figure. It runs inside the stage's tick hook, with no timer of its own. Pure: no DOM, no clock of its own.
import { hash32, mulberry32 } from "./art/core/rng.js";
import { TILE } from "./building/constants.js";
import { SpotRegistry } from "./spots.js";
import { createSocial } from "./social.js";
import { SOLO_EMOTES } from "./idle-lines.js";
import { hasTrait, personaFor, soloWeights } from "./persona.js";

/** @typedef {import("./stage.js").Actor} Actor */
/** @typedef {import("./idle-spots.js").IdleSpot} IdleSpot */
/** @typedef {import("./art/api.js").Dir} Dir */
/** @typedef {import("./art/api.js").Pose} Pose */
/** @typedef {import("./art/api.js").HeldItem} HeldItem */
/** @typedef {"coffee" | "water" | "snack" | "lounge" | "phone" | "stretch" | "shelf" | "window" | "decor" | "pingpong" | "talk"} IdleActivity */
/**
 * One step of a plan: walk to a spot (or home), show a pose for a while, run a small thing, or take part in a gathering.
 * @typedef {{ t: "go", spot: IdleSpot | "home", carry: HeldItem }
 *   | { t: "act", pose: Pose, held: HeldItem, dir: Dir, seated: boolean, depth: number | null, ms: number, emote?: string, emoteMs?: number }
 *   | { t: "do", fn: (now: number) => void }
 *   | { t: "gather", g: import("./social.js").Gathering, spot: IdleSpot | null }} Step
 */

/** The weight of each idle activity in the draw (Habblaud's, for the activities this building has). */
export const IDLE_WEIGHTS = Object.freeze(/** @type {Record<IdleActivity, number>} */ ({
  coffee: 18, water: 12, snack: 5, lounge: 12, phone: 6, stretch: 8, shelf: 6, window: 7, decor: 7, pingpong: 9, talk: 13,
}));

/** The activities, in the order of the draw. @type {IdleActivity[]} */
const ACTIVITIES = ["coffee", "water", "snack", "lounge", "phone", "stretch", "shelf", "window", "decor", "pingpong", "talk"];
/** The seats of the break room. */
const LOUNGE_SEATS = ["sofa", "armchair", "beanbag"];
/** Nobody goes out for an outing in the first seconds after the page opens. */
export const INITIAL_OUTING_DELAY_MS = 5000;
/** A tick this long after the last one means the page was away: the idle life starts over. */
const GAP_MS = 5000;
/** The most steps one tick runs for one figure (a plan whose steps all finish at once never loops for ever). */
const STEP_GUARD = 12;

/**
 * A value between `a` and `b`.
 * @param {() => number} rng @param {number} a @param {number} b
 */
export function between(rng, a, b) {
  return a + rng() * (b - a);
}

/**
 * The weighted draw among the available activities (`avail[k] === false` leaves one out; a weight missing counts as 0).
 * @param {() => number} rng
 * @param {Partial<Record<IdleActivity, boolean>>} [avail]
 * @param {Partial<Record<IdleActivity, number>>} [weights]
 * @returns {IdleActivity | null}
 */
export function pickIdleActivity(rng, avail = {}, weights = IDLE_WEIGHTS) {
  let total = 0;
  for (const k of ACTIVITIES) if (avail[k] !== false) total += weights[k] ?? 0;
  if (total <= 0) return null;
  let r = rng() * total;
  for (const k of ACTIVITIES) {
    if (avail[k] === false) continue;
    r -= weights[k] ?? 0;
    if (r < 0) return k;
  }
  return null;
}

/**
 * How long an idle figure rests at its place before its next outing: 6 to 20 seconds.
 * @param {() => number} rng
 */
export function idleSitMs(rng) {
  return 6000 + rng() * 14000;
}

/**
 * Whether a figure runs to its desk when it is `pathTiles` away: to work, past 12 tiles (to wait for the person, past 2).
 * @param {number} pathTiles @param {"work" | "wait" | "shell"} mode
 */
export function shouldRun(pathTiles, mode) {
  if (mode === "wait") return pathTiles > 2;
  if (mode === "work") return pathTiles > 12;
  return pathTiles > 20;
}

/**
 * @typedef {object} Entry what the director keeps of one figure
 * @property {Step[] | null} plan
 * @property {number} i the step it is on
 * @property {boolean} started whether that step has begun
 * @property {number} endAt when an act step ends
 * @property {import("./social.js").Gathering | null} gathering
 * @property {number} nextAt when the figure picks its next outing
 * @property {number} sayUntil when its line ends
 * @property {number} sayAt when its line began (0: none yet)
 * @property {number} emoteUntil when its emote ends
 * @property {{ x: number, y: number } | null} lastPoint the last point a go step walked to
 * @property {boolean} wasWander whether it was idle at the last tick
 * @property {string | null} activity
 * @property {number} picks how many plans it was given
 */

/**
 * @param {{ spots: IdleSpot[], origin: { x: number, y: number }, weights?: Partial<Record<IdleActivity, number>>, hour?: () => number | null }} options
 *   `spots` are the world's idle spots (the figure's frame: `x`, `y` are figure points) and `origin` is the building's top left corner in the picture; `hour` is the hour of the
 *   viewer's own clock (0 to 23, or null), which only the greeting of a talk reads (the screen passes it in: this module keeps no clock)
 * @returns {{ tick: (actors: Map<string, Actor>, now: number, reduced: boolean) => boolean, setSpots: (spots: IdleSpot[], origin: { x: number, y: number }) => void,
 *   clear: (actors: Map<string, Actor>) => void, force: (kind: "pingpong" | "talk", ids: string[], now: number) => boolean, sayAt: (id: string) => number,
 *   state: (id: string) => { activity: string | null, picks: number, plan: boolean, step: string | null, nextAt: number, reserved: string[],
 *     gathering: { kind: string, phase: string, score: number[], members: string[] } | null } | null }}
 */
export function createIdle({ spots, origin, weights = IDLE_WEIGHTS, hour = () => null }) {
  const registry = new SpotRegistry();
  registry.setSpots(spots);
  let at = { x: origin.x, y: origin.y };
  /** @type {Map<string, Entry>} */
  const entries = new Map();
  /** @type {Map<string, { sec: number, n: number }>} */
  const counters = new Map();
  /** @type {Map<string, Actor>} */
  let actorsNow = new Map();
  let lastTick = /** @type {number | null} */ (null);
  let reducedDone = false;
  let dirty = false;
  let lastNow = 0;
  /** @type {Set<string>} */
  const lost = new Set();

  /**
   * One draw each call: the same key in the same second gives the same draws, whatever the order the figures are visited.
   * @param {string} key @param {number} now
   * @returns {() => number}
   */
  function rngAt(key, now) {
    const sec = Math.floor(now / 1000);
    let c = counters.get(key);
    if (!c || c.sec !== sec) {
      c = { sec, n: 0 };
      counters.set(key, c);
    }
    const counter = c;
    return () => mulberry32(hash32(`${key}|${sec}|${counter.n++}`))();
  }

  /** The tile a figure point's feet stand on: the figure's anchor is 12 px across and 31 down. @param {{ x: number, y: number }} p */
  const tileOf = (p) => ({ tx: Math.floor((p.x + 12 - at.x) / TILE), ty: Math.floor((p.y + 31 - at.y) / TILE) });

  /** @param {Actor} actor @param {number} now @returns {Entry} */
  function entryOf(actor, now) {
    let e = entries.get(actor.id);
    if (!e) {
      const rng = rngAt(actor.id, now);
      e = { plan: null, i: 0, started: false, endAt: 0, gathering: null, nextAt: now + INITIAL_OUTING_DELAY_MS + idleSitMs(rng) * rng(), sayUntil: 0, sayAt: 0, emoteUntil: 0, lastPoint: null,
        wasWander: Boolean(actor.wander), activity: null, picks: 0 };
      entries.set(actor.id, e);
    }
    return e;
  }

  /**
   * Show a pose at rest (null: none) and the sort line of the spot it is at. A new object only when something changed, so the stage compares by reference.
   * @param {Actor} actor @param {{ pose: Pose, held: HeldItem, dir: Dir, seated: boolean } | null} act @param {number | null} depth
   */
  function setAct(actor, act, depth) {
    const cur = actor.act;
    if (act === null) actor.act = null;
    else if (!cur || cur.pose !== act.pose || cur.held !== act.held || cur.dir !== act.dir || cur.seated !== act.seated) actor.act = { ...act };
    if (actor.spotDepth !== depth) {
      actor.spotDepth = depth;
      dirty = true;
    }
  }

  /** @param {Actor} actor @param {Step[]} steps @param {number} _now */
  function setPlan(actor, steps, _now) {
    const e = entryOf(actor, _now);
    e.plan = steps;
    e.i = 0;
    e.started = false;
    e.lastPoint = null;
    e.picks += 1;
  }

  /**
   * Show an emoji emote over a figure for a while; the tick clears it.
   * @param {Actor} actor @param {string} emoji @param {number} ms @param {number} now
   */
  function setEmote(actor, emoji, ms, now) {
    actor.emote = emoji;
    entryOf(actor, now).emoteUntil = now + ms;
  }

  /** The figure rests again: its pose, its hands and its sort line are the cast's. @param {Actor} actor */
  function rest(actor) {
    setAct(actor, null, null);
    actor.carry = "none";
  }

  /**
   * Drop the plan of a figure: it leaves its gathering, gives its spots back and shows no pose. With `home` it walks home; without, its target is left to
   * whoever sent it away (the cast of a task, a trip).
   * @param {Actor} actor @param {number} now @param {boolean} home
   */
  function dropPlan(actor, now, home) {
    const e = entries.get(actor.id);
    if (!e) return;
    if (e.gathering) social.leave(actor, now);
    registry.releaseAll(actor.id);
    e.plan = null;
    e.i = 0;
    e.started = false;
    e.lastPoint = null;
    rest(actor);
    actor.emote = null;
    if (home) {
      e.plan = [{ t: "go", spot: "home", carry: "none" }];
    } else e.nextAt = now + idleSitMs(rngAt(actor.id, now));
  }

  /** @type {ReturnType<typeof createSocial>} */
  const social = createSocial({ spots: registry, actors: () => actorsNow, entry: (id) => entries.get(id), rngAt, setPlan, dropPlan, setAct, setEmote, hour });

  /** @param {Actor} actor @param {Entry} e @param {number} now */
  function finishPlan(actor, e, now) {
    rest(actor);
    registry.releaseAll(actor.id);
    e.plan = null;
    e.i = 0;
    e.started = false;
    e.lastPoint = null;
    e.gathering = null;
    e.nextAt = now + idleSitMs(rngAt(actor.id, now));
  }

  /**
   * Run the plan of a figure for this frame: the steps that finish at once go by, the first that does not holds.
   * @param {Actor} actor @param {Entry} e @param {number} now
   * @returns {boolean} true when it moved the figure's target
   */
  function runPlan(actor, e, now) {
    let changed = false;
    /** @param {{ x: number, y: number }} p */
    const aim = (p) => {
      if (actor.target.x !== p.x || actor.target.y !== p.y) {
        actor.target = { x: p.x, y: p.y };
        changed = true;
      }
    };
    for (let guard = 0; guard < STEP_GUARD && e.plan; guard++) {
      const step = e.plan[e.i];
      if (!step) {
        finishPlan(actor, e, now);
        break;
      }
      if (step.t === "do") {
        step.fn(now);
        e.i += 1;
        e.started = false;
        continue;
      }
      if (step.t === "go") {
        const point = step.spot === "home" ? actor.castAt : step.spot;
        if (!e.started) {
          e.started = true;
          setAct(actor, null, null);
          actor.carry = step.carry;
        }
        e.lastPoint = { x: point.x, y: point.y };
        aim(point);
        if (actor.walk === null && actor.at.x === point.x && actor.at.y === point.y) {
          e.i += 1;
          e.started = false;
          continue;
        }
        break;
      }
      if (step.t === "act") {
        if (!e.started) {
          e.started = true;
          e.endAt = now + step.ms;
          if (!e.lastPoint) e.lastPoint = { x: actor.at.x, y: actor.at.y };
          setAct(actor, { pose: step.pose, held: step.held, dir: step.dir, seated: step.seated }, step.depth);
          if (step.emote) setEmote(actor, step.emote, step.emoteMs ?? step.ms, now);
        }
        if (e.lastPoint) aim(e.lastPoint);
        if (now >= e.endAt) {
          e.i += 1;
          e.started = false;
          continue;
        }
        break;
      }
      // a gathering's step: its pose comes from the gathering, until it is over
      e.started = true;
      if (social.stepGather(actor, step.g, step.spot, now)) {
        e.i += 1;
        e.started = false;
        continue;
      }
      if (e.lastPoint) aim(e.lastPoint);
      break;
    }
    return changed;
  }

  /**
   * A free spot among several kinds, the nearest to `near` (with `rng`, one of the 3 nearest).
   * @param {string[]} kinds @param {string} by @param {{ tx: number, ty: number }} near @param {() => number} rng
   * @returns {IdleSpot | null}
   */
  function nearestOf(kinds, by, near, rng) {
    /** @type {{ s: IdleSpot, d: number }[]} */
    const cands = [];
    for (const k of kinds) for (const s of registry.ofKind(k)) if (registry.isFree(s.id, by)) cands.push({ s, d: Math.abs(s.tx - near.tx) + Math.abs(s.ty - near.ty) });
    if (!cands.length) return null;
    cands.sort((a, b) => a.d - b.d);
    return cands[Math.floor(rng() * Math.min(3, cands.length))].s;
  }

  /** A free spot among several kinds, any of them. @param {string[]} kinds @param {string} by @param {() => number} rng @returns {IdleSpot | null} */
  function randomFree(kinds, by, rng) {
    /** @type {IdleSpot[]} */
    const cands = [];
    for (const k of kinds) for (const s of registry.ofKind(k)) if (registry.isFree(s.id, by)) cands.push(s);
    return cands.length ? cands[Math.floor(rng() * cands.length)] : null;
  }

  /**
   * The plan of one outing, or null when a spot it needs was taken in between.
   * @param {IdleActivity} what @param {Actor} actor @param {() => number} rng
   * @returns {Step[] | null}
   */
  function recipe(what, actor, rng) {
    const id = actor.id;
    const near = tileOf(actor.at);
    const room = actor.room;
    /** @type {Step[]} */
    const steps = [];
    /** @type {HeldItem} */
    let carry = "none";
    /** @param {IdleSpot} s @param {HeldItem} [held] */
    const goTo = (s, held = "none") => steps.push({ t: "go", spot: s, carry: held });
    /** @param {IdleSpot} s @param {Pose} pose @param {number} ms @param {HeldItem} [held] @param {string} [emote] an emoji shown over the figure @param {number} [emoteMs] */
    const doAt = (s, pose, ms, held = "none", emote = "", emoteMs = ms) => steps.push({ t: "act", pose, held, dir: s.dir, seated: s.seated, depth: s.depth, ms, ...(emote ? { emote, emoteMs } : {}) });
    /** @param {IdleSpot} s */
    const release = (s) => steps.push({ t: "do", fn: () => registry.release(s.id, id) });
    /** @param {IdleSpot | null} s */
    const take = (s) => {
      if (!s || !registry.reserve(s.id, id)) return null;
      return s;
    };
    /** @param {string} kind @param {boolean} own */
    const ownRoom = (kind, own) => registry.findFree(kind, { by: id, rng, filter: (s) => (own ? s.areaId === room : s.areaId === room || (kind === "shelf" && s.areaId === "archive")) });
    switch (what) {
      case "coffee": {
        const s = take(registry.findFree("coffee", { near, by: id, rng }));
        if (!s) return null;
        goTo(s);
        doAt(s, "use", 1900, "none", SOLO_EMOTES.coffee);
        doAt(s, "drink", 2600, "coffee");
        release(s);
        carry = "coffee";
        if (rng() < 0.45) {
          const seat = take(nearestOf(LOUNGE_SEATS, id, { tx: s.tx, ty: s.ty }, rng));
          if (seat) {
            goTo(seat, "coffee");
            doAt(seat, "sit", between(rng, 6000, 15000), "coffee");
            release(seat);
          }
        }
        break;
      }
      case "water": {
        const s = take(registry.findFree("water", { near, by: id, rng }));
        if (!s) return null;
        goTo(s);
        doAt(s, "use", 1000);
        doAt(s, "drink", 2500, "water");
        release(s);
        carry = rng() < 0.4 ? "water" : "none";
        break;
      }
      case "snack": {
        const s = take(registry.findFree("fridge", { near, by: id, rng }));
        if (!s) return null;
        goTo(s);
        doAt(s, "use", 1600);
        doAt(s, "stand", 900);
        release(s);
        break;
      }
      case "lounge": {
        const s = take(randomFree(LOUNGE_SEATS, id, rng));
        if (!s) return null;
        goTo(s);
        if (rng() < (hasTrait(personaFor(id), "naps") ? 0.7 : 0.25)) {
          // a nap: a short sit, then asleep with the zzz over its head for the whole sleep
          doAt(s, "sit", between(rng, 3000, 6000));
          const sleepMs = between(rng, 8000, 16000);
          doAt(s, "sleep", sleepMs, "none", SOLO_EMOTES.nap, sleepMs);
        } else if (rng() < 0.3) doAt(s, "sit", between(rng, 9000, 22000), "none", SOLO_EMOTES.music, 3000);
        else doAt(s, "sit", between(rng, 9000, 22000));
        release(s);
        break;
      }
      case "phone": {
        const s = take(randomFree(LOUNGE_SEATS, id, rng));
        if (!s) return null;
        goTo(s);
        doAt(s, "read", between(rng, 8000, 18000), "phone");
        release(s);
        break;
      }
      case "stretch":
        steps.push({ t: "act", pose: "stretch", held: "none", dir: "down", seated: false, depth: null, ms: 2600 });
        break;
      case "shelf": {
        const s = take(ownRoom("shelf", false));
        if (!s) return null;
        goTo(s);
        doAt(s, "read", between(rng, 5000, 9000), "book");
        release(s);
        break;
      }
      case "window": {
        const s = take(ownRoom("window", true));
        if (!s) return null;
        goTo(s);
        if (rng() < 0.3) doAt(s, "stand", between(rng, 5000, 10000), "none", SOLO_EMOTES.idea, 3000);
        else doAt(s, "stand", between(rng, 5000, 10000));
        release(s);
        break;
      }
      case "decor": {
        const s = take(ownRoom("decor", true));
        if (!s) return null;
        goTo(s);
        steps.push({ t: "act", pose: "stand", held: "none", dir: "up", seated: false, depth: s.depth, ms: between(rng, 5000, 10000) });
        release(s);
        break;
      }
      default:
        return null;
    }
    steps.push({ t: "go", spot: "home", carry });
    return steps;
  }

  /**
   * An idle figure at rest whose rest is over picks: first the social try, else something to do alone.
   * @param {Actor} actor @param {Entry} e @param {number} now
   */
  function pick(actor, e, now) {
    const rng = rngAt(actor.id, now);
    const sociability = personaFor(actor.id).sociability;
    if (social.hasCompany(actor) && rng() < 0.45 + sociability * 0.4 && social.tryInitiate(actor, now)) return;
    const own = actor.room;
    /** @param {string} kind @param {boolean} [own2] */
    const some = (kind, own2 = false) => Boolean(registry.findFree(kind, { by: actor.id, filter: (s) => (own2 ? s.areaId === own : s.areaId === own || (kind === "shelf" && s.areaId === "archive")) }));
    /** @type {Partial<Record<IdleActivity, boolean>>} */
    const avail = {
      coffee: Boolean(registry.findFree("coffee", { by: actor.id })),
      water: Boolean(registry.findFree("water", { by: actor.id })),
      snack: Boolean(registry.findFree("fridge", { by: actor.id })),
      lounge: LOUNGE_SEATS.some((k) => Boolean(registry.findFree(k, { by: actor.id }))),
      phone: LOUNGE_SEATS.some((k) => Boolean(registry.findFree(k, { by: actor.id }))),
      stretch: true,
      shelf: some("shelf"),
      window: some("window", true),
      decor: some("decor", true),
      // the matches and the talks are gatherings: the social try above made them
      pingpong: false,
      talk: false,
    };
    const what = pickIdleActivity(rng, avail, /** @type {Partial<Record<IdleActivity, number>>} */ (soloWeights(personaFor(actor.id), weights)));
    const steps = what ? recipe(what, actor, rng) : null;
    if (!what || !steps) {
      registry.releaseAll(actor.id);
      e.nextAt = now + idleSitMs(rng);
      return;
    }
    e.activity = what;
    setPlan(actor, steps, now);
  }

  /**
   * Every figure back to its place: the gatherings end, the plans drop, the targets are the casts'.
   * @param {Map<string, Actor>} actors @param {number} now @param {boolean} quiet whether the lines are cleared too (reduced motion)
   * @returns {boolean} true when a target changed
   */
  function resetAll(actors, now, quiet) {
    social.reset(now);
    let changed = false;
    for (const [id, e] of entries) {
      const actor = actors.get(id);
      registry.releaseAll(id);
      e.plan = null;
      e.i = 0;
      e.started = false;
      e.lastPoint = null;
      e.gathering = null;
      if (!actor) continue;
      rest(actor);
      actor.emote = null;
      if (quiet) actor.say = null;
      e.nextAt = now + idleSitMs(rngAt(id, now));
      if (actor.wander && !actor.onTrip && (actor.target.x !== actor.castAt.x || actor.target.y !== actor.castAt.y)) {
        actor.target = { ...actor.castAt };
        changed = true;
      }
    }
    return changed;
  }

  /**
   * One frame of the idle life. Returns true when it changed an actor's target (the stage then runs its move loop).
   * @param {Map<string, Actor>} actors @param {number} now @param {boolean} reduced
   * @returns {boolean}
   */
  function tick(actors, now, reduced) {
    actorsNow = actors;
    lastNow = now;
    dirty = false;
    if (reduced) {
      lastTick = now;
      if (reducedDone) return false;
      reducedDone = true;
      return resetAll(actors, now, true) || dirty;
    }
    reducedDone = false;
    if (lastTick !== null && now - lastTick > GAP_MS) {
      lastTick = now;
      return resetAll(actors, now, false) || dirty;
    }
    lastTick = now;
    let changed = false;
    for (const id of [...entries.keys()]) {
      if (actors.has(id)) continue;
      const e = /** @type {Entry} */ (entries.get(id));
      if (e.gathering) social.leave(/** @type {Actor} */ ({ id }), now);
      registry.releaseAll(id);
      entries.delete(id);
      counters.delete(id);
    }
    for (const actor of actors.values()) {
      if (actor.kind !== "agent") continue;
      const e = entryOf(actor, now);
      if (actor.say && now >= e.sayUntil) actor.say = null;
      if (actor.emote && now >= e.emoteUntil) actor.emote = null;
      if (lost.delete(actor.id) && (e.plan || e.gathering)) dropPlan(actor, now, true);
      if (e.wasWander && !actor.wander) {
        // a task arrived: the figure drops what it does and goes to its desk, running when it is far (the cast already set its target)
        if (e.gathering) social.calledAway(actor, now);
        dropPlan(actor, now, false);
        const a = tileOf(actor.at);
        const b = tileOf(actor.target);
        actor.run = shouldRun(Math.abs(a.tx - b.tx) + Math.abs(a.ty - b.ty), "work");
        if (actor.run) changed = true;
      } else if (actor.onTrip && (e.plan || e.gathering)) {
        if (e.gathering) social.calledAway(actor, now);
        dropPlan(actor, now, false);
      }
      e.wasWander = Boolean(actor.wander);
    }
    social.update(now);
    for (const actor of actors.values()) {
      if (actor.kind !== "agent" || !actor.wander || actor.onTrip) continue;
      const e = /** @type {Entry} */ (entries.get(actor.id));
      if (!e.plan && actor.walk === null && actor.at.x === actor.castAt.x && actor.at.y === actor.castAt.y && !e.gathering && now >= e.nextAt) pick(actor, e, now);
      if (e.plan && runPlan(actor, e, now)) changed = true;
    }
    return changed || dirty;
  }

  /**
   * @param {IdleSpot[]} next @param {{ x: number, y: number }} nextOrigin
   */
  function setSpots(next, nextOrigin) {
    at = { x: nextOrigin.x, y: nextOrigin.y };
    for (const { owner } of registry.setSpots(next)) {
      if (owner.startsWith("g:")) {
        for (const g of social.gatherings) if (social.ownerTag(g) === owner) social.end(g, lastNow);
      } else lost.add(owner);
    }
  }

  /** Let go of every figure: its plan, its line, its spots. @param {Map<string, Actor>} actors */
  function clear(actors) {
    actorsNow = actors;
    resetAll(actors, lastNow, true);
    for (const actor of actors.values()) {
      actor.run = false;
      actor.emote = null;
    }
    entries.clear();
    counters.clear();
    lost.clear();
    registry.setSpots([]);
    lastTick = null;
    reducedDone = false;
  }

  /**
   * Force a table tennis match or a talk among the figures of `ids` (for a test and a trial by hand).
   * @param {"pingpong" | "talk"} kind @param {string[]} ids @param {number} now
   * @returns {boolean}
   */
  function force(kind, ids, now) {
    for (const id of ids) {
      const a = actorsNow.get(id);
      if (a && a.kind === "agent") entryOf(a, now);
    }
    return social.force(kind, ids, now);
  }

  /** @param {string} id */
  function state(id) {
    const e = entries.get(id);
    if (!e) return null;
    const g = e.gathering;
    const step = e.plan ? e.plan[e.i] : null;
    return {
      activity: g ? g.kind : e.activity, picks: e.picks, plan: e.plan !== null, step: step ? step.t : null, nextAt: e.nextAt,
      reserved: [...registry.reservedBy(id), ...(g ? g.pool.filter((p) => registry.ownerOf(p) === social.ownerTag(g)) : [])],
      gathering: g ? { kind: g.kind, phase: g.phase, score: [...g.score], members: g.members.filter((m) => !m.left).map((m) => m.id) } : null,
    };
  }

  /** When the figure's line began (0: none yet): the screen orders a talk's two bubbles by it. @param {string} id */
  const sayAt = (id) => entries.get(id)?.sayAt ?? 0;

  return { tick, setSpots, clear, force, sayAt, state };
}
