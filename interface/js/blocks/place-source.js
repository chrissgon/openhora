// @ts-check
// The source panel (UB-18d, SCREEN-14): one source with its status, its description, the row of actions (Download, Upload new version or Check for
// updates), the notice of a file changed outside openhora, Details with the newest version, the versions newest first, what leaves, the command and
// Remove from Archive. A view for the place panel's shell: it draws and calls its handlers, and every word that came from data is set as text. The
// description's editor, the upload zone and "Show all <n>" open and close in the page; what they send goes to the handlers.

import { h } from "../dom.js";
import { DOWNLOAD, DOWNLOADING, FILE_NOT_KEPT, SOURCE_MAX_BYTES, byteSize } from "../format.js";
import { icon } from "../frame/icons.js";
import { section, kv, badge, button, command, leaves, failure, note, para, field, ofProject } from "./place-panel.js";
import { dropZone } from "./dropzone.js";
import { createUnsaved } from "./unsaved.js";
import { SOURCE_TONES } from "./place-archive.js";

/** How many versions are shown before "Show all <n>". */
export const VERSIONS_SHOWN = 3;
const TYPES = `PDF, Word, Excel, PowerPoint, HTML, CSV or text · up to ${byteSize(SOURCE_MAX_BYTES, true)}`;

/**
 * @typedef {{ label: string, name: string, gone?: boolean, busy?: boolean }} VersionRow
 * @typedef {{ name: string, fileType: string, size: string, date: string, warnings: string }} Newest
 * @typedef {{ open?: boolean, file?: import("./dropzone.js").DropFile | null, warning?: string | null, error?: string | null, over?: boolean, busy?: boolean }} Upload
 * @typedef {{
 *   state: "ready" | "error", error?: string | null, id: string, status?: string, stale?: boolean, type?: string, versionsCount?: number, updated?: string | null,
 *   description?: string | null, saved?: string | null, began?: string | null, heldBack?: boolean, canWrite?: boolean, canRemove?: boolean, canOpen?: boolean, lastChecked?: string | null, staleLine?: string | null,
 *   changed?: number | null, openRefused?: string | null, opening?: boolean, openBusy?: boolean, versionsNote?: string | null, allShown?: boolean,
 *   editing?: boolean, upload?: Upload | null, origin?: string, newest?: Newest | null, versions?: VersionRow[],
 *   leave?: string[], never?: string[], command?: { label: string, text: string } | null, back?: string | null, project?: string | null, sheet?: "half" | "full" | null
 * }} SourceModel
 */

/**
 * The muted summary line: "<type> · <n> versions · updated <date>", or "<type> · no versions yet".
 * @param {SourceModel} model
 */
export function summaryLine(model) {
  const n = model.versionsCount || 0;
  if (!n) return `${model.type} · no versions yet`;
  return `${model.type} · ${n} ${n === 1 ? "version" : "versions"} · updated ${model.updated}`;
}

/** Said when Save is pressed over a description that changed after the person started writing: nothing is sent. */
export const CHANGED_DESCRIPTION = "The description changed after you started writing. Read the new version below.";

/**
 * @param {SourceModel} model
 * @param {{ onOpen?: () => void, onOpenVersion?: (name: string) => void, onUpload?: (files: FileList | File[]) => void, onUploadSend?: () => void,
 *   onUploadCancel?: () => void, onRemoveUpload?: (name: string) => void, onCheck?: () => void, onKeep?: () => void, onSaveDescription?: (text: string) => void,
 *   onSaveMineDescription?: (text: string) => void, onTypeDescription?: (text: string, began: string) => void, onCancelDescription?: () => void,
 *   onRemove?: () => void, onCopy?: (text: string) => unknown, onRetry?: () => void,
 *   onShowAll?: () => void, onUploadOpen?: () => void, onEditDescription?: () => void }} handlers  the last three keep what was opened when the panel is drawn again
 * @param {string} [prefix] the start of the ids of the view's fields, unique in the page
 * @returns {import("./place-panel.js").PanelView}
 */
