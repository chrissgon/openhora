// @ts-check
// The mount of SCREEN-26, the phone layout (every building route at 899 px wide or less, D-13). C-1 owns this file from wave 4 on, with the phone's model
// (`models/phone.js`) and the world; until then it is the stub the shell (B-1) left. It draws the phone layout with the chrome the shell gives
// (`ctx.chrome`) over a plain world, and the shell's notice for the service's state (the plan's section 3.5): the service unreachable names the address
// the page was opened on, a project not accepted gives the accept command to copy.

import { h } from "../../dom.js";
import { createScreen } from "../../screens/phone_layout.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../../screens/phone_layout.js").PhoneLayoutModel} PhoneLayoutModel
 * @typedef {import("../../blocks/phone-shell.js").PhoneNotice} PhoneNotice
 */

/** The shell's notice for the service's state, or none. @param {MountContext} ctx @returns {PhoneNotice | null} */
export function noticeOf(ctx) {
  const { state, command } = ctx.service;
  if (state === "unreachable") return { kind: "unreachable", address: ctx.address };
  if (state === "not-accepted" && command) return { kind: "not-accepted", command };
  return null;
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  const screen = createScreen({ layout: "phone", backdrop: () => h("div"), handlers: first.handlers, agentLook: first.agentLook });

  /** @param {MountContext} next */
  function update(next) {
    const chrome = next.chrome;
    /** @type {PhoneLayoutModel} */
    const model = {
      phone: chrome.phone, follow: chrome.follow.request ? chrome.follow : null, rail: chrome.rail, toasts: chrome.toasts, panel: next.panel, list: chrome.list,
    };
    screen.set(model);
    if (screen.frame) screen.frame.shell.setNotice(noticeOf(next));
  }

  return { el: screen.el, frame: screen.frame, update, dispose() {} };
}
