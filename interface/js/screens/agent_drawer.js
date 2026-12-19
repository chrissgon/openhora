// @ts-check
// SCREEN-4, the agent drawer (boards s4-c, s4-p, s4-c-chat and s4-p-chat): the building's chrome with one agent's drawer (UB-08) open over it. On a computer
// the drawer stands in the frame's drawer place, 380 px at the right under the follow bar, left of the agent rail, above the closed feed; on the phone it fills
// the bottom sheet, at half on the Now tab and at full on the Chat tab. The screen holds the view states the boards and their flows move between (the open
// tab, a reply shown whole, the memory filter and the item in edit, the erase dialogs) and hands every other control to its caller's handlers: it sends
// nothing, reads nothing and stores nothing. The chrome's data goes in through the frame's blocks (`frame.top.set(...)`), the drawer's through `set`.

import { h } from "../dom.js";
import { createDesktopFrame, createPhoneFrame } from "./frame.js";
import { createAgentDrawer } from "../blocks/agent-drawer.js";
import { eraseChatDialog, eraseMemoryDialog, eraseAllDialog } from "../blocks/agent-profile.js";

/** @typedef {import("../blocks/agent-drawer.js").DrawerModel} DrawerModel */
/** @typedef {import("../blocks/agent-drawer.js").DrawerHandlers} DrawerHandlers */
/** @typedef {import("./frame.js").Backdrop} Backdrop */
/** @typedef {import("./frame.js").LookOf} LookOf */
/** @typedef {import("./frame.js").FrameHandlers} FrameHandlers */
/** @typedef {import("../blocks/agent-profile.js").MemoryItem} MemoryItem */

/**
 * An erase dialog open over the drawer (FLOW-10): the chat with the agent (with the count of memories made from it), one memory, or all of them.
 * @typedef {{ kind: "chat", memories: number } | { kind: "memory", id: number, text: string } | { kind: "all", count: number }} EraseDialog
 */

/**
 * The screen's model. `drawer` null: no drawer is open (the building view, SCREEN-3). `chatMemories`: how many memories were made from the chat, for the
 * erase dialog of the chat. `sheet`: on the phone, the sheet's position when it is not the one the tab opens at (half on Now, Profile and Settings, full on Chat).
 * @typedef {{ drawer: DrawerModel | null, dialog?: EraseDialog | null, chatMemories?: number, sheet?: "half" | "full" }} AgentDrawerModel
 */

/**
 * The frame's handlers, the drawer's (merged over handlers that do nothing; the screen keeps the view states itself and then calls the caller's handler of
 * the same name), and `onErase`, called when the person confirms an erase dialog.
 * @typedef {FrameHandlers & { drawer?: Partial<DrawerHandlers>, onErase?: (dialog: EraseDialog, alsoMemories: boolean) => void }} AgentDrawerHandlers
 */

/**
 * What the phone's sheet holds for each tab, which sets the position it opens at: the Chat tab is a conversation, at full; the others a panel, at half
 * (phone REQ-57, s4-p and s4-p-chat).
 * @param {string} tab
 * @returns {import("../blocks/phone-sheet.js").SheetKind}
 */
export function sheetKind(tab) {
  return tab === "Chat" ? "conversation" : "panel";
}

const none = () => {};

/**
 * @param {{ layout: "desk" | "phone", backdrop: Backdrop, handlers?: AgentDrawerHandlers, agentLook?: LookOf }} options
 */
