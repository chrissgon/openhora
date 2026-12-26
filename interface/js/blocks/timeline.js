// @ts-check
// The generic vertical timeline (UB-10): the library's timeline, each checkpoint drawing its own line to the next and the last none. Two looks, reused:
// the steps look (the follow bar's steps menu: the marker carries the step's state, the step is the one control) and the entry look (the agent drawer: a
// neutral marker with the icon of its step kind or of its state; the head line holds the avatar with its mark, the name as a link, the state word in its
// colour, the room chip and the time). A failed step is never hidden: the circle-x marker in the error soft style and "failed" in its name. It draws only.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { spinner, loadingLine } from "./spinner.js";
import { avatar, nameLink, STATE_WORDS } from "./cells.js";
import { cutValue } from "./tip.js";
import { emptyBlock } from "./table.js";

/** @typedef {import("./cells.js").AgentState} AgentState */
/** @typedef {import("./cells.js").Look} Look */
/** @typedef {{ name: string, state: AgentState, href: string, look?: Look }} Agent */
/** @typedef {"done" | "running" | "waiting" | "not-started" | "failed"} StepState */
/** @typedef {"writing" | "reading" | "checking" | "waiting-reply"} StepKind */

/** The steps look: each state's word, icon and the library's style of its marker. */
export const STEP_LOOKS = Object.freeze({
  done: Object.freeze({ word: "done", icon: "check", cls: "pui-success pui-soft" }),
  running: Object.freeze({ word: "running", icon: "activity", cls: "pui-theme pui-outline" }),
  waiting: Object.freeze({ word: "waiting for you", icon: "circle-alert", cls: "pui-warn pui-soft" }),
  "not-started": Object.freeze({ word: "not started", icon: "clock", cls: "pui-muted pui-outline" }),
  failed: Object.freeze({ word: "failed", icon: "circle-x", cls: "pui-error pui-soft" }),
});

/** The entry look: the icon of a step kind (the docs' four) and the words a kind is shown with. */
export const KIND_ICONS = Object.freeze({ writing: "pencil", reading: "file-text", checking: "circle-check", "waiting-reply": "clock" });
export const KIND_WORDS = Object.freeze({ writing: "writing", reading: "reading", checking: "running a check", "waiting-reply": "waiting for a reply" });
/** The icon of a state, for an entry with no step kind; the docs name idle, held, off and failed; working, waiting, queued and loading are assumed. */
export const STATE_ICONS = Object.freeze({ idle: "circle", held: "circle-alert", off: "power", failed: "circle-x", working: "activity", waiting: "circle-alert", queued: "clock", loading: "circle" });

/** A marker of the steps look. @param {StepState} state */
export function stepMarker(state) {
  const look = STEP_LOOKS[state];
  return h("span", { class: `pui-checkpoint-icon ${look.cls}`, "aria-hidden": "true" }, icon(look.icon, 12));
}

/**
 * A marker of the entry look: neutral, with the icon of the step kind, else of the state; a failure takes the error soft style and the circle-x.
 * @param {{ state: AgentState, kind?: StepKind }} entry
 */
export function entryMarker({ state, kind }) {
  if (state === "failed") return h("span", { class: "pui-checkpoint-icon pui-error pui-soft", "aria-hidden": "true" }, icon("circle-x", 12));
  return h("span", { class: "pui-checkpoint-icon wb-blk-mk-neutral", "aria-hidden": "true" }, icon(kind ? KIND_ICONS[kind] : STATE_ICONS[state], 12));
}

/**
 * The steps look: one checkpoint for each step, the step a link with its title, the agent's avatar and its name, the room, and "waits for you" or
 * "failed" when that is its state; the link's name says the state.
 * @param {{ label: string, steps: { title: string, href: string, state: StepState, agent: Agent, room: string }[] }} model
 */
export function stepsTimeline({ label, steps }) {
  return h("ol", { class: "pui-timeline wb-blk wb-blk-steps", "aria-label": label }, ...steps.map((step) => {
    const look = STEP_LOOKS[step.state];
    const tail = step.state === "waiting" ? " · waits for you" : step.state === "failed" ? " · failed" : "";
    return h("li", { class: "pui-checkpoint wb-blk-step" }, stepMarker(step.state),
      h("a", { class: "wb-blk-step-text", href: step.href, "aria-label": `${step.title}, ${step.agent.name}, ${step.room}, ${look.word}`, title: step.title },
        h("strong", { class: "wb-blk-step-title", text: step.title }),
        h("span", { class: "wb-blk-step-sub" }, avatar(step.agent.name, step.agent.state, { look: step.agent.look, small: true }),
          h("span", { class: "wb-blk-row-title" }, h("span", { class: "wb-blk-name-link", text: step.agent.name }), ` · ${step.room}${tail}`))));
  }));
}

