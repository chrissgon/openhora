// @ts-check
// The audit screen (UB-17, SCREEN-10): the whole record of messages between agents, a full view 60rem wide under the top bar on a computer and the bottom
// sheet at full on the phone. The head (title and Close), the Delegations section (each delegation in force with its ready command and Copy), the seven
// filters from closed lists (each a select-style button with the library's dropdown menu), the messages newest first under each day's heading, "Show
// older", and the loading, empty and error states. Read only: no control adds, changes or removes a delegation or a message (conversations REQ-27, REQ-37).
// It draws and calls its handlers: the screen holds the filters in the route, reads the messages and copies a command. Every word that came from data is
// set as text.

import { rowKeys } from "./children.js";
import { messageKey } from "./chain-view.js";
import { h } from "../dom.js";
import { READ_FAILED } from "../format.js";
import { icon } from "../frame/icons.js";
import { keepFocus, syncChildren } from "./children.js";
import { loadingLine } from "./spinner.js";
import { bust } from "./bust.js";
import { avatar, nameOf, arrow, kindBadge, metaParts, waitingLine } from "./chain-view.js";
import { gripButton } from "./task-detail-parts.js";
import { FILTERS, FIXED_OPTIONS, CHAIN_GROUPS, KIND_TONES, anyWord, dayListName } from "./audit-model.js";

/**
 * @typedef {import("./audit-model.js").FilterDef} FilterDef
 * @typedef {import("./audit-model.js").FilterKey} FilterKey
 * @typedef {import("./audit-model.js").FilterOption} FilterOption
 * @typedef {import("./audit-model.js").Message} Message
 * @typedef {import("./audit-model.js").Agent} Agent
 * @typedef {import("./chain-view.js").LookOf} LookOf
 * @typedef {{ agent: Agent, words: string, command: string }} Delegation
 * @typedef {{ label: string, messages: Message[] }} Day
 * @typedef {(command: string) => boolean | Promise<boolean>} CopyHandler
 * @typedef {(fn: () => void, ms: number) => unknown} Later
 */

/** How long the Copy button reads "Copied" (the design system's command block). */
export const COPIED_MS = 2000;

let counter = 0;

/** A text on one line, cut with an ellipsis. @param {string} text */
function cut(text) {
  return h("span", { class: "wb-blk-au-cut", text });
}

/** Whether a node's text is cut: a browser measures it; where nothing is measured, it counts as cut. @param {HTMLElement} node */
function isCut(node) {
  return typeof node.scrollWidth === "number" && typeof node.clientWidth === "number" && node.clientWidth > 0 ? node.scrollWidth > node.clientWidth : true;
}

/** Keyboard focus, not a pointer's: a node that cannot tell counts as keyboard focus. @param {HTMLElement} node */
function keyboardFocus(node) {
  try { return typeof node.matches !== "function" || node.matches(":focus-visible"); } catch { return true; }
}

/**
 * One filter: the select-style button with its name and a chevron ("Agent"; set, "Agent: Clara" with the name muted and the value after it), and the
 * library's dropdown menu, raised over what is under it: "Any <filter>" first, which clears it, then the closed list's values; the chosen one has the
 * sunken fill, the check and 600 weight. The arrow keys move the ring between the options, Enter chooses, Escape closes the menu and leaves the focus on
 * the button (FLOW-16). Choosing calls `onChoose` with the value, or null for "Any"; the screen sets the chosen value back.
 * @param {FilterDef} def
 * @param {{ onChoose: (key: FilterKey, value: string | null) => void, onOpen?: (key: FilterKey) => void, agentLook?: LookOf }} handlers
 */
