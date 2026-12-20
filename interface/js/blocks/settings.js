// @ts-check
// The settings popover of the top bar (UB-01): three radio groups, two switches, the storage note, the pairing line and "Forget the token".
// It stores nothing: it shows the values it is given and calls `onChange(key, value)`.

import { syncChildren } from "./children.js";
import { h } from "../dom.js";
import { icon } from "../frame/icons.js";

/**
 * @typedef {{ mode: "dark" | "light" | "system", bubbles: "all" | "important" | "none", daylight: "automatic" | "day" | "night", sound: boolean, seasons: boolean, storage: "ok" | "refused", lan: boolean, disabled: boolean }} SettingsValues
 */

let counter = 0;

/**
 * The settings block drawn inside `root` (the top bar's popover, or the phone's under its icon bar), or null when none is.
 * @param {ParentNode} root
 * @returns {HTMLElement | null}
 */
export function settingsIn(root) {
  return /** @type {HTMLElement | null} */ (root.querySelector(".wb-blk-settings"));
}

/** @param {HTMLElement} node @param {boolean} flag */
function setDisabled(node, flag) {
  /** @type {HTMLButtonElement} */ (node).disabled = flag;
  if (flag) node.setAttribute("disabled", ""); else node.removeAttribute("disabled");
}

/**
 * @param {{ onChange: (key: string, value: string | boolean) => void, pairHref: string, onForgetToken: () => void }} options
 */
export function createSettings({ onChange, pairHref, onForgetToken }) {
  counter += 1;
  const uid = `wb-blk-set-${counter}`;
  const head = h("div", { class: "wb-blk-pop-head" }, h("span", { class: "wb-blk-t-section", text: "Settings" }));
  const el = h("div", { class: "wb-blk-panel wb-blk-settings", role: "dialog", "aria-label": "Settings", hidden: true });

  /** @type {{ key: "mode" | "bubbles" | "daylight", label: string, options: { value: string, label: string, icon?: string }[] }[]} */
  const GROUPS = [
    { key: "mode", label: "Colour mode", options: [{ value: "dark", label: "Dark", icon: "moon" }, { value: "light", label: "Light", icon: "sun" }, { value: "system", label: "System", icon: "monitor" }] },
    { key: "bubbles", label: "Bubbles", options: [{ value: "all", label: "All" }, { value: "important", label: "Important" }, { value: "none", label: "None" }] },
    { key: "daylight", label: "Day and night", options: [{ value: "automatic", label: "Automatic" }, { value: "day", label: "Day" }, { value: "night", label: "Night" }] },
  ];

  const groups = GROUPS.map((group, gi) => {
    const labelId = `${uid}-l${gi}`;
    const buttons = group.options.map((o) => h("button", { type: "button", role: "radio" }, o.icon ? icon(o.icon, 16) : null, o.label));
    const radiogroup = h("div", { class: "pui-group-row wb-blk-seg", role: "radiogroup", "aria-labelledby": labelId }, ...buttons);
    /** @param {string} value */
    const show = (value) => {
      buttons.forEach((b, i) => {
        const on = group.options[i].value === value;
        b.setAttribute("class", `pui-btn wb-blk-seg-b ${on ? "pui-soft pui-theme" : "pui-outline pui-surface"}`);
        b.setAttribute("aria-checked", String(on));
        b.setAttribute("tabindex", on ? "0" : "-1");
      });
    };
    /** @param {number} index */
    const choose = (index) => {
      const n = group.options.length;
      const next = ((index % n) + n) % n;
      show(group.options[next].value);
      onChange(group.key, group.options[next].value);
      buttons[next].focus();
    };
    const current = () => buttons.findIndex((b) => b.getAttribute("aria-checked") === "true");
    buttons.forEach((b, i) => b.addEventListener("click", () => choose(i)));
    radiogroup.addEventListener("keydown", (/** @type {{ key: string, preventDefault: () => void }} */ event) => {
      const at = Math.max(0, current());
      if (event.key === "ArrowRight" || event.key === "ArrowDown") choose(at + 1);
      else if (event.key === "ArrowLeft" || event.key === "ArrowUp") choose(at - 1);
      else if (event.key === "Home") choose(0);
      else if (event.key === "End") choose(group.options.length - 1);
      else return;
      event.preventDefault();
    });
    const field = h("div", { class: "pui-field-group wb-blk-fld" }, h("span", { id: labelId, text: group.label }), radiogroup);
    return { group, field, buttons, show };
  });

  const switches = [["sound", "Sound"], ["seasons", "Seasons and holidays"]].map(([key, text], si) => {
    const id = `${uid}-s${si}`;
    const input = h("input", { id, class: "pui-switch", type: "checkbox", role: "switch", "aria-checked": "false" });
    input.addEventListener("click", () => {
      const next = input.getAttribute("aria-checked") !== "true";
      input.setAttribute("aria-checked", String(next));
      /** @type {HTMLInputElement} */ (input).checked = next;
      onChange(key, next);
    });
    return { key, input, field: h("div", { class: "pui-field-group wb-blk-fld wb-blk-sw" }, h("label", { for: id, text }), input) };
  });

  const forget = h("button", { class: "pui-btn pui-link pui-error pui-surface wb-blk-forget", type: "button" }, icon("key-round", 16), "Forget the token");
  forget.addEventListener("click", () => onForgetToken());
  /** @type {HTMLElement[]} */
  let tail = [];

  /** @param {SettingsValues} values */
  function set(values) {
    groups.forEach((g) => { g.show(values[g.group.key]); g.buttons.forEach((b) => setDisabled(b, values.disabled)); });
    switches.forEach((s) => {
      const on = Boolean(values[/** @type {"sound" | "seasons"} */ (s.key)]);
      s.input.setAttribute("aria-checked", String(on));
      /** @type {HTMLInputElement} */ (s.input).checked = on;
      if (on) s.input.setAttribute("checked", ""); else s.input.removeAttribute("checked");
      setDisabled(s.input, values.disabled);
    });
    tail = [];   // the old tail nodes that are not wanted again are removed by syncChildren below; the Forget button, a kept node, is never taken out
    if (values.storage === "refused") {
      tail.push(h("div", { class: "wb-blk-note pui-soft pui-warn", role: "alert" }, icon("triangle-alert", 16), h("span", { class: "wb-blk-note-text", text: "The choices hold for the page load only." })));
    }
    tail.push(values.lan
      ? h("p", { class: "wb-blk-t-small wb-blk-t-muted", text: "Pairing a phone is asked on the computer." })
      : h("a", { class: "pui-btn pui-link pui-surface wb-blk-link-row", href: pairHref }, icon("smartphone", 16), h("span", { text: "Pair a phone" })));
    tail.push(forget);
    // only what changed moves: a switch or a button that holds the focus is never detached
    syncChildren(el, [head, ...groups.map((g) => g.field), ...switches.map((s) => s.field), ...tail]);
  }

  function focusFirst() {
    const chosen = groups[0].buttons.find((b) => b.getAttribute("aria-checked") === "true") || groups[0].buttons[0];
    chosen.focus({ preventScroll: true });
  }

  return { el, set, focusFirst };
}
