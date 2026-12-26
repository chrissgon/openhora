// @ts-check
// SCREEN-25 Guided tour: the building view's chrome with the tour over it, as the boards s25-c and s25-p draw it. The owl's bubble (UB-13) speaks a step
// beside a spotlight on the real element the step names. A step names its element from a closed list (`TARGETS`): the screen finds each name in the frame
// by role and accessible name, a button's visible word, a `data-room` or `data-agent` attribute, or a screen class, never by a block's own class, so a
// block keeps its markup private and one test runs every finder on the real screens. The top bar's inbox icon, a room's tab, a figure, a section of the
// panel or drawer a route opened: the element stays where it is and the screen puts its own empty box of the element's size over it (a spotlight round the
// box dims everything else, and the real element shows through the hole), and hangs the bubble on the side with room (`placement`).
// The spotlight and the bubble stand in a layer of the tour's own, over the frame's overlay (so a drawer or a panel can be the lit element) and under the
// toast stack. The screen keeps no step of its own and writes nothing: Back, Next, Finish and Close call the handlers, and the caller draws the next step, or
// ends the tour with `tour: null`. It reports through `onFound` (the finder returned the element: the camera may move to it) and `onShown` (the element is
// in the layer and the step is drawn), and through `onMissing` when the element did not show in time (the caller shows the step's fallback or passes it by).
// The screen measures on the animation frames' clock, never with a timer, and scrolls an element only inside the panel it lives in, by `scrollTop`.

import { h } from "../dom.js";
import { createTour, spotlight } from "../blocks/tour.js";
import { createDesktopFrame, createPhoneFrame, backdropOf } from "./frame.js";

/**
 * The names a step may light, each found by its finder in `TARGETS`.
 * @typedef {"top.inbox" | "top.project" | "list.card" | "world.reception" | "world.area" | "world.figure" | "world.archive" | "world.control" | "world.marker"
 *   | "channel.details" | "channel.senders" | "archive.sources" | "archive.new" | "control.classes" | "control.phones" | "control.pair" | "control.holders"
 *   | "drawer.tab-profile" | "drawer.profile" | "drawer.tab-settings" | "drawer.autonomy" | "drawer.chains"} TargetName
 */

/**
 * One step of the tour: its number, the count, its words and its element. `back` false disables Back (the first step shown).
 * @typedef {{ step: number, count: number, text: string, target: TargetName, back?: boolean }} TourStep
 */

/**
 * Where a finder looks: the frame's element, the top bar (the icon bar on the phone), the panel a route opened (the overlay on a computer, the sheet's
 * content on the phone), the layout and the world: the container of the focused building (`data-project`, CITY-WORLD R3-M8), where the world's finders look, or null when the
 * route has no project or no container holds it (they then find nothing, so a tour never lands on a neighbouring building).
 * @typedef {{ el: HTMLElement, bar: HTMLElement | null, panel: HTMLElement | null, desk: boolean, world: HTMLElement | null }} Scope
 */

/** What a finder found: the element, the room or the agent it stands for (the camera moves to it), whether it is of the world, and whether its box takes its descendants'. @typedef {{ el: HTMLElement, room?: string, agent?: string, world: boolean, union?: boolean, size?: { w: number, h: number } }} Found */

/**
 * The screen's model: the chrome's parts (each drawn by its block's own `set`, those given only) and the tour's step, or null when no tour runs.
 * `phone` is the phone shell's model and is read on the phone only; `top`, `list` and `controls` on a computer only.
 * @typedef {{
 *   top?: Parameters<ReturnType<typeof import("../blocks/topbar.js").createTopBar>["set"]>[0],
 *   list?: Parameters<ReturnType<typeof import("../blocks/left-list.js").createLeftList>["set"]>[0],
 *   follow?: import("../blocks/follow-bar-model.js").FollowModel,
 *   rail?: Parameters<ReturnType<typeof import("../blocks/agent-rail.js").createAgentRail>["set"]>[0],
 *   toasts?: Parameters<ReturnType<typeof import("../blocks/toasts.js").createToasts>["set"]>[0],
 *   controls?: Parameters<ReturnType<typeof import("../blocks/world-controls.js").createWorldControls>["set"]>[0],
 *   panel?: import("../blocks/feed.js").PanelModel,
 *   phone?: Parameters<ReturnType<typeof import("../blocks/phone-shell.js").createPhoneShell>["set"]>[0],
 *   tour: TourStep | null,
 * }} GuidedTourModel
 */

