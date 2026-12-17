// @ts-check
// The spend figures of the top bar (UB-01): pure, no document. A credential in, its meter and the button's tint, icon and name out.

import { dollars } from "../format.js";

/**
 * @typedef {{ name: string, unit: "usd" | "runs", usdRecorded: number, usdReserved: number, runs: number, limit: number | null }} Credential
 * @typedef {{ name: string, tone: "ok" | "warn" | "error" | "unknown", pct: number | null, recordedPct: number | null, reservedPct: number | null, value: string, sub: string, subError: string, label: string }} Meter
 */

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
  if (limit !== null) value = c.unit === "usd" ? `${dollars(used)} of ${dollars(limit)}` : `${c.runs} of ${limit} runs`;
  const subError = limit === 0 ? "cap 0: nothing starts on this billing" : "";
  let sub = "";
  if (c.unit === "usd" && limit !== null && !subError) sub = `${dollars(c.usdRecorded)} recorded` + (c.usdReserved > 0 ? ` · up to ${dollars(c.usdReserved)} reserved` : "");
  let label = `${c.name}, ${value} today, ${pct}%`;
  if (share === null) label = `${c.name}, unknown`;
  else if (limit === 0) label = `${c.name}, ${value} today, cap 0`;
  else if (share >= 1) label = `${c.name}, ${value} today, limit reached`;
  else if (c.unit === "usd" && c.usdReserved > 0) label = `${c.name}, ${value} today, ${pct}%: ${dollars(c.usdRecorded)} recorded, up to ${dollars(c.usdReserved)} reserved`;
  return { name: c.name, tone, pct, recordedPct, reservedPct, value, sub, subError, label };
}

const ICON_BY_TONE = { ok: "circle-dollar-sign", warn: "triangle-alert", error: "circle-alert", unknown: "circle-help" };

/**
 * The spend button: the total, the tint of the most critical credential, its icon and its accessible name.
 * @param {Credential[]} credentials
 * @returns {{ total: string, tone: Meter["tone"], icon: string, label: string, worst: Meter | null }}
 */
export function spendOf(credentials) {
  const total = dollars(credentials.reduce((sum, c) => sum + c.usdRecorded + c.usdReserved, 0));
  /** @type {Meter | null} */
  let worst = credentials.length ? meterOf(credentials[0]) : null;
  let best = -1;
  for (const c of credentials) {
    const share = shareOf(c);
    if (share !== null && share > best) { best = share; worst = meterOf(c); }
  }
  const tone = worst ? worst.tone : "unknown";
  let label = `Spend today ${total}`;
  if (worst) label = typeof worst.pct === "number" ? `Spend today ${total}; ${worst.name} at ${worst.pct}%` : `Spend today ${total}; ${worst.name}, limit unknown`;
  return { total, tone, icon: ICON_BY_TONE[tone], label, worst };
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
