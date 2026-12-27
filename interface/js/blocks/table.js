// @ts-check
// A table of the interface (UB-10): the library's table with row hover, in a bordered box that scrolls sideways inside itself (the page never does) and
// takes the keyboard focus so the arrow keys scroll it; above it the section's title with its count, the toolbar and the legend; its states: loading (the
// header kept, the spinner and one line), empty (the dashed block and its sentence), error (the read failed, with Try again; never the empty state).
// No row is selected and no column is sorted: the row hover is a reading aid. A skill row opens a row for each model. It draws and calls its handlers.

import { rowKeys } from "./children.js";
import { h } from "../dom.js";
import { READ_FAILED } from "../format.js";
import { icon } from "../frame/icons.js";
import { syncChildren } from "./children.js";
import { loadingLine } from "./spinner.js";

/** @typedef {{ head: string, num?: boolean, time?: boolean, srOnly?: boolean }} Column */
/** @typedef {Node | string | null} Cell */
/** @typedef {{ cells: Cell[], kind?: "skill" | "model", hover?: boolean, key?: string }} Row  `key`: what the row is of, for the keys of its links and buttons */
/** @typedef {{ label: string, span: number, cells: Cell[] }} Foot */

/**
 * A section of a panel: its title, with its count when it has one, then its content.
 * @param {string} title
 * @param {{ count?: number }} opts
 * @param {...(Node | null)} content
 */
export function section(title, { count } = {}, ...content) {
  const head = h("h3", { class: "wb-blk-section-h" }, h("span", { class: "wb-blk-t-section", text: title }),
    typeof count === "number" ? h("span", { class: "pui-badge pui-soft pui-theme pui-rounded-full", text: String(count) }) : null);
  return h("section", { class: "wb-blk-section", "aria-label": title }, head, ...content);
}

/** The toolbar over a table: the filters and the "Dates" field in one row that wraps. @param {...Node} fields */
export function toolbar(...fields) {
  return h("div", { class: "wb-blk-tbar" }, ...fields);
}

/**
 * A filter: its label and a select one control high.
 * @param {{ id: string, label: string, options: string[], value?: string, onChange?: (value: string) => void }} field
 */
export function selectField({ id, label, options, value, onChange }) {
  const select = /** @type {HTMLSelectElement} */ (h("select", { id, class: "pui-input wb-blk-select wb-blk-edge" },
    ...options.map((o) => h("option", { value: o, selected: o === (value ?? options[0]), text: o }))));
  select.setAttribute("data-key", `filter ${id}`);
  if (onChange) select.addEventListener("change", () => onChange(select.value));
  return h("div", { class: "pui-field-group wb-blk-fld" }, h("label", { for: id, text: label }), select);
}

/**
 * The search field of a toolbar: the search icon, then the input.
 * @param {{ id: string, label: string, placeholder: string, onInput?: (value: string) => void }} field
 */
export function searchField({ id, label, placeholder, onInput }) {
  const input = /** @type {HTMLInputElement} */ (h("input", { id, class: "pui-input", type: "search", "aria-label": label, "data-key": `filter ${id}`, placeholder }));
  if (onInput) input.addEventListener("input", () => onInput(input.value));
  return h("div", { class: "pui-field-group wb-blk-fld" }, h("label", { for: id, text: label }),
    h("label", { class: "pui-input-group wb-blk-search wb-blk-edge" }, h("span", { class: "pui-addon", "aria-hidden": "true" }, icon("search", 16)), input));
}

/**
 * The legend of a table's badges, and the line that says what they mean.
 * @param {string} label
 * @param {Node[]} badges
 * @param {string} note
 */
export function legend(label, badges, note) {
  return h("div", { class: "wb-blk-legend", role: "group", "aria-label": label }, ...badges, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: note }));
}

/**
 * The bordered box and its table.
 * @param {{ label: string, caption: string, columns: Column[], rows: Row[], foot?: Foot | null }} model
 * @returns {HTMLElement}
 */
export function tableBox({ label, caption, columns, rows, foot }) {
  const align = (/** @type {number} */ i) => {
    const c = columns[i];
    return c && c.num ? "wb-blk-td-num" : c && c.time ? "wb-blk-td-time" : undefined;
  };
  const head = h("tr", {}, ...columns.map((c) => h("th", { scope: "col", class: c.num ? "wb-blk-td-num" : undefined },
    c.srOnly ? h("span", { class: "wb-blk-sr-only", text: c.head }) : c.head)));
  const body = rows.map((row) => h("tr", { class: [row.kind ? `wb-blk-trow-${row.kind}` : "", row.hover ? "is-hover" : ""].filter(Boolean).join(" ") || undefined },
    ...row.cells.map((cell, i) => h("td", { class: align(i) }, cell))));
  rows.forEach((row, i) => { if (row.key) rowKeys(body[i], row.key); });   // two rows may hold the same link or the same words
  const table = h("table", { class: "pui-table pui-hoverable wb-blk-table" },
    h("caption", { class: "wb-blk-sr-only", text: caption }), h("thead", {}, head), h("tbody", {}, ...body),
    foot ? h("tfoot", {}, h("tr", {}, h("th", { scope: "row", colspan: String(foot.span), text: foot.label }),
      ...foot.cells.map((cell, i) => h("td", { class: align(foot.span + i) }, cell)))) : null);
  return h("div", { class: "wb-blk-tbox", tabindex: "0", role: "region", "aria-label": `${label}, scrolls sideways`, "data-key": `box ${label}` }, table);
}

