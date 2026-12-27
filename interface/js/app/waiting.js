// @ts-check
// The panel a mount shows while its own cannot be drawn (PAGE-STATES): the place panel with the title of what was opened and its state
// (`models/panel-state.js`): a loading line, or the sentence of why it cannot be drawn, with Try again when asking again may help. It stands where the
// mount's own panel would, so the panel opened before never stays under another address, and the mount's own panel takes its place back when it is drawn.

import { createPlacePanel, stateParts } from "../blocks/place-panel.js";
import { panelFocus, shows, heldLast } from "../screens/frame.js";
import { keepEscape } from "./mount/detail.js";

/**
 * `title`: the head's words; `name`: the region's name, the title when left out; `back`: "Back to <back>"; `sheet`: how the phone's sheet opens it, the
 * kind and the view of the mount's own panel, so that the sheet stays where the person put it.
 * @typedef {{ title: string, name?: string, back?: string | null, sheet?: { kind?: string, view?: string }, state: import("./models/panel-state.js").PanelState }} Waiting
 */

/**
 * @param {import("../screens/frame.js").Frame} frame
 * @param {{ onClose: () => void, onRetry: () => void, onBack?: () => void }} handlers
 */
export function createWaiting(frame, { onClose, onRetry, onBack }) {
  let open = false;
  let drawn = "";
  const panel = createPlacePanel({ onClose: () => close(true), onBack });
  keepEscape(panel.el);
  const focus = panelFocus(frame.el);
  const phone = "shell" in frame ? frame : null;
  const off = phone ? phone.onSheetClose(() => { if (open && heldLast(phone, panel.el)) { open = false; drawn = ""; onClose(); } }) : () => {};

  /** @param {boolean} tell whether the person closed it */
  function close(tell) {
    if (!open) return;
    open = false;
    drawn = "";
    if (shows(frame, panel.el)) focus.leave(panel.el, () => { if (phone) phone.shell.sheet.close(); else frame.setOverlay(null); });
    if (tell) onClose();
  }

  return {
    panel,
    /** @param {Waiting} waiting */
    show({ title, name = title, back = null, sheet = {}, state }) {
      const here = open && shows(frame, panel.el);
      const key = JSON.stringify([title, name, back, state]);
      if (here && key === drawn) return;      // the same state drawn again would be told again, and its sign would start over
      drawn = key;
      const at = document.activeElement;
      // a focus inside the panel that leaves (a link in it opened this one), or on the Try again just pressed, stays in this one
      const inside = panel.el.contains(at) || Boolean(at && (phone ? phone.shell.sheet.el : /** @type {any} */ (frame).overlay).contains(at));
      panel.set({ title, name, back, body: stateParts(state, onRetry) });
      // the sheet has the name and the position of what stands in it: another thing's panel takes it again
      if (!here || (phone && phone.shell.sheet.content()?.name !== name)) {
        open = true;
        if (phone) phone.shell.sheet.open({ el: panel.el, name, .../** @type {any} */ (sheet) });
        else frame.setOverlay(panel.el, "drawer");
      }
      if (inside) { if (!panel.el.contains(document.activeElement)) panel.focus(); }
      // the focus waits for something to read: a loading panel leaves it where it was and only keeps what opened it, for its Close to give back
      else focus.opened(panel.el, state.kind === "loading" ? () => {} : panel.focus);
    },
    /**
     * Draw the mount's own panel, in this one's place when this one stands. A focus held here goes back to what opened it, from where that panel takes it,
     * or to that panel's Close when what opened it is gone.
     * @param {() => void} draw
     */
    give(draw) {
      const held = open && shows(frame, panel.el) && panel.el.contains(document.activeElement);
      if (held) focus.leave(panel.el, () => {});
      open = false;
      drawn = "";
      draw();
      const at = document.activeElement;
      const el = held && (!at || at === document.body || !at.isConnected) ? (phone ? phone.shell.sheet.content()?.el : /** @type {any} */ (frame).overlay.children[0]) : null;
      const close = /** @type {HTMLElement | null} */ (el ? el.querySelector("[aria-label=Close]") : null);
      if (close) close.focus({ preventScroll: true });
    },
    /** Take the panel away without telling anyone. */
    hide() { close(false); },
    dispose() { close(false); off(); },
  };
}
