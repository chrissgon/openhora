// @ts-check
// The new page's read cache (the plan's section 3.1 and 3.4). It holds, for each read a mounted screen registered, the service's last answer and the
// error of the last read that failed, and it keeps them current: one coalesced reload at a time (`watch.js` `coalesce`), driven by the change signal
// of `GET /versions` (`watch.js` `createWatcher`), by the page's own writes and by the jobs it follows to their end (`api.pollJob`). It answers
// `can(project, op)` from the `permissions` of `GET /projects` (`permissions.js` `can`).
//
// It is generic: a mount registers a read by passing the client function and its arguments, `reads.use({project, read}, api.agents, project)`, and
// gets a handle on the cached answer, its own reload and its release. This module names no read of its own but the two the chrome needs: `projects`,
// and `pending` for every project listed as accepted (a project listed as not accepted answers 412 to every read, and its `/versions` entry is an
// error word until the terminal accepts it). So no mount and no page switch edits this file to add a read; only the switch of the read families
// (PS-G5) turns on the path below.
//
// Which reads a reload reads again. A reload for any reason but a moved signal (a write's reload, the 30 s safety reload, the return to a visible
// tab, a recovery) reads every registered read once. A reload for a moved signal ("change") reads again, once each:
//   - the cross-project reads (those with no project, `projects` among them), when any project's entry moved, appeared or left;
//   - v1 (today's `/versions`): every read of a project whose entry moved (its number, or its error word, decision 33's three transitions);
//   - with the read families (G-5, `FAMILIES` or the `families` option; runtime-reads decision 23, world-layout's read-family map): only the reads
//     of a moved project whose families moved, or that count by day when the project's `day` changed; a read missing from `READ_FAMILIES` on every
//     move of the project's number; an entry that goes to, from or between error words reloads every read of that project; an entry with no
//     `families` (an older service) falls back to v1 for that project.
// A read marked `never` (runtime-reads decision 38) is read when it is registered, on its own `reload()` and at the 30 s safety reload only, in
// both paths. A read registered and not read yet is read by the next reload, whatever its reason.
//
// What a read nobody holds leaves: its answer is parked (at most `PARKED` reads, the oldest let go first), never read by a reload, with the `/versions`
// entry it was read at. A registration of it again draws that answer at once, and reads again only when its project's entry moved since (a mount that
// opens, closes and opens the same thing again asks nothing; a read made and let go at once, `prefetch`, warms a click that comes next). Two more rules
// keep one read per resource: the registrations made before the page's first reload (`defer()`) are read by that reload, not alone before it; and a
// registration whose read a reload is making now waits for that read instead of asking again.
//
// What a failed read leaves: the last answer stays, beside the error ({status, word, message, next}). A refusal of the request itself (a 4xx: a 412
// not accepted, a 404 a route an older service lacks or a project it does not hold, a 400 an agent the configuration no longer holds, a 409) is an
// answer the screens draw, and the same request gets it again, so the reload still counts as done for it; a lost connection, a failure of the
// service (a 5xx), a 408 or a 429 makes it a failed reload: the watcher reads again after 10 s and nothing is rebased. A 401 is the client's own (it
// sends the page back to the token prompt). No DOM, no storage, no timer of its own: the
// watcher is given the page's timers (`watch(...)`), and a test drives everything through a stand-in `fetch` and a clock of its own.

import * as realApi from "../api.js";
import { READ_FAILED } from "../format.js";
import { can as permitted } from "../permissions.js";
import { coalesce, createWatcher } from "../watch.js";

/** The read-family path (G-5) is off until the service answers `families` in `GET /versions`; PS-G5 turns it on here. */
export const FAMILIES = false;

/** How many reads nobody holds keep their last answer (the oldest let go first). */
export const PARKED = 64;

/** The marker of a read that `/versions` never drives (runtime-reads decision 38). */
export const NEVER = "never";

/** The marker, in a read's list, of a read that counts by day: it reloads when the project's `day` changed. */
export const DAY = "day";

/**
 * The families whose move reloads each read, by the read's name (world-layout's read-family map and runtime-reads' "Read families"). A read missing
 * here reloads on every move of its project's number, so a missing entry costs reloads, never freshness.
 * @type {Readonly<Record<string, readonly string[] | "never">>}
 */
