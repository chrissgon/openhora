// @ts-check
// SCREEN-28, Decisions agents took on a day: the building's chrome as the main screen draws it, and over it the day's decisions (UB-16b, createDayDecisions),
// opened from the feed's day summary line: the lead line, then the reviews approved between agents and the decisions taken under a delegation past the first
// 10 the feed shows, each section with its count. On a computer the list stands in the frame's 380 px drawer place, at the right under the bars, left of the
// agent rail, above the feed's closed line; on the phone it opens in the shell's bottom sheet at half, its handle on top. The screen draws what it is given
// and sends nothing: an item calls the caller's handler with its id (the card it opens is SCREEN-5's); Close (and Escape, and the sheet closing on the phone)
// takes the list off the screen and tells the caller once.
// The chrome's own data goes in through the frame's blocks (`frame.top.set(...)`).
// Given a frame (`createScreen({ frame })`, the live page's one frame per base screen), the screen builds none: the list stands in that frame's drawer place
// or sheet, the frame's handlers stay the host's, and the screen takes away only the list it put there.

import { createDesktopFrame, createPhoneFrame, backdropOf, shows, heldLast } from "./frame.js";
import { createDayDecisions } from "../blocks/day-decisions.js";

/** @typedef {import("../blocks/task-detail-model.js").DayItem} DayItem */
/**
 * The day's read: its state, the day, the reviews approved between agents, the decisions taken under a delegation that the feed does not show (past its
 * first 10) and the read's total of the day's delegated decisions.
 * @typedef {{ state: "loading" | "ready" | "error", day: string, reviews?: DayItem[], delegated?: DayItem[], delegatedTotal?: number,
 *   said?: Parameters<typeof import("../blocks/place-panel.js").stateParts>[0] }} DayView `said`: why the day cannot be drawn, in the state "error"
 */
/**
 * The screen's model: the day it shows, or null when nothing is open (the building alone).
 * @typedef {{ day: DayView | null }} DayDecisionsModel
 */
/**
 * What the list's controls call. Every one is optional; a missing one does nothing. `onRetry` reads the day again and returns when it answered.
 * @typedef {{ onClose?: () => void, onOpenItem?: (id: number) => void, onRetry?: () => unknown }} DayHandlers
 */
/** @typedef {import("./frame.js").FrameHandlers & { day?: DayHandlers }} ScreenHandlers */

const none = () => {};

/**
 * The drawer leaves the computer frame. When it held the focus, the focus goes back to what opened it, else to the feed's selected tab (UB-17: Escape closes
 * it and the focus returns to the feed's line), else to the frame itself, never to the page's body.
 * @param {ReturnType<typeof createDesktopFrame>} frame
 * @param {HTMLElement | null} opener
 */
function focusBack(frame, opener) {
  const at = document.activeElement;
  if (!at || !frame.overlay.contains(at)) return;
  const usable = (/** @type {HTMLElement | null | undefined} */ node) => Boolean(node) && frame.el.contains(/** @type {Node} */ (node)) && !frame.overlay.contains(/** @type {Node} */ (node));
  const tabs = frame.panel && !frame.el.classList.contains("is-panel-hidden") ? frame.panel.tabs.tabs : [];
  const tab = tabs.find((t) => t.getAttribute("aria-selected") === "true") || tabs[0];
  /** @type {HTMLElement} */
  let target = frame.el;
  if (usable(opener)) target = /** @type {HTMLElement} */ (opener);
  else if (usable(tab)) target = tab;
  else frame.el.setAttribute("tabindex", "-1");
  target.focus({ preventScroll: true });
}

/**
 * What has the focus as a drawer opens, when it is in the frame and not in the drawer place: where the focus goes back when the drawer closes.
 * @param {ReturnType<typeof createDesktopFrame>} frame
 */
function openerIn(frame) {
  const at = /** @type {HTMLElement | null} */ (document.activeElement);
  return at && frame.el.contains(at) && !frame.overlay.contains(at) ? at : null;
}

/** The sheet's name of what it holds: "Decisions agents took on 2026-11-29". @param {DayView} view */
export function sheetName(view) {
  return `Decisions agents took on ${view.day}`;
}

/**
 * `frame`, when given, is the host's frame the list opens in (its layout is the frame's; `backdrop` and the frame's handlers are then not used); without it
 * the screen builds its own over `backdrop`.
 * @param {{ layout?: import("./frame.js").Layout, backdrop?: import("./frame.js").Backdrop, handlers?: ScreenHandlers, agentLook?: import("./frame.js").LookOf,
 *   frame?: import("./frame.js").Frame }} options
 */
export function createScreen({ layout = "desk", backdrop, handlers = {}, agentLook, frame: host }) {
  const { day: given = {}, ...frameHandlers } = handlers;
  const on = { onClose: none, onOpenItem: none, onRetry: /** @type {() => unknown} */ (none), ...given };
  const phone = host ? "shell" in host : layout === "phone";
  let shown = false;
  /** @type {HTMLElement | null} */
  let opener = null;

  /** The list left the screen (Close, Escape, the sheet closed): the caller is told once. */
  function closed() {
    if (!shown) return;
    shown = false;
    on.onClose();
  }

  const built = host || (phone ? createPhoneFrame({ backdrop: backdropOf(backdrop), agentLook, handlers: frameHandlers })
    : createDesktopFrame({ backdrop: backdropOf(backdrop), handlers: frameHandlers, agentLook }));
  const desk = "shell" in built ? null : built;
  const pocket = "shell" in built ? built : null;

  /** Close, from the block's button or its Escape: off the drawer place, or the sheet back to its one line (which tells `closed`). */
  function close() {
    if (pocket) {
      if (shows(pocket, list.el)) pocket.shell.sheet.close(); else closed();
      pocket.shell.sheet.grip.focus({ preventScroll: true });
      return;
    }
    if (desk && shows(desk, list.el)) { focusBack(desk, opener); desk.setOverlay(null); }
    closed();
  }

  const list = createDayDecisions({ onClose: close, onOpenItem: (id) => on.onOpenItem(id), onRetry: () => on.onRetry(), lookOf: agentLook });
  // the sheet went down (its handle, a drag, Escape, or Close above): the caller hears it once, when it held this list
  const unhook = pocket ? pocket.onSheetClose(() => { if (heldLast(pocket, list.el)) closed(); }) : none;

  /** @param {DayDecisionsModel} model */
  function set({ day }) {
    if (!day) {
      shown = false;
      if (!shows(built, list.el)) return;
      if (pocket) pocket.shell.sheet.setPosition("collapsed"); else if (desk) { focusBack(desk, opener); desk.setOverlay(null); }
      return;
    }
    list.set({ state: day.state, day: day.day, reviews: day.reviews || [], delegated: day.delegated || [], delegatedTotal: day.delegatedTotal || 0, said: day.said });
    shown = true;
    if (pocket) {
      const sheet = pocket.shell.sheet;
      const now = sheet.content();
      if (!now || now.el !== list.el || now.name !== sheetName(day)) sheet.open({ el: list.el, name: sheetName(day), kind: "panel", view: "day_decisions" });
    } else if (desk && desk.overlay.firstElementChild !== list.el) {
      if (!desk.overlay.firstElementChild) opener = openerIn(desk);
      desk.setOverlay(list.el, "drawer");
    }
  }

  /** For a mount that ends: the frame hears this screen no more. */
  const dispose = () => unhook();

  return { el: built.el, set, frame: built, list, dispose };
}
