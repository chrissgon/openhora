// @ts-check
// The small parts of the long-form panel's "New routine" form (UB-18c): a choice of words, a small muted line and the row of the form's buttons. They
// own the blocks' classes the form draws with, so the mount that builds the form names none (test_interface_blocks.py). Each word is set as text.

import { h } from "../dom.js";

/**
 * A choice of words in the place panel's select style.
 * @param {string[]} words
 * @returns {HTMLSelectElement}
 */
export function wordSelect(words) {
  return /** @type {HTMLSelectElement} */ (h("select", { class: "pui-input wb-blk-pl-select" }, ...words.map((w) => h("option", { value: w, text: w }))));
}

/**
 * A small muted line of the form (a sentence that it was created, or why it cannot be here).
 * @param {string} text
 * @param {{ hidden?: boolean }} [options]
 * @returns {HTMLElement}
 */
export function formLine(text, options = {}) {
  return h("p", { class: "wb-blk-t-small wb-blk-t-muted", text, hidden: Boolean(options.hidden) });
}

/**
 * The row of the form's buttons.
 * @param {...HTMLElement} buttons
 * @returns {HTMLElement}
 */
export function formButtons(...buttons) {
  return h("div", { class: "wb-blk-actions wb-blk-pl-btns" }, ...buttons);
}
