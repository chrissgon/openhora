// The gallery's section for UB-08, the agent drawer: every state the two boards draw, with fictional data, drawn by the blocks' own functions.
// gallery.js imports ub08 and lists it once; nothing here reaches the network.

import { h } from "../js/dom.js";
import { createAgentDrawer } from "../js/blocks/agent-drawer.js";
import { needsSection, decisionRow, nowSection, runList, tasksSection, taskRow, timelineSection, timelineList } from "../js/blocks/agent-now.js";
import { chatSection, chatFoot, createComposer } from "../js/blocks/agent-chat.js";
import { profileSection, statsSection, memorySection, eraseChatDialog, eraseMemoryDialog, eraseAllDialog } from "../js/blocks/agent-profile.js";
import { modeSection, modelSection, autonomySection } from "../js/blocks/agent-settings.js";
import { rowList, commandBlock } from "../js/blocks/agent-parts.js";
import { LOOKS } from "./gallery-data.js";

// --- the fictional data ---------------------------------------------------------------------------------------------------------

const ADA = { name: "Ada", role: "engineering", state: "working" };
const LONG_NAME = "ada-for-the-northwind-site-pricing-and-plans-pages";

const D_PLANS = { id: 1, kind: "question", title: "Which plans go on the pricing page?", age: "3 min" };
const D_GUIDES = { id: 2, kind: "plan", title: "Move the guides to the new layout", age: "25 min" };
const D_POST = { id: 3, kind: "effect", title: "Post the pricing launch on Telegram", age: "1 h" };
const CHAT_POST = { id: 3, kind: "effect", title: `#3 \u00b7 ${D_POST.title}`, label: `effect #3 \u00b7 ${D_POST.title}` };      // the row under a chat answer: its number, no age
const D_LONG = { id: 4, kind: "question", title: "Which of the three plans should the pricing page show first, and should the annual discount be written on the page?", age: "3 min" };
const D_BANNER = { id: 5, kind: "question", title: "Which banner goes on the guides?", age: "1 h" };

const RUNNING = [
  { id: 12, title: "Write the pricing page", age: "4 min", mark: "by consent", step: { kind: "writing", target: "site/pricing.html" } },
  { id: 14, title: "Check the pricing copy", age: "1 min", mark: "reviewed by peers" },
];
const RUNNING_LONG = [
  { id: 12, title: "Write the pricing page with the plans table, the comparison and the frequently asked questions", age: "4 min", mark: "by consent",
    step: { kind: "writing", target: "site/pricing/plans/compare/enterprise-and-team-plans-table-with-annual-discount.html" } },
  RUNNING[1],
];
const NOW_WORKING = { state: "working", since: "12 min", slots: { used: 2, total: 3 }, acting: { mode: "supervised", configured: "autonomous" }, running: RUNNING };

const TASKS = [
  { id: 12, state: "running", title: "Write the pricing page", age: "4 min" },
  { id: 13, state: "waiting", title: "Choose the plans for the pricing page", age: "3 min" },
  { id: 15, state: "ready", title: "Add the questions to the pricing page", age: "20 min", held: true },
  { id: 16, state: "ready", title: "Resize the hero image", age: "35 min" },
  { id: 17, state: "planned", title: "Publish the pricing page", age: "1 h" },
  { id: 18, state: "blocked", title: "Update the sitemap", age: "2 h" },
  { id: 10, state: "done", title: "Draft the plans table", age: "2 h" },
  { id: 11, state: "failed", title: "Build the preview", age: "35 min" },
  { id: 8, state: "cancelled", title: "Rename the logo files", age: "3 h" },
];
const TASK_LONG = { id: 15, state: "ready", title: "Add the frequently asked questions, the plans comparison and the annual discount note to the pricing page", age: "20 min", held: true };

