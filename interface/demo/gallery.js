// The blocks' gallery: every block in every state, built once as a function and drawn for the dark column and again for the light one.
// The page loads this module and nothing that reaches the network.

import { h } from "../js/dom.js";
import { icon } from "../js/frame/icons.js";
import { spinner, loadingLine } from "../js/blocks/spinner.js";
import { createTopBar } from "../js/blocks/topbar.js";
import { createSettings } from "../js/blocks/settings.js";
import { createInbox } from "../js/blocks/inbox.js";
import { createInboxButton } from "../js/blocks/inbox-button.js";
import { createWorldControls } from "../js/blocks/world-controls.js";
import { SCALE, TOPBAR, INBOX, LIVE_INBOX, LOOKS } from "./gallery-data.js";
import { ub04 } from "./gallery-left_list.js";
import { ub05 } from "./gallery-feed.js";
import { ub06 } from "./gallery-toasts.js";
import { ub07 } from "./gallery-follow_bar.js";
import { ub08 } from "./gallery-agent_drawer.js";
import { FORMS_DIALOGS_BLOCK } from "./gallery-forms_dialogs.js";
import { TABLES_TIMELINES } from "./gallery-tables_timelines.js";
import { ub11 } from "./gallery-world_pieces.js";
import { ub12 } from "./gallery-replay_tab.js";
import { ub13 } from "./gallery-guide_tour.js";
import { EDITOR_TOOLS } from "./gallery-editor_tools.js";
import { drawDecisionCard } from "./gallery-decision_card.js";
import { UB16 } from "./gallery-task_detail.js";
import { AUDIT_BLOCK } from "./gallery-audit.js";
import { PHONE_SHELL_BLOCK } from "./gallery-phone_shell.js";
import { UB20 } from "./gallery-demo_frame.js";
import { ub18 } from "./gallery-place_panels.js";
import { ub21 } from "./gallery-agent_rail.js";
import { WORLD_DRESS_BLOCK } from "./gallery-world_dress.js";
import { CITY_WORLD_ART_BLOCK } from "./gallery-world_pieces.js";

/** One state: a figure with its caption and the block inside an element of class wb-blk. */
function cell(state, caption, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": state }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: caption }));
}

function swatch(custom) {
  const node = h("span", { class: "wb-gal-swatch" });
  node.style.setProperty("--wb-gal-c", custom);
  return node;
}

function row(key, content, spec) {
  return h("div", { class: "wb-gal-row" }, h("span", { class: "wb-gal-key", text: key }), content, spec ? h("span", { class: "wb-gal-spec", text: spec }) : null);
}

function sample(entry) {
  if (entry.cls === "button") return h("button", { class: "pui-btn pui-outline pui-surface", type: "button", text: entry.sample });
  if (entry.cls === "badge") return h("span", { class: "pui-badge pui-soft pui-warn", text: entry.sample });
  return h("span", { class: entry.cls, text: entry.sample });
}

function ub00(col) {
  col.append(cell("ub-00/type", "Type roles: the sample, then the role's font, size, line height and weight",
    h("div", { class: "wb-gal-stack" }, ...SCALE.types.map((t) => row(t.role, sample(t), t.spec)))));

  const colourRows = SCALE.colours.map((c) => row(c.group, h("span", { class: "wb-gal-inline" }, swatch(`var(${c.prop})`), h("span", { class: "wb-blk-t-code", text: c.prop })), c.role));
  const contrastRows = SCALE.contrasts.map((c) => row("Contrast", h("span", { text: c.pair }), `${c.light} / ${c.dark}`));
  col.append(cell("ub-00/colour", "Colour: the library's tokens, the page's aliases and mixes, and the closed list",
    h("div", { class: "wb-gal-stack" }, ...colourRows, h("p", { class: "wb-blk-t-small wb-blk-t-muted", text: "Contrast pairs, light / dark:" }), ...contrastRows)));

  const bars = SCALE.gaps.map((g) => {
    const bar = h("span", { class: "wb-gal-bar" });
    bar.style.setProperty("--wb-gal-w", g);
    return row(g, bar);
  });
  const radii = SCALE.radii.map((r) => {
    const box = h("span", { class: "wb-gal-radius" });
    box.style.setProperty("--wb-gal-r", r.value);
    return row("Radius", box, r.label);
  });
  col.append(cell("ub-00/space", "Space and radii: unit 4; gaps 2, 4, 8, 12, 16; radii 10, 15, 20 and round",
    h("div", { class: "wb-gal-stack" }, ...bars, ...radii,
      row("Panel", h("div", { class: "wb-blk-panel wb-gal-box120" }), "1 px border, decorative; the one shadow"))));

  const still = spinner(16);
  still.classList.add("is-static");
  col.append(cell("ub-00/motion", "Motion: spinner 16 px, spinner 12 px (inside a button in place of a count), still under reduced motion",
    h("div", { class: "wb-gal-stack" },
      row("Spinner 16", spinner(16)), row("Spinner 12", spinner(12)), row("Still", still),
      h("div", { class: "wb-blk-panel wb-gal-w300" }, loadingLine("Loading the projects...")))));

  const spend = h("button", { class: "pui-btn pui-soft pui-success is-focus", type: "button", text: "Spend" });
  const answer = h("button", { class: "pui-btn pui-outline pui-surface is-focus", type: "button", text: "Answer" });
  col.append(cell("ub-00/focus", "Focus: the 2 px theme ring, 2 px off; list lines 2 px inside", h("div", { class: "wb-gal-inline wb-gal-pad" }, spend, answer)));
}


