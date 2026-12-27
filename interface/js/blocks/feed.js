// @ts-check
// The feed panel (UB-05, SCREEN-6): the bottom panel over the world, with its handle on the top edge. Open on a computer it shows the Feed and the Team side by
// side, each half the width with a 1 px divider, the selected tab's column first; its header line holds the tabs Feed, Team and Replay (the clock icon before
// its word, always the last) and the pill "<n> new". Closed it is one line high: the same tabs, the pill and the newest line as a still marquee. Hidden, only
// its handle stays. The feed's column holds the day picker and the search field, then the day's lines, or its loading, empty, no-match, filtered, older-day,
// not-accepted and read-failed states; it is made alone too (`createFeedColumn`), for the phone's sheet at half under its own tabs. It draws and calls its
// handlers: it sends nothing, reads nothing and holds nothing.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { arrowNav } from "../frame/arrows.js";
import { syncChildren, keepFocus } from "./children.js";
import { loadingLine } from "./spinner.js";
import { feedLine, marquee } from "./feed-line.js";
import { createTeam } from "./team.js";
import { pillWords, filterNote } from "./feed-model.js";

/** The words of the feed panel, the boards' copy. */
export const FEED_WORDS = Object.freeze({
  tablist: "Bottom panel",
  tabs: Object.freeze([["feed", "Feed"], ["team", "Team"], ["replay", "Replay"]]),
  openName: "Feed and Team",
  closedName: "Feed, closed",
  feedColumn: "Feed",
  day: "Day",
  search: "Search the feed",
  lines: "Feed lines",
  loading: "Loading the feed...",
  noMatch: "No line matches.",
  emptyDay: "Nothing happened on this day.",
  backToToday: "Back to today",
  older: "Doing-now lines are kept for today and yesterday.",
  notAccepted: "This project's settings wait to be accepted. Until then its agents do not work.",
  copy: "Copy",
  readFailed: "The feed could not be read.",
  tryAgain: "Try again",
  hide: "Hide the feed",
  show: "Show the feed",
});

/**
 * The feed column's model. `state`: "ready" draws the lines (or the empty, no-match and filtered states), "loading" the loading line, "error" the read failure.
 * `older`: an older day than yesterday is shown (no doing-now line, the note says so). `filter`: the state word of the side list's filter while it hides lines.
 * `notAccepted`: the project's configuration is not accepted: the last lines dimmed and the band with the command. `days`: the picker's options, today first.
 * `groups`: the lines under one heading each (a search's results, by day, newest day first), in place of `heading` and `lines`, which still hold every
 * line. `error`: the sentence of the read-failed state when it is not the block's own (a read the service does not have).
 * @typedef {{ state: "ready" | "loading" | "error", days: { value: string, label: string }[], day: string, search?: string, heading?: string,
 *   lines: import("./feed-model.js").FeedLine[], older?: boolean, filter?: string | null, notAccepted?: { command: string } | null,
 *   groups?: { heading: string, lines: import("./feed-model.js").FeedLine[] }[], error?: string }} FeedModel
 */

/**
 * The panel's model. `view`: open, closed (one line) or hidden (the handle alone). `tab`: the selected tab, whose column comes first. `newCount`: the lines that
 * arrived while the person scrolled away; 0 draws no pill.
 * @typedef {{ view: "open" | "closed" | "hidden", tab: "feed" | "team", newCount: number, feed: FeedModel, team: import("./team.js").TeamModel }} PanelModel
 */

/**
 * The tabs Feed, Team and Replay, role tablist. The selected tab is the one Tab stop; the arrow keys, Home and End move the focus among them, and Enter or Space
 * (the button's own) selects the focused one.
 * @param {(tab: string) => void} onTab
 */