const BUILD = { id: 12, title: "Build the pricing page" };
function days(agent, { other = "Clara", otherState = "idle", room = "Engineering", target = "site/pricing.html", failed = false } = {}) {
  const today = [
    { agent, state: "working", room: "Engineering", time: "10:42", task: BUILD, step: { kind: "writing", target } },
    { agent, state: "waiting", room: "Engineering", time: "10:31", task: BUILD, step: { kind: "waiting for a reply", target: "" } },
    { agent, state: "working", room, time: "10:20", task: BUILD, step: { kind: "waiting for a reply", target: "" }, with: { agent: other, state: otherState } },
    { agent, state: "working", room: "Engineering", time: "10:12", task: BUILD, step: { kind: "reading", target: "docs/plan.md" } },
    { agent, state: "idle", room: "Reception", time: "09:50" },
  ];
  if (failed) today.unshift({ agent, state: "failed", room: "Engineering", time: "10:55", task: BUILD, step: { kind: "running a check", target: "" } });
  return {
    days: [
      { label: "Today", entries: today },
      { label: "Yesterday", entries: [
        { agent, state: "working", room: "Engineering", time: "17:02", task: { id: 9, title: "Move the guides to the new layout" }, step: { kind: "running a check", target: "" } },
        { agent, state: "idle", room: "Break room", time: "17:40" },
      ] },
    ],
    more: true,
  };
}

const MESSAGES = [
  { id: 1, from: "person", text: "Can you add the Pro plan to the pricing page?", time: "10:40" },
  { id: 2, from: "agent", text: "Yes. I am writing it into the plans table now.", time: "10:41" },
  { id: 3, from: "person", text: "And keep the price list to one line per plan.", time: "10:42", status: "queued" },
  { id: 4, from: "agent", time: "10:43", clamped: true,
    text: "The pricing page now has the three plans and one clear price list. I wrote the plans table first, then the comparison, and I am checking the copy of each plan against the brand guide before I add the frequently asked questions at the foot of the page. I will tell you when it is ready to read." },
  { id: 5, from: "agent", text: "This one needs your answer before I post it.", time: "10:43", decisions: [CHAT_POST] },
  { id: 6, from: "person", time: "10:44", status: "not sent",
    text: "Thanks. Please also check the Atlas docs link, then move the plans table above the questions and put the annual discount note under it." },
  { id: 7, from: "system", text: "(answered from the sources: request 12)" },
];

const PROFILE_TEXT = "Ada builds the pages of the Northwind site. She asks before she changes a price and never publishes on her own.";
const PROPOSED = "Ada builds the pages of the Northwind site and checks the copy of each page against the brand guide. She asks before she changes a price and never publishes on her own.";
const NEW_VERSION = "Ada builds the pages of the Northwind site. She asks before she changes a price and asks Dana before she publishes.";
const DELEGATIONS = { names: "pricing-reviews", command: "openhora delegations --agent ada" };
const PROFILE = { text: PROFILE_TEXT, delegations: DELEGATIONS };
const PROFILE_PROPOSAL = { text: PROFILE_TEXT, proposal: { by: "Clara", state: "idle", text: PROPOSED }, delegations: DELEGATIONS };

const STATS = {
  meters: [
    { label: "Runs today", used: "3", cap: "20", value: "3 / 20", pct: "15%", split: true, parts: [{ share: 10, text: "2 subscription" }, { share: 5, text: "1 metered" }] },
    { label: "Spend today", used: "$0.84", cap: "$2.00", value: "$0.84 / $2.00", pct: "42%", parts: [{ share: 35, text: "$0.70 recorded" }, { share: 7, text: "up to $0.14 reserved" }] },
  ],
  cards: [{ icon: "layers", n: 3, word: "slots" }, { icon: "clock", n: 1, word: "queued" }, { icon: "circle-pause", n: 1, word: "held" }],
};

