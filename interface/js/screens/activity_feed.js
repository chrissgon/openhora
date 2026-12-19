// @ts-check
// SCREEN-6 Activity feed, the bottom panel's Feed tab opened (boards s6-c and s6-p). On a computer: the building's chrome (the frame) with the bottom panel
// (UB-05) open at half, the Feed tab selected: the Feed column first with the day picker, the search field and the day's lines, the Team column beside it.
// On a phone: the phone shell (UB-19) with its sheet at half, holding the Feed column alone under the sheet's handle: the tabs and the pill, the day picker and
// the search field, the day's lines; the sheet's one line is the panel's closed line, as on SCREEN-26.
// Each line opens what it names: a doing-now line, a task or a request its detail (SCREEN-8), a decision its card (SCREEN-5), a message between agents the
// chain (SCREEN-9), and the day's summary the decisions agents took that day (SCREEN-28, FLOW-34). The screen draws and calls its handlers: it reaches no
// service and holds nothing but the model it was last given.

import { h } from "../dom.js";
import { arrowNav } from "../frame/arrows.js";
import { createTabs, createTools, newPill, FEED_WORDS } from "../blocks/feed.js";
import { feedLine } from "../blocks/feed-line.js";
import { loadingLine } from "../blocks/spinner.js";
import { syncChildren, keepFocus } from "../blocks/children.js";
import { createDesktopFrame, createPhoneFrame } from "./frame.js";

/** @typedef {import("../blocks/feed-model.js").FeedLine} FeedLine */
/** @typedef {import("../blocks/feed.js").FeedModel} FeedModel */
/** @typedef {import("../blocks/team.js").TeamModel} TeamModel */
/** @typedef {import("./frame.js").Backdrop} Backdrop */
/** @typedef {import("./frame.js").LookOf} LookOf */
/** @typedef {import("./frame.js").FrameHandlers} FrameHandlers */

/**
 * What a line opens: the request and task detail (SCREEN-8), the decision card (SCREEN-5), the chain audit (SCREEN-9) or the decisions agents took on the
 * line's day (SCREEN-28).
 * @typedef {"task" | "decision" | "chain" | "day-decisions"} LineTarget
 */

/**
 * The screen's model: the Feed column's model, the Team column's (drawn on a computer only) and the lines that arrived while the person scrolled away.
 * @typedef {{ newCount: number, feed: FeedModel, team: TeamModel }} ActivityFeedModel
 */

/**
 * The frame's handlers, and `onOpen`, told what a line opens when it is chosen (the panel's own `onOpenLine` is called too, with the line's id).
 * @typedef {FrameHandlers & { onOpen?: (target: LineTarget, line: FeedLine) => void }} ScreenHandlers
 */

/** What each kind of line opens, as the boards link them. */
export const LINE_TARGETS = Object.freeze(/** @type {Record<FeedLine["kind"], LineTarget>} */ ({
  doing: "task", task: "task", request: "task", decision: "decision", message: "chain", summary: "day-decisions",
}));

/**
 * What a line opens.
 * @param {FeedLine} line
 * @returns {LineTarget}
 */
export function lineTarget(line) {
  return LINE_TARGETS[line.kind] || "task";
}

const none = () => {};

/**
 * The Feed column alone, as the phone's sheet holds it at half: the tabs Feed, Team and Replay with the pill, the day picker and the search field, then the
 * day's heading and its lines. Every part is the feed block's own (its tabs, pill, tools and lines); this only stacks them in one column.
 * @param {{ onTab: (tab: string) => void, onJumpNew: () => void, onDay: (day: string) => void, onSearch: (text: string) => void,
 *   onOpenLine: (id: string) => void, agentLook?: LookOf }} handlers
 */
