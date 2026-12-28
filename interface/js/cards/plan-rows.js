// What the plan card shows, worked out from the decision's `payload` (pure functions: no document, no network). The table
// comes from `payload.tasks`, the limits line from `payload.limits` and `payload.estimate`, the hash is `payload.plan_sha256`
// whole; nothing is copied from the text `body`. A value the operation did not store is "-", never a guess.

const DASH = "-";

/** A plan's payload as an object, or an empty one. */
export function payloadOf(item) {
  return item && item.payload && typeof item.payload === "object" ? item.payload : {};
}

/** The positions (from 1) of the keys a task waits for, joined by ", ", or "-". */
export function afterOf(task, keys) {
  const waits = Array.isArray(task.depends_on) ? task.depends_on : [];
  const positions = waits.map((key) => keys.get(key)).filter((n) => n !== undefined);
  return positions.length ? positions.join(", ") : DASH;
}

/** "no", "yes" or "yes (mandatory)". */
export function milestoneWord(task) {
  if (task.mandatory_milestone) return "yes (mandatory)";
  return task.milestone ? "yes" : "no";
}

/** The source ids a task receives (the plan carries them, so its hash covers them): a list of text, [] when the task has none. */
export function sourcesOf(task) {
  return Array.isArray(task.sources) ? task.sources.filter((id) => typeof id === "string" && id) : [];
}

/** The rows of the tasks table: #, Task, Skill, Agent, After, Milestone, Web (and, for a task that receives sources, `sources`: their ids). */
export function taskRows(item) {
  const tasks = Array.isArray(payloadOf(item).tasks) ? payloadOf(item).tasks : [];
  const keys = new Map(tasks.map((t, i) => [t.key, i + 1]));
  return tasks.map((t, i) => {
    const sources = sourcesOf(t);
    return {
      n: String(i + 1),
      task: typeof t.title === "string" && t.title ? t.title : String(t.key || DASH),
      skill: typeof t.skill === "string" && t.skill ? t.skill : DASH,
      agent: typeof t.agent === "string" && t.agent ? t.agent : DASH,
      after: afterOf(t, keys),
      milestone: milestoneWord(t),
      web: t.web ? "yes" : "no",
      ...(sources.length ? { sources } : {}),
    };
  });
}

/** Whether a row is a task that uses the web and receives sources: the plan card highlights it (decision D16, manual use). */
export function webWithSources(row) {
  return row.web === "yes" && Array.isArray(row.sources) && row.sources.length > 0;
}

export const WEB_SOURCES_NOTE = "This task uses the open web and receives sources: what it reads of them is visible to a run with the open network. Approving the plan is your choice about that.";

export const COLUMNS = Object.freeze(["#", "Task", "Skill", "Agent", "After", "Milestone", "Web"]);

/** "Build the page: at most $5 and 3600 s a run." for each group of `payload.most`, the limits of the tasks' runs; [] for a plan that holds none. */
function mostLines(payload) {
  const titles = new Map((Array.isArray(payload.tasks) ? payload.tasks : []).map((t) => [t.key, t.title || t.key]));
  return (Array.isArray(payload.most) ? payload.most : []).filter((held) => held && Array.isArray(held.tasks)).map((held) => {
    const parts = [Number.isFinite(held.usd) && held.usd > 0 ? `$${held.usd}` : "", Number.isFinite(held.seconds) ? `${held.seconds} s` : ""].filter(Boolean);
    return parts.length ? `${held.tasks.map((key) => titles.get(key) || key).join(", ")}: at most ${parts.join(" and ")} a run.` : "";
  }).filter(Boolean);
}

