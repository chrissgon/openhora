// @ts-check
// The agent drawer's pure part (UB-08): the tabs, the state words, the step and state icons, the tones of the task states and the accessible names.
// No DOM, no client: every function maps data to words.

/** The four tabs, in order (agents REQ-94). */
export const TABS = Object.freeze(["Now", "Chat", "Profile", "Settings"]);

/** The state word of each agent state, as the head, the avatar's name and the timeline say it. */
export const STATE_WORDS = Object.freeze({
  working: "working", waiting: "waiting for you", held: "held", idle: "idle", off: "off", failed: "failed", loading: "state loading",
});

/** The icon of a step kind in a running task row and a timeline marker (design system, Timeline). */
export const STEP_ICONS = Object.freeze({ writing: "pencil", reading: "file-text", "running a check": "circle-check", "waiting for a reply": "clock" });

/** The icon of a timeline entry with no step, by its state (design system, Timeline); a state not listed draws the idle circle. */
export const STATE_ICONS = Object.freeze({ idle: "circle", held: "circle-alert", failed: "circle-x" });

/** The soft badge colour of each task state (the board's Tasks: nine states, requested left out). */
export const TASK_TONES = Object.freeze({
  running: "success", waiting: "warn", ready: "muted", planned: "muted", blocked: "error", done: "muted", failed: "error", cancelled: "muted",
});

/** The badge colour of a model's band. */
export const BAND_TONES = Object.freeze({ reliable: "success", watch: "muted", "needs a test": "muted" });

/**
 * @typedef {"working" | "waiting" | "held" | "idle" | "off" | "failed"} AgentState
 */

/** @param {string | undefined} state */
export function stateWord(state) {
  return (state && /** @type {Record<string, string>} */ (STATE_WORDS)[state]) || "";
}

/** The state word that starts the Now line: "Working", "Waiting for you", "Off". @param {string} state */
export function lineWord(state) {
  const word = stateWord(state);
  return word ? word.charAt(0).toUpperCase() + word.slice(1) : "";
}

/** An avatar's accessible name: "Ada, working"; the name alone when the state is not known. @param {string} name @param {string | undefined} state */
export function avatarName(name, state) {
  const word = stateWord(state);
  return word ? `${name}, ${word}` : name;
}

/**
 * The drawer's accessible name: "Ada, agent drawer, Now"; "Ada, paused, Now" while the mode is stopped; "Ada, loading" before the first read;
 * "Agent drawer" for an agent that is not in the configuration (the board's name for it).
 * @param {{ name: string, tab: string, loading?: boolean, paused?: boolean, outside?: boolean }} model
 */
export function drawerName({ name, tab, loading, paused, outside }) {
  if (loading) return `${name}, loading`;
  if (outside) return "Agent drawer";
  return paused ? `${name}, paused, ${tab}` : `${name}, agent drawer, ${tab}`;
}

/** The tab after `tab` for a key: ArrowRight and ArrowLeft wrap, Home and End reach the ends; any other key is null. @param {string} tab @param {string} key */
export function tabForKey(tab, key) {
  const at = Math.max(0, TABS.indexOf(tab));
  if (key === "ArrowRight") return TABS[(at + 1) % TABS.length];
  if (key === "ArrowLeft") return TABS[(at + TABS.length - 1) % TABS.length];
  if (key === "Home") return TABS[0];
  if (key === "End") return TABS[TABS.length - 1];
  return null;
}

/** "2 of 3 slots in use". @param {number} used @param {number} total */
export function slotsWords(used, total) {
  return `${used} of ${total} slots in use`;
}

/** A task row's name: "ready, Add the questions to the pricing page". @param {{ state: string, title: string }} task */
export function taskRowName(task) {
  return `${task.state}, ${task.title}`;
}

/** "Acting as supervised (set to autonomous)". @param {{ mode: string, configured: string }} acting */
export function actingWords(acting) {
  return `Acting as ${acting.mode} (set to ${acting.configured})`;
}

/**
 * A meter row's name: "Spend today, $0.84 of $2.00, 42%", and with `split` the parts after a colon: "Runs today, 3 of 20, 15%: 2 subscription, 1 metered".
 * @param {{ label: string, used: string, cap: string, pct: string, split?: boolean, parts: { text: string }[] }} meter
 */
export function meterName(meter) {
  const head = `${meter.label}, ${meter.used} of ${meter.cap}, ${meter.pct}`;
  return meter.split ? `${head}: ${meter.parts.map((p) => p.text).join(", ")}` : head;
}

/** "Tasks: 3 slots, 1 queued, 1 held". @param {{ n: number, word: string }[]} cards */
export function cardsName(cards) {
  return `Tasks: ${cards.map((c) => `${c.n} ${c.word}`).join(", ")}`;
}

/** "118 / 2,000": the profile text's count against its cap. @param {string} text */
export function profileCount(text) {
  return `${text.length.toLocaleString("en-US")} / 2,000`;
}

/** "policies/telegram-posts.json · expires 30 Nov · 2 actions today". @param {{ bounds: string, expires: string, actions: number }} approval */
export function approvalLine(approval) {
  return `${approval.bounds} · expires ${approval.expires} · ${approval.actions} actions today`;
}

/** The warning of a model choice that needs a consent (agents REQ-31). @param {string} model */
export function consentWarning(model) {
  return `Runs of this agent on ${model}, of a skill not proven on it, are released without a review by you. Each is recorded as autonomy by consent, never as proven.`;
}

/** The agent-chains sentence of Autonomous work. @param {string} holders @param {string} project */
export function chainsSentence(holders, project) {
  return `${holders} hold agent-chains in ${project}. Plans are released only in chains whose starter holds it, and external effects still need the approval of their exact content.`;
}
