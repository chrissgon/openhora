// @ts-check
// The screens page's demo of SCREEN-4, the agent drawer: Ada's drawer open over the building's default chrome, on the Now tab (s4-c, s4-p) and on the Chat
// tab (s4-c-chat, s4-p-chat). The chrome changes only where the boards change it: Ada is the selected row of the left list, her avatar in the rail takes the
// open drawer's tint, and the decision toast stands beside the drawer. The tab bar, a reply shown whole, the memory's filter and edit and the erase dialogs
// work in the page; every other control does nothing here. Nothing is fetched.

import { createScreen } from "../js/screens/agent_drawer.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "./screens-data.js";
import { adaDrawer, CHAT_MEMORIES } from "./screen-agent_drawer-data.js";

/** @typedef {import("./screens-data.js").DesktopFrame} DesktopFrame */
/** @typedef {import("./screens-data.js").PhoneFrame} PhoneFrame */

/** Where a link of the drawer goes on this page: the section of the screen it opens. @type {Record<string, string>} */
const SECTIONS = { agent: "#screen-04", task: "#screen-08", team: "#screen-07", guide: "#screen-24", audit: "#screen-10", holders: "#screen-21" };

/** Copy a command when the browser lets the page do it; say no otherwise. @param {string} text */
function copy(text) {
  const clip = typeof navigator !== "undefined" ? navigator.clipboard : undefined;
  return clip ? clip.writeText(text).then(() => true, () => false) : false;
}

const HANDLERS = { drawer: { href: (/** @type {string} */ kind) => SECTIONS[kind] || "#", onCopy: copy } };

/** @param {Parameters<import("./screens.js").FramesOf>[0]["backdrop"]} backdrop @param {string} tab */
function desk(backdrop, tab) {
  const screen = createScreen({ layout: "desk", backdrop, agentLook, handlers: HANDLERS });
  dressDesk(/** @type {DesktopFrame} */ (screen.frame), {
    list: { ...CHROME.list, selected: "Ada" }, rail: { ...CHROME.rail, selected: "ada" }, toasts: { ...CHROME.toasts, shifted: true },
  });
  screen.set({ drawer: adaDrawer(tab), chatMemories: CHAT_MEMORIES });
  return screen.el;
}

/** @param {Parameters<import("./screens.js").FramesOf>[0]["backdrop"]} backdrop @param {string} tab */
function phone(backdrop, tab) {
  const screen = createScreen({ layout: "phone", backdrop, agentLook, handlers: HANDLERS });
  dressPhone(/** @type {PhoneFrame} */ (screen.frame), { rail: { ...CHROME.rail, selected: "ada" } });
  screen.set({ drawer: adaDrawer(tab), chatMemories: CHAT_MEMORIES, sheet: tab === "Chat" ? "full" : "half" });   // the board's position; the sheet itself keeps the last one chosen
  return screen.el;
}

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  return {
    "s4-c": { el: desk(backdrop, "Now"), caption: "1440 px, default" },
    "s4-p": { el: phone(backdrop, "Now"), caption: "390 px, default" },
    "s4-c-chat": { el: desk(backdrop, "Chat"), caption: "1440 px, the Chat tab" },
    "s4-p-chat": { el: phone(backdrop, "Chat"), caption: "390 px, the Chat tab, sheet at full" },
  };
}
