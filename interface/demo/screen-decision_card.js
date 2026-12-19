// @ts-check
// The screens page's demo of SCREEN-5 Decision card: the frames of its boards, s5-c and s5-p, drawn with fictional data. Bruno's effect (the post of the
// pricing launch on Telegram) is open by its exact content: in the right drawer over the building on a computer, in the bottom sheet at full on the phone.
// The chrome is the building view's default (screens-data.js) with one change the boards make: the decision's toast is gone, since its card is open. The
// exact content is the board's, with the page's address written without its scheme (no file of the demo names one).

import { createScreen } from "../js/screens/decision_card.js";
import { CHROME, PROJECT, agentLook, dressDesk, dressPhone } from "./screens-data.js";

/** @typedef {import("../js/blocks/decision-card.js").CardModel} CardModel */
/** @typedef {import("./screens-data.js").DesktopFrame} DesktopFrame */
/** @typedef {import("./screens-data.js").PhoneFrame} PhoneFrame */

const PUBLISH = "Telegram · Northwind channel\nThe pricing page is live: three plans, one clear price list. northwind.example/pricing";

/** The decision the boards open: Bruno's effect, the one the default chrome's toast announced (id 41). A screen copies it and never edits it in place. */
/** @type {CardModel} */
export const EFFECT = {
  id: 41, kind: "effect", title: "Post the pricing launch on Telegram", hash: "fictional-hash-of-the-content", agent: { key: "bruno", name: "Bruno", state: "waiting" },
  projectName: PROJECT.name, age: "1 h", actions: ["approved", "rejected"], effect: { variant: "publish", text: PUBLISH },
};

/** The chrome of the boards: the building view's, without the toast of the decision whose card is open. */
const CHANGES = { toasts: { ...CHROME.toasts, items: [] } };

/** @param {string} agent */
const agentHref = (agent) => `#/p/${PROJECT.id}/agent/${agent}`;

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, agentLook, handlers: { card: { agentHref } } });
  dressDesk(/** @type {DesktopFrame} */ (desk.frame), CHANGES);
  desk.set({ card: EFFECT });

  const phone = createScreen({ layout: "phone", backdrop, agentLook, handlers: { card: { agentHref } } });
  dressPhone(/** @type {PhoneFrame} */ (phone.frame), CHANGES);
  phone.set({ card: EFFECT });

  return {
    "s5-c": { el: desk.el, caption: "1440 px, default" },
    "s5-p": { el: phone.el, caption: "390 px, default" },
  };
}
