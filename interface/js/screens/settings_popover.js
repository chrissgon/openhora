// @ts-check
// SCREEN-21, the settings popover: how the building looks and sounds for this browser, opened from the Settings button over the building's chrome
// (FLOW-24), and the first step of pairing a phone (FLOW-29: Pair a phone leads to SCREEN-22).
// On a computer the popover is the top bar's own (UB-01): it opens under the bar at the right, under Settings, whose button says it is expanded; the
// follow bar, the list, the rail, the toast, the world controls and the closed feed stay. On the phone the same settings block stands under the icon bar
// (UB-19) across the column, and the bar's Settings button says it is expanded; the spend row, the follow bar, the agents' row and the feed's line stay.
// The popover holds Colour mode, Bubbles and Day and night (three choices each), Sound and Seasons and holidays (two switches) and the Pair a phone link.
// The screen draws and calls its handlers: it reaches no service and stores nothing. A choice is shown by the block at once and told to `onChange`; the
// caller keeps it and sets the screen again.
// Given a frame (`createScreen({ frame })`, the live page's one frame per base screen), the screen builds none. On a computer it opens and closes that
// frame's top bar popover, whose handlers are the host's (`onSettingsChange`, `pairHref`, `onForgetToken`, given when the host built the frame). On a phone
// the settings block stands in that frame's overlay, and the icon bar's Settings button is the host's: its handler calls `toggle()`. Closing takes away
// only what the screen opened.

import { createSettings } from "../blocks/settings.js";
import { h } from "../dom.js";
import { createDesktopFrame, createPhoneFrame, backdropOf } from "./frame.js";

/** @typedef {import("../blocks/settings.js").SettingsValues} SettingsValues */
/** @typedef {Parameters<ReturnType<typeof import("../blocks/topbar.js").createTopBar>["set"]>[0]} TopModel */
/** @typedef {Parameters<ReturnType<typeof import("../blocks/phone-shell.js").createPhoneShell>["set"]>[0]} PhoneModel */
/** @typedef {import("./frame.js").FrameHandlers} FrameHandlers */
/** @typedef {import("./frame.js").Frame} Frame */

/**
 * The screen's model: whether the popover is open, and the values it shows. On a computer the values are drawn through the top bar, so the bar's model is
 * given once (`top`, its `settings` replaced by `settings`); on the phone the bar's model (`phone`) is given once so that its Settings button can say the
 * popover is open. A bar model not given keeps the last one.
 * @typedef {{ open: boolean, settings: SettingsValues, top?: TopModel, phone?: PhoneModel }} SettingsScreenModel
 */

/**
 * The screen's handlers. `onChange(key, value)` hears each choice (`mode`, `bubbles`, `daylight`, `sound`, `seasons`); `pairHref` is where Pair a phone
 * leads (SCREEN-22); `onForgetToken` hears Forget the token; `onOpenChange` hears the popover open or close by the person's hand (Settings, Escape, a
 * press outside), on the phone and on a computer alike, so that the caller's model follows and a later `set` does not open it again unasked;
 * `outsideClose: false` keeps the popover open when the page is pressed elsewhere (a still picture). `frame` is passed to the frame's blocks.
 * @typedef {{
 *   onChange?: (key: string, value: string | boolean) => void, pairHref?: string, onForgetToken?: () => void, onOpenChange?: (open: boolean) => void,
 *   outsideClose?: boolean, frame?: FrameHandlers,
 * }} SettingsScreenHandlers
 */

const none = () => {};

/**
 * `frame`, when given, is the host's frame the popover opens in (its layout is the frame's; `backdrop` and `handlers.frame` are then not used, and on a
 * computer neither are `onChange`, `pairHref`, `onForgetToken` and `outsideClose`, which are the host's top bar's).
 * @param {{ layout?: "desk" | "phone", backdrop?: import("./frame.js").Backdrop, handlers?: SettingsScreenHandlers, agentLook?: import("./frame.js").LookOf,
 *   frame?: Frame }} options
 */
export function createScreen({ layout = "desk", backdrop, handlers = {}, agentLook, frame: host }) {
  const { onChange = none, pairHref = "#", onForgetToken = none, onOpenChange = none, outsideClose = true } = handlers;
  const frameHandlers = handlers.frame || {};
  const options = { backdrop, frameHandlers, agentLook, onChange, pairHref, onForgetToken, onOpenChange, outsideClose };
  if (host) return "shell" in host ? phoneScreen({ ...options, host }) : deskScreen({ ...options, host });
  return layout === "phone" ? phoneScreen(options) : deskScreen(options);
}

/**
 * The computer: the top bar's own popover, opened by its Settings button. The bar opens and closes it by itself (Settings, Escape, a press outside, another
 * popover opened) and has no handler for it, so the screen watches the Settings button's `aria-expanded` and tells `onOpenChange` of a change it did not
 * make through `set`. In a host's frame (`host`) the bar is the host's, with the handlers the host gave it.
 * @param {{ backdrop?: import("./frame.js").Backdrop, frameHandlers: FrameHandlers, agentLook?: import("./frame.js").LookOf, onChange: (key: string, value: string | boolean) => void,
 *   pairHref: string, onForgetToken: () => void, onOpenChange: (open: boolean) => void, outsideClose: boolean, host?: ReturnType<typeof createDesktopFrame> }} options
 */
