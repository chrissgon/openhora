// @ts-check
// The mount of SCREEN-21, the settings popover (FLOW-24), a part with no route of its own. It is drawn in the base's frame (D-2): on a computer it is the
// top bar's own popover, opened by the bar's Settings button, whose choices the shell already keeps through the bar's handlers (`onSettingsChange`, the
// five preferences of `js/app/prefs.js`); on the phone it stands under the icon bar, and the bar's Settings button calls this part's `open()`, so the
// choices are given to the same handler the top bar uses, and the shell keeps them and draws again. The values come from the preferences and the page's
// address (`models/settings.js`): on the LAN page the Pair a phone link is replaced by the sentence that pairing is asked on the computer.
// Pair a phone opens the pairing dialog (SCREEN-22, `mount/pair.js`), a part with no route either: the link is a link of the settings block, so this
// mount takes its press in the frame (the press opens the dialog, never a route).
// Escape: the popover is the first layer to close (world-layout REQ-19, step 1). A press inside the popover is closed by the block itself, and this mount
// marks that press handled so that the shell closes nothing more with it; a press elsewhere reaches the shell, which asks this mount (`escape`).
// It reads nothing of the service and stores nothing of its own.

import { createScreen } from "../../screens/settings_popover.js";
import { PAIR_LINK, settingsOf } from "../models/settings.js";
import { openPair, settingsButton } from "./pair.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("./index.js").Mounted} Mounted
 * @typedef {import("../../screens/frame.js").Frame} Frame
 * @typedef {ReturnType<typeof createScreen>} SettingsScreen
 */

/** The settings block in the frame (the top bar's popover, or the phone's under the icon bar). @param {Frame} frame @returns {HTMLElement | null} */
function settingsBlock(frame) {
  return /** @type {HTMLElement | null} */ (frame.el.querySelector(".wb-blk-settings"));
}

/** The settings block's Pair a phone link, when the block draws it (never on the LAN page). @param {Frame} frame @returns {HTMLElement | null} */
export function pairLink(frame) {
  const block = settingsBlock(frame);
  if (!block) return null;
  return Array.from(block.querySelectorAll("a")).find((a) => (a.textContent || "").trim() === PAIR_LINK) || null;
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  /** @type {SettingsScreen | null} */
  let screen = null;
  /** @type {Frame | null} the frame the screen was built over */
  let host = null;
  /** @type {(() => void) | null} */
  let unhook = null;

  const values = () => settingsOf(ctx.prefs.values(), ctx.address);
  const isOpen = () => Boolean(screen && screen.isOpen());

  /** A choice of the phone's popover: kept by the same handler as the top bar's, which applies the colour mode and draws again. @param {string} key @param {string | boolean} value */
  function change(key, value) {
    const top = ctx.handlers.top;
    if (top && top.onSettingsChange) top.onSettingsChange(key, value);
  }

  function forget() {
    const top = ctx.handlers.top;
    if (top && top.onForgetToken) top.onForgetToken();
  }

  /** Close the popover and give the focus back to the bar's Settings button. */
  function close() {
    if (!screen || !host || !isOpen()) return false;
    screen.set({ open: false, settings: values() });
    const button = settingsButton(host);
    if (button) button.focus();
    return true;
  }

  /** The press of Pair a phone: the popover closes and the pairing dialog opens; the link's own address is never followed. @param {Event} event */
  function onClick(event) {
    if (!host) return;
    const link = pairLink(host);
    const target = /** @type {Node | null} */ (event.target);
    if (!link || !target || !link.contains(target)) return;
    event.preventDefault();
    if (screen) screen.set({ open: false, settings: values() });
    openPair();
  }

  /** An Escape pressed inside the open popover: the block closes it, and the shell must close nothing more with this press. @param {KeyboardEvent} event */
  function onKeydown(event) {
    if (event.key !== "Escape" || !host || !isOpen()) return;
    const target = /** @type {Node | null} */ (event.target);
    const area = "shell" in host ? settingsBlock(host) : host.top ? host.top.el : null;
    if (area && target && area.contains(target)) event.preventDefault();
  }

  /** Build the screen over the base's frame, once per frame (the base is built again when the layout changes). @param {Frame | null} frame */
  function hold(frame) {
    if (frame === host) return;
    if (unhook) unhook();
    unhook = null;
    screen = null;
    host = null;
    // a frame with no top bar (none on the computer) has no settings popover
    if (!frame || !("shell" in frame || frame.top)) return;
    host = frame;
    screen = createScreen({ frame, handlers: { onChange: change, pairHref: "#", onForgetToken: forget } });
    frame.el.addEventListener("click", onClick, true);
    frame.el.addEventListener("keydown", onKeydown, true);
    const el = frame.el;
    unhook = () => { el.removeEventListener("click", onClick, true); el.removeEventListener("keydown", onKeydown, true); };
  }

  /** Draw the values: on the phone with the icon bar's model, so that its Settings button says whether the popover is open; on a computer the top bar
   *  is drawn by the base with the chrome's values, and drawn again here only on the LAN page, whose Pair a phone line differs. */
  function draw() {
    if (!screen || !host) return;
    const settings = values();
    if ("shell" in host) screen.set({ open: isOpen(), settings, phone: ctx.chrome.phone });
    else if (settings.lan) screen.set({ open: isOpen(), settings, top: ctx.chrome.top });
    else screen.set({ open: isOpen(), settings });
  }

  /** @type {Mounted} */
  const mounted = {
    update(next) {
      ctx = next;
      hold(next.frame);
      draw();
    },
    dispose() {
      if (unhook) unhook();
      unhook = null;
      screen = null;
      host = null;
    },
    /** The icon bar's Settings (the phone): open or close the popover, the focus going into it. On a computer the top bar's own button does it. */
    open() {
      if (!screen || !host) return;
      if ("toggle" in screen) screen.toggle();
      else screen.set({ open: !isOpen(), settings: values() });
    },
    layers: () => (isOpen() ? [{ kind: "popover" }] : []),
    escape: (step) => (step.kind === "popover" ? close() : false),
  };
  return mounted;
}