export function createTabs(onTab) {
  const el = h("div", { class: "wb-blk-feed-tabs", role: "tablist", "aria-label": FEED_WORDS.tablist });
  const tabs = FEED_WORDS.tabs.map(([key, word]) => {
    const tab = h("button", { class: "pui-btn pui-link pui-surface wb-blk-feed-tab", type: "button", role: "tab", "aria-selected": "false", tabindex: "-1", "data-tab": key, "data-key": `tab ${key}` },
      key === "replay" ? icon("clock", 16) : null, word);
    tab.addEventListener("click", () => onTab(key));
    return tab;
  });
  el.append(...tabs);
  el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (!["ArrowRight", "ArrowLeft", "Home", "End"].includes(event.key)) return;
    const at = tabs.indexOf(/** @type {HTMLElement} */ (document.activeElement));
    const last = tabs.length - 1;
    let next = 0;
    if (event.key === "ArrowRight") next = at < 0 || at === last ? 0 : at + 1;
    else if (event.key === "ArrowLeft") next = at <= 0 ? last : at - 1;
    else if (event.key === "End") next = last;
    event.preventDefault();
    tabs.forEach((tab, i) => tab.setAttribute("tabindex", i === next ? "0" : "-1"));
    tabs[next].focus();
  });
  /** @param {string} selected */
  function select(selected) {
    tabs.forEach((tab) => {
      const on = tab.getAttribute("data-tab") === selected;
      tab.setAttribute("aria-selected", String(on));
      tab.setAttribute("tabindex", on ? "0" : "-1");
    });
  }
  return { el, select, tabs };
}

/**
 * The pill "<n> new" after the tabs: it jumps to the newest line.
 * @param {number} count
 * @param {() => void} onJump
 */
export function newPill(count, onJump) {
  const words = pillWords(count);
  const pill = h("button", { class: "pui-chip pui-soft pui-theme wb-blk-feed-pill", type: "button", "aria-label": words.name, text: words.text, "data-key": "new" });
  pill.addEventListener("click", () => onJump());
  return pill;
}

/**
 * The panel's handle: "Hide the feed" (chevron down) on the open panel's top edge, "Show the feed" (chevron up) on the closed one's, or, with the panel hidden,
 * 6 px above the world's bottom edge.
 * @param {"open" | "closed" | "hidden"} view
 * @param {() => void} onHandle
 */
export function feedHandle(view, onHandle) {
  const handle = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-feed-handle", type: "button" });
  handle.addEventListener("click", () => onHandle());
  setHandle(handle, view);
  return handle;
}

/**
 * Bring a handle to a view in place (a re-render never takes a focused handle out of the page).
 * @param {HTMLElement} handle
 * @param {"open" | "closed" | "hidden"} view
 */
function setHandle(handle, view) {
  const open = view === "open";
  const word = open ? FEED_WORDS.hide : FEED_WORDS.show;
  handle.setAttribute("class", `pui-btn pui-outline pui-surface wb-blk-feed-handle ${view === "hidden" ? "is-closed" : "is-attached"}`);
  handle.setAttribute("aria-label", word);
  handle.setAttribute("title", word);
  handle.setAttribute("aria-expanded", String(open));
  handle.replaceChildren(icon(open ? "chevron-down" : "chevron-up", 16));
}

/**
 * The day picker and the search field.
 * @param {{ onDay: (day: string) => void, onSearch: (text: string) => void }} handlers
 */
export function createTools({ onDay, onSearch }) {
  const day = /** @type {HTMLSelectElement} */ (h("select", { class: "pui-input wb-blk-feed-day", "aria-label": FEED_WORDS.day }));
  day.addEventListener("change", () => onDay(String(day.value)));
  const input = /** @type {HTMLInputElement} */ (h("input", { class: "pui-input", type: "search", placeholder: FEED_WORDS.search, "aria-label": FEED_WORDS.search }));
  input.addEventListener("input", () => onSearch(String(input.value)));
  const el = h("div", { class: "wb-blk-feed-tools" }, day,
    h("label", { class: "pui-input-group wb-blk-feed-search" }, h("span", { class: "pui-addon", "aria-hidden": "true" }, icon("search", 16)), input));
  /** @param {{ days: { value: string, label: string }[], day: string, search?: string }} model */
  function set({ days, day: chosen, search = "" }) {
    const have = Array.from(day.children).map((o) => `${o.getAttribute("value")}\n${o.textContent}`).join("\n\n");
    const want = days.map((d) => `${d.value}\n${d.label}`).join("\n\n");
    if (have !== want) day.replaceChildren(...days.map((d) => h("option", { value: d.value, text: d.label })));
    if (day.value !== chosen) day.value = chosen;
    if (input.value !== search) input.value = search;   // the field keeps what is typed: it is never rebuilt
  }
  return { el, set, day, input };
}

