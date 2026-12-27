// @ts-check
// The drop zone (UB-18d): every place that takes a file. A dashed box with the upload icon, one line to say what to do and one muted line for the
// types and the size; dragging over it shows "Drop to add"; a chosen file is its row (icon, name, size, Remove); a refusal is the red border and the
// sentence under the box. It hands the files to its handler and keeps none: what is chosen comes back in the model.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";

/**
 * A file the person chose: its name, its size as the screen words it, its icon, and `refused` when the service refused it (the red edge).
 * @typedef {{ name: string, size: string, glyph?: string, refused?: boolean }} DropFile
 */

/**
 * A file's row: its icon, its name (cut, whole in its title), its size and Remove.
 * @param {DropFile} file
 * @param {((name: string) => void) | undefined} onRemove
 */
export function fileRow(file, onRemove) {
  const remove = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": `Remove ${file.name}`, "data-key": `remove ${file.name}`, title: `Remove ${file.name}` }, icon("x", 16));
  remove.addEventListener("click", () => { if (onRemove) onRemove(file.name); });
  return h("div", { class: "wb-blk-pl-file" }, icon(file.glyph || "file-text", 16),
    h("span", { class: "wb-blk-pl-file-n", title: file.name, text: file.name }), h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: file.size }), remove);
}

/**
 * @param {{
 *   id: string, label: string | null, hint: string, multiple?: boolean, over?: boolean, error?: string | null, files?: DropFile[],
 *   onFiles?: (files: FileList | File[]) => void, onRemove?: (name: string) => void
 * }} spec
 * `label` null: the zone has no visible label and its input is named "File". `files`: the chosen file of a one-file zone, drawn inside the box; a zone
 * that takes several files draws its rows outside, so its box stays to take more.
 */
export function dropZone({ id, label, hint, multiple = false, over = false, error = null, files = [], onFiles, onRemove }) {
  const errId = `${id}-err`;
  const input = h("input", { class: "wb-blk-pl-drop-in", type: "file", id, "data-key": `file ${id}`, multiple, "aria-label": label ? null : "File" });
  input.addEventListener("change", () => {
    const chosen = /** @type {HTMLInputElement} */ (input).files;
    if (chosen && chosen.length && onFiles) onFiles(chosen);
  });
  const chosen = !multiple && files.length > 0;
  /** @type {HTMLElement} */
  let box;
  if (chosen) {
    input.setAttribute("tabindex", "-1");
    box = h("div", { class: `wb-blk-pl-drop is-chosen${files.some((f) => f.refused) ? " is-refused" : ""}` }, ...files.map((f) => fileRow(f, onRemove)), input);
  } else {
    if (error) { input.setAttribute("aria-invalid", "true"); input.setAttribute("aria-describedby", errId); }
    const idle = multiple ? "Drop files here or click to choose" : "Drop a file here or click to choose";
    const title = h("span", { class: "wb-blk-pl-drop-t", text: over ? "Drop to add" : idle });
    const mark = icon("upload", 18);
    mark.classList.add("wb-blk-pl-drop-ic");
    box = h("label", { class: `wb-blk-pl-drop${over ? " is-over" : ""}${error ? " is-refused" : ""}` }, input, mark, title, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: hint }));
    // dragging over: the theme border and fill, and the words "Drop to add"; the page holds no file, it hands the dropped ones to the screen
    box.addEventListener("dragover", (/** @type {DragEvent} */ event) => { event.preventDefault(); box.classList.add("is-over"); title.textContent = "Drop to add"; });
    box.addEventListener("dragleave", () => { box.classList.remove("is-over"); title.textContent = idle; });
    box.addEventListener("drop", (/** @type {DragEvent} */ event) => {
      event.preventDefault();
      box.classList.remove("is-over");
      title.textContent = idle;
      const dropped = event.dataTransfer ? event.dataTransfer.files : null;
      if (dropped && dropped.length && onFiles) onFiles(multiple ? dropped : [dropped[0]]);
    });
  }
  return h("div", { class: "pui-field-group wb-blk-pl-fld wb-blk-pl-drop-fld" },
    label ? h("label", { class: "wb-blk-pl-label", for: id, text: label }) : null, box,
    error ? h("small", { class: "wb-blk-pl-error", id: errId, role: "alert", text: error }) : null);
}