/** One bar, with the model of the gallery's data and the changes a state asks for; `open` clicks the part that opens a popover. */
function bar(changes, open) {
  const none = () => {};
  const top = createTopBar({ onSwap: none, onChoose: none, onAdd: none, onLeave: none, meterHref: () => "#", onInbox: none, onSettingsChange: none, onHelp: none, pairHref: "#", onForgetToken: none, outsideClose: false });
  top.set({
    projects: TOPBAR.projects, selected: TOPBAR.selected, credentials: TOPBAR.sets.default, live: TOPBAR.live, notLive: TOPBAR.notLive,
    inbox: { state: "ready", count: 4 }, inboxOpen: false, settings: TOPBAR.settings, ...changes,
  });
  if (open === "spend") top.el.querySelector(".wb-blk-spend-btn").click();
  if (open === "list") top.el.querySelector(".wb-blk-name-btn").click();
  return top.el;
}

function barCell(state, caption, { changes = {}, open = null, width = "wb-gal-w1248", room = false } = {}) {
  const host = h("div", { class: room ? `${width} wb-gal-room` : width }, bar(changes, open));
  return cell(state, caption, host);
}

function settingsCell(state, caption, changes) {
  const popover = createSettings({ onChange: () => {}, pairHref: "#", onForgetToken: () => {} });
  popover.set({ ...TOPBAR.settings, ...changes });
  popover.el.hidden = false;
  popover.el.classList.add("wb-gal-static");
  return cell(state, caption, h("div", { class: "wb-gal-w320" }, popover.el));
}

