// @ts-check
// The model of SCREEN-28, the decisions agents took on one day (`#/p/<id>/agent-decisions/<day>`, the block `blocks/day-decisions.js` through the
// screen `screens/day_decisions.js`). Pure: no document, no client.
//
// The day's list is the activity summary read (`GET …/activity/summary`, gap G-25 of the interface plan: the decisions agents resolved, under a
// delegation or by a peer review), which the service does not have yet: it needs the store's migrations 33 and 28 (the plan's section 5, group C).
// Until it lands the list draws its block's error state, never invented data (D-4 of the plan). The switch package of G-25 gives this model the
// answer and its shape.

/**
 * @typedef {import("../../screens/day_decisions.js").DayView} DayView
 */

/** The one sentence a part with no read yet draws (decision Q-1 of the interface plan), with no command. */
export const NEWER = "This needs a newer openhora service.";

/** Whether the service has the activity summary read (G-25). Its switch package turns this on with the read. */
export const SUMMARY_READ = false;

/**
 * The day's view for the route's day: its block's error state while the service has no activity summary read, whose sentence the mount replaces
 * with `NEWER` (the block has no state of its own for a read the service does not have).
 * @param {string} day the route's day (`YYYY-MM-DD`, checked by `routes.js`)
 * @returns {DayView}
 */
export function dayOf(day) {
  return { state: "error", day };
}
