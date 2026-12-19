// @ts-check
// The editor's bar (UB-14), fixed at the top of the Edit tab: Undo and Redo in a group, then at the right Cancel and Save; under it the status line
// ("No changes yet", the badge "Unsaved changes" with the steps to undo, the spinner with "Saving the layout", or the badge "Layout saved").
// It keeps no history: it shows the counts it is given and calls its handlers.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { spinner } from "./spinner.js";
import { setDisabled } from "./editor-fields.js";
import { stepsLine } from "./editor-model.js";

/** @typedef {import("./editor-model.js").Phase} Phase */
/** @typedef {{ phase: Phase, undo: number, redo: number }} BarModel */

/**
 * @param {{ onUndo: () => void, onRedo: () => void, onCancel: () => void, onSave: () => void }} handlers
 */
export function createEditorBar({ onUndo, onRedo, onCancel, onSave }) {
  /** @param {string} label @param {string} glyph */
  const iconButton = (label, glyph) => h("button", { type: "button", class: "pui-btn pui-outline pui-surface wb-blk-icon-btn", "aria-label": label, title: label }, icon(glyph, 16));
  const undo = iconButton("Undo", "undo-2");
  const redo = iconButton("Redo", "redo-2");
  const cancel = h("button", { type: "button", class: "pui-btn pui-outline pui-surface wb-blk-ed-btn", text: "Cancel" });
  const save = h("button", { type: "button", class: "pui-btn pui-solid pui-theme wb-blk-ed-btn", text: "Save" });
  undo.addEventListener("click", () => onUndo());
  redo.addEventListener("click", () => onRedo());
  cancel.addEventListener("click", () => onCancel());
  save.addEventListener("click", () => onSave());

  const bar = h("div", { class: "wb-blk-ed-bar", role: "toolbar", "aria-label": "Editor" },
    h("div", { class: "pui-group-row", role: "group", "aria-label": "History" }, undo, redo),
    h("span", { class: "wb-blk-grow" }), cancel, save);
  const status = h("div", { class: "wb-blk-ed-status", role: "status" });
  const el = h("div", { class: "wb-blk-ed-fixed" }, bar, status);

  /** @param {BarModel} model */
  function set({ phase, undo: steps, redo: ahead }) {
    const saving = phase === "saving";
    setDisabled(undo, saving || steps < 1);
    setDisabled(redo, saving || ahead < 1);
    setDisabled(cancel, saving);
    // Save is disabled while the draft equals the stored layout and while saving; under a refusal it stays as drawn (the screen refuses it, blocksSave)
    setDisabled(save, phase !== "dirty");
    if (saving) save.replaceChildren(spinner(12), "Saving...");
    else if (save.textContent !== "Save") save.replaceChildren("Save");
    if (saving) save.setAttribute("aria-busy", "true"); else save.removeAttribute("aria-busy");

    if (phase === "dirty") {
      status.replaceChildren(h("span", { class: "pui-badge pui-soft pui-theme", text: "Unsaved changes" }), h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: stepsLine(steps) }));
    } else if (saving) {
      status.replaceChildren(spinner(12), h("span", { class: "wb-blk-t-small", text: "Saving the layout" }));
    } else if (phase === "saved") {
      status.replaceChildren(h("span", { class: "pui-badge pui-soft pui-success wb-blk-ed-badge" }, icon("check", 12), "Layout saved"));
    } else {
      status.replaceChildren(h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "No changes yet" }));
    }
  }
  return { el, set, buttons: { undo, redo, cancel, save } };
}
