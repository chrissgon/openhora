// @ts-check
// The mount of SCREEN-7, the team channel (`#/p/<id>/team`): the bottom panel open on its Team tab. The panel, the conversation it shows and the send
// are the feed part's (`feed.js`): this mount draws the route from the shell's panel (`ctx.panel`) and calls the panel's handlers (`ctx.handlers.panel`),
// so that the Team column beside the Feed and the team route show one channel with one draft. On a computer the channel opens the base's own bottom panel
// on Team; on a phone it stands in the frame's sheet at full, and the sheet going down closes the route to the building. The channel is the conversation
// `team` (G-32, `models/team.js`). Its erase (G-37, a route the service does not have yet, read through the client under the client's mock rule) is this
// mount's: the erase control opens the erase dialog with the count of the channel's messages (the conversation read the panel holds, registered here with
// the same arguments, so that it is one read), and Erase sends `teamErase`, with the memories made from it when the box is checked; a refusal is said in
// the dialog and leaves it open.

import { createScreen } from "../../screens/team_channel.js";
import { CONVERSATION, agentHref, eraseOf } from "../models/team.js";
import { threadsOpen } from "../models/gaps.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../../screens/team_channel.js").TeamChannelHandlers} TeamChannelHandlers
 * @typedef {import("../../screens/team_channel.js").EraseModel} EraseModel
 * @typedef {import("../models/team.js").ConversationAnswer} ConversationAnswer
 */

/** The sentence of a refused erase: the service's own, else a plain one. @param {unknown} e */
function refusal(e) {
  const message = e && typeof e === "object" && "message" in e ? String(/** @type {{ message: unknown }} */ (e).message || "") : "";
  return message || "The service refused it.";
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  /** @type {ReturnType<typeof createScreen> | null} */
  let screen = null;
  /** @type {MountContext["frame"]} */
  let frame = null;
  /** @type {EraseModel | null} the erase dialog open now */
  let erase = null;
  /** @type {{ project: string, handle: { state: () => import("../reads.js").ReadState, release: () => void } } | null} the channel's conversation */
  let held = null;

  const panel = () => ctx.handlers.panel || {};
  const project = () => ctx.route.project || "";

  /** The conversation the channel shows, as the panel's read holds it. @returns {ConversationAnswer | null} */
  function conversation() {
    const state = held ? held.handle.state() : null;
    return state && state.value ? /** @type {ConversationAnswer} */ (state.value) : null;
  }

  /** Erase the channel (G-37): the dialog stays open, busy, until the service answers; a refusal is its failure line. @param {boolean} also */
  async function confirm(also) {
    const p = project();
    if (!erase || erase.busy || !p) return;
    erase = { ...erase, busy: true, failure: null };
    draw();
    try {
      await ctx.api.teamErase(p, { withMemories: also });
      erase = null;
    } catch (e) {
      erase = erase ? { ...erase, busy: false, failure: refusal(e) } : null;
    }
    draw();
  }

  /** @type {TeamChannelHandlers} */
  const handlers = {
    panel: {
      onTab: (tab) => { const fn = panel().onTab; if (fn) fn(tab); },
      onSend: (text) => { const fn = panel().onSend; if (fn) fn(text); },
      onErase: () => {
        if (!project()) return;
        erase = eraseOf(conversation());
        draw();
      },
      agentHref: (name) => (ctx.route.project ? agentHref(ctx.route.project, name) : "#"),
    },
    erase: {
      onCancel: () => { erase = null; draw(); },
      onConfirm: (also) => { confirm(also); },
    },
    // the phone's sheet went down with the channel: the route closes to the building
    onClose: () => ctx.close(),
  };

  /** Hold the channel's conversation of the route's project (the panel's own read, so no second request), and let an earlier one go. */
  function hold() {
    const p = project();
    if (!threadsOpen(ctx.api)) { if (held) held.handle.release(); held = null; return; }
    if (held && held.project === p) return;
    if (held) held.handle.release();
    erase = null;
    held = p ? { project: p, handle: ctx.reads.use({ project: p, read: "conversation" }, ctx.api.conversation, p, { conversation: CONVERSATION }) } : null;
  }

  function draw() {
    const next = ctx;
    if (!screen) return;
    if (!next.route.project) { screen.set(null); return; }
    screen.set({ newCount: next.panel.newCount, feed: next.panel.feed, team: next.panel.team, erase });
  }

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    if (!next.frame) return;
    if (next.frame !== frame) {
      if (screen) screen.set(null);
      frame = next.frame;
      screen = createScreen({ frame, handlers, agentLook: next.agentLook });
    }
    hold();
    draw();
  }

  return {
    update,
    dispose() {
      if (held) held.handle.release();
      held = null;
      erase = null;
      if (screen) screen.set(null);
      screen = null;
    },
  };
}