export const READ_FAMILIES = Object.freeze({
  layout: Object.freeze(["layout"]),
  agents: Object.freeze(["profiles", "tasks", "decisions", "costs", DAY]),
  "agent-states": Object.freeze(["activity", "tasks", "decisions", "profiles"]),
  timeline: Object.freeze(["activity", "tasks", DAY]),
  "doing-now": Object.freeze(["activity", "tasks", DAY]),
  "activity-summary": Object.freeze(["activity", "decisions", "tasks", DAY]),
  pending: Object.freeze(["decisions"]),
  "pending-item": Object.freeze(["decisions"]),
  runs: Object.freeze(["costs", "tasks", "decisions"]),
  costs: Object.freeze(["costs", "profiles", "tasks", DAY]),
  credentials: Object.freeze(["costs", "profiles", "tasks", DAY]),
  status: Object.freeze(["tasks", "decisions", "sources", "channels"]),
  "config-read": Object.freeze(["profiles", "tasks", "chains"]),
  setup: Object.freeze(["profiles", "tasks", "chains", "sources", "channels"]),
  "empty-places": Object.freeze(["profiles", "channels", "sources", "tasks", "decisions", "messages", "activity", "costs", "reminders", DAY]),
  conversation: Object.freeze(["messages"]),
  "agent-messages": Object.freeze(["messages", "decisions", DAY]),
  memories: Object.freeze(["memory", "messages"]),
  chain: Object.freeze(["chains", "messages", "costs", "tasks", "decisions", "profiles"]),
  "chain-holding": Object.freeze(["chains", "tasks", "profiles", "reminders"]),
  "autonomous-work": Object.freeze(["profiles", "costs"]),
  delegations: Object.freeze(["profiles", "decisions"]),
  sources: Object.freeze(["sources"]),
  reminders: Object.freeze(["reminders"]),
  "reminder-recipients": Object.freeze(["profiles", "reminders"]),
  feed: Object.freeze(["tasks", "decisions", "messages", "activity", DAY]),
  "feed-day": Object.freeze(["tasks", "decisions", "messages", "activity", DAY]),
  "task-history": Object.freeze(["tasks"]),
  "request-lines": Object.freeze(["tasks"]),
  "standing-list": Object.freeze(["decisions", DAY]),
  platforms: Object.freeze(["channels", "profiles"]),
  "imported-skills": Object.freeze(["profiles"]),
  "interpreter-status": Object.freeze(["profiles"]),
  "what-leaves": Object.freeze(["profiles"]),
  clock: Object.freeze([DAY]),
  live: NEVER,
  "feed-search": NEVER,
  devices: NEVER,
  "phone-access": NEVER,
});

/**
 * The error a read left: the service's status (0: no answer), its word, its sentence and the terminal command that gets past it (a 412's `next`).
 * @typedef {{ status: number, word: string, message: string, next: string | null }} ReadError
 */

/**
 * What a handle shows: the last answer (kept when a later read failed), the error of the last read or null, and whether any read answered yet.
 * @typedef {{ value: unknown, error: ReadError | null, loaded: boolean }} ReadState
 */

/**
 * The name of a registration: `read` is the read's name (the operation's, as `READ_FAMILIES` names it), `project` the project it reads, or null for a
 * read of the whole service.
 * @typedef {{ project?: string | null, read: string }} ReadKey
 */

/**
 * A mount's hold on one read. `value` and `state()` give the cached answer; `ready` resolves when the first read after the registration is done (true
 * when it answered or settled on a state the screens draw); `reload()` reads it again now, alone (its own trigger: a search, a section opening);
 * `release()` lets it go, and a read nobody holds is never read again. `fresh()` asks it anew even while one is on its way (also after `release()`), and
 * `since(mark())` says whether the answer held is of a read that started after that mark.
 * @typedef {{ readonly id: string, readonly project: string | null, readonly read: string, readonly value: unknown, state(): ReadState,
 *   ready: Promise<boolean>, reload(): Promise<boolean>,
 *   mark(): number, since(mark: number): boolean, fresh(): Promise<boolean>, release(): void }} ReadHandle
 */

/**
 * A job of a route that answers 202 (`api.js`): its id, and the project, operation and state the service gives it.
 * @typedef {{ job: string, project?: string, op?: string, state?: string, result?: unknown, error?: unknown }} Job
 */

/**
 * The client functions this module calls by name, and the two a reload of everything needs. The page passes nothing: the real client is the default.
 * @typedef {{
 *   versions: () => Promise<unknown>,
 *   projects: () => Promise<unknown>,
 *   pending: (project: string) => Promise<unknown>,
 *   pollJob: (id: string, every?: number, options?: { signal?: AbortSignal, onUpdate?: (job: Job) => void }) => Promise<Job>,
 * }} ReadsApi
 */

/** @typedef {(...args: any[]) => Promise<unknown>} ReadFunction */

/**
 * One registered read (internal).
 * @typedef {{ id: string, project: string | null, read: string, fn: ReadFunction, args: unknown[], users: number, pinned: boolean, value: unknown,
 *   error: ReadError | null, loaded: boolean, asked: number, applied: number, alone: Promise<boolean> | null,
 *   flight: { promise: Promise<"ok" | "settled" | "failed">, seq: number } | null, at: string | null, started: number }} Entry
 */

