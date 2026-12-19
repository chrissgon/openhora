// @ts-check
// The editor tools' form fields (UB-14), drawn as every field is drawn (world-layout REQ-81): the label above a native control, the muted edge, and
// once refused the error message under it in the error ink, the edge in the error colour and aria-invalid. A field shows the value it is given and
// never overwrites what the person is typing in it.

import { h } from "../dom.js";
import { hexOf } from "./editor-model.js";

let counter = 0;

/** A fresh id for a field's control. @param {string} part */
export function fieldId(part) {
  counter += 1;
  return `wb-blk-ed-${part}-${counter}`;
}

/**
 * Turn a control on or off, the property and the attribute together.
 * @param {HTMLElement} node @param {boolean} flag
 */
export function setDisabled(node, flag) {
  /** @type {HTMLButtonElement} */ (node).disabled = flag;
  if (flag) node.setAttribute("disabled", ""); else node.removeAttribute("disabled");
}

/**
 * Put a value in a control unless it holds the focus (the person may be typing).
 * @param {HTMLElement} input @param {string} value
 */
function showValue(input, value) {
  if (document.activeElement === input) return;
  /** @type {HTMLInputElement} */ (input).value = value;
  input.setAttribute("value", value);
}

/**
 * A number field in tiles: the label above, the control, and its error message once refused.
 * @param {string} label @param {(value: number) => void} onChange
 */
export function numberField(label, onChange) {
  const id = fieldId("n");
  const input = h("input", { id, type: "number", class: "pui-input wb-blk-ed-input", inputmode: "numeric" });
  const error = h("small", { id: `${id}-d`, class: "is-error", hidden: true });
  /** @type {string} the value last given: an emptied field (or one holding text that is no number) goes back to it */
  let given = "";
  input.addEventListener("change", () => {
    const raw = /** @type {HTMLInputElement} */ (input).value;
    const value = Number(raw);
    if (raw.trim() !== "" && Number.isFinite(value)) onChange(Math.round(value));
    else /** @type {HTMLInputElement} */ (input).value = given;
  });
  const el = h("div", { class: "pui-field-group wb-blk-fld wb-blk-ed-fld" }, h("label", { for: id, text: label }), input, error);
  /** @param {{ value: number, error?: string | null, disabled?: boolean }} model */
  function set({ value, error: message = null, disabled = false }) {
    given = String(value);
    showValue(input, given);
    setDisabled(input, disabled);
    if (message) {
      input.setAttribute("aria-invalid", "true");
      input.setAttribute("aria-describedby", `${id}-d`);
      error.textContent = message;
      error.hidden = false;
    } else {
      input.removeAttribute("aria-invalid");
      input.removeAttribute("aria-describedby");
      error.textContent = "";
      error.hidden = true;
    }
  }
  return { el, input, set };
}

/**
 * A select with its label above.
 * @param {string} label @param {(value: string) => void} onChange @param {string} [extra] more classes of the select
 */
export function selectField(label, onChange, extra = "") {
  const id = fieldId("s");
  const select = h("select", { id, class: `pui-input wb-blk-ed-select${extra ? ` ${extra}` : ""}` });
  select.addEventListener("change", () => onChange(/** @type {HTMLSelectElement} */ (select).value));
  const el = h("div", { class: "pui-field-group wb-blk-fld wb-blk-ed-fld" }, h("label", { for: id, text: label }), select);
  /** @type {string} */
  let shown = "";
  /** @param {{ options: readonly { value: string, label: string }[], value: string, disabled?: boolean }} model */
  function set({ options, value, disabled = false }) {
    const key = JSON.stringify(options);
    if (key !== shown) {
      shown = key;
      select.replaceChildren(...options.map((o) => h("option", { value: o.value, text: o.label })));
    }
    for (const option of Array.from(select.children)) {
      const on = option.getAttribute("value") === value;
      /** @type {HTMLOptionElement} */ (option).selected = on;
      if (on) option.setAttribute("selected", ""); else option.removeAttribute("selected");
    }
    /** @type {HTMLSelectElement} */ (select).value = value;
    setDisabled(select, disabled);
  }
  return { el, select, set };
}

/**
 * A colour field (any colour): the native colour control and its hex text side by side, both named after the label.
 * @param {string} label @param {(hex: string) => void} onChange the colour as "#RRGGBB"
 */
export function colourField(label, onChange) {
  const id = fieldId("c");
  const picker = h("input", { id, type: "color", "aria-label": `${label}, colour picker` });
  const text = h("input", { type: "text", class: "pui-input wb-blk-ed-input", "aria-label": `${label}, hex value`, spellcheck: "false", autocomplete: "off" });
  picker.addEventListener("input", () => {
    const hex = hexOf(/** @type {HTMLInputElement} */ (picker).value);
    if (!hex) return;
    /** @type {HTMLInputElement} */ (text).value = hex;
    onChange(hex);
  });
  text.addEventListener("change", () => {
    const hex = hexOf(/** @type {HTMLInputElement} */ (text).value);
    if (hex) onChange(hex);
  });
  const el = h("div", { class: "pui-field-group wb-blk-fld wb-blk-ed-fld" }, h("label", { for: id, text: label }), h("div", { class: "wb-blk-ed-colour" }, picker, text));
  /** @param {{ value: string, disabled?: boolean }} model */
  function set({ value, disabled = false }) {
    const hex = hexOf(value);
    if (hex) showValue(picker, hex.toLowerCase());   // a text that is no colour leaves the picker where it was
    showValue(text, hex || value);
    setDisabled(picker, disabled);
    setDisabled(text, disabled);
  }
  return { el, picker, text, set };
}