/**
 * The tour's handlers: Back, Next, Finish (Next on the last step) and Close (or Escape). `onFound`, `onShown` and `onMissing` are the screen's reports; `art` draws the owl (the bubble's avatar).
 * @typedef {{ onBack: () => void, onNext: () => void, onFinish: () => void, onClose: () => void,
 *   onFound: (found: Found) => void, onShown: (step: TourStep) => void, onMissing: (step: TourStep) => void, art?: () => HTMLElement }} TourHandlers
 * @typedef {import("./frame.js").FrameHandlers & { tour?: Partial<TourHandlers> }} GuidedTourHandlers
 */

/** @typedef {{ x: number, y: number, w: number, h: number }} Box */
/** @typedef {{ raf: (fn: (ts: number) => void) => number, caf: (id: number) => void }} Clock */

const none = () => {};

/** The gap between the lit element and the bubble (the tail), the gutter the bubble keeps from the frame's edge and the bubble's desk width. */
const GAP = 22;
const GUTTER = 16;
const BUBBLE_W = 340;
/** The bubble's height before it is measured. */
const BUBBLE_H = 180;
/** How long a step may wait for its element, on the frames' clock, and the most a page draw may stretch it to. */
export const MISSING_MS = 1500;
export const MISSING_CAP_MS = 5000;
/** How many frames the box must keep still before the loop rests. */
const SETTLED = 10;

// --- the targets -------------------------------------------------------------------------------------------------------------------------------------

/** @param {any} node @returns {any} */
const up = (node) => node.parentElement || null;
/** @param {Element | null | undefined} root @param {string} selector @returns {HTMLElement[]} */
const within = (root, selector) => (root ? /** @type {HTMLElement[]} */ (Array.from(root.querySelectorAll(selector))) : []);
/** @param {HTMLElement} node */
const word = (node) => (node.textContent || "").trim();
/** @param {HTMLElement} node @param {string} name */
const attr = (node, name) => node.getAttribute(name);

/** Whether an element, or an ancestor up to the scope's element, is hidden. @param {HTMLElement} node @param {Scope} scope */
function shows(node, scope) {
  for (let n = /** @type {any} */ (node); n; n = up(n)) {
    if (n.hidden) return false;
    if (n === scope.el) return true;
  }
  return true;
}

/** The room a tab belongs to is the box below the tab, of the size the interior put on the tab (a node property: no attribute in the page). @param {HTMLElement | null} tab @returns {{ size?: { w: number, h: number } }} */
function sizeOf(tab) {
  const size = tab && /** @type {any} */ (tab).roomSize;
  return size ? { size } : {};
}

/** @param {Scope} scope @param {HTMLElement | null | undefined} node @param {Partial<Found>} [more] @returns {Found | null} */
function found(scope, node, more = {}) {
  return node && shows(node, scope) ? { el: node, world: false, ...more } : null;
}

/** The first shown element of `root` that `test` accepts. @param {Scope} scope @param {HTMLElement | null | undefined} root @param {string} selector @param {(n: HTMLElement) => boolean} test */
function pick(scope, root, selector, test) {
  return within(root, selector).find((n) => test(n) && shows(n, scope)) || null;
}

/** @param {string} label @returns {(scope: Scope) => Found | null} */
const sectionOf = (label) => (scope) => found(scope, pick(scope, scope.panel, "section", (n) => attr(n, "aria-label") === label));
/** @param {string} room @returns {(scope: Scope) => Found | null} */
const roomOf = (room) => (scope) => {
  const node = pick(scope, scope.world, "[data-room]", (n) => attr(n, "data-room") === room);
  return found(scope, node, { room, world: true, ...sizeOf(node) });
};
/** @param {string} tab @returns {(scope: Scope) => Found | null} */
const drawerTab = (tab) => (scope) => {
  const bar = pick(scope, scope.panel, "[role=tablist]", (n) => attr(n, "aria-label") === "Agent drawer");
  return found(scope, pick(scope, bar, "[role=tab]", (n) => word(n) === tab));
};

