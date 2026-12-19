// @ts-check
// Which dress the world wears on a date (world-layout REQ-48, REQ-49, REQ-61, REQ-62; the UB-26 to UB-29 boards): the holidays of the project
// language's region, the season of the hemisphere of the runtime's time zone, never both at once (a holiday wins while it lasts), and none when the
// person set seasons and holidays to none. Pure: the date, the language and the hemisphere come from the caller (the hemisphere is read from the
// runtime's time zone elsewhere; a zone with no hemisphere gives null, and then no season is drawn).

/**
 * @typedef {'christmas' | 'halloween' | 'carnival' | 'festa-junina'} Holiday
 * @typedef {'spring' | 'summer' | 'autumn' | 'winter'} Season
 * @typedef {{y: number, m: number, d: number}} LocalDate A local date: the year, the month from 1 and the day of the month.
 */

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
 * The holiday a project's language dresses the world for on a date, or null: for pt-BR, Christmas from 1 to 26 December, Carnival from the Saturday
 * before Carnival Tuesday (47 days before Easter) to Ash Wednesday, Festa Junina from 1 to 30 June; for en, Christmas from 1 to 26 December and
 * Halloween from 1 to 31 October; for other tags, none. A tag counts by its primary subtag, in any case (pt-br and pt are pt-BR, en-US is en).
 * @param {LocalDate} date
 * @param {string} lang
 * @returns {Holiday | null}
 */
export function holidayOn(date, lang) {
  // a language tag is matched by its primary subtag, in any case: pt-BR, pt-br and pt are Portuguese; en, en-US and en-GB are English
  const primary = String(lang).split("-")[0].toLowerCase();
  if (primary !== "pt" && primary !== "en") return null;
  if (date.m === 12 && date.d <= 26) return "christmas";
  if (primary === "en") return date.m === 10 ? "halloween" : null;
  if (date.m === 6) return "festa-junina";
  const tuesday = dayNumber(easter(date.y)) - 47;
  const today = dayNumber(date);
  return today >= tuesday - 3 && today <= tuesday + 1 ? "carnival" : null;
}

/**
 * The season of a hemisphere on a date, starting on 1 March, 1 June, 1 September and 1 December; null with no hemisphere.
 * @param {LocalDate} date
 * @param {'north' | 'south' | null} hemisphere
 * @returns {Season | null}
 */
export function seasonOn(date, hemisphere) {
  if (hemisphere !== "north" && hemisphere !== "south") return null;
  /** @type {Season[]} */
  const north = ["winter", "spring", "summer", "autumn"];
  const quarter = Math.floor((date.m % 12) / 3);
  return north[hemisphere === "north" ? quarter : (quarter + 2) % 4];
}

/**
 * The dress of the world: the holiday while one lasts, else the season, else none; none whenever the setting is "none".
 * @param {LocalDate} date
 * @param {{lang: string, hemisphere: 'north' | 'south' | null, setting?: 'automatic' | 'none'}} opts
 * @returns {Holiday | Season | null}
 */
export function dressOn(date, { lang, hemisphere, setting = "automatic" }) {
  if (setting === "none") return null;
  return holidayOn(date, lang) ?? seasonOn(date, hemisphere);
}
