// @ts-check
// The inbox drawer, "Waiting for you" (UB-02): the head, the groups by project, the expanded first decision, the collapsed rows, and the loading and error states.
// It draws and calls its handlers: it sends nothing, reads nothing and holds nothing. Every word that came from data is set as text.
// `hosted`, optional: the expanded decision is drawn by an element its caller gives (the live page's decision card, which answers by the exact content it
// drew) in place of the block's own card, so the block draws no action button of its own there.

import * as format from "../format.js";
import { syncChildren, keepFocus, stampKeys } from "./children.js";
import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { loadingLine, heedRetry } from "./spinner.js";
import { bust } from "./bust.js";
import { inboxGroups, expandedOf, kindLower, rowName, cardName, drawerName } from "./inbox-model.js";

/**
 * The avatar's art: the agent's bust when the screen knows its look, else the empty slot (OPEN-3's placeholder).
 * @param {((agent: string) => import("../office/art/character/appearance.js").Appearance | undefined) | undefined} agentLook
 * @param {string} agent
 * @returns {HTMLElement}
 */
function artOf(agentLook, agent) {
  const look = agentLook ? agentLook(agent) : undefined;
  return look ? bust(look) : h("span", { class: "wb-blk-avatar-art" });
}

/**
 * @param {import("./inbox-model.js").InboxItem} item
 * @param {Date} now
 * @param {{ onAnswer: (id: number, value: string) => void, agentHref: (agent: string) => string, onCollapse?: (id: number) => void, agentLook?: (agent: string) => import("../office/art/character/appearance.js").Appearance | undefined, id?: string }} handlers
 * @returns {HTMLElement}
 */
function card(item, now, { onAnswer, agentHref, onCollapse, agentLook }) {
  const content = /** @type {import("./inbox-model.js").Content} */ (item.content);
  const who = format.agentWord(item.agent);
  const waiting = `${who}, waiting for you`;
  const head = h("div", { class: "pui-card-header wb-blk-dcard-head" },
    h("span", { class: "pui-badge pui-soft pui-warn", text: kindLower(item.kind) }),
    h("span", { class: "wb-blk-who" },
      h("span", { class: "wb-blk-avatar", role: "img", "aria-label": waiting, title: waiting }, artOf(agentLook, item.agent), h("span", { class: "wb-blk-avatar-mark is-waiting", "aria-hidden": "true" })),
      h("a", { class: "wb-blk-name-link", href: agentHref(item.agent), title: who, text: who })),
    h("span", { class: "wb-blk-t-small", text: format.age(item.createdAt, now) }));
  if (onCollapse) {
    // optional, for a screen that lets a row open into its card and back: the card of the pilot's inbox has no collapse control of its own
    const collapse = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Collapse", title: "Collapse", "data-key": "collapse" }, icon("chevron-up", 16));
    collapse.addEventListener("click", () => onCollapse(item.id));
    head.append(collapse);
  }
  // every action but the first is an outline button, in the given order; the first is the solid one at the right end (REQ-55)
  const buttons = content.actions.slice(1).map(([value, word]) => h("button", { class: "pui-btn pui-outline pui-surface", type: "button", text: word, "data-value": value }))
    .concat(content.actions.slice(0, 1).map(([value, word]) => h("button", { class: "pui-btn pui-solid pui-theme", type: "button", text: word, "data-value": value })));
  buttons.forEach((b) => b.addEventListener("click", () => onAnswer(item.id, /** @type {string} */ (b.getAttribute("data-value")))));
  const body = h("div", { class: "pui-card-content wb-blk-dcard-body" },
    h("p", { class: "wb-blk-t-name wb-blk-dcard-title", title: item.title, text: item.title }),
    h("div", { class: "wb-blk-exact" }, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: content.label }), h("div", { class: "wb-blk-block", tabindex: "0", "data-key": "exact", "aria-label": content.name, text: content.text })),
    h("div", { class: "wb-blk-actions" }, ...buttons));
  const article = h("article", { class: "pui-card wb-blk-dcard", "aria-label": cardName(item) }, head, body);
  stampKeys(article, `item ${item.key || item.id}`);   // each control is known by what it is for, never by its place
  return article;
}

