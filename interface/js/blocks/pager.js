// @ts-check
// The compact foot of a table that pages (UB-10): at the left "Per page" with its small select (25, 50, 100) and the range "<a>–<b> of <m>"; at the right
// "Previous page", the numbered pages (at most 5 slots, an ellipsis for a gap) and "Next page". The current page is the soft theme button with
// aria-current. Busy: the spinner and "Loading page <n>...", the controls disabled. It draws and calls its handlers; changing the rows per page is the
// screen's, which goes back to page 1.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { syncChildren, keepFocus } from "./children.js";
import { spinner } from "./spinner.js";

/** The choices of rows per page; 50 by default. */
export const PER_PAGE = Object.freeze([25, 50, 100]);

/** "1,234": a count with a comma between thousands. @param {number} n */
function grouped(n) {
  return String(Math.trunc(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

/**
 * The number of pages of `total` rows at `perPage` a page; at least 1.
 * @param {number} total
 * @param {number} perPage
 */
export function pageCount(total, perPage) {
  return Math.max(1, Math.ceil(Math.max(0, total) / Math.max(1, perPage)));
}

/**
 * The slots of the pager: every page when there are 5 or fewer; else the first, the current and the last, with a gap where pages are left out.
 * @param {number} page
 * @param {number} pages
 * @returns {(number | "gap")[]}
 */
export function pageSlots(page, pages) {
  if (pages <= 5) return Array.from({ length: pages }, (_, i) => i + 1);
  const shown = [...new Set([1, Math.min(Math.max(1, page), pages), pages])].sort((a, b) => a - b);
  /** @type {(number | "gap")[]} */
  const slots = [];
  shown.forEach((n, i) => {
    if (i > 0 && n - shown[i - 1] > 1) slots.push("gap");
    slots.push(n);
  });
  return slots;
}

/**
 * "51–100 of 183": the rows the page shows, of all of them.
 * @param {number} page
 * @param {number} perPage
 * @param {number} total
 */
export function rangeText(page, perPage, total) {
  if (total <= 0) return "0 of 0";
  const from = (page - 1) * perPage + 1;
  const to = Math.min(page * perPage, total);
  return `${grouped(from)}–${grouped(to)} of ${grouped(total)}`;
}

/**
 * @param {{ label: string, onPage: (page: number) => void, onPerPage: (perPage: number) => void }} handlers `label`: the pager's name, as "Pages of runs"
 */
export function createPager({ label, onPage, onPerPage }) {
  const select = /** @type {HTMLSelectElement} */ (h("select", { class: "pui-input wb-blk-select-sm wb-blk-edge", "aria-label": "Per page", "data-key": "per page" },
    ...PER_PAGE.map((n) => h("option", { value: String(n), text: String(n) }))));
  select.addEventListener("change", () => onPerPage(Number(select.value)));
  const count = h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-pager-count" });
  const left = h("div", { class: "wb-blk-pager-left" }, h("span", { class: "wb-blk-rpp" }, h("span", { class: "wb-blk-t-small wb-blk-t-muted", "aria-hidden": "true", text: "Per page" }), select), count);
  const buttons = h("div", { class: "wb-blk-pager-btns" });
  const el = h("nav", { class: "wb-blk wb-blk-pager", "aria-label": label }, left, buttons);

  /**
   * @param {string} name
   * @param {Node | string} content
   * @param {{ current?: boolean, disabled?: boolean, go: number }} opts
   */
  function pageButton(name, content, { current = false, disabled = false, go }) {
    const button = h("button", {
      class: `pui-btn ${current ? "pui-soft pui-theme" : "pui-link pui-surface"} wb-blk-pg`, type: "button", "aria-label": name, "data-key": name, "aria-current": current ? "page" : undefined, disabled,
    }, content);
    button.addEventListener("click", () => { if (!current) onPage(go); });
    return button;
  }

  /**
   * @param {{ page: number, perPage: number, total: number, busy?: boolean }} model `busy`: the page `page` is being read
   */
  function set({ page, perPage, total, busy = false }) {
    const pages = pageCount(total, perPage);
    select.value = String(perPage);
    const options = /** @type {HTMLOptionElement[]} */ ([...select.querySelectorAll("option")]);
    for (const option of options) {
      if (option.getAttribute("value") === String(perPage)) option.setAttribute("selected", ""); else option.removeAttribute("selected");
    }
    if (busy) { el.setAttribute("aria-busy", "true"); select.setAttribute("disabled", ""); } else { el.removeAttribute("aria-busy"); select.removeAttribute("disabled"); }
    syncChildren(count, busy ? [spinner(12), h("span", { text: `Loading page ${page}...` })] : [h("span", { text: rangeText(page, perPage, total) })]);
    const slots = pageSlots(page, pages).map((slot) => (slot === "gap"
      ? h("span", { class: "wb-blk-pager-gap", "aria-hidden": "true", text: "…" })
      : pageButton(`Page ${slot}`, String(slot), { current: slot === page, disabled: busy, go: slot })));
    keepFocus(buttons, () => syncChildren(buttons, [
      pageButton("Previous page", icon("chevron-left", 12), { disabled: busy || page <= 1, go: page - 1 }),
      ...slots,
      pageButton("Next page", icon("chevron-right", 12), { disabled: busy || page >= pages, go: page + 1 }),
    ]));
  }
  return { el, set };
}
