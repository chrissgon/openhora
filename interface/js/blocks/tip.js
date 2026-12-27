// @ts-check
// The one tooltip of every value cut with an ellipsis (UB-10): a table cell, a timeline target, any cut text. The value is cut by its stylesheet; its whole
// text shows in the library's tooltip, a bubble above the value (below it when there is no room) with an arrow. It opens on hover after a short delay and
// on keyboard focus, stays while the pointer is over the value or the bubble, closes on Escape, pointer out or blur, is named by aria-describedby, appears
// only when the value is actually cut, and a tap on a touch screen shows it. A cut value that is not a link or a button takes the focus (tabindex 0) once
// `refreshCuts` has seen it cut. The module sends nothing and stores nothing.

import { h } from "../dom.js";

/** The short delay before a hover opens the tooltip, in milliseconds (assumed: the docs say "a short delay"). */
export const TIP_DELAY = 400;
/** How long the pointer may take to cross the 8 px gap between the value and its bubble before the bubble closes, in milliseconds. */
const CROSS_DELAY = 120;

let counter = 0;

/** @typedef {string | { text: string, muted?: boolean, strong?: boolean }} Part */
/** @typedef {"s" | "m" | "l"} CutSize */

/** The plain text of some parts, as the tooltip and a screen reader read it. @param {Part[]} parts */
export function partsText(parts) {
  return parts.map((p) => (typeof p === "string" ? p : p.text)).join("");
}

/** @param {Part} part */
function partNode(part) {
  if (typeof part === "string") return part;
  if (part.strong) return h("b", { text: part.text });
  return h("span", { class: part.muted ? "wb-blk-t-muted" : undefined, text: part.text });
}

/**
 * Whether a value is cut: its content is wider than its box. A node that reports no sizes (it is not laid out) counts as cut, so a still drawing shows it.
 * @param {HTMLElement} value
 */
export function isCut(value) {
  const sw = /** @type {number | undefined} */ (value.scrollWidth);
  const cw = /** @type {number | undefined} */ (value.clientWidth);
  if (typeof sw !== "number" || typeof cw !== "number") return true;
  return sw > cw + 0.5;
}

/**
 * A value cut with an ellipsis at a size of the scale (s 88 px, m 140 px, l 200 px, or `fill` to take the width it is given), with its tooltip.
 * @param {Part[] | string} content
 * @param {{ size?: CutSize | "fill", code?: boolean, place?: "above" | "below", extra?: string }} [opts]
 * @returns {HTMLElement} the host: the value and its bubble
 */
export function cutValue(content, { size = "m", code = false, place = "above", extra = "" } = {}) {
  const parts = typeof content === "string" ? [content] : content;
  const cls = ["wb-blk-cut", size === "fill" ? "" : `wb-blk-cut-${size}`, code ? "wb-blk-t-code" : "", "wb-blk-tipcell", extra].filter(Boolean).join(" ");
  const value = h("span", { class: cls }, ...parts.map(partNode));
  return withTip(value, partsText(parts), { place });
}

/**
 * Wraps `value` in a host with its tooltip, the whole of `text`. The bubble is placed by the page (fixed, at the value) when it opens live; `openTip` draws
 * it open and in the flow of its host, for a still picture.
 * @param {HTMLElement} value
 * @param {string} text
 * @param {{ place?: "above" | "below" }} [opts]
 * @returns {HTMLElement}
 */
