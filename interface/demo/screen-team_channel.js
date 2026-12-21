// @ts-check
// The screens page's demo of SCREEN-7, the team channel: the bottom panel open on its Team tab, drawn as its boards draw it (s7-c, the computer, the Team
// first and the Feed beside it; s7-p, the phone, the sheet at full with the Team alone), over the building view's default chrome. The erase control works
// here as FLOW-35 goes: it opens "Erase the team channel", Cancel closes it, and Erase shows the in-flight line and then the erased channel, its lines kept
// as tombstones. Every name is made up and nothing is sent: the handlers change this module's own copy of the data and draw it again.

import { createScreen } from "../js/screens/team_channel.js";
import { dressDesk, dressPhone, agentLook } from "./screens-data.js";

/** @typedef {import("../js/screens/team_channel.js").TeamChannelModel} TeamChannelModel */
/** @typedef {import("../js/blocks/team.js").TeamItem} TeamItem */
/** @typedef {import("../js/blocks/feed-model.js").FeedLine} FeedLine */

const ROUTE = "#/p/northwind-site";
const agentHref = (/** @type {string} */ agent) => `${ROUTE}/agent/${agent.toLowerCase()}`;

/** The day's feed lines the board draws in the Feed column, newest first. */
/** @type {FeedLine[]} */
export const LINES = [
  { id: "l1", time: "10:42", kind: "doing", agent: "Ada", area: "Engineering", state: "working", text: "writing site/pricing.html" },
  { id: "l2", time: "10:41", kind: "decision", agent: "Bruno", area: "Marketing", state: "waiting", text: "opened · effect · Post the pricing launch on Telegram" },
  { id: "l3", time: "10:38", kind: "message", agent: "Ada", area: "Engineering", state: "working", to: { agent: "Clara", state: "idle" }, word: "question", text: "Which grid does the pricing page use?" },
  { id: "l4", time: "10:36", kind: "message", agent: "Clara", area: "Design", state: "idle", to: { agent: "Ada", state: "working" }, word: "delivery", text: "Pricing cards in three sizes" },
  { id: "l5", time: "10:31", kind: "message", agent: "Bruno", area: "Marketing", state: "waiting", to: { agent: "Ada", state: "working" }, word: "request", text: "Add the launch date to the pricing page" },
  { id: "l6", time: "10:24", kind: "message", agent: "Ada", area: "Engineering", state: "working", to: { agent: "Bruno", state: "waiting" }, word: "notice", text: "The pricing page is staged on the preview" },
  { id: "l7", time: "10:12", kind: "task", agent: "Ada", area: "Engineering", state: "working", text: "Write the pricing copy · done", repeat: 3 },
  { id: "l8", time: "10:05", kind: "request", agent: "Reception", area: "Reception", state: "idle", text: "#12 Add the pricing page · created" },
  { id: "l9", time: "Today", kind: "summary", text: "Decisions agents took today: 2 reviews approved, 12 decided under a delegation" },
];

/** The team channel the board draws: the person's request, the reception's plan, two system lines and the person's queued line. */
/** @type {TeamItem[]} */
export const MESSAGES = [
  { kind: "person", parts: [{ mention: "Ada" }, " add the Pro plan to the pricing page, and ask ", { mention: "Clara" }, " for the cards in three sizes."], time: "10:02" },
  { kind: "agent", agent: "Reception", state: "idle", time: "10:02",
    parts: ["I made ", { link: "one plan", href: `${ROUTE}/decision/40` }, " for request #12, Add the pricing page: a task for Ada. Clara is not in the plan: it has no design task."] },
  { kind: "system", text: "10:05 · plan approved", href: `${ROUTE}/chain/12` },
  { kind: "system", text: "10:12 · task done · Write the pricing copy", href: `${ROUTE}/chain/12` },
  { kind: "person", parts: [{ mention: "Ada" }, " keep the price list to one line per plan."], time: "10:42", status: "queued" },
];

/** The channel once erased (UB-05b, "Erased"): the erased lines stay as tombstones with the day and who erased them. */
/** @type {TeamItem[]} */
export const ERASED = [
  { kind: "tomb", text: "erased on 23 Nov by Dana" },
  { kind: "tomb", text: "erased on 23 Nov by Dana" },
  { kind: "tomb", text: "erased on 23 Nov by Dana" },
  { kind: "system", text: "10:30 · the team channel was erased" },
];

/** What the erase dialog names: the channel's messages and the memories made from them (UB-09, "Destructive: erase the team channel"). */
export const ERASE = Object.freeze({ messages: 12, memories: 3 });

/** The screen's model as the boards draw it. */
/** @returns {TeamChannelModel} */
export function boardModel() {
  return {
    newCount: 3,
    feed: { state: "ready", days: [{ value: "today", label: "Today" }, { value: "yesterday", label: "Yesterday" }], day: "today", search: "", heading: "Today", lines: LINES },
    team: { items: MESSAGES, draft: "" },
    erase: null,
  };
}

/**
 * One frame of the screen, live: the erase control opens the dialog, Cancel closes it, Erase sends nothing and shows the erased channel after the in-flight
 * line. `wait` holds the answer back for as long as the in-flight line is shown.
 * @param {"desk" | "phone"} layout
 * @param {import("../js/screens/frame.js").Backdrop} backdrop
 * @param {(done: () => void) => void} [wait]
 */
export function drawScreen(layout, backdrop, wait = (done) => { setTimeout(done, 1200); }) {
  let model = boardModel();
  const draw = (/** @type {Partial<TeamChannelModel>} */ change) => { model = { ...model, ...change }; screen.set(model); };
  const screen = createScreen({
    layout, backdrop, agentLook,
    handlers: {
      panel: { agentHref, onErase: () => draw({ erase: { ...ERASE } }) },
      erase: {
        onCancel: () => draw({ erase: null }),
        onConfirm: () => {
          draw({ erase: { ...ERASE, busy: true } });
          wait(() => draw({ erase: null, team: { items: ERASED, draft: "" } }));
        },
      },
    },
  });
  /** @type {import("./screens-data.js").PanelModel} */
  const panel = { view: layout === "desk" ? "open" : "closed", tab: "team", newCount: model.newCount, feed: model.feed, team: model.team };
  if (layout === "desk") dressDesk(/** @type {import("./screens-data.js").DesktopFrame} */ (screen.frame), { panel });
  else dressPhone(/** @type {import("./screens-data.js").PhoneFrame} */ (screen.frame), { panel });
  screen.set(model);
  return screen;
}

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  return {
    "s7-c": { el: drawScreen("desk", backdrop).el, caption: "1440 px, the bottom panel open on its Team tab" },
    "s7-p": { el: drawScreen("phone", backdrop).el, caption: "390 px, the sheet at full" },
  };
}
