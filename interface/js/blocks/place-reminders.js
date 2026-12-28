// @ts-check
// The reminders panel (UB-18e, SCREEN-17): the tabs Waiting and Not sent with their counts, the waiting reminders soonest first with Forget, the ones
// not sent in the last 7 days with Restore, About reminders with the clock and the limits, and the form of a new reminder as its own view. Views for
// the place panel's shell: they draw and call their handlers, and every word that came from data is set as text. The selected tab and the open About
// are the page's own.

import { h } from "../dom.js";
import { section, kv, button, failure, emptyBlock, statusLine, disclosure, field, ofProject } from "./place-panel.js";
import { bust } from "./bust.js";

/** The longest text of a reminder. */
export const REMINDER_MAX = 300;

/**
 * A reminder's row. `when`: its date line (waiting only); `text`; `meta`: the muted line before the maker; `maker`: an agent that made it (drawn with its
 * avatar and a link), else nothing more; `error`: the refusal of a Restore; `isNew`: just added.
 * @typedef {{ id: number, when?: string | null, text: string, meta: string, maker?: { name: string, state: string, href: string } | null, error?: string | null, isNew?: boolean }} ReminderRow
 * @typedef {{ state: "ready" | "error", error?: string | null, tab?: "waiting" | "notSent", waiting: ReminderRow[], notSent: ReminderRow[], canWrite?: boolean,
 *   canSet?: boolean, setLine?: string | null, project?: string | null, saved?: string | null, aboutOpen?: boolean, about: Array<[string, string]>,
 *   sheet?: "half" | "full" | null }} RemindersModel
 */

/**
 * @param {RemindersModel} model
 * @param {{ onNew?: () => void, onForget?: (id: number) => void, onRestore?: (id: number) => void, onTab?: (tab: string) => void, onRetry?: () => void,
 *   agentLook?: (agent: string) => import("../office/art/character/appearance.js").Appearance | undefined }} handlers
 * @returns {import("./place-panel.js").PanelView}
 */
