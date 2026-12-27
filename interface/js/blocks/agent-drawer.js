// @ts-check
// The agent drawer (UB-08, SCREEN-4): the 380 px right drawer for one agent. The head (avatar, name and state, role, Close; Follow and Pause, or Resume
// while the mode is stopped; the reception's three links) stays above the tab bar (Now, Chat, Profile, Settings); the open tab's sections scroll inside the
// body; the Chat tab alone has the composer at its foot. Before the first read: the name, the spinner and one line, no tab bar. It draws and calls its
// handlers: it sends nothing, reads nothing and holds nothing but the drafts (the composer's, the Profile text's, the Memory editor's). Where the caller
// keeps what was typed (`textOf`, `onText`), the fields show what it keeps and tell it what is typed.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { syncChildren, holdFocus, stampKeys } from "./children.js";
import { loadingLine } from "./spinner.js";
import { avatar, section, rowList } from "./agent-parts.js";
import { note } from "./dialog.js";
import { TABS, stateWord, drawerName, tabForKey } from "./agent-model.js";
import { nowTab, decisionRow } from "./agent-now.js";
import { stateParts } from "./place-panel.js";
import { chatSection, laneLines, createComposer } from "./agent-chat.js";
import { profileTab, createFieldKeeper } from "./agent-profile.js";
import { settingsTab } from "./agent-settings.js";

/**
 * @typedef {{ name: string, shown?: string, role: string, state?: string, stopped?: boolean, reception?: boolean, inConfig?: boolean }} AgentHead
 * @typedef {{ scope?: string, state: "loading" | "ready" | "closed", agent: AgentHead, tab?: string,
 *   now?: Parameters<typeof nowTab>[0], chat?: { messages: import("./agent-chat.js").Message[], lane?: import("./agent-chat.js").Lane | null, closed?: boolean, unread?: boolean, failed?: boolean, sending?: boolean },
 *   profile?: Parameters<typeof profileTab>[0], settings?: Parameters<typeof settingsTab>[0], said?: Parameters<typeof stateParts>[0] }} DrawerModel `said`: why a closed drawer cannot be drawn
 * @typedef {import("./agent-now.js").NowHandlers & import("./agent-chat.js").ChatHandlers & import("./agent-profile.js").ProfileHandlers & import("./agent-settings.js").SettingsHandlers
 *   & { onReadAgain?: () => void, onClose: () => void, onFollow: () => void, onPause: () => void, onResume: () => void, onTab: (tab: string) => void, onSend: (text: string) => void, id?: string,
 *     textOf?: (place: "chat" | "profile" | "memory") => ({ text?: string | null, base?: string | null } | null),
 *     onText?: (place: "chat" | "profile" | "memory", text: string, base?: string | null) => void }} DrawerHandlers
 */

/** The reception's head links, on one line (wrapping whole), each with its icon (agents REQ-87): [word, icon, href kind, full name]. */
export const RECEPTION_LINKS = Object.freeze([["Team", "users", "team", "Team"], ["Setup guide", "book-open", "guide", "Setup guide"], ["Messages", "message-square", "audit", "Messages between agents"]]);

/**
 * The note of an agent that is not in the configuration (agents EDGE-5): its open decisions still count in "waiting for you". No pronoun: the board's
 * "Her" was its agent's.
 * @param {string} name @param {number} open the open decisions it holds
 */
export function outsideWords(name, open) {
  const head = `${name} is not in the configuration.`;
  if (open === 0) return head;
  return open === 1 ? `${head} Their open decision still counts in "waiting for you".` : `${head} Their ${open} open decisions still count in "waiting for you".`;
}

/** What the open tab's body is drawn from. @param {DrawerModel} model @param {string} tab */
function tabData(model, tab) {
  if (tab === "Now") return model.now;
  if (tab === "Chat") return model.chat ? [model.chat.messages, model.chat.unread === true, model.chat.failed === true, model.chat.sending === true] : null;
  if (tab === "Profile") return model.profile;
  return model.settings;
}

