// @ts-check
// The source panel (UB-18d, SCREEN-14): one source with its status, its description, the row of actions (Open, Upload new version or Check for
// updates), the notice of a file changed outside openhora, Details with the newest version, the versions newest first, what leaves, the command and
// Remove from Archive. A view for the place panel's shell: it draws and calls its handlers, and every word that came from data is set as text. The
// description's editor, the upload zone and "Show all <n>" open and close in the page; what they send goes to the handlers.

import { h } from "../dom.js";
import { SOURCE_MAX_BYTES, byteSize } from "../format.js";
import { icon } from "../frame/icons.js";
import { section, kv, badge, button, command, leaves, failure, note, para, field } from "./place-panel.js";
import { dropZone } from "./dropzone.js";
import { SOURCE_TONES } from "./place-archive.js";

/** How many versions are shown before "Show all <n>". */
export const VERSIONS_SHOWN = 3;
const TYPES = `PDF, Word, Excel, PowerPoint, HTML, CSV or text · up to ${byteSize(SOURCE_MAX_BYTES, true)}`;

/**
 * @typedef {{ label: string, name: string, gone?: boolean }} VersionRow
 * @typedef {{ name: string, fileType: string, size: string, date: string, warnings: string }} Newest
 * @typedef {{ open?: boolean, file?: import("./dropzone.js").DropFile | null, warning?: string | null, error?: string | null, over?: boolean, busy?: boolean }} Upload
 * @typedef {{
 *   state: "ready" | "error", error?: string | null, id: string, status?: string, stale?: boolean, type?: string, versionsCount?: number, updated?: string | null,
 *   description?: string | null, canWrite?: boolean, canRemove?: boolean, canOpen?: boolean, lastChecked?: string | null, staleLine?: string | null,
 *   changed?: number | null, openRefused?: boolean, editing?: boolean, upload?: Upload | null, origin?: string, newest?: Newest | null, versions?: VersionRow[],
 *   leave?: string[], never?: string[], command?: { label: string, text: string } | null, back?: string | null, sheet?: "half" | "full" | null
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

/**
 * @param {SourceModel} model
 * @param {{ onOpen?: () => void, onOpenVersion?: (name: string) => void, onUpload?: (files: FileList | File[]) => void, onUploadSend?: () => void,
 *   onUploadCancel?: () => void, onRemoveUpload?: (name: string) => void, onCheck?: () => void, onKeep?: () => void, onSaveDescription?: (text: string) => void,
 *   onRemove?: () => void, onCopy?: (text: string) => unknown, onRetry?: () => void }} handlers
 * @param {string} [prefix] the start of the ids of the view's fields, unique in the page
 * @returns {import("./place-panel.js").PanelView}
 */
