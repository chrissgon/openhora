// @ts-check
// The screens page's demo of SCREEN-6 Activity feed, the bottom panel's Feed tab opened: the boards s6-c (1440 px, the bottom panel open at half) and s6-p
// (390 px, the sheet at half), drawn over the backdrop the page passes, on the shared chrome of screens-data.js. Only the bottom panel changes from the
// default chrome: open on the Feed tab with the whole day (nine lines, the summary of the decisions agents took last) and the Team column beside it; on the
// phone no toast stands over the world, as the board draws it. Every name here is made up; a mention is written from its parts, so no file holds a handle.

import { createDeskScreen, createPhoneScreen } from "../js/screens/activity_feed.js";
import { CHROME, PROJECT, dressDesk, dressPhone, agentLook } from "./screens-data.js";

/** @typedef {import("../js/screens/activity_feed.js").ActivityFeedModel} ActivityFeedModel */
/** @typedef {import("../js/blocks/feed-model.js").FeedLine} FeedLine */
/** @typedef {import("../js/blocks/team.js").TeamItem} TeamItem */

/** The day's lines, newest first, as the boards write them. */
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

const ROUTE = `#/p/${PROJECT.id}`;

/** The team channel beside the Feed on the computer, as the board writes it. */
/** @type {TeamItem[]} */
export const TEAM = [
  { kind: "person", parts: [{ mention: "Ada" }, " add the Pro plan to the pricing page, and ask ", { mention: "Clara" }, " for the cards in three sizes."], time: "10:02" },
  { kind: "agent", agent: "Reception", state: "idle", time: "10:02",
    parts: ["I made ", { link: "one plan", href: `${ROUTE}/decision/40` }, " for request #12, Add the pricing page: a task for Ada. Clara is not in the plan: it has no design task."] },
  { kind: "system", text: "10:05 · plan approved", href: `${ROUTE}/chain/12` },
  { kind: "system", text: "10:12 · task done · Write the pricing copy", href: `${ROUTE}/chain/12` },
  { kind: "person", parts: [{ mention: "Ada" }, " keep the price list to one line per plan."], time: "10:42", status: "queued" },
];

/** The screen's model: today, three new lines, the whole day and the channel. */
/** @type {ActivityFeedModel} */
export const MODEL = {
  newCount: 3,
  feed: { ...CHROME.panel.feed, day: "today", search: "", heading: "Today", lines: LINES },
  team: { items: TEAM, draft: "" },
};

/** The board's captions. */
export const CAPTIONS = Object.freeze({ "s6-c": "1440 px, the bottom panel open at half", "s6-p": "390 px, the sheet at half" });

const agentHref = (/** @type {string} */ agent) => `#/p/${PROJECT.id}/agent/${agent.toLowerCase()}`;

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createDeskScreen({ backdrop, agentLook, handlers: { panel: { agentHref } } });
  dressDesk(desk.frame);
  desk.set(MODEL);
  const phone = createPhoneScreen({ backdrop, agentLook, handlers: { panel: { agentHref } } });
  dressPhone(phone.frame, { toasts: { ...CHROME.toasts, items: [] } });
  phone.set(MODEL);
  return {
    "s6-c": { el: desk.el, caption: CAPTIONS["s6-c"] },
    "s6-p": { el: phone.el, caption: CAPTIONS["s6-p"] },
  };
}