/** A project's `/versions` entry as this module compares it (internal). @typedef {{ version?: unknown, error?: unknown, families?: unknown, day?: unknown }} VersionEntry */

/** The timers and the visibility the watcher is given (the page's, or a test's clock). @typedef {{ hidden: () => boolean, setTimer: (fn: () => void, ms: number) => unknown,
 *   clearTimer: (id: unknown) => void, now: () => number, every?: number, safety?: number, retry?: number }} WatchOptions */

/** The watcher `watch.js` builds. @typedef {{ start(): Promise<void>, stop(): void, visibilityChanged(): void, reloaded(key?: string | null): void, missed(): void }} Watcher */

/** @param {unknown} value @returns {value is Record<string, unknown>} */
const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);

/**
 * The entries of a `GET /versions` answer, by project id.
 * @param {unknown} answer
 * @returns {Map<string, VersionEntry>}
 */
export function entriesOf(answer) {
  const found = isObject(answer) && isObject(answer.versions) ? answer.versions : {};
  /** @type {Map<string, VersionEntry>} */
  const out = new Map();
  for (const [id, entry] of Object.entries(found)) out.set(id, isObject(entry) ? entry : { error: "unknown" });
  return out;
}

/**
 * What a project's entry is, for a comparison: its error word, else its number, with its families and day when the family path reads them.
 * @param {VersionEntry | undefined} entry
 * @param {boolean} families
 */
function partOf(entry, families) {
  if (!entry) return null;
  if (entry.version === undefined || entry.version === null) return { error: typeof entry.error === "string" ? entry.error : "unknown" };
  if (!families) return { version: entry.version };
  return { version: entry.version, families: isObject(entry.families) ? entry.families : null, day: entry.day ?? null };
}

/**
 * The change signal: one string, equal while nothing a reload reads was written. v1 compares the numbers (or the error words); the family path
 * adds the families and the day, so that a day turning, which moves no number, is a change too.
 * @param {unknown} answer the answer of `GET /versions`
 * @param {boolean} [families]
 * @returns {string}
 */
export function signalKey(answer, families = false) {
  const entries = [...entriesOf(answer)].map(([id, entry]) => [id, partOf(entry, families)]);
  entries.sort((a, b) => (String(a[0]) < String(b[0]) ? -1 : 1));
  return JSON.stringify(entries);
}

/**
 * Whether a "change" reload reads `read` of a project again, from the project's entry at the last reload (`before`) and now (`after`). A project with
 * no entry before (new to the reload) reads everything.
 * @param {string} read
 * @param {VersionEntry | undefined} before
 * @param {VersionEntry | undefined} after
 * @param {boolean} families
 * @returns {boolean}
 */
export function readsAgain(read, before, after, families) {
  const marked = Object.prototype.hasOwnProperty.call(READ_FAMILIES, read) ? READ_FAMILIES[read] : undefined;
  if (marked === NEVER) return false;
  if (!before || !after) return true;
  const word = (/** @type {VersionEntry} */ entry) => entry.version === undefined || entry.version === null;
  if (word(before) || word(after)) return JSON.stringify(partOf(before, false)) !== JSON.stringify(partOf(after, false));
  const moved = JSON.stringify(before.version) !== JSON.stringify(after.version);
  if (!families || !isObject(before.families) || !isObject(after.families)) return moved;
  if (marked === undefined) return moved;
  const was = before.families;
  const now = after.families;
  return marked.some((name) => (name === DAY ? before.day !== after.day : JSON.stringify(was[name]) !== JSON.stringify(now[name])));
}

/**
 * A read's error as the page keeps it.
 * @param {unknown} e
 * @returns {ReadError}
 */
function errorOf(e) {
  const found = isObject(e) ? e : {};
  if (found.name === "ApiError" && typeof found.status === "number") {
    return { status: found.status, word: String(found.word || "internal"), message: String(found.message || found.word || ""), next: typeof found.next === "string" ? found.next : null };
  }
  return { status: 0, word: "internal", message: typeof found.message === "string" ? found.message : READ_FAILED, next: null };
}

/**
 * A failed read the screens draw as a state, not a reload that failed: a refusal of the request (a 4xx) that reading again would only repeat, so one
 * refused read does not slow the watcher for the whole page. A 401 (the token), a 408 and a 429 (a later read may pass) are not settled.
 * @param {ReadError} error
 */
const settled = (error) => error.status >= 400 && error.status < 500 && error.status !== 401 && error.status !== 408 && error.status !== 429;

/** @param {unknown} a @param {unknown} b */
const same = (a, b) => a === b || JSON.stringify(a) === JSON.stringify(b);

// the order of the reads and of the marks asked between them; one for the page, so that a mark kept past a cache still compares
let seq = 0;

