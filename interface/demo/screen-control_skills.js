// @ts-check
// The screens page's demo of SCREEN-18, the Control room's Skills tab: its two frames (s18-c and s18-p) drawn over the building's default chrome with the
// board's fictional data. On a computer the toasts stand beside the open drawer, as the board draws them; everything else in the chrome is the default.
// Every name here is made up and every domain is .example; nothing is fetched.

import { createScreen } from "../js/screens/control_skills.js";
import { CHROME, dressDesk, dressPhone, agentLook, PROJECT } from "./screens-data.js";

/** @typedef {import("../js/screens/control_skills.js").SkillsModel} SkillsModel */

/** The Skills tab as the boards draw it: three skills in scope, build-page open on its three models, one imported skill, the interpreter in force. */
/** @type {SkillsModel} */
export const SKILLS = {
  areas: ["engineering", "design", "marketing"],
  open: ["build-page"],
  choice: { skill: "build-page", auto: "example-model-a", recommended: "example-model-a" },
  skills: [
    { name: "build-page", version: "1.2.0", area: "engineering", band: "reliable", models: [
      { model: "example-model-a", marks: ["recommended", "auto"], band: "reliable", cause: "full test passed", score: "0.86", mean: "0.91", runs: "9", evidence: "lab",
        price: "3 / 15 per M", cost: "$0.04" },
      { model: "example-model-b", band: "watch", cause: "score under 0.70", score: "0.62", mean: "0.78", runs: "6", evidence: "local", price: "1 / 4 per M", cost: "$0.01" },
      { model: "example-model-c", band: "needs a test", cause: "no full test yet", score: null, mean: null, runs: "0", evidence: "community", price: "no price known", cost: null },
    ] },
    { name: "check-links", version: "1.0.1", area: "marketing", band: "watch", models: [
      { model: "example-model-a", band: "watch", cause: "case pending", score: "0.74", mean: "0.83", runs: "6", evidence: "lab", price: "3 / 15 per M", cost: "$0.02" },
    ] },
    { name: "write-post", version: "0.3.0", area: "marketing", band: "needs a test", models: [
      { model: "example-model-b", band: "needs a test", cause: "no full test yet", score: null, mean: null, runs: "0", evidence: "lab", price: "1 / 4 per M", cost: "$0.01" },
    ] },
  ],
  checks: { measurement: "ok", image: "ok" },
  imported: [{
    name: "summarize-notes", origin: "notes-tools.example", commit: "e4f1a7c", step: "vetted", audit: { word: "no concern", tone: "success" }, keys: "1 assumed",
    area: "marketing", owner: { name: "Clara", state: "idle" }, band: { model: "example-model-a", band: "needs a test", marks: ["preliminary", "your machine only"] },
    held: ["No full test of this skill on your machine yet."],
    command: `openhora skill-test summarize-notes --model example-model-a --project ${PROJECT.id}`,
    next: `openhora skill-audit summarize-notes --project ${PROJECT.id}`,
  }],
  interpreter: {
    status: { word: "in force", tone: "success", language: "English" },
    daily: { model: "example-model-a", provider: "provider-one", retention: "provider-one keeps nothing after the reply" },
    fallback: { model: "example-model-b", provider: "provider-two", retention: "provider-two keeps a line for 30 days" },
    bands: [
      { model: "example-model-a", route: "daily", language: "English", band: "reliable", tone: "success" },
      { model: "example-model-b", route: "fallback", language: "English", band: "below the gate", tone: "muted" },
      { model: "example-model-a", route: "daily", language: "Spanish", band: "needs a run", tone: "error" },
    ],
    leaves: ["A plain line from a messaging sender who holds talk or interpret, sent to the daily route after the sender was told.", "A line typed on the page or in the terminal never reaches it."],
    profiles: [["interpret", "owner"], ["interpret-fallback", "the channel's default"]],
    turnOn: "Conversation is on by default once the project's configuration is accepted. A sender can turn it off with /conversation off.",
    command: `openhora accept-config --widen --project ${PROJECT.id}`,
  },
};

/** Copy a command with the browser's clipboard; false when the browser refuses it. @param {string} text */
async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

const handlers = { onCopy: copy, agentHref: (/** @type {string} */ name) => `#/p/${PROJECT.id}/agent/${name.toLowerCase()}` };

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, handlers, agentLook });
  dressDesk(/** @type {import("./screens-data.js").DesktopFrame} */ (desk.frame), { toasts: { ...CHROME.toasts, shifted: true } });
  desk.set(SKILLS);
  const phone = createScreen({ layout: "phone", backdrop, handlers, agentLook });
  dressPhone(/** @type {import("./screens-data.js").PhoneFrame} */ (phone.frame));
  phone.set(SKILLS);
  return {
    "s18-c": { el: desk.el, caption: "1440 px, default" },
    "s18-p": { el: phone.el, caption: "390 px, default" },
  };
}
