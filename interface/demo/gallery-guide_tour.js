// The gallery's section of the guide and the tour (UB-13): its fictional data and every state the boards draw, built once as a function and drawn for
// the dark column and again for the light one. The world, the top bar, the icon bar and the left list are stand-ins; the inbox icon is UB-01's own button.
// The pictures of the parts' places are the shipped files (interface/guide/), each column showing the one of its own theme.

import { h } from "../js/dom.js";
import { icon } from "../js/frame/icons.js";
import { pictureOf } from "../js/app/models/guide-pictures.js";
import { createGuide, guidePart, laneBlock, guideHead, guideTabBar, statePill, partMark, commandField, panelLink, tourButton, partPicture, agentLine } from "../js/blocks/guide.js";
import { guideTabs } from "../js/blocks/guide-model.js";
import { createTour, spotlight, spotRing } from "../js/blocks/tour.js";
import { createInboxButton } from "../js/blocks/inbox-button.js";
import { LOOKS } from "./gallery-data.js";

// --- the fictional data: the parts' texts are the interface's, the commands the runtime's, each as the boards write them --------------------------------

const P = "--project northwind-site";

const PROJECT = { id: "project", title: "Project", required: true, state: "to-do", text: "The project’s configuration exists and is accepted.",
  commands: [{ label: "Accept the configuration", command: `openhora accept-config ${P}` }] };
const AREAS = { id: "areas", title: "Areas", required: true, state: "to-do", text: "The configuration lists at least one area.",
  commands: [{ label: "Add an area", command: `openhora add-area marketing ${P}` }] };
const AGENTS = { id: "agents", title: "Agents", required: true, state: "to-do", text: "At least one agent works in an area.",
  commands: [{ label: "Add an agent", command: `openhora add-agent bruno --area marketing ${P}` }] };
const CHANNELS = { id: "channels", title: "Communication channels", required: false, state: "to-do", text: "No channel is running yet.",
  commands: [{ label: "Start a channel", command: `openhora channel start whatsapp ${P}` }], link: "Open the Reception’s channels" };
const CHANNELS_DONE = { ...CHANNELS, state: "done", text: "Telegram is running; WhatsApp is paused." };
const INTEGRATIONS = { id: "integrations", title: "Integrations", required: false, state: "to-do", text: "Each requirement class has a provider.",
  commands: [{ label: "Store a credential in the secret store", command: "openhora secret set main-key" }], link: "Open the control room’s Connections tab" };
const SOURCES = { id: "sources", title: "Sources", required: false, state: "to-do", text: "The Archive lists at least one source.",
  commands: [{ label: "Add a source", command: `openhora source add brand-guide ${P}` }], link: "Open the Archive’s sources" };
const PHONE = { id: "phone-pairing", title: "Phone pairing", required: false, state: "to-do", text: "At least one phone is paired.",
  commands: [{ label: "Open the service to the local network", command: `openhora serve ${P} --lan` }], link: "Open the control room’s Phones section" };
const NO_COMMAND = { command: null, sentence: "No command is shown for this step: the profile file’s path cannot be written safely." };
const PROFILES = { id: "profiles", title: "Profiles", required: false, state: "to-do", text: "Every agent has a profile.", commands: [NO_COMMAND],
  link: "Open an agent’s Profile tab", agents: null };
const DELEGATIONS = { id: "delegations", title: "Delegations", required: false, state: "to-do", text: "A delegation is in force for the project.",
  commands: [{ label: "List the delegations of an agent", command: "openhora delegations --agent ada" }] };
const AUTONOMOUS = { id: "autonomous-mode", title: "Autonomous work mode", required: false, state: "to-do", text: "A consent for the autonomous work mode is recorded.",
  commands: [{ label: "Widen an agent’s mode", command: "openhora set-mode ada autonomous" }] };
const CHAINS = { id: "agent-chains", title: "agent-chains", required: false, state: "not-available-yet", text: "A messaging profile holds the group agent-chains.",
  reason: "No messaging profile exists in this project yet." };
const RELEASE = { id: "release-checks", required: false, state: "to-do", commands: [{ label: "Run the check", command: `openhora check release ${P}` }] };

