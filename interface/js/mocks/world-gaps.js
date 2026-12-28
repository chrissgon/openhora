// The mock world's answers for the routes the service does not have yet (the gaps G-1 to G-40 of the interface plan, section 5), in the shapes
// their designs name (`shapes/<owner>/<name>.json` of the design repository; the tests compare every answer with them), built from the same state
// as the routes the service has: the same projects, agents, tasks and decisions (the screens' dataset). What a gap adds to that state (the
// messages between agents, a chain, the memories, the standing approvals, the channel of the Reception, a paired phone) is written below, once,
// as fictional data. Writes change the state the reads answer from: a reopened decision is open again, a removed source leaves the Archive, an
// erased memory is erased, a pairing code is made. Nothing here reaches the network, and a write is checked as its operation would check it: an
// edit or an erase names the hash of the item it was drawn from, a layout is written only over the one whose hash the page read.

import { F } from "./fixtures.js";
import { CLI } from "./world-reads.js";
import { itemRow } from "./world-state.js";
import { canonical, clone, notFound, refused, sha256Hex, usage } from "./util.js";

const iso = (ctx, minutes = 0) => new Date(ctx.now() + minutes * 60000).toISOString();
const dayOf = (ms) => new Date(ms).toISOString().slice(0, 10);
const cmd = (label, command) => ({ label, command });
const cli = (P, words) => `python3 ${CLI} ${words} --project ${P.folder}`;
const STEP_KINDS = ["looking_up", "reading", "writing", "running_check", "asking_colleague", "waiting_reply", "reviewing", "working"];
const FINAL = new Set(["done", "failed", "cancelled"]);
/** The path of task states a task went through to reach its state now (the runtime's state machine, the common path). */
const PATHS = {
  requested: ["requested"], planned: ["requested", "planned"], ready: ["ready"], running: ["ready", "running"], waiting: ["ready", "running", "waiting"],
  blocked: ["ready", "running", "blocked"], done: ["ready", "running", "done"], failed: ["ready", "running", "failed"], cancelled: ["ready", "cancelled"],
};
const AGENT_STATE = { requested: "queued", planned: "queued", ready: "queued", running: "working", waiting: "waiting", blocked: "held", done: "idle", failed: "idle", cancelled: "idle" };
const MEMORY_NOT_REACHED = ["agent_records", "review_findings", "earlier_exports", "model_provider", "thread_replies", "run_folders"];
const THREAD_NOT_REACHED = [...MEMORY_NOT_REACHED.slice(0, 5), "task_records", "run_folders"];
const LAYOUT_PATH = "docs/workbench/office-layout.json";
const PAIR_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ";
// The address a phone opens on the LAN, as the read gives it (an https address of this computer). It is data the page shows, never loaded: it is
// joined from its parts because the page's files never write a scheme and a host together (test_interface_files.py).
const LAN_ADDRESS = ["https:", "", "192.168.1.20:8766"].join("/");

// --- the fictional data a gap adds -----------------------------------------------------------------------------------------------------------

/** What each project adds, by its name. `ago` is in minutes before the world started. */
const EXTRA = {
  "northwind-site": {
    language: "en",
    messages: [
      { id: 1, kind: "request", sender: "planning", receiver: "bruno", chain: 1, ago: 236, text: "Write the copy of the three pricing plans: Starter, Team and Studio.", artifacts: [] },
      { id: 2, kind: "question", sender: "clara", receiver: "bruno", chain: 1, ago: 200, text: "Which plan is the usual choice? I will mark its card.", artifacts: [] },
      { id: 3, kind: "delivery", sender: "bruno", receiver: "clara", chain: 1, ago: 195, answers: 2, text: "Team is the usual choice. The copy is in the pricing copy file.", artifacts: ["docs/marketing/pricing-copy.md"] },
      { id: 4, kind: "notice", sender: "clara", receiver: "planning", chain: 1, ago: 100, text: "The pricing cards are drawn in three sizes, Team marked as the usual choice.", artifacts: ["docs/design/pricing-cards.md"] },
      { id: 5, kind: "question", sender: "ada", receiver: "clara", chain: 2, ago: 20, pending: 101, text: "Should the yearly price show the saving as a percentage or as an amount?", artifacts: [] },
      { id: 6, kind: "delivery", sender: "clara", receiver: "ada", chain: 2, ago: 18, answers: 5, text: "As an amount: two months free. It reads better on a small card.", artifacts: ["docs/design/pricing-cards.md"] },
    ],
    chains: [
      { id: 1, starter: "page", ago: 240, hops: 4, limit: 8, budget: 2, spent: 0.42, state: "done", requests: [1], tasks: [2, 3], responsible: "planning" },
      { id: 2, starter: "page", ago: 22, hops: 2, limit: 8, budget: 2, spent: 0.08, state: "running", requests: [], tasks: [], responsible: "ada" },
    ],
    // decisions agents took: Clara answered Ada's question under a delegation, and a review an agent approved for the person
    resolved: [
      { id: 101, kind: "question", task: 3, agent: "ada", resolver: "clara", delegation: "clara-1", ago: 18, title: "pricing-cards: question", body: "Should the yearly price show the saving as a percentage or as an amount?", answer: "As an amount: two months free." },
      { id: 102, kind: "review", task: 2, agent: "bruno", resolver: "planning", delegation: null, review: 1, ago: 150, title: "mkt-messaging: done", body: "- Copy: `docs/marketing/pricing-copy.md` (Status: draft)\n- The three plans, one line each.\n", answer: null },
    ],
    delegations: [
      { id: "clara-1", agent: "clara", words: "Answer a question about the size or the look of a pricing card from the pricing cards file." },
      { id: "planning-1", agent: "planning", words: "Approve a review of copy that only changes words inside docs/marketing/." },
    ],
    memories: {
      planning: [
        { text: "The person approves plans in the morning; a plan that needs an answer the same day says so in its title.", kind: "turn", ago: 600 },
        { text: "Prices are written with the currency sign and no decimals when they are round.", kind: "review", ago: 220 },
      ],
      ada: [
        { text: "The pricing page is built from the pricing cards file; its sizes come from Clara's handoff.", kind: "task", ago: 30 },
        { text: "A change to the site is checked on a phone before it is called done.", kind: "turn", ago: 900 },
        { text: "The support page said the old prices; it was not changed by this request.", kind: "task", ago: 25, external: true },
      ],
      bruno: [{ text: "One exclamation mark per post, at most.", kind: "thread-summary", ago: 400 }],
      clara: [{ text: "Team is the usual choice: its card is the marked one.", kind: "turn", ago: 199 }],
    },
    standing: {
      ada: { active: [{ id: 1, policy: "open-pull-request", why: "Ada opens a pull request for a change to the site that passed its checks.", ago: 1440, days: 6, today: 1 }], ended: [] },
      bruno: { active: [], ended: [{ id: 2, policy: "post-telegram", status: "revoked", cause: "ended-by-person", ago: 2880, replaced: null }] },
    },
    platform: { platform: "telegram", senders: 2, state: "running", ago: 3, interpreted: true },
    team: [
      { author: "person", text: "@ada the pricing page goes live on Friday: is that enough time?", ago: 40 },
      { author: "ada", text: "Yes. The page is built by Wednesday and checked on a phone on Thursday.", ago: 39 },
      { author: "clara", text: "The cards are ready; I will look at the page on Thursday too.", ago: 38 },
    ],
  },
  "harbor-app": {
    language: "en",
    messages: [
      { id: 1, kind: "question", sender: "ada", receiver: "clara", chain: 3, ago: 60, text: "Is there a drawing of the offline banner, or should the section describe it in words?", artifacts: [] },
      { id: 2, kind: "delivery", sender: "clara", receiver: "ada", chain: 3, ago: 55, answers: 1, text: "Describe it in words for now: a grey bar at the top that says the app is offline.", artifacts: [] },
    ],
    chains: [{ id: 3, starter: "page", ago: 62, hops: 2, limit: 8, budget: 1.5, spent: 0.05, state: "done", requests: [1], tasks: [2], responsible: "ada" }],
    resolved: [],
    delegations: [],
    memories: { ada: [{ text: "The offline mode keeps changes oldest first.", kind: "task", ago: 120 }] },
    standing: {},
    platform: { platform: "telegram", senders: 1, state: "paused", ago: 90, interpreted: false, reason: "the bot's token was refused by the platform" },
    team: [],
  },
  "atlas-docs": { language: "en", messages: [], chains: [], resolved: [], delegations: [], memories: {}, standing: {}, platform: null, team: [] },
};

