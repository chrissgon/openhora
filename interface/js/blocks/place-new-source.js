// @ts-check
// The Archive's New source view (UB-18b, SCREEN-13, its second state): where the source is (this computer, Google Drive, OneDrive, Notion), then the
// drop zone or the picker of that place, the short name and the description of one source, and the fixed foot that adds them. A source is picked,
// never typed. A view for the place panel's shell: it draws and calls its handlers, and every word that came from data is set as text.

import { h } from "../dom.js";
import { SOURCE_MAX_BYTES, byteSize } from "../format.js";
import { icon } from "../frame/icons.js";
import { section, button, command, failure, field, foot, para } from "./place-panel.js";
import { dropZone, fileRow } from "./dropzone.js";

/** The four places, in their order: the key, the name, the icon and the muted line. */
export const PLACES = Object.freeze([
  { key: "computer", name: "This computer", glyph: "monitor", line: "Files from this device." },
  { key: "drive", name: "Google Drive", glyph: "hard-drive", line: "Pick files from your Drive." },
  { key: "onedrive", name: "OneDrive", glyph: "cloud", line: "Pick files from your OneDrive." },
  { key: "notion", name: "Notion", glyph: "file-text", line: "Pick pages shared with openhora." },
]);

/** What each picker says and offers: its search field, its first crumb, and the sentence and command when its account is not connected. */
export const PICKERS = Object.freeze({
  drive: { search: "Search in Drive", root: "My Drive", unread: "Google Drive could not be read. Try again.",
    connect: "The platform is not connected to your Google account yet. The person who looks after it connects it once.", label: "Connect Google Drive" },
  onedrive: { search: "Search in OneDrive", root: "My files", unread: "OneDrive could not be read. Try again.",
    connect: "The platform is not connected to your Microsoft account yet. The person who looks after it connects it once.", label: "Connect OneDrive" },
  notion: { search: "Search pages", root: null, unread: "Notion could not be read. Try again.",
    connect: "Share the pages with openhora in Notion. The person who looks after the platform then connects it once.", label: "Save the Notion token" },
});

/** The short name's help, also the text of its (i) tooltip. */
export const SHORT_HELP = "Agents cite the source by this name. Lowercase letters, digits and hyphens, up to 40.";
/** The description's help. */
export const ABOUT_HELP = "Agents read this to decide when to open it.";
const TYPES = `PDF, Word, Excel, PowerPoint, HTML, CSV or text · up to ${byteSize(SOURCE_MAX_BYTES, true)}`;

/**
 * `refused`: the service's whole sentence for a file it refused (the row gets the red edge and is not counted).
 * @typedef {{ name: string, size: string, short?: string, refused?: string | null }} ChosenFile
 * @typedef {{ kind: "folder" | "file", name: string, date: string, sub?: string, checked?: boolean, disabled?: boolean, short?: string, glyph?: string }} PickItem
 * @typedef {{ short: string, description?: string, error?: string | null }} OneSource
 * @typedef {{
 *   place?: "computer" | "drive" | "onedrive" | "notion" | null, files?: ChosenFile[], over?: boolean,
 *   picker?: { state: "ready" | "not-connected" | "error", crumbs?: string[], query?: string, items?: PickItem[], command?: string },
 *   one?: OneSource | null, project?: string | null, sheet?: "half" | "full" | null, busy?: boolean
 * }} NewSourceModel
 */

/**
 * The short name of a chosen item, with the small button that edits it.
 * @param {string} name
 * @param {string} short
 * @param {((name: string) => void) | undefined} onEditShort
 */
function shortRow(name, short, onEditShort) {
  const edit = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": `Edit the short name of ${name}`, "data-key": `short ${name}`, title: "Edit the short name" }, icon("pencil", 14));
  edit.addEventListener("click", () => { if (onEditShort) onEditShort(name); });
  return h("div", { class: "wb-blk-pl-short" }, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "Short name" }), h("code", { class: "wb-blk-t-code", text: short }), edit);
}

/**
 * The fields of one source: its short name (filled from the file name) and what is in it.
 * @param {OneSource} one
 * @param {string} prefix
 * @param {string | null | undefined} project
 */