/** A new project: the required parts to do (the guide's first run). */
const FIRST = [PROJECT, AREAS, AGENTS, CHANNELS, INTEGRATIONS, SOURCES, PROFILES, DELEGATIONS, AUTONOMOUS, CHAINS, PHONE];
/** The required parts done: Basics shows no count, and the guide opens on Connections. */
const DONE = FIRST.map((p) => (p.required ? { ...p, state: "done" } : p.id === "channels" ? CHANNELS_DONE : p.id === "sources" ? { ...SOURCES, state: "done" } : p));
/** The channels part became done while its tour ran. */
const FINISHED = FIRST.map((p) => (p.id === "channels" ? CHANNELS_DONE : p));

const LEAVES = [
  "The agent’s profile and the newest part of its conversation.",
  "Its working memory: its tasks, their state and what they wait for.",
  "Memory items and the passages of sources that the search finds.",
];
const OFF_COMMAND = { label: "Turn it off for the whole project", command: `openhora lane-off ${P}` };
const LANE = { state: "answering", route: "provider-one", model: "example-model-a", leaves: LEAVES, retention: "The route keeps requests for 30 days.", command: OFF_COMMAND };
const LANE_OFF = { ...LANE, state: "off", command: { label: "Read what leaves this machine, then turn it on again", command: `openhora lane-on --accept ${P}` } };
const LANE_UNMEASURED = { ...LANE, state: "not-measured", cause: "Cause: the route’s text changed since you accepted it." };

/** The illustrative tour of five steps: its texts are fictional data (the real ones are each part's tour definition). */
const STEPS = [
  "This list was hidden, so the tour shows it for this step. Every agent of the project is here with its state.",
  "Everything that waits for you is counted here.",
  "The Reception desk: the owl answers here for the whole team.",
  "No channel is set up yet. A channel would stand where this marker is.",
  "Each agent works at a desk in its room. Ada’s work is shown here while she types.",
];

