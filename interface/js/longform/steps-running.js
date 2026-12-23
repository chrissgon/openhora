// @ts-check
// The steps of a video that outlive the review dialog (API-B6): a job is not stopped by closing it, so what is running is kept here, at the module's level,
// and so is what a finished step brought back and was paid for. The dialog comes and goes (and so does the mount that made it); this stays while the page does.
// A reload of the page loses it.

/** Said while the service cannot be reached: the step goes on there, and the page asks again. */
export const LOST = "The connection was lost. The step goes on; asking again.";
/** Said when the service answers, but with a failure of its own. */
export const NOT_ANSWERED = "The service failed to answer. The step goes on; asking again.";
/** Said when the service no longer knows the step: how it ended is not known. */
export const GONE = "This page cannot tell how that step ended. The review was read again.";
/**
 * A step kept while its job runs. @typedef {{project: string, task: number, op: string, done: any[], start: Promise<any>, job?: any}} Step
 */
const FIRST_WAIT_MS = 1000;
const LONGEST_WAIT_MS = 10000;

/** @type {Map<string, Step>} "<project> <task>" -> the step whose job is not known to have ended: {project, task, op (the service's name), done (what stores its answer, as [name, ...arguments]), start, job}. */
const steps = new Map();
/** @type {Map<string, any>} "<project> <task>" -> what the finished steps brought back. */
const answers = new Map();

export const keyOf = (/** @type {unknown} */ project, /** @type {unknown} */ task) => `${project} ${task}`;
export const running = (/** @type {string} */ key) => steps.get(key) || null;
export const kept = (/** @type {string} */ key) => answers.get(key) || null;
export const keep = (/** @type {string} */ key, /** @type {unknown} */ what) => { answers.set(key, what); };

/**
 * Send a step's request and keep it until its job ends. A refusal lets go of it at once: nothing is running.
 * @param {string} key @param {Omit<Step, "start" | "job">} row @param {() => Promise<any>} call
 */
export async function begin(key, row, call) {
  /** @type {Step} */
  const step = { ...row, start: call() };
  steps.set(key, step);
  try {
    step.job = (await step.start).job;
  } catch (e) {
    if (steps.get(key) === step) steps.delete(key);
    throw e;
  }
  return step;
}

const aborted = () => new DOMException("aborted", "AbortError");

function pause(/** @type {number} */ ms, /** @type {AbortSignal | undefined} */ signal) {
  return new Promise((resolve, reject) => {
    const stop = () => { clearTimeout(timer); reject(aborted()); };
    const timer = setTimeout(() => { if (signal) signal.removeEventListener("abort", stop); resolve(undefined); }, ms);
    if (signal) signal.addEventListener("abort", stop, { once: true });
  });
}

/**
 * The ended job of the kept step, or null when the service does not know it (or answers with another step's). Only those two let go of the step: any other failure to
 * ask keeps it, calls `onLost` with what to say and asks again, slower each time; the next good answer calls `onBack`. A lost sign-in (401) is thrown, the step kept:
 * the page asks for the token again. An abort (the dialog closed) stops the asking and keeps the step.
 * @param {any} api @param {string} key @param {Step} step
 * @param {{signal?: AbortSignal, every?: number, onLost?: (line: string) => void, onBack?: () => void, firstWait?: number}} [options]
 */
export async function follow(api, key, step, { signal, every, onLost, onBack, firstWait = FIRST_WAIT_MS } = {}) {
  if (step.job === undefined) step.job = (await step.start).job;
  const free = () => { if (steps.get(key) === step) steps.delete(key); };
  for (let wait = firstWait; ; wait = Math.min(wait * 2, LONGEST_WAIT_MS)) {
    if (signal && signal.aborted) throw aborted();
    let job;
    try {
      job = await api.pollJob(step.job, every, { signal, onUpdate: () => { wait = firstWait; if (onBack) onBack(); } });
    } catch (/** @type {any} */ e) {
      if ((signal && signal.aborted) || (e && e.name === "AbortError")) throw aborted();
      if (e && e.status === 404) {
        free();
        return null;
      }
      if (e && e.status === 401) throw e;
      if (onLost) onLost(e && e.status ? NOT_ANSWERED : LOST);
      await pause(wait, signal);
      continue;
    }
    free();
    if (onBack) onBack();
    if ((job.op && job.op !== step.op) || (job.project && job.project !== step.project)) return null;
    return job;
  }
}
