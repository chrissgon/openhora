// @ts-check
// The frames the screens share: the chrome the boards draw around the world, built from the blocks and laid out here, nothing more.
// The computer frame (1440 px boards): the world behind everything, the top bar (UB-01), the follow bar (UB-07) under it, the left list (UB-04) at the left
// edge, the agent rail (UB-21) at the right edge, the decision toasts (UB-06) and the world controls (UB-03) above the bottom panel, the bottom panel (the feed,
// UB-05) along the foot, and one overlay slot for what a screen opens over it all (a drawer, a panel, a popover, a dialog).
// The phone frame (390 px boards): the phone shell (UB-19) with the world, the follow bar, the agents' row, the toasts and the feed's line in its sheet, and
// the same overlay slot over the column.
// A frame reaches no service and stores nothing but, on a phone frame that wires its icon bar (`opens`), which of the drawer and the meters stands open: its
// data is given to the blocks it returns, by the screen that made it. The world is the caller's backdrop.
// A frame's `destroy()` takes off the document every listener its blocks put there, and aborts its `signal`, which a screen hosted in it gives the
// listeners and observers it adds outside the frame's own nodes: the page builds a new frame for each base and drops the old one, which nothing then holds.

import { h } from "../dom.js";
import { createTopBar } from "../blocks/topbar.js";
import { createLeftList } from "../blocks/left-list.js";
import { createFollowBar } from "../blocks/follow-bar.js";
import { createAgentRail } from "../blocks/agent-rail.js";
import { createToasts } from "../blocks/toasts.js";
import { createWorldControls } from "../blocks/world-controls.js";
import { createFeed } from "../blocks/feed.js";
import { createPhoneShell } from "../blocks/phone-shell.js";
import { createPhoneMeters } from "../blocks/phone-spend.js";
import { computeInsets } from "../office/viewport.js";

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
  return { onBack: none, onCounter: none, onTab: none, onSearch: none, onStateFilter: none, onProjectFilter: none, onClear: none, onGroup: none, onAgent: none,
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

/**
 * @param {LookOf | undefined} agentLook
 * @param {() => HTMLElement | null} focusAfter where the focus goes when the terminal toast closes with no decision toast left: the world controls' first button
 */
function toastHandlers(agentLook, focusAfter) {
  return { onAnswer: none, onClose: none, agentHref: nowhere, agentLook, onCloseNotice: none, onOpenNotice: none, onRetry: none, focusAfter };
}

/** @param {LookOf | undefined} agentLook */
function panelHandlers(agentLook) {
  return { onTab: none, onJumpNew: none, onHandle: none, onDay: none, onSearch: none, onOpenLine: none, onBackToToday: none, onRetry: none, onCopy: none, onErase: none,
    onSend: none, agentHref: nowhere, agentLook };
}

function phoneHandlers() {
  return { onHelp: none, onSettings: none, onFit: none, onNext: none, onChoose: none, onAdd: none, onLeave: none, onList: none, onFeed: none, onInbox: none,
    onSpend: none, onZoomOut: none, onZoomIn: none };
}

/**
 * A part's client box, or null where it cannot be measured or is not shown. Our panels do not slide (only `.wb-scr-pworld` has a transition), so boxes are
 * read with `getBoundingClientRect`, not with the source's `offset*`, which skips Habblaud's own open and close transitions.
 * @param {Element | null | undefined} node
 */
function boxOf(node) {
  if (!node || /** @type {any} */ (node).hidden || typeof node.getBoundingClientRect !== "function") return null;
  const b = node.getBoundingClientRect();
  return b.width > 0 && b.height > 0 ? b : null;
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
 * How the left list is laid out (UB-04's layout): `back: false` leaves out "Back to the city" (the city's own list); `drawer` spans the phone's drawer with
 * no handle. Left out, the list is the building's 300 px pane with its handle and its way back.
 * @typedef {import("../blocks/left-list.js").ListLayout} ListLayout
 */

/**
 * The computer frame. Every part is drawn unless `parts` sets it to false; the blocks are returned so that the screen gives them its data with their own
 * `set`. `setPanel` tells the frame how the bottom panel stands, so that the list, the rail, the toasts and the world controls stand above it; `follow` in
 * `parts` puts the list, the rail and the drawer under the follow bar. `listLayout` is given to the left list.
 * @param {{ backdrop: Backdrop, parts?: DeskParts, handlers?: FrameHandlers, agentLook?: LookOf, listLayout?: ListLayout }} options
 */
export function createDesktopFrame({ backdrop, parts = {}, handlers = {}, agentLook, listLayout = {} }) {
  const on = (/** @type {keyof DeskParts} */ key) => parts[key] !== false;
  const world = h("div", { class: "wb-scr-world" }, backdrop("desk"));
  const top = on("top") ? createTopBar({ ...topHandlers(), ...handlers.top }) : null;
  const follow = on("follow") ? createFollowBar({ ...followHandlers(agentLook), ...handlers.follow }) : null;
  const list = on("list") ? createLeftList({ ...listHandlers(agentLook), ...handlers.list }, listLayout) : null;
  const rail = on("rail") ? createAgentRail({ ...railHandlers(agentLook), ...handlers.rail }) : null;
  const toasts = on("toasts") ? createToasts({ ...toastHandlers(agentLook, () => (controls ? /** @type {HTMLElement | null} */ (controls.el.querySelector("button")) : null)), ...handlers.toasts }) : null;
  const controls = on("controls") ? createWorldControls({ onZoomOut: none, onZoomIn: none, onFit: none, onEdit: none, ...handlers.controls }) : null;
  const panel = on("panel") ? createFeed({ ...panelHandlers(agentLook), ...handlers.panel }) : null;
  const overlay = overlaySlot();
  if (rail) rail.el.classList.add("is-placed");

  const topWrap = top ? h("div", { class: "wb-scr-top" }, top.el) : null;
  const followWrap = follow ? h("div", { class: "wb-scr-follow" }, follow.el) : null;
  const listWrap = list ? h("div", { class: "wb-scr-list" }, list.el) : null;
  const panelWrap = panel ? h("div", { class: "wb-scr-panel" }, panel.el) : null;
  const el = h("div", { class: "wb-scr-desk" },
    world,
    topWrap,
    followWrap,
    listWrap,
    rail ? rail.el : null,
    toasts ? toasts.el : null,
    controls ? controls.el : null,
    panelWrap,
    overlay.el);
  el.classList.toggle("has-follow", Boolean(follow));
  el.classList.toggle("has-panel", Boolean(panel));

  /** @param {PanelView} view */
  function setPanel(view) {
    el.classList.toggle("is-panel-open", view === "open");
    el.classList.toggle("is-panel-hidden", view === "hidden");
  }

  const life = new AbortController();
  /** Take the frame's listeners off the document (the top bar's and the follow bar's, and every one given `signal`). */
  function destroy() {
    if (top) top.destroy();
    if (follow) follow.destroy();
    life.abort();
  }

  return { el, world, top, follow, list, rail, toasts, controls, panel, overlay: overlay.el, setOverlay: overlay.set, setPanel, signal: life.signal, destroy,
    /**
     * The world's size and the insets its panels cover (WP-7), as Habblaud's computeInsets reads them: the bars, the list as the side bar, the right column
     * (rail and world group, always covered at 900 px and more, REQ-9) and an open right-side panel as the drawer, the feed as the feed. Null where nothing
     * can be measured.
     * @param {HTMLElement} worldEl
     */
    measure: (worldEl) => {
      const w = boxOf(worldEl);
      if (!w) return null;
      const side = overlay.el.classList.contains("is-drawer") || overlay.el.classList.contains("is-wide") ? overlay.el.children[0] : null;
      const tops = /** @type {DOMRect[]} */ ([boxOf(topWrap), boxOf(followWrap)].filter(Boolean));
      const listBox = boxOf(listWrap);
      const rights = /** @type {DOMRect[]} */ ([boxOf(rail ? rail.el : null), boxOf(controls ? controls.el : null), boxOf(side)].filter(Boolean));
      const feed = boxOf(panelWrap);
      const g = {
        vw: w.width, vh: w.height,
        topBottom: tops.length ? Math.max(...tops.map((b) => b.bottom)) - w.top : 0,
        sideRight: listBox ? listBox.right - w.left : 0,
        drawerLeft: rights.length ? Math.min(...rights.map((b) => b.left)) - w.left : w.width,
        drawerTop: 0, drawerSheet: false,
        feedOpenH: feed ? feed.height : 0, feedClosedH: feed ? feed.height : 0, feedMargin: feed ? w.bottom - feed.bottom : 0,
      };
      return { w: w.width, h: w.height, insets: computeInsets(g, { sidebar: Boolean(listBox), feed: Boolean(feed), drawer: rights.length > 0, narrow: false }) };
    },
  };
}

/**
 * The focus of a panel a screen opens over its frame, the interface's rule: a panel the person opens takes the focus, and closing it gives the focus back
 * to what opened it. `opened(node, focus)` is called once the node stands in its place: when the focus was in the frame and outside the node (the
 * person's press on a row, an object, a link), that element is kept as the opener and `focus()` moves the focus into the node; a panel opened with the
 * focus nowhere (a route, the page's first draw) moves none. `leave(node, remove)` takes the node away with `remove()`: when the focus was in it, or lost
 * to the page's body, it goes back to the opener, if that one is still in the page and outside the node. A phone sheet gives the focus to its grip
 * instead, so a phone screen calls only `opened`.
 * @param {HTMLElement} root the frame's element
 */
export function panelFocus(root) {
  /** @type {HTMLElement | null} */
  let opener = null;
  return {
    /** @param {HTMLElement} node @param {() => void} focus */
    opened(node, focus) {
      const at = /** @type {HTMLElement | null} */ (document.activeElement);
      const pressed = Boolean(at && at !== document.body && root.contains(at) && !node.contains(at));
      opener = pressed ? at : null;
      if (pressed) focus();
    },
    /** @param {HTMLElement} node @param {() => void} remove */
    leave(node, remove) {
      const at = /** @type {HTMLElement | null} */ (document.activeElement);
      const lost = !at || at === document.body || node.contains(at);
      remove();
      const back = opener && opener.isConnected && !node.contains(opener) ? opener : null;
      opener = null;
      if (lost && back) back.focus({ preventScroll: true });
    },
  };
}

/**
 * Where the focus goes when a drawer on a computer closes and what opened it is gone: the selected tab of the side panel, else the frame itself.
 * @param {ReturnType<typeof createDesktopFrame>} frame
 * @returns {HTMLElement}
 */
export function restingPlace(frame) {
  const tabs = frame.panel && !frame.el.classList.contains("is-panel-hidden") ? frame.panel.tabs.tabs : [];
  const tab = tabs.find((t) => t.getAttribute("aria-selected") === "true") || tabs[0];
  if (tab && !frame.overlay.contains(tab)) return tab;
  frame.el.setAttribute("tabindex", "-1");
  return frame.el;
}

/**
 * What stands open over the phone's column from its icon bar: nothing, the left list as a drawer from the left (`list`), or every meter in the sheet at half
 * (`spend`). One at a time: opening one closes the other.
 * @typedef {"none" | "list" | "spend"} PhoneOpen
 * @typedef {Parameters<ReturnType<typeof createPhoneShell>["set"]>[0]} PhoneModel
 */

/** The first control of the drawer, which takes the focus when a press opens it. */
const FIRST_CONTROL = "a,button,input";

/**
 * The phone frame: the phone shell with the world in it, the follow bar, the agents' row and the toasts put in their places, and the feed's line in its sheet;
 * the left list is made and put in the shell's drawer place only when the screen opens it (`frame.shell.put("drawer", frame.list.el)`). What a screen opens in
 * the sheet goes through `frame.shell.sheet`; a dialog or anything over the whole column goes in the overlay slot.
 * With `opens: true` the frame wires the icon bar itself, as SCREEN-26 draws it: the List button opens and closes the list as a drawer (the follow bar is put
 * away while it is open; the list's handle and Escape close it), and the spend-today row opens every meter in the sheet at half (Close, Escape or the sheet
 * moved to its line close it). A press that opens the drawer moves the focus to its first control; one that closes it from inside gives the focus back to
 * the List button. The screen then draws the shell through `setPhone(model)` (so that the List button says whether the drawer is open), may put the follow
 * bar away with `showFollow(false)`, opens a view from its model with `open(next)` (which moves no focus and tells nothing), and hears every change a press
 * makes through `onOpen`. A screen that holds the sheet itself leaves `opens` off: the List and spend buttons then reach only its handlers.
 * `listLayout` is given to the left list (a drawer across the column with `{ drawer: true }`). `lift`, in pixels, moves the world up by that much while the
 * sheet stands at half, so that what the camera frames stays above the sheet, as the half-sheet boards draw it (s24-p: 118 px); 0, the default, never
 * moves it.
 * @param {{ backdrop: Backdrop, parts?: DeskParts, handlers?: FrameHandlers, agentLook?: LookOf, opens?: boolean, meterHref?: (name: string) => string,
 *   onOpen?: (open: PhoneOpen) => void, listLayout?: ListLayout, lift?: number }} options
 */
export function createPhoneFrame({ backdrop, parts = {}, handlers = {}, agentLook, opens = false, meterHref = nowhere, onOpen = none, listLayout = {}, lift = 0 }) {
  const on = (/** @type {keyof DeskParts} */ key) => parts[key] !== false;
  const phone = handlers.phone || {};
  const listOwn = handlers.list || {};
  /** @type {PhoneOpen} */
  let opened = "none";
  /** @type {PhoneModel | null} */
  let phoneModel = null;
  let followWanted = true;
  /** @type {{ drawer: boolean, follow: boolean }} */
  const placed = { drawer: false, follow: false };

  /** The screens hosted in this frame that hear the sheet go down (`onSheetClose`), in the order they asked. @type {Set<() => void>} */
  const closeHooks = new Set();
  const wired = opens ? {
    onList() { press(opened === "list" ? "none" : "list"); if (phone.onList) phone.onList(); },
    onSpend() { press(opened === "spend" ? "none" : "spend"); if (phone.onSpend) phone.onSpend(); },
  } : {};
  // the sheet went back to its line (Close, Escape, the arrow down or a drag): the meters it held are closed, then the caller's handler hears it, then every
  // screen hosted in the frame
  function sheetClosed() {
    if (opens && opened === "spend") press("none");
    if (phone.onSheetClose) phone.onSheetClose();
    for (const hook of [...closeHooks]) hook();
  }
  // the world is lifted while the sheet stands at half, and set down again at its line or at full (where the sheet covers it)
  const lifted = lift > 0 ? {
    /** @param {"collapsed" | "half" | "full"} position */
    onSheetPosition(position) { el.classList.toggle("is-lifted", position === "half"); if (phone.onSheetPosition) phone.onSheetPosition(position); },
  } : {};
  const shell = createPhoneShell({ ...phoneHandlers(), ...phone, ...wired, ...lifted, onSheetClose: sheetClosed });
  const follow = on("follow") ? createFollowBar({ ...followHandlers(agentLook), ...handlers.follow }) : null;
  // on the phone the list's handle closes the drawer
  const listWired = opens ? { onToggleList() { press("none"); if (listOwn.onToggleList) listOwn.onToggleList(); } } : {};
  const list = on("list") ? createLeftList({ ...listHandlers(agentLook), ...listOwn, ...listWired }, listLayout) : null;
  const rail = on("rail") ? createAgentRail({ ...railHandlers(agentLook), layout: "row", touch: true, ...handlers.rail }) : null;
  const toasts = on("toasts") ? createToasts({ ...toastHandlers(agentLook, () => /** @type {HTMLElement | null} */ (shell.zoom.querySelector("button"))), ...handlers.toasts }) : null;
  const panel = on("panel") ? createFeed({ ...panelHandlers(agentLook), ...handlers.panel }) : null;
  const overlay = overlaySlot();
  const meters = opens ? createPhoneMeters({ onClose: () => press("none"), meterHref }) : null;

  const world = backdrop("phone");
  shell.put("world", lift > 0 ? h("div", { class: "wb-scr-pworld" }, world) : world);
  if (follow) { shell.put("follow", follow.el); placed.follow = true; }
  if (rail) shell.put("rail", rail.el);
  if (toasts) shell.put("toasts", h("div", { class: "wb-scr-ptoasts" }, toasts.el));   // the stack stands in the shell's place at the column's width
  if (panel) shell.sheet.setLine({ el: panel.el, name: "Feed" });
  if (list && opens) {
    list.el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
      if (event.key !== "Escape" || opened !== "list") return;
      event.preventDefault();
      event.stopPropagation();
      press("none");
    });
  }

  const el = h("div", { class: "wb-scr-phone" }, shell.el, overlay.el);
  if (lift > 0) {
    el.style.setProperty("--wb-scr-lift", `${lift}px`);
    el.classList.toggle("is-lifted", shell.sheet.position() === "half");
  }

  /** Is the sheet holding the meters? */
  const metersOpen = () => {
    const content = shell.sheet.content();
    return Boolean(meters && content && content.el === meters.el);
  };

  /** Put what stands open in its places; a place is filled again only when what it holds changes, so a focused control is never taken out by a redraw. */
  function draw() {
    const listOpen = opened === "list";
    if (phoneModel) shell.set({ ...phoneModel, listOpen });
    if (list && placed.drawer !== listOpen) { shell.put("drawer", listOpen ? list.el : null); placed.drawer = listOpen; }
    const followOn = Boolean(follow) && followWanted && !listOpen;
    if (follow && placed.follow !== followOn) { shell.put("follow", followOn ? follow.el : null); placed.follow = followOn; }
    if (!meters) return;
    if (opened === "spend" && !metersOpen()) shell.sheet.open({ el: meters.el, name: meters.name, kind: "panel", view: "spend" });
    else if (opened !== "spend" && metersOpen()) shell.sheet.close();
  }

  /**
   * Open `next` from the model: no focus moves, nothing is told.
   * @param {PhoneOpen} next
   */
  function open(next) {
    if (next === opened) return;
    opened = next;
    draw();
  }

  /**
   * Open `next` after a press: the focus follows the drawer, and `onOpen` hears it.
   * @param {PhoneOpen} next
   */
  function press(next) {
    if (next === opened) return;
    const focusInDrawer = Boolean(list && opened === "list" && list.el.contains(/** @type {Node | null} */ (document.activeElement)));
    open(next);
    if (list && next === "list") {
      const first = /** @type {HTMLElement | null} */ (list.el.querySelector(FIRST_CONTROL));
      if (first) first.focus();
    } else if (focusInDrawer) {
      shell.bar.buttons.list.focus();
    }
    onOpen(next);
  }

  /**
   * Draw the shell's icon bar and spend row (and the meters, with `opens`, with the model's live rate and the runs not counted live under them), the List
   * button saying whether the drawer is open.
   * @param {PhoneModel} model
   */
  function setPhone(model) {
    phoneModel = model;
    shell.set({ ...model, listOpen: opened === "list" });
    if (meters) meters.set(model.credentials, model.live || null, model.notLive || 0, model.day || null);
  }

  /**
   * Put the follow bar in its place under the spend row (true, the default) or away (false); it is away anyway while the drawer is open.
   * @param {boolean} shown
   */
  function showFollow(shown) {
    followWanted = shown;
    draw();
  }

  /**
   * The hook of a screen hosted in this frame (one that did not build it, so gave it no handler): `hook` is called each time the sheet goes back to its
   * line, however it got there (Close, Escape, the handle, a drag, or `shell.sheet.close()`), after the frame's own handler. Returns what takes the hook away.
   * @param {() => void} hook
   * @returns {() => void}
   */
  function onSheetClose(hook) {
    closeHooks.add(hook);
    return () => { closeHooks.delete(hook); };
  }

  const life = new AbortController();
  /** Take the frame's listeners off the document (the icon bar's and the follow bar's, and every one given `signal`). */
  function destroy() {
    shell.bar.destroy();
    if (follow) follow.destroy();
    closeHooks.clear();
    life.abort();
  }

  return { el, world, shell, follow, list, rail, toasts, panel, overlay: overlay.el, setOverlay: overlay.set, setPhone, showFollow, open, opened: () => opened, meters,
    onSheetClose, signal: life.signal, destroy,
    /**
     * The world's size and insets on the phone (WP-7, phone REQ-7): the icon bar, the spend row and the follow bar or notice on top; the sheet as
     * Habblaud's drawer-as-sheet, marked `sheet` (decision 16).
     * @param {HTMLElement} worldEl
     */
    measure: (worldEl) => {
      const w = boxOf(worldEl);
      if (!w) return null;
      const tops = /** @type {DOMRect[]} */ ([boxOf(shell.bar.el), boxOf(shell.spend.el), boxOf(shell.top)].filter(Boolean));
      const sheet = boxOf(shell.sheet.el);
      const g = {
        vw: w.width, vh: w.height,
        topBottom: tops.length ? Math.max(...tops.map((b) => b.bottom)) - w.top : 0,
        sideRight: 0, drawerLeft: w.width, drawerTop: sheet ? sheet.top - w.top : w.height, drawerSheet: true,
        feedOpenH: 0, feedClosedH: 0, feedMargin: 0,
      };
      return { w: w.width, h: w.height, insets: computeInsets(g, { sidebar: false, feed: false, drawer: Boolean(sheet), narrow: true }), sheet: true };
    } };
}

