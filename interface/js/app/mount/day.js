// @ts-check
// The mount of SCREEN-28, the decisions agents took on one day (`#/p/<id>/agent-decisions/<day>`), opened from the feed's day summary line (FLOW-34).
// It holds the day's activity summary read (`activity-summary`, G-25), the runtime's clock (`clock`, G-6: the times in the runtime's zone) and the read
// of each decision the summary names (`pending-item`, the one its card makes, so opening an item asks nothing again), through the read cache, and lets
// them go when the route moves to another day or closes. The list stands in the drawer (`models/day.js`); why it cannot be drawn is what every panel says
// (`models/panel-state.js`), in the list's own frame, with Try again reading the summary again. An item opens its decision's card with "Back to the day's decisions" (activity
// REQ-64), and takes the focus into it; coming back gives it to the list. Close and Escape go back to the building.

import { createScreen } from "../../screens/day_decisions.js";
import { dayHash } from "../routes.js";
import { openCard } from "./card.js";
import { dayOf, decisionsOf } from "../models/day.js";
import { createFollow } from "../waiting.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../reads.js").ReadHandle} ReadHandle
 */

/** The name a card opened from the day's list goes back to ("Back to the day's decisions", activity REQ-64). */
export const OPENER_NAME = "the day's decisions";

/** Kept across mounts: the list an item's press left takes the focus again when the person comes back to it. */
const follow = createFollow();

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  let closing = false;
  /** @type {{ key: string, summary: ReadHandle, clock: ReadHandle | null, items: Map<number, ReadHandle> } | null} the reads of the day shown */
  let held = null;

  const screen = createScreen({
    layout: first.layout, agentLook: first.agentLook, ...(first.frame ? { frame: first.frame } : {}),
    handlers: { day: { onClose: () => close(), onOpenItem: (id) => open(id), onRetry: () => held?.summary.reload() } },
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
    follow.press(ctx.frame, `${project}/${day}`);
    openCard(ctx, project, id, { name: OPENER_NAME, hash: dayHash(project, day) });
  }

  function release() {
    if (!held) return;
    held.summary.release();
    if (held.clock) held.clock.release();
    for (const handle of held.items.values()) handle.release();
    held = null;
  }

  /** Hold the reads of the route's day, and the read of each decision its summary names. @param {MountContext} c */
  function hold(c) {
    const { project, day } = c.route;
    const key = project && day ? `${project}\n${day}` : "";
    if (held && held.key !== key) release();
    if (!key || !project || !day || typeof c.api.activitySummary !== "function") return;
    if (!held) {
      held = {
        key, summary: c.reads.use({ project, read: "activity-summary" }, c.api.activitySummary, project, day),
        clock: typeof c.api.clock === "function" ? c.reads.use({ project: null, read: "clock" }, c.api.clock) : null, items: new Map(),
      };
    }
    const wanted = new Set(decisionsOf(held.summary.state().value));
    for (const [id, handle] of held.items) if (!wanted.has(id)) { handle.release(); held.items.delete(id); }
    for (const id of wanted) {
      if (!held.items.has(id) && typeof c.api.pendingItem === "function") held.items.set(id, c.reads.use({ project, read: "pending-item" }, c.api.pendingItem, project, id));
    }
  }

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    const day = next.route.day;
    hold(next);
    if (!day) { screen.set({ day: null }); return; }
    /** @type {Record<string, import("../models/day.js").ReadState | null>} */
    const items = {};
    if (held) for (const [id, handle] of held.items) items[String(id)] = handle.state();
    const clock = held && held.clock ? held.clock.state().value : null;
    // no zone, no time: the rows stay, and get theirs when the clock is read
    const offset = clock && typeof clock === "object" && "offset_minutes" in clock ? Number(/** @type {any} */ (clock).offset_minutes) || 0 : null;
    // a client with no summary read is a service without the route: the list says so (decision Q-1)
    const none = { value: undefined, error: { status: 404, word: "not_found", message: "" }, loaded: true };
    const view = dayOf(day, { summary: held ? held.summary.state() : none, items, offset, service: ctx.service });
    screen.set({ day: view });
    follow.drawn(next.frame, `${next.route.project}/${day}`);
  }

  update(first);

  return {
    update,
    dispose() {
      release();
      screen.set({ day: null });
      screen.dispose();
      follow.disposed();
    },
  };
}