function ub01(col) {
  const one = (id) => ({ projects: TOPBAR.projects.filter((p) => p.id === id) });
  const withSet = (name) => ({ credentials: TOPBAR.sets[name] });
  col.append(
    barCell("ub-01/default", "Default: three projects, four decisions waiting, spend today in the green tint"),
    barCell("ub-01/spend-open", "Spend popover open: one meter row per credential, the live figures with their gauge and the runs not counted live", { open: "spend", room: true }),
    barCell("ub-01/one-project", "One project: the name button alone, no swap button", { changes: one("northwind-site") }),
    barCell("ub-01/long-name", "A long project name: cut with an ellipsis at 18rem, whole in its tooltip",
      { changes: { projects: [{ id: "northwind-site", name: TOPBAR.longName }] } }),
    barCell("ub-01/nothing-waits", "Nothing waiting: the plain inbox icon, no badge, still enabled", { changes: { inbox: { state: "ready", count: 0 } } }),
    barCell("ub-01/inbox-loading", "Inbox loading: a thin ring arc at the icon corner, no count", { changes: { inbox: { state: "loading", count: 0 } } }),
    barCell("ub-01/inbox-one", "One decision waiting", { changes: { inbox: { state: "ready", count: 1 } } }),
    barCell("ub-01/inbox-open", "The inbox open (the drawer is UB-02)", { changes: { inboxOpen: true } }),
    barCell("ub-01/spend-warn", "Spend at warn (80% or more of a limit): amber tint, warning icon", { changes: withSet("warn") }),
    barCell("ub-01/spend-error", "Spend at error (100% or a limit of 0): red tint, popover open", { changes: withSet("error"), open: "spend", room: true }),
    barCell("ub-01/spend-unknown", "Spend unknown: muted tint, the question icon, a dashed track", { changes: withSet("unknown") }),
    barCell("ub-01/spend-reserved", "Open, with a reserved segment", { changes: withSet("reserved"), open: "spend", room: true }),
    barCell("ub-01/list-open", "The projects list open", { open: "list", room: true }),
  );
  const focused = bar({}, null);
  focused.querySelector(".pui-group-row").children[1].classList.add("is-focus"); // the swap button, second in the switcher's group
  col.append(
    cell("ub-01/focus-swap", "Focus-visible on Go to the next project", h("div", { class: "wb-gal-w1248" }, focused)),
    barCell("ub-01/narrow", "At 900 px wide (868 px between the gutters): nothing wraps and nothing hides", { width: "wb-gal-w868" }),
    settingsCell("ub-01/settings-default", "Settings: dark, important, automatic, sound off, seasons and holidays on", {}),
    settingsCell("ub-01/settings-refused", "Settings, storage refused: the choices hold for the page load only", { storage: "refused" }),
    settingsCell("ub-01/settings-lan", "Settings on a LAN page: pairing is asked on the computer", { lan: true }),
    settingsCell("ub-01/settings-disabled", "Settings with its controls disabled", { disabled: true }),
  );
}


/** One drawer at the height of the canvas's panel (796 px: 900 - 56 - 3 x 16). */
function drawer(model) {
  const none = () => {};
  const inbox = createInbox({ onClose: none, onOpenItem: none, onAnswer: none, onRetry: none, agentHref: () => "#", agentLook: (agent) => LOOKS[agent] });
  inbox.set({ chosen: INBOX.chosen, now: new Date(INBOX.now), items: [], ...model });
  inbox.el.classList.add("wb-gal-h796");
  return inbox.el;
}

function ub02(col) {
  const button = createInboxButton({ onOpen: () => {} });
  button.set({ state: "ready", count: 4 });
  button.setExpanded(true);
  const standin = h("div", { class: "wb-blk wb-blk-panel wb-gal-standin" }, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "top bar, inbox" }), button.el);
  col.append(
    cell("ub-02/default", "Default: opened from the inbox icon", h("div", { class: "wb-gal-w380 wb-gal-stack" }, standin, drawer({ state: "ready", items: INBOX.items }))),
    cell("ub-02/empty", "Empty: nothing waits (the icon stays enabled at 0; the drawer stays open if the count drops to 0 while it is open)", h("div", { class: "wb-gal-w380" }, drawer({ state: "ready", items: [] }))),
    cell("ub-02/loading", "Loading: a spinner and one line, before the first read answers", h("div", { class: "wb-gal-w380" }, drawer({ state: "loading" }))),
    cell("ub-02/error", "Error: the decisions could not be read, with Try again (copy approved by the maintainer 2026-12-01)", h("div", { class: "wb-gal-w380" }, drawer({ state: "error" }))),
  );
}


/**
 * One world area of the canvas's frame (784 x 416): the stand-in ground where the building is drawn, the stack in the column at its right edge and, with
 * `drawer`, the 380 px drawer stand-in opening 8 px left of the column. `focus` marks a button with the still focus ring; `tip` shows the edit control's tooltip.
 */
function world({ canEdit = true, drawer = false, focus = null, tip = false } = {}) {
  const none = () => {};
  const controls = createWorldControls({ onZoomOut: none, onZoomIn: none, onFit: none, onEdit: none });
  controls.set({ canEdit });
  if (focus) [...controls.el.children].find((b) => b.getAttribute("aria-label") === focus).classList.add("is-focus");
  if (tip) controls.el.querySelector(".wb-blk-wtip").hidden = false;
  return h("div", { class: "wb-gal-world" }, drawer ? h("div", { class: "wb-gal-wdrawer", text: "drawer, 380 px" }) : null, controls.el);
}