/** @param {DrawerHandlers} handlers */
export function createAgentDrawer(handlers) {
  const { onClose, onFollow, onPause, onResume, onTab, onSend, textOf, onText, href, lookOf, id } = handlers;
  const el = h("section", { class: "pui-card wb-blk wb-blk-agd", role: "region", ...(id ? { id } : {}) });
  // Escape closes the drawer, but not one that a control inside already used, one that ends an input method's composition, or one from a dialog inside
  el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key !== "Escape" || event.defaultPrevented || event.isComposing) return;
    const target = /** @type {HTMLElement | null} */ (event.target);
    if (target && typeof target.closest === "function" && target.closest("dialog, [role=dialog]")) return;
    onClose();
  });

  // made once: a re-render never takes the focused Close, Pause or tab out of the page
  const close = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Close", title: "Close", "data-key": "close" }, icon("x", 16));
  close.addEventListener("click", () => onClose());
  const follow = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-agd-act", type: "button" }, icon("eye", 16), h("span", { text: "Follow" }));
  follow.addEventListener("click", () => onFollow());
  const pause = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-agd-act", type: "button" });
  let stopped = false;
  pause.addEventListener("click", () => (stopped ? onResume() : onPause()));
  const tabs = TABS.map((word) => {
    const tab = h("button", { class: "pui-btn pui-link pui-surface wb-blk-agd-tab wb-blk-inset-focus", type: "button", role: "tab", text: word, "data-key": `tab ${word}` });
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
  // the Profile text and the Memory editor outlive a redraw, one keeper per agent, so that what the person typed stays
  let keeper = createFieldKeeper();
  let keeperFor = "";
  // the body is drawn again only when what it shows changed: a poll that changes the head alone keeps the body, its focus, its open Ended and its Copied
  let drawn = "";
  let endedView = "";

  /** @param {DrawerModel} model */
  function set(model) {
    // read before anything is built: the head is built anew around the same buttons and the body takes the kept fields, which both drop the focus
    const giveBack = holdFocus(el);
    const agent = model.agent;
    const whose = model.scope ? `${model.scope}/${agent.name}` : agent.name;   // two projects may hold agents of one name
    const tab = TABS.includes(model.tab || "") ? /** @type {string} */ (model.tab) : TABS[0];
    const loading = model.state === "loading";
    const refused = model.state === "closed";
    const inConfig = agent.inConfig !== false;
    current = tab;
    stopped = Boolean(agent.stopped);
    el.setAttribute("aria-label", drawerName({ name: agent.shown || agent.name, tab, loading, paused: stopped, outside: !inConfig }));
    if (loading) el.setAttribute("aria-busy", "true"); else el.removeAttribute("aria-busy");
    const look = lookOf ? lookOf(agent.name) : undefined;

    // the head: the identity row, then (when the agent is in the configuration and read) Follow and Pause or Resume, then the reception's links
    const nameEl = h("h2", { class: "wb-blk-t-title wb-blk-agd-name", title: loading ? null : agent.shown || agent.name, text: agent.shown || agent.name });
    /** @type {HTMLElement} */
    let who;
    if (loading || refused) who = h("div", { class: "wb-blk-agd-who" }, nameEl);
    else {
      const word = inConfig ? h("span", { class: `wb-blk-t-small wb-blk-agd-sw is-${agent.state}`, text: stateWord(agent.state) }) : h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "not in the configuration" });
      who = h("div", { class: "wb-blk-agd-who" },
        h("div", { class: "wb-blk-agd-nameline" }, nameEl, h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-dot", "aria-hidden": "true", text: "·" }), word),
        h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-role", title: agent.role, text: agent.role }));
    }
    const mark = loading ? "loading" : inConfig && !refused ? agent.state : undefined;
    const id = h("div", { class: "wb-blk-agd-id" }, avatar({ name: agent.name, state: mark, look }), who, close);
    /** @type {HTMLElement[]} */
    const rows = [id];
    if (!loading && !refused && inConfig) {
      follow.setAttribute("aria-label", `Follow ${agent.name}`);
      follow.setAttribute("data-key", `follow ${whose}`);   // the same node serves every agent: its key says whose it is now
      pause.setAttribute("data-key", `pause ${whose}`);
      pause.setAttribute("aria-label", `${stopped ? "Resume" : "Pause"} ${agent.name}`);
      pause.replaceChildren(icon(stopped ? "play" : "pause", 16), h("span", { text: stopped ? "Resume" : "Pause" }));
      rows.push(h("div", { class: "wb-blk-agd-bar" }, follow, pause));
      if (agent.reception) {
        rows.push(h("div", { class: "wb-blk-agd-links wb-blk-agd-links-row", role: "group", "aria-label": "Reception links" },
          ...RECEPTION_LINKS.map(([word, glyph, kind, full]) => h("a", { class: "pui-btn pui-link pui-theme wb-blk-agd-link", href: href(kind, agent.name), "aria-label": full, title: full, "data-key": `${word} ${whose}` }, icon(glyph, 16), h("span", { text: word })))));
      }
    }
    syncChildren(head, rows);

    tabs.forEach((t, i) => {
      const on = TABS[i] === tab;
      t.setAttribute("aria-selected", String(on));
      t.setAttribute("tabindex", on ? "0" : "-1");
    });

    const view = loading ? `loading ${agent.name}` : refused ? "closed" : `${agent.name} ${tab}`;
    if (view !== shown) { body.scrollTop = 0; shown = view; }
    if (keeperFor !== agent.name) { keeper = createFieldKeeper(); keeperFor = agent.name; }
    // the body is drawn again only when what it shows changed (`key`): a poll that changes the head alone keeps the body as it is
    const key = JSON.stringify([view, inConfig, tab === "Chat" ? agent.state : "", refused ? model.said || null : loading ? null : !inConfig ? (model.now ? model.now.needs : []) : tabData(model, tab)]);
    const redraw = key !== drawn;
    drawn = key;
    body.classList.toggle("is-chat", !loading && !refused && inConfig && tab === "Chat" && Boolean(model.chat && model.chat.messages.length));
    if (loading || refused) { body.removeAttribute("role"); body.removeAttribute("aria-label"); } else { body.setAttribute("role", "tabpanel"); body.setAttribute("aria-label", tab); }
    // a kept text field the person is typing in goes back into the new body: it takes the focus and its selection again. Read before the content is
    // built: building it takes the field out of the page, which drops the focus
    const active = /** @type {HTMLTextAreaElement | null} */ (document.activeElement);
    const typing = active && active.tagName === "TEXTAREA" && body.contains(active) ? { field: active, from: active.selectionStart, to: active.selectionEnd } : null;
    /** @type {HTMLElement[]} */
    const content = [];
    /** @type {HTMLElement[]} */
    const parts = [head];
    if (loading) {
      if (redraw) content.push(loadingLine(`Loading ${agent.name}...`));
      parts.push(body);
    } else if (refused) {
      if (redraw && model.said) content.push(...stateParts(model.said, handlers.onReadAgain));
      parts.push(body);
    } else if (!inConfig) {
      // agents EDGE-5: no state, Follow or Pause; Needs you still lists the open decision so that it can be reached
      const needs = model.now ? model.now.needs : [];
      if (redraw) {
        content.push(note("warn", outsideWords(agent.name, needs.length)),
          section("Needs you", needs.length ? [rowList(needs.map((item) => decisionRow(item, handlers.onOpenDecision)))] : [], { count: needs.length }));
      }
      parts.push(bar, body);
    } else {
      if (redraw) {
        if (tab === "Now" && model.now) content.push(...nowTab(model.now, handlers));
        if (tab === "Chat" && model.chat) content.push(chatSection(model.chat.messages, agent, handlers, model.chat.unread, model.chat.sending, model.chat.failed));
        if (tab === "Profile" && model.profile) content.push(...profileTab(model.profile, agent, handlers, keeper));
        if (tab === "Settings" && model.settings) content.push(...settingsTab(model.settings, handlers));
      }
      parts.push(bar, body);
      if (tab === "Chat") {
        const closed = Boolean(model.chat && model.chat.closed);
        if (!closed && (!composer || composerFor !== agent.name)) {
          composer = createComposer({ name: agent.name, onSend, onInput: onText ? (text) => onText("chat", text) : undefined });
          composerFor = agent.name;
        }
        const lane = model.chat ? model.chat.lane : null;
        syncChildren(foot, [...(lane ? laneLines(lane, handlers.onCopy) : []), ...(closed || !composer ? [] : [composer.el])]);   // the composer and its draft stay in place
        parts.push(foot);
      }
    }
    // every control of the body and of the foot is one agent's
    const stamp = () => { stampKeys(body, `agent ${whose}`); stampKeys(foot, `agent ${whose}`); };
    if (!redraw) { syncChildren(el, parts); stamp(); giveBack(); return; }
    // the Ended disclosure keeps the state the person gave it while the view stays the same
    const ended = /** @type {HTMLDetailsElement | null} */ (body.querySelector(".wb-blk-agd-ended"));
    const endedOpen = ended && view === endedView ? ended.open : null;
    body.replaceChildren(...content);
    syncChildren(el, parts);
    stamp();
    endedView = view;
    const nextEnded = /** @type {HTMLDetailsElement | null} */ (body.querySelector(".wb-blk-agd-ended"));
    if (nextEnded && endedOpen !== null) nextEnded.open = endedOpen;
    if (typing && body.contains(typing.field) && document.activeElement !== typing.field) {
      typing.field.focus({ preventScroll: true });
      if (typeof typing.field.setSelectionRange === "function") typing.field.setSelectionRange(typing.from, typing.to);
    }
    giveBack();
  }
  /** The message field shows what is kept for it: written only when it differs, so that what is being typed is never touched. */
  function mirror() {
    if (!textOf || !composer) return;
    const want = textOf("chat")?.text || "";
    if (composer.field.value !== want) composer.fill(want);
  }

  /** @param {DrawerModel} model */
  const show = (model) => { set(model); mirror(); };
  return { el, set: show, tabs, composer: () => composer };
}
