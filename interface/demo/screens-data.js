// @ts-check
// The fictional data of the screens page that every screen shares: the chrome of the building view as the boards draw it by default (s3-c and s3-p,
// Northwind site chosen, Harbor app and Atlas docs beside it, Ada, Bruno and Clara at work, request #12 tracked, one decision toast), and the two helpers
// that put it into a frame. A screen's demo module takes these, changes what its board changes, and adds its own data in its own file. Every name here is
// made up; nothing is fetched.

/** @typedef {ReturnType<typeof import("../js/screens/frame.js").createDesktopFrame>} DesktopFrame */
/** @typedef {ReturnType<typeof import("../js/screens/frame.js").createPhoneFrame>} PhoneFrame */
/** @typedef {Parameters<ReturnType<typeof import("../js/blocks/topbar.js").createTopBar>["set"]>[0]} TopModel */
/** @typedef {Parameters<ReturnType<typeof import("../js/blocks/left-list.js").createLeftList>["set"]>[0]} ListModel */
/** @typedef {import("../js/blocks/follow-bar-model.js").FollowModel} FollowModel */
/** @typedef {Parameters<ReturnType<typeof import("../js/blocks/agent-rail.js").createAgentRail>["set"]>[0]} RailModel */
/** @typedef {Parameters<ReturnType<typeof import("../js/blocks/toasts.js").createToasts>["set"]>[0]} ToastsModel */
/** @typedef {import("../js/blocks/feed.js").PanelModel} PanelModel */
/** @typedef {Parameters<ReturnType<typeof import("../js/blocks/phone-shell.js").createPhoneShell>["set"]>[0]} PhoneModel */
/** @typedef {import("../js/office/art/character/appearance.js").Appearance} Appearance */
/**
 * @typedef {{ top: TopModel, list: ListModel, follow: FollowModel, rail: RailModel, toasts: ToastsModel, controls: { canEdit: boolean }, panel: PanelModel,
 *   phone: PhoneModel }} Chrome
 */

export const PROJECT = { id: "northwind-site", name: "Northwind site" };
export const PROJECTS = [PROJECT, { id: "harbor-app", name: "Harbor app" }, { id: "atlas-docs", name: "Atlas docs" }];

/** The fixed look of each fictional agent (the gallery's), so that a bust is the same on every load. */
/** @type {Record<string, Appearance>} */
const LOOKS = {
  ada: { skin: "#7a4a2b", hair: "#1d1d22", hairStyle: "side_part", eyes: "#6b5b8c", top: "#39c68b", topAccent: "#94dbbe", topStyle: "sweater", bottom: "#2b3445", shoes: "#e8e6e0", accessory: "glasses", accessoryColor: "#2e7d6b", lanyard: null, look: "f", facialHair: "none", bottomStyle: "shorts" },
  bruno: { skin: "#c98f5f", hair: "#1d1d22", hairStyle: "mohawk", eyes: "#252a33", top: "#c68239", topAccent: "#dbb994", topStyle: "blouse", bottom: "#4a5a6a", shoes: "#e8e6e0", accessory: "none", accessoryColor: "#2e7d6b", lanyard: null, look: "f", facialHair: "none", bottomStyle: "shorts" },
  clara: { skin: "#f1c9a5", hair: "#2a1b14", hairStyle: "pigtails", eyes: "#5a3a22", top: "#84c639", topAccent: "#badb94", topStyle: "shirt_tie", bottom: "#232834", shoes: "#20222a", accessory: "earrings", accessoryColor: "#2b2f3a", lanyard: null, look: "m", facialHair: "mustache", bottomStyle: "shorts" },
};

/** @param {string} agent */
export const agentLook = (agent) => LOOKS[agent.toLowerCase()];

/** @type {TopModel} */
const TOP = {
  projects: PROJECTS, selected: PROJECT.id,
  credentials: [
    { name: "main-key", unit: "usd", usdRecorded: 1.87, usdReserved: 0, runs: 0, limit: 4 },
    { name: "team-plan", unit: "runs", usdRecorded: 0.54, usdReserved: 0, runs: 5, limit: 12 },
  ],
  live: { usdPerMin: 0.04, tokPerMin: 18000 }, notLive: 2, inbox: { state: "ready", count: 4 }, inboxOpen: false,
  settings: { mode: "dark", bubbles: "important", daylight: "automatic", sound: false, seasons: true, storage: "ok", lan: false, disabled: false },
};

const PLACES = [
  { key: "instructions", name: "Instructions", icon: "file-text" }, { key: "held", name: "Held files", icon: "lock" }, { key: "routines", name: "Routines", icon: "repeat" },
  { key: "videos", name: "Videos", icon: "video" }, { key: "reminders", name: "Reminders", icon: "bell" },
  { key: "board-reception", name: "Reception board", icon: "layout-dashboard" }, { key: "board-engineering", name: "Engineering board", icon: "layout-dashboard" },
  { key: "board-marketing", name: "Marketing board", icon: "layout-dashboard" }, { key: "board-design", name: "Design board", icon: "layout-dashboard" },
  { key: "archive", name: "Archive", icon: "archive" }, { key: "control", name: "Control room", icon: "sliders-horizontal" },
  { key: "telegram", name: "Telegram", logo: "telegram" }, { key: "whatsapp", name: "WhatsApp", logo: "whatsapp" },
];