const MEMORY_ITEMS = [
  { id: 1, text: "The pricing page shows three plans: Starter, Pro and Team.", date: "24 Nov", source: "chat with Dana", writer: { agent: "Ada" } },
  { id: 2, text: "The prices are listed in pricing-notes.", date: "24 Nov", source: "pricing-notes", writer: { agent: "Ada" }, external: true },
  { id: 3, text: "The release notes of 2.4 asked for a shorter plans table.", date: "23 Nov", source: "review of Harbor app", writer: { word: "review" } },
  { tomb: "erased on 23 Nov by Dana" },
];
const MEMORY = { items: MEMORY_ITEMS };

const ENDED = [
  { name: "pricing-posts", how: "ended by you in the terminal", date: "20 Nov" },
  { name: "launch-posts", how: "replaced by approval 7", date: "12 Nov" },
  { name: "docs-posts", how: "expired", date: "2 Nov" },
];
const APPROVAL = { name: "telegram-posts", bounds: "policies/telegram-posts.json", expires: "30 Nov", actions: 2, command: "openhora revoke-policy telegram-posts --agent ada" };
const MODE = {
  mode: "autonomous", description: "Reviews are released when the skill is proven, effects still ask you", narrower: ["milestones", "supervised", "stopped"],
  wider: [{ mode: "autonomous-with-policy", command: "openhora set-mode ada autonomous-with-policy" }],
  approvals: [{ ...APPROVAL, id: "7", covers: true }, { ...APPROVAL, id: "9", covers: false, why: "Outside the hours of the bounds file" }], ended: ENDED,
};
const MODE_STOPPED = {
  mode: "stopped", description: "Off, starts nothing", narrower: [],
  wider: ["supervised", "milestones", "autonomous", "autonomous-with-policy"].map((mode) => ({ mode, command: `openhora set-mode ada ${mode}` })),
  approvals: [], approveCommand: "openhora approve-policy ada telegram-posts", ended: ENDED,
};
const MODELS = [
  { id: "example-model-a", band: "reliable", cost: "$0.04", recommended: true },
  { id: "example-model-b", band: "watch", cost: "$0.02" },
  { id: "example-model-c", band: "needs a test", cost: "$0.01" },
];
const MODEL = { fixed: "example-model-a", chosen: "example-model-a", models: MODELS };
// the warning is the service's own text (runtime/autonomy.py, CONSENT_WARNING), which the block draws as it is given
const CONSENT_WARNING = "Each run of this agent on its fixed model, of a skill not proven on that model by the lab's evidence or your own tests, will be recorded as " +
  "autonomy by consent, including a run that a milestone later holds for your review. In this mode those runs' reviews are released without you; skills proven on " +
  "the model are released by the mode as for any proven model.";
const MODEL_CONSENT = { fixed: "example-model-a", chosen: "example-model-c", models: MODELS,
  consent: { model: "example-model-c", command: "openhora give-consent ada --model example-model-c", warning: CONSENT_WARNING, button: true } };
const MODEL_AUTO = { fixed: "auto", chosen: "auto", models: MODELS };
const CHAINS = { holders: "The terminal, the page and 1 messaging sender profile", project: "Northwind site" };
const AUTONOMY = {
  ...CHAINS,
  estimate: { cost: "$0.12", prices: "24 Nov", reviewer: "example-model-b", tiebreaker: "example-model-a", rounds: 2, skills: "code: review-code · copy: review-copy",
    command: "openhora give-consent ada --mode autonomous-work" },
  peer: { on: true, command: "openhora peer-review ada --off" },
};

const COMPOSER_LONG = "Please move the plans table above the questions, add the annual discount note under it, and ask Bruno to check the copy.";
const COMPOSER_MAX = `${COMPOSER_LONG} ${COMPOSER_LONG} Then publish the page to the preview and tell me when it is ready.`;

// --- the wiring of a still picture ----------------------------------------------------------------------------------------------

