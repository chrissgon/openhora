// @ts-check
// The setup guide (UB-13): the right drawer on a computer, the bottom sheet at half on the phone. The head ("Setup guide" and Close), the three tabs with
// the count of what is not done, the part rows (head, explanation, commands with Copy, the link to the panel, the picture of its place in the page's colour mode, "Tour this part"),
// the quick conversation block at the end of the third tab, and the loading and error states. It draws and calls its handlers: it copies nothing, opens no
// panel, starts no tour and writes nothing itself. Every word that came from data is set as text.

import * as format from "../format.js";
import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { syncChildren } from "./children.js";
import { loadingLine, heedRetry } from "./spinner.js";
import { bust } from "./bust.js";
import { STATE_WORDS } from "./cells.js";
import { STATES, LANE, guideTabs, openTab, tabName, partName, titleOf, hasText, hasTour, profileLine, guideName, startOf } from "./guide-model.js";

let counter = 0;

/** @typedef {import("./guide-model.js").Part} Part */
/** @typedef {import("./guide-model.js").Lane} Lane */
/** @typedef {import("./guide-model.js").Command} Command */
/** @typedef {import("./guide-model.js").GuidePicture} GuidePicture */
/** @typedef {import("../office/art/character/appearance.js").Appearance} Appearance */
/** @typedef {import("./cells.js").AgentState} AgentState */

/**
 * The handlers of the parts. `onCopy` gets the command string; `onLink` and `onTour` the part's id. `pictureOf` gives the picture of a part's place, in the page's
 * colour mode (the file of each theme, relative to the document), or null: null draws no frame.
 * @typedef {{ onCopy: (command: string, label: string) => void, onLink: (id: string) => void, onTour: (id: string) => void, agentHref: (agent: string) => string,
 *   agentLook?: (agent: string) => Appearance | undefined, agentState?: (agent: string) => AgentState | undefined, pictureOf?: (id: string) => GuidePicture | null }} PartHandlers
 * `agentState` gives an agent's state for its avatar's mark and name; without it the name says no state.
 */

/** The state pill: the runtime's state as its word in the soft badge. @param {import("./guide-model.js").PartState} state */
export function statePill(state) {
  const s = STATES[state];
  return h("span", { class: `pui-badge pui-soft ${s.tone} wb-blk-gd-state`, text: s.word });
}

/** The mark "Required" or "Optional", a small outline badge sized to its word. @param {boolean} required */
export function partMark(required) {
  return h("span", { class: "pui-badge pui-outline pui-muted", text: required ? "Required" : "Optional" });
}

/**
 * A command with Copy (the Copy field): the label above, the command wrapped onto the next line, Copy at the right of the first line. A command the runtime
 * cannot write safely is its sentence alone.
 * @param {Command} cmd
 * @param {(command: string, label: string) => void} onCopy
 */
export function commandField(cmd, onCopy) {
  if (cmd.command === null) return h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-gd-sentence", text: cmd.sentence || "" });
  const command = cmd.command;
  const label = cmd.label || "";
  const copy = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-gd-copy", type: "button", "aria-label": `Copy: ${label}`, "data-key": `copy ${label}`, text: "Copy" });
  copy.addEventListener("click", () => onCopy(command, label));
  return h("div", { class: "wb-blk-gd-cmd" },
    h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: label }),
    h("div", { class: "wb-blk-gd-command" }, h("code", { class: "wb-blk-t-code wb-blk-gd-code", text: command }), copy));
}

/** The link to the panel that already does the step: the drawer link, whole and never cut. @param {string} label @param {() => void} onClick */
export function panelLink(label, onClick) {
  const link = h("button", { class: "pui-btn pui-link pui-surface wb-blk-gd-link", type: "button" }, icon("arrow-right", 16), h("span", { text: label }));
  link.addEventListener("click", () => onClick());
  return link;
}

/** The tour button of a part: the outline button with the compass. @param {string} title @param {() => void} onClick */
export function tourButton(title, onClick) {
  const button = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-gd-tour", type: "button", "aria-label": `Tour of the part: ${title}` },
    icon("compass", 16), h("span", { text: "Tour this part" }));
  button.addEventListener("click", () => onClick());
  return button;
}

/**
 * A part's picture: the picture of its place, in the page's colour mode, 16:9, named "<part> in the interface". Two images, one per theme; the page's CSS shows
 * the one of the theme on screen. A file that fails to load leaves a quiet frame (no image, hidden from the reader). Null draws no frame.
 * @param {string} title
 * @param {GuidePicture | null} picture
 */
