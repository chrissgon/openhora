// The gallery's section of the agent rail (UB-21, UB-21b): its fictional data and every state the boards draw, built once as a function and drawn for the
// dark column and again for the light one. The other parts of a frame (the left list, the drawer, the sheet, the zoom buttons of the phone) are labelled
// stand-ins; the floating world group under the rail is the UB-03 block. The Reception's owl bust is not in the repository, so its avatar is the empty slot.

import { h } from "../js/dom.js";
import { icon } from "../js/frame/icons.js";
import { createAgentRail } from "../js/blocks/agent-rail.js";
import { createWorldControls } from "../js/blocks/world-controls.js";
import { LOOKS } from "./gallery-data.js";

const PROJECT = "Northwind site";
const PROJECT_ID = "northwind-site";

/** The four agents of the boards, in the left list's order: the Reception, then Engineering, Marketing and Design. */
const ADA = { id: "ada", room: "engineering", area: "Engineering", state: "working", task: { id: 12, number: 12, title: "Write the pricing page" },
  step: { icon: "pencil", word: "writing", target: "site/pricing.html" }, moreTasks: 1, decisions: 1 };
const FOUR = [
  { id: "reception", room: "reception", state: "idle" },
  ADA,
  { id: "bruno", room: "marketing", area: "Marketing", state: "waiting", decisions: 1 },
  { id: "clara", room: "design", area: "Design", state: "idle" },
];
const ADA_LONG = { ...ADA, task: { id: 18, number: 18, title: "Add the frequently asked questions, the plans comparison and the annual discount note to the pricing page" },
  step: { icon: "circle-check", word: "running a check", target: 'npm run test:e2e -- --project=pricing --grep "annual discount note" --reporter=li' } };

/** About 30 agents: the Reception and 30 rooms, named by their rooms; the busts repeat the three figures. */
const ROOMS = [
  ["sales", "idle"], ["support", "working"], ["finance", "idle"], ["legal", "idle"], ["research", "idle"], ["operations", "idle"], ["data", "working"],
  ["security", "held"], ["quality", "idle"], ["content", "idle"], ["community", "idle"], ["partners", "working"], ["hiring", "queued"], ["training", "idle"],
  ["docs", "idle"], ["mobile", "idle"], ["platform", "working"], ["billing", "idle"], ["growth", "idle"], ["localization", "idle"], ["accessibility", "off"],
  ["infrastructure", "working"], ["analytics", "idle"], ["brand", "idle"], ["events", "idle"], ["procurement", "idle"], ["compliance", "working"],
];
const FIGURES = ["ada", "bruno", "clara"];
const MANY = [...FOUR, ...ROOMS.map(([id, state]) => ({ id, room: id, state }))];
// the figure each agent repeats
const FIGURE_OF = { ada: "ada", bruno: "bruno", clara: "clara" };
ROOMS.forEach(([id], i) => { FIGURE_OF[id] = FIGURES[i % 3]; });

const none = () => {};

/** One rail with the gallery's data; `show` opens a card at once, `hover` and `focus` put the still stand-ins on an avatar named by its tooltip. */
function rail({ agents = FOUR, accepted = true, statesRead = true, selected = null, layout = "column", touch = false, show = null, hover = null, focus = null, linkFocus = false, areaBottom } = {}) {
  const r = createAgentRail({
    onOpen: none, layout, touch, areaBottom,
    agentHref: (id) => `#/p/${PROJECT_ID}/agent/${id}`,
    taskHref: (task) => `#/p/${PROJECT_ID}/task/${task.id}`,
    agentLook: (id) => LOOKS[FIGURE_OF[id]],
  });
  r.set({ project: PROJECT, agents, accepted, statesRead, selected });
  const named = (name) => [...r.el.querySelectorAll(".wb-blk-rail-btn")].find((b) => b.getAttribute("title") === name);
  if (hover) named(hover).classList.add("is-hover");
  if (focus) named(focus).classList.add("is-focus");
  if (show) r.showCard(show);
  if (linkFocus) r.el.querySelector(".wb-blk-rail-card-link").classList.add("is-focus");
  return r;
}

function cell(state, caption, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": state }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: caption }));
}

/** The rail drawn alone at the cell's right edge with room for its card to its left. */
function pair(r, tight = false) {
  return h("div", { class: tight ? "wb-gal-rail-pair is-tight" : "wb-gal-rail-pair" }, r.el);
}

