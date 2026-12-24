// @ts-check
// The world's own parts of the city's and the building's states (UB-11c; world-layout REQ-14, REQ-55, EDGE-14, EDGE-20, EDGE-37): the line that stands
// with the twin list when the browser cannot draw the picture, and the city's empty card with the service's start line and its Copy field (copy.js).
// The bands (the stored layout, an unknown project) are the follow bar's place and not drawn here (the service unreachable and the project not accepted are
// the terminal toast, blocks/toasts.js); the twin list
// is world-twin.js.

import { h } from "../dom.js";
import { createCopyField } from "./copy.js";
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
 * The city with no project: the sentence, the service's start line and its Copy field (UB-09's: Copy reads Copied for 2 seconds, and a line says so when
 * the browser refuses the copy). No guide is drawn. `copy` and `later` replace the clipboard and the timer (the tests, the gallery).
 * @param {{ command: string, copy?: import("./copy.js").Copier, later?: import("./copy.js").Later }} props
 * @returns {HTMLElement}
 */
export function noProjectCard({ command, copy, later }) {
  const field = createCopyField({ command, name: "Copy: start the service", ...(copy ? { copy } : {}), ...(later ? { later } : {}) });
  return h("div", { class: "wb-blk pui-card wb-blk-wp-noproj", role: "status" }, h("p", { text: WORLD_WORDS.noProject }), field.el);
}
