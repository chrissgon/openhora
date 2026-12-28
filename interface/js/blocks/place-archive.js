// @ts-check
// The Archive panel (UB-18b, SCREEN-13): every source of the project with its status and last activity, the search that filters them in the page, the
// line after an add or a removal, and the removed sources that can be restored. New source in the head opens the New source view (place-new-source.js).
// A view for the place panel's shell: it draws and calls its handlers, and every word that came from data is set as text.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { section, badge, button, command, failure, emptyBlock, statusLine, disclosure } from "./place-panel.js";

/** The icon of each source type. @type {Readonly<Record<string, string>>} */
export const SOURCE_ICONS = Object.freeze({ file: "file-text", mail: "mail", notion: "notebook", drive: "hard-drive", calendar: "clock" });
/** The tone of each source status. @type {Readonly<Record<string, import("./place-panel.js").Tone>>} */
export const SOURCE_TONES = Object.freeze({ ok: "success", changed: "theme", missing: "error", empty: "muted" });
/** How many sources the Archive room draws as objects. */
export const ROOM_DRAWS = 24;

/**
 * @typedef {{ id: string, type: string, status: string, date: string, stale?: boolean, isNew?: boolean, description?: string, file?: string }} SourceRow
 * @typedef {{ id: string, date: string }} RemovedRow
 * @typedef {{
 *   state: "ready" | "error", error?: string | null, sources?: SourceRow[], canWrite?: boolean, query?: string,
 *   added?: string | null, removed?: string | null, removedList?: RemovedRow[], removedOpen?: boolean, line?: string | null,
 *   addCommand?: { label: string, text: string }, sheet?: "half" | "full" | null
 * }} ArchiveModel
 */

/**
 * The accessible name of a source's row: "<id>, <type>, [just added, ]<status>[, stale], <date>".
 * @param {SourceRow} source
 */
export function sourceRowName(source) {
  return [source.id, source.type, ...(source.isNew ? ["just added"] : []), source.status, ...(source.stale ? ["stale"] : []), source.date].join(", ");
}

/**
 * Whether a source matches the search: its short name, its description or its file name holds the text, in any case.
 * @param {SourceRow} source
 * @param {string} query
 */
export function sourceMatches(source, query) {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  return [source.id, source.description || "", source.file || ""].some((t) => t.toLowerCase().includes(q));
}

/**
 * @param {ArchiveModel} model
 * @param {{ onNewSource?: () => void, onOpenSource?: (id: string) => void, onRestore?: (id: string) => void, onUndo?: () => void, onCopy?: (text: string) => unknown,
 *   onRetry?: () => void, onSearch?: (query: string) => void }} handlers
 * @returns {import("./place-panel.js").PanelView}
 */
