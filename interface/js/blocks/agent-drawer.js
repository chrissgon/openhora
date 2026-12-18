// @ts-check
// The agent drawer (UB-08, SCREEN-4): the 380 px right drawer for one agent. The head (avatar, name and state, role, Close; Follow and Pause, or Resume
// while the mode is stopped; the reception's three links) stays above the tab bar (Now, Chat, Profile, Settings); the open tab's sections scroll inside the
// body; the Chat tab alone has the composer at its foot. Before the first read: the name, the spinner and one line, no tab bar. It draws and calls its
// handlers: it sends nothing, reads nothing and holds nothing but the composer's draft.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { syncChildren, keepFocus } from "./children.js";
import { loadingLine } from "./spinner.js";
import { avatar, note, section, rowList } from "./agent-parts.js";
import { TABS, stateWord, drawerName, tabForKey } from "./agent-model.js";
import { nowTab, decisionRow } from "./agent-now.js";
import { chatSection, laneLines, createComposer } from "./agent-chat.js";
import { profileTab } from "./agent-profile.js";
import { settingsTab } from "./agent-settings.js";

/**
 * @typedef {{ name: string, role: string, state?: string, stopped?: boolean, reception?: boolean, inConfig?: boolean }} AgentHead
 * @typedef {{ state: "loading" | "ready", agent: AgentHead, tab?: string,
 *   now?: Parameters<typeof nowTab>[0], chat?: { messages: import("./agent-chat.js").Message[], lane?: import("./agent-chat.js").Lane | null },
 *   profile?: Parameters<typeof profileTab>[0], settings?: Parameters<typeof settingsTab>[0] }} DrawerModel
 * @typedef {import("./agent-now.js").NowHandlers & import("./agent-chat.js").ChatHandlers & import("./agent-profile.js").ProfileHandlers & import("./agent-settings.js").SettingsHandlers
 *   & { onClose: () => void, onFollow: () => void, onPause: () => void, onResume: () => void, onTab: (tab: string) => void, onSend: (text: string) => void, id?: string }} DrawerHandlers
 */

/** The reception's head links, one per line, each with its icon (agents REQ-87): [word, icon, href kind]. */
export const RECEPTION_LINKS = Object.freeze([["Team", "users", "team"], ["Setup guide", "book-open", "guide"], ["Messages between agents", "message-square", "audit"]]);

