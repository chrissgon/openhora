// @ts-check
// The one "Dates" field of a filter over a span (UB-10): a button as high as the other filters, showing the range with a calendar icon, that opens a raised
// popover with the presets, one month (Previous month, Next month), and Clear and Apply. The start day, then the end day; the range reads as one band.
// Arrow keys move between days, Enter picks (the day is a button), Escape closes with the focus back on the field; no date is typed. A refused range shows
// its message under the field. It draws and calls `onApply`; it reads no clock (today is given) and stores nothing.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { syncChildren } from "./children.js";
import * as model from "./date-range-model.js";

/** @typedef {import("./date-range-model.js").Range} Range */
/** @typedef {import("./date-range-model.js").PresetKey} PresetKey */

/**
 * @param {{ id: string, today: string, onApply: (range: Range) => void, label?: string, phone?: boolean, outsideClose?: boolean }} opts
 *   `today` as ISO text; `phone`: the popover is as wide as the panel, under the field; `outsideClose: false` for a still picture
 */
export function createDateRange({ id, today, onApply, label = "Dates", phone = false, outsideClose = true }) {
  /** @type {Range} */
  let applied = { from: null, to: null };
  /** @type {Range} */
  let draft = { from: null, to: null };
  /** @type {Range | null} */
  let preview = null;
  /** @type {PresetKey | null} */
  let hovered = null;
  let month = model.monthOf(today);
  let focusDay = today;
  let opened = false;

  const errorId = `${id}-d`;
  const text = h("span", { class: "wb-blk-cut wb-blk-cut-l" });
  const field = h("button", { type: "button", id, "data-key": `range ${id}`, class: "pui-input wb-blk-daterange wb-blk-edge", "aria-haspopup": "dialog", "aria-expanded": "false" }, text, icon("calendar", 16));
  const message = h("small", { id: errorId, class: "is-error", hidden: true });
  const cal = h("div", { class: phone ? "wb-blk-cal is-phone" : "wb-blk-cal", role: "dialog", "aria-label": "Choose the dates", hidden: true });
  const el = h("div", { class: "pui-field-group wb-blk wb-blk-fld wb-blk-fld-range wb-blk-dates" }, h("label", { for: id, text: label }), field, message, cal);

  /** @type {Map<string, HTMLElement>} */
  let dayButtons = new Map();

  field.addEventListener("click", () => { if (opened) close(true); else open(); });
  cal.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key !== "Escape") return;
    event.stopPropagation();
    close(true);
  });
  // the path is fixed when the click is sent: a picked day's redraw takes its button out of the page before the click reaches here, and it was still inside.
  // `destroy` takes this listener off the document, for a screen that drops the field
  const listening = new AbortController();
  if (outsideClose) document.addEventListener("click", (event) => {
    const path = typeof event.composedPath === "function" ? event.composedPath() : [];
    if (opened && !path.includes(el) && !el.contains(/** @type {Node | null} */ (event.target))) close(false);
  }, { signal: listening.signal });

  /** The range drawn: a hovered preset's, else the draft. */
  const shown = () => preview || draft;

  function drawField() {
    const value = model.fieldText(opened ? draft : applied);
    text.textContent = value;
    field.setAttribute("aria-expanded", String(opened));
  }

  // the presets, the month's head and the foot are made once, so a redraw never takes the focus from one of them; the grid is redrawn
  const presets = model.PRESETS.map(({ key, label: word }) => {
    const button = h("button", { type: "button", class: "pui-btn pui-outline pui-surface wb-blk-toggle", "data-preset": key, "data-key": `preset ${key}`, text: word });
    button.addEventListener("mouseenter", () => { preview = model.presetRange(key, today); drawCal(); });
    button.addEventListener("mouseleave", () => { preview = null; drawCal(); });
    button.addEventListener("click", () => {
      const range = model.presetRange(key, today);
      draft = range;
      preview = null;
      month = model.monthOf(range.to);
      focusDay = range.to;
      draw();
    });
    return button;
  });
  const presetRow = h("div", { class: "wb-blk-cal-presets", role: "group", "aria-label": "Presets" }, ...presets);
  const prev = h("button", { type: "button", class: "pui-btn pui-link pui-surface wb-blk-pg", "aria-label": "Previous month", "data-key": "previous month" }, icon("chevron-left", 12));
  const next = h("button", { type: "button", class: "pui-btn pui-link pui-surface wb-blk-pg", "aria-label": "Next month", "data-key": "next month" }, icon("chevron-right", 12));
  prev.addEventListener("click", () => { month = model.shiftMonth(month, -1); focusDay = model.isoOf(month.y, month.m, 1); drawCal(); });
  next.addEventListener("click", () => { month = model.shiftMonth(month, 1); focusDay = model.isoOf(month.y, month.m, 1); drawCal(); });
  const title = h("h4", { class: "wb-blk-t-section" });
  const head = h("div", { class: "wb-blk-cal-head" }, prev, title, next);
  const hint = h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-cal-hint", role: "status", text: "Pick the end day." });
  const clear = h("button", { type: "button", class: "pui-btn pui-outline pui-surface", "data-key": "clear", text: "Clear" });
  const apply = h("button", { type: "button", class: "pui-btn pui-solid pui-theme", "data-key": "apply", text: "Apply" });
  clear.addEventListener("click", () => { draft = { from: null, to: null }; draw(); });
  apply.addEventListener("click", () => {
    applied = draft.from ? { from: draft.from, to: draft.to || draft.from } : { from: null, to: null };
    close(true);
    onApply({ ...applied });
  });
  const foot = h("div", { class: "wb-blk-cal-foot" }, clear, apply);

  /** @param {string} day */
  function dayCell(day) {
    const look = model.dayLook(day, shown());
    const isToday = day === today;
    const button = h("button", {
      type: "button", class: `pui-btn ${look.solid ? "pui-solid pui-theme" : "pui-link pui-surface"} wb-blk-day${isToday ? " is-today" : ""}`,
      "aria-label": `${model.longDay(day)}${look.suffix}`, "data-key": `day ${day}`, "aria-current": isToday ? "date" : undefined, tabindex: day === focusDay ? "0" : "-1",
      text: String(Number(day.slice(8))),
    });
    button.addEventListener("click", () => {
      draft = model.pick(draft, day);
      focusDay = day;
      draw();
      focusTheDay();
    });
    dayButtons.set(day, button);
    return h("span", { role: "gridcell", "aria-selected": String(look.selected), class: ["wb-blk-dc", ...look.cls].join(" ") }, button);
  }

  function drawCal() {
    const had = cal.contains(/** @type {Node | null} */ (document.activeElement));
    const name = model.monthTitle(month.y, month.m);
    title.textContent = name;
    presets.forEach((b) => b.classList.toggle("is-hover", b.getAttribute("data-preset") === hovered));
    const { lead, days } = model.monthCells(month.y, month.m);
    if (!days.includes(focusDay)) focusDay = days[0];
    dayButtons = new Map();
    // a row for the weekdays' heads, then one row a week (the rows add no box: the cells stay in the grid's seven columns)
    const cells = [...Array.from({ length: lead }, () => h("span", { role: "gridcell" })), ...days.map(dayCell)];
    const weeks = [];
    for (let i = 0; i < cells.length; i += 7) weeks.push(h("div", { class: "wb-blk-cal-row", role: "row" }, ...cells.slice(i, i + 7)));
    const grid = h("div", { class: "wb-blk-cal-grid", role: "grid", "aria-label": name },
      h("div", { class: "wb-blk-cal-row", role: "row" }, ...model.WEEKDAYS.map((d) => h("span", { class: "wb-blk-cal-dow", role: "columnheader", text: d }))),
      ...weeks);
    grid.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
      const to = model.moveDay(focusDay, event.key);
      if (!to) return;
      event.preventDefault();
      focusDay = to;
      month = model.monthOf(to);
      drawCal();
      focusTheDay();
    });
    const asking = !preview && draft.from && !draft.to;
    syncChildren(cal, [presetRow, head, grid, ...(asking ? [hint] : []), foot]);
    if (had && !cal.contains(/** @type {Node | null} */ (document.activeElement))) focusTheDay();
  }

  function focusTheDay() {
    const button = dayButtons.get(focusDay);
    if (button) button.focus({ preventScroll: true });
  }

  function draw() {
    drawField();
    cal.hidden = !opened;
    if (opened) drawCal();
  }

  /**
   * Opens the popover on the applied range (or on `draft`, for a still picture), its month the range's end month (or `month`); `preview` draws a preset
   * as hovered. The focus goes to a day unless `focus` is false.
   * @param {{ draft?: Range, month?: { y: number, m: number }, preview?: PresetKey | null, focus?: boolean }} [opts]
   */
  function open({ draft: given, month: at, preview: hover = null, focus = true } = {}) {
    opened = true;
    draft = given ? { ...given } : { ...applied };
    hovered = hover;
    preview = hover ? model.presetRange(hover, today) : null;
    focusDay = draft.to || draft.from || today;
    month = at || model.monthOf(focusDay);
    draw();
    if (focus) focusTheDay();
  }

  /** @param {boolean} giveFocus */
  function close(giveFocus) {
    opened = false;
    preview = null;
    hovered = null;
    draw();
    if (giveFocus) field.focus();
  }

  /**
   * The applied range, and the field's states: `disabled`; `error`, the message of a refused range, under the field.
   * @param {{ from: string | null, to: string | null, disabled?: boolean, error?: string | null }} state
   */
  function set({ from, to, disabled = false, error = null }) {
    applied = { from, to };
    if (disabled) field.setAttribute("disabled", ""); else field.removeAttribute("disabled");
    if (error) {
      field.setAttribute("aria-invalid", "true");
      field.setAttribute("aria-describedby", errorId);
      message.textContent = error;
      message.hidden = false;
    } else {
      field.removeAttribute("aria-invalid");
      field.removeAttribute("aria-describedby");
      message.textContent = "";
      message.hidden = true;
    }
    if (disabled && opened) close(false);
    draw();
  }

  return { el, field, set, open, close: () => close(true), isOpen: () => opened, destroy: () => listening.abort() };
}