/** "Up to 3 tasks at a time; each run at most 1800 s, retried at most 2 times. At least 4 runs." (each part only when stored), after the limits of each task when the plan holds them. */
export function limitsLine(item) {
  const payload = payloadOf(item);
  const limits = payload.limits && typeof payload.limits === "object" ? payload.limits : {};
  const parts = mostLines(payload);
  const run = [];
  if (!parts.length && Number.isFinite(limits.timeout_seconds)) run.push(`each run at most ${limits.timeout_seconds} s`);
  if (Number.isFinite(limits.retries)) run.push(`${parts.length ? "each run " : ""}retried at most ${limits.retries} time${limits.retries === 1 ? "" : "s"}`);
  const first = [Number.isInteger(limits.max_running) && limits.max_running > 0 ? `Up to ${limits.max_running} task${limits.max_running === 1 ? "" : "s"} at a time` : "", run.join(", ")].filter(Boolean).join("; ");
  if (first) parts.push(`${first}.`);
  const estimate = payload.estimate && typeof payload.estimate === "object" ? payload.estimate : {};
  if (Number.isFinite(estimate.runs_at_least)) parts.push(`At least ${estimate.runs_at_least} run${estimate.runs_at_least === 1 ? "" : "s"}.`);
  return parts.join(" ");
}

/**
 * The language line of a plan, before the person approves: "Language: pt-BR" (the project's setting, which the plan's `project_language` states) when no task
 * asks for one, "Language: en (requested)" when every task that runs a skill asks for the same, else the groups ("Language: pt-BR for tasks 1, 3; en (requested)
 * for task 2"). The tasks' `language` is part of what the hash covers. "" for a plan that predates the field (no `project_language`). The rule is the operation's
 * (runtime/language.py plan_line); this only words what the payload holds.
 */
export function languageLine(item) {
  const payload = payloadOf(item);
  if (typeof payload.project_language !== "string" || !payload.project_language) return "";
  const tasks = Array.isArray(payload.tasks) ? payload.tasks : [];
  const groups = new Map();
  tasks.forEach((t, i) => {
    if (!t || t.step) return;
    const tag = typeof t.language === "string" && t.language ? t.language : "";
    groups.set(tag, [...(groups.get(tag) || []), i + 1]);
  });
  if (groups.size <= 1) {
    const tag = groups.size ? [...groups.keys()][0] : "";
    return tag ? `Language: ${tag} (requested)` : `Language: ${payload.project_language}`;
  }
  const parts = [...groups].map(([tag, at]) => `${tag ? `${tag} (requested)` : payload.project_language} for ${at.length === 1 ? "task" : "tasks"} ${at.join(", ")}`);
  return `Language: ${parts.join("; ")}`;
}

/** The hash shown and sent: `payload.plan_sha256`, or "" when the decision carries none (the card then offers no approval). */
export function planHash(item) {
  const hash = payloadOf(item).plan_sha256;
  return typeof hash === "string" && /^[0-9a-f]{64}$/.test(hash) ? hash : "";
}

/** The plan's text for the disclosure: the stored `body`, whole. */
export function planText(item) {
  return item && typeof item.body === "string" ? item.body : "";
}

export const BUSY_TEXT = "Another step is already running for this project. Nothing was started; try again when it ends.";

/** The sentence a failed call shows above the control that sent it: the service's own message, with the two words the cards give their own text. */
export function failureText(error) {
  if (error && error.status === 409 && error.word === "busy") return BUSY_TEXT;
  if (error && error.status === 404) return "That item is not there any more.";
  return error && typeof error.message === "string" && error.message ? error.message : "The request failed.";
}

/** One task as the stacked block of a phone: line 1 "1  Build the page", line 2 the skill (and the agent), line 3 "After 1 · Milestone yes · Web no". */
export function stackedRow(row) {
  return {
    head: `${row.n}  ${row.task}`,
    skill: row.skill,
    agent: row.agent === DASH ? "" : row.agent,
    tail: `After ${row.after} · Milestone ${row.milestone} · Web ${row.web}${Array.isArray(row.sources) && row.sources.length ? ` · Sources ${row.sources.join(", ")}` : ""}`,
  };
}
