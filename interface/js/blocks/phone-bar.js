// @ts-check
// The phone's icon bar (UB-19): one row over the world, left to right help, settings, the swap button (only with two projects or more), the project's
// name with its chevron (it opens the list of projects), the list, the feed and, at the right end nearest the finger, the inbox icon with its count. The page's
// focus order is the order seen. The name opens the floating list of projects under it: the chosen project ticked, then Add and Leave at its foot. While it
// is open, Tab goes round the projects, Add and Leave; Escape or a project chosen closes it, and so does a click outside the list and the name. Fit is not in
// the bar: it always stands with zoom in and zoom out, in the phone shell's world controls (maintainer, 2026-12-20).

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { createInboxButton } from "./inbox-button.js";
import { syncChildren } from "./children.js";

let counter = 0;

/** The icon buttons of the bar, by key: the accessible name (also the title) and the icon. */
export const BAR_BUTTONS = Object.freeze({
  help: Object.freeze({ label: "Help", icon: "circle-help" }),
  settings: Object.freeze({ label: "Settings", icon: "settings" }),
  next: Object.freeze({ label: "Go to the next project", icon: "arrow-left-right" }),
  list: Object.freeze({ label: "Show the list", icon: "list" }),
  feed: Object.freeze({ label: "Show the feed", icon: "message-square" }),
});

/**
 * `outsideClose: false` is for a static display (the gallery's cells that are drawn open), where no click closes the list.
 * @param {{ onHelp: () => void, onSettings: () => void, onNext: () => void, onChoose: (id: string) => void, onAdd: () => void, onLeave: () => void, onList: () => void, onFeed: () => void, onInbox: () => void, outsideClose?: boolean }} handlers
 */
