// @ts-check
// The left list (UB-04): the 300 px list panel of the building, a library card over the world. Its header holds, top to bottom, "Back to the city",
// the rooms, agents and working counters, the tabs Rooms and Places, the search field and the filters (the state filters on Rooms only); the open
// tab's body is the card content; a handle on its right edge hides and shows the list. Laid out as a drawer it spans the place it is put in and has no handle,
// and it may leave out "Back to the city" (`createLeftList(handlers, { drawer, back })`). It draws and calls its handlers: it sends nothing, reads
// nothing and holds nothing (the tab, the search and the filters are the screen's, given back through `set`). Every word from data is set as text.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { syncChildren, keepFocus } from "./children.js";
import { loadingLine } from "./spinner.js";
import { bust } from "./bust.js";
import {
  STATE_FILTERS, COUNTERS, TABS, counterName, activityOf, rowName, avatarName, listView, otherTabWords, emptySentence, WAITS_ACCEPTANCE,
} from "./left-list-model.js";

/**
 * @typedef {import("./left-list-model.js").Agent} Agent
 * @typedef {import("./left-list-model.js").Place} Place
 * @typedef {import("./left-list-model.js").Project} Project
 * @typedef {import("./left-list-model.js").Tab} Tab
 * @typedef {import("./left-list-model.js").Counters} Counters
 * @typedef {(agent: string) => import("../office/art/character/appearance.js").Appearance | undefined} AgentLook  called with the agent's id, unchanged
 * @typedef {{
 *   state?: "ready" | "loading" | "not-accepted" | "failed", open?: boolean, tab?: Tab, query?: string, stateFilters?: string[], projectFilters?: string[],
 *   projects: Project[], chosen?: string | null, group?: string | null, counters?: Counters | null, selected?: string | null, back?: boolean, note?: string,
 * }} ListModel
 * `group`: the project whose group is open in the accordion (agents REQ-58): none given, the chosen project's; null, no group.
 * `back`: whether "Back to the city" is drawn; none given, the layout's (the world's city mode leaves it out, CITY-WORLD 7.5).
 * `counters: null` says no project is chosen yet (the city before any building was opened): the counters are drawn empty, not loading.
 */

/** The states a status square draws in a colour of its own; the others are the muted square. */
const SQUARE = new Set(["working", "waiting", "held"]);

/**
 * The status square, drawn alone (the part-alone drawing, a room dot, the drawer's Now line): beside an avatar it is never drawn, the avatar's mark
 * carries the state (agents REQ-4).
 * @param {string} state a code word
 * @param {string} word its state word, the square's accessible name
 * @returns {HTMLElement}
 */
export function statusSquare(state, word) {
  return h("span", { class: SQUARE.has(state) ? `wb-blk-ll-status is-${state}` : "wb-blk-ll-status", role: "img", "aria-label": word });
}

/**
 * The avatar: the agent's bust when the screen knows its look, else the empty 30 px slot; its mark carries the state.
 * @param {Agent} agent
 * @param {AgentLook | undefined} agentLook
 * @returns {HTMLElement}
 */
function avatar(agent, agentLook) {
  const look = agentLook ? agentLook(agent.id || agent.name) : undefined;
  const name = avatarName(agent);
  const mark = agent.inConfig === false ? "idle" : agent.state;
  return h("span", { class: "wb-blk-avatar", role: "img", "aria-label": name, title: name },
    look ? bust(look) : h("span", { class: "wb-blk-avatar-art" }),
    h("span", { class: `wb-blk-avatar-mark is-${mark}`, "aria-hidden": "true" }));
}

/** @param {number} runs @param {number} cap */
function tone(runs, cap) {
  if (cap <= 0 || runs >= cap) return "wb-blk-tone-error";
  return runs / cap >= 0.8 ? "wb-blk-tone-warn" : "wb-blk-tone-ok";
}