export function sourceView(model, handlers, prefix = "wb-blk-src") {
  const base = { title: model.id, name: `Source ${model.id}`, back: model.back, sheet: model.sheet, of: model.project };
  if (model.state === "error") return { ...base, body: [failure(model.error, handlers.onRetry, model.id)] };
  const isFile = model.type === "file";
  const canWrite = Boolean(model.canWrite);

  // the summary: the status (and stale), the muted line, the description with its pencil, the row of actions
  const badges = h("span", { class: "wb-blk-pl-badges" }, badge(model.status || "", SOURCE_TONES[model.status || ""] || "muted"), model.stale ? badge("stale", "muted") : null);
  // the description the service holds; `model.description` is what was typed when something is
  const saved = typeof model.saved === "string" ? model.saved : model.description || "";
  const descText = saved
    ? h("p", { class: "wb-blk-pl-desc-t", text: saved })
    : h("p", { class: "wb-blk-pl-desc-t wb-blk-t-muted", text: "No description yet." });
  const desc = h("div", { class: "wb-blk-pl-desc" }, descText);
  const began = typeof model.began === "string" ? model.began : saved;
  const first = typeof model.saved === "string" ? model.description || "" : saved;
  const area = /** @type {HTMLTextAreaElement} */ (h("textarea", { class: "pui-input wb-blk-pl-textarea", rows: "2", text: first }));
  area.value = first;
  area.setAttribute("data-key", ofProject(model.project, `description ${model.id}`));
  const row = h("div", { class: "wb-blk-actions wb-blk-pl-btns" },
    button("Save", () => { if (handlers.onSaveDescription) handlers.onSaveDescription(area.value); }, { kind: "solid", key: `save ${model.id}` }),
    button("Cancel", () => { edit(false); if (pencil) pencil.focus(); if (handlers.onCancelDescription) handlers.onCancelDescription(); }, { key: `cancel ${model.id}` }));
  const unsaved = createUnsaved({
    area, row, label: "The new version of the description",
    written: () => area.value.trim() !== began.trim() && area.value.trim() !== saved.trim(),
    changed: () => began.trim() !== saved.trim(), newer: () => saved || "No description yet.",
    saveMine: () => { if (handlers.onSaveMineDescription) handlers.onSaveMineDescription(area.value); },
  });
  area.addEventListener("input", () => { if (handlers.onTypeDescription) handlers.onTypeDescription(area.value, began); unsaved.sync(); });
  const editor = h("div", { class: "wb-blk-pl-edit" },
    model.heldBack && began.trim() !== saved.trim() ? note("error", CHANGED_DESCRIPTION) : null,
    field({ label: "Description", control: area, help: "Agents read this to decide when to open it. An empty text clears it.", id: `${prefix}-desc`, of: model.project }),
    row, unsaved.after);
  /** @param {boolean} open */
  const edit = (open) => { desc.hidden = open; editor.hidden = !open; };
  // the pencil and the editor's Cancel each hide themselves: the focus goes to the text, and back to the pencil
  const pencil = canWrite ? h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Edit description", title: "Edit description", "data-key": `edit ${model.id}` }, icon("pencil", 14)) : null;
  if (pencil) {
    pencil.addEventListener("click", () => { edit(true); area.focus(); if (handlers.onEditDescription) handlers.onEditDescription(); });
    desc.append(pencil);
  }
  edit(canWrite && Boolean(model.editing));

  const acts = h("div", { class: "wb-blk-pl-acts" });
  if (model.canOpen) {
    const get = button(model.openBusy ? DOWNLOADING : DOWNLOAD, handlers.onOpen, { key: `open ${model.id}` });
    // marked, not disabled: the focus stays on what was pressed (a press while a file is read does nothing)
    if (model.opening) get.setAttribute("aria-disabled", "true");
    acts.append(get);
  }
  const upload = model.upload || {};
  /** @type {HTMLElement | null} */
  let uploadBox = null;
  if (isFile && canWrite) {
    const file = upload.file || null;
    uploadBox = h("div", { class: "wb-blk-pl-upload" },
      dropZone({ id: `${prefix}-up`, label: null, hint: TYPES, over: upload.over, files: file ? [file] : [], error: file ? null : upload.error || null,
        onFiles: handlers.onUpload, onRemove: handlers.onRemoveUpload }),
      file && upload.error ? h("small", { class: "wb-blk-pl-error", role: "alert", text: upload.error }) : null,
      upload.warning ? note("warn", upload.warning) : null,
      para("The earlier versions stay. Agents read the newest one.", "wb-blk-t-small wb-blk-t-muted"),
      h("div", { class: "wb-blk-actions wb-blk-pl-btns" }, button("Upload", handlers.onUploadSend, { kind: "solid", disabled: !file || Boolean(upload.error), busy: upload.busy ? "Uploading..." : null, key: `upload ${model.id}` }),
        button("Cancel", () => { show(false); opener.focus(); if (handlers.onUploadCancel) handlers.onUploadCancel(); }, { key: `cancel upload ${model.id}` })));
    const box = /** @type {HTMLElement} */ (uploadBox);
    /** @param {boolean} open */
    const show = (open) => { box.hidden = !open; };
    show(Boolean(upload.open));
    // the upload's Cancel hides itself with the box: the focus goes back to the button that opened it
    const opener = button("Upload new version", () => { show(true); if (handlers.onUploadOpen) handlers.onUploadOpen(); }, { glyph: "upload", key: `new version ${model.id}` });
    acts.append(opener);
  } else if (!isFile) {
    acts.append(button("Check for updates", handlers.onCheck, { glyph: "refresh-cw", key: `check ${model.id}` }));
  }
  const refused = model.openRefused ? h("p", { class: "wb-blk-pl-para wb-blk-pl-openerr", role: "alert", text: model.openRefused }) : null;
  const stale = model.staleLine ? h("p", { class: "wb-blk-t-small wb-blk-pl-stale", text: model.staleLine }) : null;
  const summary = h("section", { class: "wb-blk-pl-sect wb-blk-pl-sum", "aria-label": "Summary" },
    h("p", { class: "wb-blk-pl-sumline" }, badges, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: summaryLine(model) })),
    desc, canWrite ? editor : null, acts, uploadBox,
    refused,
    !isFile ? para(model.lastChecked ? `Last checked ${model.lastChecked}` : "Not checked yet.", "wb-blk-t-small wb-blk-t-muted") : null,
    stale,
    model.changed && canWrite ? note("warn", "The file changed outside openhora.", button(`Keep as version ${model.changed}`, handlers.onKeep, { kind: "solid", cls: "wb-blk-pl-small-btn", key: `keep ${model.id}` })) : null);

  const newest = model.newest || null;
  const details = section("Details", {}, kv([["Type", model.type || ""], ["Origin", h("span", { class: "wb-blk-t-code", title: model.origin || "", text: model.origin || "" })]]),
    newest ? h("p", { class: "wb-blk-pl-sub", text: "Newest version" }) : null,
    newest ? kv([["Name", newest.name], ["File type", newest.fileType], ["Size", newest.size], ["Date", newest.date], ["Warnings", newest.warnings]]) : null);

  const versions = model.versions || [];
  const rows = versions.map((v, i) => {
    /** @type {HTMLElement | null} */
    let end = null;
    if (v.gone) end = h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: FILE_NOT_KEPT });
    else if (model.canOpen) {
      const open = h("button", { class: "pui-btn pui-link pui-surface wb-blk-pl-ver-b", type: "button", "aria-label": v.busy ? null : `${DOWNLOAD} ${v.name}`, "data-key": `open ${model.id} ${v.name}` },
        h("span", { text: v.busy ? DOWNLOADING : DOWNLOAD }));
      if (model.opening) open.setAttribute("aria-disabled", "true");
      open.addEventListener("click", () => { if (handlers.onOpenVersion) handlers.onOpenVersion(v.name); });
      end = open;
    }
    return h("li", { class: "wb-blk-pl-ver", hidden: i >= VERSIONS_SHOWN && !model.allShown }, h("span", { class: "wb-blk-pl-ver-t", title: v.label, text: v.label }), end);
  });
  const list = h("ul", { class: "wb-blk-pl-vers" }, ...rows);
  /** @type {HTMLElement | null} */
  let all = null;
  if (versions.length > VERSIONS_SHOWN && !model.allShown) {
    // Show all goes once it is pressed: the focus goes to the first version it showed, its Download button or the row itself
    const more = button(`Show all ${versions.length}`, () => {
      rows.forEach((r) => { r.hidden = false; });
      more.remove();
      if (handlers.onShowAll) handlers.onShowAll();
      const first = rows[VERSIONS_SHOWN];
      const open = first.querySelector("button");
      if (open) open.focus();
      else { first.setAttribute("tabindex", "-1"); first.focus(); }
    }, { kind: "link", cls: "wb-blk-pl-inline", key: `versions ${model.id}` });
    all = more;
  }
  const versionsSection = section("Versions", {}, versions.length ? list : model.versionsNote ? null : para("No versions yet.", "wb-blk-t-small wb-blk-t-muted"), all,
    model.versionsNote ? para(model.versionsNote, "wb-blk-t-small wb-blk-t-muted") : null);

  const cmd = model.command ? section("Commands", {}, command(model.command.label, model.command.text, { onCopy: handlers.onCopy })) : null;
  // Remove from Archive is drawn where the page may write the source and, when the model says, remove it (`canRemove`)
  const remove = canWrite && model.canRemove !== false ? h("section", { class: "wb-blk-pl-sect", "aria-label": "Remove from Archive" },
    button("Remove from Archive", handlers.onRemove, { glyph: "trash-2", cls: "wb-blk-pl-remove", key: `remove ${model.id}` }),
    para("Agents stop reading it. Its files stay, and you can bring it back from Removed in the Archive.", "wb-blk-t-small wb-blk-t-muted")) : null;

  return { ...base, heed: [refused, stale], body: [summary, details, versionsSection, leaves(model.leave || [], model.never || []), cmd, remove] };
}
