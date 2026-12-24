// @ts-check
// The calendar of the world's dress: one row per festivity or season, with its rule and its art. Adding a festivity is adding its art module in this
// folder and, here, one import line and one row: nothing else in the interface changes (a test proves it). Pure: the date, the language and the
// hemisphere come from the caller.

import { DRESSES } from "../art/decor/dresses.js";
// festivity modules: one import line each, above this line

/**
 * @typedef {import("../art/decor/scenes.js").DressArt} DressArt
 * @typedef {{ y: number, m: number, d: number }} LocalDate
 * @typedef {{ from: [number, number], to: [number, number] }} FixedRule      month and day, both ends included; `from` after `to` wraps the year end
 * @typedef {{ easter: [number, number] }} EasterRule                         days from Easter Sunday, both ends included (Carnival: -50 to -46)
 * @typedef {{ season: 'spring' | 'summer' | 'autumn' | 'winter' }} SeasonRule
 * @typedef {{ id: string, name: string, kind: 'festivity', langs: string[], region: string, rule: FixedRule | EasterRule, art: DressArt }
 *   | { id: string, name: string, kind: 'season', rule: SeasonRule, art: DressArt }} Row
 *   `region`: an ISO 3166-1 alpha-2 code, upper case, of the region whose calendar holds the festivity
 */

/** The region whose festivities apply when the language is not known (the city, a project before its configuration is read). */
export const DEFAULT_REGION = "BR";

/** @type {readonly Row[]} */
export const ROWS = Object.freeze([
  { id: "christmas", name: "Christmas", kind: "festivity", langs: ["pt", "en"], region: "BR", rule: { from: [12, 1], to: [12, 26] }, art: DRESSES.christmas },
  { id: "carnival", name: "Carnival", kind: "festivity", langs: ["pt"], region: "BR", rule: { easter: [-50, -46] }, art: DRESSES.carnival },
  { id: "june", name: "Festa Junina", kind: "festivity", langs: ["pt"], region: "BR", rule: { from: [6, 1], to: [6, 30] }, art: DRESSES.june },
  { id: "halloween", name: "Halloween", kind: "festivity", langs: ["en"], region: "US", rule: { from: [10, 1], to: [10, 31] }, art: DRESSES.halloween },
  // rows: one per festivity, above this line
  { id: "spring", name: "Spring", kind: "season", rule: { season: "spring" }, art: DRESSES.spring },
  { id: "summer", name: "Summer", kind: "season", rule: { season: "summer" }, art: DRESSES.summer },
  { id: "autumn", name: "Autumn", kind: "season", rule: { season: "autumn" }, art: DRESSES.autumn },
  { id: "winter", name: "Winter", kind: "season", rule: { season: "winter" }, art: DRESSES.winter },
]);

/**
 * Easter Sunday of a year (the Gregorian computus).
 * @param {number} year
 * @returns {LocalDate}
 */
export function easter(year) {
  const a = year % 19;
  const b = Math.floor(year / 100);
  const c = year % 100;
  const d = Math.floor(b / 4);
  const e = b % 4;
  const f = Math.floor((b + 8) / 25);
  const g = Math.floor((b - f + 1) / 3);
  const hh = (19 * a + b - d - g + 15) % 30;
  const i = Math.floor(c / 4);
  const k = c % 4;
  const l = (32 + 2 * e + 2 * i - hh - k) % 7;
  const m = Math.floor((a + 11 * hh + 22 * l) / 451);
  const month = Math.floor((hh + l - 7 * m + 114) / 31);
  const day = ((hh + l - 7 * m + 114) % 31) + 1;
  return { y: year, m: month, d: day };
}

/** @param {LocalDate} date */
const dayNumber = (date) => Math.floor(Date.UTC(date.y, date.m - 1, date.d) / 86400000);

/**
 * The season of a hemisphere on a date, starting on 1 March, 1 June, 1 September and 1 December; null with no hemisphere.
 * @param {LocalDate} date
 * @param {'north' | 'south' | null} hemisphere
 * @returns {'spring' | 'summer' | 'autumn' | 'winter' | null}
 */
export function seasonOn(date, hemisphere) {
  if (hemisphere !== "north" && hemisphere !== "south") return null;
  /** @type {Array<'spring' | 'summer' | 'autumn' | 'winter'>} */
  const north = ["winter", "spring", "summer", "autumn"];
  const quarter = Math.floor((date.m % 12) / 3);
  return north[hemisphere === "north" ? quarter : (quarter + 2) % 4];
}

/**
 * Whether a festivity's rule holds a date. A fixed rule with `from` after `to` (a festivity across the new year) holds a date on or after `from` or on or
 * before `to`; an Easter rule counts days from Easter Sunday.
 * @param {FixedRule | EasterRule} rule
 * @param {LocalDate} date
 * @returns {boolean}
 */
export function ruleHolds(rule, date) {
  if ("easter" in rule) {
    const offset = dayNumber(date) - dayNumber(easter(date.y));
    return offset >= rule.easter[0] && offset <= rule.easter[1];
  }
  const at = date.m * 100 + date.d;
  const from = rule.from[0] * 100 + rule.from[1];
  const to = rule.to[0] * 100 + rule.to[1];
  return from <= to ? at >= from && at <= to : at >= from || at <= to;
}

/**
 * The dress of a date: the first festivity row (in ROWS' order) that applies and whose rule holds the date; else the season row of the hemisphere's
 * season; else null. A festivity applies when `lang` is a string (the language is known; "" is known and matches no row) and the row's `langs` holds its
 * primary subtag (the part before the first "-", any case); or when `lang` is null (not known) and the row's `region` equals `region`.
 * @param {LocalDate} date
 * @param {{ lang: string | null, hemisphere: 'north' | 'south' | null, region?: string }} opts  region defaults to DEFAULT_REGION
 * @returns {Row | null}
 */
export function rowOn(date, { lang, hemisphere, region = DEFAULT_REGION }) {
  const primary = lang === null ? null : String(lang).split("-")[0].toLowerCase();
  for (const row of ROWS) {
    if (row.kind !== "festivity") continue;
    const applies = primary === null ? row.region === region : row.langs.includes(primary);
    if (applies && ruleHolds(row.rule, date)) return row;
  }
  const season = seasonOn(date, hemisphere);
  return season ? ROWS.find((row) => row.kind === "season" && row.rule.season === season) || null : null;
}

/**
 * The row of an id, or null.
 * @param {string | null | undefined} id
 * @returns {Row | null}
 */
export function rowOf(id) {
  return ROWS.find((row) => row.id === id) || null;
}
