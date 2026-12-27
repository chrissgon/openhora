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

/** How long a Try again that is out stays quiet before it reads "Loading...". */
const SLOW = 300;
/** @type {WeakMap<() => unknown, HTMLElement[]>} by handler whose reads are out: every button drawn for it meanwhile */
const out = new WeakMap();

/** @param {HTMLElement} button */
const wordOf = (button) => button.querySelector("span") || button;

/**
 * A Try again that shows that it works: off from the press until what `onRetry` returns settled, and "Loading..." when that is slow. A handler that returns
 * nothing leaves the button as it was. A button drawn anew while the reads are out is born off, and comes back with the others.
 * @param {HTMLElement} button @param {(() => unknown) | undefined} onRetry
 */
export function heedRetry(button, onRetry) {
  if (!onRetry) return;
  if (button.getAttribute("data-key") === null) button.setAttribute("data-key", "again");      // its word changes while it reads
  const same = out.get(onRetry);
  if (same) {
    button.setAttribute("aria-disabled", "true");
    same.push(button);
  }
  button.addEventListener("click", () => {
    if (out.has(onRetry)) return;
    const answer = /** @type {any} */ (onRetry());
    if (!answer || typeof answer.then !== "function") return;
    const buttons = [button];
    out.set(onRetry, buttons);
    button.setAttribute("aria-disabled", "true");
    const before = wordOf(button).textContent;
    const late = setTimeout(() => { for (const each of buttons) wordOf(each).textContent = "Loading..."; }, SLOW);
    Promise.resolve(answer).catch(() => {}).finally(() => {
      clearTimeout(late);
      out.delete(onRetry);
      for (const each of buttons) {
        each.removeAttribute("aria-disabled");
        wordOf(each).textContent = before;
      }
    });
  });
}
