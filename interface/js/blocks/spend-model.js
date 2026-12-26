// @ts-check
// The spend figures of the top bar (UB-01): pure, no document. A credential in, its meter and the button's tint, icon and name out.

import { dollars } from "../format.js";

/**
 * @typedef {{ name: string, unit: "usd" | "runs", usdRecorded: number, usdReserved: number, runs: number, limit: number | null }} Credential
 * @typedef {{ usdRecorded?: number, runs?: number, read: boolean, unpriced?: boolean, every?: boolean, left?: boolean }} Day what the service holds of today without a credential
 * @typedef {{ name: string, tone: "ok" | "warn" | "error" | "unknown", pct: number | null, recordedPct: number | null, reservedPct: number | null, value: string, sub: string, subError: string, label: string }} Meter
 */

/** A sum above nothing that two decimals would write as "$0.00". @param {number} usd */
const underACent = (usd) => usd > 0 && dollars(usd) === dollars(0);

/** A sum of money as the page says it: never "$0.00" for a sum above nothing. @param {number} usd */
const money = (usd) => (underACent(usd) ? "less than $0.01" : dollars(usd));

/** What is reserved: "up to" a sum, but under a cent "up to less than" would say nothing more. @param {number} usd */
const reserved = (usd) => (underACent(usd) ? `${money(usd)} reserved` : `up to ${money(usd)} reserved`);

/** @param {Credential} c @returns {number} */
function usedOf(c) {
  return c.unit === "usd" ? c.usdRecorded + c.usdReserved : c.runs;
}

/** The share of the limit used: null when the limit is unknown, 1 when it is 0. @param {Credential} c @returns {number | null} */
function shareOf(c) {
  if (c.limit === null) return null;
  if (c.limit === 0) return 1;
  return usedOf(c) / c.limit;
}

/**
 * One credential's meter.
 * @param {Credential} c
 * @returns {Meter}
 */
export function meterOf(c) {
  const used = usedOf(c);
  const share = shareOf(c);
  const limit = c.limit;
  const pct = share === null ? null : Math.round(share * 100);
  /** @type {Meter["tone"]} */
  let tone = "ok";
  if (share === null) tone = "unknown";
  else if (limit === 0 || share >= 1) tone = "error";
  else if (share >= 0.8) tone = "warn";
  /** @type {number | null} */
  let recordedPct = null;
  if (limit === 0) recordedPct = 100;
  else if (limit !== null) recordedPct = c.unit === "usd" ? Math.round(Math.min(1, c.usdRecorded / limit) * 100) : Math.min(100, /** @type {number} */ (pct));
  const reservedPct = c.unit === "usd" && c.usdReserved > 0 && pct !== null ? Math.min(100, pct) : null;
  let value = "unknown";
  if (limit !== null) value = c.unit === "usd" ? `${money(used)} of ${dollars(limit)}` : `${c.runs} of ${limit} runs`;
  const subError = limit === 0 ? "cap 0: nothing starts on this billing" : "";
  let sub = "";
  if (c.unit === "usd" && limit !== null && !subError) sub = `${money(c.usdRecorded)} recorded` + (c.usdReserved > 0 ? ` · ${reserved(c.usdReserved)}` : "");
  let label = `${c.name}, ${value} today, ${pct}%`;
  if (share === null) label = `${c.name}, unknown`;
  else if (limit === 0) label = `${c.name}, ${value} today, cap 0`;
  else if (share >= 1) label = `${c.name}, ${value} today, limit reached`;
  else if (c.unit === "usd" && c.usdReserved > 0) label = `${c.name}, ${value} today, ${pct}%: ${money(c.usdRecorded)} recorded, ${reserved(c.usdReserved)}`;
  return { name: c.name, tone, pct, recordedPct, reservedPct, value, sub, subError, label };
}

const ICON_BY_TONE = { ok: "circle-dollar-sign", warn: "triangle-alert", error: "circle-alert", unknown: "circle-help" };

/**
 * What the button says without a credential, from the day's figures: never a sum of money the service did not record.
 * @param {Day | null | undefined} day
 * @returns {{ total: string, words: string, label: string, line: string }}
 */
function dayOf(day) {
  if (!day || !day.read) return { total: "not known", words: "Spend not known", label: "Spend not known", line: "What was spent today is not known yet." };
  const usd = day.usdRecorded || 0;
  const runs = day.runs || 0;
  const cheap = underACent(usd);
  // with some work not costed, "at least" under a cent would say nothing: the runs are said instead
  if (usd > 0 && !(cheap && day.unpriced && runs > 0)) {
    const total = day.unpriced && !cheap ? `at least ${dollars(usd)}` : money(usd);
    const where = !day.every ? "In this project." : day.left ? "In the projects whose settings are accepted." : "In every project.";
    const line = day.unpriced ? "Some of today's work has no cost recorded, so the real figure can be higher." : where;
    return { total, words: `${total} today`, label: `Spend today ${total}`, line };
  }
  if (runs > 0) {
    const total = `${runs} ${runs === 1 ? "run" : "runs"}`;
    const line = usd > 0 ? "Some of today's work has no cost recorded." : "Work ran today and no cost was recorded for it.";
    return { total, words: `${total} today`, label: `${total} today`, line };
  }
  const line = day.left ? "Nothing ran today in the projects whose settings are accepted." : "Nothing ran today.";
  return { total: dollars(0), words: `${dollars(0)} today`, label: `Spend today ${dollars(0)}`, line };
}

/**
 * The spend button: the total, the tint of the most critical credential, its icon and its accessible name. With no credential it says the day's figures
 * (`day`), with no tint and no bar, and `line` explains them.
 * @param {Credential[]} credentials @param {Day | null} [day]
 * @returns {{ total: string, words: string, tone: Meter["tone"], icon: string, label: string, line: string, worst: Meter | null }}
 */
export function spendOf(credentials, day = null) {
  if (!credentials.length) return { ...dayOf(day), tone: "unknown", icon: ICON_BY_TONE.unknown, worst: null };
  const total = money(credentials.reduce((sum, c) => sum + c.usdRecorded + c.usdReserved, 0));
  let worst = meterOf(credentials[0]);
  let best = -1;
  for (const c of credentials) {
    const share = shareOf(c);
    if (share !== null && share > best) { best = share; worst = meterOf(c); }
  }
  const label = typeof worst.pct === "number" ? `Spend today ${total}; ${worst.name} at ${worst.pct}%` : `Spend today ${total}; ${worst.name}, limit unknown`;
  return { total, words: `${total} today`, tone: worst.tone, icon: ICON_BY_TONE[worst.tone], label, line: "", worst };
}

/**
 * The live figures of the popover; null when there are none.
 * @param {{ usdPerMin: number, tokPerMin: number } | null} live
 * @param {number} notLive the running runs not counted live
 * @returns {{ rate: string, tokens: string, label: string, notLive: string } | null}
 */
export function liveOf(live, notLive) {
  if (!live) return null;
  const { usdPerMin, tokPerMin } = live;
  const big = tokPerMin >= 1000;
  return {
    rate: `${dollars(usdPerMin)}/min`,
    tokens: big ? `${Math.round(tokPerMin / 1000)}k tok/min` : `${tokPerMin} tok/min`,
    label: `Live: ${usdPerMin.toFixed(2)} dollars per minute, ${big ? `${Math.round(tokPerMin / 1000)} thousand` : tokPerMin} tokens per minute`,
    notLive: notLive === 0 ? "" : notLive === 1 ? "1 running run not counted live" : `${notLive} running runs not counted live`,
  };
}
