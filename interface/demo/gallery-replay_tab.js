// The gallery's section for UB-12, the replay tab: its fictional data (the Northwind site's day, the Atlas docs project of 12 agents) and every state the
// three boards draw, built once as a function and drawn for the dark column and again for the light one. gallery.js imports ub12 and calls it.
// The feed panel that holds the tab (its card, its header line, the Feed and Team tabs, the pill and the marquee) is UB-05's: the stand-ins here only
// place the block as the boards do.

import { h } from "../js/dom.js";
import { createReplayBody, playButton, stepGroup } from "../js/blocks/replay-body.js";
import { createTimeBar, setDisabled } from "../js/blocks/time-bar.js";
import { createAgentsFilter } from "../js/blocks/agents-filter.js";
import { createMiniPlayer, progressLine } from "../js/blocks/mini-player.js";
import { createReplayTab, replayBadge, replayTint } from "../js/blocks/replay-tab.js";
import { mostActive } from "../js/blocks/replay-model.js";
import { LOOKS } from "./gallery-data.js";

// --- the data: minutes from the day's start (09:30 is 570); one column of the chart per 5 minutes ------------------------------------

const TODAY = 960;        // today, 16:00 now
const YESTERDAY = 1440;   // a whole day

const task = (id, n, title, from, to) => ({ id, n, title, from, to });
const working = (from, to) => ({ state: "working", from, to });
const waiting = (from, to) => ({ state: "waiting", from, to });

/** The Northwind site's three agents, today (to 16:00) or yesterday (to 24:00); `cut` drops what lies before a stretch not recorded from midnight. */
function northwind(end, cut = 0) {
  const ada = end === TODAY ? 960 : 1050, bruno = end === TODAY ? 960 : 1020, clara = end === TODAY ? 960 : 1050;
  return [
    { agent: "Ada", stretches: [working(Math.max(390, cut), 730), working(800, ada)],
      tasks: [task("t-0411", 11, "Set up the page layout", Math.max(390, cut), 520), task("t-0412", 12, "Build the pricing page", 520, 730), task("t-0415", 15, "Update the guides", 800, ada)] },
    { agent: "Bruno", stretches: [working(510, 560), waiting(560, 730), working(820, bruno)],
      tasks: [task("t-0413", 13, "Write the launch post", 510, 730), task("t-0416", 16, "Plan the newsletter", 820, bruno)] },
    { agent: "Clara", stretches: [working(570, 640), waiting(640, 710), working(820, clara)],
      tasks: [task("t-0417", 17, "Design the pricing cards", 570, 710), task("t-0418", 18, "Review the icon set", 820, 900), task("t-0419", 19, "Export the logo files", 900, clara)] },
  ];
}

/** The Atlas docs project: 12 agents; only three busts exist, so the others reuse Ada's, Bruno's and Clara's. */
const ATLAS = [
  { agent: "Ada", stretches: [working(390, 730), working(800, 960)],
    tasks: [task("t-0521", 21, "Write the API overview", 390, 610), task("t-0522", 22, "Fix the broken links", 610, 730), task("t-0523", 23, "Update the quickstart", 800, 960)] },
  { agent: "Bruno", stretches: [working(510, 560), waiting(560, 730), working(820, 960)],
    tasks: [task("t-0524", 24, "Draft the release notes", 510, 730), task("t-0525", 25, "Plan the changelog page", 820, 960)] },
  { agent: "Clara", stretches: [working(570, 640), waiting(640, 710), working(820, 960)],
    tasks: [task("t-0526", 26, "Design the docs home", 570, 710), task("t-0527", 27, "Review the icon set", 820, 960)] },
  { agent: "Dario", stretches: [working(600, 660)], tasks: [] },
  { agent: "Elena", stretches: [working(600, 720), waiting(720, 780)], tasks: [task("t-0530", 30, "Translate the quickstart", 600, 780)] },
  { agent: "Farid", stretches: [working(700, 760)], tasks: [] },
  { agent: "Gina", stretches: [working(800, 830)], tasks: [] },
  { agent: "Hugo", stretches: [working(840, 900)], tasks: [] },
  { agent: "Iris", stretches: [working(900, 930)], tasks: [] },
  { agent: "Jonas", stretches: [working(720, 840), waiting(840, 900)], tasks: [task("t-0533", 33, "Audit the search page", 720, 900)] },
  { agent: "Kira", stretches: [working(610, 640)], tasks: [] },
  { agent: "Lena", stretches: [working(650, 700)], tasks: [] },
];
const ATLAS_NAMES = ATLAS.map((l) => l.agent);