function oneFields(one, prefix, project) {
  const short = h("input", { class: "pui-input", type: "text", value: one.short });
  /** @type {HTMLInputElement} */ (short).value = one.short;
  const about = h("textarea", { class: "pui-input wb-blk-pl-textarea", rows: "3", text: one.description || "" });
  return {
    short, about,
    nodes: [
      field({ label: "Short name", control: short, info: SHORT_HELP, help: SHORT_HELP, error: one.error || null, id: `${prefix}-short`, of: project }),
      field({ label: "What's in it (optional)", control: about, info: ABOUT_HELP, help: ABOUT_HELP, id: `${prefix}-about`, of: project }),
    ],
  };
}

/**
 * @param {NewSourceModel} model
 * @param {{ onBack?: () => void, onPlace?: (place: string) => void, onFiles?: (files: FileList | File[]) => void, onRemoveFile?: (name: string) => void,
 *   onEditShort?: (name: string) => void, onAdd?: (one: { short: string, description: string } | null) => void, onOpenFolder?: (name: string) => void,
 *   onCrumb?: (index: number) => void, onPick?: (name: string, checked: boolean) => void, onSearch?: (query: string) => void,
 *   onCopy?: (text: string) => unknown, onRetry?: () => void }} handlers
 * @param {string} [prefix] the start of the ids of the view's fields, unique in the page
 * @returns {import("./place-panel.js").PanelView}
 */