export function createFilter(def, { onChoose, onOpen, agentLook }) {
  counter += 1;
  const listId = `wb-blk-au-menu-${counter}`;
  /** @type {FilterOption[]} */
  let options = [];
  /** @type {string | null} */
  let chosen = null;
  let active = 0;
  let opened = false;
  let ring = false;   // the ring is drawn on the active option for the keyboard only: a menu opened by a pointer shows no ring until a key moves it

  const button = h("button", { class: "pui-input wb-blk-au-trig", type: "button", "aria-haspopup": "listbox", "aria-expanded": "false", "aria-controls": listId, "data-key": `filter ${def.key}` });
  const menu = h("div", { class: "pui-dropdown wb-blk-au-menu", role: "listbox", "aria-label": def.name, tabindex: "-1", id: listId, "data-key": `menu ${def.key}`, hidden: true });
  const el = h("div", { class: "wb-blk-au-filter" }, button, menu);

  /** The menu's values, "Any" first. */
  const values = () => [null, ...options.map((o) => o.value)];
  const optionNodes = () => /** @type {HTMLElement[]} */ ([...menu.querySelectorAll("[role=option]")]);

  function mark() {
    optionNodes().forEach((node, i) => node.classList.toggle("is-active", ring && i === active));
    const current = optionNodes()[active];
    if (current) menu.setAttribute("aria-activedescendant", current.id); else menu.removeAttribute("aria-activedescendant");
  }

  function drawButton() {
    const current = options.find((o) => o.value === chosen);
    button.setAttribute("aria-expanded", String(opened));
    button.setAttribute("aria-label", current ? `${def.name}: ${current.label}` : def.name);
    const text = current
      ? h("span", { class: "wb-blk-au-trig-t" }, h("span", { class: "wb-blk-t-muted", text: `${def.name}:` }), " ",
        current.agent ? avatar({ id: current.agent, name: current.label, state: "idle" }, { agentLook, small: true, decorative: true }) : null, current.label)
      : h("span", { class: "wb-blk-au-trig-t", text: def.name });
    button.replaceChildren(text, icon(opened ? "chevron-up" : "chevron-down", 16));
  }

  /** @param {FilterOption | null} option @param {number} index */
  function optionNode(option, index) {
    const value = option ? option.value : null;
    const selected = value === chosen;
    /** @type {(HTMLElement | null)[]} */
    let content;
    if (!option) content = [cut(anyWord(def))];
    else if (def.key === "kind") content = [h("span", { class: `pui-badge pui-soft ${KIND_TONES[/** @type {import("./audit-model.js").Kind} */ (option.value)] || "pui-muted"}`, text: option.label })];
    else if (option.agent) {
      const look = agentLook ? agentLook(option.agent) : undefined;
      content = [look ? bust(look) : h("span", { class: "wb-blk-avatar-art" }), cut(option.label)];
    } else content = [cut(option.label)];
    const tick = selected ? icon("check", 16) : null;
    if (tick) tick.classList.add("wb-blk-au-tick");
    const node = h("div", { class: "wb-blk-au-opt", role: "option", id: `${listId}-${index}`, "aria-selected": String(selected) }, ...content, tick);
    node.addEventListener("click", () => choose(value));
    return node;
  }

  function drawMenu() {
    /** @type {HTMLElement[]} */
    const nodes = [optionNode(null, 0)];
    let group = "";
    /** @type {HTMLElement | null} each run of options of one group is a group named by its small muted label (a listbox owns options and groups only) */
    let box = null;
    options.forEach((option, i) => {
      if (def.key === "chain" && option.group && option.group !== group) {
        group = option.group;
        const labelId = `${listId}-g-${group}`;
        const named = h("div", { class: "wb-blk-au-menu-g", role: "group", "aria-labelledby": labelId },
          h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-au-menu-h", id: labelId, role: "presentation", text: CHAIN_GROUPS[option.group] }));
        nodes.push(named);
        box = named;
      } else if (def.key !== "chain" || !option.group) box = null;
      const node = optionNode(option, i + 1);
      if (box) box.append(node); else nodes.push(node);
    });
    menu.replaceChildren(...nodes);
    if (opened) mark();
  }

  /**
   * @param {number} [at] the option the ring starts on; the chosen one by default
   * @param {boolean} [byKeyboard] opened from the keyboard, so the ring shows at once; it does too when `at` is given
   */
  function open(at, byKeyboard = false) {
    if (onOpen) onOpen(def.key);
    opened = true;
    ring = byKeyboard || typeof at === "number";
    active = typeof at === "number" ? Math.max(0, Math.min(at, values().length - 1)) : Math.max(0, values().indexOf(chosen));
    menu.hidden = false;
    drawButton();
    mark();
    menu.focus({ preventScroll: true });
  }

  /** @param {boolean} [giveFocus] */
  function close(giveFocus = false) {
    if (!opened) return;
    opened = false;
    menu.hidden = true;
    drawButton();
    if (giveFocus) button.focus();
  }

  /** @param {string | null} value */
  function choose(value) {
    onChoose(def.key, value);
    close(true);
  }

  /** @param {{ key: string, preventDefault: () => void, stopPropagation: () => void }} event */
  function onKey(event) {
    const last = values().length - 1;
    if (event.key === "ArrowDown") active = Math.min(last, active + 1);
    else if (event.key === "ArrowUp") active = Math.max(0, active - 1);
    else if (event.key === "Home") active = 0;
    else if (event.key === "End") active = last;
    else if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      choose(values()[active]);
      return;
    } else if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      close(true);
      return;
    } else if (event.key === "Tab") {
      close(false);
      return;
    } else return;
    event.preventDefault();
    ring = true;
    mark();
  }

  // a click the keyboard made (Enter or Space on the button) has no pointer press: its detail is 0
  button.addEventListener("click", (/** @type {{ detail?: number }} */ event) => { if (opened) close(false); else open(undefined, Boolean(event) && event.detail === 0); });
  menu.addEventListener("keydown", onKey);

  /** @param {{ options: FilterOption[], chosen: string | null }} model */
  function set(model) {
    options = model.options;
    chosen = model.chosen && options.some((o) => o.value === model.chosen) ? model.chosen : null;
    drawButton();
    drawMenu();
  }
  set({ options: [], chosen: null });
  return { el, button, menu, set, open, close: () => close(false), isOpen: () => opened, key: def.key };
}