function deskScreen({ backdrop, frameHandlers, agentLook, onChange, pairHref, onForgetToken, onOpenChange, outsideClose, host }) {
  const top = { ...frameHandlers.top, onSettingsChange: onChange, pairHref, onForgetToken, outsideClose };
  const frame = host || createDesktopFrame({ backdrop: backdropOf(backdrop), handlers: { ...frameHandlers, top }, agentLook });
  if (!frame.top) throw new Error("the settings popover is the top bar's: the frame has no top bar");
  const bar = frame.top;
  /** @type {TopModel | null} */
  let topModel = null;

  /** The bar's Settings button: pressing it is how the bar opens and closes its popover. */
  const opener = () => /** @type {HTMLElement | null} */ (bar.el.querySelector('button[aria-label="Settings"]'));
  const isOpen = () => { const b = opener(); return Boolean(b && b.getAttribute("aria-expanded") === "true"); };
  /** Whether the popover was open when the screen last looked: a change from it that `set` did not make came from the person. */
  let known = false;
  const heard = () => {
    const now = isOpen();
    if (now === known) return;
    known = now;
    onOpenChange(now);
  };
  const button = opener();
  if (button && typeof MutationObserver === "function") new MutationObserver(heard).observe(button, { attributes: true, attributeFilter: ["aria-expanded"] });

  /** @param {SettingsScreenModel} model */
  function set(model) {
    if (model.top) topModel = model.top;
    if (topModel) bar.set({ ...topModel, settings: model.settings });
    if (model.open !== isOpen()) {
      if (model.open) { const b = opener(); if (b) b.click(); } else bar.closePopovers();
    }
    known = isOpen();
  }

  return { el: frame.el, set, frame, isOpen };
}

/**
 * The phone: the settings block under the icon bar, opened and closed by the bar's Settings button, Escape or a press outside. In a host's frame (`host`)
 * the Settings button is the host's: its handler calls `toggle()`, which does what the button does in the screen's own frame.
 * @param {{ backdrop?: import("./frame.js").Backdrop, frameHandlers: FrameHandlers, agentLook?: import("./frame.js").LookOf, onChange: (key: string, value: string | boolean) => void,
 *   pairHref: string, onForgetToken: () => void, onOpenChange: (open: boolean) => void, outsideClose: boolean, host?: ReturnType<typeof createPhoneFrame> }} options
 */
function phoneScreen({ backdrop, frameHandlers, agentLook, onChange, pairHref, onForgetToken, onOpenChange, outsideClose, host }) {
  const own = frameHandlers.phone || {};
  const phone = { ...own, onSettings() { toggle(); if (own.onSettings) own.onSettings(); } };
  const frame = host || createPhoneFrame({ backdrop: backdropOf(backdrop), handlers: { ...frameHandlers, phone }, agentLook });
  const settings = createSettings({ onChange, pairHref, onForgetToken });
  const pop = h("div", { class: "wb-scr-21-ppop" }, settings.el);
  let open = false;
  /** @type {PhoneModel | null} */
  let phoneModel = null;

  pop.addEventListener("keydown", (/** @type {{ key: string }} */ event) => {
    if (event.key !== "Escape" || !open) return;
    show(false, true);
    frame.shell.bar.buttons.settings.focus();
  });
  // the frame's signal takes this listener off the document with the frame (the page builds a new one per base)
  if (outsideClose) document.addEventListener("click", (event) => {
    const target = /** @type {Node | null} */ (event.target);
    if (open && !pop.contains(target) && !frame.shell.bar.buttons.settings.contains(target)) show(false, true);
  }, { signal: frame.signal });

  /**
   * @param {boolean} next
   * @param {boolean} [told] the person opened or closed it, so `onOpenChange` hears it and the focus moves into it
   */
  function show(next, told = false) {
    if (next === open) return;
    open = next;
    settings.el.hidden = !open;   // the block opens hidden: its opener shows it, as the top bar does on a computer
    // closed, the overlay is emptied only while it still holds the popover (in a host's frame another screen may have opened something there since)
    if (open) frame.setOverlay(pop, "free"); else if (frame.overlay.children[0] === pop) frame.setOverlay(null);
    if (phoneModel) frame.shell.set({ ...phoneModel, settingsOpen: open });
    if (told) { if (open) settings.focusFirst(); onOpenChange(open); }
  }

  /** @param {SettingsScreenModel} model */
  function set(model) {
    if (model.phone) phoneModel = model.phone;
    settings.set(model.settings);
    if (model.open === open && phoneModel) frame.shell.set({ ...phoneModel, settingsOpen: open });
    show(model.open);
  }

  /** The Settings button's press: open or close the popover, the focus going into it, and `onOpenChange` told. */
  function toggle() {
    show(!open, true);
  }

  return { el: frame.el, set, frame, isOpen: () => open, toggle };
}
