// @ts-check
// The notice line of the Edit tab (UB-14), under the bar: the change notice (a warning, with "Load the stored layout"), the refusals of Save in the error
// style (the base changed, with "Load the stored layout"; a check, the first problem named; the configuration not accepted, with the accept command in a
// block with Copy) and the unreadable layout (a warning). Each keeps the draft; no hash is shown. It loads and copies nothing: it calls its handlers.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { noticeOf } from "./editor-model.js";

/** @typedef {import("./editor-model.js").Notice} Notice */

/**
 * @param {{ onLoad: () => void, onCopy: (command: string) => void }} handlers
 */
export function createEditorNotice({ onLoad, onCopy }) {
  const el = h("div", { class: "wb-blk-ed-notice", hidden: true });
  /** @type {string} */
  let command = "";
  /** @type {string} the notice drawn: the same notice set again keeps its alert node, so it is not announced again */
  let shown = "";

  /** @param {Notice | null} notice */
  function set(notice) {
    if (!notice) {
      shown = "";
      el.hidden = true;
      el.replaceChildren();
      return;
    }
    const key = JSON.stringify(notice);
    if (key === shown) return;
    shown = key;
    const { tone, text, action } = noticeOf(notice);
    /** @type {HTMLElement[]} */
    const parts = [h("div", { class: `wb-blk-note pui-soft pui-${tone}`, role: "alert" }, icon("circle-alert", 16), h("span", { class: "wb-blk-note-text", text }))];
    if (action === "load") {
      const load = h("button", { type: "button", class: "pui-btn pui-outline pui-surface wb-blk-ed-btn", text: "Load the stored layout" });
      load.addEventListener("click", () => onLoad());
      parts.push(h("div", { class: "wb-blk-ed-notice-actions" }, load));
    } else if (action === "copy" && notice.kind === "config") {
      command = notice.command;
      const copy = h("button", { type: "button", class: "pui-btn pui-outline pui-surface wb-blk-ed-copy", text: "Copy" });
      copy.addEventListener("click", () => onCopy(command));
      parts.push(h("div", { class: "wb-blk-ed-command" }, h("code", { class: "wb-blk-t-code wb-blk-ed-command-code", text: command }), copy));
    }
    el.replaceChildren(...parts);
    el.hidden = false;
  }
  return { el, set };
}