/**
 * One agent row: the avatar with its mark, the name (an agent name's look; the row is the one control, so no link is nested), the area, the
 * activity (the state or the step, last on the name line, right-aligned), the meter and the decision count. A press on the count opens the agent's oldest decision; anywhere else, its drawer. The count is a
 * pointer shortcut only, as the board draws it (a badge inside the row's one button): Enter or Space on the row opens the drawer, and the keyboard reaches the
 * decision there or in the inbox; the row's name says the count.
 * @param {Agent} agent
 * @param {string} area
 * @param {{ selected: boolean, agentLook?: AgentLook, onAgent: (name: string) => void, onDecision: (name: string) => void }} opts
 * @returns {HTMLElement}
 */
export function agentRow(agent, area, { selected, agentLook, onAgent, onDecision }) {
  const name = rowName(agent, area);
  const waiting = agent.state === "waiting" && agent.inConfig !== false;
  const classes = ["wb-blk-ll-row", "wb-blk-inset-focus", ...(selected ? ["is-selected"] : []), ...(waiting ? ["is-waiting"] : [])];
  const line = h("span", { class: "wb-blk-ll-line" }, h("span", { class: "wb-blk-t-name wb-blk-name-link", text: agent.name }));
  if (!agent.reception) line.append(h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: agent.role || area }));
  const plainState = agent.inConfig !== false && !agent.activity;
  const activity = h("span", { class: plainState ? `wb-blk-t-small wb-blk-t-muted wb-blk-row-title wb-blk-ll-sw is-${agent.state}` : "wb-blk-t-small wb-blk-t-muted wb-blk-row-title", text: activityOf(agent) });
  line.append(activity);
  const main = h("span", { class: "wb-blk-ll-main" }, line);
  if (agent.inConfig !== false && typeof agent.runs === "number" && typeof agent.cap === "number") {
    const fill = h("span", { class: `wb-blk-fill ${tone(agent.runs, agent.cap)}` });
    const share = agent.cap > 0 ? Math.min(100, Math.round((agent.runs / agent.cap) * 100)) : 100;
    fill.style.setProperty("--wb-share", `${share}%`);
    main.append(h("span", { class: "wb-blk-meter-track wb-blk-ll-meter", role: "meter", "aria-label": `${agent.name}, runs ${agent.runs} of ${agent.cap}`,
      "aria-valuemin": "0", "aria-valuemax": String(agent.cap), "aria-valuenow": String(agent.runs) }, fill));
  }
  const row = h("button", { class: classes.join(" "), type: "button", "aria-label": name, title: name, ...(selected ? { "aria-current": "true" } : {}) }, avatar(agent, agentLook), main);
  /** @type {HTMLElement | null} */
  let badge = null;
  if ((agent.decisions || 0) > 0) {
    badge = h("span", { class: "pui-badge pui-soft pui-warn pui-rounded-full", text: String(agent.decisions) });
    row.append(h("span", { class: "wb-blk-ll-trail" }, badge));
  }
  row.addEventListener("click", (/** @type {{ target?: unknown }} */ event) => {
    const target = /** @type {Node | null} */ (event && event.target ? event.target : null);
    if (badge && target && badge.contains(target)) onDecision(agent.name); else onAgent(agent.name);
  });
  return row;
}

/** What the mark at the end of a channel's row says. */
const WARN_WORDS = "messages are not being delivered";

/**
 * One place row: its icon and its name. A channel shows its own logo: until the logos have a home here it is an empty slot (OPEN).
 * @param {Place} place
 * @param {() => void} onPress
 * @returns {HTMLElement}
 */
export function placeRow(place, onPress) {
  const mark = place.logo ? h("span", { class: "wb-blk-ll-logo", "aria-hidden": "true", "data-logo": place.logo }) : icon(place.icon || "file-text", 16);
  if (!place.logo) mark.classList.add("wb-blk-t-muted");
  const row = h("button", { class: "wb-blk-ll-place wb-blk-inset-focus", type: "button" }, mark, h("span", { class: "wb-blk-grow wb-blk-row-title", text: place.name }));
  if (place.warn) {
    row.append(h("span", { class: "wb-blk-ll-warn", title: WARN_WORDS }, icon("triangle-alert", 16), h("span", { class: "wb-blk-ll-sr", text: WARN_WORDS })));
  }
  row.addEventListener("click", () => onPress());
  return row;
}

