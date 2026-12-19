// @ts-check
// The mount of SCREEN-7, the team channel (`#/p/<id>/team`): the bottom panel open on its Team tab. The panel, the conversation it shows and the send
// are the feed part's (`feed.js`): this mount draws the route from the shell's panel (`ctx.panel`) and calls the panel's handlers (`ctx.handlers.panel`),
// so that the Team column beside the Feed and the team route show one channel with one draft. On a computer the channel opens the base's own bottom panel
// on Team; on a phone it stands in the frame's sheet at full, and the sheet going down closes the route to the building. In v1 the channel is the
// project's conversation (D-10); the erase dialog is never opened, since the team erase is not in the service yet (G-37).

import { createScreen } from "../../screens/team_channel.js";
import { agentHref } from "../models/team.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../../screens/team_channel.js").TeamChannelHandlers} TeamChannelHandlers
 */

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  /** @type {ReturnType<typeof createScreen> | null} */
  let screen = null;
  /** @type {MountContext["frame"]} */
  let frame = null;

  const panel = () => ctx.handlers.panel || {};
  /** @type {TeamChannelHandlers} */
  const handlers = {
    panel: {
      onTab: (tab) => { const fn = panel().onTab; if (fn) fn(tab); },
      onSend: (text) => { const fn = panel().onSend; if (fn) fn(text); },
      onErase: () => { const fn = panel().onErase; if (fn) fn(); },
      agentHref: (name) => (ctx.route.project ? agentHref(ctx.route.project, name) : "#"),
    },
    // the phone's sheet went down with the channel: the route closes to the building
    onClose: () => ctx.close(),
  };

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    if (!next.frame) return;
    if (next.frame !== frame) {
      if (screen) screen.set(null);
      frame = next.frame;
      screen = createScreen({ frame, handlers, agentLook: next.agentLook });
    }
    if (!screen) return;
    if (!next.route.project) { screen.set(null); return; }
    screen.set({ newCount: next.panel.newCount, feed: next.panel.feed, team: next.panel.team, erase: null });
  }

  return {
    update,
    dispose() {
      if (screen) screen.set(null);
      screen = null;
    },
  };
}
