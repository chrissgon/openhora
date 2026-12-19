// @ts-check
// The Profile tab of the agent drawer (UB-08): Profile (the text and its count, Save, the proposal, the delegations), Stats (the meters and the small cards)
// and Memory (the filter, the items, the editor, the erase controls), and the three erase dialogs. Each draws and calls its handlers.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { avatar, nameLink, section, badge, commandBlock, labelledCommand, note } from "./agent-parts.js";
import { meterName, cardsName, profileCount } from "./agent-model.js";

/** @typedef {import("./agent-parts.js").LookOf} LookOf */
/** @typedef {import("./agent-parts.js").HrefOf} HrefOf */
/**
 * @typedef {{ text: string, error?: string, newVersion?: string, proposal?: { by: string, state?: string, text: string }, delegations?: { names: string, command: string } }} ProfileData
 * @typedef {{ label: string, used: string, cap: string, value: string, pct: string, split?: boolean, parts: { share: number, text: string }[] }} Meter
 * @typedef {{ meters: Meter[], cards: { icon: string, n: number, word: string }[] }} StatsData
 * @typedef {{ id: number, text: string, date: string, source: string, writer: { agent: string } | { word: string }, external?: boolean }} MemoryItem
 * @typedef {{ items: (MemoryItem | { tomb: string })[], filter?: boolean, editing?: { text: string, error?: string } }} MemoryData
 * @typedef {{ onSaveProfile: (text: string) => void, onAccept: () => void, onReject: () => void, onFilter: (on: boolean) => void, onEditMemory: (id: number) => void,
 *   onEraseMemory: (id: number) => void, onSaveMemory: (text: string) => void, onCancelMemory: () => void, onEraseChat: () => void, onEraseAll: () => void,
 *   onCopy: (text: string) => boolean | Promise<boolean>, href: HrefOf, lookOf?: LookOf }} ProfileHandlers
 */

/** A text field with the line under it (a count or a help), in a library field group. @param {string} label @param {string} text @param {number} rows @param {string} help */
function field(label, text, rows, help) {
  const area = /** @type {HTMLTextAreaElement} */ (h("textarea", { class: "pui-input wb-blk-agd-text", "aria-label": label, rows: String(rows), text }));
  area.value = text;
  const small = h("small", { text: help });
  return { el: h("label", { class: "pui-field-group wb-blk-agd-field" }, area, small), area, small };
}

/** A row of buttons at the right: each [word, style, handler]. @param {[string, string, () => void][]} buttons */
function actions(buttons) {
  return h("div", { class: "wb-blk-agd-actions" }, ...buttons.map(([word, style, fn]) => {
    const b = h("button", { class: `pui-btn ${style}`, type: "button", text: word });
    b.addEventListener("click", () => fn());
    return b;
  }));
}

/** Profile: the refusal when there is one, the text with its count against 2,000, Save, the new version, the open proposal, the delegations line. @param {ProfileData} profile @param {ProfileHandlers} handlers */
export function profileSection(profile, handlers) {
  const text = field("Profile text", profile.text, 5, profileCount(profile.text));
  text.area.addEventListener("input", () => {
    text.small.textContent = profileCount(text.area.value);
    text.small.classList.toggle("is-over", text.area.value.length > 2000);
  });
  /** @type {(HTMLElement | null)[]} */
  const parts = [profile.error ? note("error", profile.error) : null, text.el, actions([["Save", "pui-solid pui-theme", () => handlers.onSaveProfile(text.area.value)]])];
  if (profile.newVersion) {
    parts.push(h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "The new version" }),
      h("div", { class: "wb-blk-block", tabindex: "0", "aria-label": "The new version of the profile", text: profile.newVersion }));
  }
  if (profile.proposal) {
    const by = profile.proposal.by;
    parts.push(h("article", { class: "pui-card wb-blk-agd-card", "aria-label": `Proposal from ${by}` }, h("div", { class: "pui-card-content" },
      h("div", { class: "wb-blk-agd-by" }, h("span", { class: "wb-blk-t-name", text: "Proposed by" }),
        avatar({ name: by, state: profile.proposal.state, look: handlers.lookOf ? handlers.lookOf(by) : undefined, small: true }), nameLink(by, handlers.href("agent", by), { title: false })),
      h("div", { class: "wb-blk-block", tabindex: "0", "aria-label": "Proposed profile text", text: profile.proposal.text }),
      actions([["Reject", "pui-outline pui-surface", handlers.onReject], ["Accept", "pui-solid pui-theme", handlers.onAccept]]))));
  }
  if (profile.delegations) parts.push(labelledCommand(`Delegations in force: ${profile.delegations.names}`, commandBlock(profile.delegations.command, handlers.onCopy)));
  return section("Profile", parts.filter((x) => x !== null).map((x) => /** @type {HTMLElement} */ (x)));
}

