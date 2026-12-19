// @ts-check
// SCREEN-7, the team channel: the bottom panel open on its Team tab (boards s7-c and s7-p).
// On the computer it is the building view's chrome (the frame) with the bottom panel open at half the free height, the Team tab selected, so the Team column
// stands first, on the left, and the Feed second, each half the panel's width (UB-05, UB-05b). On the phone it is the phone shell with its sheet at full,
// holding the Feed, Team and Replay tabs, Team selected, and the team channel's column alone (the board draws no feed column on the phone).
// The control that erases the channel calls its handler; while the model carries `erase`, the erase dialog of UB-09 ("Erase the team channel") stands over
// the screen, and its Cancel, Close, Escape and Erase call the erase handlers (FLOW-35). The screen draws and calls its handlers: it sends nothing, reads
// nothing and stores nothing.

import { h } from "../dom.js";
import { createTabs } from "../blocks/feed.js";
import { createTeam } from "../blocks/team.js";
import { createDialog, eraseBody } from "../blocks/dialog.js";
import { createDesktopFrame, createPhoneFrame } from "./frame.js";

/** The screen's own words: the erase dialog's (UB-09, "Destructive: erase the team channel") and the name of the phone's sheet. */
export const TEAM_CHANNEL_WORDS = Object.freeze({
  sheet: "Team",
  eraseTitle: "Erase the team channel",
  cancel: "Cancel",
  erase: "Erase",
  erasing: "Erasing...",
});

/**
 * The lead sentence of the erase dialog: "This erases the team channel's 12 messages for good. 3 memories were made from them."
 * @param {number} messages
 * @param {number} memories
 */
export function eraseLead(messages, memories) {
  const what = `This erases the team channel's ${messages} ${messages === 1 ? "message" : "messages"} for good.`;
  if (memories <= 0) return what;
  return `${what} ${memories} ${memories === 1 ? "memory was" : "memories were"} made from ${messages === 1 ? "it" : "them"}.`;
}

/**
 * The erase dialog's state: how many messages it erases and how many memories were made from them (the check box "Erase these memories too" is offered when
 * there is one or more; `checked` is its first state), `busy` while the erase is sent, `failure` the line of the last failed try.
 * @typedef {{ messages: number, memories: number, checked?: boolean, busy?: boolean, failure?: string | null }} EraseModel
 */

/**
 * The screen's model: the bottom panel's data (the pill's count, the feed's column, the team channel) and the erase dialog, open while `erase` is set.
 * After Cancel, Close or Escape the screen takes the dialog away itself and calls `onCancel`; the caller then sets `erase` to null.
 * @typedef {{ newCount: number, feed: import("../blocks/feed.js").FeedModel, team: import("../blocks/team.js").TeamModel, erase?: EraseModel | null }} TeamChannelModel
 */

/**
 * The frame's handlers, and the erase dialog's: `onCancel` (Cancel, Close or Escape) and `onConfirm` (Erase, with whether the memories go too).
 * @typedef {import("./frame.js").FrameHandlers & { erase?: { onCancel?: () => void, onConfirm?: (alsoMemories: boolean) => void } }} TeamChannelHandlers
 */

const none = () => {};

/**
 * The erase dialog over a frame: made when the model asks for it, its body redrawn only when what it says changes (so the check box keeps its state and the
 * focus), taken away when the model drops it.
 * @param {(node: HTMLElement | null, place?: import("./frame.js").OverlayPlace) => void} setOverlay
 * @param {{ onCancel?: () => void, onConfirm?: (alsoMemories: boolean) => void }} handlers
 */
