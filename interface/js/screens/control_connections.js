// @ts-check
// SCREEN-20, the control room's Connections tab: what the project is connected to and what it may do, opened over the building from the Control room row of
// the Places tab. On a computer the place panel (UB-18) stands in the frame's wide drawer (700 px), under the top bar and the follow bar, left of the agent
// rail, above the closed feed; the list, the rail, the world controls and the decision toast stay, the toast beside the drawer. On the phone the same panel
// fills the phone shell's bottom sheet (UB-19) at full, the world inert under it. The panel's head is "Control room" with Close; under it the control room's
// three tabs, Connections chosen (Skills and Costs are SCREEN-18 and SCREEN-19); its body, in the board's order: the widening review (its table, the sentence
// that it is accepted in the terminal and the command with Copy), the groups, the requirement classes with their provider, the secrets by name (a value is
// never shown), the system, the holders of agent-chains with the command that grants each, the quick conversation (UB-13's lane block) and the paired phones
// with the command that revokes each and "Pair a phone". The tables are UB-10's. A read that failed shows the failure and Try again and nothing older; no
// phone paired is the sentence and "Pair a phone" in the Phones section (UB-10b).
// The screen draws and calls its handlers: it reaches no service, copies nothing itself and holds no data but what `set` gives it.

import { h } from "../dom.js";
import { createPlacePanel, section, kv, command, button, emptyBlock, failure } from "../blocks/place-panel.js";
import { tableBox } from "../blocks/table.js";
import { badge, dash, commandCell } from "../blocks/cells.js";
import { cutValue } from "../blocks/tip.js";
import { laneBlock } from "../blocks/guide.js";
import { createDesktopFrame, createPhoneFrame } from "./frame.js";

/** @typedef {import("./frame.js").FrameHandlers} FrameHandlers */
/** @typedef {import("../blocks/guide-model.js").Lane} Lane */
/** @typedef {"success" | "muted" | "error" | "warn" | "theme"} Tone */

/** One item of a widening waiting for review: where it opens, through which channel, the group it grants and what that group means. */
/** @typedef {{ place: string, channel: string, group: string, meaning: string }} WideningItem */
/** A group of the page and its channels; `notice` is the word the runtime gives it ("widening not accepted"), or null for none. */
/** @typedef {{ group: string, channels: string, meaning: string, notice: string | null }} GroupRow */
/** A requirement class: its provider (null when none is set), whether it was found, the runtime's note and the skills that need it. */
/** @typedef {{ name: string, provider: string | null, found: boolean, note: string, skills: string[] }} ClassRow */
/** A secret by its name, whether it was found and where; its value is never given to the screen. */
/** @typedef {{ name: string, found: boolean, where: string }} SecretRow */
/** A status word with its tone, and an optional muted line after it. */
/** @typedef {{ word: string, tone: Tone, note?: string | null }} Status */
/** The system: the eval image, the platform, the start verdicts and the warnings line. */
/** @typedef {{ image: Status, platform: string, verdicts: Status, warnings: string }} SystemModel */
/** A starter of agent-chains: its name, its kind ("starter", "profile", "routine"), whether it holds the group, the command that grants it (null when it holds it). */
/** @typedef {{ starter: string, kind: string, holds: boolean, command: string | null }} HolderRow */
/** A paired phone: its label, the times, its state, the command that revokes it; `name` is how the Copy button names it ("the tablet"), the label by default. */
/** @typedef {{ label: string, name?: string, paired: string, last: string, expires: string, state: "active" | "expired", command: string }} PhoneRow */

/**
 * What the tab shows. `state` "error": the read failed; the tab shows the failure (the service's `message`, else "The read failed.") and Try again, and
 * nothing older. `widening` is null when no widening waits; `phones` empty draws "No phone is paired." with "Pair a phone".
 * @typedef {{
 *   state: "ready" | "error", message?: string | null,
 *   widening?: { items: WideningItem[], command: string } | null, groups?: GroupRow[], classes?: ClassRow[], secrets?: SecretRow[], system?: SystemModel | null,
 *   holders?: HolderRow[], lane?: Lane | null, phones?: PhoneRow[],
 * }} ConnectionsModel
 */

/** The screen's model: the tab's content, or null when the control room is closed (the building as it is). */
/** @typedef {{ connections: ConnectionsModel | null }} ConnectionsScreenModel */

/**
 * The screen's handlers. `onClose` is called once the control room has closed (Close, Escape, or the phone's sheet brought down); `onTab` with "skills" or
 * "costs" when another tab of the control room is chosen (the page opens SCREEN-18 or SCREEN-19); `onCopy` with each command a Copy button holds (the page
 * owns the clipboard and answers false when it could not copy); `onPair` when "Pair a phone" is pressed (the page opens the pairing, SCREEN-22); `onRetry`
 * reads the tab again after a failed read. `frame` is passed to the frame's blocks.
 * @typedef {{
 *   onClose?: () => void, onTab?: (tab: "skills" | "costs") => void, onCopy?: (command: string) => unknown, onPair?: () => void, onRetry?: () => void,
 *   frame?: FrameHandlers,
 * }} ConnectionsScreenHandlers
 */