/**
 * Down, Up, Home and End move the focus through the rows (`frame/arrows.js`'s keys), only while the focus is on a row or on the body itself: the keys of
 * a field or a button inside the expanded card (the answer's text, the plan's table) stay theirs.
 * @param {HTMLElement} body
 */
function rowNav(body) {
  body.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;
    const active = /** @type {HTMLElement | null} */ (document.activeElement);
    const onRow = Boolean(active && String(active.getAttribute ? active.getAttribute("class") || "" : "").split(" ").includes("wb-blk-inbox-row"));
    if (active && active !== body && body.contains(active) && !onRow) return;
    const items = /** @type {HTMLElement[]} */ (Array.from(body.querySelectorAll(".wb-blk-inbox-row")));
    if (!items.length) return;
    const at = active ? items.indexOf(active) : -1;
    let next = at;
    if (event.key === "ArrowDown") next = Math.min(items.length - 1, at + 1);
    else if (event.key === "ArrowUp") next = Math.max(0, at < 0 ? 0 : at - 1);
    else if (event.key === "Home") next = 0;
    else next = items.length - 1;
    event.preventDefault();
    items[Math.max(0, next)].focus();
  });
}

/**
 * The decision the drawer expands when a caller hosts its own element there: `expandedId` names it (undefined: the first group's first decision; null: none),
 * whether it carries the block's content or not.
 * @param {import("./inbox-model.js").InboxGroup[]} groups
 * @param {number | null | undefined} id
 * @returns {import("./inbox-model.js").InboxItem | null}
 */
function hostedTarget(groups, id) {
  if (id === null || !groups.length) return null;
  if (id === undefined) return groups[0].items[0];
  for (const g of groups) for (const item of g.items) if (item.id === id) return item;
  return null;
}

/**
 * `hosted`, optional: given the id of the decision the drawer expands, the element to draw in its place, or null for the block's own card. A decision the
 * caller hosts is expanded even when it carries no content of the block's.
 * @param {{ onClose: () => void, onOpenItem: (id: number) => void, onAnswer: (id: number, value: string) => void, onRetry: () => void, agentHref: (agent: string) => string, onCollapse?: (id: number) => void, agentLook?: (agent: string) => import("../office/art/character/appearance.js").Appearance | undefined, id?: string, hosted?: (id: number) => HTMLElement | null }} handlers
 */
