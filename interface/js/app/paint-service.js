// @ts-check
// The paint service (CITY-WORLD, 4): the city's heavy painters run in one or two module Workers (`paint-worker.js`), or inline. `paint(job, priority)` gives the
// picture as `{ w, h, data }` (or, for an `occluders` job, `{ pieces }` beside an empty picture; see paint-worker.js for the jobs); `cancel(id)` drops a job that has
// not finished; `dispose()` stops everything. A cancelled or disposed job resolves with `null`; a painter that throws, or a job that cannot be cloned, rejects that job
// alone.
//
// - Workers: with `worker: true` it starts two when `hardwareConcurrency` is 4 or more, else one (R3-m5). Boards, whose pages sit one folder down, and node use
//   `worker: false`.
// - Order: jobs go by priority (the lower number first, the wanted rank; at the same priority the newest job first, by its `generation`, which is its place in the order of asking:
//   the camera's latest destination is asked after the ones it left behind, CITY-LOOK Z4), to whichever Worker is free. A Worker holds one
//   job at a time. A cancelled job that has not started never starts; one a Worker has taken is not waited for (its promise resolves null at once), but the Worker
//   stays occupied until it answers that job, and the answer is dropped, so the silence below always measures one job.
// - Transfer: the answer's buffers come transferred, never copied (the Worker keeps nothing, R2-M2).
// - Failure (R2-M4): an `error` or `messageerror` of any Worker, or a taken job with no answer for `silenceMs` of frames, ends the Workers: both are terminated, every
//   job taken or queued is re-run inline, and one `console.warn` says so. From then on every job is inline, one per `tick()` (a frame), outside the frame budget: a
//   stated degradation. A page with no Worker, or whose Workers could not be started, is inline from the start and paced the same way.
// - The clock: there is no timer here (the page has one clock). The page calls `tick()` from a loop entry that is not ambient and is held while `busy` is true:
//   it reads the clock for a Worker's silence, which counts only the time frames ran (a gap of more than `GAP_MS` between two ticks, a page that was frozen, hidden or
//   asleep, is added to each busy slot's start), and after a failure it runs one inline job. With `worker: false` (tests, boards) nothing needs `tick()`: the queue
//   runs, in priority order, in a microtask.

/** @typedef {import("./paint-worker.js").Job} Job */
/** @typedef {import("./paint-worker.js").Answer} Answer */
/**
 * @typedef {object} PaintOptions
 * @property {boolean} [worker] use Workers when the page has them; false runs inline and unpaced
 * @property {number} [cores] `navigator.hardwareConcurrency`, for tests
 * @property {() => any} [spawn] makes one Worker; the default is the page's own, `new Worker("./js/app/paint-worker.js", { type: "module" })`
 * @property {() => number} [now] a clock in ms (the silence is read from it); the default is `performance.now`
 * @property {number} [silenceMs] how long a taken job may stay unanswered while frames run (10 000)
 * @property {(message: string) => void} [warn] the warnings (`console.warn`)
 */

/** A taken job with no answer for this long of frames counts as a failure of its Worker. */
export const SILENCE_MS = 10000;
/** Two ticks further apart than this mean that frames stopped between them. */
export const GAP_MS = 1000;

/** @returns {any} the page's own Worker: the literal is the file's path from the document (`index.html` at the root of the service and of the board copy) */
function pageWorker() {
  return new Worker("./js/app/paint-worker.js", { type: "module" });
}

/**
 * @param {PaintOptions} [options]
 */
