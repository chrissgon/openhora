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
/** Said when the request that starts a step got no answer: the page asks the service for the press. */
export const UNKNOWN = "It is not known whether this started. Checking.";
/** Said when the service does not know the press: nothing runs for it, and it will not start (a service started again knows no press either). */
export const NOT_STARTED = "It did not start, or the service was started again. Look at the review before you start it again.";
/**
 * A step kept while its job runs. @typedef {{project: string, task: number, op: string, done: any[], press?: string, start: Promise<any>, job?: any}} Step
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

/** 128 bits for one press, in hex: the service keeps it with the job it starts, so that a start whose answer was lost can be asked for. */
export const newPress = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");

/** No answer to a request: it never reached the service, or its answer was lost, or could not be read. A refusal is an answer. */
const unanswered = (/** @type {any} */ e) => Boolean(e) && e.name !== "AbortError" && (!e.status || (e.status >= 200 && e.status < 300));

/**
 * Send a step's request and keep it until its job ends. A refusal lets go of it at once: nothing is running. A request with a press id that got no answer is no
 * refusal: the step is kept, with no job number yet, and `follow` asks for the press.
 * @param {string} key @param {Omit<Step, "start" | "job">} row @param {() => Promise<any>} call
 */
export async function begin(key, row, call) {
  const step = /** @type {Step} */ ({ ...row });      // `start` is set below, before the step is kept
  step.start = call().catch((/** @type {any} */ e) => {
    if (step.press && unanswered(e)) return {};
    if (steps.get(key) === step) steps.delete(key);
    throw e;
  });
  steps.set(key, step);
  step.job = (await step.start).job;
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
 * The job the press of a step started, asked until the service answers, slower each time; null when it does not know the press.
 * @param {any} api @param {Step} step
 * @param {{signal?: AbortSignal, onLost?: (line: string) => void, firstWait: number}} options
 */
async function jobOfPress(api, step, { signal, onLost, firstWait }) {
  if (onLost) onLost(UNKNOWN);
  for (let wait = firstWait; ; wait = Math.min(wait * 2, LONGEST_WAIT_MS)) {
    if (signal && signal.aborted) throw aborted();
    try {
      return (await api.pressJob(step.project, step.press, { signal })).job;
    } catch (/** @type {any} */ e) {
      if ((signal && signal.aborted) || (e && e.name === "AbortError")) throw aborted();
      if (e && e.status === 404) return null;
      if (e && e.status === 401) throw e;
      await pause(wait, signal);
    }
  }
}

/**
 * The ended job of the kept step, or null when the service does not know it (or answers with another step's). Only those two let go of the step: any other failure to
 * ask keeps it, calls `onLost` with what to say and asks again, slower each time; the next good answer calls `onBack`. A lost sign-in (401) is thrown, the step kept:
 * the page asks for the token again. An abort (the dialog closed) stops the asking and keeps the step. A step whose start got no answer is first asked for by its press:
 * `{notStarted: true}` when the service does not know it.
 * @param {any} api @param {string} key @param {Step} step
 * @param {{signal?: AbortSignal, every?: number, onLost?: (line: string) => void, onBack?: () => void, firstWait?: number}} [options]
 */
export async function follow(api, key, step, { signal, every, onLost, onBack, firstWait = FIRST_WAIT_MS } = {}) {
  if (step.job === undefined) step.job = (await step.start).job;
  const free = () => { if (steps.get(key) === step) steps.delete(key); };
  if (step.job === undefined && step.press) {
    const found = await jobOfPress(api, step, { signal, onLost, firstWait });
    if (found === null) {
      free();
      return { notStarted: true };
    }
    step.job = found;
    if (onBack) onBack();
  }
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