const BUSTS = { Ada: "ada", Bruno: "bruno", Clara: "clara", Dario: "ada", Elena: "bruno", Farid: "clara", Gina: "ada", Hugo: "bruno", Iris: "clara", Jonas: "ada", Kira: "bruno", Lena: "clara" };
const agentLook = (agent) => LOOKS[BUSTS[agent]];
const taskHref = (t) => `#/p/northwind/task/${t.id}`;
const none = () => {};

const READY = { status: "ready", playback: "playing", day: "today", speed: 180, span: TODAY, minute: 570, gaps: [] };
const today = (extra = {}) => ({ ...READY, lanes: northwind(TODAY), ...extra });
const yesterday = (extra = {}) => ({ ...READY, day: "yesterday", span: YESTERDAY, lanes: northwind(YESTERDAY), ...extra });
const GAP = [{ from: 120, to: 300 }];

// --- the builders ------------------------------------------------------------------------------------------------------------------

/** One state: a figure with its caption and the block inside an element of class wb-blk (the gallery's own cell). */
function cell(state, caption, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": state }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: caption }));
}

/** The still focus ring of the gallery on a node (a picture of keyboard focus). */
function focused(node) {
  node.classList.add("is-focus");
  return node;
}

function body(model, focus = null) {
  const b = createReplayBody({ onPlay: none, onPause: none, onPrevious: none, onNext: none, onDay: none, onSpeed: none, onBack: none, onSeek: none, taskHref, agentLook });
  b.set(model);
  if (focus === "day") focused(b.controls.day);
  if (focus === "speed") focused(b.controls.speeds[1]);
  if (focus === "bar") focused(b.el.querySelector(".wb-blk-rp-track"));
  return b;
}

/** The feed panel's tabs, a stand-in for UB-05's (Feed and Team), then this block's Replay tab. */
function tabs(selected, focusReplay = false) {
  const stand = (word, on) => h("button", { type: "button", role: "tab", class: "pui-btn pui-link pui-surface wb-blk-rp-tab", "aria-selected": on ? "true" : "false", tabindex: on ? "0" : "-1", text: word });
  const replay = createReplayTab({ onSelect: none });
  replay.set({ selected: selected === "replay" });
  if (focusReplay) focused(replay.el);
  return h("div", { class: "wb-gal-rp-tabs", role: "tablist", "aria-label": "Bottom panel" }, stand("Feed", selected === "feed"), stand("Team", selected === "team"), replay.el);
}

/** The feed panel stand-in: the card and its header line; open, the tab's body under it. */
function panel({ open = false, width = "wb-gal-w868", head = [], content = null, label = "Replay" }) {
  return h("section", { class: `pui-card wb-gal-rp-panel ${width}${open ? " is-open" : ""}`, role: "region", "aria-label": label },
    h("div", { class: "pui-card-header wb-gal-rp-head" }, ...head), content);
}

function openTab(model, focus = null) {
  const b = body(model, focus === "tab" ? null : focus);
  return panel({ open: true, head: [tabs("replay", focus === "tab")], content: b.el });
}

function mini(model, { phone = false, focus = null } = {}) {
  const m = createMiniPlayer({ onPlay: none, onPause: none, onPrevious: none, onNext: none, onBack: none, phone });
  m.set(model);
  if (focus) focused(m.controls[focus]);
  return m.el;
}

function closed(model, opts = {}) {
  return panel({ head: [tabs("replay"), mini(model, opts)], label: "Replay, closed" });
}

function phoneClosed(model) {
  return panel({ width: "wb-gal-rp-w390", head: [mini(model, { phone: true })], label: "Replay, closed" });
}

function phoneSheet(model) {
  return panel({ open: true, width: "wb-gal-rp-w390", head: [tabs("replay")], content: body(model).el });
}