/** A computer frame's world: the rail at the top of the column at the right edge, the world group (UB-03) at its foot, the list and the drawer as stand-ins. */
function world(r, { list = true, drawer = false } = {}) {
  r.el.classList.add("is-placed");
  const controls = createWorldControls({ onZoomOut: none, onZoomIn: none, onFit: none, onEdit: none });
  controls.set({ canEdit: true });
  return h("div", { class: "wb-gal-rworld" },
    list ? h("div", { class: "wb-gal-rlist", text: "left list, 300 px" }) : null,
    drawer ? h("div", { class: "wb-gal-rdrawer", text: "Ada's agent drawer, 380 px" }) : null,
    r.el, controls.el);
}

/** A phone frame: the world, the row 8 px left of the world controls (zoom out, zoom in, fit), 16 px above the sheet; `sheet` is "collapsed", "half" or "full". */
function phone({ agents = FOUR, selected = null, sheet = "collapsed", list = false } = {}) {
  const frame = h("div", { class: `wb-gal-phone is-${sheet}` });
  if (list) frame.append(h("div", { class: "wb-gal-plist", text: "list drawer" }));
  if (sheet !== "full") {
    const r = rail({ agents, selected, layout: "row" });
    r.el.classList.add("wb-gal-prow");
    const zoom = h("div", { class: "pui-group-row wb-gal-pzoom" },
      h("button", { class: "pui-btn pui-outline pui-surface wb-blk-icon-btn", type: "button", "aria-label": "Zoom out", title: "Zoom out" }, icon("zoom-out", 16)),
      h("button", { class: "pui-btn pui-outline pui-surface wb-blk-icon-btn", type: "button", "aria-label": "Zoom in", title: "Zoom in" }, icon("zoom-in", 16)),
      h("button", { class: "pui-btn pui-outline pui-surface wb-blk-icon-btn", type: "button", "aria-label": "Fit the world", title: "Fit the world" }, icon("maximize", 16)));
    frame.append(r.el, zoom);
  }
  const words = { collapsed: "sheet, collapsed", half: "Ada's agent drawer, the sheet at half", full: "Ada's agent drawer, the sheet at full" };
  frame.append(h("div", { class: "wb-gal-psheet", text: words[sheet] }));
  return frame;
}

