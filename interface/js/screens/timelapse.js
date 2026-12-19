// @ts-check
// SCREEN-11, the timelapse (boards s11-c, s11-p, s11-c-mini and s11-p-mini): the building replayed. The chrome of the building stays as it is (the top bar,
// the follow bar, the left list, the agent rail, the decision toast and the world controls on a computer; the icon bar, the spend row, the follow bar and the
// agents' row on the phone), live and untinted. Over the world only: the replay's tint and the "Replay HH:MM" badge (UB-12). The bottom panel is the one
// panel it always is, on its Replay tab: open, the tabs Feed, Team and Replay (UB-05's tabs) over the replay's controls and time bar (UB-12); closed, the
// same tabs and after them the mini player in place of the marquee. On the phone the sheet (UB-19) holds the same two: the line, collapsed, and the open tab
// at half. The screen draws and calls its handlers: the caller runs the replay (the clock, the day's record) and hands the state back with `set`.
// Given a frame (`createScreen({ frame })`, the live page's one frame per base screen), the screen builds none. While the replay is on (a model set), the tint
// and the badge stand over that frame's world; on a computer the replay's panel takes the place of the frame's bottom panel, which is put away until the
// replay ends; on a phone the frame's sheet holds the replay's line and tab. `set(null)` ends it: the screen takes away what it put there and gives the
// frame back its world, its bottom panel as it stood (the frame's feed line in the phone's sheet), and the sheet's position when nothing else holds the
// sheet. In a host's frame Escape ends the replay only from the replay's own parts; elsewhere it is the host's.

import { h } from "../dom.js";
import { createDesktopFrame, createPhoneFrame, backdropOf } from "./frame.js";
import { createTabs, feedHandle } from "../blocks/feed.js";
import { createReplayBody } from "../blocks/replay-body.js";
import { createMiniPlayer } from "../blocks/mini-player.js";
import { replayBadge, replayTint, replayKeyOf } from "../blocks/replay-tab.js";

/** @typedef {import("./frame.js").Backdrop} Backdrop */
/** @typedef {import("./frame.js").LookOf} LookOf */
/** @typedef {import("./frame.js").FrameHandlers} FrameHandlers */
/** @typedef {import("./frame.js").Frame} Frame */
/** @typedef {import("../blocks/replay-body.js").ReplayModel} ReplayModel */
/** @typedef {import("../blocks/replay-model.js").Task} Task */

/**
 * The screen's model. `view`: the bottom panel open on its Replay tab (the phone's sheet at half) or closed to its one line with the mini player (the sheet
 * collapsed). `replay`: the replay's state as UB-12 draws it (the day, the speed, the playhead's minute, the lanes).
 * @typedef {{ view: "open" | "closed", replay: ReplayModel }} TimelapseModel
 */

/**
 * What the screen asks of its caller. The replay's controls (play, pause, the two change buttons, the day, the speeds, the bar, the Agents filter, "Back to
 * live" and Escape) only call these; selecting Feed or Team ends the replay (`onTab`); `onView` tells the caller the panel was opened or closed, which the
 * screen has already drawn. `frame` gives the chrome's blocks their handlers.
 * @typedef {{
 *   onPlay?: () => void, onPause?: () => void, onPrevious?: () => void, onNext?: () => void, onDay?: (day: "today" | "yesterday") => void,
 *   onSpeed?: (speed: number) => void, onSeek?: (minute: number) => void, onAgents?: (shown: string[]) => void, onBack?: () => void,
 *   onTab?: (tab: "feed" | "team") => void, onView?: (view: "open" | "closed") => void, taskHref?: (task: Task) => string, frame?: FrameHandlers,
 * }} TimelapseHandlers
 */

/** The boards' words for the panel's region. */
export const WORDS = Object.freeze({ open: "Replay", closed: "Replay, closed" });

const none = () => {};

/**
 * The replay's handlers, each one the caller's or one that does nothing.
 * @param {TimelapseHandlers} handlers
 */
function replayHandlers(handlers) {
  return {
    onPlay: handlers.onPlay || none, onPause: handlers.onPause || none, onPrevious: handlers.onPrevious || none, onNext: handlers.onNext || none,
    onDay: handlers.onDay || none, onSpeed: handlers.onSpeed || none, onSeek: handlers.onSeek || none, onAgents: handlers.onAgents || none,
    onBack: handlers.onBack || none,
  };
}

/**
 * The tabs of the bottom panel (UB-05's own: Feed, Team and Replay with its clock), Replay selected. Feed or Team ends the replay.
 * @param {TimelapseHandlers} handlers
 */
function replayTabs(handlers) {
  const tabs = createTabs((tab) => { if ((tab === "feed" || tab === "team") && handlers.onTab) handlers.onTab(tab); });
  tabs.select("replay");
  return tabs;
}

/**
 * The mini player's model from the replay's: play is disabled while loading and on a day with no record.
 * @param {ReplayModel} replay
 */
function miniModel(replay) {
  return { playback: replay.playback, minute: replay.minute, span: replay.span, blank: replay.status !== "ready" };
}