/**
 * The empty state: the dashed block with its sentence, and an action when there is a way out (a button or a link).
 * @param {string} text
 * @param {Node | null} [action]
 */
export function emptyBlock(text, action = null) {
  return h("div", { class: "wb-blk-empty-block", role: "status" }, h("span", { text }), action);
}

/**
 * A section's one muted sentence in place of its content (a part whose read the service does not answer: the plan's Q-1), in the panel's reading size.
 * @param {string} text
 */
export function mutedPara(text) {
  return h("p", { class: "wb-blk-pl-para wb-blk-t-muted", text });
}

/**
 * A read that failed: it says so, with Try again; a screen never shows the empty state or older data in its place.
 * @param {() => void} onRetry
 * @param {{ icon?: "circle-alert" | "circle-x" }} [opts]
 */
export function readFailed(onRetry, { icon: glyph = "circle-alert" } = {}) {
  const retry = h("button", { class: "pui-btn pui-outline pui-surface", type: "button", text: "Try again", "data-key": "again" });
  retry.addEventListener("click", () => onRetry());
  return h("div", { class: "wb-blk-tfail" },
    h("div", { class: "wb-blk-note pui-soft pui-error", role: "alert" }, icon(glyph, 16), h("span", { class: "wb-blk-note-text", text: READ_FAILED })), retry);
}

/**
 * The proof-checks notice under the skills table: the measurement check's word and the image check's word, or its reason. Both "ok": the check icon in
 * the success ink; else the cross in the error ink.
 * @param {{ measurement: string, image: string }} checks
 */
export function proofNotice({ measurement, image }) {
  const ok = measurement === "ok" && image === "ok";
  return h("div", { class: `wb-blk-note pui-soft ${ok ? "pui-success" : "pui-error"} wb-blk-pc-note`, role: "status" },
    icon(ok ? "circle-check" : "circle-x", 16), h("span", { class: "wb-blk-note-text", text: `Proof checks. Measurement: ${measurement}. Image: ${image}.` }));
}

/**
 * Names and their values, as a status and its reason ("Status": the badge "off" and why).
 * @param {[string, ...(Node | string)[]][]} rows
 */
export function keyValues(rows) {
  return h("dl", { class: "wb-blk-kv" }, ...rows.flatMap(([name, ...value]) => [h("dt", { text: name }), h("dd", {}, ...value)]));
}

/**
 * The name cell of a skill row: the chevron button that opens or closes its model rows, then the name.
 * @param {string} name
 * @param {{ expanded: boolean, onToggle: (name: string) => void }} opts
 */
export function skillName(name, { expanded, onToggle }) {
  const button = h("button", {
    class: "pui-btn pui-link pui-surface wb-blk-tdisc", type: "button", "aria-expanded": String(expanded),
    "aria-label": `${expanded ? "Hide" : "Show"} the models of ${name}`, "data-key": `models ${name}`, title: expanded ? "Hide the models" : "Show the models",
  }, icon("chevron-right", 12));
  button.addEventListener("click", () => onToggle(name));
  return h("span", { class: "wb-blk-trow-name" }, button, h("span", { text: name }));
}

/**
 * The name cell of a model row: the model in code, then its marks (recommended, auto) right after it.
 * @param {Node} model
 * @param {string[]} marks
 */
export function modelName(model, marks) {
  return h("span", { class: "wb-blk-trow-name" }, model, ...marks.map((m) => h("span", { class: "pui-badge pui-soft pui-muted", text: m })));
}

/**
 * A table with its states. `loadingText` is the one line under the kept header ("Loading the runs...").
 * @param {{ label: string, caption: string, columns: Column[], loadingText: string, onRetry: () => void, errorIcon?: "circle-alert" | "circle-x" }} opts
 */
export function createTableView({ label, caption, columns, loadingText, onRetry, errorIcon }) {
  const el = h("div", { class: "wb-blk wb-blk-tview" });

  /**
   * @param {{ state: "ready" | "loading" | "empty" | "error", rows?: Row[], foot?: Foot | null, emptyText?: string, caption?: string }} model
   */
  function set({ state, rows = [], foot = null, emptyText = "", caption: shown }) {
    if (state === "loading") el.setAttribute("aria-busy", "true"); else el.removeAttribute("aria-busy");
    /** @type {HTMLElement} */
    let content;
    if (state === "loading") {
      content = h("div", { class: "wb-blk-tstate" }, tableBox({ label, caption: shown || caption, columns, rows: [] }), loadingLine(loadingText));
      const box = content.querySelector(".wb-blk-tbox");   // while it loads the box holds no row: it is not a stop of the keyboard
      if (box) ["tabindex", "role", "aria-label"].forEach((name) => box.removeAttribute(name));
    } else if (state === "error") {
      content = readFailed(onRetry, { icon: errorIcon });
    } else if (state === "empty") {
      content = emptyBlock(emptyText);
    } else {
      content = tableBox({ label, caption: shown || caption, columns, rows, foot });
    }
    syncChildren(el, [content]);
  }
  return { el, set };
}