/**
 * The read cache of one page. `options.api` is the client (the real one by default); `options.families` turns the read-family path on (default
 * `FAMILIES`).
 * @param {{ api?: ReadsApi, families?: boolean }} [options]
 */
export function createReads(options = {}) {
  const api = options.api || /** @type {ReadsApi} */ (/** @type {unknown} */ (realApi));
  const families = options.families ?? FAMILIES;
  /** @type {Map<string, Entry>} */
  const entries = new Map();
  /** @type {Map<string, VersionEntry>} the entries of `/versions` each project's reads were last read at */
  const baseline = new Map();
  /** @type {Map<string, Entry>} the reads nobody holds, with their last answer, the oldest first */
  const parked = new Map();
  /** @type {Map<string, VersionEntry>} the last `/versions` answer read (by a reload or by the watcher's signal), by project */
  let latest = new Map();
  /** @type {unknown} the answer of the watcher's last signal that no reload has followed yet */
  let opening = null;
  /** Whether a `/versions` answer was read yet. */
  let signalled = false;
  /** @type {Set<{ entry: Entry, resolve: (ok: boolean) => void }>} the registrations waiting for the next reload (`defer()`) */
  const waiting = new Set();
  /** Set by `defer()`: registrations wait for the next reload to read them. */
  let deferred = false;
  /** Counts the reads asked and the signals a reload read, in order: a read asked after a reload read its signal is as new as that reload. */
  /** @type {Set<(changed: string[]) => void>} */
  const listeners = new Set();
  /** @type {Map<string, { job: Job, project: string | null, controller: AbortController }>} */
  const running = new Map();
  /** @type {ReadError | null} */
  let failure = null;
  /** @type {ReadError | null} the last reload's own part of it, without the project list's */
  let lost = null;
  /** @type {Watcher | null} */
  let watcher = null;
  let generation = 0;
  let reloads = 0;
  /** After `stop()`, a list or a reload that was waiting its turn does not begin; `watch()` starts the cache again. */
  let stopped = false;

  /** @param {string | null} project @param {string} read @param {unknown[]} args */
  const idOf = (project, read, args) => JSON.stringify([project, read, args]);

  /** @param {string[]} changed */
  function notify(changed) {
    if (!changed.length) return;
    for (const listener of [...listeners]) {
      try {
        listener([...changed]);
      } catch (e) {
        // a listener is a mount's; its failure never stops another one or the reload
      }
    }
  }

  /**
   * @param {string | null} project @param {string} read @param {ReadFunction} fn @param {unknown[]} args
   * @returns {Entry}
   */
  function entryFor(project, read, fn, args) {
    const id = idOf(project, read, args);
    const found = entries.get(id);
    if (found) return found;      // the same name and arguments are the same read: the first function registered reads it
    const kept = parked.get(id);
    if (kept) {                   // a read let go and held again: its last answer comes back with it
      parked.delete(id);
      entries.set(id, kept);
      return kept;
    }
    /** @type {Entry} */
    const entry = { id, project, read, fn, args, users: 0, pinned: false, value: undefined, error: null, loaded: false, asked: 0, applied: 0, alone: null,
      flight: null, at: null, started: 0 };
    entries.set(id, entry);
    return entry;
  }

  /** Let a read nobody holds go: its answer is parked, and the oldest parked read beyond `PARKED` is dropped. @param {Entry} entry */
  function park(entry) {
    entries.delete(entry.id);
    if (!entry.loaded && !entry.flight) return;
    parked.delete(entry.id);
    parked.set(entry.id, entry);
    while (parked.size > PARKED) parked.delete(/** @type {string} */ (parked.keys().next().value));
  }

  /** The `/versions` part an entry's answer is current against: its project's entry, or the whole signal for a read of no project. @param {string | null} project */
  function markOf(project) {
    if (!signalled) return null;
    if (project === null) return `all:${signalKey({ versions: Object.fromEntries(latest) }, families)}`;
    return `one:${JSON.stringify(partOf(latest.get(project), families))}`;
  }

  /** Whether a loaded entry's answer was read at the `/versions` entry known now (nothing moved since). @param {Entry} entry */
  function current(entry) {
    return entry.loaded && !entry.error && entry.at !== null && entry.at === markOf(entry.project);
  }

  /** @param {unknown} answer the answer of `GET /versions` */
  function saw(answer) {
    latest = entriesOf(answer);
    signalled = true;
  }

  /**
   * Read one entry: "ok" when it answered, "settled" when it failed on a state the screens draw, "failed" otherwise. `changed` collects its id when
   * what it holds changed. An answer older than one already applied is dropped.
   * @param {Entry} entry @param {string[]} changed
   * @returns {Promise<"ok" | "settled" | "failed">}
   */
  function load(entry, changed) {
    const started = ++seq;
    const promise = loadOnce(entry, changed, started);
    const flight = { promise, seq: started };
    entry.flight = flight;
    promise.then(() => { if (entry.flight === flight) entry.flight = null; });
    return promise;
  }

  /** @param {Entry} entry @param {string[]} changed @param {number} started @returns {Promise<"ok" | "settled" | "failed">} */
  async function loadOnce(entry, changed, started) {
    const mine = generation;
    const asked = ++entry.asked;
    const at = markOf(entry.project);   // the signal known when the read was asked: a write after it moves the signal, and the answer is not current then
    /** @type {unknown} */
    let value;
    /** @type {ReadError | null} */
    let error = null;
    try {
      value = await entry.fn(...entry.args);
    } catch (e) {
      error = errorOf(e);
    }
    const outcome = !error ? "ok" : (settled(error) ? "settled" : "failed");
    if (mine !== generation || asked < entry.applied || (entries.get(entry.id) !== entry && parked.get(entry.id) !== entry)) return outcome;
    entry.applied = asked;
    entry.started = started;
    entry.at = at;
    const before = { value: entry.value, error: entry.error, loaded: entry.loaded };
    entry.loaded = true;
    entry.error = error;
    if (!error) entry.value = value;
    if (!before.loaded || !same(before.value, entry.value) || !same(before.error, entry.error)) changed.push(entry.id);
    return outcome;
  }

  /** Read one entry now, alone, and tell the listeners; a call made while that read is in flight gets its promise. @param {Entry} entry */
  function loadNow(entry) {
    if (entry.alone) return entry.alone;
    /** @type {string[]} */
    const changed = [];
    const alone = load(entry, changed).then((outcome) => {
      if (entry.alone === alone) entry.alone = null;
      notify(changed);
      return outcome !== "failed";
    });
    entry.alone = alone;
    return alone;
  }

  /** The entry of the project list, held for the whole life of the page. */
  const projectsEntry = entryFor(null, "projects", api.projects, []);
  projectsEntry.pinned = true;

  /** The project list of the last read of `GET /projects` that answered. @returns {Record<string, unknown>[]} */
  function projects() {
    const value = projectsEntry.value;
    const list = isObject(value) && Array.isArray(value.projects) ? value.projects : [];
    return list.filter(isObject);
  }

  /** The list's last read failed in a way that a later read may mend. */
  const listMissed = () => Boolean(projectsEntry.error && !settled(projectsEntry.error));

  /** @type {WatchOptions | null} the page's timers, once it watches */
  let clock = null;
  /** @type {unknown} the one wait for a project listed as it was last read, or null */
  let lateWait = null;
  /**
   * A project listed as it was last read (`late`) is not as it is now: the list alone is asked again after 10 s, on a timer of its own, until nothing is
   * late. The change signal of the others keeps its pace.
   */
  function askLate() {
    const late = projects().some((project) => project.late === true);
    if (!late) { dropLate(); return; }
    if (!clock || lateWait !== null) return;
    lateWait = clock.setTimer(() => { lateWait = null; if (!stopped && !clock?.hidden()) listAgain(); else askLate(); }, 10000);
  }
  function dropLate() {
    if (lateWait !== null) clock?.clearTimer(lateWait);
    lateWait = null;
  }

  /**
   * Say what could not be reached: a read of the last reload, else the project list. @param {string[]} changed
   */
  function sayFailure(changed) {
    const listLost = listMissed() && /** @type {ReadError} */ (projectsEntry.error).status === 0 ? projectsEntry.error : null;
    const next = lost || listLost;
    if (!same(failure, next)) changed.push("failure");
    failure = next;
  }

  /**
   * Read the project list again beside the reloads, one read at a time: once it was read, no reload waits for it. A project it lists as accepted for the
   * first time gets its `pending` read here. A list that fails keeps the last one, and the watcher reads everything again after its retry time.
   */
  const listAgain = coalesce(async () => {
    if (stopped) return false;
    const mine = generation;
    /** @type {string[]} */
    const changed = [];
    await load(projectsEntry, changed);
    if (mine !== generation) return false;
    syncPending();
    // a new project's first read of its decisions that fails is read again after the retry time, as the list
    for (const entry of entries.values()) {
      if (entry.read === "pending" && entry.pinned && !entry.loaded && !entry.flight) loadNow(entry).then((ok) => { if (!ok && mine === generation && watcher) watcher.missed(); });
    }
    sayFailure(changed);
    notify(changed);
    if (listMissed() && watcher) watcher.missed();
    askLate();
    return !listMissed();
  });

  /** Keep one `pending` read for every project listed as accepted, and drop the others' that no mount holds. */
  function syncPending() {
    const wanted = new Set();
    for (const project of projects()) {
      const config = isObject(project.config) ? project.config : null;
      if (typeof project.id !== "string" || (config && config.accepted === false)) continue;
      wanted.add(project.id);
      entryFor(project.id, "pending", api.pending, [project.id]).pinned = true;
    }
    for (const entry of [...entries.values()]) {
      if (entry.read !== "pending" || !entry.pinned || entry.project === null || wanted.has(entry.project)) continue;
      entry.pinned = false;
      if (entry.users <= 0) entries.delete(entry.id);
    }
  }

  /**
   * One reload: the signal first (what is written after it is read by the next reload), then every read the reason asks for, all at once and each once,
   * each answer told to the listeners as it comes. The project list comes before the others only until it was read once: later it is read beside the
   * reload, which does not wait for it (`listAgain`). Returns false when it failed (the watcher reads again after 10 s).
   * @param {string} [reason]
   * @returns {Promise<boolean>}
   */
  async function run(reason) {
    if (stopped) return false;
    const mine = generation;
    /** @type {string[]} */
    const changed = [];
    let answer;
    // the page's first reload reads at the signal the watcher just read (a locked store holds each signal for seconds)
    const taken = reason === "start" ? opening : null;
    opening = null;
    try {
      answer = taken ?? await api.versions();
    } catch (e) {
      if (mine !== generation) return false;
      lost = errorOf(e);
      sayFailure(changed);
      flush();
      notify(changed);
      if (watcher && mine === generation) watcher.reloaded(null);
      return false;
    }
    if (mine !== generation) return false;
    saw(answer);
    const after = ++seq;
    const key = signalKey(answer, families);
    const now = entriesOf(answer);
    const change = reason === "change";
    const safety = reason === "safety";
    const ids = new Set([...baseline.keys(), ...now.keys()]);
    // a cross-project read names no family: it reads again when any project's number or error word moved, or a project came or left
    const movedAny = [...ids].some((id) => JSON.stringify(partOf(baseline.get(id), false)) !== JSON.stringify(partOf(now.get(id), false)));

    /** @param {Entry} entry */
    const wanted = (entry) => {
      if (!entry.loaded) return true;
      if (entry === projectsEntry && listMissed()) return true;
      const never = READ_FAMILIES[entry.read] === NEVER;
      if (never) return safety;
      if (!change) return true;
      if (entry.project === null) return movedAny;
      return readsAgain(entry.read, baseline.get(entry.project), now.get(entry.project), families);
    };

    /** @type {Map<string | null, boolean>} whether every read of a project answered or settled */
    const clean = new Map();
    /** @param {Entry} entry @param {"ok" | "settled" | "failed"} outcome */
    const record = (entry, outcome) => {
      if (outcome === "failed") clean.set(entry.project, false);
      else if (!clean.has(entry.project)) clean.set(entry.project, true);
    };

    // 1. the project list the first time (the pending reads follow it), beside the reload later, then 2. every other read the reason asks for
    const cross = [...entries.values()].filter((entry) => entry.project === null);
    const first = cross.filter((entry) => entry === projectsEntry && !entry.loaded);
    if (!first.length && wanted(projectsEntry)) listAgain(reason);
    // each answer is told as it comes (a slow read does not hold back the screens of the fast ones); the reload's own state is told at its end
    /** @param {Entry} entry @returns {Promise<"ok" | "settled" | "failed">} */
    const told = (entry) => {
      /** @type {string[]} */
      const own = [];
      return load(entry, own).then((outcome) => { if (mine === generation) notify(own); return outcome; });
    };
    for (const entry of first) record(entry, await told(entry));
    if (mine !== generation) return false;
    syncPending();
    const rest = [...entries.values()].filter((entry) => entry !== projectsEntry && wanted(entry));
    // a read registered just now and read alone since this reload read the signal is the same read: it is waited for, not asked again
    const pending = rest.map((entry) => (entry.flight && entry.flight.seq > after ? entry.flight.promise : told(entry)));
    flush();   // the registrations deferred to this reload wait for its read of them, not for its slowest read; the ones after this read alone
    const outcomes = await Promise.all(pending);
    if (mine !== generation) return false;
    rest.forEach((entry, i) => record(entry, outcomes[i]));

    // what the reload read at becomes the baseline, project by project, unless one of the project's reads failed (the next reload reads it again)
    const ok = ![...clean.values()].includes(false) && !listMissed();
    for (const id of [...baseline.keys()]) if (!now.has(id)) baseline.delete(id);
    for (const [id, entry] of now) if (clean.get(id) !== false) baseline.set(id, entry);
    lost = null;
    for (const entry of rest) {
      if (entry.error && entry.error.status === 0 && clean.get(entry.project) === false) lost = entry.error;
    }
    sayFailure(changed);
    reloads += 1;
    notify(changed);
    if (watcher && mine === generation) watcher.reloaded(ok ? key : null);      // a reload that failed rebases nothing
    if (first.length && listMissed() && watcher) watcher.missed();   // the first list too is read again after the retry time, not at the safety net
    askLate();
    return ok;
  }

  /**
   * The reload the registrations were deferred to reads them now (or could not read the signal): each waits for its own read from here, and the
   * registrations that follow read alone again.
   */
  function flush() {
    deferred = false;
    for (const wait of [...waiting]) {
      waiting.delete(wait);
      const entry = wait.entry;
      const flight = entry.flight;
      if (entry.loaded) wait.resolve(!entry.error || settled(entry.error));
      else if (flight) flight.promise.then((outcome) => wait.resolve(outcome !== "failed"));
      else if (entries.get(entry.id) === entry) loadNow(entry).then(wait.resolve);
      else wait.resolve(false);
    }
  }

  /** The change signal for the watcher: `GET /versions` as one string. @returns {Promise<string>} */
  async function signal() {
    const answer = await api.versions();
    opening = answer;
    saw(answer);
    return signalKey(answer, families);
  }

  /**
   * What a registration waits for: nothing when its answer is current (held by another mount, or parked and nothing moved since); the read a reload makes
   * now; the next reload while the page defers its first reads; else a read alone now. A parked answer that is not current is drawn at once and read again.
   * @param {Entry} entry
   * @returns {Promise<boolean>}
   */
  function readyOf(entry) {
    const fine = () => Promise.resolve(!entry.error || settled(entry.error));
    const never = READ_FAMILIES[entry.read] === NEVER;   // read on each registration (runtime-reads decision 38): a parked answer is drawn, then read again
    if (entry.loaded && (entry.users > 1 || entry.pinned || (!never && current(entry)))) return fine();
    if (entry.flight && !entry.loaded) return entry.flight.promise.then((outcome) => outcome !== "failed");
    if (deferred && !entry.loaded) return new Promise((resolve) => { waiting.add({ entry, resolve }); });
    if (entry.loaded) { loadNow(entry); return fine(); }   // drawn as it was, read again behind it
    return loadNow(entry);
  }

  const reload = /** @type {((reason?: string) => Promise<boolean>) & { join: (reason?: string) => Promise<boolean> }} */ (coalesce(run));

  return {
    /**
     * Register a read: the client function `fn`, called with `args`, under `key`. The same key and arguments share one read, whoever registered it.
     * @param {ReadKey} key @param {ReadFunction} fn @param {...unknown} args
     * @returns {ReadHandle}
     */
    use(key, fn, ...args) {
      if (!isObject(key) || typeof key.read !== "string" || !key.read) throw new TypeError("A read needs a name.");
      if (typeof fn !== "function") throw new TypeError(`The read ${key.read} needs the client function that reads it.`);
      const project = typeof key.project === "string" && key.project ? key.project : null;
      const entry = entryFor(project, key.read, fn, args);
      entry.users += 1;
      let released = false;
      const ready = readyOf(entry);
      return {
        id: entry.id,
        project,
        read: key.read,
        get value() { return entry.value; },
        state: () => ({ value: entry.value, error: entry.error, loaded: entry.loaded }),
        ready,
        reload: () => (released ? Promise.resolve(false) : loadNow(entry)),
        mark: () => ++seq,
        since: (mark) => entry.loaded && !entry.error && entry.started > mark,
        fresh() {
          /** @type {string[]} */
          const changed = [];
          return load(entry, changed).then((outcome) => { notify(changed); return outcome !== "failed"; });
        },
        release() {
          if (released) return;
          released = true;
          entry.users -= 1;
          if (entry.users <= 0 && !entry.pinned && entries.get(entry.id) === entry) park(entry);
        },
      };
    },

    /**
     * Read `fn(...args)` under `key` now and let it go at once: its answer is parked, so that a registration that follows (the click on a row whose
     * decision this read) draws it at once. A read already held or current asks nothing.
     * @param {ReadKey} key @param {ReadFunction} fn @param {...unknown} args
     */
    prefetch(key, fn, ...args) {
      this.use(key, fn, ...args).release();
    },

    /** The registrations made from now until the next reload ends are read by that reload, not alone before it (the page's first draw). */
    defer() {
      deferred = true;
    },

    /** One reload at a time; `reload.join(reason)` waits for the one that covers a change made just before (`watch.js` `coalesce`). */
    reload,

    signal,

    /**
     * Build the watcher over this cache (the signal and the reload) with the page's timers, and keep it so that each reload rebases it. A watcher built
     * before is stopped.
     * @param {WatchOptions} timers
     * @returns {Watcher}
     */
    watch(timers) {
      if (watcher) watcher.stop();
      stopped = false;
      dropLate();
      clock = timers;
      watcher = /** @type {Watcher} */ (createWatcher({ ...timers, read: signal, reload }));
      return watcher;
    },

    /** Tell the listener the ids of the reads whose answer or error changed (and "failure", "job:<id>"). Returns the function that stops it. @param {(changed: string[]) => void} listener */
    subscribe(listener) {
      listeners.add(listener);
      return () => { listeners.delete(listener); };
    },

    /** The projects of the last `GET /projects` that answered. */
    projects,

    /** One project's entry of `GET /projects`, or null. @param {string} id */
    project(id) {
      return projects().find((p) => p.id === id) || null;
    },

    /**
     * The state of a read some mount holds now (`key` and `args` as it registered them), without holding it: null when no mount holds it, so a parked
     * answer is never drawn as current. The shell draws the city's agents reads into the left list this way.
     * @param {ReadKey} key @param {...unknown} args @returns {ReadState | null}
     */
    held(key, ...args) {
      const project = isObject(key) && typeof key.project === "string" && key.project ? key.project : null;
      const entry = isObject(key) && typeof key.read === "string" ? entries.get(idOf(project, key.read, args)) : undefined;
      return entry && entry.users > 0 ? { value: entry.value, error: entry.error, loaded: entry.loaded } : null;
    },

    /**
     * The last answer of a read, held or parked, without registering it and without reading anything: null when the cache has none. A parked answer is returned
     * whether or not it is current, so the world paints ahead from what a prefetch warmed and a later change of the project's mark asks nothing (R2-m11).
     * @param {ReadKey} key @param {...unknown} args @returns {ReadState | null}
     */
    peek(key, ...args) {
      const project = isObject(key) && typeof key.project === "string" && key.project ? key.project : null;
      if (!isObject(key) || typeof key.read !== "string") return null;
      const id = idOf(project, key.read, args);
      const entry = entries.get(id) || parked.get(id);
      return entry && entry.loaded ? { value: entry.value, error: entry.error, loaded: true } : null;
    },

    /** The cached pending decisions of a project (the chrome's inbox and toasts), or null before they are read. @param {string} id @returns {ReadState | null} */
    pending(id) {
      const entry = entries.get(idOf(id, "pending", [id]));
      return entry ? { value: entry.value, error: entry.error, loaded: entry.loaded } : null;
    },

    /**
     * Whether the page may do `op` (with `kind` for approve and set-mode) in a project, from its `permissions` (`permissions.js`). A project the last
     * list does not hold allows nothing.
     * @param {string} id @param {string} op @param {string} [kind]
     */
    can(id, op, kind) {
      const project = projects().find((p) => p.id === id);
      return project ? Boolean(permitted(project, op, kind)) : false;
    },

    /**
     * Follow a job a write answered with (202) to its end with `api.pollJob`, then reload once: its own writes are read after it ends. Resolves with
     * its last state; a job already done or failed is not asked again. The same job followed twice is polled once. `wait: false` gives the last state
     * before that reload ends: for a caller that draws what the job answered.
     * @param {Job} job @param {{ every?: number, onUpdate?: (job: Job) => void, wait?: boolean }} [options]
     * @returns {Promise<Job>}
     */
    async follow(job, { every = 1000, onUpdate, wait = true } = {}) {
      if (!isObject(job) || typeof job.job !== "string" || !job.job) throw new TypeError("This is not a job of the service.");
      const id = job.job;
      const mine = generation;
      const controller = new AbortController();
      const held = { job, project: typeof job.project === "string" ? job.project : null, controller };
      running.set(id, held);
      notify([`job:${id}`]);
      /** @param {Job} current */
      const seen = (current) => {
        held.job = current;
        notify([`job:${id}`]);
        if (onUpdate) onUpdate(current);
      };
      try {
        const done = job.state === "done" || job.state === "failed";
        const last = done ? job : await api.pollJob(id, every, { signal: controller.signal, onUpdate: seen });
        return last;
      } finally {
        if (running.get(id) === held) running.delete(id);
        notify([`job:${id}`]);
        const after = mine === generation ? reload("job") : null;
        if (wait) await after;
      }
    },

    /** The jobs followed now, of one project or of all. @param {string} [project] @returns {Job[]} */
    jobs(project) {
      return [...running.values()].filter((held) => project === undefined || held.project === project).map((held) => held.job);
    },

    /** The error of the last reload that could not reach the service (status 0), or null. */
    failure: () => failure,

    /** How many reloads ran to their end. */
    reloads: () => reloads,

    /** Stop everything: the watcher, the jobs followed, and any reload in flight draws nothing. */
    stop() {
      stopped = true;
      generation += 1;
      if (watcher) watcher.stop();
      watcher = null;
      dropLate();
      for (const held of running.values()) held.controller.abort();
      running.clear();
    },
  };
}