/** The finders, one per name a step may light: each looks in the scope and returns what it found, or null while the element is absent or hidden. */
export const TARGETS = Object.freeze(/** @type {Record<TargetName, (scope: Scope) => Found | null>} */ ({
  "top.inbox": (scope) => found(scope, pick(scope, scope.bar, "button", (n) => (attr(n, "aria-label") || "").startsWith("Waiting for you")), { union: true }),
  "top.project": (scope) => found(scope, pick(scope, scope.bar, "button", (n) => attr(n, "aria-haspopup") === "listbox")),
  "list.card": (scope) => found(scope, pick(scope, scope.el, "section", (n) => attr(n, "role") === "region" && attr(n, "aria-label") === "Agents and places")),
  "world.reception": roomOf("reception"),
  "world.archive": roomOf("place:archive"),
  "world.control": roomOf("place:control"),
  "world.area": (scope) => {
    const node = pick(scope, scope.world, "[data-room]", (n) => { const room = attr(n, "data-room") || ""; return room !== "reception" && !room.startsWith("place:"); });
    const room = node ? attr(node, "data-room") || undefined : undefined;
    return found(scope, node, { room, world: true, ...sizeOf(node) });
  },
  "world.figure": (scope) => {
    const node = pick(scope, scope.world, "[data-agent]", (n) => attr(n, "data-agent") !== "planning");
    return found(scope, node, { agent: node ? attr(node, "data-agent") || undefined : undefined, world: true });
  },
  "world.marker": (scope) => found(scope, pick(scope, scope.world, ".wb-scr-03-marker", () => true), { world: true }),
  "channel.details": sectionOf("Details"),
  "channel.senders": sectionOf("Senders"),
  "archive.sources": sectionOf("Sources"),
  "archive.new": (scope) => found(scope, pick(scope, scope.panel, "button", (n) => word(n) === "New source")),
  "control.classes": sectionOf("Requirement classes"),
  "control.phones": sectionOf("Phones"),
  "control.holders": sectionOf("Holders of agent-chains"),
  "control.pair": (scope) => {
    const phones = pick(scope, scope.panel, "section", (n) => attr(n, "aria-label") === "Phones");
    return found(scope, pick(scope, phones, "button", (n) => word(n) === "Pair a phone"));
  },
  "drawer.tab-profile": drawerTab("Profile"),
  "drawer.tab-settings": drawerTab("Settings"),
  "drawer.profile": sectionOf("Profile"),
  "drawer.autonomy": sectionOf("Autonomous work"),
  "drawer.chains": (scope) => found(scope, pick(scope, scope.panel, "[data-tour]", (n) => attr(n, "data-tour") === "chains-sentence")),
}));

/**
 * Where the finders look in a frame. On a computer the bar is the top bar and the panel the frame's overlay; on the phone the bar is the icon bar and the
 * panel the content of the bottom sheet. The world is the container of `project`'s building, found by walking the frame's elements and comparing the `data-project` of each in
 * code (a project's id is never put into a selector), or null with no project or none such.
 * @param {import("./frame.js").Frame} frame
 * @param {string | null} [project]
 * @returns {Scope}
 */
export function scopeOf(frame, project = null) {
  const desk = !("shell" in frame);
  const el = frame.el;
  const world = project ? within(el, "[data-project]").find((n) => attr(n, "data-project") === project) || null : null;
  if ("shell" in frame) {
    const bar = within(el, "[role=group]").find((n) => attr(n, "aria-label") === "Icon bar") || null;
    const content = frame.shell.sheet.content();
    return { el, bar, panel: content ? /** @type {HTMLElement | null} */ (content.el || null) : null, desk, world };
  }
  return { el, bar: frame.top ? frame.top.el : null, panel: frame.overlay, desk, world };
}

// --- the placement -----------------------------------------------------------------------------------------------------------------------------------

/** @param {number} v @param {number} lo @param {number} hi */
const clamp = (v, lo, hi) => Math.min(Math.max(v, lo), Math.max(lo, hi));
/** @param {Box} a @param {Box} b */
const overlaps = (a, b) => a.w > 0 && a.h > 0 && b.w > 0 && b.h > 0 && a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

/**
 * Where the bubble stands: the side of the element with room, and the offsets (from the lit hole's top-left corner) that keep the bubble inside the frame
 * with its tail pointing at the element. Pure. On a computer a target taller than half the frame is lit whole with the bubble beside it, when a side fits;
 * otherwise (and on the phone) it is lit at its head, a third of the frame high, with the bubble under it, over it or, on a computer, beside it. The bubble
 * never overlaps an obstacle (the toast stack), unless no side is free.
 * @param {{ box: Box, area: { w: number, h: number }, desk: boolean, bubbleH?: number, obstacles?: Box[] }} input
 * @returns {{ hole: Box, side: "below" | "above" | "left" | "right", bw: number, bx: number, by: number, tx: number, ty: number }}
 */