function ub03(col) {
  col.append(
    cell("ub-03/default", "Default: the vertical stack in the column at the right edge: zoom out, zoom in, fit, then \"Edit the office\" as a pencil icon, last", world()),
    cell("ub-03/focus-zoom-in", "Focus-visible on \"Zoom in\" (keyboard)", world({ focus: "Zoom in" })),
    cell("ub-03/no-layout-write", "Without layout-write: the edit button is not drawn, nothing says so", world({ canEdit: false })),
    cell("ub-03/drawer-open", "A 380 px drawer open: the drawer opens 8 px left of the column and never under it; the stack stays in its column and does not move", world({ drawer: true })),
    cell("ub-03/drawer-focus", "The stack in its column beside the drawer: focus-visible on \"Zoom in\" (keyboard)", world({ drawer: true, focus: "Zoom in" })),
    cell("ub-03/drawer-edit-tip", "The stack in its column beside the drawer: \"Edit the office\", focused by keyboard or hovered, shows the library's tooltip to its left",
      world({ drawer: true, focus: "Edit the office", tip: true })),
  );
}


/**
 * The live section: the top bar and the inbox drawer wired together with the gallery's fictional data, in memory. All the wiring is here, through the blocks'
 * handlers; the blocks reach nothing. `section` holds the heading row; the stage is added under it.
 */
export function buildLive(section) {
  const copy = () => LIVE_INBOX.items.map((item) => ({ ...item }));
  const state = {
    items: copy(), openId: undefined, drawerOpen: false, projectIndex: 0, settings: { ...TOPBAR.settings }, note: "Nothing done yet.",
  };
  const now = new Date(LIVE_INBOX.now);
  const noteEl = h("p", { class: "wb-gal-live-note", role: "status", text: state.note });
  const say = (text) => { state.note = text; noteEl.textContent = text; };

  const top = createTopBar({
    onSwap: () => { state.projectIndex = (state.projectIndex + 1) % TOPBAR.projects.length; say(`Swap: ${TOPBAR.projects[state.projectIndex].name}.`); render(); },
    onChoose: (id) => { state.projectIndex = Math.max(0, TOPBAR.projects.findIndex((p) => p.id === id)); say(`Chose ${TOPBAR.projects[state.projectIndex].name}.`); render(); },
    onAdd: () => say("Add a project: the screen would ask for the folder."),
    onLeave: () => say("Leave this project: the screen would ask first."),
    meterHref: () => "#",
    onInbox: () => { if (state.drawerOpen) closeDrawer(false); else openDrawer(); },
    onSettingsChange: (key, value) => { state.settings = { ...state.settings, [key]: value }; say(`Setting ${key}: ${value}.`); render(); },
    onHelp: () => say("Help: the setup guide would open."),
    pairHref: "#",
    onForgetToken: () => say("Forget the token: the screen would ask first."),
    inboxControls: "wb-live-inbox",
  });

  const inbox = createInbox({
    onClose: () => closeDrawer(true),
    onOpenItem: (id) => { state.openId = id; renderDrawer(); },
    onCollapse: () => { state.openId = null; renderDrawer(); },
    onAnswer: (id, value) => {
      state.items = state.items.filter((item) => item.id !== id);
      state.openId = null;
      say(`Decision ${id}: ${value}.`);
      render();
    },
    onRetry: () => {},
    agentHref: () => "#",
    agentLook: (agent) => LOOKS[agent],
    id: "wb-live-inbox",
  });
  const drawerBox = h("div", { class: "wb-gal-live-drawer wb-gal-w380", hidden: true }, inbox.el);
  inbox.el.classList.add("wb-gal-h560");

  const reset = h("button", { class: "pui-btn pui-outline pui-surface", type: "button", text: "Reset" });
  reset.addEventListener("click", () => { state.items = copy(); state.openId = undefined; say("Reset: the four decisions are back."); render(); });
  const stage = h("div", { class: "wb-gal-live-stage wb-gal-dark" }, top.el, h("div", { class: "wb-gal-live-tools" }, reset, noteEl), h("div", { class: "wb-gal-live-body" }, drawerBox));

  const light = h("button", { class: "pui-btn pui-outline pui-surface", type: "button", "aria-pressed": "false", text: "Light" });
  light.addEventListener("click", () => {
    const on = light.getAttribute("aria-pressed") !== "true";
    light.setAttribute("aria-pressed", String(on));
    stage.classList.toggle("wb-gal-dark", !on);
    stage.classList.toggle("wb-gal-light", on);
  });
  (section.querySelector(".wb-gal-live-head") || section).append(light);

  function renderDrawer() {
    const had = inbox.el.contains(document.activeElement);
    inbox.set({ state: "ready", items: state.items, chosen: TOPBAR.projects[state.projectIndex].id, now, expandedId: state.openId });
    // the drawer is redrawn: a focus that was inside it goes back to its first control instead of being lost
    if (had && !inbox.el.contains(document.activeElement)) inbox.el.querySelector(".wb-blk-icon-sm").focus({ preventScroll: true });
  }
  function render() {
    top.set({
      projects: TOPBAR.projects, selected: TOPBAR.projects[state.projectIndex].id, credentials: TOPBAR.sets.default, live: TOPBAR.live, notLive: TOPBAR.notLive,
      inbox: { state: "ready", count: state.items.length }, inboxOpen: state.drawerOpen, settings: state.settings,
    });
    renderDrawer();
  }
  function openDrawer() {
    state.drawerOpen = true;
    top.closePopovers();
    drawerBox.hidden = false;
    render();
    inbox.el.querySelector(".wb-blk-icon-sm").focus({ preventScroll: true });
  }
  /** Close the drawer; `back` puts the focus on the inbox button, as the docs say (a click on the button itself keeps it there). */
  function closeDrawer(back) {
    state.drawerOpen = false;
    drawerBox.hidden = true;
    render();
    if (back) top.el.querySelector(".wb-blk-inbox").focus({ preventScroll: true });
  }

  section.append(stage);
  render();
  return { top, inbox, stage, state };
}