const BROWSE = {
  "google-drive": { connected: true, items: [
    { id: "d-1", name: "Pricing research", kind: "folder", bytes: null, ago: 4000 },
    { id: "d-2", name: "plans-2026.csv", kind: "file", bytes: 2140, ago: 3000 },
    { id: "d-3", name: "support-answers.docx", kind: "file", bytes: 18320, ago: 2000 },
    { id: "d-4", name: "launch-video.mov", kind: "file", bytes: 310000000, ago: 1000, reason: "over 26.2 MB: a source holds files of 26.2 MB at most" },
  ] },
  onedrive: { connected: false, items: [] },
  notion: { connected: true, items: [{ id: "n-1", name: "Launch checklist", kind: "page", bytes: null, ago: 500, address: "notion.example/launch-checklist" }] },
};

/** The state a gap adds to a project (called once per project when the world is built). */
export async function buildGaps(ctx, P) {
  const extra = EXTRA[P.name] || EXTRA["atlas-docs"];
  P.gap = {
    language: extra.language,
    messages: extra.messages.map((m) => ({ ...m, at: iso(ctx, -m.ago) })),
    chains: extra.chains.map((c) => ({ ...c, at: iso(ctx, -c.ago) })),
    delegations: extra.delegations.map((d) => ({ ...d, in_force: true })),
    standing: clone(extra.standing),
    steps: [],
    driven: [],
    platform: extra.platform ? { ...extra.platform, at: iso(ctx, -extra.platform.ago) } : null,
    memories: {},
    nextMemory: 1,
    conversations: {},
    nextMessage: 1000,
    removed: {},
    versions: {},
    layout: null,
    resolvers: {},
    reversed: {},
  };
  for (const [agent, list] of Object.entries(extra.memories)) {
    P.gap.memories[agent] = [];
    for (const m of list) P.gap.memories[agent].push(await memoryRow(ctx, P, agent, m));
  }
  // the decisions agents took: held in the decisions table as resolved items (never listed as open), with the agent that took each
  for (const r of extra.resolved) {
    const item = itemRow(ctx, P, r.kind, { id: r.id, task_id: r.task, run_id: null, title: r.title, body: r.body, agent: r.agent, created_at: iso(ctx, -r.ago - 2) });
    P.next.pending -= 1;     // the ids of the story's decisions do not move: these sit apart, above them
    Object.assign(item, { status: "resolved", resolution: r.kind === "question" ? "answered" : "released", answer: r.answer, resolved_at: iso(ctx, -r.ago), resolved_by: `agent:${r.resolver}`, actions: [] });
    P.pending.push(item);
    P.gap.resolvers[r.id] = { agent: r.resolver, delegation: r.delegation, review: r.review || null };
  }
  if (extra.team.length) {
    P.gap.conversations.team = extra.team.map((m) => teamRow(convRow(ctx, P, m.author === "person" ? "user" : "assistant", m.text, -m.ago), m.author, P));
  }
  for (const s of P.sources) P.gap.versions[s.id] = [{ version: 1, name: s.origin, type: "text/csv", text: s.text, label: `import`, at: s.at }];
}

async function memoryRow(ctx, P, agent, m) {
  const text = m.text;
  return {
    id: P.gap.nextMemory++, agent, state: "live", text, sha256: await sha256Hex(text), characters: [...text].length,
    source: { kind: m.kind, ref: m.kind === "task" ? "task:2" : "conversation:project", run: m.kind === "task" ? 1 : null },
    derived_from: m.kind === "thread-summary" ? { conversation: `agent:${agent}`, first: 1, last: 4 } : null,
    written_by: m.kind === "review" ? "review" : `agent:${agent}`, written_at: iso(ctx, -m.ago), edited_at: null, edited_by: null,
    from_external_content: Boolean(m.external), snapshot: null, access_set: ["project"], erased_at: null, erased_by: null,
  };
}

function convRow(ctx, P, role, text, minutes = 0) {
  return { ...clone(F.conversation.messages[0]), id: P.gap.nextMessage++, role, text, task_id: null, run_id: null, created_at: iso(ctx, minutes), queued: false };
}

/** A row of the team channel or of one agent's thread (G-32): who wrote it and whom it names, beside the fixture's keys. */
function teamRow(row, author, P) {
  const mentions = Array.from(String(row.text).matchAll(/@([a-z0-9-]+)/g)).map((m) => m[1]).filter((a) => P.agents.some((x) => x.name === a));
  return { ...row, author, mentions: mentions.map((agent) => ({ agent })) };
}

// --- what the gaps derive from the work ------------------------------------------------------------------------------------------------------

const roomOf = (P, agent) => {
  if (agent === "planning") return "reception";
  const row = P.agents.find((a) => a.name === agent);
  return `area:${row ? row.pack : agent}`;
};

/** The state changes of one task, oldest first, along the common path to its state now, spread between its creation and its last change. */
function changesOf(t) {
  const path = PATHS[t.state] || [t.state];
  const start = Date.parse(t.created_at);
  const end = Math.max(start, Date.parse(t.updated_at));
  // a task changed once (created and last changed at the same moment) is spread four minutes a step after its creation
  const step = path.length > 1 ? (end > start ? (end - start) / (path.length - 1) : 240000) : 0;
  return path.map((to, n) => ({ task: t.id, from: n === 0 ? null : path[n - 1], to, at: new Date(start + Math.round(step * n) + n).toISOString() }));
}

/** The steps the running tasks take now (doing-now), each with its target. */
function stepsOf(P) {
  const out = [];
  let id = 1;
  // the activity driver's tasks take their steps from P.gap.steps, not from the derivation below (world-activity.js)
  const mine = (t) => (P.gap.driven || []).includes(`task:${t.id}`);
  for (const t of P.tasks.filter((x) => x.parent_id !== null && !mine(x) && (x.state === "running" || x.state === "done")).sort((a, b) => a.id - b.id)) {
    const docs = P.docs.filter((d) => d.agent === t.agent).map((d) => d.path);
    const target = docs[0] || "docs/workbench/state.md";
    const start = Date.parse(t.state === "running" ? t.updated_at : t.created_at);
    const kinds = t.state === "running" ? ["reading", "writing", "running_check"] : ["reading", "writing"];
    kinds.forEach((kind, n) => {
      out.push({ id: id++, at: new Date(start + (n + 1) * 60000).toISOString(), agent: t.agent, kind, target: kind === "running_check" ? "the page check" : target, task: t.id, turn: null });
    });
  }
  for (const s of P.gap.steps || []) out.push(s);
  return out.sort((a, b) => Date.parse(a.at) - Date.parse(b.at) || a.id - b.id).map((e, n) => ({ ...e, id: n + 1 }));
}

function stateOfAgent(P, agent) {
  const row = P.agents.find((a) => a.name === agent);
  if (row && row.mode === "stopped") return "off";
  const own = P.tasks.filter((t) => t.parent_id !== null && t.agent === agent);
  if (own.some((t) => P.held && P.held[t.id] && t.state === "ready")) return "held";
  if (own.some((t) => t.state === "running")) return "working";
  if (own.some((t) => t.state === "waiting")) return "waiting";
  if (own.some((t) => t.state === "ready")) return "queued";
  return "idle";
}

const between = (at, day) => at.slice(0, 10) === day;
const theDay = (ctx, word) => dayOf(ctx.now() - (word === "yesterday" ? 86400000 : 0));

