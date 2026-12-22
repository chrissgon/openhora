// @ts-check
// The paint service (CITY-WORLD, 4): the city's heavy painters run in one or two module Workers (`paint-worker.js`), or inline. `paint(job, priority)` gives the
// picture as `{ w, h, data }` (or, for an `occluders` job, `{ pieces }`; see paint-worker.js for the jobs); `cancel(id)` drops a job that has not started;
// `dispose()` stops everything.
//
// - Workers: with `worker: true` it starts two when `hardwareConcurrency` is 4 or more, else one (R3-m5). Boards, whose pages sit one folder down, and node use
//   `worker: false`, and so does a page with no `Worker`.
// - Order: jobs go by priority (the lower number first, the wanted rank; the same priority in the order they came), to whichever Worker is free. A cancelled job
//   that has not started never starts; one a Worker has taken is not waited for, its answer is dropped.
// - Transfer: the answer's buffers come transferred, never copied (the Worker keeps nothing, R2-M2).
// - Failure (R2-M4): an `error` or `messageerror` of any Worker, or a taken job with no answer for `silenceMs`, ends the Workers: both are terminated, every job taken
//   or queued is re-run inline, and one `console.warn` says so. From then on every job is inline, one per `tick()` (a frame), outside the frame budget: a stated
//   degradation. There is no timer here: the page's loop calls `tick()` each frame, which also reads the clock for the silence.
// - Inline: the same painters, in priority order, all of the queue at once in a microtask (no frame to pace, as in tests and boards).

/** @typedef {import("./paint-worker.js").Job} Job */
/** @typedef {import("./paint-worker.js").Answer} Answer */
/**
 * @typedef {object} PaintOptions
 * @property {boolean} [worker] use Workers when the page has them
 * @property {number} [cores] `navigator.hardwareConcurrency`, for tests
 * @property {() => any} [spawn] makes one Worker; the default is the page's own, `new Worker("./js/app/paint-worker.js", { type: "module" })`
 * @property {() => number} [now] a clock in ms (the silence is read from it); the default is `performance.now`
 * @property {number} [silenceMs] how long a taken job may stay unanswered (10 000)
 * @property {(message: string) => void} [warn] the one warning of a failure (`console.warn`)
 */

/** A taken job with no answer for this long counts as a failure of its Worker. */
export const SILENCE_MS = 10000;

/** @returns {any} the page's own Worker: the literal is the file's path from the document (`index.html` at the root of the service and of the board copy) */
function pageWorker() {
  return new Worker("./js/app/paint-worker.js", { type: "module" });
}

/**
 * @param {PaintOptions} [options]
 */
