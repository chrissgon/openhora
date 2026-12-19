// @ts-check
// The mount of SCREEN-28, the decisions agents took on one day (`#/p/<id>/agent-decisions/<day>`), opened from the feed's day summary line (FLOW-34).
// The day's list needs the activity summary read, which the service does not have yet (G-25): the list stands in the drawer with its block's error state
// (`models/day.js`), saying "This needs a newer openhora service." (decision Q-1), and registers no read. An item, once the read lands, opens its decision's card with "Back to the day's decisions"
// (activity REQ-64); Close and Escape go back to the building.

import { createScreen } from "../../screens/day_decisions.js";
import { dayHash } from "../routes.js";
import { openCard } from "./card.js";
import { NEWER, SUMMARY_READ, dayOf } from "../models/day.js";

/** @typedef {import("./index.js").MountContext} MountContext */

/** The name a card opened from the day's list goes back to ("Back to the day's decisions", activity REQ-64). */
export const OPENER_NAME = "the day's decisions";

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  let closing = false;

  const screen = createScreen({
    layout: first.layout, agentLook: first.agentLook, ...(first.frame ? { frame: first.frame } : {}),
    handlers: { day: { onClose: () => close(), onOpenItem: (id) => open(id) } },
  });
  // the list's own Escape closes it: the shell does not close a second layer for the same press
  screen.list.el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => { if (event.key === "Escape") event.preventDefault(); });

  /** Close the list to its parent route, once. */
  function close() {
    if (closing) return;
    closing = true;
    ctx.close();
  }

  /** An item: its decision's card, with "Back to the day's decisions". @param {number} id */
  function open(id) {
    const { project, day } = ctx.route;
    if (!project || !day) return;
    openCard(ctx, project, id, { name: OPENER_NAME, hash: dayHash(project, day) });
  }

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    const day = next.route.day;
    screen.set({ day: day ? dayOf(day) : null });
    // no read yet (G-25): the block's error line says the one sentence of decision Q-1, not "The read failed."
    const line = SUMMARY_READ ? null : screen.list.el.querySelector(".wb-blk-note-text");
    if (line) line.textContent = NEWER;
  }

  update(first);

  return {
    update,
    dispose() {
      screen.set({ day: null });
    },
  };
}