export function createInbox({ onClose, onOpenItem, onAnswer, onRetry, agentHref, onCollapse, agentLook, id, hosted }) {
  const el = h("section", { class: "wb-blk pui-card wb-blk-drawer", role: "region", ...(id ? { id } : {}) });
  el.addEventListener("keydown", (/** @type {{ key: string }} */ event) => { if (event.key === "Escape") onClose(); });

  // the head, its title and the Close button are made once: a re-render never takes the focused Close button out of the page
  const close = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Close", title: "Close", "data-key": "close" }, icon("x", 16));
  close.addEventListener("click", () => onClose());
  const title = h("h2", { class: "wb-blk-t-title", text: "Waiting for you" });
  const gap = h("span", { class: "wb-blk-head-gap" });
  const head = h("div", { class: "pui-card-header wb-blk-card-head" }, title, gap, close);
  // the body is made once too: a redraw keeps its scroll, and the expanded card the caller hosts stays in place when its group does not move
  const body = h("div", { class: "pui-card-content wb-blk-drawer-body" });
  rowNav(body);
  /** @type {string | null} what the last drawing drew: the same model drawn again (a reload that changed nothing here) touches nothing */
  let drawn = null;

  /**
   * @param {{ state: "ready" | "loading" | "error", items: import("./inbox-model.js").InboxItem[], chosen: string | null, now: Date, expandedId?: number | null,
   *   notes?: { projectName: string, text: string }[], failed?: boolean }} model
   * `notes`: the projects whose decisions are not known, said under their names after the others; `failed`: Try again stands under them.
   * `expandedId`: undefined expands the first decision when it has content (or when the caller hosts it); an id expands that decision; null expands none.
   */
  function set({ state, items, chosen, now, expandedId, notes = [], failed = false }) {
    const count = state === "ready" ? items.length : 0;
    const shownTarget = state === "ready" && items.length && hosted ? hostedTarget(inboxGroups(items, chosen), expandedId) : null;
    const shownSlot = shownTarget && hosted ? hosted(shownTarget.id) : null;
    const key = JSON.stringify({ state, items, chosen, expandedId, notes, failed, ages: items.map((item) => format.age(item.createdAt, now)), slot: shownSlot ? shownTarget && shownTarget.id : null });
    if (key === drawn && el.contains(body)) return;
    drawn = key;
    el.setAttribute("aria-label", drawerName(state, count, notes.length > 0));
    if (state === "loading") el.setAttribute("aria-busy", "true"); else el.removeAttribute("aria-busy");
    let badge = null;
    if (state === "ready" && (count || !notes.length)) badge = h("span", { class: count >= 1 ? "pui-badge pui-soft pui-theme pui-rounded-full" : "pui-badge pui-soft pui-muted pui-rounded-full", text: String(count) });
    syncChildren(head, [title, ...(badge ? [badge] : []), gap, close]);   // the head and the Close button stay in place
    body.setAttribute("class", "pui-card-content wb-blk-drawer-body");
    /** @type {HTMLElement[]} */
    const parts = [];
    const retry = h("button", { class: "pui-btn pui-outline pui-surface", type: "button", text: "Try again", "data-key": "again" });
    heedRetry(retry, onRetry);
    if (state === "loading") {
      parts.push(loadingLine("Loading the projects..."));
    } else if (state === "error") {
      parts.push(h("div", { class: "wb-blk-tfail" },
        h("div", { class: "wb-blk-note pui-soft pui-error", role: "alert" }, icon("circle-alert", 16), h("span", { class: "wb-blk-note-text", text: "The decisions could not be read." })), retry));
    } else if (!items.length && !notes.length) {
      body.setAttribute("class", "pui-card-content wb-blk-drawer-body is-empty");
      parts.push(h("p", { class: "wb-blk-empty", text: "Nothing waits for you." }));
    } else {
      const groups = inboxGroups(items, chosen);
      let expanded = expandedOf(groups, expandedId);
      // the caller's element for the expanded decision, in place of the block's card (and its answer buttons)
      const target = shownTarget;
      const slot = shownSlot;
      if (slot) expanded = target;
      groups.forEach((group) => {
        parts.push(h("div", { class: "wb-blk-group-label", role: "heading", "aria-level": "3", text: group.projectName }));
        if (expanded && group.items.includes(expanded)) parts.push(slot || card(expanded, now, { onAnswer, agentHref, onCollapse, agentLook }));
        const left = group.items.filter((item) => item !== expanded);
        if (!left.length) return;
        parts.push(h("ul", { class: "pui-list wb-blk-rows" }, ...left.map((item) => {
          const title = h("span", { class: "wb-blk-row-title", title: item.title, text: item.title });
          const row = h("button", { class: "wb-blk-inbox-row wb-blk-inset-focus", type: "button", "aria-label": rowName(item, now), "data-key": `row ${item.key || item.id}` },
            h("span", { class: "pui-badge pui-soft pui-warn", text: kindLower(item.kind) }),
            item.request ? h("span", { class: "wb-blk-inbox-main" }, title, h("span", { class: "wb-blk-row-title wb-blk-t-small wb-blk-t-muted", title: item.request, text: item.request })) : title,
            h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: format.age(item.createdAt, now) }), icon("chevron-right", 16));
          row.addEventListener("click", () => onOpenItem(item.id));
          return h("li", { class: "pui-list-item wb-blk-row-item" }, row);
        })));
      });
    }
    if (state === "ready" && notes.length) {
      for (const { projectName, text } of notes) {
        parts.push(h("div", { class: "wb-blk-group-label", role: "heading", "aria-level": "3", text: projectName }),
          h("div", { class: "wb-blk-note pui-soft pui-warn", role: "status" }, icon("circle-alert", 16), h("span", { class: "wb-blk-note-text", text })));
      }
      // the last note and Try again stand in one block, with the gap the other panels have
      if (failed) parts.push(h("div", { class: "wb-blk-tfail" }, /** @type {HTMLElement} */ (parts.pop()), retry));
    }
    // the body's content is rebuilt, the hosted card kept in place; what is focused and goes (a Try again that answered) leaves the focus on Close
    keepFocus(el, () => { syncChildren(body, parts); syncChildren(el, [head, body]); });
    // decided by the maintainer on 2026-12-17: at 0 the drawer stays open in its empty state; it never closes by itself
  }
  return { el, set };
}
