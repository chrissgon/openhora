// The gallery's section of the left list (UB-04): its fictional data and every state the boards draw, built once as a function and drawn for the
// dark column and again for the light one. gallery.js imports it with one line and lists it with one entry. Nothing here reaches the network.

import { h } from "../js/dom.js";
import { createLeftList, agentRow, placeRow, projectHeader, areaHeader, filterToggle, listHandle, statusSquare } from "../js/blocks/left-list.js";
import { LOOKS } from "./gallery-data.js";

// --- the fictional data: Northwind site is chosen, Harbor app and Atlas docs follow -------------------------------------------

const RECEPTION = { name: "Reception", id: "reception", state: "idle", reception: true, runs: 0, cap: 4 };
const ADA = { name: "Ada", id: "ada", state: "working", activity: "writing site/pricing.html", decisions: 1, runs: 2, cap: 4 };
const BRUNO = { name: "Bruno", id: "bruno", state: "waiting", activity: "waiting for a reply", decisions: 1, runs: 3, cap: 4 };
const CLARA = { name: "Clara", id: "clara", state: "idle", runs: 1, cap: 4 };

const PLACES = [
  { key: "instructions", name: "Instructions", icon: "file-text" },
  { key: "held", name: "Held files", icon: "lock" },
  { key: "routines", name: "Routines", icon: "repeat" },
  { key: "videos", name: "Videos", icon: "video" },
  { key: "reminders", name: "Reminders", icon: "bell" },
  { key: "board-reception", name: "Reception board", icon: "layout-dashboard" },
  { key: "board-engineering", name: "Engineering board", icon: "layout-dashboard" },
  { key: "board-marketing", name: "Marketing board", icon: "layout-dashboard" },
  { key: "board-design", name: "Design board", icon: "layout-dashboard" },
  { key: "archive", name: "Archive", icon: "archive" },
  { key: "control", name: "Control room", icon: "sliders-horizontal" },
  { key: "telegram", name: "Telegram", logo: "telegram" },
  { key: "whatsapp", name: "WhatsApp", logo: "whatsapp" },
];

const NORTHWIND = {
  id: "northwind-site",
  name: "Northwind site",
  areas: [
    { name: "Reception", agents: [RECEPTION] },
    { name: "Engineering", agents: [ADA] },
    { name: "Marketing", agents: [BRUNO] },
    { name: "Design", agents: [CLARA] },
  ],
  places: PLACES,
};
const OTHERS = [{ id: "harbor-app", name: "Harbor app" }, { id: "atlas-docs", name: "Atlas docs" }];

const LONG = {
  id: "northwind-site",
  name: "Northwind site, the redesign of the marketing pages for the spring launch",
  areas: [{ name: "Customer success and documentation", agents: [{ ...ADA, role: "Engineering", activity: "writing site/content/pricing/plans/enterprise/comparison-table-copy-v2.md" }] }],
  places: PLACES,
};

const BASE = { state: "ready", tab: "rooms", query: "", stateFilters: [], projectFilters: [], projects: [NORTHWIND, ...OTHERS], chosen: "northwind-site",
  counters: { rooms: 7, agents: 4, working: 1 }, selected: null, open: true };

const none = () => {};
const look = (id) => LOOKS[id];   // the agent's id, as the inbox and the toasts pass it

// --- the drawing -------------------------------------------------------------------------------------------------------------

/** One state: a figure with its caption and the block inside an element of class wb-blk. */
function cell(state, caption, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": state }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: caption }));
}

/** One list, with the gallery's data and the changes a state asks for. */
function list(changes = {}) {
  const block = createLeftList({ onBack: none, onCounter: none, onTab: none, onSearch: none, onStateFilter: none, onProjectFilter: none, onClear: none,
    onProject: none, onAgent: none, onDecision: none, onPlace: none, onToggleList: none, agentLook: look });
  block.set({ ...BASE, ...changes });
  return block.el;
}

/** A list at the height it has on a 900 px screen (796 px: 900 - 56 - 3 x 16), its body scrolling inside. */
function screenList(changes = {}) {
  const el = list(changes);
  el.classList.add("wb-gal-h796");
  return el;
}

/** Mark the element the selector finds with the still focus ring (or the hover stand-in). */
function mark(el, selector, cls = "is-focus") {
  const found = el.querySelector(selector);
  found.classList.add(cls);
  return el;
}

/** The tab of `word` in a list. */
function tabOf(el, word) {
  return [...el.querySelectorAll(".wb-blk-ll-tab")].find((t) => t.textContent === word);
}

/** One agent row alone, in its list. */
function rowAlone(agent, area, { selected = false, cls = null } = {}) {
  const row = agentRow(agent, area, { selected, agentLook: look, onAgent: none, onDecision: none });
  if (cls) row.classList.add(cls);
  return h("ul", { class: "pui-list wb-blk-rows wb-gal-w300" }, h("li", { class: "pui-list-item wb-blk-row-item" }, row));
}

/**
 * The world area of the computer (868 px between the gutters): the ground stand-in where the building is drawn (its exported picture is not in the
 * repository), the top bar and the agent rail as stand-ins, and the list at the left edge under the top bar.
 */
function world({ open = true } = {}) {
  const el = list({ open });
  if (!open) el.querySelector(".wb-blk-ll-handle").classList.add("is-focus");
  return h("div", { class: open ? "wb-gal-llworld" : "wb-gal-llworld is-short" },
    h("div", { class: "wb-blk-panel wb-gal-llbar", text: "top bar (stand-in)" }),
    h("div", { class: "wb-blk-panel wb-gal-llrail", text: "rail" }),
    h("div", { class: "wb-gal-llplace" }, el));
}

