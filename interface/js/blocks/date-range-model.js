// @ts-check
// The date-range field's pure part (UB-10): days as ISO text ("2026-11-27"), the month's grid (weeks start on Monday), the words of the field and of a day,
// the presets, and the look of each day cell of a range: one band for each week row, rounded where it starts or stops (a Monday, a Sunday, a month's first
// or last day), the start and the end solid on it, a single day solid with no band. No document, no clock: "today" is given.

export const MONTHS = Object.freeze(["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]);
export const WEEKDAYS = Object.freeze(["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]);
export const PRESETS = Object.freeze([
  Object.freeze({ key: "today", label: "Today" }),
  Object.freeze({ key: "last7", label: "Last 7 days" }),
  Object.freeze({ key: "last30", label: "Last 30 days" }),
  Object.freeze({ key: "month", label: "This month" }),
]);

/** @typedef {"today" | "last7" | "last30" | "month"} PresetKey */
/** @typedef {{ from: string | null, to: string | null }} Range */

/** @param {string} iso */
function parts(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return { y, m, d };
}

/** @param {number} y @param {number} m 1 to 12 @param {number} d */
export function isoOf(y, m, d) {
  const at = new Date(Date.UTC(y, m - 1, d));
  return at.toISOString().slice(0, 10);
}

/** The day `n` days after `iso` (before it when `n` is negative). @param {string} iso @param {number} n */
export function addDays(iso, n) {
  const { y, m, d } = parts(iso);
  return isoOf(y, m, d + n);
}

/** The number of days of a month. @param {number} y @param {number} m 1 to 12 */
export function daysIn(y, m) {
  return new Date(Date.UTC(y, m, 0)).getUTCDate();
}

/** The weekday of a day, Monday 0 to Sunday 6. @param {string} iso */
export function weekday(iso) {
  const { y, m, d } = parts(iso);
  return (new Date(Date.UTC(y, m - 1, d)).getUTCDay() + 6) % 7;
}

/** "27 Nov 2026". @param {string} iso */
export function shortDay(iso) {
  const { y, m, d } = parts(iso);
  return `${d} ${MONTHS[m - 1].slice(0, 3)} ${y}`;
}

/** "27 November 2026". @param {string} iso */
export function longDay(iso) {
  const { y, m, d } = parts(iso);
  return `${d} ${MONTHS[m - 1]} ${y}`;
}

/** "November 2026". @param {number} y @param {number} m 1 to 12 */
export function monthTitle(y, m) {
  return `${MONTHS[m - 1]} ${y}`;
}

/** The month a day falls in. @param {string} iso */
export function monthOf(iso) {
  const { y, m } = parts(iso);
  return { y, m };
}

/** The month before or after. @param {{ y: number, m: number }} month @param {number} step */
export function shiftMonth({ y, m }, step) {
  const at = new Date(Date.UTC(y, m - 1 + step, 1));
  return { y: at.getUTCFullYear(), m: at.getUTCMonth() + 1 };
}

/**
 * What the field shows: "27 Nov 2026 – 29 Nov 2026"; with only the start picked, "27 Nov 2026 – "; nothing picked, "".
 * @param {Range} range
 */
export function fieldText({ from, to }) {
  if (!from) return "";
  return `${shortDay(from)} – ${to ? shortDay(to) : ""}`;
}

/**
 * The days of a month's grid: the empty cells before day 1 (Monday first), then every day.
 * @param {number} y
 * @param {number} m 1 to 12
 */
export function monthCells(y, m) {
  const first = isoOf(y, m, 1);
  return { lead: weekday(first), days: Array.from({ length: daysIn(y, m) }, (_, i) => isoOf(y, m, i + 1)) };
}

/**
 * The range a preset stands for, ending today: today alone, the last 7 days, the last 30 days, or this month up to today.
 * @param {PresetKey} key
 * @param {string} today
 * @returns {{ from: string, to: string }}
 */
export function presetRange(key, today) {
  if (key === "today") return { from: today, to: today };
  if (key === "last7") return { from: addDays(today, -6), to: today };
  if (key === "last30") return { from: addDays(today, -29), to: today };
  const { y, m } = parts(today);
  return { from: isoOf(y, m, 1), to: today };
}

/**
 * The range after a day is picked: the first pick is the start (the end is then asked for); the next pick on or after the start is the end; a pick
 * before the start starts again from that day (an end before the start is not possible); a pick on a whole range starts a new one.
 * @param {Range} range
 * @param {string} day
 * @returns {Range}
 */
export function pick({ from, to }, day) {
  if (!from || to) return { from: day, to: null };
  if (day < from) return { from: day, to: null };
  return { from, to: day };
}

/**
 * The look of one day cell of a range: whether it is in it (`selected`), its classes (`is-band`, `is-from`, `is-to`, `is-rl`, `is-rr`), whether its
 * button is the solid theme one, and the words its name ends with (", start", ", end").
 * @param {string} day
 * @param {Range} range
 * @returns {{ selected: boolean, cls: string[], solid: boolean, suffix: string }}
 */
export function dayLook(day, { from, to }) {
  const none = { selected: false, cls: [], solid: false, suffix: "" };
  if (!from) return none;
  if (!to) return day === from ? { selected: true, cls: [], solid: true, suffix: ", start" } : none;
  if (from === to) return day === from ? { selected: true, cls: [], solid: true, suffix: "" } : none;
  if (day < from || day > to) return none;
  const { y, m, d } = parts(day);
  const rowStart = weekday(day) === 0 || d === 1;
  const rowEnd = weekday(day) === 6 || d === daysIn(y, m);
  // the band runs behind the start to its right and behind the end to its left, unless the row or the month stops there
  if (day === from) return { selected: true, cls: rowEnd ? [] : ["is-from"], solid: true, suffix: ", start" };
  if (day === to) return { selected: true, cls: rowStart ? [] : ["is-to"], solid: true, suffix: ", end" };
  return { selected: true, cls: ["is-band", ...(rowStart ? ["is-rl"] : []), ...(rowEnd ? ["is-rr"] : [])], solid: false, suffix: "" };
}

/** @type {Readonly<Record<string, number>>} */
const STEPS = Object.freeze({ ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 });

/**
 * The day an arrow key moves the focus to: a day either side, or a week up or down; null for another key.
 * @param {string} day
 * @param {string} key
 */
export function moveDay(day, key) {
  const step = STEPS[key];
  return typeof step === "number" ? addDays(day, step) : null;
}