export function placement({ box, area, desk, bubbleH = 0, obstacles = [] }) {
  const H = bubbleH > 0 ? bubbleH : BUBBLE_H;
  const bw = desk ? BUBBLE_W : Math.max(0, area.w - 2 * GUTTER);
  const x0 = clamp(box.x, 0, area.w);
  const y0 = clamp(box.y, 0, area.h);
  /** @type {Box} */
  let hole = { x: x0, y: y0, w: Math.max(0, Math.min(box.x + box.w, area.w) - x0), h: Math.max(0, Math.min(box.y + box.h, area.h) - y0) };

  /** @param {Box} b */
  const free = (b) => !obstacles.some((o) => overlaps(b, o));
  /** @param {"below" | "above" | "left" | "right"} side @returns {Box | null} the bubble's box on that side when it fits, else null */
  const fit = (side) => {
    /** @type {Box} */
    let b;
    if (side === "below" || side === "above") {
      const x = clamp(hole.x, GUTTER, area.w - GUTTER - bw);
      const y = side === "below" ? hole.y + hole.h + GAP : hole.y - GAP - H;
      b = { x, y, w: bw, h: H };
      if (side === "below" ? y + H > area.h - GUTTER : y < GUTTER) return null;
    } else {
      const y = clamp(hole.y, GUTTER, area.h - GUTTER - H);
      const x = side === "left" ? hole.x - GAP - bw : hole.x + hole.w + GAP;
      b = { x, y, w: bw, h: H };
      if (side === "left" ? x < GUTTER : x + bw > area.w - GUTTER) return null;
    }
    return free(b) ? b : null;
  };

  /** @type {"below" | "above" | "left" | "right" | null} */
  let side = null;
  const tall = hole.h > area.h / 2;
  if (desk && tall) side = fit("left") ? "left" : fit("right") ? "right" : null;
  if (!side) {
    if (tall) hole = { ...hole, h: Math.min(hole.h, Math.round(area.h / 3)) };
    const order = /** @type {("below" | "above" | "left" | "right")[]} */ (desk ? ["below", "above", "left", "right"] : ["below", "above"]);
    side = order.find((s) => fit(s)) || null;
  }
  if (!side) side = area.h - (hole.y + hole.h) >= hole.y ? "below" : "above";

  let bx = 0;
  let by = 0;
  let tx = 24;
  let ty = 20;
  if (side === "below" || side === "above") {
    bx = clamp(hole.x, GUTTER, area.w - GUTTER - bw) - hole.x;
    tx = clamp(hole.x + Math.min(hole.w / 2, 40) - (hole.x + bx) - 5, 12, bw - 24);
  } else {
    by = clamp(hole.y, GUTTER, area.h - GUTTER - H) - hole.y;
    ty = clamp(hole.y + Math.min(hole.h / 2, 40) - (hole.y + by) - 5, 12, H - 24);
  }
  return { hole, side, bw, bx, by, tx, ty };
}

// --- the screen --------------------------------------------------------------------------------------------------------------------------------------

/** @param {any} node */
const keepsEscape = (node) => Boolean(node) && (node.isContentEditable || ((node.tagName === "INPUT" || node.tagName === "TEXTAREA") && Boolean(node.value)));

/** @returns {Clock | null} */
function browserClock() {
  const g = /** @type {any} */ (globalThis);
  return typeof g.requestAnimationFrame === "function" && typeof g.cancelAnimationFrame === "function"
    ? { raf: (fn) => g.requestAnimationFrame(fn), caf: (id) => g.cancelAnimationFrame(id) } : null;
}

/**
 * `frame`, when given, is the host's frame the tour runs over (its layout is the frame's; `backdrop` and the frame's handlers are then not used); without it
 * the screen builds its own over `backdrop`. `clock` is the animation frames' (the page's, by default); with none the screen takes one measure per `set` and
 * `relayout`, and never calls `onMissing`.
 * @param {{ layout?: import("./frame.js").Layout, backdrop?: import("./frame.js").Backdrop, handlers?: GuidedTourHandlers, agentLook?: import("./frame.js").LookOf,
 *   frame?: import("./frame.js").Frame, clock?: Clock | null, project?: () => string | null }} options
 * `project` gives the route's project when the world's finders are used: they look in that building's container alone (7.2).
 */
