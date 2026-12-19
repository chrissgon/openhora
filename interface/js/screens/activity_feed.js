// @ts-check
// SCREEN-6 Activity feed, the bottom panel's Feed tab opened (boards s6-c and s6-p). On a computer: the building's chrome (the frame) with the bottom panel
// (UB-05) open at half, the Feed tab selected: the Feed column first with the day picker, the search field and the day's lines, the Team column beside it.
// On a phone: the phone shell (UB-19) with its sheet at half, holding the Feed column alone under the sheet's handle: the tabs and the pill, then the feed
// block's own column (the day picker and the search field, the day's lines on two rows each); the sheet's one line is the panel's closed line, as on SCREEN-26.
// Each line opens what it names: a doing-now line, a task or a request its detail (SCREEN-8), a decision its card (SCREEN-5), a message between agents the
// chain (SCREEN-9), and the day's summary the decisions agents took that day (SCREEN-28, FLOW-34). The screen draws and calls its handlers: it reaches no
// service and holds nothing but the model it was last given.
// Given a frame (`createScreen({ frame })`, the live page's one frame per base screen), the screen builds none: on a computer it opens that frame's own bottom
// panel on its Feed tab (the panel's handlers stay the host's, which routes a chosen line through `openLine`); on a phone the Feed column stands in that
// frame's sheet at half. `set(null)` takes away only what the screen put there: the panel back to its line while it still stands open on Feed, the column
// out of the sheet while the sheet still holds it.

import { h } from "../dom.js";
import { createTabs, createFeedColumn, newPill, FEED_WORDS } from "../blocks/feed.js";
import { syncChildren, keepFocus } from "../blocks/children.js";
import { createDesktopFrame, createPhoneFrame, backdropOf, shows, heldLast } from "./frame.js";

/** @typedef {import("../blocks/feed-model.js").FeedLine} FeedLine */
/** @typedef {import("../blocks/feed.js").FeedModel} FeedModel */
/** @typedef {import("../blocks/team.js").TeamModel} TeamModel */
/** @typedef {import("./frame.js").Backdrop} Backdrop */
/** @typedef {import("./frame.js").LookOf} LookOf */
/** @typedef {import("./frame.js").FrameHandlers} FrameHandlers */
/** @typedef {import("./frame.js").Frame} Frame */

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
 * The frame's handlers, and `onOpen`, told what a line opens when it is chosen (the panel's own `onOpenLine` is called too, with the line's id). In a host's
 * frame, `onClose` hears the person close the feed on the phone (the sheet went down with the column); on a computer the panel's handle is the host's.
 * @typedef {FrameHandlers & { onOpen?: (target: LineTarget, line: FeedLine) => void, onClose?: () => void }} ScreenHandlers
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
 * The Feed column alone, as the phone's sheet holds it at half: the tabs Feed, Team and Replay with the pill, then the feed block's own column (the day
 * picker and the search field, the day's heading and its lines, each on two rows at this width, and every state the panel's column draws: Try again,
 * Back to today, the filter note, the not-accepted band with its Copy). This only puts the tabs above the block's column.
 * @param {{ onTab: (tab: string) => void, onJumpNew: () => void, onDay: (day: string) => void, onSearch: (text: string) => void,
 *   onOpenLine: (id: string) => void, onBackToToday: () => void, onRetry: () => void, onCopy: (command: string) => void, agentLook?: LookOf }} handlers
 */
export function createPhoneColumn(handlers) {
  const { onTab, onJumpNew } = handlers;
  const tabs = createTabs(onTab);
  tabs.select("feed");
  const gap = h("span", { class: "wb-scr-06-gap" });
  const head = h("div", { class: "pui-card-header wb-scr-06-phead" }, tabs.el, gap);
  const column = createFeedColumn(handlers);
  const el = h("div", { class: "pui-card wb-scr-06-pfeed" }, head, column.el);

  /** @param {{ newCount: number, feed: FeedModel }} model */
  function set({ newCount, feed }) {
    keepFocus(head, () => syncChildren(head, newCount > 0 ? [tabs.el, newPill(newCount, onJumpNew), gap] : [tabs.el, gap]));
    column.set(feed);
  }
  return { el, set, tabs, tools: column.tools, column };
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
  return { el, set, frame, openLine: route.open };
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
  const column = createPhoneColumn({ onTab: none, onJumpNew: none, onDay: none, onSearch: none, onBackToToday: none, onRetry: none, onCopy: none, ...handlers.panel,
    onOpenLine: route.open, agentLook });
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
  return { el, set, frame, column, openLine: route.open };
}

