// @ts-check
// The screens page's demo of SCREEN-20, the control room's Connections tab: the control room of Northwind site opened over the building as its two boards
// draw it (s20-c and s20-p), the default state: two widening items waiting for review with the accept command, four groups, three requirement classes (one
// found, two missing), two secrets found, the system, five starters of agent-chains (two hold it), the quick conversation not measured, and two paired
// phones (one active, one expired). On the computer the control room stands in the wide drawer, the decision toast beside it; on the phone it fills the
// bottom sheet at full. Every name, command, hash and time is fictional.

import { createScreen } from "../js/screens/control_connections.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "./screens-data.js";

/** @typedef {import("../js/screens/control_connections.js").ConnectionsModel} ConnectionsModel */

/** The tab as the boards draw it. */
/** @type {ConnectionsModel} */
export const CONNECTIONS = {
  state: "ready",
  widening: {
    items: [
      { place: "Telegram", channel: "messaging", group: "approve-effect-send, for the profile owner", meaning: "approves an effect that sends" },
      { place: "The page", channel: "page", group: "agent-chains, for the page", meaning: "lets the page start a chain of agents" },
    ],
    command: "openhora accept-config --widen --project northwind-site --widening-sha256 9d2c41ab07f3e5c8d61b0a74e92f38c5b1d7a60e4f2c9b8837a5d1e06c3f4b92",
  },
  groups: [
    { group: "release", channels: "page, messaging", meaning: "lets a held task go", notice: null },
    { group: "approve-effect-send", channels: "messaging", meaning: "approves an effect that sends", notice: "widening not accepted" },
    { group: "agent-chains", channels: "page, mcp", meaning: "lets a starter begin a chain", notice: null },
    { group: "interpret", channels: "messaging", meaning: "lets a line reach the interpreter", notice: null },
  ],
  classes: [
    { name: "generator:image", provider: "provider-one", found: true, note: "ready", skills: ["build-page", "write-post"] },
    { name: "publisher:chat", provider: "provider-two", found: false, note: "no key found", skills: ["write-post"] },
    { name: "integration:issue-tracker", provider: null, found: false, note: "no integration set", skills: ["build-page"] },
  ],
  secrets: [
    { name: "main-key", found: true, where: "environment" },
    { name: "team-plan", found: true, where: "credentials folder" },
  ],
  system: {
    image: { word: "present", tone: "success", note: "matches the evidence" }, platform: "macOS, arm64", verdicts: { word: "ok", tone: "success" },
    warnings: "1: the sources folder is not set",
  },
  holders: [
    { starter: "the terminal", kind: "starter", holds: true, command: null },
    { starter: "the page", kind: "starter", holds: false, command: "openhora grant agent-chains --starter page --project northwind-site" },
    { starter: "the MCP mode", kind: "starter", holds: false, command: "openhora grant agent-chains --starter mcp --project northwind-site" },
    { starter: "owner", kind: "profile", holds: true, command: null },
    { starter: "weekly-digest", kind: "routine", holds: false, command: "openhora grant agent-chains --starter weekly-digest --project northwind-site" },
  ],
  lane: {
    state: "not-measured", cause: "Cause: the route’s text changed since you accepted it.", route: "provider-one", model: "example-model-a",
    leaves: [
      "The agent’s profile and the newest part of its conversation.",
      "Its working memory: its tasks, their state and what they wait for.",
      "Memory items and the passages of sources that the search finds.",
    ],
    retention: "The route keeps requests for 30 days.",
    command: { label: "Turn it off for the whole project", command: "openhora lane-off --project northwind-site" },
  },
  phones: [
    { label: "Dana's phone", paired: "30 Nov 09:12", last: "30 Nov 10:40", expires: "30 Nov 21:12", state: "active", command: "openhora revoke-device dana-phone" },
    { label: "Tablet", name: "the tablet", paired: "29 Nov 18:03", last: "29 Nov 18:20", expires: "30 Nov 06:03", state: "expired", command: "openhora revoke-device tablet" },
  ],
};

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, agentLook });
  dressDesk(/** @type {import("./screens-data.js").DesktopFrame} */ (desk.frame), { toasts: { ...CHROME.toasts, shifted: true } });
  desk.set({ connections: CONNECTIONS });

  const phone = createScreen({ layout: "phone", backdrop, agentLook });
  dressPhone(/** @type {import("./screens-data.js").PhoneFrame} */ (phone.frame));
  phone.set({ connections: CONNECTIONS });

  return {
    "s20-c": { el: desk.el, caption: "1440 px, default" },
    "s20-p": { el: phone.el, caption: "390 px, default" },
  };
}