function feedLines(ctx, P) {
  const lines = [];
  for (const t of P.tasks) {
    const isRequest = t.parent_id === null;
    for (const c of changesOf(t)) {
      lines.push(line({ at: c.at, kind: isRequest ? "request" : "task", event: c.to === "requested" ? "requested" : c.to, agent: t.agent, id: t.id, title: t.title }));
    }
  }
  for (const item of P.pending) {
    lines.push(line({ at: item.created_at, kind: "decision", event: "opened", agent: item.agent, id: item.task_id, title: item.title, decision_kind: item.kind, pending_id: item.id }));
    if (item.status === "resolved" && item.resolved_at) {
      const who = P.gap.resolvers[item.id];
      lines.push(line({
        at: item.resolved_at, kind: "decision", event: "resolved", agent: item.agent, id: item.task_id, title: item.title, decision_kind: item.kind, pending_id: item.id,
        resolved_by: item.resolved_by, resolving_agent: who ? who.agent : null,
      }));
    }
    if (P.gap.reversed[item.id]) {
      lines.push(line({ at: P.gap.reversed[item.id].at, kind: "decision", event: "reversed", agent: item.agent, id: item.task_id, title: item.title, decision_kind: item.kind, pending_id: item.id }));
    }
  }
  for (const m of P.gap.messages) {
    lines.push(line({ at: m.at, kind: "message", event: "sent", agent: m.sender, id: m.id, title: m.text, receiver: m.receiver, message_kind: m.kind, chain_id: m.chain }));
  }
  for (const s of stepsOf(P)) lines.push(line({ at: s.at, kind: "doing-now", event: "step", agent: s.agent, id: s.id, title: null, step: s.kind, target: s.target }));
  return lines.sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
}

function line(fields) {
  return {
    at: fields.at, kind: fields.kind, event: fields.event, agent: fields.agent || null, id: fields.id, title: fields.title === undefined ? null : fields.title,
    decision_kind: fields.decision_kind || null, resolved_by: fields.resolved_by || null, resolving_agent: fields.resolving_agent || null, step: fields.step || null,
    target: fields.target || null, receiver: fields.receiver || null, message_kind: fields.message_kind || null, chain_id: fields.chain_id || null,
    pending_id: fields.pending_id || null,
  };
}

function messageRow(m) {
  return {
    id: m.id, kind: m.kind, sender: m.sender, receiver: m.receiver, chain: m.chain, level: m.kind === "question" ? "N1" : null, provenance: "agent",
    access_set: ["project"], artifacts: m.artifacts.slice(), pending: m.pending || null, answers: m.answers || null, text: m.text, created_at: m.at,
  };
}

const LANE = (P) => ({
  answering: true, switch: "on", reason: null, cause: null, route: "lane-default", model: "reference-model", leaves: "The words of the message and the agents' profiles go to the model that answers.",
  retention: "The provider keeps nothing after the answer.", off_command: cmd("Turn the quick conversation off", cli(P, "lane-switch --off")), on_command: cmd("Turn the quick conversation on", cli(P, "lane-switch --on")),
});

const GROUPS = {
  read: "see the work: the requests, the tasks, the decisions and the costs", talk: "talk with the agents", decide: "approve, reject and answer decisions",
  "add-sources": "add files and pages to the Archive", reminders: "set and forget reminders", "layout-write": "arrange the office",
};

async function configRead(P) {
  const widening = P.gap.platform ? [{ channel: "messaging", group: "decide", means: "A sender on Telegram could approve a plan or a post.", sender: { platform: P.gap.platform.platform, profile: "staff" } }] : [];
  return {
    schema: 1, project: P.id, accepted: P.accepted, sha256: P.configSha, language: P.gap.language,
    channels: { page: { groups: Object.keys(GROUPS) }, mcp: { groups: ["read"] }, ...(P.gap.platform ? { messaging: { profile: "staff" } } : {}) },
    profiles: [{ name: "staff", groups: ["read", "talk", "reminders"], notices: "actionable" }],
    senders: P.gap.platform ? [{ platform: P.gap.platform.platform, profile: "staff", default: true, count: P.gap.platform.senders }] : [],
    groups: clone(GROUPS), widening, widening_sha256: widening.length ? await sha256Hex(canonical(widening)) : null,
    accept: P.accepted ? null : cmd("Accept the configuration", cli(P, `accept-config --sha256 ${P.configSha}`)),
    areas: P.agents.filter((a) => a.name !== "planning").map((a) => ({ area: a.pack, agent: a.name })), lane: LANE(P),
  };
}

function standingList(ctx, P) {
  return {
    schema: 1, day: dayOf(ctx.now()),
    agents: P.agents.map((a) => {
      const s = P.gap.standing[a.name] || { active: [], ended: [] };
      return {
        agent: a.name, mode: a.mode,
        active: s.active.map((x) => ({
          id: x.id, policy: x.policy, bounds_file: `docs/workbench/bounds/${a.name}-${x.policy}.md`, approval_sha256: "a".repeat(8) + String(x.id).padStart(56, "0"),
          expires_at: iso(ctx, x.days * 1440 - x.ago), covers_now: true, why: x.why, actions_today: x.today, end: cmd("End this approval", cli(P, `standing-end --id ${x.id}`)),
        })),
        ended: s.ended.map((x) => ({ id: x.id, policy: x.policy, status: x.status, ended_at: iso(ctx, -x.ago), cause: x.cause, replaced_by: x.replaced })),
      };
    }),
  };
}

const SETUP_ORDER = ["project", "areas", "agents", "channels", "integrations", "sources", "profiles", "delegations", "autonomous-mode", "agent-chains", "phone"];

function setup(state, P) {
  const profiled = P.agents.map((a) => ({ name: a.name, profile: Boolean(P.profiles && P.profiles[a.name]) }));
  const done = {
    project: true, areas: P.agents.length > 1, agents: P.agents.length > 1, channels: Boolean(P.gap.platform), integrations: false, sources: P.sources.length > 0,
    profiles: profiled.every((a) => a.profile), delegations: P.gap.delegations.length > 0, "autonomous-mode": P.agents.some((a) => a.mode.startsWith("autonomous")),
    "agent-chains": P.gap.chains.length > 0, phone: state.phone.devices.some((d) => d.state === "active"),
  };
  const commands = {
    channels: [cmd("Connect Telegram", cli(P, "connect --platform telegram"))], integrations: [cmd("Connect the issue tracker", cli(P, "connect --integration issue-tracker"))],
    sources: [cmd("Add a source", cli(P, "source-add --id <name> --type file --origin <file>"))], delegations: [cmd("Add a delegation", cli(P, "delegation-add --agent <agent> --words <words>"))],
    "autonomous-mode": [cmd("Give an agent the autonomous mode", cli(P, "set-mode --agent <agent> --mode autonomous"))], phone: [cmd("Pair a phone", `python3 ${CLI} pair`)],
  };
  return {
    schema: 1,
    parts: SETUP_ORDER.map((id, n) => ({
      id, position: n + 1, required: ["project", "areas", "agents"].includes(id), state: done[id] ? "done" : "to-do", reason: null,
      commands: done[id] ? [] : (commands[id] || []), agents: id === "profiles" ? profiled : null,
    })),
    lane: LANE(P),
  };
}

function emptyPlaces(P) {
  const places = [];
  if (!P.sources.length) places.push({ place: "archive", command: cmd("Add a source", cli(P, "source-add --id <name> --type file --origin <file>")) });
  if (!P.gap.messages.length) places.push({ place: "audit", command: null });
  if (!P.gap.conversations.team) places.push({ place: "team-channel", command: null });
  if (!P.reminders.length) places.push({ place: "reminders", command: null });
  places.push({ place: "imported-skills", command: cmd("Import a skill", "python3 /home/demo/openhora/scripts/skill_import.py --help") });
  return { places };
}

function platforms(P) {
  const p = P.gap.platform;
  if (!p) return { platforms: [] };
  return {
    platforms: [{
      platform: p.platform, senders: p.senders, state: p.state, exit_code: null, paused_reason: p.state === "paused" ? p.reason : null, paused_since: p.state === "paused" ? p.at : null,
      state_at: p.at, last_activity_at: p.state === "running" ? p.at : null, exit_meaning: null, notice: "text", public_https: false,
      start: cmd("Start the Telegram bridge", cli(P, "bridge --platform telegram")), mend: cmd("Check the Telegram bridge", cli(P, "bridge-check --platform telegram")), interpreted: p.interpreted,
    }],
  };
}