/**
 * The Delegations list: each delegation in force, the agent's avatar and name (a link), its words in quotes, then "Remove this delegation" and its ready
 * command from the runtime with Copy. Two columns on the computer, one on the phone. Copy calls `onCopy` with the command: when it says the command was
 * copied, the button reads "Copied" with the check for 2 seconds; when it says it was not, the line under the block says how to copy it by hand.
 * @param {Delegation[]} delegations
 * @param {{ phone?: boolean, onCopy: CopyHandler, later?: Later, agentHref: (agent: string) => string, agentLook?: LookOf }} options
 */
export function delegationList(delegations, { phone = false, onCopy, later = (fn, ms) => setTimeout(fn, ms), agentHref, agentLook }) {
  const links = { agentHref, pathHref: () => "#", agentLook };
  return h("ul", { class: phone ? "wb-blk-au-dels is-phone" : "wb-blk-au-dels" }, ...delegations.map((d) => {
    const copy = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-au-copy", type: "button", "aria-label": "Copy: Remove this delegation", "data-key": `remove ${d.command}`, text: "Copy" });
    const failed = h("p", { class: "wb-blk-t-small wb-blk-au-copy-fail", role: "status", hidden: true, text: "Could not copy. Select the command and copy it." });
    let copies = 0;   // only the latest copy's timer turns the button back: "Copied" stays 2 seconds after the last click
    /** @param {boolean} ok */
    const done = (ok) => {
      if (!ok) { failed.hidden = false; return; }
      failed.hidden = true;
      copy.setAttribute("aria-label", "Copied");
      copy.replaceChildren(icon("check", 12), "Copied");
      const mine = ++copies;
      later(() => {
        if (mine !== copies) return;
        copy.setAttribute("aria-label", "Copy: Remove this delegation");
        copy.replaceChildren("Copy");
      }, COPIED_MS);
    };
    copy.addEventListener("click", () => {
      const result = onCopy(d.command);
      if (result && typeof (/** @type {Promise<boolean>} */ (result)).then === "function") (/** @type {Promise<boolean>} */ (result)).then((ok) => done(Boolean(ok)), () => done(false));
      else done(Boolean(result));
    });
    return h("li", { class: "wb-blk-au-del" },
      h("div", { class: "wb-blk-au-del-line" }, avatar(d.agent, { agentLook, small: true }),
        h("a", { class: "wb-blk-name-link wb-blk-t-name", href: links.agentHref(d.agent.id), "data-key": `delegate ${d.command}`, title: d.agent.name, text: d.agent.name }),
        h("span", { class: "wb-blk-au-words", text: `"${d.words}"` })),
      h("div", { class: "wb-blk-au-cmd" }, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "Remove this delegation" }),
        h("div", { class: "wb-blk-au-command" }, h("code", { class: "wb-blk-t-code wb-blk-au-command-code", text: d.command }), copy), failed));
  }));
}

/**
 * One message as a row: the time, the sender's avatar and name, "→", the receiver's, the kind badge, the text on one line cut with an ellipsis (the
 * library's tooltip under it shows the whole text on hover, and on keyboard focus of the row's first link); then, muted, the request or chain it belongs
 * to, the level, the provenance and the resolution; a waiting message adds "waiting for you" and its card's link. A row is not a control.
 * @param {Message} message
 * @param {{ agentHref: (agent: string) => string, agentLook?: LookOf }} links
 */