/** @type {ListModel} */
const LIST = {
  state: "ready", tab: "rooms", query: "", stateFilters: [], projectFilters: [], chosen: PROJECT.id, counters: { rooms: 7, agents: 4, working: 1 }, selected: null, open: true,
  projects: [
    { ...PROJECT, places: PLACES, areas: [
      { name: "Reception", agents: [{ name: "Reception", state: "idle", reception: true, runs: 0, cap: 4 }] },
      { name: "Engineering", agents: [{ name: "Ada", state: "working", activity: "writing site/pricing.html", decisions: 1, runs: 2, cap: 4 }] },
      { name: "Marketing", agents: [{ name: "Bruno", state: "waiting", activity: "waiting for a reply", decisions: 1, runs: 3, cap: 4 }] },
      { name: "Design", agents: [{ name: "Clara", state: "idle", runs: 1, cap: 4 }] },
    ] },
    PROJECTS[1], PROJECTS[2],
  ],
};

/** @type {FollowModel} */
const FOLLOW = {
  request: { id: 12, title: "Add the pricing page" }, open: 1, now: ["Engineering"],
  steps: [
    { title: "Write the pricing copy", agent: "Bruno", room: "Marketing", state: "done", agentState: "waiting" },
    { title: "Design the pricing cards", agent: "Clara", room: "Design", state: "done", agentState: "idle" },
    { title: "Build the pricing page", agent: "Ada", room: "Engineering", state: "running", agentState: "working" },
    { title: "Post the pricing launch on Telegram", agent: "Bruno", room: "Marketing", state: "waiting", agentState: "waiting" },
    { title: "Check the live page", agent: "Ada", room: "Engineering", state: "ready", agentState: "working" },
  ],
};

/** @type {RailModel} */
const RAIL = {
  project: PROJECT.name, selected: null,
  agents: [
    { id: "reception", room: "reception", state: "idle" },
    { id: "ada", room: "engineering", area: "Engineering", state: "working", task: { id: 12, number: 12, title: "Write the pricing page" },
      step: { icon: "pencil", word: "writing", target: "site/pricing.html" }, moreTasks: 1, decisions: 1 },
    { id: "bruno", room: "marketing", area: "Marketing", state: "waiting", decisions: 1 },
    { id: "clara", room: "design", area: "Design", state: "idle" },
  ],
};

/** @type {ToastsModel} */
const TOASTS = { items: [{ id: 41, project: PROJECT.id, projectName: PROJECT.name, kind: "effect", agent: "bruno", createdAt: "2026-12-17T11:50:00Z" }], closed: [], shifted: false };

/** @type {PanelModel} */
const PANEL = {
  view: "closed", tab: "feed", newCount: 3,
  feed: {
    state: "ready", days: [{ value: "today", label: "Today" }, { value: "yesterday", label: "Yesterday" }], day: "today", search: "", heading: "Today",
    lines: [
      { id: "l1", time: "10:42", kind: "doing", agent: "Ada", area: "Engineering", state: "working", text: "writing site/pricing.html" },
      { id: "l2", time: "10:41", kind: "decision", agent: "Bruno", area: "Marketing", state: "waiting", text: "opened · effect · Post the pricing launch on Telegram" },
      { id: "l3", time: "10:38", kind: "message", agent: "Ada", area: "Engineering", state: "working", to: { agent: "Clara", state: "idle" }, word: "question", text: "Which grid does the pricing page use?" },
      { id: "l4", time: "10:36", kind: "message", agent: "Clara", area: "Design", state: "idle", to: { agent: "Ada", state: "working" }, word: "delivery", text: "Pricing cards in three sizes" },
      { id: "l7", time: "10:12", kind: "task", agent: "Ada", area: "Engineering", state: "working", text: "Write the pricing copy · done", repeat: 3 },
      { id: "l8", time: "10:05", kind: "request", agent: "Reception", area: "Reception", state: "idle", text: "#12 Add the pricing page · created" },
    ],
  },
  team: { items: [], draft: "" },
};

/** @type {PhoneModel} */
const PHONE = { projects: PROJECTS, selected: PROJECT.id, inbox: { state: "ready", count: 4 }, credentials: TOP.credentials, live: TOP.live, notLive: TOP.notLive };

/** The default chrome. A demo module copies the part it changes (`{ ...CHROME.top, inbox: { state: "ready", count: 0 } }`) and never edits it in place. */
/** @type {Readonly<Chrome>} */
export const CHROME = Object.freeze({ top: TOP, list: LIST, follow: FOLLOW, rail: RAIL, toasts: TOASTS, controls: { canEdit: true }, panel: PANEL, phone: PHONE });

/**
 * Give every part a computer frame drew its model: the default chrome, with the parts `changes` replaces. The bottom panel's view is told to the frame too.
 * @param {DesktopFrame} frame
 * @param {Partial<Chrome>} [changes]
 */
export function dressDesk(frame, changes = {}) {
  const model = { ...CHROME, ...changes };
  if (frame.top) frame.top.set(model.top);
  if (frame.follow) frame.follow.set(model.follow);
  if (frame.list) frame.list.set(model.list);
  if (frame.rail) frame.rail.set(model.rail);
  if (frame.toasts) frame.toasts.set(model.toasts);
  if (frame.controls) frame.controls.set(model.controls);
  if (frame.panel) { frame.panel.set(model.panel); frame.setPanel(model.panel.view); }
  return frame;
}

/**
 * The same for a phone frame: the shell's icon bar and spend row, the follow bar, the agents' row, the toasts and the feed's line.
 * @param {PhoneFrame} frame
 * @param {Partial<Chrome>} [changes]
 */
export function dressPhone(frame, changes = {}) {
  const model = { ...CHROME, ...changes };
  frame.shell.set(model.phone);
  if (frame.follow) frame.follow.set(model.follow);
  if (frame.list) frame.list.set(model.list);
  if (frame.rail) frame.rail.set(model.rail);
  if (frame.toasts) frame.toasts.set(model.toasts);
  if (frame.panel) frame.panel.set(model.panel);
  return frame;
}
