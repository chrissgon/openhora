// @ts-check
// The phone's spend-today button (UB-19): the computer's button widened to the row under the icon bar, in the soft colour of the most critical credential, with
// the day's total, that credential's name and share at the right, the chevron, and its meter bar across the button. The share is always written, so the
// colour never carries it alone. A tap shows every meter in the sheet at half (`createPhoneMeters`), whose rows open the control room's Costs tab.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { meterOf, spendOf, liveOf } from "./spend-model.js";
import { syncChildren } from "./children.js";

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

  /** @param {import("./spend-model.js").Credential[]} credentials @param {import("./spend-model.js").Day | null} [day] */
  function set(credentials, day = null) {
    const spend = spendOf(credentials, day);
    const worst = spend.worst;
    button.setAttribute("class", `pui-btn pui-soft ${TONE_CLASS[spend.tone]} wb-blk-pspend-btn`);
    button.setAttribute("aria-label", `${spend.label}. ${credentials.length ? "Show every meter" : "Show more"}`);
    button.setAttribute("title", spend.label);
    const share = worst ? h("span", { class: "wb-blk-pspend-worst" },
      h("span", { class: "wb-blk-pspend-name", text: worst.name }),
      h("span", { class: "wb-blk-pspend-pct", text: typeof worst.pct === "number" ? `${worst.pct}%` : "unknown" })) : null;
    const line = h("span", { class: "wb-blk-pspend-line" }, icon(spend.icon, 16), h("span", { class: "wb-blk-pspend-total", text: spend.words }), share, icon("chevron-down", 16));
    const track = h("span", { class: spend.tone === "unknown" ? "wb-blk-meter-track is-unknown" : "wb-blk-meter-track", "aria-hidden": "true" }, ...(worst ? fills(worst) : []));
    button.replaceChildren(...(credentials.length ? [line, track] : [line]));
  }
  return { el, set, button };
}

/**
 * Every meter, the content the sheet opens at half: the title "Spend today" with the day's total and Close, then one row per credential, as in the computer's
 * spend popover, each row a link to the control room's Costs tab, and under them the live rate and the running runs not counted live when `set` is given
 * them (as the popover draws them; without them nothing is drawn there).
 * @param {{ onClose: () => void, meterHref: (name: string) => string }} handlers
 */
export function createPhoneMeters({ onClose, meterHref }) {
  const close = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Close", title: "Close", "data-key": "close" }, icon("x", 16));
  close.addEventListener("click", () => onClose());
  const figure = h("span", { class: "wb-blk-t-fig" });
  const rows = h("div", { class: "wb-blk-meters" });
  const body = h("div", { class: "pui-card-content wb-blk-pmeters-body" }, rows);
  const el = h("div", { class: "wb-blk pui-card wb-blk-pmeters" },
    h("div", { class: "pui-card-header wb-blk-card-head" }, h("h2", { class: "wb-blk-t-title", text: "Spend today" }), figure, h("span", { class: "wb-blk-head-gap" }), close),
    body);

  /**
   * @param {import("./spend-model.js").Credential[]} credentials
   * @param {{ usdPerMin: number, tokPerMin: number } | null} [live] the live rate, as the top bar's model holds it; null or left out draws no live row
   * @param {number} [notLive] the running runs not counted live
   * @param {import("./spend-model.js").Day | null} [day] the day's figures, said without a credential
   */
  function set(credentials, live = null, notLive = 0, day = null) {
    const spend = spendOf(credentials, day);
    figure.textContent = spend.total;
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
      return h("a", { class: "wb-blk-meter-row", href: meterHref(c.name), "data-key": `credential ${c.name}`, "aria-label": m.label }, ...parts);
    }));
    const figures = liveOf(live, notLive);
    /** @type {HTMLElement[]} */
    const tail = [];
    if (figures) {
      tail.push(h("div", { class: "wb-blk-live-row" },
        h("span", { class: "wb-blk-live", "aria-label": figures.label }, h("span", { class: "wb-blk-t-name", text: figures.rate }), h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: figures.tokens })),
        h("span", { class: "wb-blk-gauge", "aria-hidden": "true" })));
      if (figures.notLive) tail.push(h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: figures.notLive }));
    }
    const line = h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-spend-line", text: spend.line });
    syncChildren(body, [credentials.length ? rows : line, ...tail]);   // the rows stay in place: only the live lines under them change
  }
  return { el, set, name: "Spend today" };
}
