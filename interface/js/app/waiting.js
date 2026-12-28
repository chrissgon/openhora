// @ts-check
// The panel a mount shows while its own cannot be drawn (PAGE-STATES): the place panel with the title of what was opened and its state
// (`models/panel-state.js`): a loading line, or the sentence of why it cannot be drawn, with Try again when asking again may help. It stands where the
// mount's own panel would, so the panel opened before never stays under another address, and the mount's own panel takes its place back when it is drawn.

import { rowKeys } from "../blocks/children.js";
import { createPlacePanel, stateParts } from "../blocks/place-panel.js";
import { panelFocus, shows, heldLast, restingPlace } from "../screens/frame.js";
import { keepEscape } from "./keys.js";
import { LOADING } from "./models/panel-state.js";

/** Whether `node` is a field someone types in: the focus on it says nothing of what was pressed. @param {Element} node */
const typed = (node) => node.tagName === "INPUT" || node.tagName === "TEXTAREA" || Boolean(/** @type {HTMLElement} */ (node).isContentEditable);

/** How long a read is out before Try again says so, as a loading line waits (css/blocks.css). */
const SLOW = 300;

/** The focus goes to the Close of what stands in the drawer's place or the sheet, unless it is in it already. @param {import("../screens/frame.js").Frame} frame */
function intoOpened(frame) {
  const opened = /** @type {HTMLElement | null | undefined} */ ("shell" in frame ? frame.shell.sheet.content()?.el : frame.overlay.children[0]);
  const close = /** @type {HTMLElement | null | undefined} */ (opened?.querySelector('[aria-label="Close"]'));
  if (opened && close && !opened.contains(document.activeElement)) close.focus({ preventScroll: true });
}

/**
 * Where the focus goes around a panel whose rows open another one, for one kind of panel, kept across its mounts. `press`: a row of the panel `of` was
 * pressed. `disposed`: its mount ended; after such a press the focus goes into what the shell draws next, never back to what opened the panel. `drawn`: the
 * panel `of` is drawn; back from what its row opened, with the focus lost to the page's body, it goes to its Close.
 */
export function createFollow() {
  /** @type {import("../screens/frame.js").Frame | null} */
  let pressed = null;
  let left = "";
  return {
    /** @param {import("../screens/frame.js").Frame | null | undefined} frame @param {string} of */
    press(frame, of) {
      pressed = frame || null;
      left = of;
    },
    disposed() {
      const frame = pressed;
      pressed = null;
      if (frame) queueMicrotask(() => intoOpened(frame));
    },
    /** @param {import("../screens/frame.js").Frame | null | undefined} frame @param {string} of */
    drawn(frame, of) {
      if (!frame || pressed || left !== of) return;
      left = "";
      queueMicrotask(() => {
        const at = document.activeElement;
        if (!at || at === document.body) intoOpened(frame);
      });
    },
  };
}

/**
 * `of`: what the panel is for (the project and the thing), the same word the mount gives `give`; `title`: the head's words; `name`: the region's name, the title when left out; `back`: "Back to <back>"; `sheet`: how the phone's sheet opens it, the
 * kind and the view of the mount's own panel, so that the sheet stays where the person put it.
 * @typedef {{ of: string, title: string, name?: string, back?: string | null, sheet?: { kind?: string, view?: string }, state: import("./models/panel-state.js").PanelState }} Waiting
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
  /** @type {{ el: Element, of: string } | null} the mount's own panel drawn last, and what it was for */
  let gave = null;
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

  /** The handler of the Try again of the thing drawn. */
  let retried = { of: "", run: () => retry() };

  /** The same answer again is drawn again, so that it is told once more (the button itself shows that it works, `blocks/spinner.js`). */
  function retry() {
    const key = drawn;
    if (asked === key) return undefined;      // one read at a time
    asked = key;
    return Promise.resolve(onRetry()).finally(() => {
      asked = "";
      if (open && drawn === key && last) { drawn = ""; show(last); }
    });
  }

  /** @param {Waiting} waiting */
  function show(waiting) {
    const { of, title, name = title, back = null, sheet = {}, state } = waiting;
    const here = open && shows(frame, panel.el);
    const key = JSON.stringify([title, name, back, state]);
    if (here && key === drawn) return;      // the same state drawn again would be told again, and its sign would start over
    drawn = key;
    if (asked !== key) asked = "";      // another thing's panel: its Try again is its own
    last = waiting;
    if (of !== retried.of) retried = { of, run: () => retry() };      // a Try again of another thing is not off for this one's read
    const at = document.activeElement;
    const old = standing();
    // the mount's own panel of the same thing stands there: this one takes its place, which is no opening
    const replaces = !here && Boolean(gave && old === gave.el && of === gave.of);
    // a focus inside the panel that leaves (a link in it opened this one), or on the Try again just pressed, stays in this one
    const inside = panel.el.contains(at) || Boolean(at && old && old.contains(at));      // the sheet's handle is no part of it
    const onItsClose = Boolean(at) && at === closeIn(old);
    if (!here) from = replaces || (at && typed(at)) ? null : at;
    const body = stateParts(state, retried.run);
    for (const part of body) rowKeys(part, of);      // the Try again of another thing is another button
    panel.set({ title, name, back, body });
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
      // the focus waits for something to read: a loading panel leaves it where it was and only keeps what opened it, for its Close to give back.
      // So does a panel opened under who types (the browser's Back): the field keeps the focus
      focus.opened(panel.el, state.kind === "loading" || (at && typed(at)) ? () => {} : panel.focus);
    }
  }

  return {
    panel,
    show,
    /**
     * Draw the mount's own panel, in this one's place when this one stands. A focus held here goes back to what opened it, from where that panel takes it,
     * or to that panel's Close. A focus that stands elsewhere is there again after the drawing.
     * @param {() => void} draw @param {string} of what is drawn, as `show` names it
     */
    give(draw, of) {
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
      const mine = standing();
      gave = mine && mine !== panel.el ? { el: mine, of } : null;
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