/** The line over the steps: "<done> of <total> steps done". @param {number} done @param {number} total */
export function stepsHead(done, total) {
  return h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-steps-head", text: total ? `${done} of ${total} steps done` : "No steps yet" });
}

/** The steps menu with no step: its head line and the sentence. @param {string} request the request's number, as "12" */
export function noSteps(request) {
  return h("div", { class: "wb-blk" }, stepsHead(0, 0), h("p", { class: "wb-blk-steps-empty wb-blk-t-muted", text: `Request ${request} has no steps yet.` }));
}

/**
 * The head line of an entry: the avatar with the mark of the state the entry records, the name as a link, the state word in its colour (no square before
 * it), the room as a chip, the time at the right.
 * @param {{ agent: Agent, state: AgentState, room?: string, time?: string }} entry
 */
export function headLine({ agent, state, room, time }) {
  return h("div", { class: "wb-blk-tl-line" },
    h("span", { class: "wb-blk-tl-who" }, avatar(agent.name, state, { look: agent.look }), nameLink(agent.name, agent.href)),
    h("span", { class: `wb-blk-t-small wb-blk-tl-state is-${state}` }, h("span", { class: "wb-blk-tl-word", text: STATE_WORDS[state] })),
    room ? h("span", { class: "pui-chip pui-soft pui-muted wb-blk-chip-static wb-blk-tl-room", text: room }) : null,
    time ? h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-age", text: time }) : null);
}

/** The request link of an entry, "#<n> · <title>". @param {{ text: string, href: string }} task */
export function taskLink({ text, href }) {
  return h("a", { class: "pui-btn pui-link pui-theme wb-blk-linkbtn wb-blk-tl-task", href, title: text }, h("span", { text }));
}

/**
 * The body line of an entry: the step and its target, cut and whole in its tooltip, and, for a step that waits on another agent, that agent last.
 * @param {{ step: string, with?: Agent }} line
 */
export function subLine({ step, with: other }) {
  return h("div", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-tl-sub" }, cutValue(step, { size: "fill", place: "below", extra: "wb-blk-tl-step" }),
    other ? h("span", { class: "wb-blk-tl-with" }, avatar(other.name, other.state, { look: other.look, small: true }), nameLink(other.name, other.href)) : null);
}

/**
 * @typedef {{ agent: Agent, state: AgentState, kind?: StepKind, room?: string, time?: string, task?: { text: string, href: string }, step?: string, with?: Agent }} Entry
 */

/** One timeline of the entry look. @param {Entry[]} entries */
export function entryTimeline(entries) {
  return h("ol", { class: "pui-timeline wb-blk-tl" }, ...entries.map((entry) => h("li", { class: "pui-checkpoint" }, entryMarker(entry),
    h("div", { class: "wb-blk-tl-text" }, headLine(entry), entry.task ? taskLink(entry.task) : null,
      entry.step ? subLine({ step: entry.step, with: entry.with }) : null))));
}

/** A day heading over its entries ("Today", "Yesterday"). @param {string} text */
export function dayHeading(text) {
  return h("div", { class: "wb-blk-group-label wb-blk-tl-day", role: "heading", "aria-level": "3", text });
}

/**
 * "Show more" under the last entry; busy, the spinner and "Loading...", disabled.
 * @param {{ busy?: boolean, onMore: () => void }} opts
 */
export function showMore({ busy = false, onMore }) {
  const button = h("button", { type: "button", class: "pui-btn pui-link pui-theme wb-blk-linkbtn-row wb-blk-tl-more", disabled: busy, "aria-busy": busy ? "true" : undefined },
    ...(busy ? [spinner(12), "Loading..."] : ["Show more"]));
  button.addEventListener("click", () => { if (!busy) onMore(); });
  return button;
}

/**
 * An agent's timeline: the day headings with their entries, then "Show more" when there is more; loading and empty are its states.
 * @param {{ state: "ready" | "loading", days?: { heading: string, entries: Entry[] }[], more?: { busy?: boolean, onMore: () => void } | null }} model
 */
export function agentTimeline({ state, days = [], more = null }) {
  if (state === "loading") return h("div", { class: "wb-blk wb-blk-tl-list", "aria-busy": "true" }, loadingLine("Loading the timeline..."));
  const filled = days.filter((d) => d.entries.length);
  if (!filled.length) return h("div", { class: "wb-blk wb-blk-tl-list" }, emptyBlock("Nothing happened today or yesterday."));
  return h("div", { class: "wb-blk wb-blk-tl-list" }, ...filled.flatMap((d) => [dayHeading(d.heading), entryTimeline(d.entries)]), more ? showMore(more) : null);
}