/** The control room's tabs, in the board's order. */
const TABS = Object.freeze([{ key: "skills", word: "Skills" }, { key: "costs", word: "Costs" }, { key: "connections", word: "Connections" }]);

/** The name the phone sheet keeps the panel's position under. */
const SHEET_VIEW = "control-room";

/** A class name short enough for the small cut (the board's s, 88 px); a longer one takes the middle size. @param {string} name */
const classSize = (name) => (name.length <= 15 ? "s" : "m");

/**
 * The control room's three tabs, Connections chosen: Skills and Costs open their own screens, the arrow keys move between the three.
 * @param {(key: string) => void} onChoose
 */
function controlTabs(onChoose) {
  const tabs = TABS.map((t) => {
    const on = t.key === "connections";
    const tab = h("button", { class: "pui-btn pui-link pui-surface wb-scr-20-tab", type: "button", role: "tab", "aria-selected": on ? "true" : "false",
      tabindex: on ? "0" : "-1", "aria-current": on ? "page" : undefined, "data-tab": t.key, text: t.word });
    tab.addEventListener("click", () => onChoose(t.key));
    return tab;
  });
  tabs.forEach((tab, i) => tab.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    const next = tabs[(i + (event.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
    next.focus();
  }));
  return h("div", { class: "wb-scr-20-tabs", role: "tablist", "aria-label": "Control room" }, ...tabs);
}

/** A muted word or line of the screen's own. @param {string} text */
const muted = (text) => h("span", { class: "wb-scr-20-muted", text });

/**
 * The widening review: its table, the sentence that it is accepted in the terminal, and the command with Copy.
 * @param {{ items: WideningItem[], command: string }} widening
 * @param {(text: string) => unknown} onCopy
 */
function wideningSection(widening, onCopy) {
  const box = tableBox({ label: "Widening items", caption: "Widening review", columns: [{ head: "Place" }, { head: "Channel" }, { head: "Group" }, { head: "Meaning" }],
    rows: widening.items.map((w) => ({ cells: [w.place, w.channel, w.group, w.meaning] })) });
  return section("Widening review", { count: widening.items.length }, box,
    h("p", { class: "wb-scr-20-note", text: "It is accepted in the terminal." }),
    command("", widening.command, { onCopy, name: "Copy the command for the widening review" }));
}

/** @param {GroupRow[]} groups */
function groupsSection(groups) {
  const box = tableBox({ label: "Groups of the page and its channels", caption: "Groups, with their channel and meaning",
    columns: [{ head: "Group" }, { head: "Channel" }, { head: "Meaning" }, { head: "Notice" }],
    rows: groups.map((g) => ({ cells: [g.group, g.channels, g.meaning, g.notice || dash()] })) });
  return section("Groups", { count: groups.length }, box);
}

/** @param {ClassRow[]} classes */
function classesSection(classes) {
  const box = tableBox({ label: "Requirement classes", caption: "Requirement classes with their provider",
    columns: [{ head: "Class" }, { head: "Provider" }, { head: "Found" }, { head: "Note" }, { head: "Skills that need it" }],
    rows: classes.map((c) => ({ cells: [cutValue(c.name, { size: classSize(c.name), code: true }), c.provider || dash(),
      c.found ? badge("found", "success") : badge("missing", "error"), cutValue(c.note, { size: "s" }), cutValue(c.skills.join(", "), { size: "m" })] })) });
  return section("Requirement classes", { count: classes.length }, box);
}

/** @param {SecretRow[]} secrets */
function secretsSection(secrets) {
  const box = tableBox({ label: "Secrets by name", caption: "Secrets by name; a value is never shown", columns: [{ head: "Name" }, { head: "Found" }, { head: "Where" }],
    rows: secrets.map((s) => ({ cells: [cutValue(s.name, { size: "s", code: true }), s.found ? badge("found", "success") : badge("missing", "error"), s.where] })) });
  return section("Secrets", { count: secrets.length }, box);
}

/** A status: its badge, then its muted line when it has one. @param {Status} status */
function statusValue(status) {
  return h("span", {}, badge(status.word, status.tone), status.note ? " " : null, status.note ? muted(status.note) : null);
}

/** @param {SystemModel} system */
function systemSection(system) {
  return section("System", {}, kv([["Eval image", statusValue(system.image)], ["Platform", system.platform], ["Start verdicts", statusValue(system.verdicts)],
    ["Warnings", system.warnings]]));
}

/**
 * The holders of agent-chains: every starter by name and kind, whether it holds the group, and the command that grants it with Copy, or a dash.
 * @param {HolderRow[]} holders
 * @param {(text: string) => unknown} onCopy
 */
function holdersSection(holders, onCopy) {
  const box = tableBox({ label: "Holders of agent-chains", caption: "Holders of the group agent-chains", columns: [{ head: "Starter" }, { head: "Holds agent-chains" }, { head: "Command" }],
    rows: holders.map((r) => ({ cells: [cutValue([`${r.starter} `, { text: r.kind, muted: true }], { size: "m" }),
      r.holds ? badge("holds", "theme") : badge("does not hold", "muted", { outline: true }),
      r.command ? commandCell(r.command, { copyLabel: `Copy the command for ${r.starter}`, onCopy }) : dash()] })) });
  return section("Holders of agent-chains", {}, box);
}

/**
 * The paired phones with the command that revokes each, and "Pair a phone"; with none, the sentence and the same button.
 * @param {PhoneRow[]} phones
 * @param {(text: string) => unknown} onCopy
 * @param {() => void} onPair
 */
function phonesSection(phones, onCopy, onPair) {
  const pair = button("Pair a phone", onPair);
  if (!phones.length) return section("Phones", {}, emptyBlock("No phone is paired.", pair));
  const box = tableBox({ label: "Paired phones", caption: "Paired phones with the command that revokes each",
    columns: [{ head: "Label" }, { head: "Paired" }, { head: "Last activity" }, { head: "Expires" }, { head: "State" }, { head: "Command" }],
    rows: phones.map((p) => ({ cells: [cutValue(p.label, { size: "s" }), p.paired, p.last, p.expires,
      p.state === "active" ? badge("active", "success") : badge("expired", "muted"),
      commandCell(p.command, { copyLabel: `Copy the revoke command for ${p.name || p.label}`, onCopy })] })) });
  return section("Phones", { count: phones.length }, box, h("div", { class: "wb-scr-20-pair" }, pair));
}

/**
 * @param {{ layout: "desk" | "phone", backdrop: import("./frame.js").Backdrop, handlers?: ConnectionsScreenHandlers, agentLook?: import("./frame.js").LookOf }} options
 */
export function createScreen({ layout, backdrop, handlers = {}, agentLook }) {
  const { onClose, onTab, onPair, onRetry } = handlers;
  const onCopy = (/** @type {string} */ text) => (handlers.onCopy ? handlers.onCopy(text) : undefined);
  const copyLane = (/** @type {string} */ text) => { onCopy(text); };
  const frameHandlers = handlers.frame || {};
  const phone = layout === "phone";
  let open = false;

  function closed() {
    if (!open) return;
    open = false;
    if (onClose) onClose();
  }

  // the phone's sheet tells the screen when what it held was dropped (Close, Escape, a drag down), and the page's own handler hears it too
  const phoneHandlers = { ...frameHandlers.phone, onSheetClose() {
    closed();
    const own = frameHandlers.phone && frameHandlers.phone.onSheetClose;
    if (own) own();
  } };
  const frame = phone
    ? createPhoneFrame({ backdrop, handlers: { ...frameHandlers, phone: phoneHandlers }, agentLook })
    : createDesktopFrame({ backdrop, handlers: frameHandlers, agentLook });
  frame.el.classList.add(phone ? "wb-scr-20-phone" : "wb-scr-20-desk");

  function close() {
    if (!open) return;
    if (phone) {
      /** @type {ReturnType<typeof createPhoneFrame>} */ (frame).shell.sheet.close();   // the sheet's onClose reaches closed()
      if (open) closed();
    } else {
      frame.setOverlay(null);
      frame.el.classList.remove("is-20-open");
      closed();
    }
  }

  const panel = createPlacePanel({ onClose: close });
  const tabs = controlTabs((key) => { if (key !== "connections" && onTab) onTab(key === "skills" ? "skills" : "costs"); });

  /** @param {ConnectionsModel} model */
  function body(model) {
    if (model.state === "error") return [failure(model.message, onRetry)];
    const lane = model.lane ? h("div", { class: "wb-scr-20-lane" }, laneBlock(model.lane, copyLane)) : null;
    return [
      model.widening && model.widening.items.length ? wideningSection(model.widening, onCopy) : null,
      groupsSection(model.groups || []),
      classesSection(model.classes || []),
      secretsSection(model.secrets || []),
      model.system ? systemSection(model.system) : null,
      holdersSection(model.holders || [], onCopy),
      lane,
      phonesSection(model.phones || [], onCopy, () => { if (onPair) onPair(); }),
    ];
  }

  /** @param {ConnectionsScreenModel} model */
  function set(model) {
    const connections = model.connections;
    if (!connections) { close(); return; }
    panel.set({ title: "Control room", name: "Control room, Connections", under: tabs, body: body(connections), sheet: null });
    if (open) return;
    open = true;
    if (phone) {
      /** @type {ReturnType<typeof createPhoneFrame>} */ (frame).shell.sheet.open({ el: panel.el, name: "Control room", kind: "list", view: SHEET_VIEW });
    } else {
      frame.setOverlay(panel.el, "wide");
      frame.el.classList.add("is-20-open");
    }
  }

  return { el: frame.el, set, frame, panel };
}
