// @ts-check
// The project switcher of the top bar (UB-01): the name button, the swap button and the projects list, with the listbox's keys.

import { syncChildren } from "./children.js";
import { h } from "../dom.js";
import { icon } from "../frame/icons.js";

let counter = 0;

/**
 * @param {{ onSwap: () => void, onChoose: (id: string) => void, onAdd: () => void, onLeave: () => void }} handlers
 */
export function createProjectSwitcher({ onSwap, onChoose, onAdd, onLeave }) {
  counter += 1;
  const listId = `wb-blk-plist-${counter}`;
  /** @type {{ id: string, name: string }[]} */
  let projects = [];
  let selected = /** @type {string | null} */ (null);
  let active = 0;
  let opened = false;

  const nameButton = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-name-btn", type: "button", "aria-haspopup": "listbox", "aria-expanded": "false", "aria-controls": listId });
  const swapButton = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-icon-btn", type: "button", "aria-label": "Go to the next project", title: "Go to the next project" }, icon("arrow-left-right", 16));
  const box = h("div", { role: "listbox", "aria-label": "Projects", tabindex: "-1", id: listId });
  // decided by the maintainer on 2026-12-17: each action is a full-width option row under the divider, the icon then the word
  const add = h("button", { class: "wb-blk-opt wb-blk-foot-row", type: "button" }, icon("plus", 16), "Add");
  const leave = h("button", { class: "wb-blk-opt wb-blk-foot-row", type: "button" }, icon("log-out", 16), "Leave");
  const groupRow = h("div", { class: "pui-group-row" }, nameButton, swapButton);
  const list = h("div", { class: "wb-blk-panel wb-blk-plist", hidden: true }, box, h("div", { class: "wb-blk-plist-foot" }, add, leave));
  const el = h("div", { class: "wb-blk-switcher" });

  const options = () => /** @type {HTMLElement[]} */ ([...box.querySelectorAll("[role=option]")]);

  function mark() {
    options().forEach((o, i) => o.classList.toggle("is-active", i === active));
    const current = options()[active];
    if (current) box.setAttribute("aria-activedescendant", current.id); else box.removeAttribute("aria-activedescendant");
  }

  function draw() {
    nameButton.setAttribute("aria-expanded", String(opened));
    if (opened) list.removeAttribute("hidden"); else list.setAttribute("hidden", "");
  }

  function open() {
    opened = true;
    active = Math.max(0, projects.findIndex((p) => p.id === selected));
    draw();
    mark();
    box.focus({ preventScroll: true });
  }

  /** @param {boolean} [giveFocus] */
  function close(giveFocus = false) {
    opened = false;
    draw();
    if (giveFocus) nameButton.focus();
  }

  /** @param {string} id */
  function choose(id) {
    onChoose(id);
    close(true);
  }

  /** @param {{ key: string, preventDefault: () => void }} event */
  function onKey(event) {
    const last = projects.length - 1;
    if (event.key === "ArrowDown") active = Math.min(last, active + 1);
    else if (event.key === "ArrowUp") active = Math.max(0, active - 1);
    else if (event.key === "Home") active = 0;
    else if (event.key === "End") active = Math.max(0, last);
    else if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      if (projects[active]) choose(projects[active].id);
      return;
    } else if (event.key === "Escape") {
      event.preventDefault();
      close(true);
      return;
    } else if (event.key === "Tab") {
      close(false);
      return;
    } else return;
    event.preventDefault();
    mark();
  }

  nameButton.addEventListener("click", () => { if (opened) close(false); else open(); });
  swapButton.addEventListener("click", () => onSwap());
  box.addEventListener("keydown", onKey);
  add.addEventListener("click", () => onAdd());
  leave.addEventListener("click", () => onLeave());

  /** @param {{ id: string, name: string }[]} next @param {string | null} selectedId */
  function set(next, selectedId) {
    projects = next;
    selected = selectedId;
    const current = projects.find((p) => p.id === selected) || projects[0];
    const name = current ? current.name : "No project";
    nameButton.setAttribute("title", name);
    nameButton.replaceChildren(h("span", { class: "wb-blk-name-text", text: name }), icon("chevron-down", 16));
    box.replaceChildren(...projects.map((p, i) => {
      const option = h("div", { class: "wb-blk-opt", role: "option", id: `${listId}-${i}`, "aria-selected": String(p.id === selected) },
        p.id === selected ? icon("check", 12) : h("span", { class: "wb-blk-opt-gap" }), p.name);
      option.addEventListener("click", () => choose(p.id));
      return option;
    }));
    // the name button and the swap button stay in place across a re-render: replacing them would drop the keyboard focus
    if (projects.length >= 2) {
      if (groupRow.children[0] !== nameButton) groupRow.insertBefore(nameButton, groupRow.children[0] || null);
      syncChildren(el, [groupRow, list]);
    } else {
      syncChildren(el, [nameButton, list]);
    }
    if (opened) mark();
  }

  return { el, set, open, close: () => close(false), isOpen: () => opened, nameButton };
}