const none = () => {};
const HANDLERS = {
  onClose: none, onFollow: none, onPause: none, onResume: none, onSend: none, onOpenDecision: none, onOpenTask: none, onShowMore: none, onShowReply: none,
  onSaveProfile: none, onAccept: none, onReject: none, onFilter: none, onEditMemory: none, onEraseMemory: none, onSaveMemory: none, onCancelMemory: none,
  onEraseChat: none, onEraseAll: none, onMode: none, onModel: none, onConsent: none,
  onCopy: () => true, href: () => "#", lookOf: (name) => LOOKS[name.toLowerCase()],
};

/** One state: a figure with its caption and the block inside an element of class wb-blk (as gallery.js draws its cells). */
function cell(state, caption, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": state }, h("div", { class: "wb-blk" }, h("div", { class: "wb-gal-w380" }, ...content)), h("figcaption", { text: caption }));
}

/** A whole drawer, 796 px high; the gallery's own tab clicks re-draw it on the tab. */
function drawer(model, focus = null) {
  const d = createAgentDrawer({ ...HANDLERS, onTab: (tab) => d.set({ ...model, tab }) });
  d.set(model);
  d.el.classList.add("wb-gal-h796");
  if (focus === "tab") d.tabs[0].classList.add("is-focus");
  if (focus === "pause") d.el.querySelector(".wb-blk-agd-bar").children[1].classList.add("is-focus");
  return d;
}

const NOW_DATA = { needs: [D_PLANS], now: NOW_WORKING, tasks: TASKS, timeline: days("Ada") };
const PROFILE_DATA = { profile: PROFILE, stats: STATS, memory: MEMORY };
const SETTINGS_DATA = { mode: MODE, model: MODEL, autonomy: AUTONOMY };
const CHAT_DATA = { messages: MESSAGES, lane: null };

/** The drawer's head or tab bar alone, in the card the boards draw a part in. */
function frame(label, node) {
  return h("section", { class: "pui-card wb-blk wb-blk-agd", role: "region", "aria-label": label }, node);
}
function head(agent, focus = false) {
  const d = drawer({ state: "ready", agent, tab: "Now", now: NOW_DATA });
  const node = d.el.querySelector(".wb-blk-agd-head");
  if (focus) node.querySelector(".wb-blk-agd-bar").children[1].classList.add("is-focus");
  return frame("Head", node);
}
function tabBar(tab, focus = false) {
  const d = drawer({ state: "ready", agent: ADA, tab, now: NOW_DATA, chat: CHAT_DATA, profile: PROFILE_DATA, settings: SETTINGS_DATA });
  if (focus) d.tabs[["Now", "Chat", "Profile", "Settings"].indexOf(tab)].classList.add("is-focus");
  return frame("Tab bar", d.el.querySelector(".wb-blk-agd-tabs"));
}
/** A section alone, in the drawer's card and body. */
function part(label, ...nodes) {
  return h("section", { class: "pui-card wb-blk wb-blk-agd", role: "region", "aria-label": label }, h("div", { class: "pui-card-content wb-blk-agd-body" }, ...nodes));
}
/** Rows alone, on the raised fill. */
function alone(...nodes) {
  return h("div", { class: "wb-blk-agd-alone" }, ...nodes);
}
/** The Chat tab's foot alone: the lane's line when given, then the composer. */
function foot({ lane = null, text = "", rows, focus = null } = {}) {
  const c = createComposer({ name: "Ada", onSend: none, text, rows });
  if (focus === "field") c.el.classList.add("is-focus");
  if (focus === "send") c.send.classList.add("is-focus");
  return h("section", { class: "pui-card wb-blk wb-blk-agd" }, chatFoot(lane, c.el, HANDLERS.onCopy));
}
const now = (data) => part("Now", nowSection(data, HANDLERS));
const memory = (data) => part("Memory", memorySection(data, ADA, HANDLERS));
const settings = (label, section) => part(label, section);

// --- the states, in the boards' order -------------------------------------------------------------------------------------------