const CAPTIONS = {
  "ub-13/tour-button": "Tour button of a part: the library’s outline button at its own height with a compass icon. Default, hover, focus-visible. It is absent on a part that is not available yet and on a part with no explanation text",
  "ub-13/picture": "A part’s picture, above its tour button: the interface place the part sets up, 16:9 over the body’s full width, with the library’s border and radius, named “<part> in the interface”; a static image shipped with the interface, one per part and theme, made from the demo copy. Here the Sources part’s (the Archive’s panel over the world), and the Phone pairing part’s (the Pair a phone dialog of block 9, which the control room’s Phones section opens, over the dimmed world)",
  "ub-13/link": "Link to the panel that already does the step: the drawer link, one per line, whole and never cut. Default, hover, focus-visible. The guide does no step itself",
  "ub-13/tabs": "The guide’s tabs, under its head: Basics, Connections and Agents’ work, the agent drawer’s tab bar, each tab a third of the bar and one control high; after its word, the number of the tab’s parts that are not done, in the small soft count badge, hidden at 0, so a part left to do is found without opening every tab. Default, hover, focus-visible, selected",
  "ub-13/state-pill": "State pill: the runtime’s four states as words in the soft badge, success for done, the theme colour for to do, muted for not available yet, error for could not be read; the mark Required or Optional is a small outline badge sized to its word",
  "ub-13/command": "Command with Copy inside a part (the Copy field of block 9): the label above, the command wrapped onto the next line, Copy at the right of the first line. A part’s agent line: the avatar with its state mark and the name as a link",
  "ub-13/head": "The guide’s head: the title “Setup guide” and Close, in the card header with no fill. The drawer takes the right side on a computer; on the phone the sheet at half holds the same head",
  "ub-13/first-run": "First run, on a computer: the page opened a project whose required parts are not all done and no other drawer is open, so the guide opened by itself in the right drawer at #/p/<id>/guide; the help tool shows it open; the empty building has no agent, so the list says so and the rail is not drawn. The guide opens on its first tab with a part not done, Basics, and each tab shows how many of its parts are not done; each part shows the picture of its place above its tour button; the body scrolls inside",
  "ub-13/required-done": "Required parts done: the guide does not open by itself any more (the channels part may stay to do, as optional); here the person opened it from the help tool; it opens on Connections, the first tab with a part not done, Basics shows no count, and every done pill reads “done”; the body scrolls inside",
  "ub-13/skipped": "Skipped: the person closed the guide that opened by itself while required parts were still to do. It stays closed until the page opens a project again; the help tool opens it again and shows no count of what is left; the building still has no agent, so the list stands alone and the rail is not drawn",
  "ub-13/phone-first-run": "First run on the phone (390 px): the guide in the bottom sheet at half, opened by itself or from the icon bar’s help button; the same tabs, Basics open, and the same parts with each command as text with Copy and the picture of its place, the sheet’s handle on top; the body scrolls inside; the building has no agent, so no agent row is drawn",
  "ub-13/phone-required-done": "Required parts done on the phone: the same sheet with the done pills, open on Connections, the first tab with a part not done; the handle’s “Panel size, half” keeps the sheet’s usual positions; the body scrolls inside",
  "ub-13/bubble": "Owl bubble, default: the owl’s avatar (the bust, with its state mark), the step’s text, Close, the count “2 of 5” and Back and Next. Focus moves into the bubble when a step opens: here on its text, with the bubble’s own ring",
  "ub-13/bubble-last": "Last step: Next reads “Finish” and ends the tour; the guide opens again at the part the tour started from",
  "ub-13/spotlight": "Spotlight alone: the hole is the real element (here the inbox icon), a 2 px theme ring round it, and everything else is dimmed by half black. The toasts stay above the dimming; the inbox is the lit element here, so its count is lit with it (when another element is the step’s, the count dims with its icon). Under reduced motion it appears with no fade",
  "ub-13/bubble-above": "Owl bubble above its element, the tail pointing down, when there is no room under it",
  "ub-13/bubble-left": "Owl bubble left of a tall element at the right on a computer, the tail level with the element’s head",
  "ub-13/bubble-first": "First step: Back is disabled, the count reads “1 of 5”; the bubble keeps its place and size",
  "ub-13/bubble-keyboard": "Keyboard: Tab goes to the controls in the bubble. Focus-visible on Back, on Next and on Close, each with the ring of the library",
  "ub-13/step-1": "Step 1 of 5, a hidden panel: the person hid the list with [ , so the tour shows it for this step (the handle is not drawn) and hides it again when the tour ends. The spotlight is the list (the rail stays, dimmed); the toast stays above the dimming and the inbox count is dimmed with its icon, since the inbox is not the step’s element",
  "ub-13/step-2": "Step 2 of 5, the inbox icon: the spotlight on the icon with its count, the bubble under it, focus on the bubble’s text. The step’s text and its count are the brief’s fictional example",
  "ub-13/step-3": "Step 3 of 5, an element of the world: the spotlight on the Reception’s desk with the owl, a piece of the exported building art; the bubble beside it",
  "ub-13/step-4": "Step 4 of 5, the element is an empty place: the spotlight on the dashed marker with the empty state’s sentence, never on fictional data. Nothing waits for you here, so the inbox shows no count and no toast, and Bruno’s avatar is idle; the camera is moved so that the marker stands clear of the list",
  "ub-13/step-5": "Step 5 of 5, the last step: Next reads “Finish”; the spotlight is Ada’s desk in Engineering, a piece of the exported building art, the camera moved to it; the tour ends here, the guide opens again at the part and the focus goes to its tour button",
  "ub-13/guide-basics": "The whole guide on a new project (required parts to do), tab 1 of 3, Basics: the project, the areas and the agents in the runtime’s order, each with the picture of its place; the guide opens here while a required part is not done, and each tab shows how many of its parts are not done; the body scrolls inside the drawer",
  "ub-13/part-to-do": "Part row, to do and required: the title, the mark, the state pill, the explanation, the command to copy, the picture of its place, the tour button (the project part: the accept command the service gave; no link, no panel does it)",
  "ub-13/part-not-available": "Part row, not available yet: the state with the reason the runtime gave; no command, no link and no tour button; the picture of its place stands last",
  "ub-13/part-no-text": "Part row with no explanation text (a part the runtime returned that the interface has no text for): its id in the mono face, its state and its commands, no picture and no tour button",
  "ub-13/part-done": "Part row, done and optional: the same parts in the same places; only the pill changes",
  "ub-13/lane-off": "Quick conversation block, turned off in the terminal: the command that applies turns it on again",
  "ub-13/guide-connections": "The same guide, tab 2 of 3, Connections: the communication channels, the integrations, the sources and the phone pairing in the runtime’s order, each with its picture (the phone pairing’s picture is the Pair a phone dialog of block 9, which the control room’s Phones section opens); the body scrolls inside the drawer",
  "ub-13/part-no-command": "Part row, a command the runtime cannot write safely: its sentence alone, no code block and no Copy; the agents with no profile are listed with the name as a link (“n of 3 agents have a profile”)",
  "ub-13/part-not-read": "Part row, could not be read: only the pill changes; the part is never drawn as to do, because a failed read is not a state of the project",
  "ub-13/error": "Error: the setup read failed; the guide says so with Try again and shows no tab and no part, never one as to do",
  "ub-13/guide-work": "The same guide, tab 3 of 3, Agents’ work: the profiles, the delegations, the autonomous work mode and agent-chains in the runtime’s order, then the quick conversation block under its rule; agent-chains is not available yet, so its picture stands last; the body scrolls inside the drawer",
  "ub-13/lane-answering": "Quick conversation block, answering (on by default): beside the parts and not a part, with no state pill and no switch; the lane’s state, the route and model, what leaves this machine kind by kind, the route’s retention and the command that applies, here the one that turns it off",
  "ub-13/lane-not-measured": "Quick conversation block, not measured, with its cause; the command that applies is still the one that turns it off",
  "ub-13/loading": "Loading: the setup read is pending, so the guide shows the spinner and one line, no tab, no state pill and no part",
  "ub-13/phone-step-2": "Step 2 of 5 on the phone (390 px): the spotlight on the phone icon bar’s inbox icon, the bubble under it at the screen’s width less the 16 px gutters. The tour is over the phone layout’s elements and nothing is dimmed above the toasts",
  "ub-13/phone-step-3": "Step 3 of 5 on the phone: the spotlight on the Reception desk at 2x, the bubble under it",
  "ub-13/phone-step-4": "Step 4 of 5 on the phone, the element is an empty place: the spotlight on the dashed marker with the empty state’s sentence, never on fictional data; nothing waits for you, so the inbox shows no count and Bruno’s avatar is idle. Source: UB-13b step 4 on a computer; onboarding REQ-49 and rule 58",
  "ub-13/phone-step-5": "Step 5 of 5 on the phone, the last step: Next reads “Finish”; the spotlight is Ada’s desk in Engineering, the camera moved to it, the bubble under it at the screen’s width less the 16 px gutters. The tour ends here; the guide opens again at the part the tour started from. Source: UB-13b step 5 on a computer; onboarding REQ-35, REQ-49; rule 58 (one frame for each kind of step, on the computer and on the phone)",
  "ub-13/end-skipped": "Skipped: Close (or Esc) at step 2 ended the tour at once. The guide opened again on the Connections tab at the channels part, its first part; the part’s tour button holds the focus, and the part is still to do; nothing was recorded, so the tour can start again from the same button at 1 of 5; the body scrolls inside",
  "ub-13/end-finished": "Finished, and the part became done meanwhile: the tour went on to its last step; the guide opened again on the Connections tab at the part with its new state, “done”, the tab’s count one lower, and the focus on its tour button. A tour keeps no record of having been seen; the body scrolls inside",
};

