// @ts-check
// The task detail (UB-16, SCREEN-8, a task's own half): the drawer content of one task with its runs, opened from a room board's row, a feed line or a
// lane notch's "Open task". Top to bottom (activity REQ-60, REQ-61): the head ("Back to <opener>" with Close when opened from another drawer content,
// else Close on the title's first line; the title whole; the state badge, with "held" beside it while held), Retry or its withheld line (and, under Retry, the
// second choice of a task that a limit stopped: go on from its unfinished files, runtime/go_on.py), the held block,
// and the section "Runs" with one bordered block per run, newest first. It sends nothing: Retry, the second choice, Copy, Back and Close call their handlers.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { syncChildren, holdFocus } from "./children.js";
import { spinner } from "./spinner.js";
import { panel, createHead, title, stateBadge, section, commandBox, errorNote, withheldLine } from "./task-detail-parts.js";
import { WORDS, costWord, retryOffered, retryName, goOnName, copyName, runName, taskRegionName } from "./task-detail-model.js";

/**
 * One run as its bordered block: "Run #<n>", the skill and version, the state word and the start time; then Failure (the word with the circle-x mark, in
 * the error ink) or Ending, Duration and Cost; then, for a failed run, the runtime's sentence and the command the read gives, with Copy.
 * @param {import("./task-detail-model.js").Run} run
 * @param {(command: string) => void} onCopy
 */