export function createFeedColumn({ onTab, onJumpNew, onDay, onSearch, onOpenLine, agentLook }) {
  const tabs = createTabs(onTab);
  tabs.select("feed");
  const gap = h("span", { class: "wb-scr-06-gap" });
  const head = h("div", { class: "pui-card-header wb-scr-06-phead" }, tabs.el, gap);
  const tools = createTools({ onDay, onSearch });
  const body = h("div", { class: "pui-card-content wb-scr-06-pbody" });
  const el = h("section", { class: "pui-card wb-scr-06-pfeed", role: "region", "aria-label": FEED_WORDS.feedColumn },
    head, h("div", { class: "wb-scr-06-ptools" }, tools.el), body);

  /** @param {FeedModel} feed */
  function content(feed) {
    if (feed.state === "loading") return [loadingLine(FEED_WORDS.loading)];
    if (feed.state === "error") return [h("p", { class: "wb-scr-06-pnote", role: "alert", text: FEED_WORDS.readFailed })];
    if (!feed.lines.length) return [h("p", { class: "wb-scr-06-pnote", role: "status", text: feed.search ? FEED_WORDS.noMatch : FEED_WORDS.emptyDay })];
    const list = h("ul", { class: "pui-list pui-hoverable wb-scr-06-plines", "aria-label": FEED_WORDS.lines },
      ...feed.lines.map((line) => feedLine(line, { onOpen: onOpenLine, agentLook })));
    arrowNav(list, "button[data-line]");
    const out = [h("div", { class: "wb-scr-06-pday", role: "heading", "aria-level": "3", text: feed.heading || "" })];
    if (feed.older) out.push(h("p", { class: "wb-scr-06-pnote", role: "status", text: FEED_WORDS.older }));
    out.push(list);
    return out;
  }

  /** @param {{ newCount: number, feed: FeedModel }} model */
  function set({ newCount, feed }) {
    keepFocus(head, () => syncChildren(head, newCount > 0 ? [tabs.el, newPill(newCount, onJumpNew), gap] : [tabs.el, gap]));
    tools.set(feed);
    keepFocus(body, () => body.replaceChildren(...content(feed)));
    if (feed.state === "loading") body.setAttribute("aria-busy", "true"); else body.removeAttribute("aria-busy");
  }
  return { el, set, tabs, tools };
}

/**
 * The handlers the frame's bottom panel is given: the caller's, with the line's opening routed through `lineTarget`. `current` is the model last drawn.
 * @param {ScreenHandlers} handlers
 * @param {() => ActivityFeedModel | null} current
 */
function routed(handlers, current) {
  /** @param {string} id */
  function open(id) {
    if (handlers.panel && handlers.panel.onOpenLine) handlers.panel.onOpenLine(id);
    const model = current();
    const line = model ? model.feed.lines.find((l) => l.id === id) : undefined;
    if (line && handlers.onOpen) handlers.onOpen(lineTarget(line), line);
  }
  return { open, frame: { ...handlers, panel: { ...handlers.panel, onOpenLine: open } } };
}

/**
 * SCREEN-6 on a computer (s6-c): the frame with every part of its chrome and the bottom panel open at half on the Feed tab, the Team column beside it.
 * @param {{ backdrop: Backdrop, handlers?: ScreenHandlers, agentLook?: LookOf }} options
 */
export function createDeskScreen({ backdrop, handlers = {}, agentLook }) {
  /** @type {ActivityFeedModel | null} */
  let model = null;
  const route = routed(handlers, () => model);
  const frame = createDesktopFrame({ backdrop, handlers: route.frame, agentLook });
  frame.setPanel("open");
  const el = frame.el;
  el.classList.add("wb-scr-06-desk");
  /** @param {ActivityFeedModel} next */
  function set(next) {
    model = next;
    if (frame.panel) frame.panel.set({ view: "open", tab: "feed", newCount: next.newCount, feed: next.feed, team: next.team });
    frame.setPanel("open");
  }
  return { el, set, frame };
}

/**
 * SCREEN-6 on a phone (s6-p): the phone frame with its sheet at half holding the Feed column; the sheet's one line, under it, is the panel's closed line.
 * @param {{ backdrop: Backdrop, handlers?: ScreenHandlers, agentLook?: LookOf }} options
 */
export function createPhoneScreen({ backdrop, handlers = {}, agentLook }) {
  /** @type {ActivityFeedModel | null} */
  let model = null;
  const route = routed(handlers, () => model);
  const frame = createPhoneFrame({ backdrop, handlers: route.frame, agentLook });
  const column = createFeedColumn({ onTab: none, onJumpNew: none, onDay: none, onSearch: none, ...handlers.panel, onOpenLine: route.open, agentLook });
  if (frame.panel) frame.shell.sheet.setLine({ el: frame.panel.el, name: FEED_WORDS.feedColumn }, { el: column.el, name: FEED_WORDS.feedColumn });
  frame.shell.sheet.setPosition("half");
  const el = frame.el;
  el.classList.add("wb-scr-06-phone");
  /** @param {ActivityFeedModel} next */
  function set(next) {
    model = next;
    if (frame.panel) frame.panel.set({ view: "closed", tab: "feed", newCount: next.newCount, feed: next.feed, team: next.team });
    column.set(next);
  }
  return { el, set, frame, column };
}

/**
 * SCREEN-6. `layout` picks the board: "desk" the computer's frame with the bottom panel open (createDeskScreen), "phone" the phone shell with the sheet at
 * half (createPhoneScreen).
 * @param {{ layout: "desk" | "phone", backdrop: Backdrop, handlers?: ScreenHandlers, agentLook?: LookOf }} options
 */
export function createScreen({ layout, ...options }) {
  return layout === "phone" ? createPhoneScreen(options) : createDeskScreen(options);
}
