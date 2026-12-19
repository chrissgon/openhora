// @ts-check
// The frames the screens share: the chrome the boards draw around the world, built from the blocks and laid out here, nothing more.
// The computer frame (1440 px boards): the world behind everything, the top bar (UB-01), the follow bar (UB-07) under it, the left list (UB-04) at the left
// edge, the agent rail (UB-21) at the right edge, the decision toasts (UB-06) and the world controls (UB-03) above the bottom panel, the bottom panel (the feed,
// UB-05) along the foot, and one overlay slot for what a screen opens over it all (a drawer, a panel, a popover, a dialog).
// The phone frame (390 px boards): the phone shell (UB-19) with the world, the follow bar, the agents' row, the toasts and the feed's line in its sheet, and
// the same overlay slot over the column.
// A frame stores nothing and reaches no service: its data is given to the blocks it returns, by the screen that made it. The world is the caller's backdrop.

import { h } from "../dom.js";
import { createTopBar } from "../blocks/topbar.js";
import { createLeftList } from "../blocks/left-list.js";
import { createFollowBar } from "../blocks/follow-bar.js";
import { createAgentRail } from "../blocks/agent-rail.js";
import { createToasts } from "../blocks/toasts.js";
import { createWorldControls } from "../blocks/world-controls.js";
import { createFeed } from "../blocks/feed.js";
import { createPhoneShell } from "../blocks/phone-shell.js";

/**
 * The world a screen is drawn over. The caller gives it: the screens page passes a plain placeholder, the live page the building (SCREEN-3).
 * @typedef {"desk" | "phone"} Layout
 * @typedef {(layout: Layout) => HTMLElement} Backdrop
 * @typedef {(agent: string) => import("../office/art/character/appearance.js").Appearance | undefined} LookOf
 * @typedef {"drawer" | "wide" | "full" | "dialog" | "free"} OverlayPlace
 * @typedef {"closed" | "open" | "hidden"} PanelView
 */

/**
 * Which parts of the chrome a computer frame draws; each is drawn unless set to false.
 * @typedef {{ top?: boolean, follow?: boolean, list?: boolean, rail?: boolean, toasts?: boolean, controls?: boolean, panel?: boolean }} DeskParts
 */

/**
 * The blocks' handlers, each merged over handlers that do nothing; a screen passes only the ones it uses.
 * @typedef {{
 *   top?: Partial<Parameters<typeof createTopBar>[0]>, list?: Partial<Parameters<typeof createLeftList>[0]>, follow?: Partial<Parameters<typeof createFollowBar>[0]>,
 *   rail?: Partial<Parameters<typeof createAgentRail>[0]>, toasts?: Partial<Parameters<typeof createToasts>[0]>, controls?: Partial<Parameters<typeof createWorldControls>[0]>,
 *   panel?: Partial<Parameters<typeof createFeed>[0]>, phone?: Partial<Parameters<typeof createPhoneShell>[0]>,
 * }} FrameHandlers
 */

const none = () => {};
const nowhere = () => "#";

function topHandlers() {
  return { onSwap: none, onChoose: none, onAdd: none, onLeave: none, meterHref: nowhere, onInbox: none, onSettingsChange: none, onHelp: none, pairHref: "#", onForgetToken: none };
}

/** @param {LookOf | undefined} agentLook */
function listHandlers(agentLook) {
  return { onBack: none, onCounter: none, onTab: none, onSearch: none, onStateFilter: none, onProjectFilter: none, onClear: none, onProject: none, onAgent: none,
    onDecision: none, onPlace: none, onToggleList: none, agentLook };
}

/** @param {LookOf | undefined} agentLook */
function followHandlers(agentLook) {
  return { onPrevious: none, onNext: none, onRoom: none, onStep: none, requestHref: nowhere, agentLook };
}

/** @param {LookOf | undefined} agentLook */
function railHandlers(agentLook) {
  return { onOpen: none, agentHref: nowhere, taskHref: nowhere, agentLook };
}

/** @param {LookOf | undefined} agentLook */
function toastHandlers(agentLook) {
  return { onAnswer: none, onClose: none, agentHref: nowhere, agentLook };
}

/** @param {LookOf | undefined} agentLook */
function panelHandlers(agentLook) {
  return { onTab: none, onJumpNew: none, onHandle: none, onDay: none, onSearch: none, onOpenLine: none, onBackToToday: none, onRetry: none, onCopy: none, onErase: none,
    onSend: none, agentHref: nowhere, agentLook };
}

function phoneHandlers() {
  return { onHelp: none, onSettings: none, onFit: none, onNext: none, onChoose: none, onAdd: none, onLeave: none, onList: none, onFeed: none, onInbox: none,
    onSpend: none, onZoomOut: none, onZoomIn: none, onCopy: none };
}

/**
 * The overlay slot: empty, or one node placed in it. `drawer` stands at the right, under the top bar (and the follow bar), left of the rail, above the bottom
 * panel, 380 px wide; `wide` is the same at 700 px; `full` takes the whole area under the top bar; `dialog` dims everything and centres the node; `free` leaves
 * the node where the screen's own stylesheet section puts it (a popover, a bubble, a sheet of its own).
 */