export function messageRow(message, links) {
  counter += 1;
  const tipId = `wb-blk-au-tip-${counter}`;
  const full = { ...links, pathHref: () => "#" };
  const text = cut(message.text);
  const tip = h("span", { class: "pui-tooltip wb-blk-au-tip", role: "tooltip", id: tipId, hidden: true, text: message.text });
  const textBox = h("span", { class: "wb-blk-au-text" }, text, tip);
  const from = nameOf(message.from, full, "from");
  const to = nameOf(message.to, full, "to");
  const firstLink = [...from, ...to].find((n) => n.tagName === "A");
  /** @param {boolean} shown */
  const show = (shown) => { tip.hidden = !(shown && isCut(text)); };
  textBox.addEventListener("mouseenter", () => show(true));
  textBox.addEventListener("mouseleave", () => { if (!firstLink || document.activeElement !== firstLink) show(false); });
  if (firstLink) {
    // described by the whole text while it is cut (measured again when the link takes the focus); a text shown whole needs no description
    const describe = () => { if (isCut(text)) firstLink.setAttribute("aria-describedby", tipId); else firstLink.removeAttribute("aria-describedby"); };
    describe();
    firstLink.addEventListener("focus", () => { describe(); if (keyboardFocus(firstLink)) show(true); });
    firstLink.addEventListener("blur", () => show(false));
    firstLink.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
      if (event.key === "Escape" && !tip.hidden) { show(false); event.stopPropagation(); }
    });
  }
  const meta = h("div", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-au-meta" }, message.belongs ? h("span", { text: message.belongs }) : null, ...metaParts(message, full));
  const row = h("li", { class: "wb-blk-au-item" },
    h("div", { class: "wb-blk-au-row" },
      h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-au-time", text: message.time }),
      h("span", { class: "wb-blk-au-who" }, ...from, arrow(), ...to),
      kindBadge(message.kind), textBox),
    meta, message.waiting ? waitingLine(message.waiting, "wb-blk-au-wait") : null);
  rowKeys(row, messageKey(message));
  return row;
}

/**
 * The messages, newest first under each day's heading.
 * @param {Day[]} days
 * @param {{ agentHref: (agent: string) => string, agentLook?: LookOf, phone?: boolean }} options
 * @returns {HTMLElement[]}
 */
export function messageRows(days, { agentHref, agentLook, phone = false }) {
  return days.flatMap((day) => [
    h("div", { class: "wb-blk-group-label wb-blk-au-day", role: "heading", "aria-level": "3", text: day.label }),
    h("ul", { class: phone ? "wb-blk-au-list is-phone" : "wb-blk-au-list", "aria-label": dayListName(day.label) }, ...day.messages.map((m) => messageRow(m, { agentHref, agentLook }))),
  ]);
}

/**
 * The view's loading, empty and error states, alone in its body.
 * @param {"loading" | "empty" | "error"} state
 * @param {() => void} onRetry
 */
export function auditState(state, onRetry) {
  if (state === "loading") return loadingLine("Loading...");
  if (state === "empty") return h("div", { class: "wb-blk-au-empty" }, h("span", { text: "No message between agents yet." }));
  const retry = h("button", { class: "pui-btn pui-outline pui-surface", type: "button", text: "Try again", "data-key": "again" });
  retry.addEventListener("click", () => onRetry());
  return h("div", { class: "wb-blk-tfail" },
    h("div", { class: "wb-blk-note pui-soft pui-error", role: "alert" }, icon("circle-alert", 16), h("span", { class: "wb-blk-note-text", text: READ_FAILED })), retry);
}

/**
 * "Show older", the library's outline button under the last row: it asks for the next 500 older messages (REQ-58).
 * @param {() => void} onOlder
 */
export function olderButton(onOlder) {
  const button = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-au-older", type: "button", text: "Show older", "data-key": "older" });
  button.addEventListener("click", () => onOlder());
  return button;
}

/**
 * The audit screen as a full view. Escape closes the open menu first, else the view (`onClose`, like Close); a click outside an open menu closes it.
 * `size`: null on a computer; the sheet's size on the phone ("full"), with its grip on top and the size after the region's name.
 * @param {{ onClose: () => void, onFilter: (key: FilterKey, value: string | null) => void, onOlder: () => void, onRetry: () => void, onCopy: CopyHandler, agentHref: (agent: string) => string, agentLook?: LookOf, later?: Later, id?: string,
 *   size?: string | null, onGrip?: () => void }} handlers
 */