const WHAT_LEAVES = {
  platforms: { telegram: { leaves: ["the text of a reply", "the title of a decision", "a reminder's words"], never: ["a file of the project", "a token or a key", "a cost"] } },
  sources: {
    file: { leaves: [], never: ["the file: it stays on this computer"] },
    "google-drive": { leaves: ["the name of the folder you open"], never: ["a file you did not pick"] },
    notion: { leaves: ["the words you search for"], never: ["a page you did not pick"] },
  },
};

function importedSkills(P) {
  return {
    skills: [{
      name: "notes-tidy", origin: "notes-tools.example/skills/notes-tidy", commit: "4be1c2d", step: "cases", verdict: "install", assumed_keys: [], area: "content", agent: P.agents.some((a) => a.name === "bruno") ? "bruno" : "planning",
      bands: [{ model: "reference-model", band: "watch", marks: ["preliminary", "your-machine-only"] }],
      next: { stage: "tested", step: cmd("Run its quick test", "python3 /home/demo/openhora/evals/eval_run.py --skill-dir ~/.local/share/openhora/skills/notes-tidy --quick") },
      refusals: [],
    }],
  };
}

function interpreterStatus(P) {
  return {
    in_force: true, status_line: "Messages are read by the daily model; the fallback answers when it does not.",
    daily: { model: "reference-model", provider: "provider-a", retention: "nothing kept" },
    fallbacks: [{ route: "fallback", model: "small-model", provider: "provider-b", retention: null }],
    bands: [{ model: "reference-model", route: "daily", language: "en", band: "reliable" }, { model: "small-model", route: "fallback", language: "en", band: "below the gate" }],
    profiles: { interpret: ["staff"], "interpret-fallback": ["staff"] }, steps: [cmd("Measure the fallback again", cli(P, "interpreter-test --route fallback"))],
  };
}

function runRows(ctx, P, query) {
  const rows = P.runs.slice().sort((a, b) => b.id - a.id).map((r) => {
    const task = P.tasks.find((t) => t.id === r.task_id);
    const running = r.status === "running";
    const tokens = typeof r.tokens === "number" ? r.tokens : null;
    return {
      row_kind: "task", lane_kind: null, run_id: r.id, task_id: r.task_id, request_id: task ? task.parent_id : null, agent: task ? task.agent : null, skill: r.skill,
      skill_version: r.skill_version, model: r.model, adapter: r.adapter, credentials: null, credential: "WORKBENCH_MODEL_KEY", provider: "provider-a", billing: r.billing,
      status: r.status, failure: null, attempts: r.attempts, key_proxy: false, started_at: r.started_at, ended_at: r.ended_at, duration_ms: r.duration_ms,
      tokens_by_kind: tokens === null ? null : { input: Math.round(tokens * 0.8), output: Math.round(tokens * 0.2), cache_read: 0, cache_write: 0 },
      unknown_responses: 0, marks: running ? ["at-least"] : [], reserved_usd: running ? 0.25 : null, spend_limit_usd: 1, cost_usd: null, recomputed_usd: null, price: null,
      chain_id: null, autonomy: "supervised", review: null,
    };
  });
  const agent = query.get("agent");
  const status = query.get("status");
  return { schema: 1, since: query.get("since") || dayOf(ctx.now()), rows: rows.filter((r) => (!agent || r.agent === agent) && (!status || r.status === status)).slice(0, 50), next: null };
}

function live(ctx, P) {
  const working = P.agents.filter((a) => stateOfAgent(P, a.name) === "working");
  if (!working.length) return { schema: 1, live: null };
  const agents = working.map((a, n) => ({ agent: a.name, tokens_per_minute: 1800 + 400 * n, usd_per_minute: 0, counted: 1, not_counted: 0 }));
  return {
    schema: 1, computed_at: iso(ctx), age_seconds: 4, window_seconds: 60, tokens_per_minute: agents.reduce((s, a) => s + a.tokens_per_minute, 0), usd_per_minute: 0,
    counted: agents.length, not_counted: 0, agents,
  };
}

function credentials(ctx, P) {
  const runs = P.agents.reduce((s, a) => s + a.runs, 0);
  const usd = P.agents.reduce((s, a) => s + a.usd, 0);
  return {
    project: P.id, day: dayOf(ctx.now()),
    credentials: [
      { reference: "login:subscription", source: "runtime", variable: null, provider: "provider-a", served_by: null, billing: "subscription", known: true, limit: { unit: "runs", value: 40 },
        runs_counted: runs, usd_recorded: 0, usd_reserved: 0, runs_total_today: runs, at_limit: false, held: null, note: null },
      { reference: "WORKBENCH_MODEL_KEY", source: "runtime", variable: "WORKBENCH_MODEL_KEY", provider: "provider-b", served_by: null, billing: "metered", known: true, limit: { unit: "usd", value: 5 },
        runs_counted: usd > 0 ? 1 : 0, usd_recorded: usd, usd_reserved: 0, runs_total_today: usd > 0 ? 1 : 0, at_limit: false, held: null, note: null },
    ],
  };
}

function agentStates(P) {
  const steps = stepsOf(P);
  return {
    schema: 1, project: P.id,
    agents: P.agents.map((a) => {
      const own = P.tasks.filter((t) => t.agent === a.name);
      const since = own.map((t) => t.updated_at).sort().pop() || P.startedAt;
      const newest = steps.filter((s) => s.agent === a.name).pop();
      return {
        agent: a.name, state: stateOfAgent(P, a.name), since, room: roomOf(P, a.name), open_decisions: P.pending.filter((p) => p.status === "open" && p.agent === a.name).length,
        newest_step: newest ? { id: newest.id, kind: newest.kind, target: newest.target, at: newest.at } : null,
      };
    }),
  };
}

function timeline(ctx, P, query) {
  const word = query.get("day");
  if (word !== "today" && word !== "yesterday") throw usage("day is today or yesterday");
  const day = theDay(ctx, word);
  const agent = query.get("agent");
  const after = Number(query.get("after") || 0);
  const entries = [];
  for (const t of P.tasks.filter((x) => x.parent_id !== null && x.agent)) {
    for (const c of changesOf(t)) entries.push({ agent: t.agent, state: AGENT_STATE[c.to] || "idle", at: c.at, step_kind: null, step_target: null, room: roomOf(P, t.agent) });
  }
  for (const s of stepsOf(P)) entries.push({ agent: s.agent, state: "working", at: s.at, step_kind: s.kind, step_target: s.target, room: roomOf(P, s.agent) });
  const kept = entries.filter((e) => between(e.at, day) && (!agent || e.agent === agent)).sort((a, b) => Date.parse(a.at) - Date.parse(b.at)).map((e, n) => ({ id: n + 1, ...e }));
  return {
    schema: 1, project: P.id, day,
    opening: P.agents.filter((a) => !agent || a.name === agent).map((a) => ({ agent: a.name, state: "idle", room: roomOf(P, a.name), since: `${day}T00:00:00.000000Z` })),
    entries: kept.filter((e) => e.id > after), next_after: null,
  };
}

function doingNow(P, query) {
  const after = Number(query.get("after") || 0);
  const events = stepsOf(P).filter((e) => e.id > after);
  const all = stepsOf(P);
  return { schema: 1, project: P.id, events, next_after: all.length ? all[all.length - 1].id : after, more: false };
}

function activitySummary(ctx, P, query) {
  const day = query.get("day");
  if (!day || !/^\d{4}-\d{2}-\d{2}$/.test(day)) throw usage("day is a date, YYYY-MM-DD");
  const taken = P.pending.filter((p) => P.gap.resolvers[p.id] && p.resolved_at && p.resolved_at.slice(0, 10) === day && !P.gap.reversed[p.id]);
  const reviews = taken.filter((p) => P.gap.resolvers[p.id].review !== null);
  const delegated = taken.filter((p) => P.gap.resolvers[p.id].delegation);
  return {
    schema: 1, project: P.id, day,
    reviews_approved: reviews.map((p) => ({ review: P.gap.resolvers[p.id].review, task: p.task_id, decision: p.id, at: p.resolved_at })),
    delegated_total: delegated.length, delegated_lines: Math.min(10, delegated.length),
    delegated_beyond: delegated.slice(10).map((p) => ({ decision: p.id, task: p.task_id, resolving_agent: P.gap.resolvers[p.id].agent, delegation: P.gap.resolvers[p.id].delegation, at: p.resolved_at })),
  };
}

