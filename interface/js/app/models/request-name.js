// @ts-check
// Which request a decision is for, by what `status` holds: a plan's `task_id` is the request's own id, every other kind's is a task listed under
// its request (`status.requests[].tasks`). Pure. Null when the status is not read or does not hold it: the page then names no request.

/** @param {unknown} value @returns {value is Record<string, any>} */
const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);

/**
 * The request of a decision's `task_id`, or null.
 * @param {unknown} status the answer of `GET …/status`, or null while not read
 * @param {unknown} taskId
 * @returns {{ id: number, title: string } | null}
 */
export function requestNameOf(status, taskId) {
  if (typeof taskId !== "number" || !isObject(status) || !Array.isArray(status.requests)) return null;
  const found = status.requests.find((r) => isObject(r) && (r.id === taskId || (Array.isArray(r.tasks) && r.tasks.some((t) => isObject(t) && t.id === taskId))));
  return found && typeof found.id === "number" && typeof found.title === "string" && found.title ? { id: found.id, title: found.title } : null;
}

/**
 * The line that names it, or null.
 * @param {unknown} status @param {unknown} taskId
 */
export function requestLineOf(status, taskId) {
  const request = requestNameOf(status, taskId);
  return request ? `For request #${request.id}: ${request.title}` : null;
}
