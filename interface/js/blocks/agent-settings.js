// @ts-check
// The Settings tab of the agent drawer (UB-08): Mode (the narrower modes as controls, the wider ones as commands, the standing approvals and the closed
// Ended heading), Model (the fixed model, the rows with band and cost, the consent) and Autonomous work. Each draws and calls its handlers.

import { rowKeys } from "./children.js";
import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { section, badge, commandBlock, labelledCommand, kv, muted, reading, linkRow } from "./agent-parts.js";
import { note } from "./dialog.js";
import { BAND_TONES, approvalLine, chainsSentence } from "./agent-model.js";

/** @typedef {import("./agent-parts.js").HrefOf} HrefOf */
/**
 * @typedef {{ id?: string, name: string, covers: boolean, bounds: string, expires: string, actions: number, why?: string, command: string }} Approval
 * @typedef {{ name: string, how: string, date: string }} Ended
 * `approvalsNote`, when given, is said in place of the standing approvals (their read failed or is under way), never "No standing approval is active."
 * @typedef {{ mode: string, description: string, narrower: string[], wider: { mode: string, command: string }[], approvals: Approval[], approveCommand?: string, ended: Ended[], endedOpen?: boolean, approvalsNote?: string }} ModeData
 * @typedef {{ id: string, band: string, cost: string, recommended?: boolean }} ModelRow
 * The consent a model choice needs (agents REQ-31, REQ-32): `warning` is the service's own warning, drawn verbatim and never a sentence of the block's, since
 * the consent covers the text the person read; `button` false draws no "I consent" button, only the command (a page that cannot hash the warning it drew).
 * `noLimit`, when given, is the service's sentence for a model with no limit in money, drawn after the warning and before the button.
 * @typedef {{ model: string, command: string, warning: string, button: boolean, noLimit?: string }} ConsentData
 * `fix`, when given, is the explicit press that fixes the picked row (a pick sends nothing): its label and the sentence said beside it.
 * @typedef {{ label: string, note: string }} FixData
 * @typedef {{ fixed: string, chosen: string, models: ModelRow[], consent?: ConsentData, fix?: FixData }} ModelData
 * @typedef {{ onAuto?: boolean, estimate?: { cost: string, prices: string, reviewer: string, tiebreaker: string, rounds: number, skills: string, command: string },
 *   peer?: { on: boolean, command: string }, holders: string, project: string, estimateNote?: string }} AutonomyData
 * `estimateNote`, when given, is said in place of "no estimate yet" (the estimate's read failed or is under way).
 * @typedef {{ onMode: (mode: string) => void, onModel: (id: string) => void, onPick?: (id: string) => void, onConsent: () => void, onCopy: (text: string) => boolean | Promise<boolean>, href: HrefOf }} SettingsHandlers
 */

/** The fixed warning of Autonomous work (agents REQ-44). */
export const AUTONOMY_WARNING = "Reviews of this agent's work are made by other models and released without you. External effects still need your approval of their exact content. Review runs are bounded by the chain budget and the per-run limit, never by the daily caps.";

