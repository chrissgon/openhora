// @ts-check
// The Profile tab of the agent drawer (UB-08): Profile (the text and its count, Save, the proposal, the delegations), Stats (the meters and the small cards)
// and Memory (the filter, the items, the editor, the erase controls), and the three erase dialogs (UB-09's dialog and erase body). Each draws and calls its
// handlers.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { avatar, nameLink, section, badge, commandBlock, labelledCommand } from "./agent-parts.js";
import { note, createDialog, eraseBody, NOT_REACHED_ALL } from "./dialog.js";
import { meterName, cardsName, profileCount } from "./agent-model.js";

/** @typedef {import("./agent-parts.js").LookOf} LookOf */
/** @typedef {import("./agent-parts.js").HrefOf} HrefOf */
/**
 * `base` is the hash that guards `text` (the profile's sha256, or `none` for a file not written yet): the Profile field keeps the one of the text it was
 * filled from, and Save gives that back, so that a save over a newer file is refused (the service's base check).
 * @typedef {{ text: string, base?: string, error?: string, newVersion?: string, proposal?: { by: string, state?: string, text: string }, delegations?: { names: string, command: string } }} ProfileData
 * @typedef {{ label: string, used: string, cap: string, value: string, pct: string, split?: boolean, parts: { share: number, text: string }[] }} Meter
 * @typedef {{ meters: Meter[], cards: { icon: string, n: number, word: string }[] }} StatsData
 * @typedef {{ id: number, text: string, date: string, source: string, writer: { agent: string } | { word: string }, external?: boolean }} MemoryItem
 * @typedef {{ items: (MemoryItem | { tomb: string })[], filter?: boolean, editing?: { text: string, error?: string } }} MemoryData
 * @typedef {{ onSaveProfile: (text: string, base: string | null) => void, onAccept: () => void, onReject: () => void, onFilter: (on: boolean) => void, onEditMemory: (id: number) => void,
 *   onEraseMemory: (id: number) => void, onSaveMemory: (text: string) => void, onCancelMemory: () => void, onEraseChat: () => void, onEraseAll: () => void,
 *   onCopy: (text: string) => boolean | Promise<boolean>, href: HrefOf, lookOf?: LookOf }} ProfileHandlers
 */

/**
 * A text field with the line under it (the count against 2,000 with `counted`, else a fixed help), in a library field group.
 * @param {string} label @param {string} text @param {number} rows @param {string} help @param {boolean} [counted]
 */
function field(label, text, rows, help, counted = false) {
  const area = /** @type {HTMLTextAreaElement} */ (h("textarea", { class: "pui-input wb-blk-agd-text", "aria-label": label, rows: String(rows), text }));
  area.value = text;
  const small = h("small", { text: help });
  const count = () => {
    if (!counted) return;
    small.textContent = profileCount(area.value);
    small.classList.toggle("is-over", area.value.length > 2000);
  };
  area.addEventListener("input", count);
  count();
  return { el: h("label", { class: "pui-field-group wb-blk-agd-field" }, area, small), area, small, count };
}

/**
 * The text fields of the Profile tab that outlive a redraw: the Profile text and the Memory editor, made once per key, so that a redraw (a poll, a refusal)
 * keeps what the person typed. The field follows the model's text only while the person has not changed it and is not in it; a draft stays until it is
 * saved or the editor closes. The drawer holds one per agent; a section drawn alone (the gallery) gets a fresh one.
 * `guard`, when given, is the hash that guards `text` (a save's base): the field keeps the guard of the text it shows, so it takes a newer text's guard
 * only when it shows that text. A draft typed over an older text, or an older text still shown in a focused field, keeps the older guard, and a save of it
 * over a file that changed is refused, never written over the change.
 */
export function createFieldKeeper() {
  /** @type {Map<string, ReturnType<typeof field> & { base: string, guard: string | null }>} */
  const fields = new Map();
  return {
    /**
     * @param {string} key @param {string} label @param {string} text @param {number} rows @param {string} help @param {boolean} [counted]
     * @param {string | null} [guard] the hash that guards `text`
     */
    field(key, label, text, rows, help, counted = false, guard = null) {
      const kept = fields.get(key);
      if (!kept) {
        const made = { ...field(label, text, rows, help, counted), base: text, guard };
        fields.set(key, made);
        return made;
      }
      const untouched = kept.area.value === kept.base;
      if (text !== kept.base && !(untouched && document.activeElement === kept.area)) {
        if (untouched) kept.area.value = text;
        kept.base = text;
      }
      // the guard belongs to the text it guards: it moves to the newer one only when the field shows exactly that text
      if (kept.area.value === text) kept.guard = guard;
      kept.count();
      return kept;
    },
    /** @param {string} key */
    drop(key) { fields.delete(key); },
  };
}

/** A row of buttons at the right: each [word, style, handler]. @param {[string, string, () => void][]} buttons */
function actions(buttons) {
  return h("div", { class: "wb-blk-agd-actions" }, ...buttons.map(([word, style, fn]) => {
    const b = h("button", { class: `pui-btn ${style}`, type: "button", text: word });
    b.addEventListener("click", () => fn());
    return b;
  }));
}

/**
 * Profile: the refusal when there is one, the text with its count against 2,000, Save, the new version, the open proposal, the delegations line.
 * @param {ProfileData} profile @param {ProfileHandlers} handlers @param {ReturnType<typeof createFieldKeeper>} [keeper] the drawer's, which keeps the draft
 */