// --- the helpers -------------------------------------------------------------------------------------------------------------------------------------

const none = () => {};
const HANDLERS = { onCopy: none, onLink: none, onTour: none, agentHref: () => "#", agentLook: (agent) => LOOKS[agent], agentState: () => "idle", pictureOf: (id) => pictureOf(id, "../guide/") };

function cell(state, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": state }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: CAPTIONS[state] }));
}

function label(words) {
  return h("p", { class: "wb-blk-t-micro wb-blk-t-muted", text: words });
}

function alone(...content) {
  return h("div", { class: "wb-gal-gd-alone" }, ...content);
}

function mark(node, cls) {
  if (cls) node.classList.add(cls);
  return node;
}

/** The guide drawn with a model; `focus` marks the tour button of a part with the still focus ring. */
function guide(model, { sheet = false, focus = null, fill = false } = {}) {
  const g = createGuide({ ...HANDLERS, onClose: none, onRetry: none, sheet });
  g.set(model);
  if (fill) g.el.classList.add("wb-gal-fill");
  else if (!sheet) g.el.classList.add("wb-gal-h796");
  if (focus) mark(g.el.querySelector(`.wb-blk-gd-part[data-part="${focus}"]`).querySelector(".wb-blk-gd-tour"), "is-focus");
  return g.el;
}

