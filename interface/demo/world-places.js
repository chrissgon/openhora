// The places of the demo world (package D-1): the agents' profiles, the project's sources and its reminders, as the service answers
// `profile`, `sources` and `reminders` (the rows are filled from the fixtures, so the keys are the operations' own), and the writes of the
// profile the page sends, applied as runtime/ops_profiles.py applies them: a profile is written only over the text whose hash the page read,
// and a proposal is accepted or rejected only by the hash of the exact text the page drew. What the demo cannot do (import a file, set a
// reminder the messaging bridge would send) is refused with the service's own shape. Nothing here reaches the network.

import { F } from "./fixtures.js";
import { PACK_SKILLS } from "./content.js";
import { clone, fill, notInDemo, refused, sha256Hex, usage } from "./util.js";

const WORDS = F.writes;
const CAP = 2000;                                        // runtime/profiles.py CAP
const AGENT_KEY = /^[a-z0-9]+(-[a-z0-9]+)*$/;            // a profile's file is named after the agent's key
const BASE = /^([0-9a-f]{64}|none)$/;
const PLATFORM = "telegram";
const FOR = "staff on telegram";
const ZONE = "UTC";

const iso = (ctx, minutes = 0) => new Date(ctx.now() + minutes * 60000).toISOString();
/** A moment as the reminders' answer writes it: "YYYY-MM-DD HH:MM", in the zone (UTC here). */
const clock = (ms) => new Date(ms).toISOString().slice(0, 16).replace("T", " ");
const pathOf = (agent) => `docs/workbench/agents/${agent}.md`;
/** Characters as the runtime counts them: code points. */
const length = (text) => [...text].length;

/** The name a profile gives its agent: its first line that is not blank, when it is `# <name>` (runtime/profiles.py display_name). */
export function displayName(text) {
  const first = text.split("\n").find((line) => line.trim());
  const found = first ? /^# (.+)$/.exec(first.trimEnd()) : null;
  return found ? found[1].trim().slice(0, 80) || null : null;
}

/** A text as the profile file holds it: line ends \n and one final newline; a blank text is an empty file (runtime/ops_profiles.py _clean). */
function cleaned(text) {
  const plain = text.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  return plain.trim() ? plain.replace(/\n+$/, "") + "\n" : "";
}

/** The rows of a CSV text as the catalog sums them up: each column with up to three distinct values, and the number of rows (runtime/sources.py). */
function summary(text) {
  const [head, ...rows] = text.trim().split("\n").map((line) => line.split(","));
  return {
    columns: head.map((name, n) => ({ name, samples: [...new Set(rows.map((r) => r[n]).filter(Boolean))].slice(0, 3) })),
    rows: rows.length,
  };
}

/** The state the places start from, for one project: its profiles (with their hashes), the proposal open on one, its sources and its reminders. */
export async function buildPlaces(ctx, P, spec) {
  P.profiles = {};
  for (const [agent, text] of Object.entries(spec.profiles || {})) P.profiles[agent] = { text };
  P.proposals = {};
  for (const [agent, proposal] of Object.entries(spec.proposals || {})) {
    const base = P.profiles[agent] ? await sha256Hex(P.profiles[agent].text) : "none";
    P.proposals[agent] = { text: proposal.text, sha256: await sha256Hex(proposal.text), base_sha256: base, by: proposal.by, at: iso(ctx, -proposal.ago) };
  }
  P.sources = (spec.sources || []).map((s) => ({ id: s.id, origin: s.origin, description: s.description, text: s.text, at: iso(ctx, -s.ago), updated: iso(ctx, -s.ago) }));
  P.reminders = (spec.reminders || []).map((r) => ({ id: r.id, due: ctx.now() + r.in * 60000, status: r.status, why: r.why || null, text: r.text }));
}

// --- the profiles --------------------------------------------------------------------------------------------------------

