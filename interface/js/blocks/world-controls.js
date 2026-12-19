// @ts-check
// The world controls (UB-03): the floating group at the bottom right of the world on the computer (900 px wide or more), always one vertical stack of raised
// icon buttons in the fixed column at the right edge: zoom out, zoom in, fit, and "Edit the office" (the pencil) last, drawn only while the screen says the page
// may edit the layout (`layout-write`, the layout read, the editor closed). The group never moves when a panel opens: it has no shifted place. It moves no
// camera and opens no route itself: each button calls its handler.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";

let counter = 0;

/** The buttons of the stack, in order; the edit control is the last and is drawn only with `canEdit`. */
export const WORLD_CONTROLS = Object.freeze([
  Object.freeze({ key: "zoomOut", label: "Zoom out", icon: "zoom-out" }),
  Object.freeze({ key: "zoomIn", label: "Zoom in", icon: "zoom-in" }),
  Object.freeze({ key: "fit", label: "Fit", icon: "maximize" }),
  Object.freeze({ key: "edit", label: "Edit the office", icon: "pencil" }),
]);

/**
 * The camera key a key press asks for: "+" zooms in and "-" zooms out, only outside a text field and with no Control, Meta or Alt (the browser's own zoom).
 * The screen that holds the world listens for the keys and calls the same handlers as the buttons; this block listens for none of them.
 * @param {{ key: string, ctrlKey?: boolean, metaKey?: boolean, altKey?: boolean, target?: unknown }} event
 * @returns {"zoomIn" | "zoomOut" | null}
 */
export function zoomKeyOf(event) {
  if (event.ctrlKey || event.metaKey || event.altKey) return null;
  const target = /** @type {{ tagName?: string, isContentEditable?: boolean } | null | undefined} */ (event.target);
  const tag = target && typeof target.tagName === "string" ? target.tagName.toUpperCase() : "";
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (target && target.isContentEditable)) return null;
  if (event.key === "+") return "zoomIn";
  if (event.key === "-") return "zoomOut";
  return null;
}

/**
 * @param {{ onZoomOut: () => void, onZoomIn: () => void, onFit: () => void, onEdit: () => void }} handlers
 */
export function createWorldControls({ onZoomOut, onZoomIn, onFit, onEdit }) {
  counter += 1;
  const tipId = `wb-blk-wtip-${counter}`;
  /** @type {Record<string, () => void>} */
  const handlers = { zoomOut: onZoomOut, zoomIn: onZoomIn, fit: onFit, edit: onEdit };
  // the edit control has no title: the library's tooltip shows its name, and the browser's own tooltip would stand beside it
  const buttons = WORLD_CONTROLS.map((control) => {
    const button = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-icon-btn", type: "button", "aria-label": control.label, ...(control.key === "edit" ? {} : { title: control.label }) }, icon(control.icon, 16));
    button.addEventListener("click", () => handlers[control.key]());
    return button;
  });
  const [zoomOut, zoomIn, fit, edit] = buttons;
  edit.setAttribute("aria-describedby", tipId);
  // the library's tooltip, to the left of the edit control, on hover and on keyboard focus; Escape hides it (the focus stays)
  const tip = h("span", { class: "pui-tooltip wb-blk-wtip", role: "tooltip", id: tipId, hidden: true, text: "Edit the office" });
  const el = h("div", { class: "wb-blk pui-group-row wb-blk-wtools", role: "group", "aria-label": "World controls" }, zoomOut, zoomIn, fit);

  /** @param {boolean} shown */
  const showTip = (shown) => { tip.hidden = !shown; };
  /** @param {HTMLElement} node */
  const keyboardFocus = (node) => {
    try { return typeof node.matches !== "function" || node.matches(":focus-visible"); } catch { return true; }
  };
  edit.addEventListener("mouseenter", () => showTip(true));
  edit.addEventListener("mouseleave", () => { if (document.activeElement !== edit || !keyboardFocus(edit)) showTip(false); });
  edit.addEventListener("focus", () => { if (keyboardFocus(edit)) showTip(true); });
  edit.addEventListener("blur", () => showTip(false));
  edit.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key === "Escape" && !tip.hidden) { showTip(false); event.stopPropagation(); }
  });

  /**
   * `canEdit`: the page's permissions for the project hold `layout-write`, the layout read answered and the editor is not open. Without it the edit
   * control is not drawn and nothing says so.
   * @param {{ canEdit: boolean }} model
   */
  function set({ canEdit }) {
    if (canEdit) {
      if (!el.contains(edit)) el.append(edit, tip);
    } else {
      showTip(false);
      edit.remove();
      tip.remove();
    }
  }
  return { el, set };
}