export function createAuditView({ onClose, onFilter, onOlder, onRetry, onCopy, agentHref, agentLook, later, id, size = null, onGrip }) {
  const el = h("section", { class: "wb-blk wb-blk-audit pui-card wb-blk-drawer wb-blk-au-view", role: "region", "aria-label": size ? `Messages between agents, ${size}` : "Messages between agents", ...(id ? { id } : {}) });
  const grip = size ? gripButton(size, onGrip) : null;
  const filters = FILTERS.map((def) => createFilter(def, { onChoose: onFilter, agentLook, onOpen: (key) => filters.forEach((f) => { if (f.key !== key) f.close(); }) }));
  const anyOpen = () => filters.some((f) => f.isOpen());
  el.addEventListener("keydown", (/** @type {{ key: string, defaultPrevented?: boolean }} */ event) => {
    if (event.key === "Escape" && !event.defaultPrevented && !anyOpen()) onClose();
  });
  el.addEventListener("click", (/** @type {{ target: Node }} */ event) => {
    filters.forEach((f) => { if (f.isOpen() && !f.el.contains(event.target)) f.close(); });
  });

  // made once: the head's Close, the filter bar and its buttons stay in place across a re-render, so a focused control keeps the focus
  const close = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Close", title: "Close", "data-key": "close" }, icon("x", 16));
  close.addEventListener("click", () => onClose());
  const head = h("div", { class: "pui-card-header wb-blk-card-head" }, h("h2", { class: "wb-blk-t-title", text: "Messages between agents" }), h("span", { class: "wb-blk-head-gap" }), close);
  const bar = h("div", { class: "wb-blk-au-filters", role: "group", "aria-label": "Filters" }, ...filters.map((f) => f.el));
  const records = h("div", { class: "wb-blk-au-records" });
  const body = h("div", { class: "pui-card-content wb-blk-drawer-body wb-blk-au-body" });

  /**
   * @param {{ state: "loading" | "ready" | "empty" | "error", phone?: boolean, delegations?: Delegation[], options?: Partial<Record<FilterKey, FilterOption[]>>, chosen?: Partial<Record<FilterKey, string | null>>, days?: Day[], older?: boolean }} model
   * `options`: the values of the agent, chain or request, level and day filters, from the data; the kinds, provenances and resolutions are closed lists of
   * the block. `older`: more messages than this read returned, so "Show older" stands under the last row.
   */
  function set({ state, phone = false, delegations = [], options = {}, chosen = {}, days = [], older = false }) {
    if (state === "loading") el.setAttribute("aria-busy", "true"); else el.removeAttribute("aria-busy");
    body.setAttribute("class", phone ? "pui-card-content wb-blk-drawer-body wb-blk-au-body is-phone" : "pui-card-content wb-blk-drawer-body wb-blk-au-body");
    bar.setAttribute("class", phone ? "wb-blk-au-filters is-phone" : "wb-blk-au-filters");
    filters.forEach((f) => {
      const fixed = /** @type {Record<string, FilterOption[]>} */ (FIXED_OPTIONS)[f.key];
      f.set({ options: fixed || options[f.key] || [], chosen: chosen[f.key] || null });
    });
    // with a filter chosen the bar stays over a read that is loading, failed or found nothing, so the filters can be changed or cleared; the bar-less
    // states are the first read's and the unfiltered record's (the board draws them alone)
    const filtered = Object.values(chosen).some(Boolean);
    keepFocus(el, () => {
      if (state !== "ready") {
        filters.forEach((f) => f.close());
        if (filtered) {
          syncChildren(records, [bar, auditState(state, onRetry)]);
          syncChildren(body, [records]);
        } else syncChildren(body, [auditState(state, onRetry)]);
      } else {
        const sect = delegations.length
          ? h("section", { class: "wb-blk-au-sect", "aria-label": "Delegations" }, h("h3", { class: "wb-blk-t-section wb-blk-au-sect-h", text: "Delegations" }),
            delegationList(delegations, { phone, onCopy, later, agentHref, agentLook }))
          : null;
        syncChildren(records, [bar, ...messageRows(days, { agentHref, agentLook, phone }), ...(older ? [olderButton(onOlder)] : [])]);
        syncChildren(body, [...(sect ? [sect] : []), records]);
      }
      syncChildren(el, [...(grip ? [grip] : []), head, body]);
    });
  }

  /** Open a filter's menu (the screen reopens one after a reload; the gallery draws one open), the ring on `at`. @param {FilterKey} key @param {number} [at] */
  function openFilter(key, at) {
    const filter = filters.find((f) => f.key === key);
    if (filter) filter.open(at);
  }
  return { el, set, openFilter, filters };
}
