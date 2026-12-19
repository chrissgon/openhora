// @ts-check
// The form controls of the forms and dialogs block (UB-09): a field (a native text input, password, date, text area or select in the library's field group,
// its label above, its help under it and, once refused, its error message in place of the help, in the error ink, with the edge red through aria-invalid),
// the count of a capped text area at the right of its foot, the list's search group, the check box and the radio rows of the Model section. Each control
// sets its own height, width and box-sizing; a container only places it. Every word that came from data is set as text. Nothing here sends or reads.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";

let counter = 0;

/** @param {string} kind */
function nextId(kind) {
  counter += 1;
  return `wb-blk-${kind}-${counter}`;
}

/**
 * A whole number with a comma between thousands ("2,000").
 * @param {number} n
 * @returns {string}
 */
export function grouped(n) {
  return String(Math.max(0, Math.trunc(Number.isFinite(n) ? n : 0))).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

/**
 * The count of a capped text, "<n> / <cap>" ("118 / 2,000").
 * @param {number} length
 * @param {number} cap
 * @returns {string}
 */
export function countText(length, cap) {
  return `${grouped(length)} / ${grouped(cap)}`;
}

/**
 * @typedef {"text" | "password" | "date" | "textarea" | "select"} FieldKind
 * @typedef {{
 *   label: string, kind?: FieldKind, value?: string, help?: string, error?: string | null, mono?: boolean, placeholder?: string, disabled?: boolean,
 *   rows?: number, options?: string[], cap?: number, id?: string, onEnter?: (value: string) => void, onInput?: (value: string) => void
 * }} FieldSpec
 * @typedef {{ el: HTMLElement, control: HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement, setError: (message: string | null) => void }} Field
 */

/**
 * A field: `label` names it; `kind` is its native control (text by default); `help` stands under it until `error` replaces it; `mono` sets the code in the
 * monospace face (the one-time code); `cap` gives a text area its count at the right of its foot, which takes the error ink over the cap; `onEnter` sends
 * on Enter (a single-line control only).
 * @param {FieldSpec} spec
 * @returns {Field}
 */
export function createField(spec) {
  const kind = spec.kind || "text";
  const id = spec.id || nextId("field");
  const describedId = `${id}-d`;
  const classes = ["pui-input", kind === "textarea" ? "wb-blk-textarea" : kind === "select" ? "wb-blk-select" : "wb-blk-input", "wb-blk-edge"];
  if (spec.mono) classes.push("wb-blk-mono");
  /** @type {Record<string, string | number | boolean | undefined>} */
  const attrs = { id, class: classes.join(" "), disabled: spec.disabled || undefined };
  /** @type {HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement} */
  let control;
  if (kind === "select") {
    const options = (spec.options || []).map((word) => h("option", { selected: word === spec.value || undefined, text: word }));
    control = /** @type {HTMLSelectElement} */ (h("select", attrs, ...options));
  } else if (kind === "textarea") {
    control = /** @type {HTMLTextAreaElement} */ (h("textarea", { ...attrs, rows: spec.rows || 4, placeholder: spec.placeholder }, spec.value || ""));
    control.value = spec.value || "";
  } else {
    control = /** @type {HTMLInputElement} */ (h("input", { ...attrs, type: kind, placeholder: spec.placeholder }));
    if (spec.value) control.value = spec.value;
  }
  if (kind !== "select" && kind !== "textarea" && spec.value) control.setAttribute("value", spec.value);

  const message = h("small", {});
  const count = spec.cap ? h("small", { class: "wb-blk-count" }) : null;
  // a capped text area: the message and the count share one foot, which the control names; any other field: the message alone, when it has words
  const foot = count ? h("div", { class: "wb-blk-field-foot", id: describedId }, message, count) : null;
  if (!foot) message.setAttribute("id", describedId);
  const el = h("div", { class: "pui-field-group wb-blk-field" }, h("label", { for: id, text: spec.label }), control, foot || message);

  let error = spec.error || null;
  function draw() {
    const words = error || spec.help || "";
    message.textContent = words;
    message.classList.toggle("is-error", Boolean(error));
    if (error) control.setAttribute("aria-invalid", "true"); else control.removeAttribute("aria-invalid");
    if (!foot) message.hidden = !words;
    if (foot || words) control.setAttribute("aria-describedby", describedId); else control.removeAttribute("aria-describedby");
    if (count && spec.cap) {
      const length = String(control.value || "").length;
      count.textContent = countText(length, spec.cap);
      count.classList.toggle("is-error", length > spec.cap);
    }
  }
  /** @param {string | null} words */
  function setError(words) {
    error = words || null;
    draw();
  }
  control.addEventListener("input", () => {
    draw();
    if (spec.onInput) spec.onInput(String(control.value));
  });
  if (spec.onEnter && kind !== "textarea") {
    const send = spec.onEnter;
    control.addEventListener("keydown", (/** @type {Event} */ event) => {
      const key = /** @type {KeyboardEvent} */ (event);
      if (key.key !== "Enter" || key.isComposing || key.keyCode === 229) return;   // the Enter that commits an input method's composition sends nothing
      event.preventDefault();
      send(String(control.value));
    });
  }
  draw();
  return { el, control, setError };
}

/**
 * The list's search field: one library input group, the search icon in its addon and a search input named by its placeholder; the group draws the ring.
 * @param {{ placeholder: string, value?: string, onInput?: (value: string) => void }} spec
 * @returns {{ el: HTMLElement, input: HTMLInputElement }}
 */
export function createSearch({ placeholder, value, onInput }) {
  const input = /** @type {HTMLInputElement} */ (h("input", { class: "pui-input", type: "search", placeholder, "aria-label": placeholder, value: value || undefined }));
  if (value) input.value = value;
  if (onInput) input.addEventListener("input", () => onInput(String(input.value)));
  const el = h("label", { class: "pui-input-group wb-blk-search wb-blk-edge" }, h("span", { class: "pui-addon", "aria-hidden": "true" }, icon("search", 16)), input);
  return { el, input };
}

/**
 * A check box with its words, one row, at least 28 px high; the fill of a checked one is the theme colour (the library's).
 * @param {{ label: string, checked?: boolean, disabled?: boolean, onChange?: (checked: boolean) => void }} spec
 * @returns {{ el: HTMLElement, input: HTMLInputElement }}
 */
export function createCheck({ label, checked, disabled, onChange }) {
  const input = /** @type {HTMLInputElement} */ (h("input", { type: "checkbox", class: "pui-checkbox", checked: checked || undefined, disabled: disabled || undefined }));
  input.checked = Boolean(checked);
  if (onChange) input.addEventListener("change", () => onChange(Boolean(input.checked)));
  return { el: h("label", { class: "wb-blk-check" }, input, h("span", { text: label })), input };
}

/**
 * @typedef {{ value: string, label: string, sub?: string, checked?: boolean, disabled?: boolean }} RadioOption
 */

/**
 * The radio rows of the Model section: one radio group named `label`; each row its radio, the model id in the code face (cut with an ellipsis, whole in its
 * tooltip) and, when given, the muted line under it. The arrow keys move the choice (the browser's own radio group).
 * @param {{ label: string, name?: string, options: RadioOption[], onChoose?: (value: string) => void }} spec
 * @returns {{ el: HTMLElement, inputs: HTMLInputElement[] }}
 */
export function createRadios({ label, name, options, onChoose }) {
  const group = name || nextId("radios");
  const inputs = options.map((option) => {
    const input = /** @type {HTMLInputElement} */ (h("input", { type: "radio", class: "pui-radio", name: group, value: option.value, "aria-label": option.label,
      checked: option.checked || undefined, disabled: option.disabled || undefined }));
    input.checked = Boolean(option.checked);
    if (onChoose) input.addEventListener("change", () => { if (input.checked) onChoose(option.value); });
    return input;
  });
  const rows = options.map((option, i) => h("label", { class: "wb-blk-model" }, inputs[i],
    h("span", { class: "wb-blk-model-line" }, h("span", { class: "wb-blk-t-code wb-blk-model-name", title: option.label, text: option.label })),
    option.sub ? h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-model-sub", text: option.sub }) : null));
  return { el: h("div", { class: "wb-blk-models", role: "radiogroup", "aria-label": label }, ...rows), inputs };
}
