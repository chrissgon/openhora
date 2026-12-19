// @ts-check
// The phone's spend-today button (UB-19): the computer's button widened to the row under the icon bar, in the soft colour of the most critical credential, with
// the day's total, that credential's name and share at the right, the chevron, and its meter bar across the button. The share is always written, so the
// colour never carries it alone. A tap shows every meter in the sheet at half (`createPhoneMeters`), whose rows open the control room's Costs tab.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { meterOf, spendOf } from "./spend-model.js";

const TONE_CLASS = { ok: "pui-success", warn: "pui-warn", error: "pui-error", unknown: "pui-muted" };

/** @param {string} tone @param {number} pct @returns {HTMLElement} */
function fill(tone, pct) {
  const node = /** @type {HTMLElement} */ (h("span", { class: `wb-blk-fill wb-blk-tone-${tone}` }));
  node.style.setProperty("--wb-share", `${pct}%`);
  return node;
}

/** The fills of a meter's track: the reserved segment first, then the tone fill. @param {import("./spend-model.js").Meter} meter @returns {HTMLElement[]} */
function fills(meter) {
  if (meter.recordedPct === null) return [];
  /** @type {HTMLElement[]} */
  const out = [];
  if (typeof meter.reservedPct === "number") out.push(fill("reserved", meter.reservedPct));
  out.push(fill(meter.tone, meter.recordedPct));
  return out;
}

/**
 * @param {{ onOpen: () => void }} handlers
 */
export function createPhoneSpend({ onOpen }) {
  const button = h("button", { type: "button" });
  const el = h("div", { class: "wb-blk-pspend" }, button);
  button.addEventListener("click", () => onOpen());

  /** @param {import("./spend-model.js").Credential[]} credentials */
  function set(credentials) {
    const spend = spendOf(credentials);
    const worst = spend.worst;
    button.setAttribute("class", `pui-btn pui-soft ${TONE_CLASS[spend.tone]} wb-blk-pspend-btn`);
    button.setAttribute("aria-label", `${spend.label}. Show every meter`);
    button.setAttribute("title", spend.label);
    const share = worst ? h("span", { class: "wb-blk-pspend-worst" },
      h("span", { class: "wb-blk-pspend-name", text: worst.name }),
      h("span", { class: "wb-blk-pspend-pct", text: typeof worst.pct === "number" ? `${worst.pct}%` : "unknown" })) : null;
    const line = h("span", { class: "wb-blk-pspend-line" }, icon(spend.icon, 16), h("span", { class: "wb-blk-pspend-total", text: `${spend.total} today` }), share, icon("chevron-down", 16));
    const track = h("span", { class: spend.tone === "unknown" ? "wb-blk-meter-track is-unknown" : "wb-blk-meter-track", "aria-hidden": "true" }, ...(worst ? fills(worst) : []));
    button.replaceChildren(line, track);
  }
  return { el, set, button };
}

/**
 * Every meter, the content the sheet opens at half: the title "Spend today" with the day's total and Close, then one row per credential, as in the computer's
 * spend popover, each row a link to the control room's Costs tab.
 * @param {{ onClose: () => void, meterHref: (name: string) => string }} handlers
 */
export function createPhoneMeters({ onClose, meterHref }) {
  const close = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Close", title: "Close" }, icon("x", 16));
  close.addEventListener("click", () => onClose());
  const figure = h("span", { class: "wb-blk-t-fig" });
  const rows = h("div", { class: "wb-blk-meters" });
  const el = h("div", { class: "wb-blk pui-card wb-blk-pmeters" },
    h("div", { class: "pui-card-header wb-blk-card-head" }, h("h2", { class: "wb-blk-t-title", text: "Spend today" }), figure, h("span", { class: "wb-blk-head-gap" }), close),
    h("div", { class: "pui-card-content wb-blk-pmeters-body" }, rows));

  /** @param {import("./spend-model.js").Credential[]} credentials */
  function set(credentials) {
    figure.textContent = spendOf(credentials).total;
    rows.replaceChildren(...credentials.map((c) => {
      const m = meterOf(c);
      const unknown = m.tone === "unknown";
      const head = h("div", { class: "wb-blk-meter-line" }, h("span", { class: "wb-blk-t-name", text: m.name }),
        unknown ? h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "unknown" }) : h("span", { class: "wb-blk-meter-val", text: m.value }));
      const track = h("span", { class: unknown ? "wb-blk-meter-track is-unknown" : "wb-blk-meter-track" }, ...fills(m));
      /** @type {HTMLElement[]} */
      const parts = [head, track];
      if (!unknown) {
        let first;
        if (m.subError) first = h("span", {}, h("span", { class: "wb-blk-meter-err", text: m.subError }));
        else if (c.unit === "usd") first = h("span", {}, h("span", { class: `wb-blk-key wb-blk-tone-${m.tone}`, "aria-hidden": "true" }), m.sub);
        else first = h("span", {});
        parts.push(h("div", { class: "wb-blk-meter-line wb-blk-meter-sub" }, first, h("span", { class: "wb-blk-meter-pct", text: `${m.pct}%` })));
      }
      return h("a", { class: "wb-blk-meter-row", href: meterHref(c.name), "aria-label": m.label }, ...parts);
    }));
  }
  return { el, set, name: "Spend today" };
}
