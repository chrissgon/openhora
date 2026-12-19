// @ts-check
// The Replay tab (UB-12): the feed panel's third tab, always shown after Feed and Team, with the clock icon before its word; selecting it opens today's
// replay with the tab selected. The tab list, its arrow keys and the panel are the feed panel's (UB-05); this module draws the one tab, the "Replay HH:MM"
// badge and the tint over the world, and names the key the screen listens for (L opens the replay, Esc ends it).

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { WORDS, hhmm } from "./replay-model.js";

/**
 * The Replay tab, a `role="tab"` button in the tabs' link style. `controls` is the id of the tab panel it shows.
 * @param {{ onSelect: () => void, controls?: string }} handlers
 */
export function createReplayTab({ onSelect, controls }) {
  const el = h("button", { type: "button", role: "tab", class: "wb-blk pui-btn pui-link pui-surface wb-blk-rp-tab", "aria-selected": "false", "aria-controls": controls, tabindex: "-1" },
    icon("clock", 16), WORDS.tab);
  el.addEventListener("click", () => onSelect());
  /** A selected tab is the tab list's one tab stop (the arrow keys move between the tabs). @param {{ selected: boolean }} model */
  function set({ selected }) {
    el.setAttribute("aria-selected", selected ? "true" : "false");
    el.setAttribute("tabindex", selected ? "0" : "-1");
  }
  return { el, set };
}

/**
 * The key a key press asks of the replay: "open" for L (opens the replay with the Replay tab selected), "back" for Escape (ends it, as "Back to live"),
 * only outside a text field and with no Control, Meta or Alt. A part that handles Escape itself (a tooltip, the Agents filter) stops it first.
 * @param {{ key: string, ctrlKey?: boolean, metaKey?: boolean, altKey?: boolean, target?: unknown }} event
 * @returns {"open" | "back" | null}
 */
export function replayKeyOf(event) {
  if (event.ctrlKey || event.metaKey || event.altKey) return null;
  const target = /** @type {{ tagName?: string, isContentEditable?: boolean } | null | undefined} */ (event.target);
  const tag = target && typeof target.tagName === "string" ? target.tagName.toUpperCase() : "";
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (target && target.isContentEditable)) return null;
  if (event.key === "l" || event.key === "L") return "open";
  if (event.key === "Escape") return "back";
  return null;
}

/**
 * The "Replay HH:MM" badge: the library's solid theme badge with the clock icon before its words; a mode, not a state.
 * @param {number} minute
 */
export function replayBadge(minute) {
  return h("span", { class: "wb-blk pui-badge pui-solid pui-theme wb-blk-rp-badge" }, icon("clock", 12), `${WORDS.tab} ${hhmm(minute)}`);
}

/** The tint over the world while a replay is on: the theme colour at 16 %, over the world only, never over a panel or a live signal. */
export function replayTint() {
  return h("div", { class: "wb-blk wb-blk-rp-tint", "aria-hidden": "true" });
}