export function partPicture(title, picture) {
  if (!picture) return null;
  const pic = h("div", { class: "wb-blk-gd-pic" });
  const shot = (/** @type {"light" | "dark"} */ theme) => {
    const img = h("img", { class: `wb-blk-gd-shot is-${theme}`, src: picture[theme], alt: `${title} in the interface`, width: String(picture.width), height: String(picture.height), loading: "lazy", decoding: "async" });
    img.addEventListener("error", () => {
      pic.replaceChildren();
      pic.classList.add("is-missing");
      pic.setAttribute("aria-hidden", "true");
    });
    return img;
  };
  pic.append(shot("light"), shot("dark"));
  return pic;
}

/**
 * An agent with its avatar (the bust when the screen knows its look, else the empty slot) with its state's mark, and its name as a link.
 * @param {string} agent
 * @param {{ agentHref: (agent: string) => string, agentLook?: (agent: string) => Appearance | undefined, agentState?: (agent: string) => AgentState | undefined }} handlers
 */
export function agentLine(agent, { agentHref, agentLook, agentState }) {
  const who = format.agentWord(agent);
  const look = agentLook ? agentLook(agent) : undefined;
  const state = agentState ? agentState(agent) : undefined;
  const name = state ? `${who}, ${STATE_WORDS[state]}` : who;
  return h("div", { class: "wb-blk-gd-agent" },
    h("span", { class: "wb-blk-avatar", role: "img", "aria-label": name, title: name }, look ? bust(look) : h("span", { class: "wb-blk-avatar-art" }),
      h("span", { class: state ? `wb-blk-avatar-mark is-${state}` : "wb-blk-avatar-mark", "aria-hidden": "true" })),
    h("a", { class: "wb-blk-name-link", href: agentHref(agent), text: who }));
}

/**
 * One part row, in the order of the guide: the head (title, mark, pill), the explanation, the reason, the agents with no profile, the commands, the link, the
 * picture and the tour button. A part not available yet shows its head, its explanation, the reason and its picture, last.
 * @param {Part} part
 * @param {PartHandlers} handlers
 */
