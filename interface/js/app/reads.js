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
// What a failed read leaves: the last answer stays, beside the error ({status, word, message, next}). A 412 (not accepted) and a 404 (a route an
// older service lacks, or a project it does not hold) are states the screens draw, so the reload still counts as done; a lost connection or any
// other refusal makes it a failed reload: the watcher reads again after 10 s and nothing is rebased. No DOM, no storage, no timer of its own: the
// watcher is given the page's timers (`watch(...)`), and a test drives everything through a stand-in `fetch` and a clock of its own.

import * as realApi from "../api.js";
import { can as permitted } from "../permissions.js";
import { coalesce, createWatcher } from "../watch.js";

/** The read-family path (G-5) is off until the service answers `families` in `GET /versions`; PS-G5 turns it on here. */
export const FAMILIES = false;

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
 * `release()` lets it go, and a read nobody holds is never read again.
 * @typedef {{ readonly id: string, readonly project: string | null, readonly read: string, readonly value: unknown, state(): ReadState,
 *   ready: Promise<boolean>, reload(): Promise<boolean>, release(): void }} ReadHandle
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
 *   error: ReadError | null, loaded: boolean, asked: number, applied: number, alone: Promise<boolean> | null }} Entry
 */

/** A project's `/versions` entry as this module compares it (internal). @typedef {{ version?: unknown, error?: unknown, families?: unknown, day?: unknown }} VersionEntry */

/** The timers and the visibility the watcher is given (the page's, or a test's clock). @typedef {{ hidden: () => boolean, setTimer: (fn: () => void, ms: number) => unknown,
 *   clearTimer: (id: unknown) => void, now: () => number, every?: number, safety?: number, retry?: number }} WatchOptions */

/** The watcher `watch.js` builds. @typedef {{ start(): Promise<void>, stop(): void, visibilityChanged(): void, reloaded(key?: string | null): void }} Watcher */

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
  return { status: 0, word: "internal", message: typeof found.message === "string" ? found.message : "The read failed.", next: null };
}

/** A failed read the screens draw as a state (412 not accepted, 404 not there), not a reload that failed. @param {ReadError} error */
const settled = (error) => error.status === 412 || error.status === 404;

/** @param {unknown} a @param {unknown} b */
const same = (a, b) => a === b || JSON.stringify(a) === JSON.stringify(b);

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
  /** @type {Set<(changed: string[]) => void>} */
  const listeners = new Set();
  /** @type {Map<string, { job: Job, project: string | null, controller: AbortController }>} */
  const running = new Map();
  /** @type {ReadError | null} */
  let failure = null;
  /** @type {Watcher | null} */
  let watcher = null;
  let generation = 0;
  let reloads = 0;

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
    /** @type {Entry} */
    const entry = { id, project, read, fn, args, users: 0, pinned: false, value: undefined, error: null, loaded: false, asked: 0, applied: 0, alone: null };
    entries.set(id, entry);
    return entry;
  }

  /**
   * Read one entry: "ok" when it answered, "settled" when it failed on a state the screens draw, "failed" otherwise. `changed` collects its id when
   * what it holds changed. An answer older than one already applied is dropped.
   * @param {Entry} entry @param {string[]} changed
   * @returns {Promise<"ok" | "settled" | "failed">}
   */
  async function load(entry, changed) {
    const mine = generation;
    const asked = ++entry.asked;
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
    if (mine !== generation || asked < entry.applied || entries.get(entry.id) !== entry) return outcome;
    entry.applied = asked;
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
   * One reload: the signal first (what is written after it is read by the next reload), then the project list, then every other read the reason asks
   * for, all at once and each once. Returns false when it failed (the watcher reads again after 10 s).
   * @param {string} [reason]
   * @returns {Promise<boolean>}
   */
  async function run(reason) {
    const mine = generation;
    /** @type {string[]} */
    const changed = [];
    let answer;
    try {
      answer = await api.versions();
    } catch (e) {
      if (mine !== generation) return false;
      const error = errorOf(e);
      if (!same(failure, error)) changed.push("failure");
      failure = error;
      notify(changed);
      if (watcher && mine === generation) watcher.reloaded(null);
      return false;
    }
    if (mine !== generation) return false;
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

    // 1. the project list (the pending reads follow it), then 2. every other read the reason asks for
    const cross = [...entries.values()].filter((entry) => entry.project === null);
    const first = cross.filter((entry) => entry === projectsEntry && wanted(entry));
    for (const entry of first) record(entry, await load(entry, changed));
    if (mine !== generation) return false;
    syncPending();
    const rest = [...entries.values()].filter((entry) => entry !== projectsEntry && wanted(entry));
    const outcomes = await Promise.all(rest.map((entry) => load(entry, changed)));
    if (mine !== generation) return false;
    rest.forEach((entry, i) => record(entry, outcomes[i]));

    // what the reload read at becomes the baseline, project by project, unless one of the project's reads failed (the next reload reads it again)
    const ok = ![...clean.values()].includes(false);   // the project list's own failure is the entry of no project (null)
    for (const id of [...baseline.keys()]) if (!now.has(id)) baseline.delete(id);
    for (const [id, entry] of now) if (clean.get(id) !== false) baseline.set(id, entry);
    let lost = null;
    for (const entry of [...first, ...rest]) {
      if (entry.error && entry.error.status === 0 && clean.get(entry.project) === false) lost = entry.error;
    }
    if (!same(failure, lost)) changed.push("failure");
    failure = lost;
    reloads += 1;
    notify(changed);
    if (watcher && mine === generation) watcher.reloaded(ok ? key : null);      // a reload that failed rebases nothing
    return ok;
  }

  /** The change signal for the watcher: `GET /versions` as one string. @returns {Promise<string>} */
  async function signal() {
    return signalKey(await api.versions(), families);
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
      const ready = entry.loaded ? Promise.resolve(!entry.error || settled(entry.error)) : loadNow(entry);   // a second registration shares the first read
      return {
        id: entry.id,
        project,
        read: key.read,
        get value() { return entry.value; },
        state: () => ({ value: entry.value, error: entry.error, loaded: entry.loaded }),
        ready,
        reload: () => (released ? Promise.resolve(false) : loadNow(entry)),
        release() {
          if (released) return;
          released = true;
          entry.users -= 1;
          if (entry.users <= 0 && !entry.pinned) entries.delete(entry.id);
        },
      };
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
     * its last state; a job already done or failed is not asked again. The same job followed twice is polled once.
     * @param {Job} job @param {{ every?: number, onUpdate?: (job: Job) => void }} [options]
     * @returns {Promise<Job>}
     */
    async follow(job, { every = 1000, onUpdate } = {}) {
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
        if (mine === generation) await reload("job");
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
      generation += 1;
      if (watcher) watcher.stop();
      watcher = null;
      for (const held of running.values()) held.controller.abort();
      running.clear();
    },
  };
}
