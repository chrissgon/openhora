// @ts-check
// The spinner (16 or 12 px) and the loading line (a spinner and one line of text) of the interface blocks (UB-00).

import { h } from "../dom.js";

/**
 * A ring with a theme-coloured arc that turns; decorative, the text beside it is its name.
 * @param {12 | 16} [size]
 * @returns {HTMLSpanElement}
 */
export function spinner(size = 16) {
  if (size !== 16 && size !== 12) throw new Error("a spinner is 16 or 12 px");
  return /** @type {HTMLSpanElement} */ (h("span", { class: size === 12 ? "wb-blk-spin wb-blk-spin-12" : "wb-blk-spin", "aria-hidden": "true" }));
}

/**
 * A spinner and one line, announced as a status.
 * @param {string} text
 * @returns {HTMLDivElement}
 */
export function loadingLine(text) {
  return /** @type {HTMLDivElement} */ (h("div", { class: "wb-blk-loading", role: "status" }, spinner(16), h("span", { text })));
}
