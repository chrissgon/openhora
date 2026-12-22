// @ts-check
// The agent rail (UB-21): the floating panel of the current project's agents, each only its avatar (the 30 px bust and its 8 px state mark) in a 36 px
// button, in the left list's order with a thin rule between rooms. On a computer it is the column at the top of the fixed right column (layout
// "column"), with its hover card 8 px to its left; on the phone it is one row beside the zoom buttons (layout "row"), with no card. It sends nothing,
// reads nothing and opens no route itself: a click calls `onOpen`, and the card's two links are the hrefs the screen gives. Every word from data is text.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { syncChildren } from "./children.js";
import { bust } from "./bust.js";
import { markOf, stateWordOf, nameOf, avatarName, cardName, railName, taskLine, moreTasksLine, decisionsWord, ruleBefore, nextIndex, fadesOf, cardPlacement,
  NO_TASK, OPEN_TASK } from "./agent-rail-model.js";

/** How long the pointer rests on an avatar before its card opens, and how long the card waits for the pointer to cross the gap to it. */
export const HOVER_DELAY = 300;
export const CLOSE_GRACE = 150;

let counter = 0;

/**
 * @typedef {import("./agent-rail-model.js").RailAgent} RailAgent
 * @typedef {import("../office/art/character/appearance.js").Appearance} Appearance
 * @typedef {{ set: (fn: () => void, ms: number) => unknown, clear: (handle: unknown) => void }} Timers
 */

/**
 * The avatar's art: the agent's bust when the screen knows its look, else the empty slot (the Reception's owl bust is not drawn yet).
 * @param {((id: string) => Appearance | undefined) | undefined} agentLook
 * @param {string} id
 * @returns {HTMLElement}
 */
function artOf(agentLook, id) {
  const look = agentLook ? agentLook(id) : undefined;
  return look ? bust(look) : h("span", { class: "wb-blk-avatar-art" });
}

/** Whether a node holds the focus from the keyboard (a node of a test document without `matches` counts as keyboard). @param {HTMLElement} node */
function keyboardFocus(node) {
  try { return typeof node.matches !== "function" || node.matches(":focus-visible"); } catch { return true; }
}

/**
 * @param {{
 *   onOpen: (id: string) => void,
 *   agentHref: (id: string) => string,
 *   taskHref: (task: import("./agent-rail-model.js").RailTask) => string,
 *   agentLook?: (id: string) => Appearance | undefined,
 *   layout?: "column" | "row",
 *   touch?: boolean,
 *   areaBottom?: () => number,
 *   timers?: Timers,
 * }} options
 * `areaBottom`: the foot of the free area in the viewport's pixels, for the card's flip (default: the foot of the host's positioned parent, else the window).
 */
