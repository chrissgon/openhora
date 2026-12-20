// @ts-check
// The model of SCREEN-28, the decisions agents took on one day (`#/p/<id>/agent-decisions/<day>`, the block `blocks/day-decisions.js` through the
// screen `screens/day_decisions.js`). Pure: no document, no client.
//
// The day's list is the activity summary read (`GET …/activity/summary?day=<day>`, gap G-25 of the interface plan; activity REQ-45): the reviews
// approved between agents, and the decisions taken under a delegation past the first 10 of the day (the first 10 are feed lines of their own). An item's
// kind and title are its decision's (`GET …/pending/{id}`, the read its card makes too, so opening the card asks nothing again); a decision whose read
// failed is named by its number alone, never by an invented title. A 404 with no sentence of its own is a service without the read: the list draws its
// error state with `NEWER` (decision Q-1), any other failure the block's own sentence.

/**
 * @typedef {import("../../screens/day_decisions.js").DayView} DayView
 * @typedef {import("../../blocks/task-detail-model.js").DayItem} DayItem
 * @typedef {{ status: number, word: string, message: string }} ReadError
 * @typedef {{ value: unknown, error: ReadError | null, loaded: boolean }} ReadState
 */

/** The one sentence a part with no read draws (decision Q-1 of the interface plan), with no command. */
export const NEWER = "This needs a newer openhora service.";

/** Whether the client has the activity summary read (G-25). Its mock answers until the service has the route. */
export const SUMMARY_READ = true;

/** Whether a read's error is a route the service does not have (a 404 with no sentence of its own). @param {ReadError | null | undefined} error */
export function missingRoute(error) {
  return Boolean(error && error.status === 404 && (!error.message || error.message === error.word));
}

/**
 * HH:MM of an ISO time in the runtime's zone (`offset` minutes east of UTC, the clock read's; 0 while it is not read).
 * @param {unknown} iso
 * @param {number} [offset]
 */
export function clockTime(iso, offset = 0) {
  const ms = typeof iso === "string" ? Date.parse(iso) : NaN;
  if (!Number.isFinite(ms)) return "";
  return new Date(ms + offset * 60000).toISOString().slice(11, 16);
}

/** @param {unknown} v @returns {v is Record<string, any>} */
const isObject = (v) => typeof v === "object" && v !== null && !Array.isArray(v);

/**
 * The decision ids the day's summary names, reviews first, in the read's order: the decisions whose own read gives each item its kind and title.
 * @param {unknown} summary the answer of `activity-summary`
 * @returns {number[]}
 */
export function decisionsOf(summary) {
  if (!isObject(summary)) return [];
  const ids = [...(Array.isArray(summary.reviews_approved) ? summary.reviews_approved : []), ...(Array.isArray(summary.delegated_beyond) ? summary.delegated_beyond : [])]
    .map((row) => (isObject(row) ? Number(row.decision) : NaN)).filter((n) => Number.isInteger(n) && n > 0);
  return [...new Set(ids)];
}

/**
 * The day's view for the route's day.
 * @param {string} day the route's day (`YYYY-MM-DD`, checked by `routes.js`)
 * @param {{ summary?: ReadState | null, items?: Record<string, ReadState | null>, offset?: number }} [reads] the summary read's state and each decision's
 * @returns {DayView & { error?: string }}
 */
export function dayOf(day, reads = {}) {
  const { summary = null, items = {}, offset = 0 } = reads;
  if (!summary || (!summary.loaded && !summary.error)) return { state: "loading", day };
  if (summary.error && !isObject(summary.value)) return { state: "error", day, error: missingRoute(summary.error) ? NEWER : "" };
  const answer = /** @type {Record<string, any>} */ (summary.value);
  const ids = decisionsOf(answer);
  if (ids.some((id) => { const s = items[String(id)]; return !s || (!s.loaded && !s.error); })) return { state: "loading", day };
  /** @param {number} id */
  const decision = (id) => { const s = items[String(id)]; return s && isObject(s.value) && !s.error ? /** @type {Record<string, any>} */ (s.value) : null; };
  /** @param {Record<string, any>} row @returns {DayItem} */
  const base = (row) => {
    const found = decision(Number(row.decision));
    return { id: Number(row.decision), kind: found ? String(found.kind || "") : "decision", title: found ? String(found.title || "") : `Decision ${row.decision}`,
      time: clockTime(row.at, offset) };
  };
  const reviews = (Array.isArray(answer.reviews_approved) ? answer.reviews_approved : []).filter(isObject)
    .map((row) => ({ ...base(row), task: `#${row.task}` }));
  const delegated = (Array.isArray(answer.delegated_beyond) ? answer.delegated_beyond : []).filter(isObject)
    .map((row) => ({ ...base(row), agent: String(row.resolving_agent || ""), delegation: String(row.delegation || "") }));
  return { state: "ready", day, reviews, delegated, delegatedTotal: Number(answer.delegated_total) || 0 };
}
