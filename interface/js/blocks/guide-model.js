// @ts-check
// The setup guide's pure part (UB-13): the four states of a part and their words, the three tabs and the parts each holds, the count of what is not done,
// the tab the guide opens on, and the accessible names. No DOM: the guide (guide.js) draws from what these return.

/** @typedef {"done" | "to-do" | "not-available-yet" | "could-not-be-read"} PartState */

/** A part's picture: the file of each theme, relative to the document, and its size in pixels. @typedef {{ light: string, dark: string, width: number, height: number }} GuidePicture */

/**
 * One command of a part: its label and the runtime's string, or null when the runtime cannot write it safely; then `sentence` is the part's sentence
 * shown alone, with no code block and no Copy.
 * @typedef {{ label?: string, command: string | null, sentence?: string }} Command
 */

/**
 * One part of the setup read. `text` is the interface's explanation; a part with none (a part the interface has no text for) shows its id in the mono face,
 * no picture and no tour button. `agents` is given for the profile part only: each agent's name and whether it has a profile. `tour` false: the part has
 * no tour written, so it shows no tour button (absent: the button follows the text and the state).
 * @typedef {{ id: string, title?: string, required: boolean, state: PartState, text?: string, reason?: string, commands?: Command[], link?: string,
 *   agents?: { name: string, hasProfile: boolean }[] | null, tour?: boolean }} Part
 */

/**
 * The quick conversation block, beside the parts and not a part: no state pill, no switch. `state` picks the badge and the explanation; `cause` is the
 * sentence the screen shows under the explanation when the lane is not measured.
 * @typedef {{ state: "answering" | "off" | "not-measured", cause?: string, route: string, model: string, leaves: string[], retention: string, command: Command }} Lane
 */

/** @typedef {{ key: string, label: string, parts: Part[], notDone: number }} Tab */

/** The state pill: the word and the library colour of each of the runtime's four states. */
export const STATES = Object.freeze({
  "done": Object.freeze({ word: "done", tone: "pui-success" }),
  "to-do": Object.freeze({ word: "to do", tone: "pui-theme" }),
  "not-available-yet": Object.freeze({ word: "not available yet", tone: "pui-muted" }),
  "could-not-be-read": Object.freeze({ word: "could not be read", tone: "pui-error" }),
});

/** The three tabs, in order, and the ids of the parts each holds (a part no tab names stands at the end of the third, before the lane block). */
export const TABS = Object.freeze([
  Object.freeze({ key: "basics", label: "Basics", ids: Object.freeze(["project", "areas", "agents"]) }),
  Object.freeze({ key: "connections", label: "Connections", ids: Object.freeze(["channels", "integrations", "sources", "phone-pairing"]) }),
  Object.freeze({ key: "work", label: "Agents’ work", ids: Object.freeze(["profiles", "delegations", "autonomous-mode", "agent-chains"]) }),
]);

/** The lane block's badge and explanation, by state. */
export const LANE = Object.freeze({
  "answering": Object.freeze({ word: "answering", tone: "pui-success", text: "The quick conversation answers in this project." }),
  "off": Object.freeze({ word: "off", tone: "pui-muted", text: "The quick conversation is off for this project." }),
  "not-measured": Object.freeze({ word: "not measured", tone: "pui-muted", text: "The quick conversation does not answer yet." }),
});

/** @param {Part} part */
export function hasText(part) {
  return typeof part.text === "string" && part.text.length > 0;
}

/** The title a part shows: its interface title, or its id when the interface has no text for it. @param {Part} part */
export function titleOf(part) {
  return hasText(part) && part.title ? part.title : part.id;
}

/** "Project, to do, required": the part's accessible name. @param {Part} part */
export function partName(part) {
  return `${titleOf(part)}, ${STATES[part.state].word}, ${part.required ? "required" : "optional"}`;
}

/** Whether the part shows its tour button: it has an explanation, is available and has a tour. @param {Part} part */
export function hasTour(part) {
  return hasText(part) && part.state !== "not-available-yet" && part.tour !== false;
}

/** "2 of 3 agents have a profile. Without a profile:", or null when every agent has one (or the part lists none). @param {Part} part */
export function profileLine(part) {
  const agents = part.agents || [];
  const have = agents.filter((a) => a.hasProfile).length;
  if (!agents.length || have === agents.length) return null;
  return `${have} of ${agents.length} agents have a profile. Without a profile:`;
}

/**
 * The tabs with their parts, in the read's order within each tab, and the number of each tab's parts that are not done.
 * @param {Part[]} parts
 * @returns {Tab[]}
 */
export function guideTabs(parts) {
  const named = new Set(TABS.flatMap((t) => t.ids));
  return TABS.map((tab, i) => {
    const own = parts.filter((p) => tab.ids.includes(p.id));
    const held = i === TABS.length - 1 ? own.concat(parts.filter((p) => !named.has(p.id))) : own;
    return { key: tab.key, label: tab.label, parts: held, notDone: held.filter((p) => p.state !== "done").length };
  });
}

/**
 * The tab the guide opens on: the tab of `at` (the part a tour started from) when given; else the first tab that holds a part not done; else the first.
 * @param {Tab[]} tabs
 * @param {string | null} [at]
 * @returns {string}
 */
export function openTab(tabs, at) {
  if (at) {
    const holding = tabs.find((t) => t.parts.some((p) => p.id === at));
    if (holding) return holding.key;
  }
  const first = tabs.find((t) => t.notDone > 0);
  return (first || tabs[0]).key;
}

/** "Connections, 2 not done", or the word alone at 0. @param {Tab} tab */
export function tabName(tab) {
  return tab.notDone > 0 ? `${tab.label}, ${tab.notDone} not done` : tab.label;
}

/** The drawer's accessible name in each state; the phone's sheet says it stands at half. @param {"ready" | "loading" | "error" | "start"} state @param {boolean} sheet */
export function guideName(state, sheet) {
  if (state === "start") return "Setup guide";
  if (state === "loading") return "Setup guide, loading";
  if (state === "error") return "Setup guide, the read failed";
  return sheet ? "Setup guide, half" : "Setup guide";
}

/** "Tour, step 2 of 5". @param {number} step @param {number} count */
export function stepName(step, count) {
  return `Tour, step ${step} of ${count}`;
}

/**
 * How to start, on a service that has no setup read: the lead and three steps, each with the places it links to. `reception` false: there is nobody to ask,
 * and no chat is offered; null: what the project has is not known, so the first step is left out.
 * @param {{ reception?: boolean | null, waiting?: number, say?: boolean }} held
 * @returns {{ lead: string, steps: { title: string, text: string, links: [string, string][] }[] }}
 */
export function startOf({ reception = null, waiting = 0, say = true }) {
  /** @type {{ title: string, text: string, links: [string, string][] }[]} */
  const steps = [];
  if (reception === true && say) steps.push({ title: "Say what you need.", text: "Write it to Reception in your own words. It answers, or makes a plan for you to approve.", links: [["chat", "Write to Reception"]] });
  if (reception === false) steps.push({ title: "There is no one to ask yet.", text: "This project has no agents. The person who looks after the platform adds them.", links: [] });
  steps.push({ title: "Decide what waits for you.", text: "Plans and questions wait in the inbox until you answer.", links: [["inbox", waiting > 0 ? `Open the inbox (${waiting})` : "Open the inbox"]] });
  steps.push({ title: "Give the agents something to read.", text: "Add a file to the Archive, or write the project's instructions.", links: [["archive", "Open the Archive"], ["instructions", "Open the instructions"]] });
  return { lead: "openhora is an office: each project is a building and its agents work in it.", steps };
}