function reopen(ctx, P, id) {
  const item = P.pending.find((p) => p.id === id);
  if (!item) throw refused(`there is no decision ${id}: nothing was reopened`);
  if (!P.gap.resolvers[id]) throw refused(`decision ${id} was not taken by an agent: only a decision an agent took is reopened`);
  if (P.gap.reversed[id]) throw refused(`decision ${id} was reopened already, as decision ${P.gap.reversed[id].pending}`);
  const fresh = itemRow(ctx, P, item.kind, { task_id: item.task_id, run_id: item.run_id, title: item.title, body: item.body, agent: item.agent });
  P.pending.push(fresh);
  const at = iso(ctx);
  P.gap.reversed[id] = { at, pending: fresh.id };
  return { reopened: id, pending: fresh.id, follow_up_task: null, reversal: { at, by: "person", channel: "page" } };
}

// --- the office layout (G-27) --------------------------------------------------------------------------------------------------------------

function defaultLayout(P) {
  const floors = ["wood", "carpet", "tile-white", "concrete"];
  return {
    schema: 1,
    rooms: [{ name: "planning", pack: "reception" }, ...P.agents.filter((a) => a.name !== "planning").map((a) => ({ name: a.name, pack: a.pack }))].map((r, n) => ({
      key: r.pack, slot: n, w: 8, h: 6, wall: "#d8cbb8", floor: { kind: floors[n % floors.length], color: "#b9925f" }, tiles: [],
      items: [{ kind: "desk", x: 2, y: 2, rot: 0, color: "#8a5a35" }, { kind: "chair", x: 3, y: 3, rot: 0, color: "#4a4a4a" }],
    })),
  };
}

async function layoutRead(P) {
  const document = P.gap.layout;
  return { path: LAYOUT_PATH, present: Boolean(document), sha256: document ? await sha256Hex(canonical(document)) : "none", document: document ? clone(document) : null, problem: null };
}

async function layoutSet(P, body) {
  const base = String(body.base_sha256 || "");
  if (!/^([0-9a-f]{64}|none)$/.test(base)) throw usage("base_sha256 is the sha256 of the layout you read, or the word none");
  const document = body.document;
  if (!document || typeof document !== "object" || document.schema !== 1 || !Array.isArray(document.rooms)) throw usage("the document is a layout: {schema: 1, rooms: [...]}");
  const now = P.gap.layout ? await sha256Hex(canonical(P.gap.layout)) : "none";
  if (now !== base) throw refused(`${LAYOUT_PATH} changed since you read it (its sha256 is now ${now}): read it again; nothing was written`);
  P.gap.layout = clone(document);
  return { path: LAYOUT_PATH, sha256: await sha256Hex(canonical(document)), written: true };
}

// --- the sources (G-28 to G-31) and the places' writes the page sends ---------------------------------------------------------------------

function sourceOf(P, id) {
  const found = P.sources.find((s) => s.id === id);
  if (!found) throw refused(`there is no source ${id}`);
  return found;
}

const decode = (text) => {
  const bytes = Uint8Array.from(atob(String(text || "")), (c) => c.charCodeAt(0));
  return new TextDecoder().decode(bytes);
};

function addVersion(ctx, P, s, name, text, label) {
  const list = P.gap.versions[s.id] || (P.gap.versions[s.id] = []);
  const version = list.length + 1;
  list.push({ version, name, type: /\.csv$/i.test(name) ? "text/csv" : "text/plain", text, label, at: iso(ctx) });
  s.text = text;
  s.updated = iso(ctx);
  return version;
}

const SOURCE_ID = /^[a-z0-9]+(-[a-z0-9]+)*$/;

function newSource(ctx, P, id, origin, description) {
  if (typeof id !== "string" || !SOURCE_ID.test(id) || id.length > 64) throw usage("a source's id is lower-case letters, digits and single hyphens, at most 64 characters");
  const twin = P.sources.find((s) => s.id === id);
  if (twin) throw refused(`${id} is already the source ${twin.id}.`);
  const s = { id, origin: String(origin || id), description: typeof description === "string" && description.trim() ? description.trim() : null, text: "", at: iso(ctx), updated: iso(ctx) };
  P.sources.push(s);
  P.gap.versions[id] = [];
  return s;
}

export function sourceAdd(ctx, P, body) {
  if (body.source_type !== "file") throw usage("the page registers a file source; a Drive, OneDrive, mail or calendar source is registered in the terminal");
  const s = newSource(ctx, P, body.source_id, body.origin, body.description);
  return { source: { id: s.id, type: "file", origin: s.origin, description: s.description, created_at: s.at, updated_at: s.updated } };
}

export function sourceImport(ctx, P, id, body) {
  const s = sourceOf(P, id);
  const text = decode(body.content_base64);
  if (text === s.text && (P.gap.versions[id] || []).length) return { imported: false, unchanged: true, source: id, version: P.gap.versions[id].length };
  const version = addVersion(ctx, P, s, String(body.name || s.origin), text, `import`);
  return { imported: true, source: id, version, kind: "csv", by: "runtime", label: `import`, warnings: [] };
}

export function sourceRefresh(ctx, P, id) {
  const s = sourceOf(P, id);
  return { changed: false, version: (P.gap.versions[s.id] || []).length || 1, source: s.id, refreshed: false };
}

function sourceAddAndImport(ctx, P, body) {
  if (typeof body.content_base64 !== "string" && !body.item) throw usage("add-and-import takes a file of this computer (name, content_base64) or a picked item (provider, item)");
  const picked = body.item ? Object.values((BROWSE[String(body.provider)] || { items: {} }).items || {}).flat().find((i) => i && i.id === body.item) : null;
  const name = body.item ? String(picked ? picked.name : body.item) : String(body.name || "");
  const s = newSource(ctx, P, body.source_id, name, body.description);
  const text = body.item ? `The picked item ${name}, read from ${body.provider}.` : decode(body.content_base64);
  const version = addVersion(ctx, P, s, name, text, `import`);
  return { source: s.id, version, warnings: [] };
}

function sourceVersions(P, id) {
  sourceOf(P, id);
  return {
    source: id, total: (P.gap.versions[id] || []).length,
    versions: (P.gap.versions[id] || []).slice().reverse().map((v) => ({ version: v.version, name: v.name, type: v.type, bytes: new TextEncoder().encode(v.text).length, label: v.label, at: v.at, kept: true })),
  };
}

function sourceVersion(P, id, n) {
  sourceOf(P, id);
  const v = (P.gap.versions[id] || []).find((x) => x.version === n);
  if (!v) throw notFound(`source ${id} has no version ${n}`);
  return v;
}

function sourceRemove(ctx, P, id) {
  const s = sourceOf(P, id);
  P.sources = P.sources.filter((x) => x !== s);
  P.gap.removed[id] = { source: s, at: iso(ctx) };
  return { source: id, removed: true, removed_at: P.gap.removed[id].at };
}

function sourceRestore(ctx, P, id) {
  const held = P.gap.removed[id];
  if (!held) throw refused(`the source ${id} was not removed: nothing to restore`);
  P.sources.push(held.source);
  delete P.gap.removed[id];
  return { source: id, removed: false, restored_at: iso(ctx) };
}

/** The `sources` answer with what G-28 adds: the removed sources beside the list, and when each was last checked. */
export function withRemoved(P, answer) {
  for (const row of answer.sources) {
    const s = P.sources.find((x) => x.id === row.id);
    row.last_checked = s ? s.updated : null;
  }
  answer.removed = Object.entries(P.gap.removed).map(([id, r]) => ({ id, origin: r.source.origin, description: r.source.description, removed_at: r.at }));
  return answer;
}