export function newSourceView(model, handlers, prefix = "wb-blk-ns") {
  const place = model.place || null;
  const backRow = h("div", { class: "wb-blk-pl-backrow" }, button("Back to sources", handlers.onBack, { kind: "link", glyph: "arrow-left", cls: "wb-blk-pl-back", key: "back to sources" }));
  const cards = h("div", { class: "wb-blk-pl-cards", role: "group", "aria-label": "Where is it?" }, ...PLACES.map((p) => {
    const card = h("button", { class: `wb-blk-pl-card${p.key === place ? " is-sel" : ""}`, type: "button", "aria-pressed": p.key === place ? "true" : "false", "data-key": `place ${p.key}` },
      h("span", { class: "wb-blk-pl-card-t" }, icon(p.glyph, 16), h("span", { text: p.name })), h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: p.line }));
    card.addEventListener("click", () => { if (handlers.onPlace) handlers.onPlace(p.key); });
    return card;
  }));
  const where = section("New source", {}, h("p", { class: "wb-blk-pl-sub", text: "Where is it?" }), cards);
  const base = { title: "Archive", name: "Archive, New source", sheet: model.sheet };
  if (!place) return { ...base, body: [backRow, where] };

  /** @type {Array<HTMLElement | null>} */
  let pick = [];
  /** @type {HTMLElement | null} */
  let footer = null;
  /** @type {{ short: HTMLElement, about: HTMLElement } | null} */
  let fields = null;
  const addOne = () => {
    if (!handlers.onAdd) return;
    handlers.onAdd(fields ? { short: /** @type {HTMLInputElement} */ (fields.short).value, description: /** @type {HTMLTextAreaElement} */ (fields.about).value } : null);
  };
  /** @param {number} n */
  const addWord = (n) => (n === 1 ? "Add source" : `Add ${n} sources`);

  if (place === "computer") {
    const files = model.files || [];
    if (files.length === 1 && model.one) {
      // one file: the box keeps the file row (it takes more), then the fields of the one source
      const made = oneFields(model.one, prefix, model.project);
      fields = made;
      pick = [dropZone({ id: `${prefix}-file`, label: "File", hint: `${TYPES} each`, files: [{ name: files[0].name, size: files[0].size }], onFiles: handlers.onFiles, onRemove: handlers.onRemoveFile }), ...made.nodes];
      footer = foot(null, button("Add source", addOne, { kind: "solid", key: "add", busy: model.busy ? "Adding..." : null }));
    } else {
      const kept = files.filter((f) => !f.refused).length;
      pick = [dropZone({ id: `${prefix}-files`, label: "Files", hint: `${TYPES} each`, multiple: true, over: model.over, onFiles: handlers.onFiles })];
      if (files.length) {
        pick.push(h("ul", { class: "wb-blk-pl-uplist", "aria-label": "Chosen files" }, ...files.map((f) => h("li", { class: `wb-blk-pl-up${f.refused ? " is-refused" : ""}` },
          fileRow({ name: f.name, size: f.size }, handlers.onRemoveFile),
          f.refused ? h("small", { class: "wb-blk-pl-error", role: "alert", text: f.refused }) : shortRow(f.name, f.short || "", handlers.onEditShort)))));
        footer = foot(kept === 1 ? "1 file" : `${kept} files`, button(addWord(kept), addOne, { kind: "solid", key: "add", disabled: kept === 0, busy: model.busy ? "Adding..." : null }));
      }
    }
  } else {
    const spec = PICKERS[place];
    const picker = model.picker || { state: "ready" };
    if (picker.state === "not-connected") {
      pick = [para(spec.connect), command(spec.label, picker.command || "", { onCopy: handlers.onCopy })];
    } else if (picker.state === "error") {
      pick = [failure(spec.unread, handlers.onRetry)];
    } else {
      const crumbs = picker.crumbs || [];
      const nav = spec.root ? h("nav", { class: "wb-blk-pl-crumb", "aria-label": "Location" }, ...crumbs.flatMap((c, i) => {
        if (i === crumbs.length - 1) return [h("span", { class: "wb-blk-pl-crumb-here", "aria-current": "location", text: c })];
        const b = button(c, () => { if (handlers.onCrumb) handlers.onCrumb(i); }, { kind: "link", cls: "wb-blk-pl-crumb-b", key: `folder ${i} ${c}` });
        return [b, h("span", { class: "wb-blk-t-muted", "aria-hidden": "true", text: "/" })];
      })) : null;
      const input = h("input", { class: "pui-input", type: "search", placeholder: spec.search, "aria-label": spec.search, "data-key": "search", value: picker.query || null });
      input.addEventListener("input", () => { if (handlers.onSearch) handlers.onSearch(/** @type {HTMLInputElement} */ (input).value); });
      const items = picker.items || [];
      const rows = items.map((item) => {
        if (item.kind === "folder") {
          const open = h("button", { class: "wb-blk-pl-row wb-blk-pl-pick wb-blk-inset-focus", type: "button", "aria-label": `Open the folder ${item.name}`, "data-key": `folder ${item.name}` },
            icon("folder", 16), h("span", { class: "wb-blk-pl-row-t", text: item.name }), h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: item.date }), icon("chevron-right", 16));
          open.addEventListener("click", () => { if (handlers.onOpenFolder) handlers.onOpenFolder(item.name); });
          return h("li", { class: "pui-list-item wb-blk-pl-li" }, open);
        }
        const box = h("input", { type: "checkbox", class: "pui-checkbox", "aria-label": item.name, "data-key": `pick ${item.name}`, checked: Boolean(item.checked), disabled: Boolean(item.disabled) });
        box.addEventListener("change", () => { if (handlers.onPick) handlers.onPick(item.name, /** @type {HTMLInputElement} */ (box).checked); });
        const label = h("label", { class: `wb-blk-pl-row wb-blk-pl-pick${item.checked ? " is-sel" : ""}${item.disabled ? " is-off" : ""}` }, box, icon(item.glyph || "file-text", 16),
          h("span", { class: "wb-blk-pl-pick-t" }, h("span", { class: "wb-blk-pl-row-t", title: item.name, text: item.name }), item.sub ? h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: item.sub }) : null),
          h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: item.date }));
        const many = items.filter((i) => i.checked).length > 1;
        return h("li", { class: "pui-list-item wb-blk-pl-li" }, label, item.checked && many ? shortRow(item.name, item.short || "", handlers.onEditShort) : null);
      });
      pick = [h("div", { class: "wb-blk-pl-picker" }, nav, h("label", { class: "pui-input-group wb-blk-pl-search" }, h("span", { class: "pui-addon", "aria-hidden": "true" }, icon("search", 16)), input),
        h("ul", { class: "pui-list pui-hoverable wb-blk-pl-list" }, ...rows))];
      const chosen = items.filter((i) => i.checked).length;
      if (chosen === 1 && model.one) {
        const made = oneFields(model.one, prefix, model.project);
        fields = made;
        pick.push(...made.nodes);
        footer = foot(null, button("Add source", addOne, { kind: "solid", key: "add", busy: model.busy ? "Adding..." : null }));
      } else if (chosen > 1) {
        footer = foot(`${chosen} selected`, button(addWord(chosen), addOne, { kind: "solid", key: "add", busy: model.busy ? "Adding..." : null }));
      }
    }
  }
  return { ...base, body: [backRow, where, h("section", { class: "wb-blk-pl-sect", "aria-label": "Pick" }, ...pick)], foot: footer };
}
