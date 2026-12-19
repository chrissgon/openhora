// @ts-check
// The screens page's demo of SCREEN-15, the room board: the Engineering board of Northwind site opened over the building as its two boards draw it (s15-c
// and s15-p). On the computer the panel stands in the right drawer and the toast stands left of it; on the phone it is in the bottom sheet at half and no
// toast is shown. Every name, command and figure is fictional.

import { createScreen } from "../js/screens/room_board.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "./screens-data.js";

/** @typedef {import("../js/blocks/place-board.js").BoardModel} BoardModel */

/** The Engineering board of the boards: one question waiting for the person, a held task and a planned one to do, one running, one done today. */
/** @type {BoardModel} */
export const ENGINEERING = {
  state: "ready", room: "Engineering",
  waiting: [{ id: "t31", title: "Which plans go on the pricing page?", agent: "Ada", state: "waiting for you", extra: "waits for you: question" }],
  todo: [
    { id: "t32", title: "Check the links of the pricing page", agent: "Ada", state: "ready", held: { reason: "slots full", command: "openhora tasks --held --project northwind-site" } },
    { id: "t33", title: "Write the plan cards", agent: "Ada", state: "planned" },
  ],
  doing: [{ id: "t34", title: "Build the pricing table", agent: "Ada", state: "running" }],
  done: [{ id: "t30", title: "Set up the page skeleton", agent: "Ada", state: "done" }],
};

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, agentLook });
  dressDesk(/** @type {import("./screens-data.js").DesktopFrame} */ (desk.frame), { toasts: { ...CHROME.toasts, shifted: true } });
  desk.set({ board: ENGINEERING });

  const phone = createScreen({ layout: "phone", backdrop, agentLook });
  dressPhone(/** @type {import("./screens-data.js").PhoneFrame} */ (phone.frame), { toasts: { ...CHROME.toasts, items: [] } });
  phone.set({ board: ENGINEERING });

  return {
    "s15-c": { el: desk.el, caption: "1440 px, default" },
    "s15-p": { el: phone.el, caption: "390 px, default" },
  };
}
