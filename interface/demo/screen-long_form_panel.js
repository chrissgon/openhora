// @ts-check
// The screens page's demo of SCREEN-16, the long-form panel: the standing instructions of Northwind site, opened from the Reception's notice board over the
// building, as its two boards draw them (s16-c and s16-p). On the computer the panel stands in the right drawer, no toast is shown and the feed stays closed;
// on the phone it is in the bottom sheet at full. Every name and sentence is fictional.

import { createScreen } from "../js/screens/long_form_panel.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "./screens-data.js";

/** The project's standing instructions, the boards' text (110 characters). */
export const INSTRUCTIONS = "Write in plain English. Every page links back to the pricing page. Never publish a post without Dana's review.";

/** @type {import("../js/screens/long_form_panel.js").LongForm} */
export const FORM = { kind: "instructions", model: { state: "ready", text: INSTRUCTIONS } };

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, agentLook });
  dressDesk(/** @type {import("./screens-data.js").DesktopFrame} */ (desk.frame), { toasts: { ...CHROME.toasts, items: [] } });
  desk.set({ form: FORM });

  const phone = createScreen({ layout: "phone", backdrop, agentLook });
  dressPhone(/** @type {import("./screens-data.js").PhoneFrame} */ (phone.frame), { toasts: { ...CHROME.toasts, items: [] } });
  phone.set({ form: FORM });

  return {
    "s16-c": { el: desk.el, caption: "1440 px, default" },
    "s16-p": { el: phone.el, caption: "390 px, default" },
  };
}
