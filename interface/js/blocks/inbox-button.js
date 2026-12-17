// @ts-check
// The inbox button of the top bar (UB-01): the inbox icon with the count of decisions waiting, a ring while loading, enabled at 0.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";

/**
 * @param {{ onOpen: () => void, controls?: string }} options `controls` is the id of the drawer the button opens (aria-controls), when the screen has one
 */
export function createInboxButton({ onOpen, controls }) {
  const el = h("button", { class: "pui-btn pui-link pui-muted wb-blk-inbox", type: "button", "aria-expanded": "false" });
  if (controls) el.setAttribute("aria-controls", controls);
  el.addEventListener("click", () => onOpen());

  /** @param {{ state: "ready" | "loading", count: number }} model */
  function set({ state, count }) {
    let label;
    if (state === "loading") label = "Waiting for you, loading";
    else if (count === 0) label = "Waiting for you, nothing waits";
    else label = `Waiting for you, ${count} decision${count === 1 ? "" : "s"}`;
    el.setAttribute("aria-label", label);
    el.setAttribute("title", label);
    if (state === "loading") el.setAttribute("aria-busy", "true"); else el.removeAttribute("aria-busy");
    // decided by the maintainer on 2026-12-17: the button stays enabled at 0 (it opens the drawer's empty state)
    /** @type {(HTMLElement)[]} */
    const inner = [icon("inbox", 16)];
    if (state === "loading") inner.push(h("span", { class: "wb-blk-inbox-ring", "aria-hidden": "true" }));
    else if (count >= 1) inner.push(h("span", { class: "wb-blk-inbox-count", "aria-hidden": "true", text: String(count) }));
    el.replaceChildren(h("span", { class: "wb-blk-inbox-i" }, ...inner));
  }

  /** @param {boolean} open */
  function setExpanded(open) {
    el.setAttribute("aria-expanded", String(open));
  }
  return { el, set, setExpanded };
}