export function createPaintService(options = {}) {
  const spawn = options.spawn || (typeof Worker !== "undefined" ? pageWorker : null);
  const cores = options.cores ?? (typeof navigator !== "undefined" && navigator.hardwareConcurrency ? navigator.hardwareConcurrency : 1);
  const now = options.now || (() => (typeof performance !== "undefined" ? performance.now() : Date.now()));
  const silenceMs = options.silenceMs ?? SILENCE_MS;
  const warn = options.warn || ((message) => console.warn(message));

  /** @typedef {{ id: number, job: Job, priority: number, seq: number, resolve: (answer: Answer | null) => void, reject: (reason: any) => void, state: "queued" | "taken" | "done" }} Entry */
  /** @type {Entry[]} */
  const queue = [];
  /** @type {Map<number, Entry>} */
  const live = new Map();
  /** @type {{ worker: any, entry: Entry | null, since: number }[]} */
  let slots = [];
  let seq = 0;
  let disposed = false;
  let failed = false;
  /** True once Workers ran and failed: inline one job per frame. A page that never had Workers is inline at once, not paced. */
  let degraded = false;
  let draining = false;
  /** @type {Promise<{ runJob: (job: Job) => Answer }> | null} */
  let loading = null;
  /** @type {((job: Job) => Answer) | null} */
  let run = null;

  /** @returns {Promise<(job: Job) => Answer>} the inline painters, loaded once and only when an inline job needs them */
  function load() {
    if (!loading) loading = import("./paint-worker.js").then((m) => { run = m.runJob; return m; });
    return loading.then((m) => m.runJob);
  }

  /** @param {Entry} e @param {Answer | null} answer */
  function finish(e, answer) {
    if (e.state === "done") return;
    e.state = "done";
    live.delete(e.id);
    e.resolve(answer);
  }

  /** @returns {Entry | null} the next queued job: the lowest priority number, then the order it came in */
  function takeNext() {
    let best = -1;
    for (let i = 0; i < queue.length; i++) {
      const q = queue[i];
      if (best < 0 || q.priority < queue[best].priority || (q.priority === queue[best].priority && q.seq < queue[best].seq)) best = i;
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
      e.state = "done";
      live.delete(e.id);
      e.reject(err);
    }
  }

  /** Inline and not paced: the whole queue, in order, once the painters are loaded. */
  async function drain() {
    if (draining) return;
    draining = true;
    try {
      await load();
      for (let e = takeNext(); e; e = takeNext()) runInline(e);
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
    if (message.error !== undefined) {
      e.state = "done";
      live.delete(e.id);
      e.reject(new Error(String(message.error)));
    } else {
      finish(e, message.result);
    }
    pump();
  }

  /** Gives each free Worker the next queued job. */
  function pump() {
    if (failed || disposed) return;
    for (const slot of slots) {
      if (slot.entry) continue;
      const e = takeNext();
      if (!e) return;
      e.state = "taken";
      slot.entry = e;
      slot.since = now();
      try {
        slot.worker.postMessage({ id: e.id, job: e.job });
      } catch {
        fail();
        return;
      }
    }
  }

  /** The first failure of any Worker: both end, the work goes inline for the page's life. */
  function fail() {
    if (failed) return;
    failed = true;
    degraded = true;
    const taken = slots.map((s) => s.entry).filter((e) => e && e.state === "taken");
    for (const slot of slots) {
      try {
        slot.worker.terminate();
      } catch {
        // a Worker that cannot be terminated is already gone
      }
    }
    slots = [];
    for (const e of /** @type {Entry[]} */ (taken)) {
      e.state = "queued";
      queue.push(e);
    }
    warn("painting moved to the page");
    load().catch(() => {});
  }

  if (options.worker && spawn && !disposed) {
    try {
      const count = cores >= 4 ? 2 : 1;
      for (let i = 0; i < count; i++) {
        const worker = spawn();
        const slot = { worker, entry: /** @type {Entry | null} */ (null), since: 0 };
        worker.addEventListener("message", (/** @type {MessageEvent} */ ev) => onMessage(slot, ev.data));
        worker.addEventListener("error", () => fail());
        worker.addEventListener("messageerror", () => fail());
        slots.push(slot);
      }
    } catch {
      for (const slot of slots) {
        try {
          slot.worker.terminate();
        } catch {
          // already gone
        }
      }
      slots = [];
    }
  }
  // inline from the start (no Workers wanted or none available) is not a failure: it needs no warning and is not paced
  const paced = () => degraded;

  return {
    /** How many Workers are running (0 once inline). */
    get workers() {
      return slots.length;
    },
    /** True when the work runs on the page: from the start, or after a failure. */
    get inline() {
      return slots.length === 0;
    },
    /**
     * Asks for a picture. The promise resolves with it, or with null when the job was cancelled or the service disposed; it rejects when the painter threw. It
     * carries the job's `id` for `cancel`.
     * @param {Job} job plain data, see paint-worker.js
     * @param {number} [priority] the lower the sooner (the wanted rank); the default is 0
     * @returns {Promise<Answer | null> & { id: number }}
     */
    paint(job, priority = 0) {
      const id = ++seq;
      /** @type {Entry} */
      const entry = /** @type {any} */ ({ id, job, priority, seq: id, state: "queued" });
      const promise = new Promise((resolve, reject) => {
        entry.resolve = resolve;
        entry.reject = reject;
      });
      if (disposed) {
        entry.state = "done";
        entry.resolve(null);
      } else {
        live.set(id, entry);
        queue.push(entry);
        if (slots.length) pump();
        else if (!paced()) void drain();
        else load().catch(() => {});
      }
      return Object.assign(promise, { id });
    },
    /**
     * Drops a job that has not finished: one still queued never starts; one a Worker has taken has its answer dropped. Its promise resolves with null.
     * @param {number} id
     * @returns {boolean} true when a job was dropped
     */
    cancel(id) {
      const e = live.get(id);
      if (!e) return false;
      const at = queue.indexOf(e);
      if (at >= 0) queue.splice(at, 1);
      for (const slot of slots) if (slot.entry === e) slot.entry = null;
      finish(e, null);
      if (slots.length) pump();
      return true;
    },
    /**
     * The page's frame: reads the clock for a Worker's silence, and after a failure runs one inline job.
     * @returns {boolean} true when a job ran
     */
    tick() {
      if (disposed) return false;
      const t = now();
      for (const slot of slots) if (slot.entry && t - slot.since >= silenceMs) fail();
      if (!paced() || !run) return false;
      const e = takeNext();
      if (!e) return false;
      runInline(e);
      return true;
    },
    /** How many jobs wait or run. */
    get pending() {
      return live.size;
    },
    /** Ends the Workers and resolves every pending job with null. */
    dispose() {
      if (disposed) return;
      disposed = true;
      for (const slot of slots) {
        try {
          slot.worker.terminate();
        } catch {
          // already gone
        }
      }
      slots = [];
      queue.length = 0;
      for (const e of [...live.values()]) finish(e, null);
    },
  };
}