export function createPhoneBar({ onHelp, onSettings, onNext, onChoose, onAdd, onLeave, onList, onFeed, onInbox, outsideClose = true }) {
  counter += 1;
  const listId = `wb-blk-pplist-${counter}`;
  /** @type {{ id: string, name: string }[]} */
  let projects = [];
  let selected = /** @type {string | null} */ (null);
  let active = 0;
  let opened = false;

  /** @param {keyof typeof BAR_BUTTONS} key @param {() => void} handler @param {Record<string, string>} [extra] */
  const button = (key, handler, extra = {}) => {
    const { label, icon: glyph } = BAR_BUTTONS[key];
    const node = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-icon-btn", type: "button", "aria-label": label, title: label, ...extra }, icon(glyph, 16));
    node.addEventListener("click", () => handler());
    return node;
  };
  const help = button("help", onHelp);
  const settings = button("settings", onSettings, { "aria-haspopup": "dialog", "aria-expanded": "false" });
  const next = button("next", onNext);
  const nameText = h("span", { class: "wb-blk-pname-text" });
  const name = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-pname", type: "button", "aria-haspopup": "listbox", "aria-expanded": "false", "aria-controls": listId },
    nameText, icon("chevron-down", 16));
  const list = button("list", onList, { "aria-expanded": "false" });
  const feed = button("feed", onFeed);
  const inbox = createInboxButton({ onOpen: onInbox });

  const box = h("div", { role: "listbox", "aria-label": "Projects", tabindex: "-1", id: listId });
  // the foot as on the computer's list (decided by the maintainer on 2026-12-17): each action a full-width row under the divider, the icon then the word
  const add = h("button", { class: "wb-blk-opt wb-blk-foot-row", type: "button" }, icon("plus", 16), "Add");
  const leave = h("button", { class: "wb-blk-opt wb-blk-foot-row", type: "button" }, icon("log-out", 16), "Leave");
  const pop = h("div", { class: "wb-blk-panel wb-blk-pplist", hidden: true }, box, h("div", { class: "wb-blk-plist-foot", role: "group", "aria-label": "Projects" }, add, leave));
  const el = h("div", { class: "wb-blk wb-blk-panel wb-blk-pbar", role: "group", "aria-label": "Icon bar" });

  const options = () => /** @type {HTMLElement[]} */ ([...box.querySelectorAll("[role=option]")]);
  function mark() {
    options().forEach((o, i) => o.classList.toggle("is-active", i === active));
    const current = options()[active];
    if (current) box.setAttribute("aria-activedescendant", current.id); else box.removeAttribute("aria-activedescendant");
  }
  function draw() {
    name.setAttribute("aria-expanded", String(opened));
    pop.hidden = !opened;
  }
  function openList() {
    opened = true;
    active = Math.max(0, projects.findIndex((p) => p.id === selected));
    draw();
    mark();
    box.focus({ preventScroll: true });
  }
  /** @param {boolean} [giveFocus] */
  function closeList(giveFocus = false) {
    opened = false;
    draw();
    if (giveFocus) name.focus();
  }
  /** @param {string} id */
  function choose(id) {
    onChoose(id);
    closeList(true);
  }
  box.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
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
      event.stopPropagation();
      closeList(true);
      return;
    } else return;
    event.preventDefault();
    mark();
  });
  // the list keeps the focus while it is open: Tab and Shift+Tab go round the projects, Add and Leave; Escape on Add or Leave closes it as on the projects
  pop.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      closeList(true);
      return;
    }
    if (event.key !== "Tab") return;
    const stops = [box, add, leave];
    const at = Math.max(0, stops.indexOf(/** @type {HTMLElement} */ (event.target)));
    event.preventDefault();
    stops[(at + (event.shiftKey ? stops.length - 1 : 1)) % stops.length].focus();
  });
  name.addEventListener("click", () => { if (opened) closeList(false); else openList(); });
  // a click outside the list and the name closes it, as the computer's top bar closes its popovers; `destroy` takes this listener off the document
  const listening = new AbortController();
  if (outsideClose) document.addEventListener("click", (event) => {
    const target = /** @type {Node | null} */ (event.target);
    if (opened && !pop.contains(target) && !name.contains(target)) closeList(false);
  }, { signal: listening.signal });
  add.addEventListener("click", () => onAdd());
  leave.addEventListener("click", () => onLeave());

  /**
   * `inboxOpen` says whether the inbox stands open in the sheet, so the inbox icon's aria-expanded follows it, as the top bar's does; left out, it is closed.
   * @param {{ projects: { id: string, name: string }[], selected: string | null, inbox: { state: "ready" | "loading", count: number }, listOpen?: boolean, settingsOpen?: boolean,
   *   inboxOpen?: boolean, title?: string }} model
   */
  function set(model) {
    projects = model.projects;
    selected = model.selected;
    const current = projects.find((p) => p.id === selected) || projects[0];
    // away from a project the model names the title (the city's: "City"); else the chosen project's name
    const word = model.title !== undefined && selected === null ? model.title : current ? current.name : "No project";
    name.setAttribute("title", word);
    nameText.textContent = word;
    box.replaceChildren(...projects.map((p, i) => {
      const option = h("div", { class: "wb-blk-opt", role: "option", id: `${listId}-${i}`, "aria-selected": String(p.id === selected) },
        p.id === selected ? icon("check", 16) : h("span", { class: "wb-blk-opt-gap" }), h("span", { class: "wb-blk-row-title", text: p.name }));
      option.addEventListener("click", () => choose(p.id));
      return option;
    }));
    list.setAttribute("aria-expanded", String(Boolean(model.listOpen)));
    settings.setAttribute("aria-expanded", String(Boolean(model.settingsOpen)));
    inbox.set(model.inbox);
    inbox.setExpanded(Boolean(model.inboxOpen));
    // the buttons stay in place across a re-render (a focused one keeps the focus); the swap button is drawn only with two projects or more
    syncChildren(el, [help, settings, ...(projects.length >= 2 ? [next] : []), name, list, feed, inbox.el, pop]);
    if (opened) mark();
  }

  return { el, set, openList, closeList: () => closeList(false), isListOpen: () => opened, buttons: { help, settings, next, name, list, feed, inbox: inbox.el }, list: pop,
    destroy: () => listening.abort() };
}