/**
 * Whether a computer frame's bottom panel stands open on `tab` now: what a screen hosted in it opened, and has not been changed by another since.
 * @param {ReturnType<typeof createDesktopFrame>} frame
 * @param {string} tab
 */
function panelOn(frame, tab) {
  if (!frame.panel || !frame.el.classList.contains("is-panel-open")) return false;
  return frame.panel.tabs.tabs.some((t) => t.getAttribute("data-tab") === tab && t.getAttribute("aria-selected") === "true");
}

/**
 * SCREEN-6 in a host's frame: on a computer the frame's own bottom panel opened on its Feed tab, on a phone the Feed column in the frame's sheet at half.
 * `set(null)` takes away only what the screen put there, and tells no handler; the sheet going down with the column tells `onClose`.
 * @param {{ frame: Frame, handlers?: ScreenHandlers, agentLook?: LookOf }} options
 */
export function createHostedScreen({ frame, handlers = {}, agentLook }) {
  /** @type {ActivityFeedModel | null} */
  let model = null;
  const route = routed(handlers, () => model);
  if (!("shell" in frame)) {
    const desk = frame;
    /** @param {ActivityFeedModel | null} next */
    const set = (next) => {
      const was = model;
      model = next;
      if (!desk.panel) return;
      if (next) {
        desk.panel.set({ view: "open", tab: "feed", newCount: next.newCount, feed: next.feed, team: next.team });
        desk.setPanel("open");
      } else if (was && panelOn(desk, "feed")) {
        desk.panel.set({ view: "closed", tab: "feed", newCount: was.newCount, feed: was.feed, team: was.team });
        desk.setPanel("closed");
      }
    };
    return { el: desk.el, set, frame: desk, column: null, openLine: route.open };
  }
  const phone = frame;
  const column = createPhoneColumn({ onTab: none, onJumpNew: none, onDay: none, onSearch: none, onBackToToday: none, onRetry: none, onCopy: none, ...handlers.panel,
    onOpenLine: route.open, agentLook });
  let quiet = false;
  // the sheet went down (its handle, a drag, Escape): the caller hears it once, when the sheet held this column
  phone.onSheetClose(() => {
    if (!model || !heldLast(phone, column.el)) return;
    model = null;
    if (!quiet && handlers.onClose) handlers.onClose();
  });
  /** @param {ActivityFeedModel | null} next */
  function set(next) {
    if (!next) {
      const held = shows(phone, column.el);
      quiet = true;
      try { if (held) phone.shell.sheet.close(); } finally { quiet = false; }
      model = null;
      return;
    }
    model = next;
    column.set(next);
    // put in the sheet when it opens, and again if another screen of the host was given the sheet meanwhile
    if (!shows(phone, column.el)) phone.shell.sheet.open({ el: column.el, name: FEED_WORDS.feedColumn, kind: "feed" });
  }
  return { el: phone.el, set, frame: phone, column, openLine: route.open };
}

/**
 * SCREEN-6. `layout` picks the board: "desk" the computer's frame with the bottom panel open (createDeskScreen), "phone" the phone shell with the sheet at
 * half (createPhoneScreen). `frame`, when given, is the host's frame the feed opens in (createHostedScreen; its layout is the frame's, and `backdrop` is not
 * used).
 * @param {{ layout?: "desk" | "phone", backdrop?: Backdrop, handlers?: ScreenHandlers, agentLook?: LookOf, frame?: Frame }} options
 */
export function createScreen({ layout = "desk", backdrop, frame, ...options }) {
  if (frame) return createHostedScreen({ frame, ...options });
  const own = { backdrop: backdropOf(backdrop), ...options };
  return layout === "phone" ? createPhoneScreen(own) : createDeskScreen(own);
}