export function guidePart(part, handlers) {
  const title = titleOf(part);
  const known = hasText(part);
  const titleNode = h("h3", { class: known ? "wb-blk-gd-title" : "wb-blk-gd-title is-id", title, text: title });
  const el = h("section", { class: "wb-blk-gd-part", "aria-label": partName(part), "data-part": part.id },
    h("div", { class: "wb-blk-gd-head" }, titleNode, partMark(part.required), statePill(part.state)));
  if (known) el.append(h("p", { class: "wb-blk-gd-text", text: /** @type {string} */ (part.text) }));
  if (part.state === "not-available-yet") {
    if (part.reason) el.append(h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-gd-sentence", text: part.reason }));
  } else {
    const line = profileLine(part);
    if (line) {
      el.append(h("div", { class: "wb-blk-gd-who" }, h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-gd-sentence", text: line }),
        ...(part.agents || []).filter((a) => !a.hasProfile).map((a) => agentLine(a.name, handlers))));
    }
    for (const cmd of part.commands || []) el.append(commandField(cmd, handlers.onCopy));
    if (part.link) el.append(panelLink(part.link, () => handlers.onLink(part.id)));
  }
  const picture = known ? partPicture(title, handlers.pictureOf ? handlers.pictureOf(part.id) : null) : null;
  if (picture) el.append(picture);
  if (hasTour(part)) el.append(tourButton(title, () => handlers.onTour(part.id)));
  return el;
}

/**
 * The quick conversation block: the title and its badge, the explanation, the cause when not measured, the route and the model, what leaves this machine
 * kind by kind, the retention, and the one command that applies.
 * @param {Lane} lane
 * @param {(command: string, label: string) => void} onCopy
 */
export function laneBlock(lane, onCopy) {
  const words = LANE[lane.state];
  const el = h("section", { class: "wb-blk-gd-part wb-blk-gd-lane", "aria-label": "Quick conversation" },
    h("div", { class: "wb-blk-gd-head" }, h("h3", { class: "wb-blk-gd-title", text: "Quick conversation" }), h("span", { class: `pui-badge pui-soft ${words.tone}`, text: words.word })),
    h("p", { class: "wb-blk-gd-text", text: words.text }));
  if (lane.state === "not-measured" && lane.cause) el.append(h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-gd-sentence", text: lane.cause }));
  el.append(
    h("dl", { class: "wb-blk-gd-kv" }, h("dt", { text: "Route" }), h("dd", { text: lane.route }), h("dt", { text: "Model" }), h("dd", { text: lane.model })),
    h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-gd-sentence", text: "What leaves the platform, kind by kind:" }),
    h("ul", { class: "wb-blk-gd-list wb-blk-t-small" }, ...lane.leaves.map((item) => h("li", { text: item }))),
    h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-gd-sentence", text: lane.retention }),
    commandField(lane.command, onCopy));
  return el;
}

/** The guide's head: the title "Setup guide" and Close, in the card header with no fill. @param {() => void} onClose */
export function guideHead(onClose) {
  const close = h("button", { class: "pui-btn pui-link pui-surface wb-blk-icon-sm", type: "button", "aria-label": "Close", title: "Close" }, icon("x", 16));
  close.addEventListener("click", () => onClose());
  return h("div", { class: "pui-card-header wb-blk-card-head" }, h("h2", { class: "wb-blk-t-title", text: "Setup guide" }), h("span", { class: "wb-blk-head-gap" }), close);
}

/**
 * The tab bar "Setup guide parts": each tab a third of the bar, its word and the count of its parts not done (hidden at 0); a roving tabindex, the arrow
 * keys, Home and End move the focus and choose the tab.
 * @param {import("./guide-model.js").Tab[]} tabs
 * @param {string} selected
 * @param {(key: string) => void} onSelect
 * @param {string} [prefix] the start of the tabs' and the panel's ids
 */
export function guideTabBar(tabs, selected, onSelect, prefix) {
  const bar = h("div", { class: "wb-blk-gd-tabs", role: "tablist", "aria-label": "Setup guide parts" });
  const buttons = tabs.map((tab) => {
    const on = tab.key === selected;
    const button = h("button", { class: "pui-btn pui-link pui-surface wb-blk-gd-tab", type: "button", role: "tab", "aria-selected": on ? "true" : "false",
      tabindex: on ? "0" : "-1", "aria-label": tabName(tab), "data-tab": tab.key, ...(prefix ? { id: `${prefix}-tab-${tab.key}`, "aria-controls": `${prefix}-panel` } : {}) },
      h("span", { class: "wb-blk-gd-tabw", text: tab.label }),
      tab.notDone > 0 ? h("span", { class: "pui-badge pui-soft pui-theme pui-rounded-full wb-blk-gd-count", "aria-hidden": "true", text: String(tab.notDone) }) : null);
    button.addEventListener("click", () => onSelect(tab.key));
    return button;
  });
  bar.append(...buttons);
  bar.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    const focused = buttons.findIndex((b) => b === document.activeElement);
    const at = focused >= 0 ? focused : Math.max(0, buttons.findIndex((b) => b.getAttribute("aria-selected") === "true"));
    let next = at;
    if (event.key === "ArrowRight") next = (at + 1) % buttons.length;
    else if (event.key === "ArrowLeft") next = (at - 1 + buttons.length) % buttons.length;
    else if (event.key === "Home") next = 0;
    else next = buttons.length - 1;
    event.preventDefault();
    onSelect(tabs[next].key);
  });
  return bar;
}

/**
 * The guide. `sheet` draws the phone's bottom sheet at half, with its handle on top ("Panel size, half", which calls `onGrip`).
 * @param {PartHandlers & { onClose: () => void, onRetry: () => void, sheet?: boolean, onGrip?: () => void, id?: string }} handlers
 */
