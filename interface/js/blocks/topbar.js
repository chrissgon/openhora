// @ts-check
// The top bar (UB-01): the wordmark, the project switcher, the spend button, the inbox button, settings and help. One popover is open at a time;
// Escape closes it and returns the focus to its opener; a click outside closes it. The bar stores nothing and reaches no service: it calls handlers.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { createSpend } from "./spend.js";
import { createProjectSwitcher } from "./switcher.js";
import { createInboxButton } from "./inbox-button.js";
import { createSettings } from "./settings.js";

/**
 * @typedef {{
 *   onSwap: () => void, onChoose: (id: string) => void, onAdd: () => void, onLeave: () => void, meterHref: (name: string) => string,
 *   onInbox: () => void, onSettingsChange: (key: string, value: string | boolean) => void, onHelp: () => void, pairHref: string, onForgetToken: () => void,
 *   outsideClose?: boolean, inboxControls?: string,
 * }} TopBarHandlers
 */

/**
 * @param {TopBarHandlers} handlers
 */
export function createTopBar(handlers) {
  const switcher = createProjectSwitcher({ onSwap: handlers.onSwap, onChoose: handlers.onChoose, onAdd: handlers.onAdd, onLeave: handlers.onLeave });
  const spend = createSpend({ meterHref: handlers.meterHref });
  const inbox = createInboxButton({ onOpen: handlers.onInbox, controls: handlers.inboxControls });
  const settings = createSettings({ onChange: handlers.onSettingsChange, pairHref: handlers.pairHref, onForgetToken: handlers.onForgetToken });
  const settingsButton = h("button", {
    class: "pui-btn pui-outline pui-surface wb-blk-icon-btn", type: "button", "aria-label": "Settings", title: "Settings", "aria-haspopup": "dialog", "aria-expanded": "false",
  }, icon("settings", 16));
  const helpButton = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-icon-btn", type: "button", "aria-label": "Help", title: "Help" }, icon("circle-help", 16));
  let settingsOpen = false;

  function drawSettings() {
    settingsButton.setAttribute("aria-expanded", String(settingsOpen));
    if (settingsOpen) settings.el.removeAttribute("hidden"); else settings.el.setAttribute("hidden", "");
  }

  /** The three popovers, each with its opener and how to close it. */
  const popovers = [
    { opener: switcher.nameButton, area: switcher.el, isOpen: () => switcher.isOpen(), close: () => switcher.close() },
    { opener: spend.button, area: spend.el, isOpen: () => spend.isOpen(), close: () => spend.close() },
    { opener: settingsButton, area: settings.el, isOpen: () => settingsOpen, close: () => { settingsOpen = false; drawSettings(); } },
  ];

  /** Close every popover but the one that just opened. @param {number} keep */
  function onlyOne(keep) {
    popovers.forEach((p, i) => { if (i !== keep && p.isOpen()) p.close(); });
  }
  popovers.forEach((p, i) => p.opener.addEventListener("click", () => { if (p.isOpen()) onlyOne(i); }));
  settingsButton.addEventListener("click", () => { settingsOpen = !settingsOpen; drawSettings(); if (settingsOpen) { onlyOne(2); settings.focusFirst(); } });
  helpButton.addEventListener("click", () => handlers.onHelp());

  const el = h("header", { class: "wb-blk wb-blk-panel wb-blk-bar", "aria-label": "Top bar" },
    h("span", { class: "wb-blk-t-wordmark wb-blk-wordmark", text: "openhora" }),
    switcher.el, spend.el, h("span", { class: "wb-blk-grow" }), inbox.el,
    h("div", { class: "pui-group-row" }, settingsButton, helpButton), settings.el);

  el.addEventListener("keydown", (/** @type {{ key: string }} */ event) => {
    if (event.key !== "Escape") return;
    const open = popovers.find((p) => p.isOpen());
    if (!open) return;
    open.close();
    open.opener.focus();
  });
  // a click elsewhere closes an open popover; a static display (the gallery's cells that are drawn open) passes `outsideClose: false` so no click closes it.
  // `destroy` takes this listener off the document, for a frame that is taken away (the page builds a new one per base)
  const listening = new AbortController();
  if (handlers.outsideClose !== false) document.addEventListener("click", (event) => {
    const target = /** @type {Node | null} */ (event.target);
    popovers.forEach((p) => { if (p.isOpen() && !p.area.contains(target) && !p.opener.contains(target)) p.close(); });
  }, { signal: listening.signal });

  /**
   * @param {{ projects: { id: string, name: string }[], selected: string | null, day?: import("./spend-model.js").Day | null, credentials: import("./spend-model.js").Credential[],
   *   live: { usdPerMin: number, tokPerMin: number } | null, notLive: number, inbox: { state: "ready" | "loading", count: number }, inboxOpen: boolean,
   *   settings: import("./settings.js").SettingsValues }} model
   */
  function set(model) {
    switcher.set(model.projects, model.selected);
    spend.set(model.credentials, model.live, model.notLive, model.day);
    inbox.set(model.inbox);
    inbox.setExpanded(model.inboxOpen);
    settings.set(model.settings);
  }

  function closePopovers() {
    popovers.forEach((p) => { if (p.isOpen()) p.close(); });
  }

  return { el, set, closePopovers, destroy: () => listening.abort() };
}