export function createScreen({ layout = "desk", backdrop, handlers = {}, agentLook, frame: host, clock: given, project = () => null }) {
  const built = host || (layout === "phone" ? createPhoneFrame({ backdrop: backdropOf(backdrop), handlers, agentLook })
    : createDesktopFrame({ backdrop: backdropOf(backdrop), handlers, agentLook }));
  const phone = "shell" in built;
  const mobile = "shell" in built ? built : null;
  const desk = "shell" in built ? null : built;
  const frame = built;
  const clock = given === undefined ? browserClock() : given;
  const own = handlers.tour || {};
  const events = { onClose: own.onClose || none, onFound: own.onFound || none, onShown: own.onShown || none, onMissing: own.onMissing || none };

  const tour = createTour({ onBack: none, onNext: none, onFinish: none, onClose: none, ...handlers.tour });
  // the box over the element, the spotlight round it and the bubble beside it; the layer places it by custom properties
  const hole = h("span", { class: "wb-scr-25-hole", "aria-hidden": "true" });
  const lit = spotlight(hole);
  lit.append(tour.el);
  const spot = h("div", { class: "wb-scr-25-spot", hidden: true }, lit);
  const layer = h("div", { class: "wb-scr-25-layer" }, spot);

  const el = frame.el;
  /** the step the caller wants shown, and the one the layer shows now (they differ while the new element is not yet shown) @type {TourStep | null} */
  let wanted = null;
  let running = false;
  let reportedFound = false;
  let reportedMissing = false;
  let scrolled = false;
  /** a step set that has not been shown yet: the first measure that shows it reports it, whether or not its bubble's words changed */
  let fresh = false;
  /** the frames' clock: the id of the pending frame, the timestamps of the step's first frame and its deadline, the frames the box has stood still */
  let pending = 0;
  /** @type {number | null} */
  let first = null;
  let deadline = 0;
  /** the frame the target was last seen inside the layer: a world element that stood there and is gone for one frame (the camera changed level and its container is placed a frame later) is not missing */
  let lastSeen = -Infinity;
  let rebudget = false;
  let still = 0;
  let last = "";
  let drawnBubble = "";
  /** @type {AbortController | null} */
  let life = null;

  /** @param {Element} node @returns {{ left: number, top: number, right: number, bottom: number } | null} */
  function rectOf(node) {
    if (typeof node.getBoundingClientRect !== "function") return null;
    const r = node.getBoundingClientRect();
    return r && typeof r.left === "number" ? r : null;
  }

  /** The layer's box and its scale (a frame the screens page draws scaled), or null where nothing can be measured (a fake document). */
  function layerBox() {
    const r = rectOf(layer);
    if (!r || !(r.right - r.left > 0)) return null;
    const width = r.right - r.left;
    const scale = width / (layer.offsetWidth || width);
    return { left: r.left, top: r.top, scale, w: width / scale, h: (r.bottom - r.top) / scale };
  }

  /** The visible part of an element of the panel: its rect cut to the nearest scrolling ancestor's, up to the panel. @param {HTMLElement} node @param {Scope} scope */
  function visibleRect(node, scope) {
    const r = rectOf(node);
    if (!r) return null;
    let { left, top, right, bottom } = r;
    const g = /** @type {any} */ (globalThis);
    if (scope.panel && scope.panel.contains(node) && typeof g.getComputedStyle === "function") {
      for (let a = up(node); a; a = up(a)) {
        const overflow = g.getComputedStyle(a).overflowY;
        if (overflow === "auto" || overflow === "scroll") {
          const b = rectOf(a);
          if (b) { left = Math.max(left, b.left); top = Math.max(top, b.top); right = Math.min(right, b.right); bottom = Math.min(bottom, b.bottom); }
          break;
        }
        if (a === scope.panel) break;
      }
    }
    return { left, top, right: Math.max(left, right), bottom: Math.max(top, bottom) };
  }

  /** An element's box in the layer's pixels; its descendants' too when `union` (the inbox's count badge hangs outside the button); cut to `clip` when given. @param {HTMLElement} node @param {boolean} [union] @param {{ left: number, top: number, right: number, bottom: number } | null} [clip] */
  function boxIn(node, union = false, clip = null) {
    const L = layerBox();
    const r = rectOf(node);
    if (!L || !r) return null;
    let { left, top, right, bottom } = clip || r;
    if (union) {
      for (const d of Array.from(node.querySelectorAll("*"))) {
        const b = rectOf(d);
        if (!b || !(b.right - b.left > 0) || !(b.bottom - b.top > 0)) continue;
        left = Math.min(left, b.left); top = Math.min(top, b.top); right = Math.max(right, b.right); bottom = Math.max(bottom, b.bottom);
      }
    }
    return { x: (left - L.left) / L.scale, y: (top - L.top) / L.scale, w: (right - left) / L.scale, h: (bottom - top) / L.scale };
  }

  /** Bring an element that lies in a scrolled panel into view by the panel body's `scrollTop`, never by `scrollIntoView`. @param {HTMLElement} node @param {Scope} scope */
  function scrollIn(node, scope) {
    const g = /** @type {any} */ (globalThis);
    if (!scope.panel || !scope.panel.contains(node) || typeof g.getComputedStyle !== "function") return;
    const r = rectOf(node);
    if (!r) return;
    for (let a = up(node); a; a = up(a)) {
      const overflow = g.getComputedStyle(a).overflowY;
      if ((overflow === "auto" || overflow === "scroll") && a.scrollHeight > a.clientHeight) {
        const b = rectOf(a);
        if (!b) return;
        if (r.top < b.top) a.scrollTop += r.top - (b.top + 8);
        else if (r.bottom > b.bottom) a.scrollTop += Math.max(0, Math.min(r.bottom - b.bottom + 8, r.top - (b.top + 8)));
        return;
      }
      if (a === scope.panel) return;
    }
  }

  /**
   * One measure of the wanted step. Returns whether the step is drawn now (its element found, with a box inside the layer, or nothing to measure).
   * @param {number} ts the frame's timestamp, or 0 with no clock
   */
  function measure(ts) {
    const step = wanted;
    if (!step || !running) return true;
    const scope = scopeOf(frame, project());
    const target = TARGETS[step.target](scope);
    if (target && !reportedFound) { reportedFound = true; events.onFound(target); }
    let box = null;
    if (target) {
      if (!scrolled && !target.world) { scrolled = true; scrollIn(target.el, scope); }
      box = boxIn(target.el, target.union, target.world ? null : visibleRect(target.el, scope));
      if (box && target.size) {   // a room: the box under its tab, at the tab's own scale
        const k = target.el.offsetWidth > 0 ? box.w / target.el.offsetWidth : 1;
        box = { x: box.x, y: box.y + box.h, w: target.size.w * k, h: target.size.h * k };
      }
    }
    const L = layerBox();
    const measurable = Boolean(L && box);
    const inside = !measurable || (box !== null && L !== null && box.w > 0 && box.h > 0 && box.x + box.w > 0 && box.x < L.w && box.y + box.h > 0 && box.y < L.h);
    if (!target || !inside) {
      if (clock && !reportedMissing && ts >= deadline && ts >= lastSeen + MISSING_MS) { reportedMissing = true; events.onMissing(step); }
      return false;
    }
    lastSeen = ts;
    const area = L ? { w: L.w, h: L.h } : { w: 0, h: 0 };
    const obstacles = [];
    if (L && desk && desk.toasts && desk.toasts.el.children.length) {
      const o = boxIn(desk.toasts.el);
      if (o) obstacles.push(o);
    }
    const put = placement({ box: box || { x: 0, y: 0, w: 0, h: 0 }, area, desk: !phone, bubbleH: tour.el.offsetHeight || 0, obstacles });
    const opened = fresh;
    fresh = false;
    spot.hidden = false;
    const set = (/** @type {string} */ name, /** @type {number} */ px) => spot.style.setProperty(`--wb-scr-25-${name}`, `${Math.round(px * 100) / 100}px`);
    set("x", put.hole.x); set("y", put.hole.y); set("w", put.hole.w); set("h", put.hole.h);
    set("bw", put.bw); set("bx", put.bx); set("by", put.by); set("tx", put.tx); set("ty", put.ty);
    // the bubble is drawn again only when its words or its side change: a frame that measures the same box leaves it (and the focus in it) alone
    const bubble = `${step.step}|${step.count}|${step.text}|${put.side}|${step.back}`;
    if (bubble !== drawnBubble) {
      drawnBubble = bubble;
      tour.set({ step: step.step, count: step.count, text: step.text, side: put.side, phone, ...(step.back === undefined ? {} : { back: step.back }) });
      const cls = tour.el.classList;
      cls.remove("wb-scr-25-bb", "wb-scr-25-bs");
      cls.add(put.side === "below" || put.side === "above" ? "wb-scr-25-bb" : "wb-scr-25-bs");
    }
    // a step that opens moves the focus into the bubble, on its text
    if (opened) { tour.focusText(); events.onShown(step); }
    const key = `${put.hole.x},${put.hole.y},${put.hole.w},${put.hole.h},${put.side}`;
    still = key === last ? still + 1 : 0;
    last = key;
    return !target.world;
  }

  /** The loop: measure on each frame until the box has stood still for a while; a world element is followed for as long as it is shown. @param {number} ts */
  function frameTick(ts) {
    pending = 0;
    if (!running || !wanted) return;
    if (first === null) { first = ts; deadline = ts + MISSING_MS; }
    if (rebudget) { rebudget = false; deadline = Math.min(ts + MISSING_MS, first + MISSING_CAP_MS); }
    const rest = measure(ts);
    if (rest && still >= SETTLED) return;
    // a step still missing after the longest wait the page's draws can give it stops the loop: the next `set` or `relayout` starts it again
    if (!rest && reportedMissing && ts >= first + MISSING_CAP_MS) return;
    if (clock && !pending) pending = clock.raf(frameTick);
  }

  /** Start the loop again, or take the one measure a screen with no clock takes. */
  function kick() {
    if (!running || !wanted) return;
    still = 0;
    if (!clock) { measure(0); return; }
    if (!pending) pending = clock.raf(frameTick);
  }

  /** @param {KeyboardEvent} event */
  function onKey(event) {
    if (!running || event.key !== "Escape" || event.isComposing) return;
    if (keepsEscape(event.target)) return;
    event.preventDefault();
    event.stopPropagation();
    events.onClose();
  }

  function begin() {
    running = true;
    el.append(layer);
    el.addEventListener("keydown", /** @type {any} */ (onKey), true);
    life = new AbortController();
    const win = /** @type {any} */ (typeof window === "undefined" ? null : window);
    if (win && typeof win.addEventListener === "function") win.addEventListener("resize", kick, { signal: life.signal });
  }

  function finish() {
    if (!running) return;
    running = false;
    if (pending && clock) clock.caf(pending);
    pending = 0;
    first = null;
    lastSeen = -Infinity;
    el.removeEventListener("keydown", /** @type {any} */ (onKey), true);
    if (life) life.abort();
    life = null;
    layer.remove();
    spot.hidden = true;
    wanted = null;
    fresh = false;
    drawnBubble = "";
  }

  /** @param {GuidedTourModel} model */
  function set(model) {
    if (desk) {
      if (desk.top && model.top) desk.top.set(model.top);
      if (desk.list && model.list) desk.list.set(model.list);
      if (desk.controls && model.controls) desk.controls.set(model.controls);
      if (desk.panel && model.panel) { desk.panel.set(model.panel); desk.setPanel(model.panel.view); }
    }
    if (mobile) {
      if (model.phone) mobile.shell.set(model.phone);
      if (mobile.panel && model.panel) mobile.panel.set(model.panel);
    }
    if (frame.follow && model.follow) frame.follow.set(model.follow);
    if (frame.rail && model.rail) frame.rail.set(model.rail);
    if (frame.toasts && model.toasts) frame.toasts.set(model.toasts);

    const step = model.tour;
    el.classList.toggle("wb-scr-25-on", Boolean(step));
    if (!step) { finish(); return; }
    if (!running) begin();
    const same = wanted && wanted.step === step.step && wanted.text === step.text && wanted.target === step.target && wanted.back === step.back;
    wanted = step;
    if (!same) {
      fresh = true;
      reportedFound = false;
      reportedMissing = false;
      scrolled = false;
      first = null;
      lastSeen = -Infinity;
    }
    kick();
  }

  /** The page drew again (a route, a drawer, a tab): measure again, and give a step that is still missing the time of a new draw. */
  function relayout() {
    if (!running || !wanted) return;
    rebudget = true;
    kick();
  }

  return { el, set, relayout, frame, tour, layer };
}
