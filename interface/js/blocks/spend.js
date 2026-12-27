// @ts-check
// The spend-today button and its popover (UB-01): the total with the tint of the most critical credential, and one meter row for each credential.

import { keepFocus } from "./children.js";
import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { meterOf, spendOf, liveOf } from "./spend-model.js";

const TONE_CLASS = { ok: "pui-success", warn: "pui-warn", error: "pui-error", unknown: "pui-muted" };

/**
 * The fills of a track: the reserved segment first, then the tone fill.
 * @param {import("./spend-model.js").Meter} meter
 * @returns {HTMLElement[]}
 */
function fills(meter) {
  if (meter.recordedPct === null) return [];
  /** @type {HTMLElement[]} */
  const out = [];
  if (typeof meter.reservedPct === "number") out.push(fill("reserved", meter.reservedPct));
  out.push(fill(meter.tone, meter.recordedPct));
  return out;
}

/** @param {string} tone @param {number} pct @returns {HTMLElement} */
function fill(tone, pct) {
  const node = /** @type {HTMLElement} */ (h("span", { class: `wb-blk-fill wb-blk-tone-${tone}` }));
  node.style.setProperty("--wb-share", `${pct}%`);
  return node;
}

/** @param {import("./spend-model.js").Meter} m @param {import("./spend-model.js").Credential["unit"]} unit @param {string} href @returns {HTMLElement} */
function meterRow(m, unit, href) {
  const unknown = m.tone === "unknown";
  const line = h("div", { class: "wb-blk-meter-line" }, h("span", { class: "wb-blk-t-name", text: m.name }),
    unknown ? h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "unknown" }) : h("span", { class: "wb-blk-meter-val", text: m.value }));
  const track = h("span", { class: unknown ? "wb-blk-meter-track is-unknown" : "wb-blk-meter-track" }, ...fills(m));
  /** @type {(HTMLElement | null)[]} */
  const parts = [line, track];
  if (!unknown) {
    let first;
    if (m.subError) first = h("span", {}, h("span", { class: "wb-blk-meter-err", text: m.subError }));
    else if (unit === "usd") first = h("span", {}, h("span", { class: `wb-blk-key wb-blk-tone-${m.tone}`, "aria-hidden": "true" }), m.sub);
    else first = h("span", {});
    parts.push(h("div", { class: "wb-blk-meter-line wb-blk-meter-sub" }, first, h("span", { class: "wb-blk-meter-pct", text: `${m.pct}%` })));
  }
  return /** @type {HTMLElement} */ (h("a", { class: "wb-blk-meter-row", href, "data-key": `credential ${m.name}`, "aria-label": m.label }, ...parts));
}

/**
 * @param {{ meterHref: (name: string) => string }} options
 */
export function createSpend({ meterHref }) {
  const button = h("button", { type: "button", "aria-haspopup": "dialog", "aria-expanded": "false" });
  const pop = h("div", { class: "wb-blk-panel wb-blk-spend-pop", role: "dialog", "aria-label": "Spend today by credential", hidden: true });
  const el = h("div", { class: "wb-blk-spend" }, button, pop);
  let opened = false;

  function render() {
    button.setAttribute("aria-expanded", String(opened));
    if (opened) pop.removeAttribute("hidden"); else pop.setAttribute("hidden", "");
  }

  /**
   * @param {import("./spend-model.js").Credential[]} credentials
   * @param {{ usdPerMin: number, tokPerMin: number } | null} live
   * @param {number} notLive
   * @param {import("./spend-model.js").Day | null} [day] the day's figures, which the button says without a credential
   */
  function set(credentials, live, notLive, day = null) {
    const spend = spendOf(credentials, day);
    const worst = spend.worst;
    button.setAttribute("class", `pui-btn pui-soft ${TONE_CLASS[spend.tone]} wb-blk-spend-btn`);
    button.setAttribute("aria-label", spend.label);
    button.setAttribute("title", spend.label);
    const bar = h("span", { class: spend.tone === "unknown" ? "wb-blk-spend-bar is-unknown" : "wb-blk-spend-bar", "aria-hidden": "true" }, ...(worst ? fills(worst) : []));
    button.replaceChildren(...[icon(spend.icon, 16), spend.words, credentials.length ? bar : null, icon("chevron-down", 16)].filter((n) => n !== null));
    pop.setAttribute("aria-label", credentials.length ? "Spend today by credential" : "Spend today");
    const rows = credentials.map((c) => meterRow(meterOf(c), c.unit, meterHref(c.name)));
    const liveFigures = liveOf(live, notLive);
    const children = [h("div", { class: "wb-blk-pop-head" }, h("span", { class: "wb-blk-t-section", text: "Spend today" }), h("span", { class: "wb-blk-t-fig", text: spend.total })),
      credentials.length ? h("div", { class: "wb-blk-meters" }, ...rows) : h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-spend-line", text: spend.line })];
    if (liveFigures) {
      children.push(h("div", { class: "wb-blk-live-row" },
        h("span", { class: "wb-blk-live", "aria-label": liveFigures.label }, h("span", { class: "wb-blk-t-name", text: liveFigures.rate }), h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: liveFigures.tokens })),
        h("span", { class: "wb-blk-gauge", "aria-hidden": "true" })));
      if (liveFigures.notLive) children.push(h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: liveFigures.notLive }));
    }
    keepFocus(pop, () => pop.replaceChildren(...children));   // the opener stays in place; a link of the popover keeps the focus at the same place
  }

  button.addEventListener("click", () => { opened = !opened; render(); });
  return {
    el, set, button, popover: pop,
    open() { opened = true; render(); },
    close() { opened = false; render(); },
    isOpen: () => opened,
  };
}
