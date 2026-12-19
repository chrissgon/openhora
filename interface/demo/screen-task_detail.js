// @ts-check
// The screens page's demo of SCREEN-8 Request and task detail: its two boards drawn with fictional data. Both open Ada's task "Build the preview" (t-0415)
// from the feed's task line: it failed when its run #88 passed its time limit, and the read gives the command that retries it with a longer one. On the
// computer (s8-c) the default chrome stands around it, with the toasts shifted left of the drawer; on the phone (s8-p) it is in the bottom sheet at half,
// with no toast waiting. Every name is made up; nothing is fetched.

import { createScreen } from "../js/screens/task_detail.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "./screens-data.js";

/** @typedef {import("../js/blocks/task-detail-model.js").Task} Task */

/** The task of both boards, as the read gives it. */
/** @type {Task} */
export const TASK = {
  id: "t-0415", title: "Build the preview", state: "failed",
  runs: [{ number: 88, skill: "build-page 1.2.0", state: "failed", time: "10:05", failure: "Timed out", duration: "30 min", cost: 0.42,
    sentence: "The run passed its time limit of 30 minutes.", command: "openhora retry --task t-0415 --timeout 60m --project northwind-site" }],
};

/** @type {import("../js/screens/task_detail.js").TaskDetailModel} */
const MODEL = { detail: { kind: "task", state: "ready", task: TASK } };

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, agentLook });
  dressDesk(/** @type {import("./screens-data.js").DesktopFrame} */ (desk.frame), { toasts: { ...CHROME.toasts, shifted: true } });
  desk.set(MODEL);

  const phone = createScreen({ layout: "phone", backdrop, agentLook });
  dressPhone(/** @type {import("./screens-data.js").PhoneFrame} */ (phone.frame), { toasts: { ...CHROME.toasts, items: [] } });
  phone.set(MODEL);

  return {
    "s8-c": { el: desk.el, caption: "1440 px, default" },
    "s8-p": { el: phone.el, caption: "390 px, default" },
  };
}