export function remindersView(model, handlers) {
  const canWrite = Boolean(model.canWrite);
  const canSet = model.canSet === undefined ? canWrite : Boolean(model.canSet);     // New reminder; Forget and Restore stay with canWrite
  const actions = canSet ? [button("New reminder", handlers.onNew, { glyph: "plus", cls: "wb-blk-pl-head-btn", key: "new reminder" })] : [];
  const base = { title: "Reminders", name: "Reminders", actions, sheet: model.sheet, of: model.project };
  if (model.state === "error") return { ...base, body: [failure(model.error, handlers.onRetry)] };

  /** @type {HTMLElement[]} the lines that answer a press */
  const said = [];
  /** @param {ReminderRow} r @param {"waiting" | "notSent"} tab */
  const row = (r, tab) => {
    const meta = h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-pl-rem-m" }, r.meta);
    if (r.maker) {
      const said = `${r.maker.name}, ${r.maker.state}`;
      const art = handlers.agentLook && handlers.agentLook(r.maker.name.toLowerCase());
      meta.append(" ", h("span", { class: "wb-blk-avatar wb-blk-pl-av", role: "img", "aria-label": said, title: said },
        art ? bust(art) : h("span", { class: "wb-blk-avatar-art" }), h("span", { class: `wb-blk-avatar-mark is-${r.maker.state}`, "aria-hidden": "true" })),
      h("a", { class: "wb-blk-name-link", "data-key": ofProject(model.project, `maker ${r.id}`), href: r.maker.href, title: r.maker.name, text: r.maker.name }));
    }
    const act = tab === "waiting" ? button("Forget", () => { if (handlers.onForget) handlers.onForget(r.id); }, { key: ofProject(model.project, `forget ${r.id}`) })
      : button("Restore", () => { if (handlers.onRestore) handlers.onRestore(r.id); }, { key: ofProject(model.project, `restore ${r.id}`) });
    const error = r.error ? h("p", { class: "wb-blk-t-small wb-blk-pl-err", role: "alert", "data-heed": String(r.id), text: r.error }) : null;
    if (error) said.push(error);
    return h("li", { class: `pui-list-item wb-blk-pl-filerow${r.isNew ? " is-new" : ""}` },
      r.when ? h("p", { class: "wb-blk-pl-rem-d" }, h("b", { text: r.when }), r.isNew ? h("span", { class: "pui-badge pui-soft pui-theme", text: "just added" }) : null) : null,
      h("p", { class: "wb-blk-pl-rem-t", text: r.text }), meta,
      error,
      canWrite ? h("div", { class: "wb-blk-actions wb-blk-pl-btns" }, act) : null);
  };

  const waiting = model.waiting.length
    ? [model.saved ? statusLine(model.saved) : null, model.waiting.length > 1 ? h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-pl-note", text: "Soonest first." }) : null,
      h("ul", { class: "pui-list wb-blk-pl-files" }, ...model.waiting.map((r) => row(r, "waiting")))]
    : [emptyBlock(canSet ? "No reminder yet. Set one with New reminder." : "No reminder yet.", canSet ? button("New reminder", handlers.onNew, { glyph: "plus", key: "new reminder empty" }) : null)];
  if (model.setLine) waiting.unshift(h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-pl-note", text: model.setLine }));
  const notSent = model.notSent.length
    ? [model.notSent.length > 1 ? h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-pl-note", text: "The last 7 days, newest first." }) : null,
      h("ul", { class: "pui-list wb-blk-pl-files" }, ...model.notSent.map((r) => row(r, "notSent")))]
    : [];   // OPEN: the boards draw no empty Not sent tab, so it holds no sentence until its words are given
  // the tab panels draw no heading of their own: the tab names them (UB-18e), and each keeps its name as the panel's label
  /** @param {string} title @param {Array<HTMLElement | null>} children */
  const tabPanel = (title, children) => h("section", { class: "wb-blk-pl-sect", role: "tabpanel", "aria-label": title }, ...children);
  const panels = { waiting: tabPanel("Waiting", waiting), notSent: tabPanel("Not sent", notSent) };

  // the tabs: one Tab stop, the arrow keys between them, the selected tab's panel shown
  const tabs = /** @type {Array<["waiting" | "notSent", string, number]>} */ ([["waiting", "Waiting", model.waiting.length], ["notSent", "Not sent", model.notSent.length]]).map(([key, word, n]) => {
    const tab = h("button", { class: "pui-btn pui-link pui-surface wb-blk-pl-tab", type: "button", role: "tab", "data-tab": key, "data-key": `tab ${key}` },
      h("span", { text: word }), h("span", { class: "pui-badge pui-soft pui-theme pui-rounded-full", text: String(n) }));
    return { key, tab };
  });
  /** @param {"waiting" | "notSent"} key */
  const select = (key) => {
    for (const t of tabs) {
      const on = t.key === key;
      t.tab.setAttribute("aria-selected", on ? "true" : "false");
      t.tab.setAttribute("tabindex", on ? "0" : "-1");
      panels[t.key].hidden = !on;
    }
  };
  tabs.forEach((t, i) => {
    t.tab.addEventListener("click", () => { select(t.key); if (handlers.onTab) handlers.onTab(t.key); });
    t.tab.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
      event.preventDefault();
      const next = tabs[(i + 1) % tabs.length];
      select(next.key);
      next.tab.focus();
      if (handlers.onTab) handlers.onTab(next.key);
    });
  });
  select(model.tab || "waiting");
  const tablist = h("div", { class: "wb-blk-pl-tabs", role: "tablist", "aria-label": "Reminders" }, ...tabs.map((t) => t.tab));

  const about = disclosure("About reminders", null, Boolean(model.aboutOpen),
    h("p", { class: "wb-blk-pl-sub", text: "Clock and limits" }), kv(model.about),
    h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-pl-note", text: "A reminder is a notice sent only to the private chat of the listed sender it is for. It does nothing in the world." }));
  return { ...base, heed: said, under: tablist, body: [panels.waiting, panels.notSent, about] };
}

/**
 * `recipients`: the options, a reference with the words shown (or a word that is both).
 * @typedef {{ time?: string, text?: string, recipient?: string, recipients: Array<string | { value: string, label: string }>, error?: string | null, timeError?: string | null, project?: string | null, saved?: string | null, recipientError?: string | null, zoneLine?: string | null, recipientHelp?: string | null, onWay?: boolean, quiet?: boolean,
 *   sheet?: "half" | "full" | null }} ReminderFormModel
 */