/** The agent's row, after checking that its key may name a profile and that the project has it (runtime/ops_profiles.py _agent). */
function agentOf(P, agent) {
  if (typeof agent !== "string" || !AGENT_KEY.test(agent) || agent.length > 64) {
    throw usage(`an agent's profile is a file named after its key, and ${JSON.stringify(agent)} is not one: lower-case letters, digits and single hyphens, at most 64 characters`);
  }
  const row = P.agents.find((a) => a.name === agent);
  if (!row) throw usage(`no area agent is named ${agent} in the configuration (area_agents)`);
  return row;
}

/** The hash of the profile as it is now, or "none" when there is no file. */
async function current(P, agent) {
  return P.profiles[agent] ? sha256Hex(P.profiles[agent].text) : "none";
}

async function written(P, agent, text) {
  P.profiles[agent] = { text };
  return { agent, path: pathOf(agent), sha256: await sha256Hex(text), characters: length(text), cap: CAP, written: true };
}

/** GET /projects/{p}/agents/{name}/profile. */
export async function profile(P, agent) {
  const row = agentOf(P, agent);
  const kept = P.profiles[agent];
  const text = kept ? kept.text : "";
  const open = P.proposals[agent];
  const colleagues = P.agents.filter((a) => a.name !== agent && a.enabled).map((a) => a.name).sort()
    .map((name) => ({ agent: name, display_name: P.profiles[name] ? displayName(P.profiles[name].text) : null }));
  return fill(F.profile, {
    agent, path: pathOf(agent), present: Boolean(kept), sha256: kept ? await sha256Hex(text) : null, characters: length(text), cap: CAP, problem: null, text,
    display_name: kept ? displayName(text) : null,
    added: { area: null, skills: (PACK_SKILLS[row.pack] || []).slice(), colleagues },
    proposal: open ? fill(F.profile.proposal, { agent, at: open.at, base_sha256: open.base_sha256, by: open.by, sha256: open.sha256, text: open.text, v: 1, characters: length(open.text) }) : null,
    // the runtime's starting text for a profile that is not there (runtime/phrases_parts/ac1.en.json PROFILE_TEMPLATE)
    template: kept ? null : `# ${agent}\n\n## Role\nOne sentence: what this agent does for the project.\n\n## How it speaks\nThe tone, the length of its replies, the words it prefers.\n\n## Never\nWhat it must never do or say.\n\n## Appearance\nHow the office draws it.\n`,
  });
}

/** POST /projects/{p}/agents/{name}/profile: the whole text, over the profile whose hash the page read (`base_sha256`, or none for no file). */
export async function profileSet(P, agent, body) {
  agentOf(P, agent);
  if (typeof body.text !== "string") throw usage("the text is text");
  const base = String(body.base_sha256 || "").trim().toLowerCase();
  if (!BASE.test(base)) throw usage("base_sha256 is the sha256 of the file you read, or the word none for a file that was not there");
  const text = cleaned(body.text);
  if (length(text) > CAP) throw usage(`the profile of ${agent} is too long (${length(text).toLocaleString("en")} of ${CAP.toLocaleString("en")} characters): shorten or fix ${pathOf(agent)}`);
  const now = await current(P, agent);
  if (now !== base) throw refused(`${pathOf(agent)} changed since you read it (its sha256 is now ${now}, not ${base}): read it again and repeat the change; nothing was written`);
  return fill(WORDS["profile-set"], await written(P, agent, text));
}

/** The open proposal named by the hash of the text the page drew; refused otherwise (runtime/ops_profiles.py _open). */
function openProposal(P, agent, sha256) {
  agentOf(P, agent);
  const found = P.proposals[agent];
  if (!found) throw refused(`there is no proposal for the profile of ${agent}`);
  if (found.sha256 !== String(sha256 || "").trim().toLowerCase()) {
    throw refused(`the proposal for ${agent} changed since you read it (its sha256 is now ${found.sha256}): read it again; nothing was written`);
  }
  return found;
}