/** The closed "Ended" heading with its count, its muted line and one compact row for each ended approval. @param {Ended[]} ended @param {boolean} [open] */
export function endedBlock(ended, open = false) {
  return h("details", { class: "wb-blk-agd-ended", open },
    h("summary", { "data-key": "ended" }, icon("chevron-right", 16), h("span", { text: "Ended" }), h("span", { class: "pui-badge pui-soft pui-muted pui-rounded-full", text: String(ended.length) })),
    h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-ended-note", text: "Standing approvals this agent no longer holds" }),
    h("ul", { class: "pui-list wb-blk-agd-ended-list" }, ...ended.map((e) => h("li", { class: "pui-list-item wb-blk-agd-ended-row", "aria-label": `Ended standing approval ${e.name}` },
      h("span", { class: "wb-blk-t-name wb-blk-row-title", title: e.name, text: e.name }),
      h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-ended-sub", title: `${e.how} · ${e.date}`, text: `${e.how} · ${e.date}` })))));
}

/** A standing approval row (design system, Standing approval row). @param {Approval} a @param {SettingsHandlers} handlers */
function approvalRow(a, handlers) {
  const row = h("div", { class: "wb-blk-agd-appr", role: "group", "aria-label": `Standing approval ${a.name}` },
    h("div", { class: "wb-blk-agd-appr-line" }, h("span", { class: "wb-blk-t-name wb-blk-row-title", title: a.name, text: a.name }), badge(a.covers ? "theme" : "muted", a.covers ? "covers now" : "does not cover now")),
    h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-appr-sub", title: approvalLine(a), text: approvalLine(a) }),
    a.why ? h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-appr-sub", title: `Why not now: ${a.why}`, text: `Why not now: ${a.why}` }) : null,
    muted("It is ended in the terminal."), commandBlock(a.command, handlers.onCopy));
  rowKeys(row, `approval ${a.id ?? `${a.name} ${a.bounds} ${a.expires}`}`);
  return row;
}

/** Mode. @param {ModeData} mode @param {SettingsHandlers} handlers */
export function modeSection(mode, handlers) {
  /** @type {(HTMLElement | null)[]} */
  const parts = [h("dl", { class: "wb-blk-agd-kv" }, h("dt", { text: "Mode" }), h("dd", {}, h("strong", { text: mode.mode }))), muted(mode.description)];
  if (mode.narrower.length) {
    parts.push(h("div", { class: "wb-blk-agd-btns", role: "group", "aria-label": "Narrower modes" }, ...mode.narrower.map((word) => {
      const b = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-agd-mode", type: "button", text: word, "data-key": `mode ${word}` });
      b.addEventListener("click", () => handlers.onMode(word));
      return b;
    })));
  }
  parts.push(muted("A wider mode is set in the terminal, not on this page."));
  mode.wider.forEach((w) => parts.push(labelledCommand(w.mode, commandBlock(w.command, handlers.onCopy), true)));
  parts.push(h("div", { class: "wb-blk-group-label wb-blk-agd-sub", role: "heading", "aria-level": "4", text: "Standing approvals" }));
  if (mode.approvals.length) parts.push(h("div", { class: "wb-blk-agd-appr-list" }, ...mode.approvals.map((a) => approvalRow(a, handlers))));
  else if (mode.approvalsNote) parts.push(muted(mode.approvalsNote));
  else {
    parts.push(muted("No standing approval is active."));
    if (mode.approveCommand) parts.push(commandBlock(mode.approveCommand, handlers.onCopy));
  }
  if (mode.ended.length) parts.push(endedBlock(mode.ended, Boolean(mode.endedOpen)));
  return section("Mode", parts.filter((x) => x !== null).map((x) => /** @type {HTMLElement} */ (x)));
}

let radioGroups = 0;

/** Model: the fixed model, the rows (auto, the default, each model with its band and cost and the recommended mark), then the consent or the line under them. @param {ModelData} model @param {SettingsHandlers} handlers */
export function modelSection(model, handlers) {
  radioGroups += 1;
  const group = `wb-blk-agd-model-${radioGroups}`;
  /** @param {string} id @param {HTMLElement | null} mark @param {HTMLElement | null} sub */
  const row = (id, mark, sub) => {
    const radio = h("input", { class: "pui-radio", type: "radio", name: group, "aria-label": id, "data-key": `model ${id}`, checked: model.chosen === id });
    radio.addEventListener("change", () => { if (handlers.onPick) handlers.onPick(id); });   // a pick, by a click or an arrow key, only picks: the Fix press writes
    return h("label", { class: "wb-blk-agd-row wb-blk-agd-model" }, radio,
      h("span", { class: "wb-blk-agd-model-line" }, h("span", { class: "wb-blk-t-code wb-blk-row-title", title: id, text: id }), mark),
      sub ? h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-model-sub" }, sub) : null);
  };
  const rows = [
    row("auto", null, h("span", { text: "the cheapest model that is reliable for the skill" })),
    row("default, auto", null, null),
    ...model.models.map((m) => {
      const sub = h("span", { class: "wb-blk-agd-model-band" }, badge(/** @type {Record<string, string>} */ (BAND_TONES)[m.band] || "muted", m.band), h("span", { text: `${m.cost} per run` }));
      return row(m.id, m.recommended ? badge("muted", "recommended") : null, sub);
    }),
  ];
  /** @type {HTMLElement[]} */
  const parts = [kv([["Fixed model", model.fixed, true]]), h("div", { class: "wb-blk-agd-models", role: "radiogroup", "aria-label": "Model" }, ...rows)];
  if (model.fix) {
    const fix = h("button", { class: "pui-btn pui-solid pui-theme wb-blk-agd-wide", type: "button", text: model.fix.label, "data-key": "fix" });
    fix.addEventListener("click", () => handlers.onModel(model.chosen));
    parts.push(muted(model.fix.note), fix);
  }
  if (model.chosen === "auto") parts.push(muted("Consent does not apply to an agent on auto: only proof releases its plans."));
  else if (model.consent) {
    parts.push(note("warn", model.consent.warning));
    if (model.consent.noLimit) parts.push(note("warn", model.consent.noLimit));
    if (model.consent.button) {
      const consent = h("button", { class: "pui-btn pui-solid pui-theme wb-blk-agd-wide", type: "button", text: "I consent", "data-key": "consent" });
      consent.addEventListener("click", () => handlers.onConsent());
      parts.push(consent);
    }
    parts.push(commandBlock(model.consent.command, handlers.onCopy));
  } else parts.push(muted("A model you name runs even where it has no reliable evidence; its deliveries then wait for you. auto picks the cheapest model with proof."));
  return section("Model", parts);
}

/** Autonomous work: the warning, the estimate and the consent command (or "no estimate yet"), the opt-in, the agent-chains sentence and its link; an agent on auto in words. @param {AutonomyData} auto @param {SettingsHandlers} handlers */
export function autonomySection(auto, handlers) {
  /** @type {HTMLElement[]} */
  const parts = [];
  if (auto.onAuto) parts.push(reading("Consent does not apply to an agent on auto: only proof releases its plans."));
  else {
    parts.push(note("warn", AUTONOMY_WARNING));
    if (auto.estimate) {
      const e = auto.estimate;
      parts.push(kv([["Estimated review cost", `about ${e.cost} per reviewed run`], ["Price table", e.prices], ["Reviewer", e.reviewer, true], ["Tiebreaker", e.tiebreaker, true],
        ["Review rounds", `${e.rounds} before a tiebreak`], ["Review skill", e.skills]]));
      parts.push(labelledCommand("Consent, given in the terminal", commandBlock(e.command, handlers.onCopy)));
      if (auto.peer) parts.push(kv([["Peer review of proven runs", auto.peer.on ? "on" : "off"]]), commandBlock(auto.peer.command, handlers.onCopy));
    } else parts.push(muted(auto.estimateNote || "no estimate yet"));
  }
  // the tour lights this sentence by its hook (a step that talks about it)
  const sentence = reading(chainsSentence(auto.holders, auto.project));
  sentence.setAttribute("data-tour", "chains-sentence");
  parts.push(sentence, linkRow("Open the holders table", handlers.href("holders", auto.project)));
  return section("Autonomous work", parts);
}

/** The Settings tab's three sections. @param {{ mode: ModeData, model: ModelData, autonomy: AutonomyData }} data @param {SettingsHandlers} handlers */
export function settingsTab(data, handlers) {
  return [modeSection(data.mode, handlers), modelSection(data.model, handlers), autonomySection(data.autonomy, handlers)];
}
