// @ts-check
// The screens page's demo of SCREEN-28 Decisions agents took on a day: its two boards drawn with fictional data. Both open the decisions agents took on
// 2026-11-29 from the feed's day summary line: two reviews approved between agents, and the two decisions Ada took under the delegation "pricing-reviews"
// past the first 10 the feed shows (12 that day). On the computer (s28-c) the default chrome stands around it with no toast waiting; on the phone (s28-p)
// the list is in the bottom sheet at half. Every name is made up; nothing is fetched.

import { createScreen } from "../js/screens/day_decisions.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "./screens-data.js";

/** @typedef {import("../js/blocks/task-detail-model.js").DayItem} DayItem */

/** The reviews approved between agents that day. */
/** @type {DayItem[]} */
export const REVIEWS = [
  { id: 41, kind: "review", title: "Review the pricing page copy", task: "#12 · Build the pricing page", time: "11:40" },
  { id: 42, kind: "review", title: "Review the launch post", task: "#13 · Write the launch post", time: "15:05" },
];

/** The decisions taken under a delegation past the first 10 the feed shows. */
/** @type {DayItem[]} */
export const DELEGATED = [
  { id: 51, kind: "question", title: "Which plan is the default on the pricing page?", agent: "Ada", agentState: "working", delegation: "pricing-reviews", time: "16:20" },
  { id: 52, kind: "question", title: "May the annual discount show on the plans table?", agent: "Ada", agentState: "working", delegation: "pricing-reviews", time: "17:45" },
];

/** @type {import("../js/screens/day_decisions.js").DayDecisionsModel} */
export const MODEL = { day: { state: "ready", day: "2026-11-29", reviews: REVIEWS, delegated: DELEGATED, delegatedTotal: 12 } };

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const quiet = { ...CHROME.toasts, items: [] };

  const desk = createScreen({ layout: "desk", backdrop, agentLook });
  dressDesk(/** @type {import("./screens-data.js").DesktopFrame} */ (desk.frame), { toasts: quiet });
  desk.set(MODEL);

  const phone = createScreen({ layout: "phone", backdrop, agentLook });
  dressPhone(/** @type {import("./screens-data.js").PhoneFrame} */ (phone.frame), { toasts: quiet });
  phone.set(MODEL);

  return {
    "s28-c": { el: desk.el, caption: "1440 px, default" },
    "s28-p": { el: phone.el, caption: "390 px, default" },
  };
}