export function runBlock(run, onCopy) {
  const failed = Boolean(run.failure);
  const first = failed
    ? [h("dt", { text: WORDS.failure }), h("dd", {}, h("span", { class: "wb-blk-tk-fail" }, icon("circle-x", 14), String(run.failure)))]
    : [h("dt", { text: WORDS.ending }), h("dd", { text: run.ending || "-" })];
  return h("section", { class: "wb-blk-tk-run", "aria-label": runName(run) },
    h("div", { class: "wb-blk-tk-run-head" },
      h("span", { class: "wb-blk-tk-run-name", text: `Run #${run.number}` }),
      h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-tk-run-skill", text: run.skill }),
      stateBadge(run.state),
      h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-tk-run-time", text: run.time })),
    h("dl", { class: "wb-blk-tk-kv" }, ...first,
      h("dt", { text: WORDS.duration }), h("dd", { text: run.duration || "-" }),
      h("dt", { text: WORDS.cost }), h("dd", { text: costWord(run.cost) })),
    run.sentence ? h("p", { class: "wb-blk-tk-sentence", text: run.sentence }) : null,
    run.command ? commandBox({ command: run.command, copyLabel: WORDS.copyCommand, onCopy }) : null);
}

/**
 * The held block: the runtime's reason, then each command that gets past it, with Copy ("Copy: <label>").
 * @param {import("./task-detail-model.js").Held} held
 * @param {(command: string) => void} onCopy
 */
export function heldBlock(held, onCopy) {
  return section(WORDS.held, null, h("p", { class: "wb-blk-tk-held", text: held.reason }),
    ...held.commands.map((c) => commandBox({ command: c.command, copyLabel: copyName(c.label), onCopy, label: c.label })));
}

/**
 * The runs, newest first, with their count.
 * @param {import("./task-detail-model.js").Run[]} runs
 * @param {(command: string) => void} onCopy
 */
export function runsBlock(runs, onCopy) {
  const newest = [...runs].sort((a, b) => b.number - a.number);
  return section(WORDS.runs, newest.length, h("div", { class: "wb-blk-tk-runs" }, ...newest.map((run) => runBlock(run, onCopy))));
}

/**
 * The head of a task alone (the gallery draws it by itself): the title whole, Close, "Back to <opener>" when given, the state badge and "held".
 * @param {{ task: import("./task-detail-model.js").Task, back?: string | null, onBack?: () => void, onClose?: () => void }} options
 */
export function taskHead({ task, back = null, onBack = () => {}, onClose = () => {} }) {
  const head = createHead(onClose, onBack);
  head.set({ heading: task.title ? title(task.title) : title("Task ", task.id), opener: back, state: stateLine(task) });
  return head.el;
}

/** The badge and "held"; under them, the sentence that says why a task had nothing to do, or what the two choices of a stopped task are. @param {import("./task-detail-model.js").Task} task */
function stateLine(task) {
  const line = h("div", { class: "wb-blk-tk-state" }, stateBadge(task.state || ""), task.held ? h("span", { class: "pui-badge pui-soft pui-muted", text: WORDS.heldBadge }) : null);
  if (!task.note) return line;
  return h("div", { class: "wb-blk-tk-stack" }, line, h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-tk-chosen", text: task.note }));
}

/**
 * The retry button of a task: "Retry", or "Retrying..." with the 12 px spinner while it is sent, disabled until the answer.
 * @param {string} id @param {"idle" | "sending" | "refused"} status @param {HTMLButtonElement} [button]
 */
export function retryButton(id, status, button, scope = "") {
  const b = button || /** @type {HTMLButtonElement} */ (h("button", { class: "pui-btn pui-outline pui-surface wb-blk-tk-retry", type: "button" }));
  b.setAttribute("aria-label", retryName(id));
  b.setAttribute("data-key", `retry ${scope}/${id}`);   // the same node serves every task: its key says whose it is now
  if (status === "sending") {
    b.replaceChildren(spinner(12), WORDS.retrying);
    b.setAttribute("aria-busy", "true");
    b.setAttribute("disabled", "");
    b.disabled = true;
  } else {
    b.replaceChildren(WORDS.retry);
    b.removeAttribute("aria-busy");
    b.removeAttribute("disabled");
    b.disabled = false;
  }
  return b;
}

/**
 * The second choice of a stopped task, under Retry, which stays the first: the same outline button, off while either of the two is sent.
 * @param {string} id @param {boolean} off @param {HTMLButtonElement} [button]
 */
export function goOnButton(id, off, button, scope = "") {
  const b = button || /** @type {HTMLButtonElement} */ (h("button", { class: "pui-btn pui-outline pui-surface wb-blk-tk-retry wb-blk-tk-go-on", type: "button" }, WORDS.goOn));
  b.setAttribute("aria-label", goOnName(id));
  b.setAttribute("data-key", `go-on ${scope}/${id}`);
  if (off) b.setAttribute("disabled", ""); else b.removeAttribute("disabled");
  b.disabled = off;
  return b;
}

/**
 * @param {{ onClose: () => void, onBack?: () => void, onRetry: (id: string) => void, onGoOn?: (id: string) => void, onCopy: (command: string) => void, onGrip?: () => void, size?: string | null }} handlers
 * `size`: null for the 380 px drawer of a computer; "half" for the phone's bottom sheet at half, with its grip on top.
 */
export function createTaskDetail({ onClose, onBack = () => {}, onRetry, onGoOn = () => {}, onCopy, onGrip, size = null }) {
  let hasBack = false;
  let sending = false;
  /** @type {import("./task-detail-model.js").Task} */
  let current = { id: "" };
  const { el, grip } = panel({ size, onGrip, onEscape: () => (hasBack ? onBack() : onClose()) });

  // made once: a re-render never takes the focused Close, Back or Retry out of the page
  const head = createHead(onClose, onBack);
  const body = h("div", { class: "pui-card-content wb-blk-tk-body" });
  const actions = h("div", { class: "wb-blk-tk-actions" });
  const retry = retryButton("", "idle");
  const goOn = goOnButton("", false);
  /** The refusal under Retry, kept while its words stay the same: a new alert node would be announced again on every set. */
  let refusal = { text: "", note: /** @type {HTMLElement | null} */ (null) };
  retry.addEventListener("click", () => { if (!sending) onRetry(current.id); });
  goOn.addEventListener("click", () => { if (!sending) onGoOn(current.id); });
  el.append(head.el, body);

  /**
   * @param {{ task: import("./task-detail-model.js").Task, back?: string | null, scope?: string,
   *   retry?: { permitted: boolean, status?: "idle" | "sending" | "refused", refusal?: string } }} model
   * `back`: the opener's name when the detail was opened from another drawer content ("Ada", "Engineering"), else null.
   * `retry.permitted`: the page's permissions allow `retry`; without it the withheld line stands where Retry would be.
   */
  function set({ task, back: opener = null, retry: offer = { permitted: true }, scope = "" }) {
    const giveBack = holdFocus(body);   // read before Retry is given the key of the task drawn
    current = task;
    hasBack = Boolean(opener);
    el.setAttribute("aria-label", taskRegionName(task, size));
    // the title names the task when the read gave one; the state is drawn for every task read, with a title or without
    const heading = task.title ? title(task.title) : title("Task ", task.id);
    head.set({ heading, opener, state: stateLine(task) });

    /** @type {HTMLElement[]} */
    const wanted = [];
    if (retryOffered(task.state)) {
      const status = offer.status || "idle";
      sending = status === "sending";
      if (offer.permitted) {
        retryButton(task.id, status, retry, scope);
        goOnButton(task.id, sending, goOn, scope);
        const choices = task.goOn ? [retry, goOn] : [retry];
        if (status === "refused" && offer.refusal) {
          if (offer.refusal !== refusal.text || !refusal.note) refusal = { text: offer.refusal, note: errorNote(offer.refusal) };
        } else refusal = { text: "", note: null };
        syncChildren(actions, refusal.note ? [...choices, refusal.note] : choices);
      } else {
        syncChildren(actions, [withheldLine(WORDS.retryWithheld)]);
      }
      wanted.push(actions);
    }
    if (task.held) wanted.push(heldBlock(task.held, onCopy));
    wanted.push(runsBlock(task.runs || [], onCopy));
    syncChildren(body, wanted);
    giveBack();
  }
  return { el, set, grip };
}
