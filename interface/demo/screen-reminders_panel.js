// @ts-check
// The screens page's demo of SCREEN-17, the reminders panel: the reminders of Northwind site opened over the building as its two boards draw them (s17-c
// and s17-p), the default state: the Waiting tab chosen with its two reminders soonest first and Forget on each, Not sent with its three, About reminders
// closed. On the computer the panel stands in the right drawer; on the phone it fills the bottom sheet at full. Neither board shows a toast. Every name,
// time and figure is fictional.

import { createScreen } from "../js/screens/reminders_panel.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "./screens-data.js";

/** @typedef {import("../js/blocks/place-reminders.js").RemindersModel} RemindersModel */
/** @typedef {import("../js/blocks/place-reminders.js").ReminderFormModel} ReminderFormModel */

/** The reminders of the boards: two waiting (one made by You, one by Ada), three not sent in the last 7 days, and the clock and the limits. */
/** @type {RemindersModel} */
export const REMINDERS = {
  state: "ready", canWrite: true,
  waiting: [
    { id: 7, when: "Today 10:15 · Europe/Lisbon", text: "Send the pricing review to Dana.", meta: "#7 · open · for owner on Telegram · made by You" },
    { id: 8, when: "Tomorrow 09:00 · Europe/Lisbon", text: "Check the Harbor app build.", meta: "#8 · open · for owner on WhatsApp · made by",
      maker: { name: "Ada", state: "working", href: "#/p/northwind-site/agent/ada" } },
  ],
  notSent: [
    { id: 6, text: "#6 · Call the printer", meta: "cancelled by You 3 min ago" },
    { id: 5, text: "#5 · Post the launch thread", meta: "missed: it fired more than 6 hours late" },
    { id: 4, text: "#4 · Ask Dana for the logo", meta: "dropped: the recipient left the configuration" },
  ],
  about: [["Clock", "09:41"], ["Zone", "Europe/Lisbon"], ["Open at most", "100 in the project"], ["A chat a day", "30"], ["Text", "300 characters"], ["Late window", "6 h"]],
};

/** The form of a new reminder: the listed senders that hold the group reminders. */
/** @type {ReminderFormModel} */
export const FORM = { recipients: ["owner, Telegram", "owner, WhatsApp"] };

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, agentLook });
  dressDesk(/** @type {import("./screens-data.js").DesktopFrame} */ (desk.frame), { toasts: { ...CHROME.toasts, items: [] } });
  desk.set({ reminders: REMINDERS, form: FORM });

  const phone = createScreen({ layout: "phone", backdrop, agentLook });
  dressPhone(/** @type {import("./screens-data.js").PhoneFrame} */ (phone.frame), { toasts: { ...CHROME.toasts, items: [] } });
  phone.set({ reminders: REMINDERS, form: FORM });

  return {
    "s17-c": { el: desk.el, caption: "1440 px, default" },
    "s17-p": { el: phone.el, caption: "390 px, default" },
  };
}