/**
 * The backdrop of a screen that builds its own frame: the one given, or an error that says it is missing (a screen given a frame needs none).
 * @param {Backdrop | undefined} backdrop
 * @returns {Backdrop}
 */
export function backdropOf(backdrop) {
  if (!backdrop) throw new Error("a screen that builds its own frame needs a backdrop");
  return backdrop;
}

/**
 * A frame a screen stands in: the one it builds, or the host's it is given (`createScreen({ frame })`, decision D-2 of the interface plan).
 * @typedef {ReturnType<typeof createDesktopFrame> | ReturnType<typeof createPhoneFrame>} Frame
 */

/**
 * Whether `node` is what `frame` shows now over its world: in the overlay slot on a computer, in the sheet on the phone. A screen hosted in a frame it did
 * not build takes away only what it put there, never what another screen opened since.
 * @param {Frame} frame
 * @param {HTMLElement} node
 */
export function shows(frame, node) {
  if ("shell" in frame) {
    const content = frame.shell.sheet.content();
    return Boolean(content && content.el === node);
  }
  return frame.overlay.children[0] === node;
}

/**
 * Whether `node` was the last thing the phone frame's sheet held: true while it holds it, and still true just after the sheet went down with it, until
 * another content is opened in the sheet. A hosted screen's sheet hook asks it, so that the sheet going down with another screen's content tells it nothing.
 * @param {ReturnType<typeof createPhoneFrame>} frame
 * @param {HTMLElement} node
 */
export function heldLast(frame, node) {
  return frame.shell.sheet.el.contains(node);
}
