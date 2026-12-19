// @ts-check
// The world's twin list (UB-11; world-layout REQ-11, REQ-82): the one DOM list that belongs to the world and names, for the keyboard and the screen
// reader, everything the picture holds: in the city every building, in a building every room, figure, the owl and object that opens a panel, in the
// default layout's order. It is the live city's twin card: hidden until an entry holds the focus (`clipped`), then a raised card 260 px wide headed by
// "Projects" in the city or the project's name in a building, one native button per entry. Tab enters it, Up and Down (Home and End) move between the
// entries, Enter opens what the entry opens; while an entry holds the focus the screen puts the brackets on what it names (`onFocusEntry`). A redraw keeps
// the button that holds the focus.

import { h } from "../dom.js";
import { arrowNav } from "../frame/arrows.js";
import * as format from "../format.js";
import { syncChildren } from "./children.js";
import { stateWord, worldAvatar } from "./world-labels.js";

/**
 * @typedef {import("../office/art/character/appearance.js").Appearance} Appearance
 * @typedef {{ kind: "project", id: string, name: string, agents?: number, waiting?: boolean }} ProjectEntry
 * @typedef {{ kind: "building", id: string, name: string, agents: number, notDrawn?: number }} BuildingEntry
 * @typedef {{ kind: "room", id: string, name: string, agents: number, waiting?: boolean }} RoomEntry
 * @typedef {{ kind: "figure", id: string, name: string, state: string, room: string, decisions?: number, look?: Appearance | null }} FigureEntry
 * @typedef {{ kind: "object", id: string, hint: string }} ObjectEntry
 * @typedef {ProjectEntry | BuildingEntry | RoomEntry | FigureEntry | ObjectEntry} TwinEntry
 */

/** "1 agent" / "5 agents". @param {number} n */
export function agentsWord(n) {
  return `${n} agent${n === 1 ? "" : "s"}`;
}

/**
 * The words of an entry: what it shows (its name, muted sub-line and dot) and the accessible name that carries all of it (the boards' patterns,
 * world-layout REQ-82, EDGE-20: "Ada, working, in Engineering, 1 decision", "Engineering, 1 agent, a decision waits").
 * @param {TwinEntry} entry
 * @returns {{ name: string | null, sub: string | null, label: string | null, dot: boolean }}
 */
export function entryWords(entry) {
  if (entry.kind === "object") return { name: null, sub: entry.hint, label: null, dot: false };
  if (entry.kind === "room") {
    const sub = agentsWord(entry.agents);
    return { name: entry.name, sub, label: `${entry.name}, ${sub}${entry.waiting ? ", a decision waits" : ""}`, dot: Boolean(entry.waiting) };
  }
  if (entry.kind === "figure") {
    const sub = `${stateWord(entry.state)}, in ${entry.room}${entry.decisions ? `, ${format.decisions(entry.decisions)}` : ""}`;
    return { name: entry.name, sub, label: `${entry.name}, ${sub}`, dot: false };
  }
  if (entry.kind === "building") {
    const agents = agentsWord(entry.agents);
    if (!entry.notDrawn) return { name: entry.name, sub: agents, label: `${entry.name}, ${agents}`, dot: false };
    const more = entry.notDrawn === 1 ? "1 more agent is not drawn; it is listed below." : `${entry.notDrawn} more agents are not drawn; they are listed below.`;
    return { name: entry.name, sub: `${agents}; ${more}`, label: `${entry.name}, ${agents}, ${more}`, dot: false };
  }
  if (entry.agents === undefined) return { name: entry.name, sub: null, label: null, dot: false };
  const sub = `${agentsWord(entry.agents)}${entry.waiting ? ", a decision waits" : ""}`;
  return { name: entry.name, sub, label: `${entry.name}, ${sub}`, dot: false };
}

/** @param {TwinEntry} entry */
const keyOf = (entry) => `${entry.kind}:${entry.id}`;

/**
 * @param {{ onOpen: (entry: TwinEntry) => void, onFocusEntry?: (entry: TwinEntry | null) => void, clipped?: boolean }} handlers
 */
export function createWorldTwin({ onOpen, onFocusEntry = () => {}, clipped = true }) {
  const heading = h("span", { class: "wb-blk-t-section" });
  const list = h("ul", { class: "pui-list wb-blk-wp-twin-list" });
  const el = h("section", { class: clipped ? "wb-blk pui-card wb-blk-wp-twin is-clipped" : "wb-blk pui-card wb-blk-wp-twin" }, h("div", { class: "pui-card-header" }, heading), list);
  arrowNav(list, "button");

  /** @type {Map<string, { item: HTMLElement, button: HTMLElement, entry: TwinEntry }>} */
  const rows = new Map();

  /** @param {TwinEntry} entry */
  function rowFor(entry) {
    let row = rows.get(keyOf(entry));
    if (!row) {
      const button = h("button", { type: "button", class: "wb-blk-wp-twin-btn" });
      const made = { item: h("li", { class: "pui-list-item" }, button), button, entry };
      button.addEventListener("click", () => onOpen(made.entry));
      button.addEventListener("focus", () => onFocusEntry(made.entry));
      button.addEventListener("blur", () => onFocusEntry(null));
      rows.set(keyOf(entry), made);
      row = made;
    }
    row.entry = entry;
    const words = entryWords(entry);
    const text = h("span", { class: "wb-blk-wp-twin-text" },
      words.name === null ? null : h("span", { class: entry.kind === "figure" ? "wb-blk-name-link" : "wb-blk-wp-twin-name", text: words.name }),
      words.sub === null ? null : h("span", { class: "wb-blk-wp-twin-sub", text: words.sub }));
    const avatar = entry.kind === "figure" ? worldAvatar({ name: entry.name, state: entry.state, look: entry.look || null }) : null;
    row.button.replaceChildren(...(avatar ? [avatar] : []), text, ...(words.dot ? [h("span", { class: "wb-blk-wp-dot" })] : []));
    if (words.label === null) row.button.removeAttribute("aria-label");
    else row.button.setAttribute("aria-label", words.label);
    return row;
  }

  /**
   * @param {{ title: string, entries: TwinEntry[], wrap?: boolean }} model `title`: "Projects" in the city, the project's name in a building; `wrap`: the
   * wide card whose texts wrap (a building's entry that says how many agents are not drawn).
   */
  function set({ title, entries, wrap = false }) {
    heading.textContent = title;
    el.setAttribute("aria-label", title);
    el.classList.toggle("is-wrap", wrap);
    const wanted = entries.map(rowFor);
    const keep = new Set(entries.map(keyOf));
    for (const key of [...rows.keys()]) if (!keep.has(key)) rows.delete(key);
    syncChildren(list, wanted.map((row) => row.item));
  }

  /** The button of an entry, for a screen that puts the focus on it (a figure chosen in the picture). @param {TwinEntry} entry */
  function buttonOf(entry) {
    const row = rows.get(keyOf(entry));
    return row ? row.button : null;
  }
  return { el, set, buttonOf };
}
