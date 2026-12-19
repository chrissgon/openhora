// @ts-check
// The mount of SCREEN-22, the "Pair a phone" dialog (FLOW-29), a part with no route of its own. It is opened by the settings popover's Pair a phone
// (`mount/settings.js` calls `openPair`), on the computer's loopback page only, never on the LAN page (SCREEN-22 "Breakpoints"), and stands in the
// base's frame (D-2): its dialog over the dimmed chrome, the toasts and the inbox left live. The code it shows comes from the service's `POST /pair-code`,
// which the service does not have yet (G-38): until the page switch of G-38, the dialog draws the sentence that a newer service is needed, with no code
// and no command (`models/pair.js`). It sends nothing and stores nothing.
// Close, the cross and Escape close it, and the focus goes back to the bar's Settings button, from whose popover it was opened. Escape is the first layer
// to close (world-layout REQ-19, step 1): a press inside the dialog is closed by the screen, and this mount marks it handled so that the shell closes
// nothing more with it; a press elsewhere reaches the shell, which asks this mount (`escape`).

import * as routes from "../routes.js";
import { createScreen } from "../../screens/pair_phone.js";
import { offered, pairOf } from "../models/pair.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("./index.js").Mounted} Mounted
 * @typedef {import("../../screens/frame.js").Frame} Frame
 * @typedef {ReturnType<typeof createScreen>} PairScreen
 */

/** @type {{ open: () => boolean } | null} the page's pairing dialog, while its part is mounted */
let live = null;

/** Open the pairing dialog of the page (the settings popover's Pair a phone). Returns whether it opened. */
export function openPair() {
  return live ? live.open() : false;
}

/** The bar's Settings button: the opener of the settings popover, and of the dialog opened from it. @param {Frame} frame @returns {HTMLElement | null} */
export function settingsButton(frame) {
  if ("shell" in frame) return frame.shell.bar.buttons.settings;
  return frame.top ? /** @type {HTMLElement | null} */ (frame.top.el.querySelector('button[aria-label="Settings"]')) : null;
}

/** @param {string} text */
async function copy(text) {
  try {
    const nav = typeof navigator === "undefined" ? null : navigator;
    if (!nav || !nav.clipboard) return false;
    await nav.clipboard.writeText(text);
    return true;
  } catch (e) {
    return false;  // the clipboard refused: the line stays on the screen to select
  }
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  /** @type {PairScreen | null} */
  let screen = null;
  /** @type {Frame | null} */
  let host = null;
  /** @type {(() => void) | null} */
  let unhook = null;
  let shown = false;

  /** Draw the base's overlays again (what the dialog covered may need its place back): the same route, opened again, is one draw of the shell. */
  const redraw = () => ctx.go(routes.build(ctx.route));

  /** The dialog closed (Close, the cross, Escape): the focus goes back to the opener, and the page draws again. */
  function closed() {
    shown = false;
    const button = host ? settingsButton(host) : null;
    if (button) button.focus();
    redraw();
  }

  /** An Escape pressed inside the dialog: the screen closes it, and the shell must close nothing more with this press. @param {KeyboardEvent} event */
  function onKeydown(event) {
    if (event.key !== "Escape" || !shown || !host) return;
    const target = /** @type {Node | null} */ (event.target);
    if (target && host.overlay.contains(target)) event.preventDefault();
  }

  /** The screen over the base's frame, built again when the base was (a change of layout). @returns {PairScreen | null} */
  function hold() {
    const frame = ctx.frame;
    if (!frame) return null;
    if (frame === host && screen) return screen;
    if (unhook) unhook();
    host = frame;
    screen = createScreen({ frame, handlers: { pair: { onClose: closed, copy } } });
    frame.el.addEventListener("keydown", onKeydown, true);
    unhook = () => frame.el.removeEventListener("keydown", onKeydown, true);
    return screen;
  }

  /** Whether the dialog still stands in the frame's overlay (another screen may have been given the overlay since). */
  const standing = () => Boolean(screen && host && host.overlay.contains(screen.dialog.el));

  function open() {
    if (!offered(ctx.address)) return false;
    const s = hold();
    if (!s) return false;
    shown = true;
    s.set(pairOf());
    return true;
  }

  const self = { open };
  live = self;

  /** @type {Mounted} */
  const mounted = {
    update(next) {
      const before = ctx.frame;
      ctx = next;
      // the base was built again (a change of layout): the dialog went with the old frame
      if (shown && next.frame !== before) shown = false;
      if (shown && screen && !standing()) screen.set(pairOf());
    },
    dispose() {
      if (shown && screen) screen.set(null);
      shown = false;
      if (unhook) unhook();
      unhook = null;
      screen = null;
      host = null;
      if (live === self) live = null;
    },
    open() { open(); },
    layers: () => (shown ? [{ kind: "dialog" }] : []),
    escape(step) {
      if (step.kind !== "dialog" || !shown || !screen) return false;
      screen.set(null);
      closed();
      return true;
    },
  };
  return mounted;
}
