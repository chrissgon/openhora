// @ts-check
// The screens page's demo of SCREEN-27 Demo copy frame: the ribbon "Demo · fictional data" with Start over over the building view of Northwind site, on a
// computer (s27-c) and on the phone (s27-p), while the autopilot plays. The chrome is the shared default (screens-data.js), as the boards draw it under
// the ribbon; the phone board draws no decision toast, so the phone's stack is given none. Every name is made up; nothing is fetched.

import { createScreen } from "../js/screens/demo_copy_frame.js";
import { CHROME, agentLook, dressDesk, dressPhone } from "./screens-data.js";

/** @typedef {import("./screens-data.js").DesktopFrame} DesktopFrame */
/** @typedef {import("./screens-data.js").PhoneFrame} PhoneFrame */

/** The ribbon's words, verbatim from the boards. */
export const RIBBON_WORDS = { label: "This is a demo with fictional data", badge: "Demo · fictional data", next: "Next step", startOver: "Start over" };

/** The boards' captions, by frame. */
export const CAPTIONS = { "s27-c": "1440 px, autopilot playing", "s27-p": "390 px, autopilot playing" };

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, words: RIBBON_WORDS, agentLook });
  desk.set({ reduced: false });
  dressDesk(/** @type {DesktopFrame} */ (desk.frame));

  const phone = createScreen({ layout: "phone", backdrop, words: RIBBON_WORDS, agentLook });
  phone.set({ reduced: false });
  dressPhone(/** @type {PhoneFrame} */ (phone.frame), { toasts: { ...CHROME.toasts, items: [] } });

  return {
    "s27-c": { el: desk.el, caption: CAPTIONS["s27-c"] },
    "s27-p": { el: phone.el, caption: CAPTIONS["s27-p"] },
  };
}