/**
 * A note with its icon: muted (info) or error.
 * @param {"muted" | "error"} tone
 * @param {string} text
 * @param {"p" | "div"} [tag]
 */
function note(tone, text, tag = "p") {
  return h(tag, { class: `wb-blk-note pui-soft pui-${tone}`, role: tone === "error" ? "alert" : "status" }, icon(tone === "error" ? "circle-alert" : "info", 16), h("span", { class: "wb-blk-note-text", text }));
}

/**
 * The Feed column alone: the day picker and the search field, then the day's lines or its loading, empty, no-match, filtered, older-day, not-accepted and
 * read-failed states. The panel holds it beside the Team; a phone's sheet at half holds it under its own tabs (SCREEN-6). It keeps the container its narrow
 * layout reads, so at 560 px or less each line takes two rows: who sent it on the first, its icon and text on the second.
 * @param {{ onDay: (day: string) => void, onSearch: (text: string) => void, onOpenLine: (id: string) => void, onBackToToday: () => void, onRetry: () => void,
 *   onCopy: (command: string) => void, agentLook?: import("./feed-avatar.js").LookOf }} handlers
 */
export function createFeedColumn(handlers) {
  const { onOpenLine, onBackToToday, onRetry, onCopy, agentLook } = handlers;
  const tools = createTools(handlers);
  const body = h("div", { class: "pui-card-content wb-blk-feed-body" });
  const el = h("div", { class: "wb-blk-feed-col wb-blk-feedcol", role: "region", "aria-label": FEED_WORDS.feedColumn }, tools.el, body);
  // the error notes are made once and stay in place while their state stands: a new node with role alert would be announced again on every redraw
  let readFailed = note("error", FEED_WORDS.readFailed, "div");
  const notAccepted = note("error", FEED_WORDS.notAccepted, "div");

  /** @param {FeedModel} feed */
  function feedContent(feed) {
    /** @type {HTMLElement[]} */
    const out = [];
    if (feed.state === "loading") return [loadingLine(FEED_WORDS.loading)];
    if (feed.state === "error") {
      const said = feed.error || FEED_WORDS.readFailed;
      if (readFailed.textContent !== said) readFailed = note("error", said, "div");
      const retry = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-feed-btn", type: "button", text: FEED_WORDS.tryAgain, "data-key": "again" });
      retry.addEventListener("click", () => onRetry());
      return [readFailed, h("div", { class: "wb-blk-feed-empty" }, retry)];
    }
    const list = (lines = feed.lines, of = "") => {
      const ul = h("ul", { class: `pui-list wb-blk-feed-list${feed.notAccepted ? " is-dim" : ""}`, "aria-label": FEED_WORDS.lines, tabindex: "-1", "data-key": `lines ${of}` },
        ...lines.map((line) => feedLine(line, { onOpen: onOpenLine, agentLook })));
      arrowNav(ul, ".wb-blk-feed-line");
      return ul;
    };
    const heading = (text = feed.heading || "") => h("div", { class: "wb-blk-group-label", role: "heading", "aria-level": "3", text });
    if (feed.groups && feed.groups.length && !feed.notAccepted) {
      for (const group of feed.groups) out.push(heading(group.heading), list(group.lines, group.heading));
      return out;
    }
    if (feed.notAccepted) {
      const command = feed.notAccepted.command;
      const copy = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-feed-copy", type: "button", text: FEED_WORDS.copy, "data-key": "copy" });
      copy.addEventListener("click", () => onCopy(command));
      if (feed.lines.length) out.push(heading(), list());
      out.push(notAccepted, h("div", { class: "wb-blk-feed-cmd" }, h("code", { class: "wb-blk-t-code wb-blk-feed-cmd-code", text: command }), copy));
      return out;
    }
    if (feed.filter) out.push(note("muted", filterNote(feed.filter)));
    if (feed.lines.length) {
      out.push(heading());
      if (feed.older) out.push(note("muted", FEED_WORDS.older));
      out.push(list());
      return out;
    }
    if (feed.filter) return out;   // the filter hides every line: its note takes the place of the empty state
    if (feed.search) return [h("div", { class: "wb-blk-feed-empty", role: "status" }, h("p", { text: FEED_WORDS.noMatch }))];
    const empty = h("div", { class: "wb-blk-feed-empty", role: "status" }, h("p", { text: FEED_WORDS.emptyDay }));
    if (feed.days.length && feed.day === feed.days[0].value) return [empty];   // today itself is empty: there is no day to go back to
    const back = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-feed-btn", type: "button", text: FEED_WORDS.backToToday, "data-key": "today" });
    back.addEventListener("click", () => onBackToToday());
    empty.append(back);
    return [empty];
  }

  /** @param {FeedModel} feed */
  function set(feed) {
    tools.set(feed);
    keepFocus(body, () => syncChildren(body, feedContent(feed)));   // a kept error note stays in place; a line keeps the focus by its key
    if (feed.state === "loading") body.setAttribute("aria-busy", "true"); else body.removeAttribute("aria-busy");
  }
  return { el, set, tools };
}