function bar(model, { tip = null, focusBar = false, room = false } = {}) {
  const b = createTimeBar({ onSeek: none, taskHref, agentLook });
  b.set(model);
  if (focusBar) focused(b.el.querySelector(".wb-blk-rp-track"));
  if (tip) {
    if (tip.focus) focused(b.segmentOf(tip.id));
    b.showTask(tip.id, { pinned: Boolean(tip.pinned), hover: Boolean(tip.hover) });
  }
  return h("div", { class: room ? "wb-gal-rp-tipspace" : "wb-gal-rp-bar" }, b.el);
}

function filter(shown, { open = false, focus = null } = {}) {
  const f = createAgentsFilter({ onChange: none, agentLook });
  f.set({ agents: ATLAS_NAMES, shown });
  if (open) f.open();
  if (focus === "button") focused(f.button);
  else if (focus) focused(f.boxOf(focus));
  return h("div", { class: open ? "wb-gal-rp-menuspace" : "wb-gal-rp-bar" }, f.el);
}

function parts(...nodes) {
  return h("div", { class: "wb-gal-rp-parts" }, ...nodes);
}

function playPart(playback, disabled = false) {
  const p = playButton("pui-btn pui-outline pui-surface wb-blk-icon-btn");
  p.show(playback);
  setDisabled(p.button, disabled);
  return h("div", { class: "wb-blk-rp-row" }, p.button);
}

function stepPart(which, disabled = false) {
  const s = stepGroup("pui-btn pui-outline pui-surface wb-blk-icon-btn", "pui-group-row wb-blk-rp-steps", { onPrevious: none, onNext: none });
  const node = s[which];
  setDisabled(node, disabled);
  return h("div", { class: "wb-blk-rp-row" }, node);
}

/** One control of the open tab, alone: the row of a ready tab with only that control kept. */
function controlPart(pick, model = today(), focus = null) {
  const b = body(model, focus);
  const node = pick(b.controls);
  return h("div", { class: "wb-blk-rp-row" }, node);
}

function world() {
  return h("div", { class: "wb-gal-rp-world" }, replayTint(), replayBadge(872));
}

// --- the states, in the boards' order ---------------------------------------------------------------------------------------------

