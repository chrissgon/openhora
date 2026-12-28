// @ts-check
// The room board (UB-18c, SCREEN-15): a room's real task list, the waiting rows first, then To do, In progress and Done (today only), each with its
// count; a held row carries the pin, its reason and its command. The arrow keys move through the rows and Enter opens one. A view for the place panel's
// shell: it draws and calls its handlers, and every word that came from data is set as text.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { arrowNav } from "../frame/arrows.js";
import { section, command, failure, emptyBlock } from "./place-panel.js";
import { loadingLine } from "./spinner.js";
import { bust } from "./bust.js";

/** The columns, in their order, with their muted lines. */
export const COLUMNS = Object.freeze([
  { key: "waiting", title: "Waiting for you", note: null },
  { key: "todo", title: "To do", note: null },
  { key: "doing", title: "In progress", note: "The waiting task above is in progress too." },
  { key: "done", title: "Done", note: "Today only, by the runtime's clock." },
]);

/**
 * The state's look: the class of the avatar's mark and of the state word (waiting, held, working or idle).
 * @param {string} state
 * @param {boolean} held
 */
export function stateLook(state, held) {
  if (state === "waiting for you") return "is-waiting";
  if (held) return "is-held";
  if (state === "running" || state === "working") return "is-working";   // "working" is the boards' word for a task in progress (s15)
  return "is-idle";
}

/**
 * A task row's accessible name: "<title>, <agent>, <state>"; a task with no agent reads "no agent".
 * @param {TaskRow} task
 */
export function taskName(task) {
  return `${task.title}, ${task.agent || "no agent"}, ${task.state}`;
}

/**
 * @typedef {{ id: string, title: string, agent: string | null, state: string, extra?: string | null, whole?: boolean, held?: { reason: string, command: string } | null }} TaskRow
 * @typedef {{ state: "ready" | "error", error?: string | null, room: string, waiting?: TaskRow[], todo?: TaskRow[], doing?: TaskRow[], done?: TaskRow[],
 *   doneNote?: string | null, doneFailed?: boolean, doneLoading?: string | null, finished?: boolean, back?: string | null, sheet?: "half" | "full" | null }} BoardModel
 * `doneFailed`: `doneNote` is of a read that failed, drawn with Try again. `doneLoading`: the words of the Done column while its day is being read.
 * `finished`: the room has tasks that are over.
 * @typedef {{ key: string, node: HTMLElement | null }} Kept the failure or the loading line of the Done column, kept while it says the same
 */

/**
 * @param {BoardModel} model
 * @param {{ onOpenTask?: (id: string) => void, onCopy?: (text: string) => unknown, onRetry?: () => unknown, kept?: Kept,
 *   agentLook?: (agent: string) => import("../office/art/character/appearance.js").Appearance | undefined }} handlers
 * @returns {import("./place-panel.js").PanelView}
 */
export function boardView(model, { onOpenTask, onCopy, onRetry, agentLook, kept = { key: "", node: null } }) {
  const base = { title: model.room, name: `${model.room} board`, back: model.back, sheet: model.sheet };
  if (model.state === "error") return { ...base, body: [failure(model.error, onRetry, model.room)] };
  const columns = COLUMNS.map((c) => ({ ...c, tasks: /** @type {TaskRow[]} */ (model[/** @type {"waiting" | "todo" | "doing" | "done"} */ (c.key)] || []) }));
  /** A node that is told once: the same one while it says the same. @param {string} key @param {() => HTMLElement} make */
  const once = (key, make) => {
    if (kept.key !== key || !kept.node) { kept.key = key; kept.node = make(); }
    return kept.node;
  };
  let doneNote = null;
  if (model.doneFailed) doneNote = once(`failed ${model.room}`, () => failure(model.doneNote, onRetry, `clock ${model.room}`));
  else if (model.doneNote) doneNote = h("p", { class: "wb-blk-t-small wb-blk-t-muted", role: "status", text: model.doneNote });
  const loading = model.doneLoading ? once(`loading ${model.room}`, () => loadingLine(String(model.doneLoading))) : null;
  if (!columns.some((c) => c.tasks.length) && !doneNote && !loading) {
    return { ...base, name: `${model.room} board, empty`, body: [emptyBlock(model.finished ? "No open task in this room." : "No task in this room yet.")] };
  }

  /** @param {TaskRow} task */
  const row = (task) => {
    const look = stateLook(task.state, Boolean(task.held));
    const meta = h("span", { class: "wb-blk-pl-task-m" });
    if (task.agent) {
      const said = `${task.agent}, ${task.state}`;
      const art = agentLook && agentLook(task.agent.toLowerCase());
      meta.append(h("span", { class: "wb-blk-avatar wb-blk-pl-av", role: "img", "aria-label": said, title: said },
        art ? bust(art) : h("span", { class: "wb-blk-avatar-art" }), h("span", { class: `wb-blk-avatar-mark ${look}`, "aria-hidden": "true" })),
      h("span", { class: "wb-blk-pl-name", text: task.agent }));
    } else {
      meta.append(h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "no agent" }));
    }
    meta.append(h("span", { class: `wb-blk-t-small wb-blk-pl-sw ${look}`, text: task.state }));
    if (task.held) meta.append(h("span", { class: "wb-blk-pl-held" }, icon("pin", 12), h("span", { text: `held: ${task.held.reason}` })));
    // `whole`: a sentence the person has to read whole (why the task is held) wraps; any other line is cut at the row's width
    if (task.extra) meta.append(h("span", { class: `wb-blk-t-small wb-blk-t-muted${task.whole ? "" : " wb-blk-pl-cut"}`, text: task.extra }));
    const button = h("button", { class: `wb-blk-pl-task${look === "is-waiting" ? " is-waiting" : ""}`, type: "button", "aria-label": taskName(task), title: task.title, "data-id": task.id, "data-key": `task ${task.id}` },
      h("span", { class: "wb-blk-pl-task-t", text: task.title }), meta);
    button.addEventListener("click", () => { if (onOpenTask) onOpenTask(task.id); });
    return h("li", { class: "pui-list-item wb-blk-pl-task-li" }, button,
      task.held ? command("", task.held.command, { onCopy, name: "Copy: the held task", key: `copy ${task.id}` }) : null);
  };
  // a column with no task is not drawn; a task that waits for the person is in progress too, so In progress counts it and says so
  const waiting = columns[0].tasks.length;
  const body = columns.filter((c) => c.tasks.length).map((c) => {
    const doing = c.key === "doing";
    return section(c.title, { count: c.tasks.length + (doing ? waiting : 0), note: doing && !waiting ? null : c.note },
      h("ul", { class: "pui-list pui-hoverable wb-blk-pl-tasks" }, ...c.tasks.map(row)));
  });
  const done = COLUMNS[3];
  if (loading) body.push(section(done.title, { note: done.note }, loading));
  const holder = h("div", { class: "wb-blk-pl-board" }, ...body, doneNote);
  // one list for the keys: the arrows move through every row of the board, Enter opens one (the button's own)
  arrowNav(holder, ".wb-blk-pl-task");
  return { ...base, body: [holder] };
}
