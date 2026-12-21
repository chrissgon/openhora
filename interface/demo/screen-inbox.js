// @ts-check
// The screens page's demo of SCREEN-29 Inbox (boards s29-c and s29-p): "Waiting for you" open over the Northwind site building, four decisions in three
// projects, the chosen project's group first with its oldest decision, Bruno's effect, expanded to its exact content. The chrome is the building view's
// default, with the top bar's inbox icon shown open; the board draws no decision toast (the one toast's decision is the card open in the drawer). Every name
// is made up and every domain is .example; the exact content's address is written without its scheme, as the blocks' gallery writes it (no file of the
// demo holds an absolute address); nothing is fetched.

import { createScreen } from "../js/screens/inbox.js";
import { CHROME, PROJECT, PROJECTS, agentLook, dressDesk, dressPhone } from "./screens-data.js";

/** @typedef {import("../js/blocks/inbox-model.js").InboxItem} InboxItem */

/** The moment the boards are drawn at: the ages "1 h", "3 min", "2 h" and "25 min" are counted from it. */
export const NOW = "2026-12-17T12:00:00Z";

const [, HARBOR, ATLAS] = PROJECTS;

/** The four decisions the boards draw. @type {InboxItem[]} */
export const ITEMS = [
  {
    id: 41, project: PROJECT.id, projectName: PROJECT.name, kind: "effect", title: "Post the pricing launch on Telegram", agent: "bruno", createdAt: "2026-12-17T11:00:00Z",
    content: {
      label: "Exact content", name: "Exact content",
      text: "Telegram · Northwind channel\nThe pricing page is live: three plans, one clear price list. northwind.example/pricing",
      actions: [["approved", "Approve"], ["rejected", "Reject"]],
    },
  },
  { id: 42, project: PROJECT.id, projectName: PROJECT.name, kind: "question", title: "Which plans go on the pricing page?", agent: "ada", createdAt: "2026-12-17T11:57:00Z" },
  { id: 51, project: HARBOR.id, projectName: HARBOR.name, kind: "review", title: "Review the release notes for 2.4", agent: "clara", createdAt: "2026-12-17T10:00:00Z" },
  { id: 61, project: ATLAS.id, projectName: ATLAS.name, kind: "plan", title: "Move the guides to the new layout", agent: "ada", createdAt: "2026-12-17T11:35:00Z" },
];

/** The screen's model as the boards draw it. */
export function model() {
  return { open: true, inbox: { state: /** @type {"ready"} */ ("ready"), items: ITEMS.map((item) => ({ ...item })), chosen: PROJECT.id, now: new Date(NOW) } };
}

/** The chrome the boards change: the inbox icon open, and no toast. */
const TOP = { ...CHROME.top, inboxOpen: true };
const TOASTS = { ...CHROME.toasts, items: [] };

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  /** @type {import("./screens-data.js").DesktopFrame | null} */
  let deskFrame = null;
  // the top bar's inbox icon follows the drawer: open while it stands, closed once it goes (the screen tells, the demo re-sets the top bar)
  /** @param {boolean} inboxOpen */
  const icon = (inboxOpen) => { if (deskFrame && deskFrame.top) deskFrame.top.set({ ...TOP, inboxOpen }); };
  const desk = createScreen({ layout: "desk", backdrop, agentLook, handlers: { inbox: {
    onOpen() { icon(true); desk.set(model()); },
    onClose() { icon(false); },
  } } });
  deskFrame = /** @type {import("./screens-data.js").DesktopFrame} */ (desk.frame);
  dressDesk(deskFrame, { top: TOP, toasts: TOASTS });
  desk.set(model());

  /** @type {import("./screens-data.js").PhoneFrame | null} */
  let phoneFrame = null;
  // the icon bar's inbox icon follows the sheet the same way
  /** @param {boolean} inboxOpen */
  const phoneIcon = (inboxOpen) => { if (phoneFrame) phoneFrame.shell.set({ ...CHROME.phone, inboxOpen }); };
  const phone = createScreen({ layout: "phone", backdrop, agentLook, handlers: { inbox: {
    onOpen() { phoneIcon(true); phone.set(model()); },
    onClose() { phoneIcon(false); },
  } } });
  phoneFrame = /** @type {import("./screens-data.js").PhoneFrame} */ (phone.frame);
  dressPhone(phoneFrame, { phone: { ...CHROME.phone, inboxOpen: true } });
  phone.set(model());

  return {
    "s29-c": { el: desk.el, caption: "1440 px, default" },
    "s29-p": { el: phone.el, caption: "390 px, default" },
  };
}