/**
 * The feed panel.
 * @param {{ onTab: (tab: string) => void, onJumpNew: () => void, onHandle: () => void, onDay: (day: string) => void, onSearch: (text: string) => void,
 *   onOpenLine: (id: string) => void, onBackToToday: () => void, onRetry: () => void, onCopy: (command: string) => void, onErase: () => void,
 *   onSend: (text: string) => void, onDraft?: (text: string) => void, agentHref: (agent: string) => string, agentLook?: import("./feed-avatar.js").LookOf }} handlers
 */
export function createFeed(handlers) {
  const { onTab, onJumpNew, onHandle, agentHref, agentLook } = handlers;
  const el = h("div", { class: "wb-blk wb-blk-feed-wrap" });
  const card = h("section", { class: "pui-card wb-blk-feed", role: "region" });
  const tabs = createTabs(onTab);
  const gap = h("span", { class: "wb-blk-head-gap" });
  const head = h("div", { class: "pui-card-header wb-blk-feed-head" }, tabs.el);
  const column = createFeedColumn(handlers);
  const tools = column.tools;
  const feedCol = column.el;
  const divider = h("div", { class: "wb-blk-feed-div", role: "separator", "aria-orientation": "vertical" });
  const team = createTeam(handlers);
  const cols = h("div", { class: "wb-blk-feed-cols" });
  const handle = feedHandle("open", onHandle);

  /** @param {PanelModel} model */
  function set({ view, tab, newCount, feed, team: teamModel }) {
    tabs.select(tab);
    const pill = newCount > 0 ? newPill(newCount, onJumpNew) : null;
    const newest = feed.lines.find((line) => line.kind !== "summary") || feed.lines[0];
    const line = view === "closed" && newest ? marquee(newest, { agentHref, agentLook }) : null;
    column.set(feed);
    team.set(teamModel);
    // the pill goes once the newest line is reached: a focus on it goes to the lines, else to the chosen tab, never to the head itself
    keepFocus(head, () => syncChildren(head, [tabs.el, ...(pill ? [pill] : []), line || gap]), (key) => (key === "new"
      ? /** @type {HTMLElement | null} */ ((view === "open" && column.el.querySelector(".wb-blk-feed-list")) || tabs.el.querySelector('[aria-selected="true"]')) : null));
    // two columns that would say the same sentence in place of their content: only the chosen tab's stands, and says it once
    const twice = typeof teamModel.unavailable === "string" && feed.state === "error" && feed.error === teamModel.unavailable;
    const [first, other] = tab === "team" ? [team.el, feedCol] : [feedCol, team.el];
    cols.setAttribute("class", twice ? "wb-blk-feed-cols is-one" : "wb-blk-feed-cols");
    // the selected tab's column comes first, in the page's order as on screen, so the focus order is the order seen
    syncChildren(cols, twice ? [first] : [first, divider, other]);
    card.setAttribute("class", `pui-card wb-blk-feed${view === "open" ? " is-open" : ""}${tab === "team" ? " is-team-first" : ""}`);
    card.setAttribute("aria-label", view === "open" ? FEED_WORDS.openName : FEED_WORDS.closedName);
    syncChildren(card, view === "open" ? [head, cols] : [head]);
    setHandle(handle, view);
    el.setAttribute("class", `wb-blk wb-blk-feed-wrap${view === "hidden" ? " is-hidden" : ""}`);
    syncChildren(el, view === "hidden" ? [handle] : [card, handle]);
  }
  return { el, set, team, tools, tabs };
}