export function profileSection(profile, handlers, keeper = createFieldKeeper()) {
  const text = keeper.field("profile", "Profile text", profile.text, 5, profileCount(profile.text), true, typeof profile.base === "string" ? profile.base : null);
  // Save gives back the text with the hash of the text the field was filled from (its guard), never the newest answer's
  /** @type {(HTMLElement | null)[]} */
  const parts = [profile.error ? note("error", profile.error) : null, text.el, actions([["Save", "pui-solid pui-theme", () => handlers.onSaveProfile(text.area.value, text.guard)]])];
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
  return h("div", { class: "wb-blk-agd-meter", role: "group", "aria-label": meterName(meter) },
    h("div", { class: "wb-blk-agd-meter-line" }, h("span", { class: "wb-blk-t-name", text: meter.label }), h("span", { class: "wb-blk-agd-meter-val", text: meter.value })),
    h("span", { class: "wb-blk-agd-track" }, ...fills),
    h("div", { class: "wb-blk-agd-meter-line wb-blk-agd-meter-sub" }, h("span", {}, ...legend), h("span", { class: "wb-blk-agd-meter-pct", text: meter.pct })));
}

/** Stats: the meter rows, then the title "Tasks" with its small cards. @param {StatsData} stats */
export function statsSection(stats) {
  const cards = h("div", { class: "wb-blk-agd-meter", role: "group", "aria-label": cardsName(stats.cards) },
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
 * @param {MemoryData} memory @param {{ name: string }} agent @param {ProfileHandlers} handlers @param {ReturnType<typeof createFieldKeeper>} [keeper] the drawer's
 */
export function memorySection(memory, agent, handlers, keeper = createFieldKeeper()) {
  if (!memory.editing) keeper.drop("memory");   // the next edit starts from its item's text
  if (memory.editing) {
    const edit = keeper.field("memory", "Memory text", memory.editing.text, 3, "Saving erases the earlier text for good. No history is kept.");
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

/**
 * The Profile tab's three sections.
 * @param {{ profile: ProfileData, stats: StatsData, memory: MemoryData }} data @param {{ name: string }} agent @param {ProfileHandlers} handlers
 * @param {ReturnType<typeof createFieldKeeper>} [keeper] the drawer's, which keeps the drafts across redraws
 */
export function profileTab(data, agent, handlers, keeper = createFieldKeeper()) {
  return [profileSection(data.profile, handlers, keeper), statsSection(data.stats), memorySection(data.memory, agent, handlers, keeper)];
}

/**
 * The event an erase dialog sends up from its element when the person cancels it (Cancel, Close or Escape), before the dialog goes: a caller that keeps
 * the dialog standing across redraws (the live drawer's mount) hears from it that the dialog is gone. It bubbles; it carries nothing.
 */
export const ERASE_CANCELLED = "erase-cancelled";

/**
 * An erase dialog: UB-09's dialog (dialog.js: the native modal, the focus on Cancel when it opens, Tab kept inside, Escape refused while the erase is in
 * flight, the focus back to the opener) with UB-09's erase body (the lead, the check box when given, what the erasure does not reach). Cancel, Close and
 * Escape call `onCancel`; Erase calls `onErase` with the check box's state. The screen then sets `busy` and, on the answer, closes it or sets the failure.
 * @param {{ title: string, lead: string, memoriesToo?: boolean, onCancel: () => void, onErase: (alsoChecked: boolean) => void }} spec
 */
function eraseDialog({ title, lead, memoriesToo = false, onCancel, onErase }) {
  /** @type {HTMLInputElement | null} */
  let check = null;
  const cancel = () => {
    dialog.el.dispatchEvent(new Event(ERASE_CANCELLED, { bubbles: true }));
    onCancel();
  };
  const dialog = createDialog({ title, safe: "Cancel", act: { word: "Erase", tone: "error", busy: "Erasing..." }, onSafe: cancel, onClose: cancel,
    onAct: () => onErase(Boolean(check && check.checked)) });
  const body = eraseBody({ lead, memoriesToo, notReached: [...NOT_REACHED_ALL] });
  check = body.check;
  dialog.set({ body: body.nodes });
  return { ...dialog, check };
}

/** "Erase the chat with Ada": the count of memories made from it and the check box that erases them too (no check box when none was made). @param {{ agent: string, memories: number, onCancel: () => void, onErase: (alsoMemories: boolean) => void }} spec */
export function eraseChatDialog({ agent, memories, onCancel, onErase }) {
  const made = memories === 1 ? "1 memory was made from it." : `${memories} memories were made from it.`;
  const lead = memories > 0 ? `This erases the whole chat with you up to now for good. ${made}` : "This erases the whole chat with you up to now for good.";
  return eraseDialog({ title: `Erase the chat with ${agent}`, lead, memoriesToo: memories > 0, onCancel, onErase });
}

/** "Erase this memory": names the item. @param {{ text: string, onCancel: () => void, onErase: () => void }} spec */
export function eraseMemoryDialog({ text, onCancel, onErase }) {
  return eraseDialog({ title: "Erase this memory", lead: `Erase “${text}” for real.`, onCancel, onErase: () => onErase() });
}

/** "Erase all memories": names the count ("the 1 memory" for one). @param {{ agent: string, count: number, onCancel: () => void, onErase: () => void }} spec */
export function eraseAllDialog({ agent, count, onCancel, onErase }) {
  const lead = count === 1 ? `This erases the 1 memory of ${agent} for good.` : `This erases all ${count} memories of ${agent} for good.`;
  return eraseDialog({ title: "Erase all memories", lead, onCancel, onErase: () => onErase() });
}
