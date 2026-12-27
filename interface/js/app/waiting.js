// @ts-check
// The panel a mount shows while its own cannot be drawn (PAGE-STATES): the place panel with the title of what was opened and its state
// (`models/panel-state.js`): a loading line, or the sentence of why it cannot be drawn, with Try again when asking again may help. It stands where the
// mount's own panel would, so the panel opened before never stays under another address, and the mount's own panel takes its place back when it is drawn.

import { createPlacePanel, stateParts } from "../blocks/place-panel.js";
import { panelFocus, shows, heldLast, restingPlace } from "../screens/frame.js";
import { keepEscape } from "./mount/detail.js";
import { LOADING } from "./models/panel-state.js";

/** How long a read is out before Try again says so, as a loading line waits (css/blocks.css). */
const SLOW = 300;

/**
 * `title`: the head's words; `name`: the region's name, the title when left out; `back`: "Back to <back>"; `sheet`: how the phone's sheet opens it, the
 * kind and the view of the mount's own panel, so that the sheet stays where the person put it.
 * @typedef {{ title: string, name?: string, back?: string | null, sheet?: { kind?: string, view?: string }, state: import("./models/panel-state.js").PanelState }} Waiting
 */

/**
 * The focus is moved only when it is still on what opened the panel, or inside the panel or the place it stands in: never from who types or stands elsewhere.
 * `onRetry` returns when its reads answered: until then Try again is off, and reads "Loading..." if they are slow.
 * @param {import("../screens/frame.js").Frame} frame
 * @param {{ onClose: () => void, onRetry: () => unknown, onBack?: () => void }} handlers
 */
export function createWaiting(frame, { onClose, onRetry, onBack }) {
  let open = false;
  let drawn = "";
  /** @type {Element | null} what had the focus when this panel was put up: what opened it */
  let from = null;
  /** @type {Waiting | null} */
  let last = null;
  /** the drawing whose Try again is out */
  let asked = "";
  const panel = createPlacePanel({ onClose: () => close(true), onBack });
  keepEscape(panel.el);
  const focus = panelFocus(frame.el);
  const phone = "shell" in frame ? frame : null;
  const desk = /** @type {ReturnType<typeof import("../screens/frame.js").createDesktopFrame>} */ (frame);
  const off = phone ? phone.onSheetClose(() => { if (open && heldLast(phone, panel.el)) { open = false; drawn = ""; onClose(); } }) : () => {};

  /** What stands in the drawer's place or in the sheet now. @returns {HTMLElement | null} */
  const standing = () => /** @type {HTMLElement | null} */ ((phone ? phone.shell.sheet.content()?.el : desk.overlay.children[0]) || null);
  /** @param {HTMLElement | null} node @returns {HTMLElement | null} */
  const closeIn = (node) => (node ? node.querySelector("[aria-label=Close]") : null);

  /** @param {boolean} tell whether the person closed it */
  function close(tell) {
    if (!open) return;
    open = false;
    drawn = "";
    if (shows(frame, panel.el)) {
      const held = panel.el.contains(document.activeElement);
      focus.leave(panel.el, () => { if (phone) phone.shell.sheet.close(); else frame.setOverlay(null); });
      // nothing opened it that is still there: the focus goes where a drawn panel's goes, never to the page's body
      const at = document.activeElement;
      if (held && (!at || at === document.body || panel.el.contains(at))) (phone ? phone.shell.sheet.grip : restingPlace(desk)).focus({ preventScroll: true });
    }
    if (tell) onClose();
  }

  function retry() {
    const key = drawn;
    if (asked === key) return;      // one read at a time
    asked = key;
    const button = /** @type {HTMLElement} */ (Array.from(panel.el.querySelectorAll("button")).find((node) => node.textContent === "Try again"));
    button.setAttribute("aria-disabled", "true");
    const late = setTimeout(() => { const word = button.querySelector("span"); if (word) word.textContent = LOADING; }, SLOW);
    Promise.resolve(onRetry()).finally(() => {
      clearTimeout(late);
      asked = "";
      // the same answer again: drawn again, so that it is told once more and the button reads as before
      if (open && drawn === key && last) { drawn = ""; show(last); }
    });
  }

  /** @param {Waiting} waiting */
  function show(waiting) {
    const { title, name = title, back = null, sheet = {}, state } = waiting;
    const here = open && shows(frame, panel.el);
    const key = JSON.stringify([title, name, back, state]);
    if (here && key === drawn) return;      // the same state drawn again would be told again, and its sign would start over
    drawn = key;
    last = waiting;
    const at = document.activeElement;
    const old = standing();
    // the mount's own panel of the same thing stands there: this one takes its place, which is no opening
    const replaces = !here && Boolean(old && old !== panel.el
      && (phone ? phone.shell.sheet.content()?.name : old.getAttribute("aria-label")) === name);
    // a focus inside the panel that leaves (a link in it opened this one), or on the Try again just pressed, stays in this one
    const inside = panel.el.contains(at) || Boolean(at && old && old.contains(at));      // the sheet's handle is no part of it
    const onItsClose = Boolean(at) && at === closeIn(old);
    if (!here) from = replaces ? null : at;
    panel.set({ title, name, back, body: stateParts(state, retry) });
    // the sheet has the name and the position of what stands in it: another thing's panel takes it again
    if (!here || (phone && phone.shell.sheet.content()?.name !== name)) {
      open = true;
      if (phone) phone.shell.sheet.open({ el: panel.el, name, .../** @type {any} */ (sheet) });
      else frame.setOverlay(panel.el, "drawer");
    }
    if (inside) {
      if (panel.el.contains(document.activeElement)) return;
      if (!replaces || onItsClose) { panel.focus(); return; }
      // what was typed in is gone with the form: the panel itself takes the focus, where a key press closes nothing
      panel.el.setAttribute("tabindex", "-1");
      panel.el.focus({ preventScroll: true });
    } else if (!replaces && (!here || at === from)) {
      // the focus waits for something to read: a loading panel leaves it where it was and only keeps what opened it, for its Close to give back
      focus.opened(panel.el, state.kind === "loading" ? () => {} : panel.focus);
    }
  }

  return {
    panel,
    show,
    /**
     * Draw the mount's own panel, in this one's place when this one stands. A focus held here goes back to what opened it, from where that panel takes it,
     * or to that panel's Close. A focus that stands elsewhere is there again after the drawing.
     * @param {() => void} draw
     */
    give(draw) {
      const stands = open && shows(frame, panel.el);
      const at = /** @type {HTMLElement | null} */ (document.activeElement);
      const held = stands && panel.el.contains(at);
      const away = stands && !held && at && at !== from && at !== document.body ? at : null;
      if (held) focus.leave(panel.el, () => {});
      // the panel drawn next keeps what has the focus as its opener: that is what opened this one
      else if (away && from && from.isConnected && !panel.el.contains(from)) /** @type {HTMLElement} */ (from).focus({ preventScroll: true });
      open = false;
      drawn = "";
      from = null;
      draw();
      if (held) {
        const next = standing();
        if (next && at === panel.el) {
          // it stood on the panel itself, where a key press closes nothing: so it does on the next one
          next.setAttribute("tabindex", "-1");
          next.focus({ preventScroll: true });
        } else if (next && !next.contains(document.activeElement)) closeIn(next)?.focus({ preventScroll: true });
      } else if (away && away.isConnected && document.activeElement !== away) away.focus({ preventScroll: true });
    },
    /** Take the panel away without telling anyone. */
    hide() { close(false); },
    dispose() { close(false); off(); },
  };
}
