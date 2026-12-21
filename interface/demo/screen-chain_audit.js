// @ts-check
// SCREEN-9, the chain audit view, on the screens page: its two frames as the boards draw them (s9-c, s9-p), over the backdrop the page passes. The chain is
// the board's: started from the page, 3 of 5 hops, $0.42 of $2.00; Ada asks Clara (answered by agent Clara), Clara delivers the pricing cards, Ada asks
// Bruno (level N3, decided by Bruno under the delegation "weekly posts"). The chrome is the shared default, with the toasts standing beside the open drawer.
// Every name is made up; nothing is fetched.

import { createScreen } from "../js/screens/chain_audit.js";
import { auditHref } from "../js/blocks/audit-model.js";
import { CHROME, PROJECT, agentLook, dressDesk, dressPhone } from "./screens-data.js";

/** @typedef {import("../js/blocks/audit-model.js").Agent} Agent */
/** @typedef {import("../js/blocks/audit-model.js").Message} Message */
/** @typedef {import("../js/screens/chain_audit.js").ChainAuditModel} ChainAuditModel */

/** @type {Agent} */
const ADA = { id: "ada", name: "Ada", state: "working" };
/** @type {Agent} */
const BRUNO = { id: "bruno", name: "Bruno", state: "waiting" };
/** @type {Agent} */
const CLARA = { id: "clara", name: "Clara", state: "idle" };

/** @type {Message[]} */
const MESSAGES = [
  { from: ADA, to: CLARA, kind: "question", time: "10:38", text: "Which grid does the pricing page use?", provenance: "agent", resolution: { by: "agent", agent: CLARA } },
  { from: CLARA, to: ADA, kind: "delivery", time: "10:41", text: "Pricing cards in three sizes", provenance: "agent", paths: ["design/pricing-cards.png"] },
  { from: ADA, to: BRUNO, kind: "question", time: "10:44", text: "May the launch post name the new prices?", provenance: "agent", level: "N3",
    resolution: { by: "delegation", agent: BRUNO, delegation: "weekly posts" } },
];

/** The board's chain, opened from the feed (no way back). @type {ChainAuditModel} */
export const CHAIN = {
  open: true, state: "ready", back: null, auditHref: auditHref(PROJECT.id, { chain: "chain:page-1036" }),
  chain: { starter: "page", hops: 3, hopLimit: 5, spend: 0.42, budget: 2 }, messages: MESSAGES,
};

/** Each agent's drawer and each artifact's viewer, by route. */
const HANDLERS = {
  chain: { agentHref: (/** @type {string} */ agent) => `#/p/${PROJECT.id}/agent/${agent}`, pathHref: (/** @type {string} */ path) => `#/p/${PROJECT.id}/viewer?path=${encodeURIComponent(path)}` },
};

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, handlers: HANDLERS, agentLook });
  dressDesk(/** @type {import("./screens-data.js").DesktopFrame} */ (desk.frame), { toasts: { ...CHROME.toasts, shifted: true } });
  desk.set(CHAIN);

  const phone = createScreen({ layout: "phone", backdrop, handlers: HANDLERS, agentLook });
  dressPhone(/** @type {import("./screens-data.js").PhoneFrame} */ (phone.frame));
  phone.set(CHAIN);

  return {
    "s9-c": { el: desk.el, caption: "1440 px, default" },
    "s9-p": { el: phone.el, caption: "390 px, default" },
  };
}