export function createAgentRail({ onOpen, agentHref, taskHref, agentLook, layout = "column", touch = false, areaBottom, timers }) {
  counter += 1;
  const cardId = `wb-blk-rail-card-${counter}`;
  const time = timers || { set: (fn, ms) => setTimeout(fn, ms), clear: (handle) => clearTimeout(/** @type {number} */ (handle)) };
  const row = layout === "row";

  const body = h("div", { class: "wb-blk-rail-body" });
  const rail = h("div", { class: row ? "wb-blk-rail is-row" : "wb-blk-rail", role: "toolbar", "aria-orientation": row ? "horizontal" : "vertical" }, body);
  const card = h("div", { class: "pui-dropdown wb-blk-rail-card", role: "group", id: cardId, hidden: true });
  const el = h("div", { class: "wb-blk wb-blk-rail-host", hidden: true }, rail);
  if (!row) el.append(card);

  /** @type {Map<string, HTMLButtonElement>} */
  const buttons = new Map();
  /** @type {{ agents: RailAgent[], accepted: boolean, statesRead: boolean, selected: string | null }} */
  let model = { agents: [], accepted: true, statesRead: true, selected: null };
  /** The avatar that holds the rail's one Tab stop: the one last focused, the first at the start. */
  let current = /** @type {string | null} */ (null);
  /** The agent whose card shows, and the pending timers. */
  let shown = /** @type {string | null} */ (null);
  let showTimer = /** @type {unknown} */ (null);
  let closeTimer = /** @type {unknown} */ (null);
  let hovered = false;

  const stopTimer = (/** @type {unknown} */ handle) => { if (handle !== null) time.clear(handle); return null; };
  const ids = () => model.agents.map((a) => a.id);
  const agentOf = (/** @type {string} */ id) => model.agents.find((a) => a.id === id) || null;
  const context = () => ({ accepted: model.accepted, statesRead: model.statesRead });

  function updateFades() {
    const box = /** @type {HTMLElement} */ (body);
    const fades = row ? fadesOf({ offset: box.scrollLeft, size: box.clientWidth, total: box.scrollWidth })
      : fadesOf({ offset: box.scrollTop, size: box.clientHeight, total: box.scrollHeight });
    rail.classList.toggle("has-more-start", fades.start);
    rail.classList.toggle("has-more-end", fades.end);
  }
  body.addEventListener("scroll", () => { updateFades(); if (shown) place(); });
  // after the caller has put the rail in the page (the same task), so that the boxes measured are laid out
  const later = (/** @type {() => void} */ fn) => { queueMicrotask(fn); };

  function roving() {
    for (const [id, button] of buttons) button.setAttribute("tabindex", id === current ? "0" : "-1");
  }

  /** @param {string} id */
  function button(id) {
    const existing = buttons.get(id);
    if (existing) return existing;
    const mark = h("span", { class: "wb-blk-avatar-mark", "aria-hidden": "true" });
    const b = /** @type {HTMLButtonElement} */ (h("button", { class: touch ? "pui-btn pui-link pui-surface wb-blk-rail-btn is-touch" : "pui-btn pui-link pui-surface wb-blk-rail-btn", type: "button", "aria-expanded": "false" },
      h("span", { class: "wb-blk-avatar", "aria-hidden": "true" }, artOf(agentLook, id), mark)));
    b.addEventListener("click", () => { hideCard(); onOpen(id); });
    b.addEventListener("focus", () => {
      current = id;
      roving();
      if (!row && keyboardFocus(b)) showCard(id);
    });
    b.addEventListener("blur", (/** @type {FocusEvent} */ event) => {
      const to = /** @type {Node | null} */ (event && event.relatedTarget) || null;
      if (shown === id && !(to && card.contains(to)) && !hovered) hideCard();
    });
    b.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
      if (event.key === "Escape") {
        if (shown) { hideCard(); event.stopPropagation(); }
        return;
      }
      const list = ids();
      const next = nextIndex(event.key, list.indexOf(id), list.length, layout);
      if (next === null) return;
      event.preventDefault();
      const target = buttons.get(list[next]);
      if (target) target.focus();
    });
    if (!row) {
      b.addEventListener("mouseenter", () => {
        hovered = true;
        closeTimer = stopTimer(closeTimer);
        showTimer = stopTimer(showTimer);
        if (shown) { showCard(id); return; }   // a card already open follows the pointer to the next avatar at once
        showTimer = time.set(() => { showTimer = null; showCard(id); }, HOVER_DELAY);
      });
      b.addEventListener("mouseleave", () => { hovered = false; showTimer = stopTimer(showTimer); scheduleClose(); });
    }
    buttons.set(id, b);
    return b;
  }

  card.addEventListener("mouseenter", () => { hovered = true; closeTimer = stopTimer(closeTimer); });
  card.addEventListener("mouseleave", () => { hovered = false; scheduleClose(); });
  card.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key !== "Escape") return;
    const back = shown ? buttons.get(shown) : null;
    hideCard();
    event.stopPropagation();
    if (back) back.focus();
  });
  card.addEventListener("focusout", (/** @type {FocusEvent} */ event) => {
    const to = /** @type {Node | null} */ (event && event.relatedTarget) || null;
    const avatar = shown ? buttons.get(shown) : null;
    if (to && (card.contains(to) || to === avatar)) return;
    if (!hovered) hideCard();
  });

  function scheduleClose() {
    closeTimer = stopTimer(closeTimer);
    closeTimer = time.set(() => {
      closeTimer = null;
      const avatar = shown ? buttons.get(shown) : null;
      const active = /** @type {HTMLElement | null} */ (document.activeElement);
      // the keyboard's card stays while its avatar or a link of it holds the focus
      if (active && (card.contains(active) || (active === avatar && keyboardFocus(active)))) return;
      hideCard();
    }, CLOSE_GRACE);
  }

  /** @param {RailAgent} agent */
  function fillCard(agent) {
    const ctx = context();
    const mark = markOf(agent, ctx);
    const who = nameOf(agent);
    const nameLink = h("a", { class: "wb-blk-name-link", href: agentHref(agent.id), tabindex: "-1", text: who });
    nameLink.addEventListener("click", () => hideCard());
    /** @type {(HTMLElement | null)[]} */
    const parts = [
      h("p", { class: "wb-blk-rail-card-who" }, h("span", { class: "wb-blk-avatar wb-blk-rail-card-av", "aria-hidden": "true" }, artOf(agentLook, agent.id)), nameLink,
        agent.area ? h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: agent.area }) : null),
      h("p", { class: `wb-blk-t-small wb-blk-rail-sw is-${mark}`, text: stateWordOf(agent, ctx) }),
    ];
    const task = agent.task || null;
    if (task) {
      parts.push(h("p", { class: "wb-blk-rail-card-task", text: taskLine(task) }));
      const step = agent.step || null;
      if (step) {
        parts.push(h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-rail-step", title: step.target ? `${step.word} ${step.target}` : step.word },
          icon(step.icon || "pencil", 16), h("span", { class: "wb-blk-rail-kind", text: step.word }),
          step.target ? h("span", { class: "wb-blk-t-code wb-blk-rail-target", text: step.target }) : null));
      }
      const more = moreTasksLine(agent.moreTasks);
      if (more) parts.push(h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-rail-card-line", text: more }));
    } else {
      parts.push(h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-rail-card-line", text: NO_TASK }));
    }
    const decisions = agent.decisions || 0;
    if (decisions > 0) {
      parts.push(h("p", { class: "wb-blk-t-small wb-blk-rail-card-line wb-blk-rail-card-dec" },
        h("span", { class: "pui-badge pui-soft pui-warn pui-rounded-full", text: String(decisions) }), h("span", { text: decisionsWord(decisions) })));
    }
    if (task) {
      const open = h("a", { class: "wb-blk-rail-card-link", href: taskHref(task), text: OPEN_TASK });
      open.addEventListener("click", () => hideCard());
      parts.push(open);
    }
    card.setAttribute("aria-label", cardName(agent, ctx));
    card.replaceChildren(...parts.filter((p) => p !== null).map((p) => /** @type {HTMLElement} */ (p)));
  }

  /** Put the card level with its avatar, or flipped near the free area's foot. */
  function place() {
    const avatar = shown ? buttons.get(shown) : null;
    if (!avatar || typeof avatar.getBoundingClientRect !== "function" || typeof el.getBoundingClientRect !== "function") return;
    const host = el.getBoundingClientRect();
    const a = avatar.getBoundingClientRect();
    const parent = /** @type {HTMLElement | null} */ (el.offsetParent);
    const bottom = areaBottom ? areaBottom() : parent ? parent.getBoundingClientRect().bottom : window.innerHeight;
    const at = cardPlacement({ avatarTop: a.top - host.top, avatarHeight: a.height, cardHeight: card.getBoundingClientRect().height, hostTop: host.top, areaBottom: bottom });
    card.style.setProperty("--wb-y", `${Math.round(at.top)}px`);
    card.classList.toggle("is-below", at.below);
  }

  /**
   * Show the card of an agent at once (the screen or the gallery may call it; the rail calls it after the hover delay or on keyboard focus).
   * @param {string} id
   */
  function showCard(id) {
    if (row) return;
    const agent = agentOf(id);
    if (!agent) return;
    if (model.selected === id) { hideCard(); return; }   // the selected avatar has its drawer open and no card: another agent's card closes too
    showTimer = stopTimer(showTimer);
    closeTimer = stopTimer(closeTimer);
    if (shown && shown !== id) { const before = buttons.get(shown); if (before) before.removeAttribute("aria-describedby"); }
    shown = id;
    fillCard(agent);
    card.hidden = false;
    const b = buttons.get(id);
    if (b) b.setAttribute("aria-describedby", cardId);
    place();
    later(place);
  }

  function hideCard() {
    showTimer = stopTimer(showTimer);
    closeTimer = stopTimer(closeTimer);
    if (shown) { const b = buttons.get(shown); if (b) b.removeAttribute("aria-describedby"); }
    shown = null;
    card.hidden = true;
    card.classList.remove("is-below");
  }

  /**
   * @param {{ project: string, agents: RailAgent[] | null, accepted?: boolean, statesRead?: boolean, selected?: string | null }} next
   * `agents` null (not read yet) or empty: the rail is not drawn. `selected`: the agent whose drawer is open (its avatar takes the open-control tint).
   */
  function set({ project, agents, accepted = true, statesRead = true, selected = null }) {
    model = { agents: agents ? agents.slice() : [], accepted, statesRead, selected };
    if (project) rail.setAttribute("aria-label", railName(project));   // away from a project there is no row to name: no empty "Agents of " region
    else rail.removeAttribute("aria-label");
    if (!model.agents.length) {
      hideCard();
      el.hidden = true;
      syncChildren(body, []);
      buttons.clear();
      current = null;
      return;
    }
    el.hidden = false;
    const list = ids();
    for (const id of [...buttons.keys()]) if (!list.includes(id)) buttons.delete(id);
    if (current === null || !list.includes(current)) current = list[0];
    const ctx = context();
    /** @type {HTMLElement[]} */
    const children = [];
    model.agents.forEach((agent, i) => {
      if (ruleBefore(model.agents, i)) children.push(h("span", { class: "wb-blk-rail-rule", role: "separator" }));
      const b = button(agent.id);
      b.setAttribute("aria-label", avatarName(agent, ctx));
      b.setAttribute("title", nameOf(agent));
      b.setAttribute("aria-expanded", String(selected === agent.id));
      const mark = /** @type {HTMLElement} */ (b.querySelector(".wb-blk-avatar-mark"));
      mark.setAttribute("class", `wb-blk-avatar-mark is-${markOf(agent, ctx)}`);
      children.push(b);
    });
    syncChildren(body, children);   // the buttons that stay keep their place and the focus: only the marks change
    roving();
    if (shown && (!list.includes(shown) || shown === selected)) hideCard();   // the card closes when its agent's drawer opens
    else if (shown) { const agent = agentOf(shown); if (agent) fillCard(agent); }
    updateFades();
    later(updateFades);
  }

  return { el, rail, card, set, showCard, hideCard, updateFades };
}