export function ub04(col) {
  col.append(
    cell("ub-04/rooms", "Default: the list open, the body scrolling", screenList({ selected: "Ada" })),
    cell("ub-04/places", "The same list on its Places tab: the Places group from its top, the body a live scroll; scrolling down reaches Harbor app and Atlas docs",
      screenList({ tab: "places" })),
    cell("ub-04/no-match", "Search with no match, the filter Held on", screenList({ query: "Dora", stateFilters: ["held"] })),
    cell("ub-04/long-name", "A long name cut with an ellipsis", screenList({ projects: [LONG, ...OTHERS] })),
    cell("ub-04/focus-back", "Focus-visible on Back to the city", mark(list(), ".wb-blk-ll-back")),
    cell("ub-04/link-places", "Rooms open, no match for \"board\" there, 4 matches in Places: the empty state is a link", screenList({ query: "board" })),
  );
  const focusTab = screenList({ tab: "places" });
  const focusRow = screenList();
  [...focusRow.querySelectorAll(".wb-blk-ll-row")].find((r) => r.textContent.startsWith("Ada")).classList.add("is-focus");
  tabOf(focusTab, "Places").classList.add("is-focus");
  col.append(
    cell("ub-04/focus-tab", "Focus-visible on the Places tab (the ring is the ordinary ring, 2 px, offset 2 px)", focusTab),
    cell("ub-04/loading", "Loading", screenList({ state: "loading", counters: { rooms: null, agents: null, working: null } })),
    cell("ub-04/focus-row", "Focus-visible on the Ada row", focusRow),
    cell("ub-04/link-rooms", "Places open, no match for \"Ada\" there, 1 match in Rooms: the same link the other way", screenList({ tab: "places", query: "Ada" })),
    cell("ub-04/no-match-places", "Places open, no match in either tab", screenList({ tab: "places", query: "Dora" })),
    cell("ub-04/world-open", "The list open: the full list at the left edge, with the agent rail in the column at the right edge", world()),
    cell("ub-04/world-hidden", "The list hidden: the rail stays in its column, the handle stands 6 px from the world's left edge, focus-visible on \"Show the list\"",
      world({ open: false })),
  );

  // the parts, each alone
  const parts = list();
  const tabsRooms = list().querySelector(".wb-blk-ll-tabs");
  const tabsPlaces = list({ tab: "places" }).querySelector(".wb-blk-ll-tabs");
  const tabsFocus = list().querySelector(".wb-blk-ll-tabs");
  tabOf(tabsFocus, "Places").classList.add("is-focus");
  const handles = h("div", { class: "wb-gal-llhandles" }, listHandle(true), listHandle(false));
  col.append(
    cell("ub-04/part-counters", "Counter buttons (icon and figure; the word is the accessible name and the tooltip)", h("div", { class: "wb-gal-w300" }, parts.querySelector(".wb-blk-ll-counters"))),
    cell("ub-04/part-toggles", "Filter toggles: off, and pressed", h("div", { class: "wb-blk-ll-filters" }, filterToggle("Working", false, none), filterToggle("Held", true, none))),
    cell("ub-04/part-area", "Area header with its count right after the name", h("div", { class: "wb-gal-w300" }, areaHeader("Engineering", 1))),
    cell("ub-04/part-row-waiting", "Agent row: waiting for you (amber avatar mark, amber count badge and amber text, no fill)", rowAlone(BRUNO, "Marketing")),
    cell("ub-04/part-row-idle", "Agent row: default, idle", rowAlone(CLARA, "Design")),
    cell("ub-04/part-row-hover", "Agent row: hover (the neutral fill of the selected row, the name underlined; the pointer is over the row, which is not open)",
      rowAlone(ADA, "Engineering", { cls: "is-hover" })),
    cell("ub-04/part-row-gone", "Agent row: an agent the configuration no longer lists, under its area: marked \"not in the configuration\", with its decision count (agents EDGE-5, decisions EDGE-2); no raised hand in the world",
      rowAlone({ name: "Clara", id: "clara", state: "idle", decisions: 1, inConfig: false }, "Design")),
    cell("ub-04/part-back", "Back to the city (Perfect UI link-style button, full width of the header, 36 px high)", h("div", { class: "wb-gal-w276" }, parts.querySelector(".wb-blk-ll-back"))),
    cell("ub-04/part-search", "Search field (Perfect UI input group, an addon and an input)", h("div", { class: "wb-gal-w300" }, parts.querySelector(".wb-blk-ll-search"))),
    cell("ub-04/part-project", "Project header: expanded, collapsed (the name and its chevron only, no fill)",
      h("div", { class: "wb-gal-w300" }, projectHeader(NORTHWIND, true, none), projectHeader(OTHERS[0], false, none))),
    cell("ub-04/part-place", "Place row", h("ul", { class: "pui-list wb-blk-rows wb-gal-w300" }, h("li", { class: "pui-list-item wb-blk-row-item" }, placeRow(PLACES[9], none)))),
    cell("ub-04/part-row-selected", "Agent row: selected (the drawer is open: neutral fill, aria-current)", rowAlone(ADA, "Engineering", { selected: true })),
    cell("ub-04/part-status", "Status squares: working, waiting for you, held (outline), idle, off",
      h("div", { class: "wb-gal-inline" }, statusSquare("working", "working"), statusSquare("waiting", "waiting for you"), statusSquare("held", "held"),
        statusSquare("idle", "idle"), statusSquare("off", "off"))),
    cell("ub-04/part-tabs", "List tabs: Rooms open, Places open, focus-visible on Places (Perfect UI link-style buttons with the site tab line)",
      h("div", { class: "wb-gal-w276 wb-gal-stack" }, tabsRooms, tabsPlaces, tabsFocus)),
    cell("ub-04/part-handles", "Panel handles: \"Hide the list\", \"Show the list\"", handles),
  );
}
