// @ts-check
// The phone shell (UB-19, SCREEN-26): the phone layout as one column, chosen at 899 px wide or less by the width alone. Over the world, from the top: the icon
// bar, the spend-today button across the row under it, and the follow bar or the notice under that; the world fills the rest edge to edge, with the world
// controls (zoom out, zoom in, fit) at its bottom right and the agents' row on their line left of them, the toasts above them; then the bottom sheet, its
// handle on top in every position. The list opens as a drawer from the left. At full the sheet leaves the icon bar visible and makes the world inert; the
// spend-today button, the world controls, the agents' row and the toasts are hidden, and the screen pauses the world's drawing. The other blocks' parts
// (the world, the follow bar, the toasts, the agents' row, the list, the feed's line and what opens in the sheet) are put in their places as they are.
// The entry gate (SCREEN-1) is the same frame with the pairing sheet in one column and no icon bar and no world (`createPhoneGate`).

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { createPhoneBar } from "./phone-bar.js";
import { createPhoneSpend } from "./phone-spend.js";
import { createPhoneSheet } from "./phone-sheet.js";

/**
 * The phone's world controls, in the computer's order (UB-03): zoom out, zoom in and fit. Fit always stands with the zoom buttons, never in the icon bar
 * (maintainer, 2026-12-20); the phone has no edit control.
 */
export const PHONE_ZOOM = Object.freeze([
  Object.freeze({ key: "zoomOut", label: "Zoom out", icon: "zoom-out" }),
  Object.freeze({ key: "zoomIn", label: "Zoom in", icon: "zoom-in" }),
  Object.freeze({ key: "fit", label: "Fit the world", icon: "maximize" }),
]);

/**
 * The notice under the spend row: the service cannot be reached, or the project's configuration is not accepted (with its command and Copy). Either dims what
 * the page last read.
 * @typedef {{ kind: "unreachable", address: string } | { kind: "not-accepted", command: string }} PhoneNotice
 */

/**
 * @param {PhoneNotice} notice
 * @param {(command: string) => void} onCopy
 * @returns {HTMLElement}
 */
function noticeOf(notice, onCopy) {
  const words = notice.kind === "unreachable" ? `Cannot reach the service at ${notice.address}.` : "The project’s configuration is not accepted yet. Accept it in the terminal.";
  const note = h("div", { class: "wb-blk-note pui-soft pui-error", role: "alert" }, icon("circle-alert", 16), h("span", { class: "wb-blk-note-text", text: words }));
  const box = h("div", { class: "wb-blk-panel wb-blk-pnotice" }, note);
  if (notice.kind === "not-accepted") {
    const copy = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-pcopy", type: "button", "aria-label": "Copy: accept the configuration", text: "Copy" });
    const command = notice.command;
    copy.addEventListener("click", () => onCopy(command));
    box.append(h("div", { class: "wb-blk-pcommand" }, h("code", { class: "wb-blk-pcommand-code", text: command }), copy));
  }
  return box;
}

/**
 * @param {{
 *   onHelp: () => void, onSettings: () => void, onFit: () => void, onNext: () => void, onChoose: (id: string) => void, onAdd: () => void, onLeave: () => void,
 *   onList: () => void, onFeed: () => void, onInbox: () => void, onSpend: () => void, onZoomOut: () => void, onZoomIn: () => void, onCopy: (command: string) => void,
 *   onFullChange?: (full: boolean) => void, onSheetClose?: () => void, onSheetPosition?: (position: "collapsed" | "half" | "full") => void, outsideClose?: boolean,
 * }} handlers  `onSheetPosition`, when given, hears every position the sheet moves to (the frame lifts the world while it stands at half)
 */