/** The help tool of the top bar or of the icon bar, open while the guide is (a stand-in of UB-01's button). */
function helpTool(open) {
  return h("button", { class: "pui-btn pui-outline pui-surface wb-blk-icon-btn", type: "button", "aria-label": "Help", title: "Help", "aria-expanded": open ? "true" : "false" }, icon("circle-help", 16));
}

function inbox(count) {
  const button = createInboxButton({ onOpen: none });
  button.set({ state: "ready", count });
  return button.el;
}

/** A computer's screen: the world stand-in and the top bar's right end with the inbox and the help tool; `content` goes over the world. */
function screen({ count = 0, help = false, target = null, list = null } = {}, ...content) {
  const bar = h("div", { class: "wb-blk wb-gal-gd-bar" }, target || inbox(count), helpTool(help));
  return h("div", { class: "wb-gal-gd-screen" }, list, bar, ...content);
}

/** A phone's screen (390 x 760): the world stand-in and the icon bar's help tool and inbox; `content` goes over the world. */
function phone({ count = 0, help = false, target = null } = {}, ...content) {
  const bar = h("div", { class: "wb-blk wb-gal-gd-pbar" }, helpTool(help), target || inbox(count));
  return h("div", { class: "wb-gal-gd-phone" }, bar, ...content);
}

/** The owl's bubble at a step; `place` is the gallery's class that moves it along its element, as the board draws that step. */
function bubble(step, extra = {}, place = null) {
  const t = createTour({ onBack: none, onNext: none, onFinish: none, onClose: none });
  t.set({ step, count: 5, text: STEPS[step - 1], ...extra });
  if (place) t.el.classList.add(place);
  return t;
}

/** A place of the world lit for a step: a stand-in box (`n` names its place and size in gallery.css), the ring round it and the bubble. */
function place(n, step, extra, marker = false) {
  const box = h("div", { class: marker ? `wb-gal-gd-spot wb-gal-gd-s${n} is-marker` : `wb-gal-gd-spot wb-gal-gd-s${n}` });
  const lit = mark(spotlight(box), `wb-gal-gd-p${n}`);
  lit.append(bubble(step, extra, `wb-gal-gd-b${n}`).el);
  return lit;
}

// --- the states ----------------------------------------------------------------------------------------------------------------------------------------