export function ub21(col) {
  // the rail alone
  col.append(
    cell("ub-21/default", "Default, Northwind site: the four agents in the left list’s order (the Reception, then Engineering, Marketing and Design, the configuration’s order), a thin rule between rooms; each avatar is the free-standing 30 px bust in a 36 px button with its 8 px state mark. The rail is 46 px wide and as tall as its avatars, up to its maximum", rail().el),
    cell("ub-21/not-accepted", "The project’s configuration is not accepted: every mark takes the outline warn style and each avatar is named “<name>, not accepted”; the order stays", rail({ accepted: false }).el),
    cell("ub-21/states-not-read", "The agents are read but their states are not yet: each mark is the muted outline, named “<name>, state not read yet”. Until the agents themselves are read the rail is not drawn", rail({ statesRead: false }).el),
    cell("ub-21/max", "About 30 agents (the Reception and 30 rooms): the rail at its maximum height on the computer, 566 px on the 900 px screen (from under the top bar to 8 px above the floating world group, which stands 82 px above the screen’s foot); it scrolls inside with the thin bar and opens at the top, so the soft fade stands at its foot, the edge that has more. The busts repeat the three exported figures", h("div", { class: "wb-gal-rail-max" }, rail({ agents: MANY }).el)),
    cell("ub-21/max-live", "The same rail at its maximum, a live scroll: it opens at its top with the fade at its foot; scrolled to its middle, a fade stands at both edges, since both have more. No scroll position is drawn (block rule 65). Nothing animates, so reduced motion changes nothing", h("div", { class: "wb-gal-rail-max" }, rail({ agents: MANY }).el)),
    cell("ub-21/phone-row", "On the phone: the rail is a row, as tall as the zoom buttons it stands beside (36 px, the border included) and as wide as its avatars, 155 px for four: the 36 px button of each avatar, the thin vertical rule between rooms, in the left list’s order from left to right. Its touch area is a 44 px invisible hit area", h("div", { class: "wb-gal-row-max" }, rail({ layout: "row" }).el)),
    cell("ub-21/phone-row-max", "On the phone, about 30 agents: the same row at its maximum width, 244 px (the space left of the zoom buttons and fit in a 390 px frame, about 6 avatars), a live sideways scroll that opens at its start, the fade at its far end; scrolled to its middle, a fade stands at both ends, since both have more. Past that it shows its thin scroll bar in a track under the avatars, the avatars staying level with the zoom buttons; live, it opens at its start and scrolls sideways inside", h("div", { class: "wb-gal-row-max" }, rail({ agents: MANY, layout: "row" }).el)),
  );
  // an avatar's states alone
  const ada = [ADA], bruno = [FOUR[2]];
  const clara = (state) => [{ ...FOUR[3], state }];
  col.append(
    cell("ub-21/avatar-default", "Default: no fill", rail({ agents: ada }).el),
    cell("ub-21/avatar-working", "Working: the success square; named “Ada, working”", rail({ agents: ada }).el),
    cell("ub-21/avatar-hover", "Hover: the sunken fill; the mark’s ring follows the fill; the card opens after about 300 ms", rail({ agents: ada, hover: "Ada" }).el),
    cell("ub-21/avatar-waiting", "Waiting for you: the solid warn square; named “Bruno, waiting for you”", rail({ agents: bruno }).el),
    cell("ub-21/avatar-focus", "Focus-visible: the ordinary ring, 2 px, 2 px off; the card opens at once", rail({ agents: ada, focus: "Ada" }).el),
    cell("ub-21/avatar-held", "Held: the outline warn square; named “Clara, held”", rail({ agents: clara("held") }).el),
    cell("ub-21/avatar-selected", "Selected: Ada’s drawer is open, so her avatar takes the open-control tint (aria-expanded)", rail({ agents: ada, selected: "ada" }).el),
    cell("ub-21/avatar-queued", "Queued: the muted square; named “Clara, queued”", rail({ agents: clara("queued") }).el),
    cell("ub-21/avatar-selected-focus", "Selected with keyboard focus: the tint and the ring", rail({ agents: ada, selected: "ada", focus: "Ada" }).el),
    cell("ub-21/avatar-idle", "Idle: the muted square; named “Clara, idle”", rail({ agents: clara("idle") }).el),
    cell("ub-21/avatar-selected-hover", "Hover on the selected avatar: the tint stays", rail({ agents: ada, selected: "ada", hover: "Ada" }).el),
    cell("ub-21/avatar-off", "Off: the muted square; named “Clara, off”", rail({ agents: clara("off") }).el),
    cell("ub-21/avatar-touch", "Phone: the same 36 px button; its touch area is a 44 px invisible hit area, never a visible box", rail({ agents: ada, touch: true }).el),
    cell("ub-21/avatar-not-accepted", "Not accepted (the project’s): the outline warn square; named “Ada, not accepted”", rail({ agents: ada, accepted: false }).el),
    cell("ub-21/avatar-not-read", "State not read yet: the muted outline; named “Ada, state not read yet”", rail({ agents: ada, statesRead: false }).el),
  );
  // the hover card alone
  col.append(
    cell("ub-21/card-ada", "Ada, working: name (the name link opens her drawer, as a click on the avatar does), area and state; the current task, the task of her newest step, as “#12 · Write the pricing page”; the step in progress, its kind’s icon and word and its target in mono, as the list’s activity line; “1 more task running” when more than one runs; the decisions waiting from her with the amber count; then “Open the task”, which opens the task detail (block 16) Her avatar (20 px) stands just before the name.", pair(rail({ show: "ada", hover: "Ada" }))),
    cell("ub-21/card-long", "Long text: the task title wraps whole on as many lines as it needs, and the target the runtime cut at 80 characters wraps whole in mono; the card keeps its 280 px", pair(rail({ agents: [FOUR[0], ADA_LONG, FOUR[2], FOUR[3]], show: "ada", hover: "Ada" }))),
    cell("ub-21/card-bruno", "Bruno, waiting for you, with no task running: “No task right now” and his one decision waiting; no link, since no task runs", pair(rail({ show: "bruno", hover: "Bruno" }))),
    cell("ub-21/card-keyboard", "Keyboard: the arrow keys moved the focus to Bruno, so his card opens at once beside him; Escape closes it and leaves the focus on Bruno", pair(rail({ show: "bruno", focus: "Bruno" }))),
    cell("ub-21/card-flipped", "An avatar near the rail’s foot: the card would leave the free area, so its foot is aligned with the avatar’s foot instead, the pointer still at the avatar", pair(rail({ show: "clara", hover: "Clara" }), true)),
    cell("ub-21/card-idle", "Clara, idle: the idle variant, “No task right now”, and no link", pair(rail({ show: "clara", hover: "Clara", areaBottom: () => Infinity }))),
    cell("ub-21/card-tab", "Tab from the focused avatar moves into its card: the focus on “Open the task”; Shift+Tab goes back to the avatar, Enter opens the task", pair(rail({ show: "ada", linkFocus: true }))),
  );
  // in place on a computer (the world group is UB-03's block; the list and the drawer are stand-ins)
  col.append(
    cell("ub-21/place-default", "SCREEN-3 on a computer at 1280 px, the default: the rail stands at the screen’s right edge, 16 px from it, its top level with the list’s top and the panels’, under the top bar, with the floating world group at the column’s foot; the left list stands at the left edge, 16 px from it (its full markup: Back to the city, the counters, the tabs, the search and the filters), so the rail never covers it. The rail shows only the agents of the project shown, in the list’s order; its foot stands far above the feed’s line, its maximum", world(rail())),
    cell("ub-21/place-hover", "Hover on Bruno: after about 300 ms his card opens to the rail’s left, 8 px from it, aligned with his avatar, over the list; it stays while the pointer is on it, so a link in it can be pressed, and closes when the pointer leaves both, or with Escape. No other panel moves", world(rail({ show: "bruno", hover: "Bruno" }))),
    cell("ub-21/place-keyboard", "Keyboard: Tab reaches the rail as one stop (the Reception first, or the avatar last focused), the down arrow moves to Ada and her card opens at once; the list’s Ada row is not selected, since no drawer is open", world(rail({ show: "ada", focus: "Ada" }))),
    cell("ub-21/place-drawer", "Enter on Ada (or a click): her agent drawer (block 8) opens in the right drawer at #/p/<id>/agent/ada; her avatar takes the open-control tint and keeps the focus, her list row takes the selected fill, and the card closes, since the drawer now holds her detail; the drawer opens 8 px left of the column, which does not move", world(rail({ selected: "ada", focus: "Ada" }), { drawer: true })),
    cell("ub-21/place-many", "About 30 agents, the list hidden with [ (or its handle): the rail stays in its column; it is at its maximum, from under the top bar to 8 px above the floating world group, and scrolls inside with its thin bar and the fade at its foot; the list’s handle stands 6 px from the world’s left edge. The busts repeat the three exported figures", world(rail({ agents: MANY }), { list: false })),
  );
  // in place on the phone (the sheet, the zoom buttons and the list drawer are stand-ins)
  col.append(
    cell("ub-21/phone-default", "SCREEN-26, the phone, the default: the rail is a row at the foot of the world, level with the zoom buttons and 8 px left of them, 16 px above the sheet’s top edge; it is as tall as the zoom buttons (36 px) and as wide as its four avatars. Each avatar keeps the 36 px button, its touch area a 44 px invisible hit area. There is no hover on touch, so no card: a tap opens the agent’s sheet, whose Now tab carries the task", phone()),
    cell("ub-21/phone-many", "About 30 agents on the phone: the row keeps its height and takes the space left of the zoom buttons and fit (about 6 avatars, never closer than 16 px to the left edge), then scrolls sideways inside with the fade at its right end and its thin bar under the avatars", phone({ agents: MANY })),
    cell("ub-21/phone-tap", "A tap on Ada: the agent drawer opens as the sheet at half (UB-19’s sheet, copied unchanged) and her avatar takes the open-control tint; the row and the zoom buttons rise with the sheet, still 16 px above its top edge, and keep their size", phone({ selected: "ada", sheet: "half" })),
    cell("ub-21/phone-full", "The sheet at full: the world is inert and what floats over it hides (phone REQ-14), so the row hides with the zoom buttons and the toasts, and no row or zoom button is drawn here; they come back when the sheet leaves full, and an agent is then switched from the list. The sheet is Ada’s agent drawer at full (UB-19’s sheet, copied unchanged)", phone({ selected: "ada", sheet: "full" })),
    cell("ub-21/phone-list", "The list button: the list opens as the drawer 8 px from both side edges, from under the icon bar (it covers the spend-today button), and its foot stops 8 px above the row’s top, so the row and the zoom buttons stay visible and usable", phone({ list: true })),
  );
}