export function createGuide(handlers) {
  counter += 1;
  const prefix = handlers.id || `wb-blk-gd-${counter}`;
  const sheet = Boolean(handlers.sheet);
  const el = h("section", { class: sheet ? "wb-blk pui-card wb-blk-gd-sheet" : "wb-blk pui-card wb-blk-drawer", role: "region", ...(handlers.id ? { id: handlers.id } : {}) });
  // Escape closes the guide; a tour over it stops its own Escape first
  el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => { if (event.key === "Escape") handlers.onClose(); });
  const head = guideHead(handlers.onClose);
  const grip = sheet ? h("button", { class: "pui-btn pui-link pui-surface wb-blk-gd-grip", type: "button", "aria-label": "Panel size, half", title: "Panel size, half" },
    h("span", { class: "wb-blk-gd-grip-bar" })) : null;
  if (grip) grip.addEventListener("click", () => { if (handlers.onGrip) handlers.onGrip(); });

  /** @type {{ state: "ready" | "loading" | "error" | "start", parts: Part[], lane?: Lane | null, said?: { kind: string, text: string, retry: boolean }, reception?: boolean | null, waiting?: number, say?: boolean }} */
  let model = { state: "loading", parts: [] };
  let selected = "basics";

  function render() {
    // a Try again that answered takes its button away: a focus it held stays in the guide, on its Close
    const held = el.contains(document.activeElement);
    drawBody();
    if (held && !el.contains(document.activeElement)) /** @type {HTMLElement | null} */ (head.querySelector("[aria-label=Close]"))?.focus({ preventScroll: true });
  }

  function drawBody() {
    const { state, parts, lane, said } = model;
    el.setAttribute("aria-label", guideName(state, sheet));
    if (state === "loading") el.setAttribute("aria-busy", "true"); else el.removeAttribute("aria-busy");
    /** @type {HTMLElement[]} */
    const top = grip ? [grip, head] : [head];
    if (state === "loading") {
      syncChildren(el, [...top, h("div", { class: "pui-card-content wb-blk-gd-body" }, loadingLine("Loading the setup guide..."))]);
      return;
    }
    if (state === "error") {
      // a project that cannot be read, or waits, is the soft note every panel draws (`app/models/panel-state.js`); Try again only where it may help
      const closed = said && said.kind === "closed";
      const retry = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-gd-retry", type: "button", text: "Try again" });
      heedRetry(retry, handlers.onRetry);
      syncChildren(el, [...top, h("div", { class: "pui-card-content wb-blk-gd-body" }, h("div", { class: "wb-blk-tfail" },
        h("p", { class: `wb-blk-note pui-soft pui-${closed ? "warn" : "error"}`, role: closed ? "status" : "alert" }, icon("circle-alert", 16),
          h("span", { class: "wb-blk-note-text", text: said ? said.text : format.READ_FAILED })), said && !said.retry ? null : retry))]);
      return;
    }
    if (state === "start") {
      const start = startOf(model);
      syncChildren(el, [...top, h("div", { class: "pui-card-content wb-blk-gd-body" }, h("p", { class: "wb-blk-gd-sentence", text: start.lead }),
        ...start.steps.map((step) => h("div", { class: "wb-blk-gd-step" },
          h("p", { class: "wb-blk-gd-sentence" }, h("strong", { text: step.title }), ` ${step.text}`),
          ...step.links.map(([id, label]) => panelLink(label, () => handlers.onLink(id))))))]);
      return;
    }
    const tabs = guideTabs(parts);
    const tab = tabs.find((t) => t.key === selected) || tabs[0];
    const bar = guideTabBar(tabs, tab.key, select, prefix);
    const panel = h("div", { class: "pui-card-content wb-blk-gd-body", role: "tabpanel", "aria-label": tab.label, id: `${prefix}-panel`, "aria-labelledby": `${prefix}-tab-${tab.key}` },
      ...tab.parts.map((part) => guidePart(part, handlers)));
    if (tab.key === "work" && lane) panel.append(h("div", { class: "wb-blk-gd-sep", "aria-hidden": "true" }), laneBlock(lane, handlers.onCopy));
    syncChildren(el, [...top, bar, panel]);
  }

  /** @param {string} key */
  function select(key) {
    const focused = el.contains(/** @type {Node} */ (document.activeElement)) && /** @type {HTMLElement} */ (document.activeElement).getAttribute("role") === "tab";
    selected = key;
    render();
    if (focused) {
      const button = el.querySelector(`.wb-blk-gd-tab[data-tab="${key}"]`);
      if (button) /** @type {HTMLElement} */ (button).focus();
    }
  }

  /**
   * Draw the guide. The open tab is chosen again at each `set`: the tab of `at` (the part a tour started from) when given, else the first tab with a part not
   * done, else Basics; `tab` names one directly.
   * @param {{ state: "ready" | "loading" | "error" | "start", parts?: Part[], lane?: Lane | null, at?: string | null, tab?: string, said?: { kind: string, text: string, retry: boolean }, reception?: boolean | null,
   *   waiting?: number, say?: boolean }} next
   */
  function set(next) {
    model = { state: next.state, parts: next.parts || [], lane: next.lane, said: next.said, reception: next.reception, waiting: next.waiting, say: next.say };
    if (next.state === "ready") selected = next.tab || openTab(guideTabs(model.parts), next.at);
    render();
  }

  /** Put the focus on a part's tour button, as a tour that ends asks (the screen calls `set` with `at` first). @param {string} id */
  function focusTour(id) {
    const part = el.querySelector(`.wb-blk-gd-part[data-part="${id}"]`);
    const button = part ? part.querySelector(".wb-blk-gd-tour") : null;
    if (button) /** @type {HTMLElement} */ (button).focus();
    return Boolean(button);
  }

  render();
  return { el, set, focusTour, select };
}