/**
 * The form of a new reminder, as its own view: Back to reminders, then Time, Text and Recipient, and Set reminder, disabled until the three are given. With
 * nobody chosen the list of people starts at "Choose a person": the first one is never taken for a choice.
 * Enter in a field sets it too. The form keeps what was typed when the service refuses it.
 * @param {ReminderFormModel} model
 * @param {{ onBack?: () => void, onSet?: (value: { time: string, text: string, recipient: string }) => void }} handlers
 * @param {string} [prefix]
 * @returns {import("./place-panel.js").PanelView}
 */
export function reminderFormView(model, { onBack, onSet }, prefix = "wb-blk-rem") {
  const time = h("input", { class: "pui-input", type: "text", value: model.time || null });
  const text = h("textarea", { class: "pui-input wb-blk-pl-textarea", rows: "3", maxlength: String(REMINDER_MAX), text: model.text || "" });
  const unchosen = model.recipient === "" || (!model.recipient && model.recipients.length > 1);
  const recipient = h("select", { class: "pui-input wb-blk-pl-select" },
    unchosen && model.recipients.length ? h("option", { value: "", selected: true, text: "Choose a person" }) : null,
    ...model.recipients.map((r) => {
      const option = typeof r === "string" ? { value: r, label: r } : r;
      return h("option", { value: option.value, selected: option.value === model.recipient, text: option.label });
    }));
  const counted = (/** @type {string} */ t) => `${t.length} / ${REMINDER_MAX}`;
  const textField = field({ label: "Text", control: text, count: counted(model.text || ""), id: `${prefix}-text`, of: model.project });
  const count = /** @type {HTMLElement} */ (textField.querySelector(".wb-blk-pl-count"));
  // the fields hold their values as properties too, so a form built anew is the same to the one who reads it (the caret is given back to the same text)
  /** @type {HTMLInputElement} */ (time).value = model.time || "";
  /** @type {HTMLTextAreaElement} */ (text).value = model.text || "";
  if (model.recipient) /** @type {HTMLSelectElement} */ (recipient).value = model.recipient;
  const value = () => ({
    time: /** @type {HTMLInputElement} */ (time).value.trim(), text: /** @type {HTMLTextAreaElement} */ (text).value.trim(),
    recipient: /** @type {HTMLSelectElement} */ (recipient).value,
  });
  const ready = () => { const v = value(); return Boolean(!model.onWay && v.time && v.text && v.recipient); };
  const submit = () => { if (ready() && onSet) onSet(value()); };
  const set = button("Set reminder", submit, { kind: "solid", key: "set reminder" });
  // not `disabled`: a disabled button loses the keyboard focus, and the person who pressed it stays on it (`submit` does nothing while it may not)
  const allow = (/** @type {boolean} */ on) => { if (on) set.removeAttribute("aria-disabled"); else set.setAttribute("aria-disabled", "true"); };
  const update = () => {
    count.textContent = counted(/** @type {HTMLTextAreaElement} */ (text).value);
    allow(ready());
  };
  for (const control of [time, text, recipient]) {
    control.addEventListener("input", update);
    control.addEventListener("change", update);
  }
  time.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => { if (event.key === "Enter") { event.preventDefault(); submit(); } });
  // the given values are the model's, so the button's first state follows them
  allow(Boolean(!model.onWay && model.time && model.text && model.recipient));
  const back = h("div", { class: "wb-blk-pl-backrow" }, button("Back to reminders", onBack, { kind: "link", glyph: "arrow-left", cls: "wb-blk-pl-back", key: "back to reminders" }));
  return {
    title: "Reminders", name: "Reminders, new reminder", sheet: model.sheet, of: model.project,
    body: [back, model.saved ? statusLine(model.saved) : null, section("New reminder", {},
      field({ label: "Time", control: time, help: `Type "14:30", "2027-01-31 09:00" or "in 2h". A time that has passed today means tomorrow.${model.zoneLine ? ` ${model.zoneLine}` : ""}`, error: model.timeError || null, id: `${prefix}-time`, of: model.project }),
      textField,
      field({ label: "Recipient", control: recipient, help: model.recipientHelp || "The people this project may send a reminder to. It goes to their private chat.", error: model.recipientError || null, id: `${prefix}-to`, of: model.project }),
      model.error ? h("p", { class: "wb-blk-t-small wb-blk-pl-err", role: model.quiet ? null : "alert", text: model.error }) : null,
      h("div", { class: "wb-blk-actions wb-blk-pl-btns is-end" }, set))],
  };
}