function parts(col) {
  const still = [["Default", null], ["Hover", "is-hover"], ["Focus-visible", "is-focus"]];
  const tours = still.map(([state, cls]) => [label(state), mark(tourButton("Communication channels", none), cls)]);
  const links = still.map(([state, cls]) => [label(state), mark(panelLink("Open the Archive’s sources", none), cls)]);
  const tabs = (list, selected, cls, key) => {
    const bar = guideTabBar(guideTabs(list), selected, none);
    if (cls) mark(bar.querySelector(`.wb-blk-gd-tab[data-tab="${key}"]`), cls);
    return h("div", { class: "wb-gal-gd-tabs-alone" }, bar);
  };
  const pill = (node, words) => h("div", { class: "wb-gal-gd-pillrow" }, node, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: words }));
  const head = (focused) => {
    const top = guideHead(none);
    if (focused) mark(top.querySelector(".wb-blk-icon-sm"), "is-focus");
    return h("section", { class: "pui-card wb-blk-drawer", "aria-label": focused ? "Setup guide head, close focused" : "Setup guide head" }, top);
  };
  col.append(
    cell("ub-13/tour-button", alone(...tours.flat())),
    cell("ub-13/picture", alone(partPicture("Sources", pictureOf("sources", "../guide/")), partPicture("Phone pairing", pictureOf("phone-pairing", "../guide/")))),
    cell("ub-13/link", alone(...links.flat(), label("A long link wraps whole"), panelLink("Open the control room’s Phones section, where Pair a phone is a control", none))),
    cell("ub-13/tabs", h("div", { class: "wb-gal-stack wb-gal-w380" },
      label("Default: Basics selected, the guide’s first run"), tabs(FIRST, "basics"),
      label("Hover on Connections"), tabs(FIRST, "basics", "is-hover", "connections"),
      label("Focus-visible on Agents’ work"), tabs(FIRST, "basics", "is-focus", "work"),
      label("The required parts done: Basics shows no count, and the guide opens on Connections, the first tab with a part not done"), tabs(DONE, "connections"))),
    cell("ub-13/state-pill", alone(
      pill(statePill("done"), "the runtime’s records say so"), pill(statePill("to-do"), "nothing recorded yet"),
      pill(statePill("not-available-yet"), "with the runtime’s reason, no command"), pill(statePill("could-not-be-read"), "the read of this part failed"),
      pill(partMark(true), "the project, the areas, the agents"), pill(partMark(false), "every other part"))),
    cell("ub-13/command", alone(
      commandField({ label: "Add a source", command: `openhora source add brand-guide ${P}` }, none),
      commandField({ label: "Open the service to the local network", command: `openhora serve ${P} --lan --address 192.0.2.10 --port 8443 --certificate-folder ~/.local/state/openhora/certificates` }, none),
      agentLine("clara", HANDLERS))),
    cell("ub-13/head", h("div", { class: "wb-gal-stack wb-gal-w380" }, head(false), label("Close with keyboard focus"), head(true))),
  );
}

function inPlace(col) {
  const dock = (model) => h("div", { class: "wb-gal-gd-dock" }, guide(model, { fill: true }));
  const half = (model) => h("div", { class: "wb-gal-gd-half" }, guide(model, { sheet: true, fill: true }));
  col.append(
    cell("ub-13/first-run", screen({ help: true }, h("div", { class: "wb-gal-gd-list" }, "left list (UB-21)"), dock({ state: "ready", parts: FIRST, lane: LANE }))),
    cell("ub-13/required-done", screen({ help: true }, h("div", { class: "wb-gal-gd-list" }, "left list (UB-21)"), dock({ state: "ready", parts: DONE, lane: LANE }))),
    cell("ub-13/skipped", screen({ help: false }, h("div", { class: "wb-gal-gd-list" }, "left list (UB-21)"))),
    cell("ub-13/phone-first-run", phone({ help: true }, half({ state: "ready", parts: FIRST, lane: LANE }))),
    cell("ub-13/phone-required-done", phone({ help: true }, half({ state: "ready", parts: DONE, lane: LANE }))),
  );
}

function tourParts(col) {
  const focusText = bubble(2);
  focusText.parts.text.classList.add("is-focus");
  const keyboard = ["back", "next", "close"].map((part) => {
    const t = bubble(2);
    t.parts[part].classList.add("is-focus");
    return t.el;
  });
  const lit = spotlight(inbox(2));
  col.append(
    cell("ub-13/bubble", h("div", { class: "wb-gal-w380" }, focusText.el)),
    cell("ub-13/bubble-last", h("div", { class: "wb-gal-w380" }, bubble(5).el)),
    cell("ub-13/spotlight", h("div", { class: "wb-gal-gd-stand" }, h("div", { class: "wb-blk wb-gal-gd-bar" }, lit, helpTool(false)))),
    cell("ub-13/bubble-first", h("div", { class: "wb-gal-w380" }, bubble(1).el)),
    cell("ub-13/bubble-keyboard", h("div", { class: "wb-gal-stack wb-gal-w380" }, ...keyboard)),
    cell("ub-13/bubble-above", h("div", { class: "wb-gal-gd-stage" }, place("a", 2, { side: "above" }))),
    cell("ub-13/bubble-left", h("div", { class: "wb-gal-gd-stage" }, place("l", 2, { side: "left" }))),
  );
}