export function ub08(col) {
  col.append(
    cell("ub-08/now", "Now, the default tab: Ada, working. Needs you, Now, Tasks and Timeline, plain sections one under the other; the body scrolls inside the drawer",
      drawer({ state: "ready", agent: ADA, tab: "Now", now: NOW_DATA, chat: CHAT_DATA, profile: PROFILE_DATA, settings: SETTINGS_DATA }).el),
    cell("ub-08/profile", "Profile: Profile, Stats and Memory (the body scrolls inside)", drawer({ state: "ready", agent: ADA, tab: "Profile", profile: PROFILE_DATA }).el),
    cell("ub-08/long", "A long name, a long role, a long open decision, a long task title and a long step target on Now: each is cut with an ellipsis and whole in its tooltip; no part scrolls sideways (the body scrolls inside)",
      drawer({ state: "ready", agent: { name: LONG_NAME, role: "engineering and release of the pricing pages of the Northwind site", state: "working" }, tab: "Now",
        now: { needs: [D_LONG], now: { ...NOW_WORKING, running: RUNNING_LONG }, tasks: TASKS, timeline: days(LONG_NAME) } }).el),
    cell("ub-08/chat-empty", "Empty: no message with Ada yet on Chat; the composer stays at the foot", drawer({ state: "ready", agent: ADA, tab: "Chat", chat: { messages: [], lane: null } }).el),
    cell("ub-08/chat", "Chat: the conversation with Ada and nothing else; the composer at its foot, on this tab only (the body scrolls inside)",
      drawer({ state: "ready", agent: ADA, tab: "Chat", chat: CHAT_DATA }).el),
    cell("ub-08/focus-tab", "Focus-visible on a tab: the ordinary ring (2 px), drawn inside the tab so the bar does not cover it (the body scrolls inside)",
      drawer({ state: "ready", agent: ADA, tab: "Now", now: NOW_DATA }, "tab").el),
    cell("ub-08/focus-pause", "Focus-visible on Pause: the ordinary ring (2 px, offset 2 px) (the body scrolls inside)", drawer({ state: "ready", agent: ADA, tab: "Now", now: NOW_DATA }, "pause").el),
    cell("ub-08/profile-no-memory", "Empty: Profile with no memory yet; Profile and Stats stand above it (the body scrolls inside)",
      drawer({ state: "ready", agent: ADA, tab: "Profile", profile: { profile: PROFILE, stats: STATS, memory: { items: [] } } }).el),
    cell("ub-08/settings", "Settings: Mode, Model and Autonomous work (the body scrolls inside)", drawer({ state: "ready", agent: ADA, tab: "Settings", settings: SETTINGS_DATA }).el),
    cell("ub-08/paused", "Now while paused: the mode is stopped, so Resume stands in Pause's place and the state is off. No open decision: Needs you shows its title and a muted 0 (the body scrolls inside)",
      drawer({ state: "ready", agent: { ...ADA, state: "off", stopped: true }, tab: "Now", now: { needs: [], now: { state: "off", since: "5 min" }, tasks: TASKS, timeline: days("Ada") } }).el),
    cell("ub-08/waiting", "Now while waiting for you: Bruno has an effect approval open. His state is the amber square (the body scrolls inside)",
      drawer({ state: "ready", agent: { name: "Bruno", role: "marketing", state: "waiting" }, tab: "Now",
        now: { needs: [D_POST], now: { state: "waiting", since: "1 h" }, tasks: TASKS, timeline: days("Bruno", { other: "Ada", otherState: "working", room: "Marketing" }) } }).el),
    cell("ub-08/loading", "Loading: the name from the route, the scale's spinner and one line; no tab bar and no composer before the first read answers",
      drawer({ state: "loading", agent: { name: "Ada", role: "" } }).el),

    cell("ub-08/tabs-now", "Tab bar: Now selected. One control high, each tab a quarter of the bar; the selected tab's line lies on the bar's bottom border. Left and Right move between tabs and open them, Home and End reach the first and the last",
      tabBar("Now")),
    cell("ub-08/head-focus-pause", "Head: focus-visible on Pause", head(ADA, true)),
    cell("ub-08/needs-none", "Needs you: no open decision, the title with a muted count 0 and no row", part("Needs you", needsSection([], none))),
    cell("ub-08/needs-row", "Needs you row, alone", alone(rowList([decisionRow(D_POST, none)]))),
    cell("ub-08/now-working", "Now: working. The state line, the slots in words with three small squares and their helper, the acting mode with its info icon, then Running now with its count and one compact row for each running task, oldest first (the title as a link, then the request and the time with the autonomy mark as a small soft badge, the doing-now step as a third line under its task)",
      now(NOW_WORKING)),
    cell("ub-08/now-held", "Now: held, with the runtime's reason and its command to copy",
      now({ state: "held", since: "20 min", held: { reason: "The next task waits because dispatch is off.", label: "Run the next task from the terminal", command: "openhora run-next --project northwind-site" } })),
    cell("ub-08/now-waiting-off", "Now: waiting for you, and off (state line alone: the state word, then for how long)",
      h("div", { class: "wb-gal-stack" }, now({ state: "waiting", since: "1 h" }), now({ state: "off", since: "5 min" }))),
    cell("ub-08/chat-none", "Chat: no message yet", part("Chat", chatSection([], ADA, HANDLERS))),
    cell("ub-08/composer-grown", "Composer, grown: a long message of about 4 lines wraps and the input grows to fit, with no scrollbar; the send icon button stays fixed at the bottom right of the field, level with the last line",
      foot({ text: COMPOSER_LONG, rows: 4 })),
    cell("ub-08/composer-route", "Composer: a new route waits for you to see what leaves, with the ready command",
      foot({ lane: { text: "a new route waits for you to see what leaves", command: "openhora show-route --project northwind-site" } })),
    cell("ub-08/stats", "Stats: runs and spend against their caps (recorded and reserved), the Runs bar split into subscription and metered with its legend, then the title \"Tasks\" with three small cards, \"3 slots\", \"1 queued\" and \"1 held\"",
      part("Stats", statsSection(STATS))),
    cell("ub-08/mode-autonomous", "Mode: autonomous, narrower modes as controls, the wider mode as a command, standing approvals as compact rows, the closed Ended heading with its count",
      settings("Mode", modeSection(MODE, HANDLERS))),
    cell("ub-08/mode-stopped", "Mode: stopped (what Resume opens): the wider modes as commands, and no standing approval is active", settings("Mode", modeSection(MODE_STOPPED, HANDLERS))),
    cell("ub-08/mode-ended-open", "Mode: the Ended heading open, its muted line and one compact row for each ended approval",
      settings("Mode", modeSection({ ...MODE, endedOpen: true }, HANDLERS))),
    cell("ub-08/profile-proposal", "Profile: an open proposal with Accept and Reject", part("Profile", profileSection(PROFILE_PROPOSAL, HANDLERS))),
    cell("ub-08/dialog-erase-chat", "Dialog: Erase the chat with Ada (count, check box, what it does not reach)", eraseChatDialog({ agent: "Ada", memories: 3, onCancel: none, onErase: none }).card),
    cell("ub-08/tabs-settings", "Tab bar: Settings selected", tabBar("Settings")),
    cell("ub-08/head-paused", "Head: paused, Resume in Pause's place", head({ ...ADA, state: "off", stopped: true })),
    cell("ub-08/head-reception", "Head: the reception, with its three links, one per line, each whole with its icon", head({ name: "Reception", role: "reception", state: "idle", reception: true })),
    cell("ub-08/needs-two", "Needs you: two decisions (a count right after the title)", part("Needs you", needsSection([D_PLANS, D_GUIDES], none))),
    cell("ub-08/run-row", "Running task row, alone: the title as a link, then the request, the time and the autonomy mark as a small soft badge, then the doing-now step",
      alone(runList([RUNNING[0]], HANDLERS.href))),
    cell("ub-08/chat-part", "Chat: the conversation with Ada, newest last. A queued line, a long reply cut with its control, an attached card, a line not sent, a system line",
      part("Chat", chatSection(MESSAGES, ADA, HANDLERS))),
    cell("ub-08/composer-focus-field", "Composer, focus-visible on the field: the ring is drawn around the whole field, the send button inside it enabled (there is text)",
      foot({ text: "Yes, add the Pro plan", focus: "field" })),
    cell("ub-08/tasks", "Tasks: by the nine states the store holds, requested left out; a ready task the status read lists as held carries the held mark", part("Tasks", tasksSection(TASKS, none))),
    cell("ub-08/task-rows", "Task rows, alone: failed, and a long title", alone(rowList([taskRow(TASKS[7], none), taskRow(TASK_LONG, none)]))),
    cell("ub-08/model-consent", "Model: a choice that needs a consent: the warning, I consent, the command", settings("Model", modelSection(MODEL_CONSENT, HANDLERS))),
    cell("ub-08/profile-part", "Profile: the text, the count against 2,000, Save, the delegations line with its command", part("Profile", profileSection(PROFILE, HANDLERS))),
    cell("ub-08/memory-filter", "Memory: the filter on", memory({ items: MEMORY_ITEMS, filter: true })),
    cell("ub-08/memory-edit", "Memory: an item in edit", memory({ items: MEMORY_ITEMS, editing: { text: MEMORY_ITEMS[0].text } })),
    cell("ub-08/dialog-erase-memory", "Dialog: erase one memory (names the item, says what the erasure does not reach)",
      eraseMemoryDialog({ text: MEMORY_ITEMS[0].text, onCancel: none, onErase: none }).card),
    cell("ub-08/autonomy", "Autonomous work: warning, estimate, price date, models, rounds, skills, consent command, the agent-chains sentence and link, the opt-in",
      settings("Autonomous work", autonomySection(AUTONOMY, HANDLERS))),
    cell("ub-08/command", "Command block, alone: default and Copied",
      alone(commandBlock("openhora run-next --project northwind-site", HANDLERS.onCopy), commandBlock("openhora run-next --project northwind-site", HANDLERS.onCopy, { copied: true }))),
    cell("ub-08/tabs-focus", "Tab bar: focus-visible on the selected tab, the ring drawn inside it", tabBar("Now", true)),
    cell("ub-08/head", "Head: Ada, working. Avatar, name, role, Close; state, Follow, Pause", head(ADA)),
    cell("ub-08/composer-empty", "Composer, alone and empty, with its placeholder: the foot of the Chat tab, and only there; one rounded field filled with the sunken fill and, inside it at the bottom right, the icon-only send button, disabled while the field is empty; no divider above it; the lane answers, so no line above it",
      foot()),
    cell("ub-08/composer-max", "Composer, at its maximum: a message longer than 6 lines, the input stops at 6 lines and scrolls inside with its own scrollbar, left of the send button (the text never runs under it)",
      foot({ text: COMPOSER_MAX, rows: 7 })),
    cell("ub-08/composer-focus-send", "Composer, focus-visible on the send button: its own ring, the field unchanged", foot({ text: "Yes, add the Pro plan", focus: "send" })),
    cell("ub-08/lane-not-measured", "Composer: the lane does not answer, not measured (no command)", foot({ lane: { text: "not measured yet" } })),
    cell("ub-08/lane-off", "Composer: turned off in the terminal, with the ready command", foot({ lane: { text: "turned off in the terminal", command: "openhora lane on --project northwind-site" } })),
    cell("ub-08/timeline", "Timeline: today and yesterday, newest first, each entry with an icon in its marker (the step kind's, or the state's when there is no step), the agent (avatar and name, a link), the state word in its colour, with no square before it, the room chip right after the state word (the room where the entry's own agent was at that step; the state word cuts first on a narrow line, the chip is never cut) and the time at the right, then the request it belongs to as a link, then the step and its target (cut with an ellipsis), then the agent the step waits on, with its avatar, and nothing after it; Show more. A failed entry stays in place: the circle-x marker in the error soft style, \"failed\" in the error ink on the head line (rule 43)",
      part("Timeline", timelineSection(days("Ada", { failed: true }), HANDLERS))),
    cell("ub-08/timeline-entry-long", "Timeline entry, alone: a long step target",
      alone(timelineList([{ agent: "Ada", state: "working", room: "Engineering", time: "10:42", task: BUILD,
        step: { kind: "writing", target: "site/pricing/plans/compare/enterprise-and-team-plans-table-with-annual-discount.html" } }], HANDLERS))),
    cell("ub-08/model", "Model: the fixed model, the models with band and expected cost, auto and the default, the recommended mark", settings("Model", modelSection(MODEL, HANDLERS))),
    cell("ub-08/model-auto", "Model: an agent on auto, no consent, said in words", settings("Model", modelSection(MODEL_AUTO, HANDLERS))),
    cell("ub-08/memory", "Memory: newest first, the external-content filter, a mark, edit, erase, a tombstone, and the two erase controls", memory(MEMORY)),
    cell("ub-08/memory-none", "Memory: no memory yet", memory({ items: [] })),
    cell("ub-08/dialog-erase-all", "Dialog: Erase all memories (names the count)", eraseAllDialog({ agent: "Ada", count: 4, onCancel: none, onErase: none }).card),
    cell("ub-08/autonomy-no-estimate", "Autonomous work: no estimate yet, so no consent command", settings("Autonomous work", autonomySection(CHAINS, HANDLERS))),
    cell("ub-08/autonomy-auto", "Autonomous work: an agent on auto, plans released by proof only", settings("Autonomous work", autonomySection({ ...CHAINS, onAuto: true }, HANDLERS))),
    cell("ub-08/profile-save-refused", "Profile: save refused because the profile changed since the person read it (agents EDGE-11, REQ-35): the sentence stands in a soft error block above the field, the person's text is kept in the field and the new version stands under it",
      part("Profile", profileSection({ text: PROPOSED, newVersion: NEW_VERSION,
        error: "Not saved: the profile changed since you read it. Your text is kept; the new version is below." }, HANDLERS))),
    cell("ub-08/memory-edit-refused", "Memory: edit refused after the item changed (agents EDGE-18, Q-38): the person's text is kept in the editor, the sentence stands in a soft error block, Cancel and Save stay",
      memory({ items: MEMORY_ITEMS, editing: { text: MEMORY_ITEMS[0].text, error: "Not saved: this memory changed since you read it. Your text is kept." } })),
    cell("ub-08/proposal-refused", "Profile: proposal accept refused (agents EDGE-11): the proposal is kept with Accept and Reject, the section is reloaded and shows the profile as it is now",
      part("Profile", profileSection({ text: NEW_VERSION, proposal: PROFILE_PROPOSAL.proposal, delegations: DELEGATIONS,
        error: "The proposal was not accepted: the profile changed after it was made. The proposal is kept; the section was reloaded." }, HANDLERS))),
    cell("ub-08/not-in-config", "The drawer of an agent that is not in the configuration (agents EDGE-5, decisions EDGE-2): the head shows no state, Follow or Pause; the line \"not in the configuration\" stands in place of the state word; Needs you still lists its open decision, so it can be reached",
      drawer({ state: "ready", agent: { name: "Clara", role: "design", inConfig: false }, tab: "Now", now: { needs: [D_BANNER], now: { state: "idle", since: "" }, tasks: [], timeline: { days: [] } } }).el),
  );
}