/**
 * A project header: its name and its chevron (right when closed, down when open), no fill; a button that opens or closes the project's group and does
 * nothing else (agents REQ-58). `controls` is the id of the group's body.
 * @param {Project} project
 * @param {boolean} expanded
 * @param {() => void} onPress
 * @param {string} [controls]
 * @param {boolean} [disabled] the search or a filter is on: the groups follow the matches, and a press changes nothing
 * @returns {HTMLElement}
 */
export function projectHeader(project, expanded, onPress, controls, disabled = false) {
  const chevron = icon(expanded ? "chevron-down" : "chevron-right", 16);
  chevron.classList.add("wb-blk-t-muted");
  const row = h("button", { class: "wb-blk-ll-project wb-blk-inset-focus", type: "button", "aria-expanded": String(expanded), title: project.name,
    ...(controls ? { "aria-controls": controls } : {}), ...(disabled ? { "aria-disabled": "true" } : {}) },
    h("span", { class: "wb-blk-t-section wb-blk-grow wb-blk-row-title", text: project.name }), chevron);
  row.addEventListener("click", () => { if (!disabled) onPress(); });
  return row;
}

/**
 * An area header: its name, cut with an ellipsis and whole in its tooltip, and its count right after the name.
 * @param {string} name
 * @param {number} count
 * @returns {HTMLElement}
 */
export function areaHeader(name, count) {
  return h("div", { class: "wb-blk-ll-area", role: "heading", "aria-level": "3" },
    h("span", { class: "wb-blk-row-title", title: name, text: name }), h("span", { class: "pui-badge pui-soft pui-muted pui-rounded-full", text: String(count) }));
}

/**
 * A filter toggle: a library chip, outline when off and the soft theme style when pressed.
 * @param {string} word
 * @param {boolean} pressed
 * @param {() => void} onPress
 * @returns {HTMLElement}
 */
export function filterToggle(word, pressed, onPress) {
  const chip = h("button", { class: "", type: "button", text: word });
  setPressed(chip, pressed);
  chip.addEventListener("click", () => onPress());
  return chip;
}

/** @param {HTMLElement} chip @param {boolean} pressed */
function setPressed(chip, pressed) {
  chip.setAttribute("class", pressed ? "pui-chip pui-soft pui-theme wb-blk-ll-toggle" : "pui-chip pui-outline pui-surface wb-blk-ll-toggle");
  chip.setAttribute("aria-pressed", String(pressed));
}

/**
 * The list panel's handle: "Hide the list" on the list's right edge, "Show the list" 6 px from the world's left edge while the list is hidden.
 * @param {boolean} open
 * @returns {HTMLElement}
 */
export function listHandle(open) {
  const button = h("button", { class: "", type: "button" });
  setHandle(button, open);
  return button;
}

/** @param {HTMLElement} button @param {boolean} open */
function setHandle(button, open) {
  const word = open ? "Hide the list" : "Show the list";
  button.setAttribute("class", open ? "pui-btn pui-outline pui-surface wb-blk-ll-handle" : "pui-btn pui-outline pui-surface wb-blk-ll-handle is-closed");
  button.setAttribute("aria-label", word);
  button.setAttribute("title", word);
  button.setAttribute("aria-expanded", String(open));
  syncChildren(button, [icon(open ? "chevron-left" : "chevron-right", 16)]);
}

/**
 * How the list is laid out, both opt-in: `drawer` draws it across the whole width of the place it is put in (a phone's drawer), with no handle, since the
 * drawer is closed from its opener; `back: false` leaves out "Back to the city" (the list drawn in the city itself, or a drawer that has no way back).
 * @typedef {{ drawer?: boolean, back?: boolean }} ListLayout
 */

/** The lists made so far: each list's group ids are its own, so a phone's drawer and the computer's list never repeat an id. */
let groupSeq = 0;

