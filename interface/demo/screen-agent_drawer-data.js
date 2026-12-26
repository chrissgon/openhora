// @ts-check
// The fictional data of SCREEN-4's demo: Ada's drawer as the boards s4-c, s4-p, s4-c-chat and s4-p-chat draw it (Now and Chat), and her Profile and Settings
// for the flows that start on this screen (FLOW-8 to FLOW-13). Every name, figure and command is made up; nothing is fetched.

/** @typedef {import("../js/blocks/agent-drawer.js").DrawerModel} DrawerModel */
/** @typedef {import("../js/blocks/agent-now.js").Decision} Decision */
/** @typedef {import("../js/blocks/agent-now.js").Entry} Entry */
/** @typedef {import("../js/blocks/agent-chat.js").Message} Message */

export const ADA = Object.freeze({ name: "Ada", role: "engineering", state: "working" });

/** @type {Decision} */
const PLANS = { id: 1, kind: "question", title: "Which plans go on the pricing page?", age: "3 min" };
const CHAT_PLANS = { id: 1, kind: "question", title: `#1 \u00b7 ${PLANS.title}`, label: `question #1 \u00b7 ${PLANS.title}` };      // the row under a chat answer: its number, no age

const BUILD = { id: 12, title: "Build the pricing page" };

/** @type {Entry[]} */
const TODAY = [
  { agent: "Ada", state: "working", room: "Engineering", time: "10:42", task: BUILD, step: { kind: "writing", target: "site/pricing.html" } },
  { agent: "Ada", state: "waiting", room: "Engineering", time: "10:31", task: BUILD, step: { kind: "waiting for a reply", target: "" } },
  { agent: "Ada", state: "working", room: "Engineering", time: "10:20", task: BUILD, step: { kind: "waiting for a reply", target: "" }, with: { agent: "Clara", state: "idle" } },
  { agent: "Ada", state: "working", room: "Engineering", time: "10:12", task: BUILD, step: { kind: "reading", target: "docs/plan.md" } },
  { agent: "Ada", state: "idle", room: "Reception", time: "09:50" },
];

/** @type {Entry[]} */
const YESTERDAY = [
  { agent: "Ada", state: "working", room: "Engineering", time: "17:02", task: { id: 9, title: "Move the guides to the new layout" }, step: { kind: "running a check", target: "" } },
  { agent: "Ada", state: "idle", room: "Break room", time: "17:40" },
];

/** The Now tab: Needs you, Now, Tasks and Timeline (s4-c, s4-p). */
export const NOW = {
  needs: [PLANS],
  now: {
    state: "working", since: "12 min", slots: { used: 2, total: 3 }, acting: { mode: "supervised", configured: "autonomous" },
    running: [
      { id: 12, title: "Write the pricing page", age: "4 min", mark: "by consent", step: { kind: "writing", target: "site/pricing.html" } },
      { id: 14, title: "Check the pricing copy", age: "1 min", mark: "reviewed by peers" },
    ],
  },
  tasks: [
    { id: 12, state: "running", title: "Write the pricing page", age: "4 min" },
    { id: 13, state: "waiting", title: "Choose the plans for the pricing page", age: "3 min" },
    { id: 15, state: "ready", title: "Add the questions to the pricing page", age: "20 min", held: true },
    { id: 16, state: "ready", title: "Resize the hero image", age: "35 min" },
    { id: 17, state: "planned", title: "Publish the pricing page", age: "1 h" },
    { id: 18, state: "blocked", title: "Update the sitemap", age: "2 h" },
    { id: 10, state: "done", title: "Draft the plans table", age: "2 h" },
    { id: 11, state: "failed", title: "Build the preview", age: "35 min" },
    { id: 8, state: "cancelled", title: "Rename the logo files", age: "3 h" },
  ],
  timeline: { days: [{ label: "Today", entries: TODAY }, { label: "Yesterday", entries: YESTERDAY }], more: true },
};

/** @type {Message[]} */
const MESSAGES = [
  { id: 1, from: "person", text: "Can you add the Pro plan to the pricing page?", time: "10:40" },
  { id: 2, from: "agent", text: "Yes. I am writing it into the plans table now.", time: "10:41" },
  { id: 3, from: "person", text: "And keep the price list to one line per plan.", time: "10:42", status: "queued" },
  { id: 4, from: "agent", time: "10:43", clamped: true,
    text: "The pricing page now has the three plans and one clear price list. I wrote the plans table first, then the comparison, and I am checking the copy of each plan against the brand guide before I add the frequently asked questions at the foot of the page. I will tell you when it is ready to read." },
  { id: 5, from: "agent", text: "I need your answer to this before I finish the pricing page.", time: "10:43", decisions: [CHAT_PLANS] },
  { id: 6, from: "person", time: "10:44", status: "not sent",
    text: "Thanks. Please also check the Atlas docs link, then move the plans table above the questions and put the annual discount note under it." },
  { id: 7, from: "system", text: "(answered from the sources: request 12)" },
];

