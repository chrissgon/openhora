// @ts-check
// The Now tab of the agent drawer (UB-08): Needs you, Now (the state line, the slots, the acting mode, Running now, the held reason), Tasks and Timeline.
// Each section is a function of its data and its handlers, so a screen draws the tab and the gallery draws a section alone.

import { rowKeys } from "./children.js";
import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { avatar, nameLink, section, badge, drawerRow, rowList, commandBlock, labelledCommand } from "./agent-parts.js";
import { STEP_ICONS, STATE_ICONS, TASK_TONES, stateWord, lineWord, slotsWords, taskRowName, actingWords } from "./agent-model.js";

/** @typedef {import("./agent-parts.js").LookOf} LookOf */
/** @typedef {import("./agent-parts.js").HrefOf} HrefOf */
/** @typedef {{ id: number, kind: string, title: string, age?: string, label?: string }} Decision `label`: the row's accessible name when it is more than the title */
/** @typedef {{ id: number, title: string, age: string, mark: string, step?: { kind: string, target: string } }} Running */
/** @typedef {{ id: number, state: string, title: string, age: string, held?: boolean }} Task */
/** @typedef {{ id?: string, agent: string, state: string, room: string, time: string, task?: { id: number, title: string }, step?: { kind: string, target: string }, with?: { agent: string, state: string } }} Entry */
/** @typedef {{ state: string, since: string, slots?: { used: number, total: number }, acting?: { mode: string, configured: string }, running?: Running[], held?: { reason: string, label?: string, command?: string } }} NowData */
/** @typedef {{ onOpenDecision: (id: number) => void, onOpenTask: (id: number) => void, onShowMore: () => void, onCopy: (text: string) => boolean | Promise<boolean>, href: HrefOf, lookOf?: LookOf }} NowHandlers */

/** A Needs you row: the kind, the title, the age (design system, Drawer row). @param {Decision} item @param {(id: number) => void} onOpen */
export function decisionRow(item, onOpen) {
  return drawerRow({ label: item.label || item.title, badge: badge("warn", item.kind), title: item.title, age: item.age, key: `decision ${item.id}`, onOpen: () => onOpen(item.id) });
}

/** Needs you: the title with its count right after it, a muted 0 and no row when nothing waits. @param {Decision[]} items @param {(id: number) => void} onOpen */
export function needsSection(items, onOpen) {
  return section("Needs you", items.length ? [rowList(items.map((item) => decisionRow(item, onOpen)))] : [], { count: items.length });
}

/** The state line: the square, the state word in its colour, then for how long. @param {string} state @param {string} since */
export function stateLine(state, since) {
  return h("p", { class: "wb-blk-agd-line" }, h("span", { class: `wb-blk-agd-status is-${state}`, "aria-hidden": "true" }),
    h("span", { class: "wb-blk-agd-line-text" }, h("strong", { class: `wb-blk-agd-sw is-${state}`, text: lineWord(state) }), since ? ` for ${since}` : null));
}

/** The step a task does now: its icon in the doing colour, the kind, the target cut with an ellipsis. @param {{ kind: string, target: string }} step */
function stepLine(step) {
  const mark = icon(/** @type {Record<string, string>} */ (STEP_ICONS)[step.kind] || "activity", 16);
  mark.classList.add("wb-blk-agd-doing");
  return h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-step", title: `${step.kind} ${step.target}` }, mark,
    h("span", { class: "wb-blk-agd-step-kind", text: step.kind }), h("span", { class: "wb-blk-t-code wb-blk-agd-step-target", text: step.target }));
}

