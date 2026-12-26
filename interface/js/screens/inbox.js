// @ts-check
// SCREEN-29, the inbox: "Waiting for you" opened over the building (boards s29-c and s29-p). On a computer the inbox drawer (UB-02) stands in the frame's
// right drawer, under the top bar and the follow bar, left of the agent rail and above the feed's closed line, and the top bar's inbox icon shows it open;
// the list, the rail, the world controls and the feed stay as the building view draws them. On the phone the same drawer opens in the shell's bottom sheet
// at full, under the icon bar; the board draws no follow bar, no agents' row and no toasts there. The screen composes the frame and the drawer and adds
// nothing of its own: the decisions come in through `set`, and what the person does goes out through the handlers (Close, a row, the answer buttons, the
// agent's link, Try again); the screen sends nothing.
// Given a frame (`createScreen({ frame })`, the live page's one frame per base screen), the screen builds none: the drawer stands in that frame's drawer place
// or sheet, the frame's handlers stay the host's (its inbox icon included, which the host wires to the route), and the screen takes away only the drawer it
// put there. The host may put an element of its own in place of the expanded decision's card (`handlers.inbox.hosted`, the inbox block's option): the
// live page puts the decision card there, so that an answer sends the hash bound to what was drawn.

import { createDesktopFrame, createPhoneFrame, backdropOf, shows, heldLast } from "./frame.js";
import { createInbox } from "../blocks/inbox.js";

/**
 * @typedef {import("./frame.js").Backdrop} Backdrop
 * @typedef {import("./frame.js").Layout} Layout
 * @typedef {import("./frame.js").LookOf} LookOf
 * @typedef {import("./frame.js").FrameHandlers} FrameHandlers
 * @typedef {import("./frame.js").Frame} Frame
 * @typedef {import("../blocks/inbox-model.js").InboxItem} InboxItem
 * @typedef {Parameters<ReturnType<typeof createInbox>["set"]>[0]} InboxModel
 */

/**
 * The screen's model: the drawer's decisions and whether it is open. `open` defaults to true (the board draws it open); false takes it away and leaves the
 * building view as it was.
 * @typedef {{ inbox: InboxModel, open?: boolean }} InboxScreen
 */

/**
 * The drawer's handlers, all optional: `onClose` is called once whenever the drawer closes (its Close button, Escape, the inbox icon pressed while it is open,
 * or on the phone the sheet's handle bringing it down); `onOpen` when the inbox icon is pressed while it is closed; `onOpenItem` for a collapsed row (it
 * opens that decision's card, SCREEN-5); `onAnswer` for the expanded card's buttons; `onRetry` for Try again; `agentHref` gives the agent's link (SCREEN-4).
 * The top bar's model is the caller's, so the caller keeps its inbox icon true to the drawer: in `onOpen` it sets the top bar again with `inboxOpen: true`
 * (and then this screen's `set` with `open: true`), and in `onClose` with `inboxOpen: false`, so the icon's aria-expanded follows the drawer. On the phone
 * the same goes for the icon bar's inbox icon, through the phone model's `inboxOpen` (`frame.setPhone` or the shell's `set`). `hosted` is passed to the
 * inbox block as it is: given an id, the element to draw in place of that expanded decision's card, or null for the block's own card.
 * @typedef {{ onOpen?: () => void, onClose?: () => void, onOpenItem?: (id: number) => void, onAnswer?: (id: number, value: string) => void, onRetry?: () => void,
 *   onCollapse?: (id: number) => void, agentHref?: (agent: string) => string, hosted?: (id: number) => HTMLElement | null }} InboxHandlers
 */

/** @typedef {{ frame?: FrameHandlers, inbox?: InboxHandlers }} InboxScreenHandlers */

const none = () => {};
let made = 0;

/**
 * `frame`, when given, is the host's frame the drawer opens in (its layout is the frame's; `backdrop` and `handlers.frame` are then not used, and the host
 * wires its own inbox icon); without it the screen builds its own over `backdrop`.
 * @param {{ layout?: Layout, backdrop?: Backdrop, handlers?: InboxScreenHandlers, agentLook?: LookOf, frame?: Frame }} options
 */