/** A meter row: the name and "used / cap", the track with its parts, the legend and the share. @param {Meter} meter */
export function meterRow(meter) {
  const fills = meter.parts.map((part, i) => {
    const fill = h("span", { class: `wb-blk-agd-fill ${i === 0 ? "is-ok" : "is-reserved"}` });
    const left = meter.parts.slice(0, i).reduce((sum, p) => sum + p.share, 0);
    fill.style.setProperty("--wb-x", `${left}%`);
    fill.style.setProperty("--wb-share", `${part.share}%`);
    return fill;
  });
  const legend = meter.parts.flatMap((part, i) => [h("span", { class: `wb-blk-agd-key ${i === 0 ? "is-ok" : "is-reserved"}`, "aria-hidden": "true" }), part.text]);
  return h("div", { class: "wb-blk-agd-meter", "aria-label": meterName(meter) },
    h("div", { class: "wb-blk-agd-meter-line" }, h("span", { class: "wb-blk-t-name", text: meter.label }), h("span", { class: "wb-blk-agd-meter-val", text: meter.value })),
    h("span", { class: "wb-blk-agd-track" }, ...fills),
    h("div", { class: "wb-blk-agd-meter-line wb-blk-agd-meter-sub" }, h("span", {}, ...legend), h("span", { class: "wb-blk-agd-meter-pct", text: meter.pct })));
}

/** Stats: the meter rows, then the title "Tasks" with its small cards. @param {StatsData} stats */
export function statsSection(stats) {
  const cards = h("div", { class: "wb-blk-agd-meter", "aria-label": cardsName(stats.cards) },
    h("div", { class: "wb-blk-agd-meter-line" }, h("span", { class: "wb-blk-t-name", text: "Tasks" })),
    h("div", { class: "wb-blk-agd-cards" }, ...stats.cards.map((c) => h("span", { class: "wb-blk-agd-smallcard", title: `${c.n} ${c.word}` },
      icon(c.icon, 16), h("b", { text: String(c.n) }), h("span", { class: "wb-blk-agd-card-word", text: c.word })))));
  return section("Stats", [h("div", { class: "wb-blk-agd-meters" }, ...stats.meters.map(meterRow), cards)]);
}