export function sourceView(model, handlers, prefix = "wb-blk-src") {
  const base = { title: model.id, name: `Source ${model.id}`, back: model.back, sheet: model.sheet };
  if (model.state === "error") return { ...base, body: [failure(model.error, handlers.onRetry)] };
  const isFile = model.type === "file";
  const canWrite = Boolean(model.canWrite);

  // the summary: the status (and stale), the muted line, the description with its pencil, the row of actions
  const badges = h("span", { class: "wb-blk-pl-badges" }, badge(model.status || "", SOURCE_TONES[model.status || ""] || "muted"), model.stale ? badge("stale", "muted") : null);
  const descText = model.description
    ? h("p", { class: "wb-blk-pl-desc-t", text: model.description })
    : h("p", { class: "wb-blk-pl-desc-t wb-blk-t-muted", text: "No description yet." });
  const desc = h("div", { class: "wb-blk-pl-desc" }, descText);
  const area = h("textarea", { class: "pui-input wb-blk-pl-textarea", rows: "2", text: model.description || "" });
  const editor = h("div", { class: "wb-blk-pl-edit" },
    field({ label: "Description", control: area, help: "Agents read this to decide when to open it. An empty text clears it.", id: `${prefix}-desc` }),
    h("div", { class: "wb-blk-actions wb-blk-pl-btns" },
      button("Save", () => { if (handlers.onSaveDescription) handlers.onSaveDescription(/** @type {HTMLTextAreaElement} */ (area).value); }, { kind: "solid" }),
      button("Cancel", () => { edit(false); if (pencil) pencil.focus(); })));
  /** @param {boolean} open */
  const edit = (open) => { desc.hidden = open; editor.hidden = !open; };
  // the pencil and the editor's Cancel each hide themselves: the focus goes to the text, and back to the pencil
  const pencil = canWrite ? h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Edit description", title: "Edit description" }, icon("pencil", 14)) : null;
  if (pencil) {
    pencil.addEventListener("click", () => { edit(true); area.focus(); });
    desc.append(pencil);
  }
  edit(canWrite && Boolean(model.editing));

  const acts = h("div", { class: "wb-blk-pl-acts" });
  if (model.canOpen) acts.append(button("Open", handlers.onOpen, { glyph: "external-link" }));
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
      h("div", { class: "wb-blk-actions wb-blk-pl-btns" }, button("Upload", handlers.onUploadSend, { kind: "solid", disabled: !file || Boolean(upload.error), busy: upload.busy ? "Uploading..." : null }),
        button("Cancel", () => { show(false); opener.focus(); if (handlers.onUploadCancel) handlers.onUploadCancel(); })));
    const box = /** @type {HTMLElement} */ (uploadBox);
    /** @param {boolean} open */
    const show = (open) => { box.hidden = !open; };
    show(Boolean(upload.open));
    // the upload's Cancel hides itself with the box: the focus goes back to the button that opened it
    const opener = button("Upload new version", () => show(true), { glyph: "upload" });
    acts.append(opener);
  } else if (!isFile) {
    acts.append(button("Check for updates", handlers.onCheck, { glyph: "refresh-cw" }));
  }
  const summary = h("section", { class: "wb-blk-pl-sect wb-blk-pl-sum", "aria-label": "Summary" },
    h("p", { class: "wb-blk-pl-sumline" }, badges, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: summaryLine(model) })),
    desc, canWrite ? editor : null, acts, uploadBox,
    model.openRefused ? h("p", { class: "wb-blk-pl-para wb-blk-pl-openerr", role: "alert", text: `${model.id} could not be opened. Try again.` }) : null,
    !isFile ? para(model.lastChecked ? `Last checked ${model.lastChecked}` : "Not checked yet.", "wb-blk-t-small wb-blk-t-muted") : null,
    model.staleLine ? h("p", { class: "wb-blk-t-small wb-blk-pl-stale", text: model.staleLine }) : null,
    model.changed && canWrite ? note("warn", "The file changed outside openhora.", button(`Keep as version ${model.changed}`, handlers.onKeep, { kind: "solid", cls: "wb-blk-pl-small-btn" })) : null);

  const newest = model.newest || null;
  const details = section("Details", {}, kv([["Type", model.type || ""], ["Origin", h("span", { class: "wb-blk-t-code", title: model.origin || "", text: model.origin || "" })]]),
    newest ? h("p", { class: "wb-blk-pl-sub", text: "Newest version" }) : null,
    newest ? kv([["Name", newest.name], ["File type", newest.fileType], ["Size", newest.size], ["Date", newest.date], ["Warnings", newest.warnings]]) : null);

  const versions = model.versions || [];
  const rows = versions.map((v, i) => {
    /** @type {HTMLElement | null} */
    let end = null;
    if (v.gone) end = h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "file missing" });
    else if (model.canOpen) {
      const open = h("button", { class: "pui-btn pui-link pui-surface wb-blk-pl-ver-b", type: "button", "aria-label": `Open ${v.name}` }, h("span", { text: "Open" }), icon("external-link", 14));
      open.addEventListener("click", () => { if (handlers.onOpenVersion) handlers.onOpenVersion(v.name); });
      end = open;
    }
    return h("li", { class: "wb-blk-pl-ver", hidden: i >= VERSIONS_SHOWN }, h("span", { class: "wb-blk-pl-ver-t", title: v.label, text: v.label }), end);
  });
  const list = h("ul", { class: "wb-blk-pl-vers" }, ...rows);
  /** @type {HTMLElement | null} */
  let all = null;
  if (versions.length > VERSIONS_SHOWN) {
    // Show all goes once it is pressed: the focus goes to the first version it showed, its Open button or the row itself
    const more = button(`Show all ${versions.length}`, () => {
      rows.forEach((r) => { r.hidden = false; });
      more.remove();
      const first = rows[VERSIONS_SHOWN];
      const open = first.querySelector("button");
      if (open) open.focus();
      else { first.setAttribute("tabindex", "-1"); first.focus(); }
    }, { kind: "link", cls: "wb-blk-pl-inline" });
    all = more;
  }
  const versionsSection = section("Versions", {}, versions.length ? list : para("No versions yet.", "wb-blk-t-small wb-blk-t-muted"), all);

  const cmd = model.command ? section("Commands", {}, command(model.command.label, model.command.text, { onCopy: handlers.onCopy })) : null;
  // Remove from Archive is drawn where the page may write the source and, when the model says, remove it (`canRemove`)
  const remove = canWrite && model.canRemove !== false ? h("section", { class: "wb-blk-pl-sect", "aria-label": "Remove from Archive" },
    button("Remove from Archive", handlers.onRemove, { glyph: "trash-2", cls: "wb-blk-pl-remove" }),
    para("Agents stop reading it. Its files stay, and you can bring it back from Removed in the Archive.", "wb-blk-t-small wb-blk-t-muted")) : null;

  return { ...base, body: [summary, details, versionsSection, leaves(model.leave || [], model.never || []), cmd, remove] };
}