/**
 * @param {{
 *   onBack: () => void, onCounter: (key: "rooms" | "agents" | "working") => void, onTab: (tab: Tab) => void, onSearch: (text: string) => void,
 *   onStateFilter: (state: string, on: boolean) => void, onProjectFilter: (id: string, on: boolean) => void, onClear: () => void,
 *   onGroup: (id: string) => void, onAgent: (name: string, projectId: string) => void, onDecision: (name: string, projectId: string) => void,
 *   onPlace: (projectId: string, key: string) => void,
 *   onToggleList: () => void, agentLook?: AgentLook,
 * }} handlers
 * @param {ListLayout} [layout]
 */
export function createLeftList(handlers, layout = {}) {
  groupSeq += 1;
  const prefix = `wb-ll-${groupSeq}-g-`;
  /** @param {string} id a project's id, as a part of an element id */
  const part = (id) => id.replace(/[^A-Za-z0-9_-]/g, "_");
  const drawer = layout.drawer === true;
  const withBack = layout.back !== false;
  const { onBack, onCounter, onTab, onSearch, onStateFilter, onProjectFilter, onClear, onGroup, onAgent, onDecision, onPlace, onToggleList, agentLook } = handlers;
  /** @type {ListModel} */
  let current = { projects: [] };

  // the header's parts are made once: a re-render never takes the focused control out of the page
  const back = h("button", { class: "pui-btn pui-link pui-surface wb-blk-ll-back", type: "button" }, icon("arrow-left", 16), h("span", { text: "Back to the city" }));
  back.addEventListener("click", () => onBack());

  const input = /** @type {HTMLInputElement} */ (h("input", { class: "pui-input", type: "search", placeholder: "Search agents and places", "aria-label": "Search agents and places" }));
  input.addEventListener("input", () => onSearch(input.value));
  const search = h("label", { class: "pui-input-group wb-blk-ll-search" }, h("span", { class: "pui-addon", "aria-hidden": "true" }, icon("search", 16)), input);

  /** @type {Record<string, { button: HTMLElement, fig: HTMLElement }>} */
  const counters = {};
  const counterRow = h("div", { class: "wb-blk-ll-counters", role: "group", "aria-label": "Counters" }, ...COUNTERS.map((c) => {
    const fig = h("span", { class: "wb-blk-t-fig" });
    const button = h("button", { class: "pui-btn pui-outline pui-surface wb-blk-ll-counter", type: "button" }, icon(c.icon, 16), fig);
    button.addEventListener("click", () => {
      if (c.key === "agents") input.focus();   // the agents counter moves focus to the search field (agents REQ-59)
      onCounter(/** @type {"rooms" | "agents" | "working"} */ (c.key));
    });
    counters[c.key] = { button, fig };
    return button;
  }));

  /** @type {Record<string, HTMLElement>} */
  const tabs = {};
  const tabList = h("div", { class: "wb-blk-ll-tabs", role: "tablist", "aria-label": "Rooms and places" }, ...TABS.map(([key, word]) => {
    const tab = h("button", { class: "pui-btn pui-link pui-surface wb-blk-ll-tab", type: "button", role: "tab", text: word });
    tab.addEventListener("click", () => onTab(/** @type {Tab} */ (key)));
    tabs[key] = tab;
    return tab;
  }));
  // Left and Right move to the other tab and open it, Home and End reach the first and the last; Tab leaves the tabs for the search field (agents REQ-86)
  tabList.addEventListener("keydown", (/** @type {{ key: string, preventDefault: () => void }} */ event) => {
    const keys = TABS.map(([key]) => key);
    const at = keys.indexOf(current.tab || "rooms");
    let next = null;
    if (event.key === "ArrowRight") next = keys[(at + 1) % keys.length];
    else if (event.key === "ArrowLeft") next = keys[(at - 1 + keys.length) % keys.length];
    else if (event.key === "Home") next = keys[0];
    else if (event.key === "End") next = keys[keys.length - 1];
    if (!next) return;
    event.preventDefault();
    tabs[next].focus();
    if (next !== (current.tab || "rooms")) onTab(/** @type {Tab} */ (next));
  });

  /** @type {Record<string, HTMLElement>} */
  const stateChips = {};
  const stateRow = h("div", { class: "wb-blk-ll-filters", role: "group", "aria-label": "State" }, h("span", { class: "wb-blk-t-micro wb-blk-t-muted wb-blk-ll-flabel", text: "State" }),
    ...STATE_FILTERS.map(([key, word]) => {
      const chip = filterToggle(word, false, () => onStateFilter(key, chip.getAttribute("aria-pressed") !== "true"));
      stateChips[key] = chip;
      return chip;
    }));
  const projectLabel = h("span", { class: "wb-blk-t-micro wb-blk-t-muted wb-blk-ll-flabel", text: "Project" });
  const projectRow = h("div", { class: "wb-blk-ll-filters", role: "group", "aria-label": "Project" }, projectLabel);
  /** @type {Map<string, HTMLElement>} */
  const projectChips = new Map();

  const head = h("div", { class: "pui-card-header wb-blk-ll-head" });
  const body = h("div", { class: "pui-card-content wb-blk-ll-body", role: "tabpanel" });
  const card = h("section", { class: "pui-card wb-blk-ll", role: "region", "aria-label": "Agents and places" }, head, body);
  const handle = listHandle(true);
  handle.addEventListener("click", () => onToggleList());
  const el = h("div", { class: drawer ? "wb-blk wb-blk-ll-wrap is-drawer" : "wb-blk wb-blk-ll-wrap" }, card, drawer ? null : handle);

  /**
   * The empty state of the open tab: the link to the other tab when only it has matches, else the sentence; "Clear search and filters" in both.
   * @param {Tab} tab
   * @param {number} other what the other tab would show
   */
  function emptyState(tab, other) {
    const clear = h("button", { class: "pui-btn pui-outline pui-surface", type: "button", text: "Clear search and filters", "data-key": "clear search" });
    clear.addEventListener("click", () => onClear());
    if (other > 0) {
      const link = h("button", { class: "pui-btn pui-link pui-surface wb-blk-ll-other", type: "button", text: otherTabWords(tab, other), "data-key": "other tab" });
      link.addEventListener("click", () => onTab(tab === "rooms" ? "places" : "rooms"));
      return h("div", { class: "wb-blk-ll-empty", role: "status" }, link, clear);
    }
    return h("div", { class: "wb-blk-ll-empty", role: "status" }, h("p", { text: emptySentence(tab) }), clear);
  }

  /** @param {ListModel} model */
  function bodyParts(model) {
    const tab = model.tab || "rooms";
    if (model.state === "loading") return [loadingLine("Loading the agents...")];
    if (model.state === "not-accepted" || model.state === "failed") return [h("p", { class: "wb-blk-note pui-soft pui-warn", role: "status" }, icon("circle-alert", 16), h("span", { class: "wb-blk-note-text", text: model.note || WAITS_ACCEPTANCE }))];
    const view = listView({ tab, query: model.query, stateFilters: model.stateFilters, projectFilters: model.projectFilters, projects: model.projects, chosen: model.chosen, group: model.group });
    // the empty state when the search or a state filter leaves the open project nothing (a match in a collapsed project does not count); a project that
    // holds nothing with nothing narrowed keeps its header and the others, so another can be chosen
    const narrowed = !!(model.query || "").trim() || (tab === "rooms" && (model.stateFilters || []).length > 0);
    if (view.count === 0 && (narrowed || !view.groups.length)) return [emptyState(tab, view.other)];
    /** @type {HTMLElement[]} */
    const parts = [];
    // each project header, agent row and place row carries a key: the chosen project moves to the top, so the focus is given back by key, not by place
    /** @template {HTMLElement} T @param {T} node @param {string} key @returns {T} */
    const keyed = (node, key) => { node.setAttribute("data-key", key); return node; };
    for (const group of view.groups) {
      const id = group.project.id;
      const bodyId = `${prefix}${part(id)}`;
      parts.push(keyed(projectHeader(group.project, group.expanded, () => onGroup(id), bodyId, view.narrowed), `project:${id}`));
      if (group.project.note) parts.push(h("p", { class: "wb-blk-note pui-soft pui-warn" }, icon("circle-alert", 16), h("span", { class: "wb-blk-note-text", text: group.project.note })));
      // the group's body: always drawn, hidden while the group is closed, so the header's aria-controls names an element
      const inner = h("div", { class: "wb-blk-ll-group", id: bodyId });
      inner.hidden = !group.expanded;
      for (const area of group.areas) {
        inner.append(areaHeader(area.name, area.agents.length));
        inner.append(h("ul", { class: "pui-list wb-blk-rows" }, ...area.agents.map((agent) => h("li", { class: "pui-list-item wb-blk-row-item" },
          keyed(agentRow(agent, area.name, {
            selected: !!model.selected && model.selected === agent.name, agentLook, onAgent: (name) => onAgent(name, id), onDecision: (name) => onDecision(name, id),
          }), `agent:${id}/${agent.id || agent.name}`)))));
      }
      if (group.places.length) {
        inner.append(h("ul", { class: "pui-list wb-blk-rows" }, ...group.places.map((place) => h("li", { class: "pui-list-item wb-blk-row-item" },
          keyed(placeRow(place, () => onPlace(id, place.key)), `place:${id}/${place.key}`)))));
      }
      parts.push(inner);
    }
    return parts;
  }

  /**
   * Draw the list for a model. `open: false` hides the card (and "Back to the city" with it) and leaves the handle, "Show the list".
   * @param {ListModel} model
   */
  function set(model) {
    current = model;
    const tab = model.tab || "rooms";
    const open = model.open !== false;
    const loading = model.state === "loading";
    card.hidden = !open;
    el.classList.toggle("is-closed", !open);
    setHandle(handle, open);
    if (loading) card.setAttribute("aria-busy", "true"); else card.removeAttribute("aria-busy");

    for (const c of COUNTERS) {
      const none = !loading && model.counters === null;
      const count = loading || !model.counters ? null : model.counters[/** @type {"rooms" | "agents" | "working"} */ (c.key)];
      const word = counterName(/** @type {"rooms" | "agents" | "working"} */ (c.key), count, !none);
      counters[c.key].button.setAttribute("aria-label", word);
      counters[c.key].button.setAttribute("title", word);
      counters[c.key].fig.textContent = none ? "-" : count === null || count === undefined ? "..." : String(count);
    }
    for (const [key] of TABS) {
      tabs[key].setAttribute("aria-selected", String(key === tab));
      tabs[key].setAttribute("tabindex", key === tab ? "0" : "-1");
    }
    if (input.value !== (model.query || "")) input.value = model.query || "";
    const states = model.stateFilters || [];
    for (const [key] of STATE_FILTERS) setPressed(stateChips[key], states.includes(key));

    // the project toggles: one per project, kept while the project stays, so a pressed chip keeps the focus
    const pressed = model.projectFilters || [];
    const chips = model.projects.map((project) => {
      let chip = projectChips.get(project.id);
      if (!chip) {
        const id = project.id;
        chip = filterToggle(project.name, false, () => onProjectFilter(id, /** @type {HTMLElement} */ (projectChips.get(id)).getAttribute("aria-pressed") !== "true"));
        projectChips.set(project.id, chip);
      }
      chip.textContent = project.name;
      setPressed(chip, pressed.includes(project.id));
      return chip;
    });
    for (const id of [...projectChips.keys()]) if (!model.projects.some((p) => p.id === id)) projectChips.delete(id);
    syncChildren(projectRow, [projectLabel, ...chips]);
    syncChildren(head, [...((model.back !== undefined ? model.back : withBack) ? [back] : []), counterRow, tabList, search, ...(tab === "rooms" ? [stateRow] : []), projectRow]);

    body.setAttribute("aria-label", tab === "rooms" ? "Rooms" : "Places");
    keepFocus(body, () => body.replaceChildren(...bodyParts(model)));
  }

  /** Move the keyboard focus to the search field (the screen's "/" key, agents REQ-7). */
  function focusSearch() {
    input.focus();
  }

  return { el, set, focusSearch };
}