/** One memory item: the text, the meta line, then the mark and the edit and erase icons on the last line. @param {MemoryItem} item @param {ProfileHandlers} handlers */
function memoryItem(item, handlers) {
  const meta = h("div", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-mem-meta" }, `${item.date} · source: ${item.source} · written by`);
  if ("agent" in item.writer) {
    const agent = item.writer.agent;
    meta.append(" ", avatar({ name: agent, look: handlers.lookOf ? handlers.lookOf(agent) : undefined, small: true, hidden: true }), nameLink(agent, handlers.href("agent", agent), { strong: false, title: false }));
  } else {
    meta.append(` ${item.writer.word}`);
  }
  const edit = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Edit memory", title: "Edit" }, icon("pencil", 16));
  const erase = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Erase memory", title: "Erase" }, icon("trash-2", 16));
  edit.addEventListener("click", () => handlers.onEditMemory(item.id));
  erase.addEventListener("click", () => handlers.onEraseMemory(item.id));
  return h("article", { class: "wb-blk-agd-mem" }, h("p", { class: "wb-blk-agd-mem-text", text: item.text }), meta,
    h("div", { class: "wb-blk-agd-mem-foot" }, item.external ? badge("muted", "from external content") : null, h("span", { class: "wb-blk-head-gap" }), edit, erase));
}

/**
 * Memory: no memory yet; or the item in edit (with its refusal when there is one); or the filter, the items newest first with the tombstones, and the two
 * erase controls (not drawn while the filter is on).
 * @param {MemoryData} memory @param {{ name: string }} agent @param {ProfileHandlers} handlers
 */
export function memorySection(memory, agent, handlers) {
  if (memory.editing) {
    const edit = field("Memory text", memory.editing.text, 3, "Saving erases the earlier text for good. No history is kept.");
    /** @type {(HTMLElement | null)[]} */
    const parts = [memory.editing.error ? note("error", memory.editing.error) : null, edit.el,
      actions([["Cancel", "pui-outline pui-surface", handlers.onCancelMemory], ["Save", "pui-solid pui-theme", () => handlers.onSaveMemory(edit.area.value)]])];
    return section("Memory", parts.filter((x) => x !== null).map((x) => /** @type {HTMLElement} */ (x)));
  }
  if (!memory.items.length) return section("Memory", [h("div", { class: "wb-blk-agd-empty" }, h("p", { class: "wb-blk-agd-p", text: "This agent has no memory yet" }))]);
  const on = Boolean(memory.filter);
  const toggle = h("button", { class: on ? "pui-chip pui-soft pui-theme wb-blk-agd-toggle" : "pui-chip pui-outline pui-surface wb-blk-agd-toggle", type: "button", "aria-pressed": String(on), text: "from external content" });
  toggle.addEventListener("click", () => handlers.onFilter(!on));
  const shown = on ? memory.items.filter((item) => !("tomb" in item) && item.external) : memory.items;
  const list = h("ul", { class: "pui-list wb-blk-agd-mem-list" }, ...shown.map((item) => h("li", { class: "pui-list-item wb-blk-agd-li" },
    "tomb" in item ? h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-mem-tomb", text: item.tomb }) : memoryItem(item, handlers))));
  /** @type {HTMLElement[]} */
  const parts = [toggle, list];
  if (!on) {
    const chat = h("button", { class: "pui-btn pui-outline pui-error wb-blk-agd-btn", type: "button", text: `Erase the chat with ${agent.name}` });
    const all = h("button", { class: "pui-btn pui-outline pui-error wb-blk-agd-btn", type: "button", text: "Erase all memories" });
    chat.addEventListener("click", () => handlers.onEraseChat());
    all.addEventListener("click", () => handlers.onEraseAll());
    parts.push(h("div", { class: "wb-blk-agd-btns" }, chat, all));
  }
  return section("Memory", parts);
}

/** The Profile tab's three sections. @param {{ profile: ProfileData, stats: StatsData, memory: MemoryData }} data @param {{ name: string }} agent @param {ProfileHandlers} handlers */
export function profileTab(data, agent, handlers) {
  return [profileSection(data.profile, handlers), statsSection(data.stats), memorySection(data.memory, agent, handlers)];
}

/** What an erasure does not reach, the same five statements in every erase dialog (design system, Dialog). */
export const NOT_REACHED = Object.freeze([
  "Copies of the text inside messages between agents stay.",
  "Copies inside review records stay.",
  "An export made before the erasure is not reached.",
  "Copies already sent to the model provider in earlier turns are not erased.",
  "Replies that agents wrote after receiving the text stay.",
]);

/**
 * An erase dialog: the title and Close, the lead sentence, the check box when given, what the erasure does not reach as a bulleted list, Cancel and Erase.
 * Escape cancels; `focusCancel` puts the focus on Cancel, where the dialog opens.
 * @param {{ title: string, lead: string, check?: string, onCancel: () => void, onErase: (alsoChecked: boolean) => void }} spec
 */
function eraseDialog({ title, lead, check, onCancel, onErase }) {
  const close = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Close", title: "Close" }, icon("x", 16));
  const box = /** @type {HTMLInputElement | null} */ (check ? h("input", { class: "pui-checkbox", type: "checkbox" }) : null);
  const cancel = h("button", { class: "pui-btn pui-outline pui-surface", type: "button", text: "Cancel" });
  const erase = h("button", { class: "pui-btn pui-solid pui-error", type: "button", text: "Erase" });
  close.addEventListener("click", () => onCancel());
  cancel.addEventListener("click", () => onCancel());
  erase.addEventListener("click", () => onErase(Boolean(box && box.checked)));
  const el = h("section", { class: "pui-card wb-blk wb-blk-agd-dialog", role: "dialog", "aria-label": title },
    h("div", { class: "pui-card-header wb-blk-card-head" }, h("h2", { class: "wb-blk-t-title", text: title }), h("span", { class: "wb-blk-head-gap" }), close),
    h("div", { class: "pui-card-content" }, h("p", { class: "wb-blk-agd-lead", text: lead }),
      box ? h("label", { class: "wb-blk-agd-check" }, box, h("span", { text: check })) : null,
      h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-p", text: "The erasure does not reach:" }),
      h("ul", { class: "wb-blk-agd-bullets wb-blk-t-small" }, ...NOT_REACHED.map((line) => h("li", { text: line }))),
      h("div", { class: "wb-blk-agd-actions" }, cancel, erase)));
  el.addEventListener("keydown", (/** @type {{ key: string, stopPropagation?: () => void }} */ event) => {
    if (event.key !== "Escape") return;
    if (event.stopPropagation) event.stopPropagation();
    onCancel();
  });
  return { el, focusCancel: () => cancel.focus() };
}

/** "Erase the chat with Ada": the count of memories made from it and the check box that erases them too (no check box when none was made). @param {{ agent: string, memories: number, onCancel: () => void, onErase: (alsoMemories: boolean) => void }} spec */
export function eraseChatDialog({ agent, memories, onCancel, onErase }) {
  // OPEN: the boards give the plural sentence only; the singular ("1 memory was made from it.") is not written anywhere yet
  const lead = memories > 0 ? `This erases the whole chat with you up to now for good. ${memories} memories were made from it.` : "This erases the whole chat with you up to now for good.";
  return eraseDialog({ title: `Erase the chat with ${agent}`, lead, check: memories > 0 ? "Erase these memories too" : undefined, onCancel, onErase });
}

/** "Erase this memory": names the item. @param {{ text: string, onCancel: () => void, onErase: () => void }} spec */
export function eraseMemoryDialog({ text, onCancel, onErase }) {
  return eraseDialog({ title: "Erase this memory", lead: `Erase “${text}” for real.`, onCancel, onErase: () => onErase() });
}

/** "Erase all memories": names the count. @param {{ agent: string, count: number, onCancel: () => void, onErase: () => void }} spec */
export function eraseAllDialog({ agent, count, onCancel, onErase }) {
  return eraseDialog({ title: "Erase all memories", lead: `This erases all ${count} memories of ${agent} for good.`, onCancel, onErase: () => onErase() });
}