/** POST /projects/{p}/agents/{name}/profile/accept: the open proposal is written whole, only over the profile it was proposed against. */
export async function profileAccept(P, agent, body) {
  const found = openProposal(P, agent, body.sha256);
  if ((await current(P, agent)) !== found.base_sha256) {
    throw refused(`the profile of ${agent} changed after this proposal was made: read both again; nothing was written and the proposal is kept`);
  }
  const out = await written(P, agent, found.text);
  delete P.proposals[agent];
  return fill(WORDS["profile-accept"], { ...out, accepted: found.sha256, by: found.by });
}

/** POST /projects/{p}/agents/{name}/profile/reject: the open proposal is dropped; the profile is not touched. */
export function profileReject(P, agent, body) {
  const found = openProposal(P, agent, body.sha256);
  delete P.proposals[agent];
  return fill(WORDS["profile-reject"], { agent, rejected: found.sha256 });
}

// --- the sources ---------------------------------------------------------------------------------------------------------

function sourceRow(s) {
  const template = F.sources.sources[0];
  const bytes = new TextEncoder().encode(s.text).length;
  const sheet = { ...clone(template.catalog.sheets[0]), ...summary(s.text), more_columns: 0, name: "data" };
  return fill(template, {
    id: s.id, type: "file", origin: s.origin, description: s.description, version: 1, versions: 1, by: "runtime", label: template.label,      // the word the operation gives a version made from a file
    catalog: fill(template.catalog, { converted_bytes: bytes, date: s.at, kind: "csv", name: s.origin, original_bytes: bytes, sheets: [sheet], type: "file", warnings: [] }),
    hidden_text: null, status: "ok",
  });
}

/** GET /projects/{p}/sources. */
export function sources(P) {
  return fill(F.sources, { sources: P.sources.map(sourceRow), folder: `/home/demo/sources/${P.name}`, caps: clone(F.sources.caps) });
}

/** POST /projects/{p}/sources/{name}/description: the person's description of a source; an empty one clears it. */
export function sourceDescribe(ctx, P, id, body) {
  const s = P.sources.find((x) => x.id === id);
  if (!s) throw refused(`there is no source ${id}: register it first (source-add), or import a file or a page under that id`);
  s.description = typeof body.description === "string" && body.description.trim() ? body.description.trim() : null;
  s.updated = iso(ctx);
  return fill(WORDS["source-describe"], {
    source: fill(WORDS["source-describe"].source, { id: s.id, type: "file", origin: s.origin, description: s.description, created_at: s.at, updated_at: s.updated }),
  });
}

// --- the reminders -------------------------------------------------------------------------------------------------------

function shown(r, template) {
  const fields = { id: r.id, due: clock(r.due), zone: ZONE, status: r.status, platform: PLATFORM, for: FOR, created_by: "page", text: r.text };
  return fill(template, "why" in template ? { ...fields, why: r.why } : fields);
}

/** GET /projects/{p}/reminders: the ones that wait, soonest first, and the ones that went unsent, newest first. */
export function reminders(ctx, P) {
  const waiting = P.reminders.filter((r) => r.status === "open" || r.status === "sending").sort((a, b) => a.due - b.due || a.id - b.id);
  const gone = P.reminders.filter((r) => r.status === "missed" || r.status === "dropped").sort((a, b) => b.due - a.due || b.id - a.id);
  return fill(F.reminders, {
    now: clock(ctx.now()), zone: ZONE, open: waiting.map((r) => shown(r, F.reminders.open[0])), not_sent: gone.map((r) => shown(r, F.reminders.not_sent[0])),
    limits: clone(F.reminders.limits),
  });
}

/** What the places' routes refuse in the demo: nothing is imported, read again or sent from here. */
export const REFUSED = Object.freeze({
  propose: () => notInDemo("Proposing a change to a profile"),
  sourceAdd: () => notInDemo("Adding a source"),
  sourceImport: () => notInDemo("Importing a file into a source"),
  sourceRefresh: () => notInDemo("Reading a source again"),
  remind: () => notInDemo("Setting a reminder"),
  reminderForget: () => notInDemo("Forgetting a reminder"),
  reminderRestore: () => notInDemo("Bringing a reminder back"),
});
