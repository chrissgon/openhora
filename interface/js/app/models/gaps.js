// @ts-check
// What the page reads as "the service does not have this yet" (the plan's Q-1: one sentence, no command), in one place.
// The real service answers a path it does not know with 404 not_found and its default sentence, and a path it knows with another method with
// 405 method (runtime/service.py WORDS, `_error`). A 404 with a sentence of its own ("no such project", "no such chain") is a failure, not a gap.

/** The sentence the service gives an unknown route (runtime/service.py WORDS["not_found"]). */
export const NO_ROUTE = "no such route, project or file";

/**
 * Whether an error is a route the service does not have: a 404 with no sentence of its own, its word as its sentence, or the service's default
 * sentence; or a 405 `method` (the path exists for another method only).
 * @param {{ status?: unknown, word?: unknown, message?: unknown } | null | undefined} error
 * @returns {boolean}
 */
export function routeMissing(error) {
  if (!error || typeof error !== "object") return false;
  if (error.status === 405) return error.word === "method";
  if (error.status !== 404) return false;
  const message = typeof error.message === "string" ? error.message : "";
  return !message || message === error.word || message === NO_ROUTE;
}

/** The two sentences the store gives, with 409, for a task or a decision it does not hold (providers/store/sqlite.py). */
const NOT_HELD = /^no (task|pending decision) \d+$/;

/**
 * Whether an error says that the thing asked for is not there: a 404 with a sentence of its own (not a missing route), or a 409 whose whole message
 * is one of the store's two sentences.
 * @param {{ status?: unknown, word?: unknown, message?: unknown } | null | undefined} error
 * @returns {boolean}
 */
export function notHeld(error) {
  if (!error || typeof error !== "object") return false;
  if (error.status === 404) return !routeMissing(error);
  return error.status === 409 && typeof error.message === "string" && NOT_HELD.test(error.message);
}

/**
 * Whether the page may read and write the threads of G-32 (the team channel and every agent's own thread but the planning agent's). Only a client
 * that says so with a function `threadsOpen` returning exactly `true` opens them; a client that does not say (a test's stand-in, a Proxy that answers
 * every name) keeps them closed.
 * @param {unknown} api the client the mount was given (`ctx.api`)
 * @returns {boolean}
 */
export function threadsOpen(api) {
  if (!api || typeof api !== "object") return false;
  if (!("threadsOpen" in api)) return false;
  const fn = /** @type {{ threadsOpen?: unknown }} */ (api).threadsOpen;
  return typeof fn === "function" && fn() === true;
}
