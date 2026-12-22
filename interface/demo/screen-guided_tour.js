// @ts-check
// The screens page's demo of SCREEN-25 Guided tour: the boards s25-c and s25-p, the tour at step 2 of 5 over the building view's default chrome, the
// spotlight on the inbox icon with its count of four and the owl's bubble under it. The step's text is the boards' fictional example; the chrome is the
// shared one, with no toast on the phone, as its board draws none.

import { createScreen } from "../js/screens/guided_tour.js";
import { CHROME, agentLook } from "./screens-data.js";

/** The step the boards draw: the inbox icon, step 2 of 5. */
export const STEP = Object.freeze({ step: 2, count: 5, text: "Everything that waits for you is counted here.", target: /** @type {"top.inbox"} */ ("top.inbox") });

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, agentLook });
  desk.set({ ...CHROME, tour: STEP });
  // the board draws the focus that a step's opening moves onto the bubble's text: a still ring here, as the block gallery draws it
  desk.tour.parts.text.classList.add("is-focus");

  const phone = createScreen({ layout: "phone", backdrop, agentLook });
  phone.set({ ...CHROME, toasts: { ...CHROME.toasts, items: [] }, tour: STEP });

  return {
    "s25-c": { el: desk.el, caption: "1440 px, step 2 of 5" },
    "s25-p": { el: phone.el, caption: "390 px, step 2 of 5" },
  };
}