export function createScreen({ layout = "desk", backdrop, handlers = {}, agentLook, frame: host }) {
  const phone = host ? "shell" in host : layout === "phone";
  const frameHandlers = handlers.frame || {};
  const own = handlers.inbox || {};
  // the drawer's id, so that the top bar's inbox icon names what it opens (aria-controls); one per screen made, since a page may draw several
  made += 1;
  const id = `wb-scr-29-inbox-${made}`;
  /** Whether the drawer is open. */
  let open = false;
  /** Set while the screen itself takes the drawer away (a model with `open: false`), so that the caller is not told of its own act. */
  let quiet = false;
  /** On a computer, what held the focus when the drawer opened, given the focus back when it closes (the inbox icon when nothing did). */
  /** @type {HTMLElement | null} */
  let opener = null;

  function closed() {
    if (!open) return;
    open = false;
    if (!quiet) (own.onClose || none)();
  }

  // the inbox icon toggles: it closes the drawer when it is open and asks for it when it is not
  function icon() {
    if (open) hide(); else (own.onOpen || none)();
  }

  const built = host || (phone ? createPhoneFrame({
    backdrop: backdropOf(backdrop), agentLook, parts: { follow: false, rail: false, toasts: false },
    handlers: { ...frameHandlers, phone: { ...frameHandlers.phone, onInbox: icon } },
  }) : createDesktopFrame({ backdrop: backdropOf(backdrop), agentLook, handlers: { ...frameHandlers, top: { ...frameHandlers.top, onInbox: icon, inboxControls: id } } }));
  const mobile = "shell" in built ? built : null;
  const desk = "shell" in built ? null : built;

  const inbox = createInbox({
    onOpenItem: own.onOpenItem || none, onAnswer: own.onAnswer || none, onRetry: own.onRetry || none, agentHref: own.agentHref || (() => "#"),
    ...(own.onCollapse ? { onCollapse: own.onCollapse } : {}), ...(own.hosted ? { hosted: own.hosted } : {}), agentLook, id,
    onClose() { hide(); },
  });
  // the sheet went down (its handle, a drag, Escape, or Close below): the caller hears it once, when it held this drawer
  if (mobile) mobile.onSheetClose(() => { if (heldLast(mobile, inbox.el)) closed(); });

  function hide() {
    if (!open) return;
    if (mobile && shows(mobile, inbox.el)) mobile.shell.sheet.close();   // the sheet's hook tells the caller
    if (desk && shows(desk, inbox.el)) {
      // the focus was in the drawer, or nowhere: it goes back to what opened the drawer, or to the inbox icon, never to the page's body
      const active = /** @type {HTMLElement | null} */ (document.activeElement);
      const lost = !active || active === document.body || inbox.el.contains(active);
      desk.setOverlay(null);
      const icon = /** @type {HTMLElement | null} */ (desk.el.querySelector(`[aria-controls="${id}"]`));
      const back = opener && opener.isConnected && !inbox.el.contains(opener) ? opener : icon;
      opener = null;
      if (lost && back) back.focus({ preventScroll: true });   // the opener can be the world's element, which only the camera moves (W2-144)
    }
    closed();
  }

  function show() {
    // put in its place when it opens, and again if a hosting frame's place was given to another screen meanwhile
    if (open && (mobile ? shows(mobile, inbox.el) : shows(/** @type {NonNullable<typeof desk>} */ (desk), inbox.el))) return;
    if (desk && !open) {
      const active = /** @type {HTMLElement | null} */ (document.activeElement);
      opener = active && active !== document.body ? active : null;
    }
    open = true;
    if (mobile) mobile.shell.sheet.open({ el: inbox.el, name: "Waiting for you", kind: "list" });
    if (desk) desk.setOverlay(inbox.el, "drawer");
  }

  /** @param {InboxScreen} model */
  function set(model) {
    inbox.set(model.inbox);
    if (model.open === false) {
      quiet = true;
      try { hide(); } finally { quiet = false; }
    } else {
      show();
    }
  }

  return { el: built.el, set, frame: built, inbox, id };
}