function eraseDialog(setOverlay, handlers) {
  const onCancel = handlers.onCancel || none;
  const onConfirm = handlers.onConfirm || none;
  /** @type {{ dialog: ReturnType<typeof createDialog>, check: HTMLInputElement | null, said: string } | null} */
  let open = null;

  function drop() {
    if (!open) return;
    const { dialog } = open;
    open = null;
    dialog.set({ busy: false });
    dialog.shut();
    setOverlay(null);
  }

  function cancelled() {
    drop();
    onCancel();
  }

  /** @param {EraseModel | null | undefined} erase */
  function set(erase) {
    if (!erase) { drop(); return; }
    if (!open) {
      const dialog = createDialog({ title: TEAM_CHANNEL_WORDS.eraseTitle, safe: TEAM_CHANNEL_WORDS.cancel,
        act: { word: TEAM_CHANNEL_WORDS.erase, tone: "error", busy: TEAM_CHANNEL_WORDS.erasing },
        onSafe: cancelled, onClose: cancelled, onAct: () => onConfirm(Boolean(open && open.check && open.check.checked)) });
      open = { dialog, check: null, said: "" };
      setOverlay(dialog.el, "dialog");
      dialog.open();
    }
    const said = JSON.stringify([erase.messages, erase.memories, erase.failure || null]);
    if (said !== open.said) {
      const checked = open.check ? open.check.checked : Boolean(erase.checked);
      const body = eraseBody({ lead: eraseLead(erase.messages, erase.memories), memoriesToo: erase.memories > 0, checked, failure: erase.failure || null });
      open.check = body.check;
      open.said = said;
      open.dialog.set({ body: body.nodes, busy: Boolean(erase.busy) });
    } else {
      open.dialog.set({ busy: Boolean(erase.busy) });
    }
  }

  return { set, dialog: () => (open ? open.dialog : null) };
}

/**
 * SCREEN-7. `layout` "desk" draws the computer frame (s7-c), "phone" the phone frame (s7-p).
 * @param {{ layout: "desk" | "phone", backdrop: import("./frame.js").Backdrop, handlers?: TeamChannelHandlers, agentLook?: import("./frame.js").LookOf }} options
 */
export function createScreen({ layout, backdrop, handlers = {}, agentLook }) {
  if (layout === "phone") return phoneScreen({ backdrop, handlers, agentLook });
  const frame = createDesktopFrame({ backdrop, handlers, agentLook });
  const erase = eraseDialog(frame.setOverlay, handlers.erase || {});

  /** @param {TeamChannelModel} model */
  function set({ newCount, feed, team, erase: eraseModel = null }) {
    if (frame.panel) {
      frame.panel.set({ view: "open", tab: "team", newCount, feed, team });
      frame.setPanel("open");
    }
    erase.set(eraseModel);
  }

  return { el: frame.el, set, frame, team: frame.panel ? frame.panel.team : null, dialog: erase.dialog };
}

/**
 * The phone frame: the sheet at full with the tabs and the team channel's column.
 * @param {{ backdrop: import("./frame.js").Backdrop, handlers: TeamChannelHandlers, agentLook?: import("./frame.js").LookOf }} options
 */
function phoneScreen({ backdrop, handlers, agentLook }) {
  const frame = createPhoneFrame({ backdrop, handlers, agentLook });
  const panel = handlers.panel || {};
  const tabs = createTabs((tab) => (panel.onTab || none)(tab));
  // the board draws no "Team" row under the tabs: the erase control stands at the right end of the tab row
  const team = createTeam({ onErase: panel.onErase || none, onSend: panel.onSend || none, onDraft: panel.onDraft, agentHref: panel.agentHref || (() => "#"), agentLook },
    { head: false });
  // no landmark of its own: the sheet's region ("Team, full") and the team block's ("Team") already name it, a third would only repeat the name
  const card = h("section", { class: "pui-card wb-scr-07-pcard" },
    h("div", { class: "pui-card-header wb-scr-07-phead" }, tabs.el, h("span", { class: "wb-scr-07-gap" }), team.erase), h("div", { class: "wb-scr-07-pteam" }, team.el));
  frame.shell.sheet.open({ el: card, name: TEAM_CHANNEL_WORDS.sheet, kind: "conversation" });
  const erase = eraseDialog(frame.setOverlay, handlers.erase || {});

  /** @param {TeamChannelModel} model */
  function set({ newCount, feed, team: teamModel, erase: eraseModel = null }) {
    // the sheet's one line, shown again when the sheet is closed: the feed's closed line
    if (frame.panel) frame.panel.set({ view: "closed", tab: "team", newCount, feed, team: teamModel });
    tabs.select("team");
    team.set(teamModel);
    erase.set(eraseModel);
  }

  return { el: frame.el, set, frame, team, dialog: erase.dialog };
}