function overlaySlot() {
  const el = h("div", { class: "wb-scr-overlay", hidden: true });
  /**
   * @param {HTMLElement | null} node
   * @param {OverlayPlace} [place]
   */
  function set(node, place = "drawer") {
    if (!node) {
      el.replaceChildren();
      el.hidden = true;
      el.setAttribute("class", "wb-scr-overlay");
      return;
    }
    el.replaceChildren(node);
    el.hidden = false;
    el.setAttribute("class", `wb-scr-overlay is-${place}`);
  }
  return { el, set };
}

/**
 * The computer frame. Every part is drawn unless `parts` sets it to false; the blocks are returned so that the screen gives them its data with their own
 * `set`. `setPanel` tells the frame how the bottom panel stands, so that the list, the rail, the toasts and the world controls stand above it; `follow` in
 * `parts` puts the list, the rail and the drawer under the follow bar.
 * @param {{ backdrop: Backdrop, parts?: DeskParts, handlers?: FrameHandlers, agentLook?: LookOf }} options
 */
export function createDesktopFrame({ backdrop, parts = {}, handlers = {}, agentLook }) {
  const on = (/** @type {keyof DeskParts} */ key) => parts[key] !== false;
  const world = h("div", { class: "wb-scr-world" }, backdrop("desk"));
  const top = on("top") ? createTopBar({ ...topHandlers(), ...handlers.top }) : null;
  const follow = on("follow") ? createFollowBar({ ...followHandlers(agentLook), ...handlers.follow }) : null;
  const list = on("list") ? createLeftList({ ...listHandlers(agentLook), ...handlers.list }) : null;
  const rail = on("rail") ? createAgentRail({ ...railHandlers(agentLook), ...handlers.rail }) : null;
  const toasts = on("toasts") ? createToasts({ ...toastHandlers(agentLook), ...handlers.toasts }) : null;
  const controls = on("controls") ? createWorldControls({ onZoomOut: none, onZoomIn: none, onFit: none, onEdit: none, ...handlers.controls }) : null;
  const panel = on("panel") ? createFeed({ ...panelHandlers(agentLook), ...handlers.panel }) : null;
  const overlay = overlaySlot();
  if (rail) rail.el.classList.add("is-placed");

  const el = h("div", { class: "wb-scr-desk" },
    world,
    top ? h("div", { class: "wb-scr-top" }, top.el) : null,
    follow ? h("div", { class: "wb-scr-follow" }, follow.el) : null,
    list ? h("div", { class: "wb-scr-list" }, list.el) : null,
    rail ? rail.el : null,
    toasts ? toasts.el : null,
    controls ? controls.el : null,
    panel ? h("div", { class: "wb-scr-panel" }, panel.el) : null,
    overlay.el);
  el.classList.toggle("has-follow", Boolean(follow));
  el.classList.toggle("has-panel", Boolean(panel));

  /** @param {PanelView} view */
  function setPanel(view) {
    el.classList.toggle("is-panel-open", view === "open");
    el.classList.toggle("is-panel-hidden", view === "hidden");
  }

  return { el, world, top, follow, list, rail, toasts, controls, panel, overlay: overlay.el, setOverlay: overlay.set, setPanel };
}

/**
 * The phone frame: the phone shell with the world in it, the follow bar, the agents' row and the toasts put in their places, and the feed's line in its sheet;
 * the left list is made and put in the shell's drawer place only when the screen opens it (`frame.shell.put("drawer", frame.list.el)`). What a screen opens in
 * the sheet goes through `frame.shell.sheet`; a dialog or anything over the whole column goes in the overlay slot.
 * @param {{ backdrop: Backdrop, parts?: DeskParts, handlers?: FrameHandlers, agentLook?: LookOf }} options
 */
export function createPhoneFrame({ backdrop, parts = {}, handlers = {}, agentLook }) {
  const on = (/** @type {keyof DeskParts} */ key) => parts[key] !== false;
  const shell = createPhoneShell({ ...phoneHandlers(), ...handlers.phone });
  const follow = on("follow") ? createFollowBar({ ...followHandlers(agentLook), ...handlers.follow }) : null;
  const list = on("list") ? createLeftList({ ...listHandlers(agentLook), ...handlers.list }) : null;
  const rail = on("rail") ? createAgentRail({ ...railHandlers(agentLook), layout: "row", touch: true, ...handlers.rail }) : null;
  const toasts = on("toasts") ? createToasts({ ...toastHandlers(agentLook), ...handlers.toasts }) : null;
  const panel = on("panel") ? createFeed({ ...panelHandlers(agentLook), ...handlers.panel }) : null;
  const overlay = overlaySlot();

  const world = backdrop("phone");
  shell.put("world", world);
  if (follow) shell.put("follow", follow.el);
  if (rail) shell.put("rail", rail.el);
  if (toasts) shell.put("toasts", h("div", { class: "wb-scr-ptoasts" }, toasts.el));   // the stack stands in the shell's place at the column's width
  if (panel) shell.sheet.setLine({ el: panel.el, name: "Feed" });

  const el = h("div", { class: "wb-scr-phone" }, shell.el, overlay.el);
  return { el, world, shell, follow, list, rail, toasts, panel, overlay: overlay.el, setOverlay: overlay.set };
}