/** @param {DrawerHandlers} handlers */
export function createAgentDrawer(handlers) {
  const { onClose, onFollow, onPause, onResume, onTab, onSend, href, lookOf, id } = handlers;
  const el = h("section", { class: "pui-card wb-blk wb-blk-agd", role: "region", ...(id ? { id } : {}) });
  el.addEventListener("keydown", (/** @type {{ key: string }} */ event) => { if (event.key === "Escape") onClose(); });

  // made once: a re-render never takes the focused Close, Pause or tab out of the page
  const close = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Close", title: "Close" }, icon("x", 16));
  close.addEventListener("click", () => onClose());
  const follow = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-agd-act", type: "button" }, icon("eye", 16), h("span", { text: "Follow" }));
  follow.addEventListener("click", () => onFollow());
  const pause = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-agd-act", type: "button" });
  let stopped = false;
  pause.addEventListener("click", () => (stopped ? onResume() : onPause()));
  const tabs = TABS.map((word) => {
    const tab = h("button", { class: "pui-btn pui-link pui-surface wb-blk-agd-tab wb-blk-inset-focus", type: "button", role: "tab", text: word });
    tab.addEventListener("click", () => onTab(word));
    return tab;
  });
  const bar = h("div", { class: "wb-blk-agd-tabs", role: "tablist", "aria-label": "Agent drawer" }, ...tabs);
  let current = TABS[0];
  bar.addEventListener("keydown", (/** @type {{ key: string, preventDefault: () => void }} */ event) => {
    const next = tabForKey(current, event.key);
    if (!next) return;
    event.preventDefault();
    current = next;   // the next key moves on from here, even before the screen re-renders on the tab
    onTab(next);   // the arrows move to the tab and open it (agents REQ-94)
    tabs[TABS.indexOf(next)].focus();
  });
  const head = h("div", { class: "pui-card-header wb-blk-agd-head" });
  const foot = h("div", { class: "wb-blk-agd-foot" });
  // the body is made once too, so that a re-render on the same tab keeps where the person scrolled to
  const body = h("div", { class: "pui-card-content wb-blk-agd-body" });
  let shown = "";
  /** @type {ReturnType<typeof createComposer> | null} */
  let composer = null;
  let composerFor = "";

  /** @param {DrawerModel} model */
  function set(model) {
    const agent = model.agent;
    const tab = TABS.includes(model.tab || "") ? /** @type {string} */ (model.tab) : TABS[0];
    const loading = model.state === "loading";
    const inConfig = agent.inConfig !== false;
    current = tab;
    stopped = Boolean(agent.stopped);
    el.setAttribute("aria-label", drawerName({ name: agent.name, tab, loading, paused: stopped, outside: !inConfig }));
    if (loading) el.setAttribute("aria-busy", "true"); else el.removeAttribute("aria-busy");
    const look = lookOf ? lookOf(agent.name) : undefined;

    // the head: the identity row, then (when the agent is in the configuration and read) Follow and Pause or Resume, then the reception's links
    const nameEl = h("h2", { class: "wb-blk-t-title wb-blk-agd-name", title: loading ? null : agent.name, text: agent.name });
    /** @type {HTMLElement} */
    let who;
    if (loading) who = h("div", { class: "wb-blk-agd-who" }, nameEl);
    else {
      const word = inConfig ? h("span", { class: `wb-blk-t-small wb-blk-agd-sw is-${agent.state}`, text: stateWord(agent.state) }) : h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "not in the configuration" });
      who = h("div", { class: "wb-blk-agd-who" },
        h("div", { class: "wb-blk-agd-nameline" }, nameEl, h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-dot", "aria-hidden": "true", text: "·" }), word),
        h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-role", title: agent.role, text: agent.role }));
    }
    const mark = loading ? "loading" : inConfig ? agent.state : undefined;
    const id = h("div", { class: "wb-blk-agd-id" }, avatar({ name: agent.name, state: mark, look }), who, close);
    /** @type {HTMLElement[]} */
    const rows = [id];
    if (!loading && inConfig) {
      follow.setAttribute("aria-label", `Follow ${agent.name}`);
      pause.setAttribute("aria-label", `${stopped ? "Resume" : "Pause"} ${agent.name}`);
      pause.replaceChildren(icon(stopped ? "play" : "pause", 16), h("span", { text: stopped ? "Resume" : "Pause" }));
      rows.push(h("div", { class: "wb-blk-agd-bar" }, follow, pause));
      if (agent.reception) {
        rows.push(h("div", { class: "wb-blk-agd-links", role: "group", "aria-label": "Reception links" },
          ...RECEPTION_LINKS.map(([word, glyph, kind]) => h("a", { class: "pui-btn pui-link pui-theme wb-blk-agd-link", href: href(kind, agent.name) }, icon(glyph, 16), h("span", { text: word })))));
      }
    }
    syncChildren(head, rows);

    tabs.forEach((t, i) => {
      const on = TABS[i] === tab;
      t.setAttribute("aria-selected", String(on));
      t.setAttribute("tabindex", on ? "0" : "-1");
    });

    const view = loading ? "loading" : `${agent.name} ${tab}`;
    if (view !== shown) { body.scrollTop = 0; shown = view; }
    body.classList.remove("is-chat");
    body.removeAttribute("role");
    body.removeAttribute("aria-label");
    /** @type {HTMLElement[]} */
    const content = [];
    /** @type {HTMLElement[]} */
    const parts = [head];
    if (loading) {
      content.push(loadingLine(`Loading ${agent.name}...`));
      parts.push(body);
    } else if (!inConfig) {
      // agents EDGE-5: no state, Follow or Pause; Needs you still lists the open decision so that it can be reached
      body.setAttribute("role", "tabpanel");
      body.setAttribute("aria-label", tab);
      const needs = model.now ? model.now.needs : [];
      content.push(note("warn", `${agent.name} is not in the configuration. Her open decision still counts in "waiting for you".`),
        section("Needs you", needs.length ? [rowList(needs.map((item) => decisionRow(item, handlers.onOpenDecision)))] : [], { count: needs.length }));
      parts.push(bar, body);
    } else {
      body.setAttribute("role", "tabpanel");
      body.setAttribute("aria-label", tab);
      if (tab === "Now" && model.now) content.push(...nowTab(model.now, handlers));
      if (tab === "Chat" && model.chat) {
        if (model.chat.messages.length) body.classList.add("is-chat");
        content.push(chatSection(model.chat.messages, agent, handlers));
      }
      if (tab === "Profile" && model.profile) content.push(...profileTab(model.profile, agent, handlers));
      if (tab === "Settings" && model.settings) content.push(...settingsTab(model.settings, handlers));
      parts.push(bar, body);
      if (tab === "Chat") {
        if (!composer || composerFor !== agent.name) { composer = createComposer({ name: agent.name, onSend }); composerFor = agent.name; }
        const lane = model.chat ? model.chat.lane : null;
        syncChildren(foot, [...(lane ? laneLines(lane, handlers.onCopy) : []), composer.el]);   // the composer and its draft stay in place
        parts.push(foot);
      }
    }
    keepFocus(el, () => { body.replaceChildren(...content); syncChildren(el, parts); });
  }
  return { el, set, tabs, composer: () => composer };
}