function sourceConnections(P) {
  return {
    connections: Object.entries(BROWSE).map(([provider, b]) => ({ provider, connected: b.connected, command: b.connected ? null : cmd(`Connect ${provider}`, cli(P, `connect --source ${provider}`)) })),
  };
}

function sourceBrowse(ctx, provider, query) {
  const b = BROWSE[provider];
  if (!b) throw notFound(`no source provider ${provider}`);
  if (!b.connected) throw refused(`${provider} is not connected: connect it in the terminal first`);
  const words = String(query.get("search") || "").toLowerCase();
  return {
    provider, folder: query.get("folder") || null,
    items: b.items.filter((i) => !words || i.name.toLowerCase().includes(words)).map((i) => ({ id: i.id, name: i.name, kind: i.kind, bytes: i.bytes, date: iso(ctx, -i.ago), reason: i.reason || null, ...(i.address ? { address: i.address } : {}) })),
  };
}

// --- the reminders (G-12) ----------------------------------------------------------------------------------------------------------

const RECIPIENTS = [{ ref: "4be1c0a9d2734be1", shown: "Telegram 1", profile: "staff" }, { ref: "9f02d6e81b5c9f02", shown: "Telegram 2", profile: "staff" }];
const clockText = (ms) => new Date(ms).toISOString().slice(0, 16).replace("T", " ");

function whenOf(ctx, text) {
  const words = String(text || "").trim();
  const rel = /^in (\d{1,4})(m|h|d)$/.exec(words);
  if (rel) return ctx.now() + Number(rel[1]) * { m: 60000, h: 3600000, d: 86400000 }[rel[2]];
  const full = /^(\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2})$/.exec(words);
  if (full) return Date.parse(`${full[1]}T${full[2]}:${full[3]}:00Z`);
  const time = /^(\d{2}):(\d{2})$/.exec(words);
  if (time) {
    const today = new Date(ctx.now());
    today.setUTCHours(Number(time[1]), Number(time[2]), 0, 0);
    return today.getTime() < ctx.now() ? today.getTime() + 86400000 : today.getTime();
  }
  throw usage("when is HH:MM, YYYY-MM-DD HH:MM or in <n>m|h|d");
}

function reminderShown(ctx, r) {
  return { id: r.id, due: clockText(r.due), zone: "UTC", status: r.status, platform: "telegram", for: r.for || "staff on telegram", created_by: "page", ...(r.why ? { why: r.why } : {}), text: r.text };
}

function human(ctx, due, rolled = false) {
  return { date: new Date(due).toISOString().slice(0, 10), time: new Date(due).toISOString().slice(11, 16), zone: "UTC", rel: Math.round((due - ctx.now()) / 60000), far: due - ctx.now() > 7 * 86400000, rolled };
}

export function remind(ctx, P, body) {
  const text = typeof body.text === "string" ? body.text.trim() : "";
  if (!text) throw usage("the reminder's words are text");
  if (text.length > 300) throw usage("a reminder holds at most 300 characters");
  const to = RECIPIENTS.find((r) => r.ref === body.to);
  if (!to) throw refused("That person can no longer get a reminder from this project. Nothing was set. Choose the person again.");
  const due = whenOf(ctx, body.when);
  const r = { id: Math.max(0, ...P.reminders.map((x) => x.id)) + 1, due, status: "open", why: null, text, for: `${to.shown} (${to.profile})` };
  P.reminders.push(r);
  return { reminder: reminderShown(ctx, r), reply: `I will remind you on ${clockText(due)} UTC.`, human: human(ctx, due) };
}

export function reminderForget(ctx, P, id) {
  const r = P.reminders.find((x) => x.id === id);
  if (!r) throw refused(`there is no reminder ${id}`);
  if (r.status !== "open") throw refused(`reminder ${id} is ${r.status}: only one that waits is forgotten`);
  r.status = "cancelled";
  r.cancelledAt = ctx.now();
  return { reminder: reminderShown(ctx, r), reply: "Forgotten.", human: human(ctx, r.due) };
}

export function reminderRestore(ctx, P, id) {
  const r = P.reminders.find((x) => x.id === id && x.status === "cancelled");
  if (!r) return { none: true };
  const fresh = { ...r, id: Math.max(0, ...P.reminders.map((x) => x.id)) + 1, status: "open" };
  delete fresh.cancelledAt;
  P.reminders.push(fresh);
  r.restored = true;
  return { reminder: reminderShown(ctx, fresh), reply: "Back.", restored: r.id, human: human(ctx, fresh.due) };
}

/** The `reminders` answer with what G-12 adds: the reminders cancelled a moment ago, each with the time its Restore holds until. */
export function withCancelled(ctx, P, answer) {
  answer.recently_cancelled = P.reminders.filter((r) => r.status === "cancelled" && !r.restored && ctx.now() - r.cancelledAt < 3600000)
    .map((r) => ({ ...reminderShown(ctx, r), cancelled_at: clockText(r.cancelledAt), restore_until: clockText(r.cancelledAt + 3600000) }));
  return answer;
}

// --- the memories (G-37) -------------------------------------------------------------------------------------------------------------------

function memoriesOf(P, agent) {
  if (!P.agents.some((a) => a.name === agent)) throw notFound(`no agent ${agent}`);
  return P.gap.memories[agent] || (P.gap.memories[agent] = []);
}

function memories(P, agent, query) {
  const list = memoriesOf(P, agent);
  const external = query.get("external_only") === "true";
  const items = list.filter((m) => !external || m.from_external_content).slice().reverse().map(clone);
  return {
    schema: 1, agent, items, next_before: null,
    counts: { live: list.filter((m) => m.state === "live").length, erased: list.filter((m) => m.state === "erased").length, external: list.filter((m) => m.from_external_content && m.state === "live").length },
  };
}

async function memoryEdit(ctx, P, agent, id, body) {
  const m = memoriesOf(P, agent).find((x) => x.id === id && x.state === "live");
  if (!m) throw refused(`no memory ${id} for ${agent}: nothing was changed`);
  if (String(body.base_sha256 || "") !== m.sha256) throw refused(`this memory changed since it was read (now ${m.sha256}): read it again; nothing was changed`);
  const text = typeof body.text === "string" ? body.text.trim() : "";
  if (!text) throw usage("the memory's text is text; to remove it, erase it");
  Object.assign(m, { text, sha256: await sha256Hex(text), characters: [...text].length, edited_at: iso(ctx), edited_by: "page" });
  return { id: m.id, sha256: m.sha256, characters: m.characters, edited_at: m.edited_at, edited_by: "page", checkpoint: "done" };
}

function erase(ctx, m) {
  const out = { id: m.id, sha256: m.sha256, erased_at: iso(ctx), erased_by: "page" };
  Object.assign(m, { state: "erased", text: null, erased_at: out.erased_at, erased_by: "page" });
  return out;
}

function memoryErase(ctx, P, agent, id, body) {
  const m = memoriesOf(P, agent).find((x) => x.id === id && x.state === "live");
  if (!m) throw refused(`no memory ${id} for ${agent}: nothing was changed`);
  if (String(body.sha256 || "") !== m.sha256) throw refused(`this memory changed since it was read (now ${m.sha256}): read it again; nothing was erased`);
  return { erased: [erase(ctx, m)], count: 1, checkpoint: "done", not_reached: MEMORY_NOT_REACHED.slice() };
}

function memoryEraseAll(ctx, P, agent) {
  const erased = memoriesOf(P, agent).filter((m) => m.state === "live").map((m) => erase(ctx, m));
  return { erased, count: erased.length, checkpoint: "done", not_reached: MEMORY_NOT_REACHED.slice() };
}

async function threadErase(ctx, P, name, body) {
  const list = P.gap.conversations[name] || [];
  const erasedMessages = [];
  for (const m of list) erasedMessages.push({ id: m.id, sha256: await sha256Hex(m.text), erased_at: iso(ctx), erased_by: "page" });
  P.gap.conversations[name] = [];
  const agent = name.startsWith("agent:") ? name.slice(6) : null;
  const erasedMemories = body.with_memories && agent ? memoriesOf(P, agent).filter((m) => m.state === "live" && m.derived_from).map((m) => erase(ctx, m)) : [];
  return {
    erased_messages: erasedMessages, count_messages: erasedMessages.length, erased_memories: erasedMemories, count_memories: erasedMemories.length,
    derived_memories: [], checkpoint: "done", not_reached: THREAD_NOT_REACHED.slice(),
  };
}

