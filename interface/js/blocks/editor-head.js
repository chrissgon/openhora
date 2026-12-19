// @ts-check
// The left list's header while the editor is open (UB-14): "Back to the city", then the tabs Rooms, Places and Edit (the third, with the pencil, only
// while the editor is open). The counters, the search and the filters of the list are not drawn here. One tab is in the Tab order (the selected one);
// the arrow keys, Home and End move between the tabs and select them. It opens no route: each control calls its handler.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";

/** @typedef {"rooms" | "places" | "edit"} TabKey */

/** The tabs, in order. */
export const EDITOR_TABS = Object.freeze([
  Object.freeze({ key: /** @type {TabKey} */ ("rooms"), label: "Rooms" }),
  Object.freeze({ key: /** @type {TabKey} */ ("places"), label: "Places" }),
  Object.freeze({ key: /** @type {TabKey} */ ("edit"), label: "Edit" }),
]);

/**
 * @param {{ onBack: () => void, onTab: (key: TabKey) => void, panelId?: string }} options `panelId` is the id of the Edit tab's panel (aria-controls)
 */
export function createEditorHead({ onBack, onTab, panelId }) {
  const back = h("button", { type: "button", class: "pui-btn pui-link pui-surface wb-blk-ed-back" }, icon("arrow-left", 16), h("span", { text: "Back to the city" }));
  back.addEventListener("click", () => onBack());
  const tabs = EDITOR_TABS.map((tab) => {
    const button = h("button", { type: "button", role: "tab", class: "pui-btn pui-link pui-surface wb-blk-ed-tab", "aria-selected": "false", tabindex: "-1" },
      tab.key === "edit" ? icon("pencil", 16) : null, tab.label);
    if (tab.key === "edit" && panelId) button.setAttribute("aria-controls", panelId);
    button.addEventListener("click", () => onTab(tab.key));
    return button;
  });
  const list = h("div", { class: "wb-blk-ed-tabs", role: "tablist", "aria-label": "Rooms, places and the editor" }, ...tabs);
  list.addEventListener("keydown", (/** @type {{ key: string, preventDefault: () => void }} */ event) => {
    const at = Math.max(0, tabs.findIndex((t) => t.getAttribute("aria-selected") === "true"));
    let next;
    if (event.key === "ArrowRight") next = (at + 1) % tabs.length;
    else if (event.key === "ArrowLeft") next = (at - 1 + tabs.length) % tabs.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = tabs.length - 1;
    else return;
    event.preventDefault();
    select(EDITOR_TABS[next].key);
    tabs[next].focus();
    onTab(EDITOR_TABS[next].key);
  });
  const el = h("div", { class: "pui-card-header wb-blk-ed-head" }, back, list);

  /** @param {TabKey} key */
  function select(key) {
    tabs.forEach((button, i) => {
      const on = EDITOR_TABS[i].key === key;
      button.setAttribute("aria-selected", String(on));
      button.setAttribute("tabindex", on ? "0" : "-1");
    });
  }

  /** @param {{ selected: TabKey, disabled?: boolean }} model */
  function set({ selected, disabled = false }) {
    select(selected);
    for (const node of [back, ...tabs]) {
      /** @type {HTMLButtonElement} */ (node).disabled = disabled;
      if (disabled) node.setAttribute("disabled", ""); else node.removeAttribute("disabled");
    }
  }
  set({ selected: "edit" });
  return { el, set, back, tabs };
}
