// @ts-check
// The screens page's demo of SCREEN-12, the channel panel: the Telegram channel of Northwind site, running, opened over the building as its two boards draw
// it (s12-c and s12-p). On the computer the panel stands in the right drawer and the toast stands left of it; on the phone it is in the bottom sheet at
// half and no toast is shown. Every name, command and figure is fictional.

import { createScreen } from "../js/screens/channel_panel.js";
import { CHROME, dressDesk, dressPhone, agentLook } from "./screens-data.js";

/** @typedef {import("../js/blocks/place-channel.js").ChannelModel} ChannelModel */

/** The Telegram channel of the boards: running, two profiles that speak through it, one widening waiting to be accepted in the terminal. */
/** @type {ChannelModel} */
export const TELEGRAM = {
  state: "ready", platform: "Telegram", channel: "running", lastActivity: "10:00 today", noticeMode: "text", publicAddress: "not needed",
  command: { label: "Start", text: "openhora serve --project northwind-site --messaging telegram" },
  leave: ["The text of each card sent to a listed sender", "The files you attach to a reply"],
  never: ["The bot token", "Lines from senders who are not listed", "Your projects' files"],
  senders: [
    { profile: "owner", senders: 2, groups: [["release", "lets a held task go"], ["approve-effect-send", "approves an effect that sends"]] },
    { profile: "the channel's default", senders: 1, groups: [["release", "lets a held task go"]] },
  ],
  widening: [{ group: "approve-effect-send", profile: "owner", meaning: "approves an effect that sends" }],
  interpreter: true,
};

/** @type {import("./screens.js").FramesOf} */
export function frames({ backdrop }) {
  const desk = createScreen({ layout: "desk", backdrop, agentLook });
  dressDesk(/** @type {import("./screens-data.js").DesktopFrame} */ (desk.frame), { toasts: { ...CHROME.toasts, shifted: true } });
  desk.set({ channel: TELEGRAM });

  const phone = createScreen({ layout: "phone", backdrop, agentLook });
  dressPhone(/** @type {import("./screens-data.js").PhoneFrame} */ (phone.frame), { toasts: { ...CHROME.toasts, items: [] } });
  phone.set({ channel: TELEGRAM });

  return {
    "s12-c": { el: desk.el, caption: "1440 px, running" },
    "s12-p": { el: phone.el, caption: "390 px, running" },
  };
}
