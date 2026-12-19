// @ts-check
// The world's own parts of the city's and the building's states (UB-11c; world-layout REQ-14, REQ-55, EDGE-14, EDGE-20, EDGE-37): the line that stands
// with the twin list when the browser cannot draw the picture, and the city's empty card with the service's start line and Copy. The bands (the service
// unreachable, not accepted, the stored layout, an unknown project) are the follow bar's place and not drawn here; the twin list is world-twin.js.

import { h } from "../dom.js";
import { WORLD_WORDS } from "./world-marks.js";

/**
 * The picture cannot be drawn: the line, and under it the twin list, shown whole (it holds every project or every agent and place).
 * @param {"city" | "office"} where
 * @param {HTMLElement} twin the element of a twin list made with `clipped: false`
 * @returns {HTMLElement}
 */
export function canvasFallback(where, twin) {
  const line = where === "city" ? WORLD_WORDS.cityFallback : WORLD_WORDS.officeFallback;
  return h("div", { class: "wb-blk wb-blk-wp-fb" }, h("p", { class: "pui-card wb-blk-wp-fbline", role: "status", text: line }), twin);
}

/**
 * The city with no project: the sentence, the service's start line and Copy (no guide is drawn). The block copies nothing itself: Copy calls `onCopy` with
 * the line.
 * @param {{ command: string, onCopy: (command: string) => void }} props
 * @returns {HTMLElement}
 */
export function noProjectCard({ command, onCopy }) {
  const copy = h("button", { type: "button", class: "pui-btn pui-outline pui-surface wb-blk-wp-copy", "aria-label": "Copy: start the service", text: "Copy" });
  copy.addEventListener("click", () => onCopy(command));
  return h("div", { class: "wb-blk pui-card wb-blk-wp-noproj", role: "status" },
    h("p", { text: WORLD_WORDS.noProject }),
    h("div", { class: "wb-blk-wp-cmd" }, h("code", { class: "wb-blk-t-code wb-blk-wp-cmd-code", text: command }), copy));
}