export function archiveView(model, handlers) {
  const actions = model.canWrite ? [button("New source", handlers.onNewSource, { glyph: "plus", cls: "wb-blk-pl-head-btn", key: "new source" })] : [];
  const base = { title: "Archive", name: "Archive", actions, sheet: model.sheet };
  if (model.state === "error") return { ...base, body: [failure(model.error, handlers.onRetry)] };

  const sources = model.sources || [];
  const removedList = model.removedList || [];
  const total = sources.length;
  const removedRow = removedList.length ? disclosure("Removed", removedList.length, Boolean(model.removedOpen),
    h("ul", { class: "pui-list wb-blk-pl-rems" }, ...removedList.map((r) => {
      const restore = button("Restore", () => { if (handlers.onRestore) handlers.onRestore(r.id); }, { name: `Restore ${r.id}`, cls: "wb-blk-pl-small-btn" });
      return h("li", { class: "pui-list-item wb-blk-pl-rem" },
        h("div", { class: "wb-blk-pl-rem-l" }, h("span", { class: "wb-blk-t-muted", text: r.id }), h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: `removed ${r.date}` })), restore);
    }))) : null;

  const answered = model.line ? statusLine(model.line) : null;      // the answer to a row's Restore: brought into view
  const lines = [
    model.added ? statusLine(`Source added: ${model.added}.`) : null,
    model.removed ? statusLine(`${model.removed} was removed.`, button("Undo", handlers.onUndo, { kind: "link", cls: "wb-blk-pl-inline", key: `undo ${model.removed}` })) : null,
    answered,
  ];
  if (!total) {
    const add = model.addCommand || null;
    return { ...base, heed: answered, body: [section("Sources", { count: 0, tone: "muted" }, ...lines,
      emptyBlock("No source yet. Add one with New source."), add ? command(add.label, add.text, { onCopy: handlers.onCopy }) : null), removedRow] };
  }

  const count = h("span", { class: "pui-badge pui-soft pui-theme pui-rounded-full" });
  const input = h("input", { class: "pui-input", type: "search", placeholder: "Search sources", "aria-label": "Search sources", "data-key": "search", value: model.query || null });
  const search = h("label", { class: "pui-input-group wb-blk-pl-search" }, h("span", { class: "pui-addon", "aria-hidden": "true" }, icon("search", 16)), input);
  const items = sources.map((source) => {
    const row = h("button", { class: `wb-blk-pl-row wb-blk-inset-focus${source.isNew ? " is-new" : ""}`, type: "button", "aria-label": sourceRowName(source), title: source.id, "data-id": source.id, "data-key": `source ${source.id}` },
      icon(SOURCE_ICONS[source.type] || "file-text", 16), h("span", { class: "wb-blk-pl-row-t", text: source.id }),
      source.isNew ? badge("just added", "theme") : null, badge(source.status, SOURCE_TONES[source.status] || "muted"), source.stale ? badge("stale", "muted") : null,
      h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: source.date }), icon("chevron-right", 16));
    row.addEventListener("click", () => { if (handlers.onOpenSource) handlers.onOpenSource(source.id); });
    return { source, row, li: h("li", { class: "pui-list-item wb-blk-pl-li" }, row) };
  });
  const list = h("ul", { class: "pui-list pui-hoverable wb-blk-pl-list" }, ...items.map((i) => i.li));
  // Down and Up move between the rows the search left shown, Home and End jump to the first and the last of them: a hidden row is never a stop
  list.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;
    const rows = items.filter((i) => !i.li.hidden).map((i) => i.row);
    if (!rows.length) return;
    const at = rows.indexOf(/** @type {HTMLElement} */ (document.activeElement));
    const last = rows.length - 1;
    const next = event.key === "Home" ? 0 : event.key === "End" ? last : event.key === "ArrowDown" ? Math.min(last, at + 1) : Math.max(0, at - 1);
    event.preventDefault();
    rows[next].focus();
  });
  const noMatchText = h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-pl-nomatch-t", role: "status" });
  // Clear search hides itself with the line it sits in: the focus goes to the search field
  const clear = () => {
    /** @type {HTMLInputElement} */ (input).value = "";
    filter("");
    if (handlers.onSearch) handlers.onSearch("");
    input.focus();
  };
  const noMatch = h("div", { class: "wb-blk-pl-nomatch" }, noMatchText, button("Clear search", clear, { kind: "link", cls: "wb-blk-pl-inline", key: "clear search" }));

  // the search filters in the page, with no request: the rows that do not match are hidden and the count reads "<shown> of <all>"; the screen hears of a
  // search the person typed or cleared (onSearch), never of the model's own query the view is built with
  /** @param {string} query */
  function filter(query) {
    let shown = 0;
    for (const { source, li } of items) {
      const match = sourceMatches(source, query);
      li.hidden = !match;
      if (match) shown += 1;
    }
    count.textContent = query.trim() ? `${shown} of ${total}` : String(total);
    noMatch.hidden = shown > 0;
    noMatchText.textContent = `No source matches “${query.trim()}”.`;
  }
  input.addEventListener("input", () => {
    const query = /** @type {HTMLInputElement} */ (input).value;
    filter(query);
    if (handlers.onSearch) handlers.onSearch(query);
  });
  filter(model.query || "");

  const note = total > ROOM_DRAWS ? `The Archive room draws ${ROOM_DRAWS} of them; all ${total} are listed here.` : null;
  return { ...base, heed: answered, body: [section("Sources", { count, note }, ...lines, search, list, noMatch), removedRow] };
}