/**
 * The timelapse screen. `frame`, when given, is the host's frame the replay is drawn in (its layout is the frame's, and `backdrop` and `handlers.frame` are
 * not used); the model may then be null, which ends the replay on that frame.
 * @param {{ layout?: "desk" | "phone", backdrop?: Backdrop, handlers?: TimelapseHandlers, agentLook?: LookOf, frame?: Frame }} options
 */
export function createScreen({ layout = "desk", backdrop, handlers = {}, agentLook, frame: host }) {
  const on = replayHandlers(handlers);
  const phone = host ? "shell" in host : layout === "phone";
  const body = createReplayBody({ ...on, taskHref: handlers.taskHref, agentLook });
  const mini = createMiniPlayer({ onPlay: on.onPlay, onPause: on.onPause, onPrevious: on.onPrevious, onNext: on.onNext, onBack: on.onBack, phone });
  const openTabs = replayTabs(handlers);
  const lineTabs = replayTabs(handlers);
  const badge = h("div", { class: "wb-scr-11-badge" });
  const tint = replayTint();

  /** @type {TimelapseModel | null} */
  let model = null;

  // the open tab: the tabs with the flexible gap after them, then the controls and the time bar
  const openHead = h("div", { class: "pui-card-header wb-scr-11-head" }, openTabs.el, h("span", { class: "wb-scr-11-gap" }));
  // the closed line: the tabs, then the mini player in place of the marquee (its progress line on the line's bottom edge)
  const lineHead = h("div", { class: `pui-card-header wb-scr-11-head is-line${phone ? " is-phone" : ""}` }, lineTabs.el, mini.el);

  /** @param {"open" | "closed"} view */
  function toView(view) {
    if (!model || model.view === view) return;
    model = { ...model, view };
    draw();
    if (handlers.onView) handlers.onView(view);
  }

  /** @type {ReturnType<typeof createDesktopFrame> | ReturnType<typeof createPhoneFrame>} */
  let frame;
  /** @type {() => void} */
  let drawPanel;
  /** Put the replay's parts in the host's frame (`start`) or take them away (`stop`); nothing to do in a frame of the screen's own. */
  let start = () => {};
  let stop = () => {};
  /** The parts of the replay that Escape ends it from, in a host's frame. @type {HTMLElement[]} */
  const own = [];

  if (phone) {
    const pframe = host && "shell" in host ? host : createPhoneFrame({ backdrop: backdropOf(backdrop), parts: { list: false, toasts: false, panel: false },
      handlers: handlers.frame, agentLook });
    frame = pframe;
    const sheetTab = h("div", { class: "wb-scr-11-sheet" }, openHead, body.el);
    const sheet = pframe.shell.sheet;
    own.push(sheetTab, lineHead);
    if (!host) {
      // the world with the tint and the badge over it, put back in the shell's world place
      pframe.shell.put("world", h("div", { class: "wb-scr-11-world" }, pframe.world, tint, badge));
      sheet.setLine({ el: lineHead, name: WORDS.open }, { el: sheetTab, name: WORDS.open });
    } else {
      // what the host put in the shell's world place (its world, or the frame's lift around it), read when the replay starts
      /** @type {HTMLElement} */
      let placed = pframe.world;
      const world = h("div", { class: "wb-scr-11-world" });
      start = () => {
        placed = /** @type {HTMLElement} */ (pframe.el.querySelector(".wb-scr-pworld") || pframe.world);
        world.replaceChildren(placed, tint, badge);
        pframe.shell.put("world", world);
        sheet.setLine({ el: lineHead, name: WORDS.open }, { el: sheetTab, name: WORDS.open });
      };
      stop = () => {
        applied = null;
        world.replaceChildren();
        pframe.shell.put("world", placed);
        // the sheet's line goes back to the frame's feed line, and the sheet to its line when it showed the replay's tab
        if (sheet.content() === null && sheet.position() !== "collapsed") sheet.setPosition("collapsed");
        sheet.setLine(pframe.panel ? { el: pframe.panel.el, name: "Feed" } : { el: h("div"), name: "" });
      };
    }
    // the position the screen last put the sheet at, or last saw it at: a position that differs is the person's own (the grip, a drag, Escape), and the
    // screen takes it as the view instead of forcing the sheet back (the next set, on every tick of the clock, keeps where the person put it)
    /** @type {string | null} */
    let applied = null;
    const seen = () => {
      // in a host's frame the sheet may hold another screen's content, or no replay at all: its moves are not the replay's
      if (host && (!model || sheet.content() !== null)) return false;
      const position = sheet.position();
      if (applied === null || position === applied) return false;
      applied = position;
      toView(position === "collapsed" ? "closed" : "open");
      return true;
    };
    // the sheet moves itself on its grip, a drag and Escape: the screen hears it as the event leaves the sheet, after the sheet's own handlers
    for (const type of ["click", "keydown", "pointerup", "pointercancel"]) sheet.el.addEventListener(type, () => { seen(); });
    // a tap on the line outside its buttons opens the sheet on its Replay tab
    lineHead.addEventListener("click", (/** @type {Event} */ event) => {
      if (event.target !== lineHead && event.target !== lineTabs.el) return;
      seen();
      toView("open");
    });
    drawPanel = () => {
      if (!model || seen()) return;
      if (host && sheet.content() !== null) return;   // another screen of the host holds the sheet: the replay waits under it
      const position = sheet.position();
      if (model.view === "closed" && position !== "collapsed") sheet.setPosition("collapsed");
      if (model.view === "open" && position === "collapsed") sheet.setPosition("half");
      applied = sheet.position();
    };
  } else {
    const dframe = host && !("shell" in host) ? host : createDesktopFrame({ backdrop: backdropOf(backdrop), parts: { panel: false }, handlers: handlers.frame,
      agentLook });
    frame = dframe;
    const card = h("section", { class: "pui-card wb-scr-11-card", role: "region" });
    const panel = h("div", { class: "wb-scr-panel wb-scr-11-panel" }, card);
    own.push(panel);
    if (!host) {
      dframe.world.append(tint, badge);
      dframe.el.classList.add("wb-scr-11-desk");   // the replay's open panel stands at the board's height (its section of screens.css)
      dframe.el.insertBefore(panel, dframe.overlay);
      dframe.el.classList.add("has-panel");   // the replay's panel is the bottom panel: the list, the rail, the toasts and the controls stand above it
    } else {
      // the host's bottom panel, put away while the replay's stands in its place, and how it stood
      const feed = dframe.panel ? dframe.panel.el : null;
      const hostPanel = feed ? /** @type {HTMLElement[]} */ (Array.from(dframe.el.children)).find((n) => n.contains(feed)) || null : null;
      /** @type {{ view: import("./frame.js").PanelView, hasPanel: boolean } | null} */
      let before = null;
      start = () => {
        const classes = dframe.el.classList;
        const view = classes.contains("is-panel-open") ? "open" : classes.contains("is-panel-hidden") ? "hidden" : "closed";
        before = { view, hasPanel: classes.contains("has-panel") };
        dframe.world.append(tint, badge);
        classes.add("wb-scr-11-desk", "has-panel");
        if (hostPanel) hostPanel.hidden = true;
        dframe.el.insertBefore(panel, dframe.overlay);
      };
      stop = () => {
        tint.remove();
        badge.remove();
        panel.remove();
        drawnView = null;
        if (hostPanel) hostPanel.hidden = false;
        dframe.el.classList.remove("wb-scr-11-desk");
        if (before) {
          if (!before.hasPanel) dframe.el.classList.remove("has-panel");
          dframe.setPanel(before.view);
        }
        before = null;
      };
    }
    /** @type {"open" | "closed" | null} */
    let drawnView = null;
    /** @type {HTMLElement | null} */
    let handle = null;
    // the card's children and the handle change only with the view: a plain set (every tick of the clock, every control) updates the blocks in place and
    // leaves every node where it is, so the focus stays on the control the person is using
    drawPanel = () => {
      if (!model || model.view === drawnView) return;
      const view = model.view;
      const open = view === "open";
      drawnView = view;
      card.setAttribute("class", `pui-card wb-scr-11-card${open ? " is-open" : ""}`);
      card.setAttribute("aria-label", open ? WORDS.open : WORDS.closed);
      card.replaceChildren(...(open ? [openHead, body.el] : [lineHead]));
      const old = handle;
      const focused = Boolean(old) && document.activeElement === old;
      const next = feedHandle(view, () => toView(open ? "closed" : "open"));
      handle = next;
      if (old) old.remove();
      panel.append(next);
      if (focused) next.focus();
      dframe.setPanel(view);
    };
  }

  // Escape ends the replay, as "Back to live" does. A part that handles Escape itself stops it first (the sheet, a tooltip) or marks it handled (a menu);
  // an Escape from the top bar is the top bar's (it closes the open switcher, spend or settings popover), never the replay's. In a host's frame only an
  // Escape from the replay's own parts ends it, and only while it is on: the host's layers order every other Escape
  const top = "top" in frame && frame.top ? frame.top.el : null;
  frame.el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.defaultPrevented || event.isComposing) return;
    if (top && event.target && top.contains(/** @type {Node} */ (event.target))) return;
    if (host && (!model || !own.some((part) => event.target && part.contains(/** @type {Node} */ (event.target))))) return;
    if (replayKeyOf(event) === "back") on.onBack();
  });

  /** Whether the replay's parts stand in the host's frame now. */
  let started = false;

  function draw() {
    if (!model) return;
    if (!started) { started = true; start(); }
    const replay = model.replay;
    body.set(replay);
    mini.set(miniModel(replay));
    badge.replaceChildren(replayBadge(replay.minute));
    drawPanel();
  }

  /** @param {TimelapseModel | null} next */
  function set(next) {
    model = next;
    if (!next) {
      if (started) { started = false; stop(); }
      return;
    }
    draw();
  }

  /** Put the focus on the Replay tab, as opening the replay does. */
  function focusTab() {
    const tabs = model && model.view === "closed" ? lineTabs : openTabs;
    tabs.tabs[2].focus();
  }

  return { el: frame.el, set, frame, body, mini, focusTab };
}