export function createScreen({ layout, backdrop, handlers = {}, agentLook }) {
  const desk = layout === "desk";
  const own = handlers.drawer || {};
  /** @type {AgentDrawerModel} */
  let model = { drawer: null };

  const phoneHandlers = { ...handlers.phone, onSheetClose: () => { if (model.drawer) close(); if (handlers.phone && handlers.phone.onSheetClose) handlers.phone.onSheetClose(); } };
  // the phone boards draw no toast over the world while the sheet holds the drawer
  const frame = desk ? createDesktopFrame({ backdrop, handlers, agentLook })
    : createPhoneFrame({ backdrop, parts: { toasts: false }, handlers: { ...handlers, phone: phoneHandlers }, agentLook });

  /** @param {Partial<DrawerModel>} change */
  function redraw(change) {
    if (!model.drawer) return;
    set({ ...model, drawer: /** @type {DrawerModel} */ ({ ...model.drawer, ...change }) });
  }
  /** @param {import("../blocks/agent-profile.js").MemoryData} memory */
  function setMemory(memory) {
    const drawer = model.drawer;
    if (!drawer || !drawer.profile) return;
    redraw({ profile: { ...drawer.profile, memory } });
  }
  const memory = () => (model.drawer && model.drawer.profile ? model.drawer.profile.memory : null);

  function close() {
    set({ ...model, drawer: null, dialog: null });
    if (own.onClose) own.onClose();
  }

  const drawer = createAgentDrawer({
    onFollow: none, onPause: none, onResume: none, onSend: none, onOpenDecision: none, onOpenTask: none, onShowMore: none, onSaveProfile: none, onAccept: none,
    onReject: none, onMode: none, onModel: none, onConsent: none, onCopy: () => false, href: () => "#", lookOf: agentLook,
    ...own,
    onClose: close,
    onTab(tab) {
      redraw({ tab });
      if (own.onTab) own.onTab(tab);
    },
    onShowReply(id) {
      const chat = model.drawer && model.drawer.chat;
      if (chat) redraw({ chat: { ...chat, messages: chat.messages.map((m) => (m.from === "agent" && m.id === id ? { ...m, clamped: false } : m)) } });
      if (own.onShowReply) own.onShowReply(id);
    },
    onFilter(on) {
      const now = memory();
      if (now) setMemory({ ...now, filter: on });
      if (own.onFilter) own.onFilter(on);
    },
    onEditMemory(id) {
      const now = memory();
      const item = now ? now.items.find((i) => !("tomb" in i) && i.id === id) : undefined;
      if (now && item && !("tomb" in item)) setMemory({ ...now, editing: { text: item.text } });
      if (own.onEditMemory) own.onEditMemory(id);
    },
    onCancelMemory() {
      const now = memory();
      if (now) setMemory({ ...now, editing: undefined });
      if (own.onCancelMemory) own.onCancelMemory();
    },
    onSaveMemory(text) {
      const now = memory();
      if (now) setMemory({ ...now, editing: undefined });
      if (own.onSaveMemory) own.onSaveMemory(text);
    },
    onEraseChat() {
      set({ ...model, dialog: { kind: "chat", memories: model.chatMemories || 0 } });
      if (own.onEraseChat) own.onEraseChat();
    },
    onEraseMemory(id) {
      const now = memory();
      const item = now ? now.items.find((i) => !("tomb" in i) && i.id === id) : undefined;
      if (item && !("tomb" in item)) set({ ...model, dialog: { kind: "memory", id, text: item.text } });
      if (own.onEraseMemory) own.onEraseMemory(id);
    },
    onEraseAll() {
      const now = memory();
      set({ ...model, dialog: { kind: "all", count: now ? now.items.filter((i) => !("tomb" in i)).length : 0 } });
      if (own.onEraseAll) own.onEraseAll();
    },
  });

  // on a computer the frame's one overlay holds the drawer, so an erase dialog stands in a dim layer of the screen's own over the whole frame; on the phone the
  // drawer is in the sheet and the dialog goes in the frame's overlay
  const layer = desk ? h("div", { class: "wb-scr-04-dialog", hidden: true }) : null;
  const el = h("div", { class: `wb-scr-04 is-${layout}` }, frame.el, layer);

  /** @type {string} */
  let dialogShown = "";
  /** @type {ReturnType<typeof eraseChatDialog> | null} the erase dialog open now (UB-09's native modal), shut before it is taken out */
  let openDialog = null;
  function drawDialog() {
    const spec = model.dialog || null;
    const key = spec ? JSON.stringify(spec) : "";
    if (key === dialogShown) return;
    dialogShown = key;
    if (openDialog) { const was = openDialog; openDialog = null; was.shut(); }
    if (!spec || !model.drawer) {
      if (layer) { layer.replaceChildren(); layer.hidden = true; } else frame.setOverlay(null);
      return;
    }
    const name = model.drawer.agent.name;
    const cancel = () => set({ ...model, dialog: null });
    /** @param {boolean} also */
    const erase = (also) => {
      set({ ...model, dialog: null });
      if (handlers.onErase) handlers.onErase(spec, also);
    };
    const made = spec.kind === "chat" ? eraseChatDialog({ agent: name, memories: spec.memories, onCancel: cancel, onErase: erase })
      : spec.kind === "memory" ? eraseMemoryDialog({ text: spec.text, onCancel: cancel, onErase: () => erase(false) })
        : eraseAllDialog({ agent: name, count: spec.count, onCancel: cancel, onErase: () => erase(false) });
    if (layer) { layer.replaceChildren(made.el); layer.hidden = false; } else frame.setOverlay(made.el, "dialog");
    openDialog = made;
    made.open();
  }

  /** The tab the phone's sheet was opened for, so that a re-render on the same tab leaves the sheet where the person moved it. */
  let sheetFor = "";
  // the drawer is put in the overlay once, when it opens: putting it again on every re-render would take the focus out of it
  let open = false;
  /** On a computer, what held the focus when the drawer opened. */
  /** @type {HTMLElement | null} */
  let opener = null;

  /** @param {AgentDrawerModel} next */
  function set(next) {
    model = next;
    const d = model.drawer;
    if (d) drawer.set(d);
    if ("setPanel" in frame) {
      if (Boolean(d) !== open) {
        open = Boolean(d);
        const active = /** @type {HTMLElement | null} */ (document.activeElement);
        if (open) {
          // what held the focus when the drawer opened (the rail's avatar, a line's name) is given it back when the drawer closes, never the page's body
          opener = active && active !== document.body ? active : null;
          frame.setOverlay(drawer.el, "drawer");
        } else {
          const lost = !active || active === document.body || drawer.el.contains(active);
          frame.setOverlay(null);
          const back = opener && opener.isConnected && !drawer.el.contains(opener) ? opener : null;
          opener = null;
          if (lost && back) back.focus();
        }
      }
    } else {
      const sheet = frame.shell.sheet;
      if (d) {
        const tab = d.tab || "Now";
        const view = `${d.agent.name} ${tab}`;
        if (view !== sheetFor || sheet.content() === null) {
          sheetFor = view;
          sheet.open({ el: drawer.el, name: `${d.agent.name}, agent drawer`, kind: sheetKind(tab) });
        }
        if (model.sheet && sheet.position() !== model.sheet) sheet.setPosition(model.sheet);
      } else if (sheetFor) {
        sheetFor = "";
        sheet.close();
      }
    }
    drawDialog();
  }

  return { el, set, frame, drawer };
}