export function ub12(col) {
  const atlas = { ...READY, lanes: ATLAS, shown: mostActive(ATLAS) };
  col.append(
    // UB-12: the parts, each alone
    cell("ub-12/play", "Play: shown while the replay is stopped", playPart("paused")),
    cell("ub-12/pause", "Pause: shown while it plays", playPart("playing")),
    cell("ub-12/play-again", "Play again: the end of the day was reached; the same icon", playPart("ended")),
    cell("ub-12/play-disabled", "Play, disabled: a day with no record", playPart("paused", true)),
    cell("ub-12/previous", "previous change", stepPart("previous")),
    cell("ub-12/next", "next change", stepPart("next")),
    cell("ub-12/next-disabled", "next change, disabled: the end of the day", stepPart("next", true)),
    cell("ub-12/day-today", "Day: Today", controlPart((c) => c.day)),
    cell("ub-12/day-yesterday", "Day: Yesterday", controlPart((c) => c.day, yesterday())),
    cell("ub-12/day-focus", "Day, keyboard focus", controlPart((c) => c.day, today(), "day")),
    cell("ub-12/speed-60", "Speed: 60x chosen", controlPart((c) => c.speedGroup, today({ speed: 60 }))),
    cell("ub-12/speed-180", "Speed: 180x chosen", controlPart((c) => c.speedGroup, today())),
    cell("ub-12/speed-600", "Speed: 600x chosen", controlPart((c) => c.speedGroup, today({ speed: 600 }))),
    cell("ub-12/speed-focus", "Speed, keyboard focus on 180x", controlPart((c) => c.speedGroup, today(), "speed")),
    cell("ub-12/speed-disabled", "Speed, disabled: a day with no record",
      controlPart((c) => c.speedGroup, yesterday({ status: "empty", playback: "paused", minute: 0 }))),
    cell("ub-12/back", "Back to live", controlPart((c) => c.back)),
    cell("ub-12/tab-selected", "Replay tab: always shown after Team, with the clock icon; here selected (a replay is on)", tabs("replay")),
    cell("ub-12/tab-focus", "Replay tab, keyboard focus", tabs("replay", true)),
    cell("ub-12/head-live", "The header line while live, closed: the Feed, Team and Replay tabs (Replay not selected; selecting it, or L, opens today's replay), the pill and the marquee to the right end; no clock button",
      panel({ head: [tabs("feed"), h("span", { class: "wb-blk-head-gap" }), h("span", { class: "wb-gal-rp-standin", text: "the pill and the marquee (UB-05)" })], label: "Feed, closed" })),
    cell("ub-12/head-replay", "The header line with a replay on, closed: the Replay tab is selected, the pill and the marquee are not drawn, and the mini player stands after the tabs",
      closed(today())),
    cell("ub-12/mini", "Mini player alone, 390 px: play or pause, \"previous change\" and \"next change\" joined in a group, the replay's time, \"Back to live\" at the right end, and the thin progress line on the line's bottom edge (the line's content alone, the part; on the phone the sheet's handle stands on top of the collapsed line, drawn in UB-12b)",
      panel({ width: "wb-gal-rp-w390", head: [mini(today())], label: "Mini player" })),
    cell("ub-12/mini-focus", "Mini player, keyboard focus on the play or pause button, then on \"Back to live\"",
      h("div", { class: "wb-gal-rp-stack" }, panel({ width: "wb-gal-rp-w390", head: [mini(today(), { focus: "play" })], label: "Mini player, focus on pause" }),
        panel({ width: "wb-gal-rp-w390", head: [mini(today(), { focus: "back" })], label: "Mini player, focus on Back to live" }))),
    cell("ub-12/progress", "Progress line alone, 390 px: at the start of the day (0 %), at 09:30 of today (16:00 now, 59 %), at the end of the day (100 %); the theme colour on the border colour, 2 px, decorative",
      h("div", { class: "wb-gal-rp-stack wb-gal-rp-w390" }, progressLine(0, { alone: true }), progressLine(59.375, { alone: true }), progressLine(100, { alone: true }))),
    cell("ub-12/badge", "Badge: Replay HH:MM", parts(replayBadge(872))),
    cell("ub-12/tint", "Tint and badge over the world", world()),
    // UB-12: the track alone
    cell("ub-12/track-today", "The time bar's track, today (16:00 now): the lane chart, one lane per agent, the playhead, the hours and the legend", bar(today())),
    cell("ub-12/track-gap", "The track, yesterday, with a stretch that was not recorded (02:00 to 05:00): hatched, with its words", bar(yesterday({ gaps: GAP, minute: 1080 }))),
    cell("ub-12/track-rest", "Playhead at rest", bar(today())),
    cell("ub-12/track-no-record", "A whole day with no record: all hatched, no playhead, nothing starts", bar(yesterday({ status: "empty", minute: 0 }))),
    cell("ub-12/track-drag", "Playhead dragged (pressed): the playhead is wider, in the same colour; the badge follows it", bar(today({ dragging: true }))),
    cell("ub-12/track-loading", "Loading: the scale's spinner and one line", bar(today({ status: "loading" }))),
    cell("ub-12/track-focus", "Keyboard focus on the bar (the ring is on the whole track; arrow keys move the playhead)", bar(today(), { focusBar: true })),
    // UB-12: the open Replay tab, in every state
    cell("ub-12/open-playing", "Playing: Today, 180x, at 09:30; the pause button is shown", openTab(today())),
    cell("ub-12/open-paused", "Paused: Today, 180x, at 09:30; the play button is shown", openTab(today({ playback: "paused" }))),
    cell("ub-12/open-drag", "Playhead dragged: Yesterday, at 14:32 (the playhead is wider, in the same colour; the badge follows it)",
      openTab(yesterday({ playback: "paused", minute: 872, dragging: true }))),
    cell("ub-12/open-gap", "A stretch that was not recorded: Yesterday, the playhead at 04:40 inside the stretch from 02:00 to 05:00",
      openTab(yesterday({ playback: "paused", speed: 60, minute: 280, gaps: GAP }))),
    cell("ub-12/open-no-record", "A day with no record: Yesterday has none; nothing starts, only the day and \"Back to live\" work",
      openTab(yesterday({ status: "empty", playback: "paused", minute: 0 }))),
    cell("ub-12/open-end", "The end of the day reached: Yesterday at 24:00; the replay stopped, \"next change\" is disabled", openTab(yesterday({ playback: "ended", minute: 1440 }))),
    cell("ub-12/open-loading", "Loading: the track holds the spinner and \"Loading the replay...\", the controls wait", openTab(today({ status: "loading", playback: "paused" }))),
    cell("ub-12/open-reduced", "Reduced motion: the same controls as in every mode, the speeds included (180x pressed); the replay does not play by itself, so it opens paused and the play button reads \"Play\"; the person plays it, or moves it with the two change buttons and the bar",
      openTab(today({ playback: "paused" }))),
    cell("ub-12/open-focus-tab", "Keyboard focus on the Replay tab (the ring is on the tab; the arrow keys move between the tabs)", openTab(today(), "tab")),
    cell("ub-12/open-focus-day", "Keyboard focus on the day", openTab(today(), "day")),
    cell("ub-12/open-focus-speed", "Keyboard focus on the speeds (180x)", openTab(today(), "speed")),
    cell("ub-12/open-focus-bar", "Keyboard focus on the time bar (the ring is on the whole track; the arrow keys move the playhead)", openTab(today(), "bar")),
    // UB-12b: on the phone, 390 px (the screen around it, the world, the list and the rail, is SCREEN-11's)
    cell("ub-12/phone-closed", "SCREEN-11 on the phone (390 px), the replay playing at 09:30, the sheet down: the mini player stands in place of the marquee, with the same parts in the same order as on a computer",
      phoneClosed(today())),
    cell("ub-12/phone-loading", "The sheet, loading: the spinner and one line in the track.", phoneSheet(today({ status: "loading", playback: "paused" }))),
    cell("ub-12/phone-open", "The same, the sheet opened on its Replay tab (half): the sheet keeps the tabs, the full controls wrap onto two rows.", phoneSheet(today())),
    cell("ub-12/phone-closed-reduced", "Closed, reduced motion: the same parts as every closed line; the replay does not play by itself, so it waits paused and the first button reads \"Play\", then \"previous change\" and \"next change\", the time, \"Back to live\" and the progress line",
      phoneClosed(today({ playback: "paused" }))),
    cell("ub-12/phone-gap", "The sheet, a stretch that was not recorded (yesterday, midnight to 08:00), paused at 07:30.",
      phoneSheet({ ...yesterday({ playback: "paused", minute: 450, gaps: [{ from: 0, to: 480 }] }), lanes: northwind(YESTERDAY, 480) })),
    cell("ub-12/phone-closed-end", "Closed, the end of the day reached (yesterday, 24:00): the button is named \"Play again\", \"next change\" is disabled and the progress line is full",
      phoneClosed(yesterday({ playback: "ended", minute: 1440 }))),
    cell("ub-12/phone-reduced", "The sheet, reduced motion: play first, reading \"Play\" (the replay waits paused), then the change buttons, the day, the speeds (180x pressed) and \"Back to live\": the same controls as in every mode.",
      phoneSheet(today({ playback: "paused" }))),
    // UB-12c: the closed panel, the task marks, the Agents filter
    cell("ub-12/closed-playing", "Closed, playing: Today at 09:30 (59 % of the day so far); the pause button is shown, the progress line shows how far into the day the playhead is", closed(today())),
    cell("ub-12/closed-paused", "Closed, paused: Today at 09:30; the play button is shown", closed(today({ playback: "paused" }))),
    cell("ub-12/closed-reduced", "Closed, reduced motion: the same parts as every closed line; the replay does not play by itself, so it waits paused and the first button reads \"Play\", then \"previous change\" and \"next change\", the time, \"Back to live\" and the progress line",
      closed(today({ playback: "paused" }))),
    cell("ub-12/closed-end", "Closed, the end of the day reached: Yesterday at 24:00; the progress line is full, the button is named \"Play again\" and \"next change\" is disabled",
      closed(yesterday({ playback: "ended", minute: 1440 }))),
    cell("ub-12/task-hover", "Hover: the pointer on Ada's task \"#12 · Build the pricing page\" (08:40–12:10). The segment is ringed in the text colour and the library's tooltip stands above the lanes, its pointer at the task's notch (08:40): the number and title on the first line, the time span muted under it; neither the playhead (09:30) nor a bar crosses it, and the playhead stays where it was",
      bar(today(), { tip: { id: "t-0412", hover: true }, room: true })),
    cell("ub-12/task-focus", "Focus: Bruno's task \"#16 · Plan the newsletter\" holding the focus the pointer gave it. The theme ring is 1 px off the bar and the tooltip shows on focus too, above the lanes with its pointer at the notch (13:40); it opens toward the left because the segment is in the last part of the day; Esc dismisses it",
      bar(today(), { tip: { id: "t-0416", focus: true }, room: true })),
    cell("ub-12/task-clicked", "Clicked: a click on Ada's task \"#12 · Build the pricing page\" moved the playhead to the task's start (08:40) and kept the tooltip open above the lanes, its pointer at the notch, with the same two lines and under them the link \"Open task\", which opens the task in the drawer (#/p/<id>/task/<task id>). Tab from the segment goes into the popover; Esc closes it and leaves the focus on the segment",
      bar(today({ minute: 520 }), { tip: { id: "t-0412", pinned: true, focus: true }, room: true })),
    cell("ub-12/task-gap", "A task of the day before, in the track with a stretch that was not recorded: the hatch covers the lanes, and no segment stands under it; Clara's \"#19 · Export the logo files\" (15:00–17:30) hovered, its tooltip above the lanes with its pointer at the notch (15:00), clear of the playhead",
      bar(yesterday({ minute: 1080, gaps: GAP }), { tip: { id: "t-0419", hover: true }, room: true })),
    cell("ub-12/filter-tab", "The Replay tab of a project with 12 agents (Atlas docs, fictional; only three busts exist, so the extra agents reuse Ada's, Bruno's and Clara's): the filter \"Agents\" is closed in the controls row, after the speeds, its button showing the busts of the 5 agents it shows, and the track shows the 5 lanes it chose, the day's 5 most active (Bruno, Clara, Elena and Jonas, who waited for you, then Ada), as tall as 5 rows (124 px). The world, the badge and the side list still show all 12 agents; the filter chooses lanes only",
      openTab(atlas)),
    cell("ub-12/filter-closed", "The filter alone, closed: a select-style button with the users icon, \"Agents\", the busts of the 5 agents shown (20 px, free-standing, no state mark, each 6 px over the one before) and a chevron, one control high (36 px); its accessible name still gives the count, \"Agents, 5 of 12 shown\"; it is drawn only when the project has more than 5 agents, and with 5 or fewer every lane shows and there is no filter",
      filter(mostActive(ATLAS))),
    cell("ub-12/filter-open-5", "Open, 5 checked: the list's top line reads \"5 of 12 shown\" and the note \"Up to 5 agents\" follows it; the other seven checkboxes are disabled. The menu is the library's dropdown menu floating under the button (absolute, raised, with its border and shadow), so it covers what is under it and never pushes the chart down. Each row is a checkbox, the agent's avatar (20 px, 1x) and its name as a plain label, never a link. It lists all 12 agents and scrolls inside its menu past 304 px, like a long select",
      filter(mostActive(ATLAS), { open: true })),
    cell("ub-12/filter-focus", "Keyboard focus on the button (the ring is in the theme colour); Enter or Space opens the list, Esc closes it and leaves the focus on the button",
      filter(mostActive(ATLAS), { focus: "button" })),
    cell("ub-12/filter-open-4", "Open, 4 checked: \"4 of 12 shown\", no note, every checkbox enabled; checking one more makes 5 and disables the rest, unchecking one enables them again; the button shows the 4 busts; the list scrolls inside its menu",
      filter(["Ada", "Bruno", "Clara", "Elena"], { open: true })),
    cell("ub-12/filter-row-focus", "Keyboard focus on a row (Farid's checkbox, 4 checked): the arrow keys move between the rows, Space checks or unchecks, Tab leaves the list",
      filter(["Ada", "Bruno", "Clara", "Elena"], { open: true, focus: "Farid" })),
  );
}