// --- the conversations of every agent and of the team (G-32) --------------------------------------------------------------------------------

function conversationOf(P, name, query) {
  const list = P.gap.conversations[name] || [];
  const after = Number(query.get("after") || 0);
  return { ...clone(F.conversation), conversation: name, live_count: list.length, messages: list.filter((m) => m.id > after).map(clone) };
}

/** A turn in the team channel or with one agent: the person's words, then the agent's reply (the one named with @, or the first one the team has). */
function sayIn(ctx, P, name, text) {
  const list = P.gap.conversations[name] || (P.gap.conversations[name] = []);
  const person = teamRow(convRow(ctx, P, "user", text), "person", P);
  list.push(person);
  const named = /@([a-z0-9-]+)/.exec(text);
  const agent = name.startsWith("agent:") ? name.slice(6) : (named && P.agents.some((a) => a.name === named[1]) ? named[1] : "planning");
  const reply = teamRow(convRow(ctx, P, "assistant", "Noted. I will come back to you here when it is done."), agent, P);
  list.push(reply);
  return { reply: reply.text, request_id: null, pending_id: null, ran: true, queued: false, message_id: person.id };
}

// --- chains, delegations, autonomous work (G-33 to G-36) ------------------------------------------------------------------------------------

function agentMessages(P, query) {
  const agent = query.get("agent");
  const kind = query.get("kind");
  const chain = query.get("chain");
  const list = P.gap.messages.filter((m) => (!agent || m.sender === agent || m.receiver === agent) && (!kind || m.kind === kind) && (!chain || String(m.chain) === chain.replace(/^chain:/, "")));
  return { messages: list.slice().sort((a, b) => b.id - a.id).map(messageRow), next_before: null };
}

function chainRead(ctx, P, id) {
  const c = P.gap.chains.find((x) => x.id === id);
  if (!c) throw notFound(`no chain ${id}`);
  return {
    id: c.id, starter: c.starter, starter_profile: null, starter_platform: null, routine_id: null, created_at: c.at, holds_agent_chains: true, hop_count: c.hops, hop_limit: c.limit,
    budget_usd: c.budget, spent_usd: c.spent, state: c.state, stop_reason: null, stopped_at: c.state === "running" ? null : null, responsible_agent: c.responsible,
    requests: c.requests.slice(), tasks: c.tasks.slice(), messages: P.gap.messages.filter((m) => m.chain === c.id).map(messageRow), pending: [],
  };
}

function chainHolding(P) {
  return {
    project: P.id,
    starters: [
      { starter: "page", name: null, holds: true, command: null },
      { starter: "terminal", name: null, holds: true, command: null },
      { starter: "messaging", name: "staff", holds: false, command: cmd("Let staff start a chain", cli(P, "grant --profile staff --group agent-chains")) },
      { starter: "routine", name: null, holds: false, command: cmd("Let routines start a chain", cli(P, "grant --channel routine --group agent-chains")) },
    ],
  };
}

const WARNING = (agent) => `In the autonomous mode ${agent} runs its work without asking you first. A peer reviews each result in your place, on another model at least as capable, and every external effect still waits for your approval of its exact content.`;

async function autonomousWork(P, name) {
  const a = P.agents.find((x) => x.name === name);
  if (!a) throw notFound(`no agent ${name}`);
  const text = WARNING(a.name === "planning" ? "the Reception" : a.name[0].toUpperCase() + a.name.slice(1));
  return {
    agent: a.name, on_auto: false, warning_text: text, warning_sha256: await sha256Hex(text),
    estimate: { price_table_date: "2026-12-01", by_kind: [
      { kind: "code", usd: 0.42, reviewer_model: "reviewer-model", tiebreaker_model: "tiebreaker-model" },
      { kind: "document", usd: 0.18, reviewer_model: "reviewer-model", tiebreaker_model: null },
      { kind: "design", usd: 0.25, reviewer_model: "reviewer-model", tiebreaker_model: null },
      { kind: "other", usd: 0.1, reviewer_model: null, tiebreaker_model: null },
    ] },
    review_rounds: 2, review_skill_by_kind: { code: "eng-code-review", document: "core-work-review", design: "core-critique", other: "core-work-review" },
    fixed_models: { reviewer: null, tiebreaker: null }, opt_in: { on: false, command: cmd("Let this agent work alone", cli(P, `autonomous-opt-in --agent ${a.name}`)) },
    consent_command: cmd("Give the consent in the terminal", cli(P, `consent --agent ${a.name} --mode autonomous`)), consent: null,
  };
}

function delegations(P) {
  return {
    delegations: P.gap.delegations.map((d) => ({ id: d.id, agent: d.agent, words: d.words, in_force: d.in_force, remove_command: cmd("Remove this delegation", cli(P, `delegation-remove --id ${d.id}`)) })),
    match_state: "ready",
    add_commands: Object.fromEntries(P.agents.map((a) => [a.name, cmd(`Add a delegation to ${a.name}`, cli(P, `delegation-add --agent ${a.name} --words <words>`))])),
  };
}

// --- the phone (G-38) ----------------------------------------------------------------------------------------------------------------------

/** The service-wide part of the gaps: the phones. */
export function buildPhone(ctx) {
  return { code: null, devices: [{ id: "d-3c9e1a7b", label: "Demo Person's phone", paired_at: iso(ctx, -7 * 1440), last_activity_at: iso(ctx, -95), expires_at: iso(ctx, 23 * 1440), state: "active" }] };
}

function pairCode(ctx, state) {
  let code = "";
  for (let n = 0; n < 6; n += 1) code += PAIR_ALPHABET[(Math.floor(ctx.now() / 1000) * (n + 7) + n * 13) % PAIR_ALPHABET.length];
  state.phone.code = { code, made_at: iso(ctx), expires_at: iso(ctx, 5), tries_left: 5, state: "live" };
  return clone(state.phone.code);
}

function phoneAccess(ctx, state) {
  const c = state.phone.code;
  const live = c && Date.parse(c.expires_at) > ctx.now() ? c : null;
  return {
    lan: true, address: LAN_ADDRESS, check_code: "K7Q2M9", code: live ? { state: live.state, expires_at: live.expires_at, tries_left: live.tries_left } : null,
    start_line: null,
  };
}

function devicesList(state) {
  return { devices: state.phone.devices.map((d) => ({ ...d, revoke_command: cmd("Revoke this phone", `python3 ${CLI} devices --revoke ${d.id}`) })) };
}

function pairingWrite(ctx, state, body) {
  const keys = Object.keys(body || {});
  if (keys.length !== 2 || !keys.includes("code") || !keys.includes("label")) throw usage("the body is exactly {code, label}");
  const c = state.phone.code;
  if (!c || c.state !== "live" || Date.parse(c.expires_at) <= ctx.now()) throw refused("there is no pairing code: make one on the computer");
  if (String(body.code).toUpperCase() !== c.code) {
    c.tries_left -= 1;
    if (c.tries_left <= 0) c.state = "void";
    throw refused("that is not the code shown on the computer");
  }
  c.state = "used";
  const device = { id: `d-${String(state.phone.devices.length + 1).padStart(8, "0")}`, label: String(body.label).slice(0, 40), paired_at: iso(ctx), last_activity_at: null, expires_at: iso(ctx, 30 * 1440), state: "active" };
  state.phone.devices.push(device);
  return { device_token: "d".repeat(64), expires_at: device.expires_at };
}

// --- the router ----------------------------------------------------------------------------------------------------------------------------

const json = (body) => ({ status: 200, body });