export function createPhoneShell(handlers) {
  const { onSpend, onZoomOut, onZoomIn, onFit, onCopy, onFullChange, onSheetClose, onSheetPosition } = handlers;
  const bar = createPhoneBar(handlers);
  const spend = createPhoneSpend({ onOpen: onSpend });

  const zoomHandlers = { zoomOut: onZoomOut, zoomIn: onZoomIn, fit: onFit };
  const zoom = h("div", { class: "pui-group-row wb-blk-pzoom", role: "group", "aria-label": "World controls" }, ...PHONE_ZOOM.map((z) => {
    const b = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-icon-btn", type: "button", "aria-label": z.label, title: z.label }, icon(z.icon, 16));
    b.addEventListener("click", () => zoomHandlers[/** @type {"zoomOut" | "zoomIn" | "fit"} */ (z.key)]());
    return b;
  }));

  // the places of the other blocks' parts, empty and hidden until a part is put in
  const world = h("div", { class: "wb-blk-pworld" });
  const top = h("div", { class: "wb-blk-ptop", hidden: true });
  const drawer = h("div", { class: "wb-blk-pdrawer", hidden: true });
  const rail = h("div", { class: "wb-blk-prail", hidden: true });
  const toasts = h("div", { class: "wb-blk-ptoasts", hidden: true });
  const stand = h("div", { class: "wb-blk-pstand" }, world, bar.el, spend.el, top, drawer, rail, zoom, toasts);

  const el = h("div", { class: "wb-blk wb-blk-phone", role: "group", "aria-label": "Phone layout" });
  let full = false;
  const sheet = createPhoneSheet({
    onPosition(position) {
      const now = position === "full";
      el.classList.toggle("is-sheet-full", now);
      // at full the world and what floats over it take no focus and no pointer; the icon bar stays usable (phone REQ-4, REQ-14)
      for (const node of [world, rail, zoom, toasts, spend.el, top]) {
        if (now) node.setAttribute("inert", ""); else node.removeAttribute("inert");
      }
      if (now !== full) { full = now; if (onFullChange) onFullChange(now); }
      if (onSheetPosition) onSheetPosition(position);
    },
    onDrag(dragging) { el.classList.toggle("is-dragging", dragging); },
    onClose() { if (onSheetClose) onSheetClose(); },
    measure() {
      if (typeof el.getBoundingClientRect !== "function") return null;
      const frame = el.getBoundingClientRect().height;
      const line = sheet.el.querySelector(".wb-blk-psheet-line");
      const lineHeight = line && typeof line.getBoundingClientRect === "function" ? line.getBoundingClientRect().height : 0;
      if (!frame) return null;
      return { collapsed: 24 + lineHeight, half: frame / 2, full: frame - 68 };
    },
  });
  el.append(stand, sheet.el);

  /** @type {PhoneNotice | null} */
  let notice = null;
  /** @type {HTMLElement | null} */
  let follow = null;

  function drawTop() {
    const content = notice ? noticeOf(notice, onCopy) : follow;
    if (content) top.replaceChildren(content); else top.replaceChildren();
    top.hidden = !content;
    el.classList.toggle("is-dim", Boolean(notice));
  }

  /**
   * Put a part in its place, or empty the place with null.
   * @param {"world" | "follow" | "drawer" | "rail" | "toasts"} place
   * @param {HTMLElement | null} part
   */
  function put(place, part) {
    if (place === "follow") { follow = part; drawTop(); return; }
    const box = { world, drawer, rail, toasts }[place];
    if (part) box.replaceChildren(part); else box.replaceChildren();
    if (place !== "world") box.hidden = !part;
  }

  /**
   * `live` and `notLive` are not drawn here: they are the figures the meters (`createPhoneMeters`) draw under their rows when the spend row opens them.
   * @param {{ projects: { id: string, name: string }[], selected: string | null, inbox: { state: "ready" | "loading", count: number }, credentials: import("./spend-model.js").Credential[], listOpen?: boolean, settingsOpen?: boolean,
   *   inboxOpen?: boolean, live?: { usdPerMin: number, tokPerMin: number } | null, notLive?: number }} model
   */
  function set(model) {
    bar.set(model);
    spend.set(model.credentials);
  }

  /** @param {PhoneNotice | null} next */
  function setNotice(next) {
    notice = next;
    drawTop();
  }

  return { el, set, put, setNotice, bar, spend, sheet, zoom, top };
}

/**
 * The entry gate on the phone (SCREEN-1): before any route opens, the pairing sheet in one column on the ground; no icon bar, no world.
 */
export function createPhoneGate() {
  const el = h("div", { class: "wb-blk wb-blk-phone wb-blk-pgate", role: "group", "aria-label": "Entry gate" });
  /** @param {HTMLElement | null} sheet */
  function set(sheet) {
    if (sheet) el.replaceChildren(sheet); else el.replaceChildren();
  }
  return { el, set };
}