export function withTip(value, text, { place = "above" } = {}) {
  counter += 1;
  const id = `wb-blk-tip-${counter}`;
  const tip = h("span", { class: `pui-tooltip wb-blk-tip is-${place}`, role: "tooltip", id, "data-place": place, hidden: true, text });
  value.setAttribute("aria-describedby", id);
  if (value.getAttribute("data-key") === null) value.setAttribute("data-key", `cut ${text}`);   // it takes the focus: it is the value it shows
  const host = h("span", { class: "wb-blk-tip-host" }, value, tip);
  /** @type {ReturnType<typeof setTimeout> | null} */
  let timer = null;
  const wait = (/** @type {() => void} */ fn, /** @type {number} */ ms) => { if (timer) clearTimeout(timer); timer = setTimeout(() => { timer = null; fn(); }, ms); };
  const stop = () => { if (timer) clearTimeout(timer); timer = null; };
  const hide = () => { stop(); hideTip(host); };

  host.addEventListener("mouseenter", () => { if (tip.hidden) wait(() => showTip(host), TIP_DELAY); else stop(); });
  host.addEventListener("mouseleave", () => { if (document.activeElement !== value) wait(() => hideTip(host), CROSS_DELAY); });
  value.addEventListener("focus", () => { stop(); showTip(host); });
  value.addEventListener("blur", hide);
  value.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key === "Escape" && !tip.hidden) { hide(); event.stopPropagation(); }
  });
  // on a touch screen a tap (or the end of a long press) shows it; the next tap elsewhere takes the focus and closes it
  value.addEventListener("pointerup", (/** @type {PointerEvent} */ event) => { if (event.pointerType === "touch") { stop(); showTip(host); } });
  return host;
}

/** @param {HTMLElement} host */
function partsOf(host) {
  const value = /** @type {HTMLElement} */ (host.children[0]);
  const tip = /** @type {HTMLElement} */ (host.querySelector(".wb-blk-tip"));
  return { value, tip };
}

/** Closes every bubble that is open live when the page scrolls or resizes: a fixed bubble would no longer sit at its value. */
/** @type {Set<HTMLElement>} */
const openLive = new Set();
let watching = false;
function watchPage() {
  if (watching || typeof window === "undefined" || typeof window.addEventListener !== "function") return;
  watching = true;
  const closeAll = () => { for (const host of [...openLive]) hideTip(host); };
  window.addEventListener("scroll", closeAll, true);
  window.addEventListener("resize", closeAll);
}

/**
 * Opens the bubble live, placed at its value with the page's position properties: above it, or below when there is no room above. Nothing opens when the
 * value is not cut.
 * @param {HTMLElement} host
 */
export function showTip(host) {
  const { value, tip } = partsOf(host);
  if (!isCut(value)) return;
  tip.classList.remove("is-still");
  tip.hidden = false;
  if (typeof value.getBoundingClientRect === "function") {
    const at = value.getBoundingClientRect();
    const height = typeof tip.getBoundingClientRect === "function" ? tip.getBoundingClientRect().height : 0;
    const below = tip.getAttribute("data-place") === "below" || at.top < height + 16;   // the place asked for, or below when there is no room above
    tip.classList.toggle("is-above", !below);
    tip.classList.toggle("is-below", below);
    tip.style.setProperty("--wb-x", `${Math.round(at.left)}px`);
    tip.style.setProperty("--wb-y", `${Math.round(below ? at.bottom : at.top)}px`);
  }
  openLive.add(host);
  watchPage();
}

/** @param {HTMLElement} host */
export function hideTip(host) {
  const { tip } = partsOf(host);
  tip.hidden = true;
  openLive.delete(host);
}

/**
 * Draws the bubble open in the flow of its host, above or below its value, for a still picture (the gallery's hover and focus states).
 * @param {HTMLElement} host
 * @param {"above" | "below"} [place]
 */
export function openTip(host, place = "above") {
  const { tip } = partsOf(host);
  tip.classList.add("is-still");
  tip.classList.toggle("is-above", place === "above");
  tip.classList.toggle("is-below", place === "below");
  tip.hidden = false;
}

/**
 * Gives each cut value under `root` the keyboard focus (tabindex 0), and takes it from a value that is not cut: only a cut value has a tooltip to show.
 * A screen calls it after it draws and when the width changes.
 * @param {HTMLElement} root
 */
export function refreshCuts(root) {
  const values = /** @type {HTMLElement[]} */ ([...root.querySelectorAll(".wb-blk-tipcell")]);
  for (const value of values) {
    if (isCut(value)) value.setAttribute("tabindex", "0"); else value.removeAttribute("tabindex");
  }
}