/** A running task row (design system, Running task row). @param {Running} run @param {HrefOf} href */
export function runRow(run, href) {
  return h("div", { class: "wb-blk-agd-run", role: "group", "aria-label": `running task, ${run.title}` },
    h("a", { class: "wb-blk-agd-run-title", href: href("task", String(run.id)), "data-key": `run ${run.id}`, title: run.title, text: run.title }),
    h("div", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-run-meta" }, h("span", { class: "wb-blk-agd-run-when", text: `#${run.id} · ${run.age}` }), badge("muted", run.mark)),
    run.step ? stepLine(run.step) : null);
}

/** The list of running task rows, oldest first as given. @param {Running[]} runs @param {HrefOf} href */
export function runList(runs, href) {
  return h("ul", { class: "pui-list wb-blk-agd-runs" }, ...runs.map((run) => h("li", { class: "pui-list-item wb-blk-agd-li" }, runRow(run, href))));
}

/** Now: the state line, then (when given) the slots, the acting mode, Running now and the held reason with its command. @param {NowData} now @param {NowHandlers} handlers */
export function nowSection(now, handlers) {
  /** @type {HTMLElement[]} */
  const parts = [stateLine(now.state, now.since)];
  if (now.slots && now.slots.total > 1) {
    const { used, total } = now.slots;
    const squares = Array.from({ length: total }, (_, i) => h("span", { class: i < used ? "wb-blk-agd-slot is-used" : "wb-blk-agd-slot" }));
    parts.push(h("div", { class: "wb-blk-agd-slots" },
      h("div", { class: "wb-blk-agd-slots-line" }, h("span", { class: "wb-blk-agd-squares", role: "img", "aria-label": slotsWords(used, total) }, ...squares),
        h("span", { class: "wb-blk-t-small", text: slotsWords(used, total) })),
      h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-p", text: "One slot runs one task. The agent runs as many tasks at once as it has slots." })));
  }
  if (now.acting) parts.push(h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-acting" }, icon("info", 12), h("span", { text: actingWords(now.acting) })));
  if (now.running && now.running.length) {
    parts.push(h("div", { class: "wb-blk-agd-sub-h" }, h("span", { class: "wb-blk-t-name", text: "Running now" }), h("span", { class: "pui-badge pui-soft pui-muted pui-rounded-full", text: String(now.running.length) })));
    parts.push(runList(now.running, handlers.href));
  }
  if (now.held) {
    parts.push(h("p", { class: "wb-blk-agd-held", text: now.held.reason }));
    if (now.held.command) parts.push(labelledCommand(now.held.label || "", commandBlock(now.held.command, handlers.onCopy)));
  }
  return section("Now", parts);
}

/** A task row: the state badge in its tone, the title, the held mark of a ready task the status read lists as held, the age. @param {Task} task @param {(id: number) => void} onOpen */
export function taskRow(task, onOpen) {
  const tone = /** @type {Record<string, string>} */ (TASK_TONES)[task.state] || "muted";
  return drawerRow({ label: taskRowName(task), badge: badge(tone, task.state, "wb-blk-agd-state-badge"), title: task.title, age: task.age, held: task.held, key: `task ${task.id}`, onOpen: () => onOpen(task.id) });
}

/** Tasks. @param {Task[]} tasks @param {(id: number) => void} onOpen */
export function tasksSection(tasks, onOpen) {
  return section("Tasks", [tasks.length ? rowList(tasks.map((task) => taskRow(task, onOpen))) : h("p", { class: "wb-blk-t-small wb-blk-t-muted", text: "No task yet." })]);
}

/** One timeline entry (design system, Timeline, the entry look). @param {Entry} entry @param {{ href: HrefOf, lookOf?: LookOf }} handlers */
export function timelineEntry(entry, { href, lookOf }) {
  const look = (/** @type {string} */ agent) => (lookOf ? lookOf(agent) : undefined);
  const failed = entry.state === "failed";
  // a failed entry draws circle-x whatever its step was (the board's failed entry ran a check); any other entry draws its step's icon, else its state's
  const marker = failed ? STATE_ICONS.failed
    : entry.step ? /** @type {Record<string, string>} */ (STEP_ICONS)[entry.step.kind] || "activity" : /** @type {Record<string, string>} */ (STATE_ICONS)[entry.state] || "circle";
  const line = h("div", { class: "wb-blk-agd-tl-line" },
    h("span", { class: "wb-blk-agd-tl-who" }, avatar({ name: entry.agent, state: entry.state, look: look(entry.agent) }), nameLink(entry.agent, href("agent", entry.agent), { key: "who" })),
    h("span", { class: `wb-blk-t-small wb-blk-agd-tl-state is-${entry.state}` }, h("span", { class: "wb-blk-agd-tl-word", text: stateWord(entry.state) })),
    h("span", { class: "pui-chip pui-soft pui-muted wb-blk-agd-chip", text: entry.room }),
    h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-age", text: entry.time }));
  const task = entry.task ? `#${entry.task.id} · ${entry.task.title}` : "";
  const withAgent = entry.with;
  const step = entry.step ? [entry.step.kind, entry.step.target].filter(Boolean).join(" ") : "";
  const sub = entry.step ? h("div", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-agd-tl-sub", title: [step, withAgent ? withAgent.agent : ""].filter(Boolean).join(" ") },
    h("span", { class: "wb-blk-agd-tl-step", text: step }),
    withAgent ? h("span", { class: "wb-blk-agd-tl-with" }, avatar({ name: withAgent.agent, state: withAgent.state, look: look(withAgent.agent) }), nameLink(withAgent.agent, href("agent", withAgent.agent), { key: "with" })) : null) : null;
  const row = h("li", { class: "pui-checkpoint" }, h("span", { class: failed ? "pui-checkpoint-icon pui-error pui-soft" : "pui-checkpoint-icon" }, icon(marker, 12)),
    h("div", { class: "wb-blk-agd-tl-text" }, line,
      entry.task ? h("a", { class: "pui-btn pui-link pui-theme wb-blk-agd-linkbtn wb-blk-agd-tl-task", href: href("task", String(entry.task.id)), "data-key": "task", title: task }, h("span", { text: task })) : null, sub));
  rowKeys(row, `entry ${entry.id ?? entry.time} ${entry.agent} ${entry.task ? entry.task.id : ""}`);
  return row;
}

/** A list of timeline entries. @param {Entry[]} entries @param {{ href: HrefOf, lookOf?: LookOf }} handlers */
export function timelineList(entries, handlers) {
  return h("ol", { class: "pui-timeline wb-blk-agd-tl" }, ...entries.map((entry) => timelineEntry(entry, handlers)));
}

/** Timeline: the days newest first under their headings, then Show more. @param {{ days: { label: string, entries: Entry[] }[], more?: boolean }} timeline @param {NowHandlers} handlers */
export function timelineSection(timeline, handlers) {
  /** @type {HTMLElement[]} */
  const parts = [];
  for (const day of timeline.days) {
    parts.push(h("div", { class: "wb-blk-group-label", role: "heading", "aria-level": "4", text: day.label }), timelineList(day.entries, handlers));
  }
  if (timeline.more) {
    const more = h("button", { class: "pui-btn pui-link pui-theme wb-blk-agd-linkrow", type: "button", text: "Show more", "data-key": "more" });
    more.addEventListener("click", () => handlers.onShowMore());
    parts.push(more);
  }
  return section("Timeline", parts);
}

/** The Now tab's four sections. @param {{ needs: Decision[], now: NowData, tasks: Task[], timeline: { days: { label: string, entries: Entry[] }[], more?: boolean } }} data @param {NowHandlers} handlers */
export function nowTab(data, handlers) {
  return [needsSection(data.needs, handlers.onOpenDecision), nowSection(data.now, handlers), tasksSection(data.tasks, handlers.onOpenTask), timelineSection(data.timeline, handlers)];
}