function tourInPlace(col) {
  // step 1: the hidden list shown for the step, the ring round it at its gap, the bubble beside it
  const list = h("div", { class: "wb-gal-gd-list" }, "left list (UB-21)", spotRing(), bubble(1, { side: "right" }, "wb-gal-gd-b1").el);
  // step 2: the inbox icon of the top bar, lit with its count, the bubble under it from its right end
  const two = bubble(2, { side: "below-end" });
  two.parts.text.classList.add("is-focus");
  const lit = spotlight(inbox(2));
  lit.append(two.el);
  const world = () => h("div", { class: "wb-gal-gd-list" }, "left list (UB-21)");
  col.append(
    cell("ub-13/step-1", screen({ count: 2, list })),
    cell("ub-13/step-2", screen({ target: lit }, world())),
    cell("ub-13/step-3", screen({ count: 2 }, world(), place("3", 3, { side: "right" }))),
    cell("ub-13/step-4", screen({ count: 0 }, world(), place("4", 4, { side: "right" }, true))),
    cell("ub-13/step-5", screen({ count: 2 }, world(), place("5", 5, { side: "right" }))),
  );
}

function everyPart(col) {
  const row = (part) => alone(guidePart(part, HANDLERS));
  const profiles = { ...PROFILES, agents: [{ name: "ada", hasProfile: true }, { name: "bruno", hasProfile: true }, { name: "clara", hasProfile: false }] };
  col.append(
    cell("ub-13/guide-basics", guide({ state: "ready", parts: FIRST, lane: LANE, tab: "basics" })),
    cell("ub-13/part-to-do", row(PROJECT)),
    cell("ub-13/part-not-available", row(CHAINS)),
    cell("ub-13/part-no-text", row(RELEASE)),
    cell("ub-13/part-done", row(CHANNELS_DONE)),
    cell("ub-13/lane-off", alone(laneBlock(LANE_OFF, none))),
    cell("ub-13/guide-connections", guide({ state: "ready", parts: FIRST, lane: LANE, tab: "connections" })),
    cell("ub-13/part-no-command", row(profiles)),
    cell("ub-13/part-not-read", row({ ...SOURCES, state: "could-not-be-read" })),
    cell("ub-13/error", guide({ state: "error" })),
    cell("ub-13/guide-work", guide({ state: "ready", parts: FIRST, lane: LANE, tab: "work" })),
    cell("ub-13/lane-answering", alone(laneBlock(LANE, none))),
    cell("ub-13/lane-not-measured", alone(laneBlock(LANE_UNMEASURED, none))),
    cell("ub-13/loading", guide({ state: "loading" })),
  );
}

function tourOnPhone(col) {
  const lit = spotlight(inbox(2));
  lit.append(bubble(2, { side: "below", phone: true }, "wb-gal-gd-bm2").el);
  const below = { side: "below", phone: true };
  col.append(
    cell("ub-13/phone-step-2", phone({ target: lit })),
    cell("ub-13/phone-step-3", phone({ count: 2 }, place("m3", 3, below))),
    cell("ub-13/phone-step-4", phone({ count: 0 }, place("m4", 4, below, true))),
    cell("ub-13/phone-step-5", phone({ count: 2 }, place("m5", 5, below))),
  );
}

function ends(col) {
  const dock = (list) => h("div", { class: "wb-gal-gd-dock" }, guide({ state: "ready", parts: list, lane: LANE, at: "channels" }, { fill: true, focus: "channels" }));
  col.append(
    cell("ub-13/end-skipped", screen({ count: 2, help: true }, h("div", { class: "wb-gal-gd-list" }, "left list (UB-21)"), dock(FIRST))),
    cell("ub-13/end-finished", screen({ count: 2, help: true }, h("div", { class: "wb-gal-gd-list" }, "left list (UB-21)"), dock(FINISHED))),
  );
}

/** The section's states, in the boards' order: the parts alone, the guide in place, the tour's parts, the tour in place, every part, the phone's tour, the ends. */
export function ub13(col) {
  parts(col);
  inPlace(col);
  tourParts(col);
  tourInPlace(col);
  everyPart(col);
  tourOnPhone(col);
  ends(col);
}