/** The Chat tab: the conversation with Ada, the lane answering, so no line above the composer (s4-c-chat, s4-p-chat). */
export const CHAT = { messages: MESSAGES, lane: null };

const DELEGATIONS = { names: "pricing-reviews", command: "openhora delegations --agent ada" };

/** The Profile tab (FLOW-9 and FLOW-10): the profile with an open proposal, the stats, and the memory. */
export const PROFILE = {
  profile: {
    text: "Ada builds the pages of the Northwind site. She asks before she changes a price and never publishes on her own.",
    proposal: { by: "Clara", state: "idle", text: "Ada builds the pages of the Northwind site and checks the copy of each page against the brand guide. She asks before she changes a price and never publishes on her own." },
    delegations: DELEGATIONS,
  },
  stats: {
    meters: [
      { label: "Runs today", used: "3", cap: "20", value: "3 / 20", pct: "15%", split: true, parts: [{ share: 10, text: "2 subscription" }, { share: 5, text: "1 metered" }] },
      { label: "Spend today", used: "$0.84", cap: "$2.00", value: "$0.84 / $2.00", pct: "42%", parts: [{ share: 35, text: "$0.70 recorded" }, { share: 7, text: "up to $0.14 reserved" }] },
    ],
    cards: [{ icon: "layers", n: 3, word: "slots" }, { icon: "clock", n: 1, word: "queued" }, { icon: "circle-pause", n: 1, word: "held" }],
  },
  memory: {
    items: [
      { id: 1, text: "The pricing page shows three plans: Starter, Pro and Team.", date: "24 Nov", source: "chat with Dana", writer: { agent: "Ada" } },
      { id: 2, text: "The prices are listed in pricing-notes.", date: "24 Nov", source: "pricing-notes", writer: { agent: "Ada" }, external: true },
      { id: 3, text: "The release notes of 2.4 asked for a shorter plans table.", date: "23 Nov", source: "review of Harbor app", writer: { word: "review" } },
      { tomb: "erased on 23 Nov by Dana" },
    ],
  },
};

/** How many of Ada's memories were made from her chat, for the erase dialog of the chat. */
export const CHAT_MEMORIES = 2;

const ENDED = [
  { name: "pricing-posts", how: "ended by you in the terminal", date: "20 Nov" },
  { name: "launch-posts", how: "replaced by approval 7", date: "12 Nov" },
];
const APPROVAL = { name: "telegram-posts", bounds: "policies/telegram-posts.json", expires: "30 Nov", actions: 2, command: "openhora revoke-policy telegram-posts --agent ada" };
const MODELS = [
  { id: "example-model-a", band: "reliable", cost: "$0.04", recommended: true },
  { id: "example-model-b", band: "watch", cost: "$0.02" },
  { id: "example-model-c", band: "needs a test", cost: "$0.01" },
];

/** The Settings tab (FLOW-8, FLOW-11 and FLOW-12): the mode with its standing approvals, the model, and autonomous work. */
export const SETTINGS = {
  mode: {
    mode: "autonomous", description: "Reviews are released when the skill is proven, effects still ask you", narrower: ["milestones", "supervised", "stopped"],
    wider: [{ mode: "autonomous-with-policy", command: "openhora set-mode ada autonomous-with-policy" }],
    approvals: [{ ...APPROVAL, covers: true }], ended: ENDED,
  },
  model: { fixed: "example-model-a", chosen: "example-model-a", models: MODELS },
  autonomy: {
    holders: "The terminal, the page and 1 messaging sender profile", project: "Northwind site",
    estimate: { cost: "$0.12", prices: "24 Nov", reviewer: "example-model-b", tiebreaker: "example-model-a", rounds: 2, skills: "code: review-code · copy: review-copy",
      command: "openhora give-consent ada --mode autonomous-work" },
    peer: { on: true, command: "openhora peer-review ada --off" },
  },
};

/**
 * Ada's drawer on a tab, every tab's data in it so that the tab bar opens each one.
 * @param {string} tab
 * @returns {DrawerModel}
 */
export function adaDrawer(tab) {
  return { state: "ready", agent: { ...ADA }, tab, now: NOW, chat: CHAT, profile: PROFILE, settings: SETTINGS };
}
