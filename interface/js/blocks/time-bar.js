// @ts-check
// The time bar's track (UB-12), a site component: the lane chart, one lane for each agent it shows (at most 5), each starting with the agent's bust at 1x
// and its name; the stretches that were not recorded, hatched across every lane; a native range input whose thumb is the playhead; over the lanes one
// invisible button for each task (for the pointer only, never a tab stop) with the library's tooltip; under the track the hours and the legend. The block
// seeks nothing itself: the range and a task's click call `onSeek` with a minute, and the screen moves the replay.

import { h, svg } from "../dom.js";
import { shownAgent } from "../format.js";
import { bust } from "./bust.js";
import { spinner } from "./spinner.js";
import { WORDS, hhmm, hourTicks, lanePaths, laneSummary, percent, taskName, taskSpan, tipSide } from "./replay-model.js";

/** @typedef {import("./replay-model.js").Lane} Lane */
/** @typedef {import("./replay-model.js").Task} Task */
/** @typedef {import("./replay-model.js").Gap} Gap */
/** @typedef {import("../office/art/character/appearance.js").Appearance} Look */
/**
 * @typedef {{ status: "ready" | "loading" | "empty", span: number, minute: number, lanes: Lane[], gaps?: Gap[], dragging?: boolean }} BarModel
 * `empty` is a day with no record: the track is hatched end to end, holds no lanes and no playhead, and the range is disabled.
 */

/** A press that moves more than this many pixels scrubs; less is a click. */
const DRAG_PX = 3;

/**
 * @param {HTMLElement} node
 * @param {boolean} on
 */
export function setDisabled(node, on) {
  /** @type {HTMLButtonElement} */ (node).disabled = on;
  if (on) node.setAttribute("disabled", "");
  else node.removeAttribute("disabled");
}

/**
 * The agent's bust at 1x (20 px) when the screen knows its look, else the empty 20 px slot.
 * @param {((agent: string) => Look | undefined) | undefined} agentLook
 * @param {string} agent
 * @returns {HTMLElement}
 */
export function avatarOf(agentLook, agent) {
  const look = agentLook ? agentLook(agent) : undefined;
  return look ? bust(look) : h("span", { class: "wb-blk-avatar-art", "aria-hidden": "true" });
}

/**
 * @param {{ onSeek: (minute: number) => void, taskHref?: (task: Task) => string, agentLook?: (agent: string) => Look | undefined }} handlers
 */