export function createPaintService(options = {}) {
  const wanted = Boolean(options.worker);
  const spawn = options.spawn || (typeof Worker !== "undefined" ? pageWorker : null);
  const cores = options.cores ?? (typeof navigator !== "undefined" && navigator.hardwareConcurrency ? navigator.hardwareConcurrency : 1);
  const now = options.now || (() => (typeof performance !== "undefined" ? performance.now() : Date.now()));
  const silenceMs = options.silenceMs ?? SILENCE_MS;
  const warn = options.warn || ((message) => console.warn(message));

  /** @typedef {{ id: number, job: Job, priority: number, generation: number, resolve: (answer: Answer | null) => void, reject: (reason: any) => void, state: "queued" | "taken" | "done" }} Entry */
  /** @type {Entry[]} */
  const queue = [];
  /** @type {Map<number, Entry>} */
  const live = new Map();
  /** A slot's `entry` stays set after a cancel (state "done") until the Worker answers that id. @type {{ worker: any, entry: Entry | null, since: number }[]} */
  let slots = [];
  let seq = 0;
  let disposed = false;
  let failed = false;
  /** True when the work runs on the page one job per frame: after a failure, or on a page that wanted Workers and has none. */
  let paced = false;
  let draining = false;
  /** The time of the last `tick()`, or null before the first. @type {number | null} */
  let lastTick = null;
  /** @type {Error | null} */
  let loadError = null;
  /** @type {Promise<{ runJob: (job: Job) => Answer }> | null} */
  let loading = null;
  /** @type {((job: Job) => Answer) | null} */
  let run = null;

  /** @returns {Promise<(job: Job) => Answer>} the inline painters, loaded once and only when an inline job needs them */
  function load() {
    if (!loading) {
      loading = import("./paint-worker.js").then((m) => { run = m.runJob; return m; });
      loading.catch((err) => {
        loadError = err instanceof Error ? err : new Error(String(err));
        warn("the page's painters could not be loaded");
        for (const e of [...live.values()]) rejectEntry(e, loadError);
        queue.length = 0;
      });
    }
    return loading.then((m) => m.runJob);
  }

  /** @param {Entry} e @param {Answer | null} answer */
  function finish(e, answer) {
    if (e.state === "done") return;
    e.state = "done";
    live.delete(e.id);
    e.resolve(answer);
  }

  /** @param {Entry} e @param {any} reason */
  function rejectEntry(e, reason) {
    if (e.state === "done") return;
    e.state = "done";
    live.delete(e.id);
    e.reject(reason);
  }

  /** @returns {Entry | null} the next queued job: the lowest priority number, then the newest (the highest generation) */
  function takeNext() {
    let best = -1;
    for (let i = 0; i < queue.length; i++) {
      const q = queue[i];
      if (best < 0 || q.priority < queue[best].priority || (q.priority === queue[best].priority && q.generation > queue[best].generation)) best = i;
    }
    return best < 0 ? null : queue.splice(best, 1)[0];
  }

  /** @param {Entry} e runs a job on the page */
  function runInline(e) {
    if (e.state === "done" || !run) return;
    e.state = "taken";
    try {
      finish(e, run(e.job));
    } catch (err) {
      rejectEntry(e, err);
    }
  }

  /** Inline and not paced: the whole queue, in order, once the painters are loaded. */
  async function drain() {
    if (draining) return;
    draining = true;
    try {
      await load();
      for (let e = takeNext(); e; e = takeNext()) runInline(e);
    } catch {
      // the load failed: `load` has rejected every pending job
    } finally {
      draining = false;
    }
  }

  /** @param {{ worker: any, entry: Entry | null, since: number }} slot @param {any} message */
  function onMessage(slot, message) {
    if (failed || disposed) return;
    const e = slot.entry;
    if (!e || !message || message.id !== e.id) return;
    slot.entry = null;
    if (e.state !== "done") {
      if (message.error !== undefined) rejectEntry(e, new Error(String(message.error)));
      else finish(e, message.result);
    }
    pump();
  }

  /** Gives each free Worker the next queued job (one job at a time on a Worker). */
  function pump() {
    if (failed || disposed) return;
    for (const slot of slots) {
      while (!slot.entry) {
        const e = takeNext();
        if (!e) return;
        e.state = "taken";
        try {
          slot.worker.postMessage({ id: e.id, job: e.job });
        } catch (err) {
          // one job that cannot be sent (it cannot be cloned) fails alone
          rejectEntry(e, err);
          continue;
        }
        slot.entry = e;
        slot.since = now();
        if (lastTick === null) lastTick = slot.since;
      }
    }
  }

  /** @param {{ worker: any }[]} list */
  function terminate(list) {
    for (const slot of list) {
      try {
        slot.worker.terminate();
      } catch {
        // a Worker that cannot be terminated is already gone
      }
    }
  }

  /** The first failure of any Worker: both end, the work goes inline for the page's life. */
  function fail() {
    if (failed) return;
    failed = true;
    paced = true;
    const taken = slots.map((s) => s.entry).filter((e) => e && e.state === "taken");
    terminate(slots);
    slots = [];
    for (const e of /** @type {Entry[]} */ (taken)) {
      e.state = "queued";
      queue.push(e);
    }
    warn("painting moved to the page");
    load().catch(() => {});
  }

  if (wanted) {
    if (!spawn) {
      paced = true; // no Worker on this page: inline, one job per frame, as after a failure
    } else {
      try {
        const count = cores >= 4 ? 2 : 1;
        for (let i = 0; i < count; i++) {
          const worker = spawn();
          const slot = { worker, entry: /** @type {Entry | null} */ (null), since: 0 };
          slots.push(slot);
          worker.addEventListener("message", (/** @type {MessageEvent} */ ev) => onMessage(slot, ev.data));
          worker.addEventListener("error", () => fail());
          worker.addEventListener("messageerror", () => fail());
        }
      } catch {
        terminate(slots);
        slots = [];
        failed = true;
        paced = true;
        warn("painting moved to the page");
      }
    }
  }

  return {
    /** How many Workers are running (0 once inline). */
    get workers() {
      return slots.length;
    },
    /** True when the work runs on the page: from the start, or after a failure. */
    get inline() {
      return slots.length === 0;
    },
    /** True when jobs run on the page one per frame: after a Worker's failure, or on a page that wanted Workers and has none. */
    get paced() {
      return paced;
    },
    /** True while the page must keep calling `tick()`: a Worker holds a job, or inline jobs wait for their frames. */
    get busy() {
      return slots.some((s) => s.entry !== null) || (paced && queue.length > 0);
    },
    /**
     * Asks for a picture. The promise resolves with it, or with null when the job was cancelled or the service disposed; it rejects when the painter threw or the job
     * could not be sent. It carries the job's `id` for `cancel`.
     * @param {Job} job plain data, see paint-worker.js
     * @param {number} [priority] the lower the sooner (the wanted rank); the default is 0
     * @returns {Promise<Answer | null> & { id: number }}
     */
    paint(job, priority = 0) {
      const id = ++seq;
      /** @type {Entry} */
      const entry = /** @type {any} */ ({ id, job, priority, generation: id, state: "queued" });
      const promise = new Promise((resolve, reject) => {
        entry.resolve = resolve;
        entry.reject = reject;
      });
      if (disposed) {
        entry.state = "done";
        entry.resolve(null);
      } else if (loadError && slots.length === 0) {
        entry.state = "done";
        entry.reject(loadError);
      } else {
        live.set(id, entry);
        queue.push(entry);
        if (slots.length) pump();
        else if (!paced) void drain();
        else load().catch(() => {});
      }
      return Object.assign(promise, { id });
    },
    /**
     * Drops a job that has not finished. One still queued never starts. One a Worker has taken resolves null at once, and the Worker stays occupied until it answers
     * that job (its answer is dropped), so a Worker never holds more than one job. Its promise resolves with null.
     * @param {number} id
     * @returns {boolean} true when a job was dropped
     */
    cancel(id) {
      const e = live.get(id);
      if (!e) return false;
      const at = queue.indexOf(e);
      if (at >= 0) queue.splice(at, 1);
      finish(e, null);
      return true;
    },
    /**
     * The page's frame: reads the clock for a Worker's silence (counted only over frames that ran), and after a failure runs one inline job.
     * @returns {boolean} true when a job ran
     */
    tick() {
      if (disposed) return false;
      const t = now();
      if (lastTick !== null && t - lastTick > GAP_MS) {
        // frames stopped (hidden, frozen, asleep or idle): the Worker was not given the time either
        const gap = t - lastTick;
        for (const slot of slots) if (slot.entry) slot.since = Math.min(t, slot.since + gap);
      }
      lastTick = t;
      for (const slot of slots) if (slot.entry && t - slot.since >= silenceMs) fail();
      if (!paced || !run) return false;
      const e = takeNext();
      if (!e) return false;
      runInline(e);
      return true;
    },
    /** How many jobs wait or run (a cancelled job a Worker still holds is not counted). */
    get pending() {
      return live.size;
    },
    /** Ends the Workers and resolves every pending job with null. */
    dispose() {
      if (disposed) return;
      disposed = true;
      terminate(slots);
      slots = [];
      queue.length = 0;
      for (const e of [...live.values()]) finish(e, null);
    },
  };
}