/** The blocks of the gallery, in order; a later block adds its entry here. */
const BLOCKS = [
  { id: "ub-00", title: "UB-00 · The scale", draw: ub00 },
  { id: "ub-01", title: "UB-01 · The top bar", draw: ub01 },
  { id: "ub-02", title: "UB-02 · Inbox", draw: ub02 },
  { id: "ub-03", title: "UB-03 · World controls", draw: ub03 },
  { id: "ub-04", title: "UB-04 · Left list", draw: ub04 },
  { id: "ub-05", title: "UB-05 · Feed", draw: ub05 },
  { id: "ub-06", title: "UB-06 · Toasts", draw: ub06 },
  { id: "ub-07", title: "UB-07 · Follow bar", draw: ub07 },
  { id: "ub-08", title: "UB-08 · Agent drawer", draw: ub08 },
  FORMS_DIALOGS_BLOCK,
  TABLES_TIMELINES,
  { id: "ub-11", title: "UB-11 · World pieces", draw: ub11 },
  { id: "ub-12", title: "UB-12 · Replay tab", draw: ub12 },
  { id: "ub-13", title: "UB-13 · Guide and tour", draw: ub13 },
  EDITOR_TOOLS,
  { id: "ub-15", title: "UB-15 · Decision card", draw: (col) => drawDecisionCard(col, cell) },
  UB16,
  AUDIT_BLOCK,
  { id: "ub-18", title: "UB-18 · Place panels", draw: ub18 },
  PHONE_SHELL_BLOCK,
  UB20,
  { id: "ub-21", title: "UB-21 · Agent rail", draw: ub21 },
  WORLD_DRESS_BLOCK,
  CITY_WORLD_ART_BLOCK,
];

export const BLOCK_IDS = Object.freeze(BLOCKS.map((b) => b.id));

/** Draw the gallery's blocks into `root`; with `only`, those of these ids (a block's own test needs no other: UB-32 alone paints for half a minute). */
export function buildGallery(root, only = BLOCK_IDS) {
  for (const block of BLOCKS.filter((b) => only.includes(b.id))) {
    const cols = h("div", { class: "wb-gal-cols" });
    for (const [cls, label] of [["wb-gal-dark", "Dark · the default"], ["wb-gal-light", "Light"]]) {
      const col = h("div", { class: `wb-gal-col ${cls}` }, h("p", { class: "wb-gal-col-label", text: label }));
      block.draw(col);
      cols.append(col);
    }
    root.append(h("section", { class: "wb-gal-block", id: block.id }, h("h2", { text: block.title }), cols));
  }
}

const host = document.querySelector("#gallery");
if (host) buildGallery(host);
const live = document.querySelector("#live");
if (live) buildLive(live);