export function createTimeBar({ onSeek, taskHref = () => "#", agentLook }) {
  const range = /** @type {HTMLInputElement} */ (h("input", { type: "range", class: "wb-blk-rp-range", min: "0", step: "1", "aria-label": WORDS.time }));
  const track = h("div", { class: "wb-blk-rp-track" });
  const names = h("div", { class: "wb-blk-rp-names", "aria-hidden": "true" });
  const tasks = h("div", { class: "wb-blk-rp-tasks", "aria-hidden": "true" });
  const tips = h("div", { class: "wb-blk-rp-tips", "aria-hidden": "true" });
  const axis = h("div", { class: "wb-blk-rp-axis", "aria-hidden": "true" });
  const legend = h("div", { class: "wb-blk-rp-legend", "aria-hidden": "true" },
    h("span", { class: "wb-blk-rp-key" }, h("span", { class: "wb-blk-rp-swatch is-working" }), WORDS.working),
    h("span", { class: "wb-blk-rp-key" }, h("span", { class: "wb-blk-rp-swatch is-waiting" }), WORDS.waiting));
  const el = h("div", { class: "wb-blk wb-blk-rp-scrub" });

  /** @type {BarModel} */
  let model = { status: "loading", span: 0, minute: 0, lanes: [] };
  let shape = "";
  /** @type {Map<string, { button: HTMLElement, task: Task, row: number }>} */
  let segments = new Map();
  /** @type {{ id: string, pinned: boolean } | null} */
  let tip = null;
  let dragged = false;

  // --- the playhead: the range input ------------------------------------------------------------------------------------------
  range.addEventListener("input", () => onSeek(Number(range.value)));
  const startDrag = () => { if (!range.disabled) range.classList.add("is-drag"); };
  const endDrag = () => { if (!model.dragging) range.classList.remove("is-drag"); };
  range.addEventListener("pointerdown", startDrag);
  range.addEventListener("pointerup", endDrag);
  range.addEventListener("pointercancel", endDrag);
  range.addEventListener("blur", endDrag);

  // --- the task tooltip -------------------------------------------------------------------------------------------------------
  function drawTip() {
    const found = tip ? segments.get(tip.id) : undefined;
    for (const [id, seg] of segments) {
      seg.button.classList.toggle("is-picked", Boolean(tip && tip.pinned && tip.id === id));
    }
    if (!tip || !found) {
      tips.replaceChildren();
      tips.setAttribute("aria-hidden", "true");
      return;
    }
    const { task } = found;
    const node = h("div", { class: "pui-tooltip wb-blk-rp-tip" }, h("span", { class: "wb-blk-rp-tip-title", text: taskName(task) }), h("span", { class: "wb-blk-rp-tip-time", text: taskSpan(task) }));
    if (tipSide(task, model.span) === "end") node.classList.add("is-end");
    node.style.setProperty("--wb-x", String(percent(task.from, model.span)));
    node.style.setProperty("--wb-b", String(percent(model.span - task.from, model.span)));
    if (tip.pinned) {
      node.classList.add("is-pinned");
      node.setAttribute("role", "dialog");
      node.setAttribute("aria-label", `Task ${taskName(task)}`);
      const link = h("a", { class: "wb-blk-rp-tip-link", href: taskHref(task), text: WORDS.openTask });
      link.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => { if (event.key === "Escape") closeTip(true, event); });
      node.append(link);
      tips.removeAttribute("aria-hidden");
    } else {
      node.setAttribute("role", "tooltip");
      tips.setAttribute("aria-hidden", "true");
    }
    tips.replaceChildren(node);
  }

  /**
   * @param {boolean} refocus put the focus back on the segment
   * @param {{ stopPropagation?: () => void, preventDefault?: () => void }} [event]
   */
  function closeTip(refocus, event) {
    if (!tip) return;
    const seg = segments.get(tip.id);
    tip = null;
    drawTip();
    if (event && event.stopPropagation) event.stopPropagation();
    if (refocus && seg) seg.button.focus({ preventScroll: true });
  }

  /** @param {string} id */
  const showTip = (id) => {
    if (tip && tip.pinned && tip.id !== id) return;   // a clicked tooltip stays until Esc, a click elsewhere or the focus leaves it
    if (tip && tip.id === id) return;
    tip = { id, pinned: false };
    drawTip();
  };

  /**
   * The minute under a pointer's x, from the track's box.
   * @param {number} clientX
   */
  const minuteAt = (clientX) => {
    const box = track.getBoundingClientRect ? track.getBoundingClientRect() : null;
    if (!box || box.width <= 0) return model.minute;
    const share = Math.min(1, Math.max(0, (clientX - box.left) / box.width));
    return Math.round(share * model.span);
  };

  /**
   * @param {Task} task
   * @param {number} row
   */
  function segment(task, row) {
    const button = h("button", { type: "button", class: "wb-blk-rp-task", tabindex: "-1", "aria-label": `${taskName(task)}, ${taskSpan(task)}` });
    button.style.setProperty("--wb-x", String(percent(task.from, model.span)));
    button.style.setProperty("--wb-a", String(percent(task.to - task.from, model.span)));
    button.addEventListener("mouseenter", () => { button.classList.add("is-hover"); showTip(task.id); });
    button.addEventListener("mouseleave", () => {
      button.classList.remove("is-hover");
      if (tip && tip.id === task.id && !tip.pinned && document.activeElement !== button) closeTip(false);
    });
    button.addEventListener("focus", () => showTip(task.id));
    button.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => { if (event.key === "Escape") closeTip(true, event); });
    // a press that starts here and moves scrubs the playhead as a drag anywhere on the track; only a press without movement is a click
    /** @type {number | null} */
    let pressX = null;
    button.addEventListener("pointerdown", (/** @type {PointerEvent} */ event) => {
      pressX = event.clientX;
      dragged = false;
      if (button.setPointerCapture && event.pointerId !== undefined) { try { button.setPointerCapture(event.pointerId); } catch { /* not captured */ } }
    });
    button.addEventListener("pointermove", (/** @type {PointerEvent} */ event) => {
      if (pressX === null) return;
      if (!dragged && Math.abs(event.clientX - pressX) <= DRAG_PX) return;
      dragged = true;
      range.classList.add("is-drag");
      onSeek(minuteAt(event.clientX));
    });
    const release = () => { pressX = null; endDrag(); };
    button.addEventListener("pointerup", release);
    button.addEventListener("pointercancel", release);
    button.addEventListener("click", () => {
      if (dragged) { dragged = false; return; }
      // a browser that does not focus a clicked button would leave the held tooltip with no focusout and no Esc to close it
      button.focus({ preventScroll: true });
      tip = { id: task.id, pinned: true };
      drawTip();
      onSeek(task.from);
    });
    segments.set(task.id, { button, task, row });
    return button;
  }

  // the clicked tooltip closes when the focus leaves both the segment and the tooltip
  el.addEventListener("focusout", (/** @type {FocusEvent} */ event) => {
    if (!tip) return;
    const next = /** @type {Node | null} */ (event.relatedTarget);
    const seg = segments.get(tip.id);
    if (next && ((seg && seg.button.contains(next)) || tips.contains(next))) return;
    if (next === null && seg && seg.button.classList.contains("is-hover")) return;
    closeTip(false);
  });
  tips.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => { if (event.key === "Escape") closeTip(true, event); });

  // --- the drawing ------------------------------------------------------------------------------------------------------------
  function build() {
    const { status, span, lanes } = model;
    const gaps = status === "empty" ? [{ from: 0, to: span }] : (model.gaps || []);
    el.style.setProperty("--wb-c", String(Math.max(1, lanes.length)));
    segments = new Map();
    tip = null;
    tips.replaceChildren();
    tips.setAttribute("aria-hidden", "true");
    if (status === "loading") {
      track.className = "wb-blk-rp-track is-load";
      track.replaceChildren(h("div", { class: "wb-blk-rp-load", role: "status" }, spinner(16), h("span", { text: WORDS.loading })));
      el.replaceChildren(track);
      return;
    }
    track.className = "wb-blk-rp-track";
    names.replaceChildren(...lanes.map((lane) => h("span", { class: "wb-blk-rp-av" }, avatarOf(agentLook, lane.agent), h("span", { class: "wb-blk-rp-nm", title: shownAgent(lane.agent), text: shownAgent(lane.agent) }))));
    /** @type {HTMLElement[]} */
    const layers = [];
    if (status === "ready") {
      layers.push(h("div", { class: "wb-blk-rp-lanes" }, ...lanes.map((lane) => {
        const paths = lanePaths(lane, span);
        return h("div", { class: "wb-blk-rp-lane", role: "img", "aria-label": laneSummary(lane, gaps) },
          svg("svg", { viewBox: `0 0 ${paths.columns} 1`, preserveAspectRatio: "none", "shape-rendering": "crispEdges", "aria-hidden": "true" },
            paths.working ? svg("path", { class: "wb-blk-rp-bar is-working", d: paths.working }) : null,
            paths.waiting ? svg("path", { class: "wb-blk-rp-bar is-waiting", d: paths.waiting }) : null,
            paths.notches ? svg("path", { class: "wb-blk-rp-notch", d: paths.notches }) : null));
      })));
    }
    for (const gap of gaps) {
      const node = h("span", { class: "wb-blk-rp-gap" }, h("span", { class: "wb-blk-rp-gap-label wb-blk-t-micro", text: WORDS.notRecorded }));
      node.style.setProperty("--wb-x", String(percent(gap.from, span)));
      node.style.setProperty("--wb-a", String(percent(gap.to - gap.from, span)));
      layers.push(node);
    }
    track.replaceChildren(...layers, range);
    tasks.replaceChildren(...(status === "ready" ? lanes.map((lane, i) => {
      const row = h("div", { class: "wb-blk-rp-trow" }, ...lane.tasks.map((task) => segment(task, i)));
      row.style.setProperty("--wb-y", String(i));
      return row;
    }) : []));
    axis.replaceChildren(...hourTicks(span).map((tick) => {
      const label = h("span", { text: tick.label });
      label.style.setProperty("--wb-x", String(tick.at));
      return label;
    }));
    el.replaceChildren(names, track, ...(status === "ready" ? [tasks, tips] : []), axis, legend);
  }

  /** @param {BarModel} next */
  function set(next) {
    model = next;
    const key = JSON.stringify([next.status, next.span, next.lanes, next.gaps || []]);
    if (key !== shape) { shape = key; build(); }
    const empty = next.status !== "ready";
    const value = empty ? 0 : Math.min(next.span, Math.max(0, next.minute));
    range.max = String(next.span);
    range.setAttribute("max", String(next.span));
    range.value = String(value);
    range.setAttribute("value", String(value));
    range.setAttribute("aria-valuetext", hhmm(value));
    setDisabled(range, empty);
    range.classList.toggle("is-nothumb", next.status === "empty");
    range.classList.toggle("is-drag", Boolean(next.dragging));
  }

  return {
    el, set, range,
    /** The segment of a task, for a screen that restores the focus; null when the task is not drawn. @param {string} id */
    segmentOf: (id) => { const seg = segments.get(id); return seg ? seg.button : null; },
    /** Close a task's tooltip (Esc on the screen). */
    closeTip: () => closeTip(false),
    /**
     * Show a task's tooltip as hover or focus shows it, or held open with "Open task" (`pinned`), for a screen that restores it after a redraw.
     * @param {string} id
     * @param {{ pinned?: boolean, hover?: boolean }} [options]
     */
    showTask: (id, { pinned = false, hover = false } = {}) => {
      const seg = segments.get(id);
      if (!seg) return;
      seg.button.classList.toggle("is-hover", hover);
      tip = { id, pinned };
      drawTip();
    },
  };
}