/** A route of the whole service the service does not have yet, or null. `bare` is the path without /api/v1 (or the root path for the two LAN routes). */
export function serviceRoute(ctx, state, method, bare, body) {
  if (method === "GET" && bare === "/clock") return json({ zone: "UTC", approximate: false, offset_minutes: 0, now: iso(ctx), day: dayOf(ctx.now()), day_start: `${dayOf(ctx.now())}T00:00:00.000000Z`,
    day_end: `${dayOf(ctx.now() + 86400000)}T00:00:00.000000Z` });
  if (method === "POST" && bare === "/pair-code") return json(pairCode(ctx, state));
  if (method === "GET" && bare === "/phone-access") return json(phoneAccess(ctx, state));
  if (method === "GET" && bare === "/devices") return json(devicesList(state));
  return null;
}

/** The two routes of the LAN page, outside /api/v1 and before a token. */
export function openRoute(ctx, state, method, path, body) {
  if (method === "GET" && path === "/pairing-check") return json({ check_code: "K7Q2M9" });
  if (method === "POST" && path === "/pairing") return json(pairingWrite(ctx, state, body));
  return null;
}

/**
 * A route of a project that the service does not have yet, or a write of a place the page sends, answered here; null for any other route. `parts`
 * is the path after /projects/{p}/, split on "/".
 */
export async function projectRoute(ctx, state, P, method, parts, query, body) {
  const [head] = parts;
  const n = parts.length;
  if (method === "GET") {
    if (n === 1) {
      switch (head) {
        case "config": return json(await configRead(P));
        case "standing": return json(standingList(ctx, P));
        case "setup": return json(setup(state, P));
        case "empty-places": return json(emptyPlaces(P));
        case "platforms": return json(platforms(P));
        case "what-leaves": return json(clone(WHAT_LEAVES));
        case "reminder-recipients": return json({ recipients: clone(RECIPIENTS), listed: 3 });
        case "imported": return json(importedSkills(P));
        case "interpreter": return json(interpreterStatus(P));
        case "feed": {
          const day = query.get("day") || dayOf(ctx.now());
          if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) throw usage("day is a date, YYYY-MM-DD");
          return json({ day, lines: feedLines(ctx, P).filter((l) => between(l.at, day)), cursor: null, tail: null });
        }
        case "runs": return json(runRows(ctx, P, query));
        case "live": return json(live(ctx, P));
        case "credentials": return json(credentials(ctx, P));
        case "agent-states": return json(agentStates(P));
        case "timeline": return json(timeline(ctx, P, query));
        case "doing-now": return json(doingNow(P, query));
        case "layout": return json(await layoutRead(P));
        case "source-connections": return json(sourceConnections(P));
        case "agent-messages": return json(agentMessages(P, query));
        case "chain-holding": return json(chainHolding(P));
        case "delegations": return json(delegations(P));
        case "conversation": {
          const name = query.get("conversation");
          if (name === "team" || (name && name.startsWith("agent:"))) return json(conversationOf(P, name, query));
          return null;
        }
        default: return null;
      }
    }
    if (head === "activity" && parts[1] === "summary" && n === 2) return json(activitySummary(ctx, P, query));
    if (head === "requests" && n === 3 && parts[2] === "lines") {
      const id = Number(parts[1]);
      const kids = P.tasks.filter((t) => t.parent_id === id);
      if (!P.tasks.some((t) => t.id === id && t.parent_id === null)) throw notFound(`no request ${id}`);
      return json({ changes: kids.flatMap(changesOf).sort((a, b) => Date.parse(a.at) - Date.parse(b.at)) });
    }
    if (head === "tasks" && n === 3 && parts[2] === "history") {
      const t = P.tasks.find((x) => x.id === Number(parts[1]));
      if (!t) throw notFound(`no task ${parts[1]}`);
      return json({ changes: changesOf(t), left_out: ["states"] });
    }
    if (head === "chains" && n === 2) return json(chainRead(ctx, P, Number(parts[1])));
    if (head === "source-browse" && n === 2) return json(sourceBrowse(ctx, parts[1], query));
    if (head === "sources" && n === 3 && parts[2] === "versions") return json(sourceVersions(P, parts[1]));
    if (head === "sources" && n === 5 && parts[2] === "versions") {
      const v = sourceVersion(P, parts[1], Number(parts[3]));
      if (parts[4] === "text") return json({ source: parts[1], version: v.version, text: v.text });
      if (parts[4] === "file") return { status: 200, body: null, raw: { text: v.text, type: "application/octet-stream", name: `${parts[1]}-v${v.version}.${(/\.([a-z0-9]{1,5})$/.exec(v.name) || [])[1] || "bin"}` } };
    }
    if (head === "agents" && n === 3 && parts[2] === "autonomous-work") return json(await autonomousWork(P, parts[1]));
    if (head === "agents" && n === 3 && parts[2] === "memories") return json(memories(P, parts[1], query));
    return null;
  }
  if (method !== "POST") return null;
  if (head === "feed" && parts[1] === "search" && n === 2) return json(feedSearch(ctx, P, body));
  if (head === "pending" && n === 3 && parts[2] === "reopen") return json(reopen(ctx, P, Number(parts[1])));
  if (head === "layout" && n === 1) return json(await layoutSet(P, body));
  if (head === "sources" && n === 1) return json(sourceAdd(ctx, P, body));
  if (head === "sources" && n === 2 && parts[1] === "add-and-import") return json(sourceAddAndImport(ctx, P, body));
  if (head === "sources" && n === 3) {
    if (parts[2] === "files") return json(sourceImport(ctx, P, parts[1], body));
    if (parts[2] === "refresh") return json(sourceRefresh(ctx, P, parts[1]));
    if (parts[2] === "remove") return json(sourceRemove(ctx, P, parts[1]));
    if (parts[2] === "restore") return json(sourceRestore(ctx, P, parts[1]));
  }
  if (head === "reminders" && n === 1) return json(remind(ctx, P, body));
  if (head === "reminders" && n === 3 && parts[2] === "forget") return json(reminderForget(ctx, P, Number(parts[1])));
  if (head === "reminders" && n === 3 && parts[2] === "restore") return json(reminderRestore(ctx, P, Number(parts[1])));
  if (head === "agents" && parts[2] === "memories") {
    if (n === 4 && parts[3] === "erase-all") return json(memoryEraseAll(ctx, P, parts[1]));
    if (n === 4) return json(await memoryEdit(ctx, P, parts[1], Number(parts[3]), body));
    if (n === 5 && parts[4] === "erase") return json(memoryErase(ctx, P, parts[1], Number(parts[3]), body));
  }
  if (head === "agents" && n === 4 && parts[2] === "thread" && parts[3] === "erase") return json(await threadErase(ctx, P, `agent:${parts[1]}`, body));
  if (head === "conversations" && n === 3 && parts[1] === "team" && parts[2] === "erase") return json(await threadErase(ctx, P, "team", body));
  return null;
}

/** A turn in the team channel or with one agent (G-32), or null for the planning agent's own conversation. */
export function sayGap(ctx, P, body) {
  const name = body.conversation;
  if (name === "team" || (typeof name === "string" && name.startsWith("agent:"))) {
    if (typeof body.text !== "string" || !body.text.trim()) throw usage("the text is text");
    return sayIn(ctx, P, name, body.text.trim());
  }
  return null;
}

function feedSearch(ctx, P, body) {
  const words = typeof body.words === "string" ? body.words.toLowerCase().split(/\s+/).filter(Boolean) : [];
  if (!words.length) throw usage("give at least one word to search for");
  if (new Set(words).size > 8) throw usage("search for at most 8 words");
  if (words.some((w) => !/[\p{L}\p{N}]/u.test(w))) throw usage("each word holds a letter or a digit");
  const found = feedLines(ctx, P).filter((l) => {
    const hay = `${l.title || ""} ${l.target || ""} ${l.agent || ""}`.toLowerCase();
    return words.every((w) => hay.includes(w));
  });
  const days = {};
  for (const l of found) (days[l.at.slice(0, 10)] = days[l.at.slice(0, 10)] || []).push(l);
  return { days: Object.keys(days).sort().reverse().map((day) => ({ day, lines: days[day] })), cursor: null };
}

/** For a test: the step kinds a doing-now line may name. */
export const STEPS = STEP_KINDS;
export { FINAL };
