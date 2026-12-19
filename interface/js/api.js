// The client of the local service (runtime/service.py): one function per route of its ROUTES table, named after the
// operation. Each sends the token as "Authorization: Bearer" (one exception, tokenFile: the read of the token file's path, before the page
// has a token, sends none), a POST sends "Content-Type: application/json" (the recording's upload sends its own type), and
// only a route that takes a query (progress, conversation, costs, artifact, artifact/raw) is sent one. An error body {error, message} becomes an ApiError with
// the status and the word. A route whose operation calls a model or a platform answers 202 with a job: the function
// returns that job and pollJob(job.job, every) asks for it again until it is done or failed. The token is read from
// token.js for each request and appears nowhere else here. One POST sends bytes (the recording of a new video, as the body with its own type) and two GETs answer bytes
// (an image of a project or the still of a recording, as a Blob; the delivered video, as {blob, name}), all through the same `send`, so the token still travels only as the bearer header. `send` is the one place a request leaves the client, and it
// hands the request to transport.js (the page's single network call).

import { getToken } from "./token.js";
import { transport } from "./transport.js";

const PREFIX = "/api/v1";
const TOKEN_FILE = "/token-file";   // the one path outside PREFIX: it needs no token, so the page can show where the token file is before it has one

// The words the service gives an error (runtime/service.py WORDS), by status, for a body that carries none.
const WORD_OF_STATUS = {
  400: "usage", 401: "token", 403: "host", 404: "not_found", 405: "method", 409: "refused", 411: "length",
  412: "not_configured", 413: "too_large", 415: "content_type", 500: "internal", 503: "stopping",
};

/** An answer the service refused, or a request that did not get one (status 0, word "network"). */
export class ApiError extends Error {
  constructor(status, word, message, next = null) {
    super(message || word);
    this.name = "ApiError";
    this.status = status;
    this.word = word;
    this.next = next;      // the terminal command that gets past the refusal, as the service gave it (the 412: accept-config), or null
  }

  /** 409 busy: a job that calls a model is already running for this project. */
  get busy() { return this.status === 409 && this.word === "busy"; }

  /** 409 refused: the operation refused (a rule of the work, not a malformed request). */
  get refused() { return this.status === 409 && this.word === "refused"; }

  /** 412: the project's configuration is not accepted yet (the terminal's accept-config does that). */
  get notConfigured() { return this.status === 412; }

  /** 401: the token is missing or is not the service's current one. */
  get unauthorized() { return this.status === 401; }

  /** 400: the request is malformed. */
  get usage() { return this.status === 400; }
}

let authFailure = null;

/** Register the one function called when the service answers 401 (the page then asks for the token again). */
export function onAuthFailure(fn) {
  authFailure = fn;
}

let writeHook = null;

/**
 * Register the one function called after the service answered a POST, whatever it answered ({method, path, status}): a
 * write the page sent may have changed what every screen shows, so the page reloads at once. It is not called for a request
 * that got no answer, nor for a GET.
 */
export function onWrite(fn) {
  writeHook = fn;
}

const enc = (part) => encodeURIComponent(String(part));

async function send(method, path, options = {}) {
  const open = options.open === true;   // the unauthenticated read below: no bearer header, and no token needed
  const token = getToken();
  if (!token && !open) {
    if (authFailure) authFailure();
    throw new ApiError(401, "token", "There is no token yet.");
  }
  let url = (open ? "" : PREFIX) + path;
  if (options.query) {
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(options.query)) {
      if (value !== undefined && value !== null) query.append(key, String(value));
    }
    const text = query.toString();
    if (text) url += "?" + text;
  }
  const headers = { Accept: options.raw ? "image/*" : "application/json" };
  if (typeof options.accept === "string" && options.accept) headers.Accept = options.accept;
  if (!open) headers.Authorization = `Bearer ${token}`;
  const init = {
    method, headers, credentials: "omit", cache: "no-store", redirect: "error", mode: "same-origin",
    // "same-origin", never "no-referrer": under no-referrer a browser that follows the Fetch spec (Safari, so a phone) serialises the
    // Origin of a POST as `null`, which the service refuses. Same-origin keeps the real Origin and sends a referrer to this service alone.
    referrerPolicy: "same-origin", signal: options.signal,
  };
  if (method === "POST" && options.bytes) {
    headers["Content-Type"] = options.type;
    init.body = options.bytes;
  } else if (method === "POST") {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(options.body || {});
  }
  let response;
  try {
    response = await transport(url, init);
  } catch (e) {
    if (e && e.name === "AbortError") throw e;
    throw new ApiError(0, "network", "The service could not be reached. Is it still running?");
  }
  // A route marked `raw` answers bytes: read them as a Blob on success; a refusal is JSON as everywhere else.
  if (options.raw && response.ok) {
    try {
      const blob = await response.blob();
      if (!options.named) return blob;
      const found = /^attachment; filename="(video-[0-9a-f]{12}\.mp4)"$/.exec((response.headers && response.headers.get && response.headers.get("Content-Disposition")) || "");
      return { blob, name: found ? found[1] : "video.mp4" };     // the page never uses another name than the one the service gives
    } catch (e) {
      throw new ApiError(response.status, "internal", "The service answered with bytes this page could not read.");
    }
  }
  let data = null;
  try {
    data = await response.json();
  } catch (e) {
    data = null;
  }
  if (method === "POST" && writeHook) {
    try {
      writeHook({ method, path, status: response.status });
    } catch (e) {
      // the hook is the page's; a failure there never changes what the caller gets
    }
  }
  if (!response.ok) {
    const word = (data && typeof data.error === "string" && data.error) || WORD_OF_STATUS[response.status] || "internal";
    const message = (data && typeof data.message === "string" && data.message) || word;
    const next = data && typeof data.next === "string" && data.next ? data.next : null;
    const failure = new ApiError(response.status, word, message, next);
    if (failure.unauthorized && authFailure && !open) authFailure();
    throw failure;
  }
  if (data === null || typeof data !== "object") throw new ApiError(response.status, "internal", "The service answered with something that is not JSON.");
  return data;
}

/**
 * GET /token-file, before the page holds a token: {token_file, commands: {macos, linux, powershell}}, the absolute path of the token
 * file and the commands, built by the service, that read it; both null when the path has no safe command. It is sent with no bearer
 * header (even when a token is held) and a 404 means an older service. It never carries the token.
 */
export function tokenFile(options = {}) {
  return send("GET", TOKEN_FILE, { signal: options.signal, open: true });
}

// --- the routes, in the order of ROUTES --------------------------------------------------------------------------
// A function marked (job) answers 202: it returns the job {job, op, project, state, result, error, started_at,
// ended_at}; hand job.job to pollJob. The other functions return what the operation returned.

/** GET /projects: {projects: [{id, name, config: {sha256, accepted}, message?, open_pending?, running_task?, running_tasks?, routing_request?}]}; `running_tasks` are the numbers of the tasks that run, `running_task` the lowest. */
export function projects(options) {
  return send("GET", "/projects", options);
}

/** GET /projects/{p}/version: {version, changed_at}, a number that grows on every write to the project's store. */
export function version(p, options) {
  return send("GET", `/projects/${enc(p)}/version`, options);
}

/** GET /versions: {versions: {<project id>: {version, changed_at} | {error}}}, the same for every project in one request. */
export function versions(options) {
  return send("GET", "/versions", options);
}

/** GET /projects/{p}/status: the requests with their tasks, the open decisions, the documents. */
export function status(p, options) {
  return send("GET", `/projects/${enc(p)}/status`, options);
}

/** GET /projects/{p}/pending: the open decisions, each with the actions it takes. */
export function pending(p, options) {
  return send("GET", `/projects/${enc(p)}/pending`, options);
}

/** GET /projects/{p}/pending/{id}: one decision with its body and payload. */
export function pendingItem(p, id, options) {
  return send("GET", `/projects/${enc(p)}/pending/${enc(id)}`, options);
}

/** POST /projects/{p}/pending/{id}/answer: {text, with_comments?}. */
export function answer(p, id, text, { withComments, signal } = {}) {
  return send("POST", `/projects/${enc(p)}/pending/${enc(id)}/answer`, { body: { text, with_comments: withComments }, signal });
}

/** POST /projects/{p}/pending/{id}/release (job). */
export function release(p, id, options) {
  return send("POST", `/projects/${enc(p)}/pending/${enc(id)}/release`, options);
}

/**
 * POST /projects/{p}/pending/{id}/approve (job): {sha256, go_ahead?}, the hash of the content the page showed and, for a plan,
 * the keys of the tasks the person told to go ahead (a JSON list: their derived waits are dropped). `goAhead` left out or empty sends no list.
 */
export function approve(p, id, sha256, options = {}) {
  const goAhead = Array.isArray(options.goAhead) && options.goAhead.length ? options.goAhead : undefined;
  return send("POST", `/projects/${enc(p)}/pending/${enc(id)}/approve`, { body: { sha256, go_ahead: goAhead }, signal: options.signal });
}

/** POST /projects/{p}/pending/{id}/reject: {note?}. */
export function reject(p, id, note, options = {}) {
  return send("POST", `/projects/${enc(p)}/pending/${enc(id)}/reject`, { body: { note }, signal: options.signal });
}

/** GET /projects/{p}/flows: the flows, the checkout's and the project's, each with its origin, parameters, step kinds and flow check. */
export function flows(p, options) {
  return send("GET", `/projects/${enc(p)}/flows`, options);
}

/** GET /projects/{p}/flows/{name}/check: the flow check of one flow ({ok, findings, next}). */
export function flowCheck(p, name, options) {
  return send("GET", `/projects/${enc(p)}/flows/${enc(name)}/check`, options);
}

/**
 * POST /projects/{p}/flows: {name, pending_id?, flow?, title?, split?, replace?}: save an approved plan (`pendingId`) or a flow already there
 * (`flow`) as the project flow `name`. The service runs the flow check first and refuses (409, the sentence) a flow it does not pass,
 * unless `split` asks for the split the code makes.
 */
export function flowSave(p, { name, pendingId, flow, title, split, replace, signal } = {}) {
  return send("POST", `/projects/${enc(p)}/flows`, { body: { name, pending_id: pendingId, flow, title, split, replace }, signal });
}

/** GET /projects/{p}/routines[?routine_id=n]: the routines (a flow started by a schedule); with an id, one with its fires and what approving it needs. */
export function routines(p, { id, signal } = {}) {
  return send("GET", `/projects/${enc(p)}/routines`, { query: id === undefined ? undefined : { routine_id: id }, signal });
}

/**
 * POST /projects/{p}/routines: create a routine as a draft. fields: {name, flow, params (a list of "name=value"), every ("day", "week" or "minutes"), at, weekday, minutes,
 * model, providers (a list), window_seconds, consent, warning_sha256}. It fires nothing until it is approved by the hash of its content.
 */
export function routineCreate(p, fields = {}, options = {}) {
  return send("POST", `/projects/${enc(p)}/routines`, { body: fields, signal: options.signal });
}

/** POST /projects/{p}/routines/{id}/change: the same fields as routineCreate (without the name); the approval is cleared. */
export function routineChange(p, id, fields = {}, options = {}) {
  return send("POST", `/projects/${enc(p)}/routines/${enc(id)}/change`, { body: fields, signal: options.signal });
}

/** POST /projects/{p}/routines/{id}/approve: {sha256?}; without the hash the preview, with it the approval of exactly that content. */
export function routineApprove(p, id, sha256, options = {}) {
  return send("POST", `/projects/${enc(p)}/routines/${enc(id)}/approve`, { body: { sha256 }, signal: options.signal });
}

/** POST /projects/{p}/routines/{id}/pause. */
export function routinePause(p, id, options = {}) {
  return send("POST", `/projects/${enc(p)}/routines/${enc(id)}/pause`, { signal: options.signal });
}

/** POST /projects/{p}/routines/{id}/resume. */
export function routineResume(p, id, options = {}) {
  return send("POST", `/projects/${enc(p)}/routines/${enc(id)}/resume`, { signal: options.signal });
}

/** POST /projects/{p}/routines/{id}/cancel. */
export function routineCancel(p, id, options = {}) {
  return send("POST", `/projects/${enc(p)}/routines/${enc(id)}/cancel`, { signal: options.signal });
}

/**
 * GET /projects/{p}/instructions: the project's standing instructions (docs/workbench/instructions.md, which only the person writes): {path, present, sha256,
 * characters, cap, problem, text}. `sha256` is null while the file is not there; `problem` is the sentence that would stop a run, or null.
 */
export function instructions(p, options = {}) {
  return send("GET", `/projects/${enc(p)}/instructions`, { signal: options.signal });
}

/**
 * POST /projects/{p}/instructions: replace the whole text of the instructions. `baseSha256` is the sha256 of the file as it was read (the word `none` when
 * there was none): a file changed since is never overwritten, and the refusal (409) names its current hash.
 */
export function instructionsSet(p, text, baseSha256, options = {}) {
  return send("POST", `/projects/${enc(p)}/instructions`, { body: { text, base_sha256: baseSha256 }, signal: options.signal });
}

/** POST /projects/{p}/instructions/add: append one line `- <line>`; `baseSha256` as for instructionsSet (a proposal carries the one it was made against). */
export function instructionsAdd(p, line, baseSha256, options = {}) {
  return send("POST", `/projects/${enc(p)}/instructions/add`, { body: { line, base_sha256: baseSha256 }, signal: options.signal });
}

/**
 * GET /projects/{p}/agents/{name}/profile: an agent's profile (docs/workbench/agents/<name>.md, written only by the person): {agent, path, present, sha256,
 * characters, cap, problem, text, display_name, added: {area, skills, colleagues}, proposal, template}. `sha256` is null while the file is not there;
 * `proposal` is the open change an agent proposed ({sha256, base_sha256, by, at, text, characters}), {problem}, or null; `template` is the starting text, only
 * for a file that is not there.
 */
export function profile(p, name, options = {}) {
  return send("GET", `/projects/${enc(p)}/agents/${enc(name)}/profile`, { signal: options.signal });
}

/**
 * POST /projects/{p}/agents/{name}/profile: replace the whole text of the profile. `baseSha256` is the `sha256` of the profile answer that drew the text (the
 * word `none` for a file that was not there): a file changed since is never overwritten, and the refusal (409) names its current hash.
 */
export function profileSet(p, name, text, baseSha256, options = {}) {
  return send("POST", `/projects/${enc(p)}/agents/${enc(name)}/profile`, { body: { text, base_sha256: baseSha256 }, signal: options.signal });
}

/** POST /projects/{p}/agents/{name}/profile/accept: write the open proposal, named by the `proposal.sha256` of the profile answer that drew it. */
export function profileAccept(p, name, sha256, options = {}) {
  return send("POST", `/projects/${enc(p)}/agents/${enc(name)}/profile/accept`, { body: { sha256 }, signal: options.signal });
}

/** POST /projects/{p}/agents/{name}/profile/reject: drop the open proposal, named by the `proposal.sha256` of the profile answer that drew it; the profile is not touched. */
export function profileReject(p, name, sha256, options = {}) {
  return send("POST", `/projects/${enc(p)}/agents/${enc(name)}/profile/reject`, { body: { sha256 }, signal: options.signal });
}

/**
 * GET /projects/{p}/sources: the catalog of the project's sources: {sources: [{id, type, origin, description, version, versions, by, label, catalog, hidden_text,
 * status}], folder, caps}; `status` is ok, changed (its files changed outside the runtime), missing or empty.
 */
export function sources(p, options = {}) {
  return send("GET", `/projects/${enc(p)}/sources`, { signal: options.signal });
}

/**
 * POST /projects/{p}/sources: register a source, {source_id, source_type, origin, description?}: its id, its type (the page registers a `file`; a OneDrive, mail
 * or calendar source is registered in the terminal alone), the file's name or the page's address, and the person's description. Nothing is imported.
 */
export function sourceAdd(p, id, type, origin, { description, signal } = {}) {
  return send("POST", `/projects/${enc(p)}/sources`, { body: { source_id: id, source_type: type, origin, description }, signal });
}

/**
 * POST /projects/{p}/sources/{name}/files: import a version of a source from a file the person chose, {name, content_base64} (the file's plain name and its bytes
 * in base64): converted, scanned and kept as a new immutable version. The service writes the bytes to a file of its own; the request never names a path.
 */
export function sourceImport(p, id, name, contentBase64, options = {}) {
  return send("POST", `/projects/${enc(p)}/sources/${enc(id)}/files`, { body: { name, content_base64: contentBase64 }, signal: options.signal });
}

/**
 * POST /projects/{p}/sources/{name}/refresh, with no body: read the source again (its page, its Drive or OneDrive file, its window) or, for a file source, check
 * its files against the recorded hashes and keep a changed one as a version labelled as the person's: {refreshed, changed, version, ...}.
 */
export function sourceRefresh(p, id, options = {}) {
  return send("POST", `/projects/${enc(p)}/sources/${enc(id)}/refresh`, { signal: options.signal });
}

/** POST /projects/{p}/sources/{name}/description: {description}, the person's description of the source; an empty one clears it. */
export function sourceDescribe(p, id, description, options = {}) {
  return send("POST", `/projects/${enc(p)}/sources/${enc(id)}/description`, { body: { description }, signal: options.signal });
}

/**
 * GET /projects/{p}/attachments: the files people sent through a messaging app: {held: [{id, platform, profile, name, kind, bytes, target, label, status, created_at,
 * expires_at}] (oldest first), recent: [the latest decisions, newest first], today: {files, bytes}, limits}. A row never carries who sent it. Refused (409) while the page's policy does not list
 * `add-sources`.
 */
export function attachments(p, options = {}) {
  return send("GET", `/projects/${enc(p)}/attachments`, { signal: options.signal });
}

/** POST /projects/{p}/attachments/{id}/add: add a held file as a source (or the next version of the source it names): {added, imported, source, version, warnings, reply}. */
export function attachmentAdd(p, id, options = {}) {
  return send("POST", `/projects/${enc(p)}/attachments/${enc(id)}/add`, { signal: options.signal });
}

/** POST /projects/{p}/attachments/{id}/discard: delete a held file without adding it. */
export function attachmentDiscard(p, id, options = {}) {
  return send("POST", `/projects/${enc(p)}/attachments/${enc(id)}/discard`, { signal: options.signal });
}

/**
 * GET /projects/{p}/reminders: {now, zone, open: [the reminders that wait, soonest first], not_sent: [the ones missed or dropped in the last days, newest first],
 * limits}; a reminder is {id, due, zone, status, platform, for, created_by, why?, text}, `for` naming the sender's profile and platform, never the sender's id.
 */
export function reminders(p, options = {}) {
  return send("GET", `/projects/${enc(p)}/reminders`, { signal: options.signal });
}

/**
 * POST /projects/{p}/reminders: {when, text, to}: a line of the person's own words that the messaging bridge sends once, at `when` (HH:MM, YYYY-MM-DD HH:MM or
 * in <n>m|h|d), to `to`, a listed sender (platform:id) that holds the group reminders: {reminder, reply, human}.
 */
export function remind(p, when, text, { to, signal } = {}) {
  return send("POST", `/projects/${enc(p)}/reminders`, { body: { when, text, to }, signal });
}

/** POST /projects/{p}/reminders/{id}/forget: cancel a reminder that waits; one being sent or ended is not changed. */
export function reminderForget(p, id, options = {}) {
  return send("POST", `/projects/${enc(p)}/reminders/${enc(id)}/forget`, { signal: options.signal });
}

/** POST /projects/{p}/reminders/{id}/restore: bring back a reminder cancelled a moment ago, as a new one with the same words, time and chat ({none: true} when there is none). */
export function reminderRestore(p, id, options = {}) {
  return send("POST", `/projects/${enc(p)}/reminders/${enc(id)}/restore`, { signal: options.signal });
}

/** POST /projects/{p}/requests: {text, flow?, title?, after?, model?, language?};`after` is the number of the request this one runs after, `model` a model id of the gate file or "auto", `language` a tag such as en or pt-BR (absent: the project's setting). */
export function request(p, text, { flow, title, after, model, language, signal } = {}) {
  return send("POST", `/projects/${enc(p)}/requests`, { body: { text, flow, title, after, model, language }, signal });
}

/** POST /projects/{p}/requests/{id}/route (job): {flow?, params?}; `params` is a list of "name=value" for the flow's parameters. */
export function route(p, id, { flow, params, signal } = {}) {
  return send("POST", `/projects/${enc(p)}/requests/${enc(id)}/route`, { body: { flow, params: Array.isArray(params) && params.length ? params : undefined }, signal });
}

/** POST /projects/{p}/requests/{id}/files: hand a file over for a request that waits for its plan, {name, content_base64}; a flow's file parameter names it. */
export function stageFile(p, id, name, contentBase64, options = {}) {
  return send("POST", `/projects/${enc(p)}/requests/${enc(id)}/files`, { body: { name, content_base64: contentBase64 }, signal: options.signal });
}

/** POST /projects/{p}/requests/{id}/cancel. */
export function cancel(p, id, options) {
  return send("POST", `/projects/${enc(p)}/requests/${enc(id)}/cancel`, options);
}

/** POST /projects/{p}/tasks/{id}/stop: stop one running task; its run is cancelled (what it used so far is spent) and the task is blocked, for `retry`. */
export function stopTask(p, id, options) {
  return send("POST", `/projects/${enc(p)}/tasks/${enc(id)}/stop`, options);
}

/** GET /projects/{p}/tasks/{id}: the task, its runs and its decisions. */
export function task(p, id, options) {
  return send("GET", `/projects/${enc(p)}/tasks/${enc(id)}`, options);
}

/** POST /projects/{p}/tasks/{id}/retry. */
export function retry(p, id, options) {
  return send("POST", `/projects/${enc(p)}/tasks/${enc(id)}/retry`, options);
}

/** POST /projects/{p}/tasks/{id}/go-ahead: {drop_after?}; ends the derived waits of a task already created (with `dropAfter`, its `after` wait instead). */
export function goAhead(p, id, { dropAfter, signal } = {}) {
  return send("POST", `/projects/${enc(p)}/tasks/${enc(id)}/go-ahead`, { body: { drop_after: dropAfter ? true : undefined }, signal });
}

/** POST /projects/{p}/tasks/{id}/files: hand a file to a task, {name, content_base64}. */
export function handOver(p, id, name, contentBase64, options = {}) {
  return send("POST", `/projects/${enc(p)}/tasks/${enc(id)}/files`, { body: { name, content_base64: contentBase64 }, signal: options.signal });
}

/** POST /projects/{p}/runs/{id}/verdict: {word}. */
export function verdict(p, id, word, options = {}) {
  return send("POST", `/projects/${enc(p)}/runs/${enc(id)}/verdict`, { body: { word }, signal: options.signal });
}

/** POST /projects/{p}/agents/{name}/mode: {mode}. Every route of an unaccepted project answers 412 first. */
export function setMode(p, name, mode, options = {}) {
  return send("POST", `/projects/${enc(p)}/agents/${enc(name)}/mode`, { body: { mode }, signal: options.signal });
}

/** POST /projects/{p}/agents/{name}/model: {model}; a model id, "auto" or "default". Fixing a model on an agent in an autonomous mode is the person's consent and is given in the terminal. */
export function setModel(p, name, model, options = {}) {
  return send("POST", `/projects/${enc(p)}/agents/${enc(name)}/model`, { body: { model }, signal: options.signal });
}

/**
 * POST /projects/{p}/agents/{name}/consent: {model, mode, config_sha256, warning_sha256}. The person's consent for an agent in an autonomous mode, given on the page
 * (decision D38): the model and the mode the consent names, the hash of the configuration the page read (`agents.config_sha256`) and the sha256 of the warning text
 * it showed, so that the service can check it was the exact text. The service records that consent only.
 */
export function giveConsent(p, name, fields, options = {}) {
  const { model, mode, config_sha256, warning_sha256 } = fields || {};
  return send("POST", `/projects/${enc(p)}/agents/${enc(name)}/consent`, { body: { model, mode, config_sha256, warning_sha256 }, signal: options.signal });
}

/** GET /projects/{p}/progress?since=: the only route that takes a query. */
export function progress(p, { since, signal } = {}) {
  return send("GET", `/projects/${enc(p)}/progress`, { query: { since }, signal });
}

/** GET /projects/{p}/agents: {agents: [{name, pack, enabled, mode, acting_mode, max_runs_per_day, max_usd_per_day, runs_today (runs on a subscription or free credential), usd_today (spend of runs on a metered one), billing, caps_in_use: {runs, spend}, queued, ...}]}. */
export function agents(p, options) {
  return send("GET", `/projects/${enc(p)}/agents`, options);
}

/** GET /projects/{p}/conversation?after=&conversation=: {conversation, messages: [{id, role, text, ...}]}, oldest first. */
export function conversation(p, { after, conversation: name, signal } = {}) {
  return send("GET", `/projects/${enc(p)}/conversation`, { query: { after, conversation: name }, signal });
}

/** GET /projects/{p}/skills: the skills in scope with their proof on each model, and the two checks of the proof. */
export function skills(p, options) {
  return send("GET", `/projects/${enc(p)}/skills`, options);
}

/** GET /projects/{p}/costs?since=: {since, rows, caps}; since is a day, YYYY-MM-DD. */
export function costs(p, { since, signal } = {}) {
  return send("GET", `/projects/${enc(p)}/costs`, { query: { since }, signal });
}

/** GET /projects/{p}/connections: the providers, the secrets found (never a value), the image. */
export function connections(p, options) {
  return send("GET", `/projects/${enc(p)}/connections`, options);
}

/** GET /projects/{p}/artifacts: {artifacts: [{path, owner, size, modified_at, bound}], truncated}. */
export function artifacts(p, options) {
  return send("GET", `/projects/${enc(p)}/artifacts`, options);
}

/** GET /projects/{p}/artifact?path=: {path, text, size, modified_at} of one file under docs/ (at most 512 bytes of path). */
export function artifact(p, path, { signal } = {}) {
  return send("GET", `/projects/${enc(p)}/artifact`, { query: { path }, signal });
}

/** GET /projects/{p}/artifact/raw?path=: the bytes of one image under docs/, as a Blob (the media type is the blob's). A refusal is an ApiError whose message is the sentence to show. */
export function artifactRaw(p, path, { signal } = {}) {
  return send("GET", `/projects/${enc(p)}/artifact/raw`, { query: { path }, signal, raw: true });
}

/** The type a recording is sent with: the two the service takes by name, else a generic one (the service reads the type from the bytes). */
function mediaType(file) {
  if (file && file.type === "video/mp4") return "video/mp4";
  if (file && file.type === "video/quicktime") return "video/quicktime";
  return "application/octet-stream";
}

/** GET /projects/{p}/media: {recordings: [{media, created_at, updated_at, size, type, raw_kept, task, task_state, delivered_at}], used_bytes, quota_bytes}, oldest first. */
export function mediaList(p, { signal } = {}) {
  return send("GET", `/projects/${enc(p)}/media`, { signal });
}

/** POST /projects/{p}/media: the recording (a File or Blob) as the body; answers the recording's record, its `media` id first. */
export function mediaIn(p, file, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/media`, { bytes: file, type: mediaType(file), signal });
}

/** POST /projects/{p}/videos (job): a new video from a recording (`media_id`) and a post (a path under docs/marketing/content/). */
export function videoNew(p, mediaId, post, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/videos`, { body: { media_id: mediaId, post }, signal });
}

/** POST /projects/{p}/videos/{id}/run (job): runs a video whose step task is ready. */
export function videoRun(p, id, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/videos/${enc(id)}/run`, { signal });
}

/** GET /projects/{p}/videos/{id}/captions: {task, media, mode, still, view}, the caption review of a new video. */
export function captionsRead(p, id, { signal } = {}) {
  return send("GET", `/projects/${enc(p)}/videos/${enc(id)}/captions`, { signal });
}

/** POST /projects/{p}/videos/{id}/captions: one edit list (`edits`, sent as a JSON text) against the `revision` that was read. */
export function captionsEdit(p, id, revision, edits, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/videos/${enc(id)}/captions`, { body: { revision, edits: JSON.stringify(edits) }, signal });
}

/** GET /projects/{p}/videos/{id}/download: the delivered video as {blob, name}, `name` being `video-<12 hex>.mp4` or `video.mp4`. */
export function videoDownload(p, id, { signal } = {}) {
  return send("GET", `/projects/${enc(p)}/videos/${enc(id)}/download`, { raw: true, accept: "video/mp4", named: true, signal });
}

/** GET /projects/{p}/videos/{id}/still: the still of the recording, as a Blob (image/png). */
export function videoStill(p, id, { signal } = {}) {
  return send("GET", `/projects/${enc(p)}/videos/${enc(id)}/still`, { raw: true, signal });
}

/** GET /projects/{p}/video-catalogue: {engine, blocks_sha256, animations_max, beats_max, presets, blocks: [entry + addable + why]}. */
export function videoCatalogue(p, { signal } = {}) {
  return send("GET", `/projects/${enc(p)}/video-catalogue`, { signal });
}

/** GET /projects/{p}/video-checklist: {version, title, items, advice, text}: the advice to read before recording a video (nothing is checked or refused). */
export function videoChecklist(p, { signal } = {}) {
  return send("GET", `/projects/${enc(p)}/video-checklist`, { signal });
}

/** POST /projects/{p}/videos/{id}/look-stills (job): draws the caption review's looks on the video's still, and each cutaway's picture graded by its look; the job's result is {task, drawn, replayed, looks, slots}. */
export function videoLookStills(p, id, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/videos/${enc(id)}/look-stills`, { body: {}, signal });
}

/** GET /projects/{p}/videos/{id}/look-stills/{name}: one look still (`still-<sha12>.png`) that the video's record lists, as a Blob (image/png). */
export function videoLookStillFile(p, id, name, { signal } = {}) {
  return send("GET", `/projects/${enc(p)}/videos/${enc(id)}/look-stills/${enc(name)}`, { raw: true, signal });
}

/** POST /projects/{p}/video-storyboard (job): draws the storyboard of a post under docs/marketing/content/; the job's result is {key, sheet, beats: [{beat, preset, file, drawn_block, video_block}], engine, advisory}. */
export function videoStoryboard(p, post, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/video-storyboard`, { body: { post }, signal });
}

/** GET /projects/{p}/video-storyboard/{key}/{file}: one picture of a drawn storyboard (`beat-<n>.png` or `sheet.png`), as a Blob (image/png). */
export function videoStoryboardFile(p, key, file, { signal } = {}) {
  return send("GET", `/projects/${enc(p)}/video-storyboard/${enc(key)}/${enc(file)}`, { raw: true, signal });
}

/** GET /projects/{p}/videos/{id}/watch: the render the open delivery decision of the video names, as a Blob to play before the approval (this computer's own page only). */
export function videoWatch(p, id, { signal } = {}) {
  return send("GET", `/projects/${enc(p)}/videos/${enc(id)}/watch`, { raw: true, accept: "video/mp4", signal });
}

/** POST /projects/{p}/videos/{id}/media/find (job): without `confirm` the words and the sources a search would use, nothing sent; with it the libraries are searched. The job's result is the answer. */
export function videoMediaFind(p, id, confirm, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/videos/${enc(id)}/media/find`, { body: { confirm: Boolean(confirm) }, signal });
}

/** POST /projects/{p}/videos/{id}/media/fetch-picks (job): fetches the full file of each pick and has the renderer normalise it. */
export function videoMediaFetchPicks(p, id, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/videos/${enc(id)}/media/fetch-picks`, { signal });
}

/** POST /projects/{p}/videos/{id}/media/approve: without `hash` the media set to read (its sha256, credits and the files that need their own approval); with the current hash, the approval. */
export function videoMediaApprove(p, id, hash, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/videos/${enc(id)}/media/approve`, { body: hash ? { hash } : {}, signal });
}

/** POST /projects/{p}/videos/{id}/media/websearch (job): without `confirm` the words that would be sent to the web search of the model that runs it, nothing sent; with it a model searches the open web and this
 *  computer downloads a preview of each picture (up to 16 MiB each) from the sites found. The job's result is the answer. */
export function videoMediaWebsearch(p, id, confirm, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/videos/${enc(id)}/media/websearch`, { body: { confirm: Boolean(confirm) }, signal });
}

/** POST /projects/{p}/videos/{id}/media/scan-explain (job): without `confirm` the text the scan found in the pictures that would be sent to the model that explains it, and which model, nothing sent; with it that
 *  model runs and the job's result carries its explanation (text nobody checked). */
export function videoMediaScanExplain(p, id, confirm, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/videos/${enc(id)}/media/scan-explain`, { body: { confirm: Boolean(confirm) }, signal });
}

/** POST /projects/{p}/videos/{id}/direct (job): a model proposes the edit of the video from its recording (the words and their intonation), the script and the identity, and what passes the checks is put into the caption
 *  review as one new revision. With `revise` (the person's own words) it revises its last proposal. The job's result is the answer: how many edits were applied and which were not. */
export function videoDirect(p, id, revise, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/videos/${enc(id)}/direct`, { body: typeof revise === "string" && revise ? { revise } : {}, signal });
}

/** POST /projects/{p}/videos/{id}/media/approve-asset: the approval of one file found on the web. Without `confirm` the copyright warning, the host, the page and the claim; with `confirm` (the first 12 hex
 *  digits of `sha256`) the file is approved for this video. */
export function videoMediaApproveAsset(p, id, slot, sha256, confirm, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/videos/${enc(id)}/media/approve-asset`, { body: confirm ? { slot, sha256, confirm } : { slot, sha256 }, signal });
}

/** GET /projects/{p}/videos/{id}/media/file/{name}: one picture of the media set the renderer made (`sheet-preview.png`, `sheet.png` or `asset-<sha12>.png`), as a Blob (image/png). */
export function videoMediaFile(p, id, name, { signal } = {}) {
  return send("GET", `/projects/${enc(p)}/videos/${enc(id)}/media/file/${enc(name)}`, { raw: true, signal });
}

/** GET /projects/{p}/videos/{id}/media/credits: the credits record of the media set approved for the video. */
export function videoCredits(p, id, { signal } = {}) {
  return send("GET", `/projects/${enc(p)}/videos/${enc(id)}/media/credits`, { signal });
}

/** GET /projects/{p}/videos/{id}/render-scan: {task, status, rows}, what the scan of the finished render read that the edit did not draw, as sentences (loopback only). */
export function videoRenderScan(p, id, { signal } = {}) {
  return send("GET", `/projects/${enc(p)}/videos/${enc(id)}/render-scan`, { signal });
}

/** GET /projects/{p}/audio: {items: [{id, kind, seconds, licence, source, added_at, description, role}], bytes, quota}, the project's audio library (no file, no path). */
export function audioList(p, { signal } = {}) {
  return send("GET", `/projects/${enc(p)}/audio`, { signal });
}

/** POST /projects/{p}/audio/{id}/remove: {confirm} removes one sound for good; without confirm it says what would go. Refused `audio_in_use` while an unfinished video's approved sounds name it. */
export function audioRemove(p, id, confirm, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/audio/${enc(id)}/remove`, { body: { confirm: confirm === true }, signal });
}

/** POST /projects/{p}/audio/find (job): {kind: "music"|"sfx", query, confirm}. Without `confirm` the words and the sources a search would use, nothing sent; with it the sources are searched and the job's
 *  result is {find, refused: [{source, code}], candidates: [{candidate, source, item, kind, title, author, licence, seconds, page}], warnings: [{source, warning}], message}. This computer's own page only. */
export function audioFind(p, kind, query, confirm, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/audio/find`, { body: { kind, query, confirm: Boolean(confirm) }, signal });
}

/** POST /projects/{p}/audio/fetch (job): {find, candidate, confirm}, `find` the id the search answered. Without `confirm` the source and the most bytes a fetch would take; with it the file is fetched and a listen copy made: {fetched, listen: "<sha12>.wav", seconds, already, warnings}. */
export function audioFetch(p, find, candidate, confirm, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/audio/fetch`, { body: { find, candidate, confirm: Boolean(confirm) }, signal });
}

/** POST /projects/{p}/audio/keep: {find, candidate, item_id?, role?, confirm}. Without `confirm` what would be stored (id, licence, author, credit, description, role, takes_role_from, warning); with it the sound is kept in the library: {stored, replayed, item, credit}. */
export function audioKeep(p, find, candidate, itemId, confirm, { role, signal } = {}) {
  const body = { find, candidate, confirm: Boolean(confirm) };
  if (itemId) body.item_id = itemId;
  if (role) body.role = role;
  return send("POST", `/projects/${enc(p)}/audio/keep`, { body, signal });
}

/** POST /projects/{p}/audio/{id}/role: {role} gives a sound of the library a role of the sound guide, {clear: true} takes its role away. Without `confirm` it changes nothing and says which sound would lose the role: {changed, id, role, was, takes_role_from}; with it {changed, item, cleared}. This computer's own page only. */
export function audioRole(p, id, { role, clear, confirm, signal } = {}) {
  const body = { confirm: confirm === true };
  if (clear === true) body.clear = true;
  else body.role = role;
  return send("POST", `/projects/${enc(p)}/audio/${enc(id)}/role`, { body, signal });
}

/** POST /projects/{p}/audio/starter (job): {confirm}. Without `confirm` the starter sounds of the sound guide and the sources that would be contacted, nothing sent; with it each sound the library does not hold is fetched and kept: {entries: [{role, kind, description, licence, source, held, status}], kept}. This computer's own page only. */
export function audioStarter(p, confirm, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/audio/starter`, { body: { confirm: Boolean(confirm) }, signal });
}

/** GET /projects/{p}/audio/listen/{file}: the listen copy of a fetched sound (`<sha12>.wav`), as a Blob to play before it is kept (this computer's own page only). */
export function audioListenFile(p, file, { signal } = {}) {
  return send("GET", `/projects/${enc(p)}/audio/listen/${enc(file)}`, { raw: true, signal });
}

/** POST /projects/{p}/videos/{id}/audio/approve: {hash?}. Without hash: {needed, approved, set, sha256, licences, lines}; with the set's current hash it approves exactly that set. */
export function videoAudioApprove(p, id, hash, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/videos/${enc(id)}/audio/approve`, { body: hash ? { hash } : {}, signal });
}

/** POST /projects/{p}/videos/{id}/draft/approve: {hash?}. Without hash: {needed, approved, draft: {name, sha256, size, seconds}, inputs_sha256}; with the draft's current hash, the word "render it" for that draft. */
export function videoDraftApprove(p, id, hash, { signal } = {}) {
  return send("POST", `/projects/${enc(p)}/videos/${enc(id)}/draft/approve`, { body: hash ? { hash } : {}, signal });
}

/** GET /projects/{p}/commands: {commands: [{command, arguments, help}]}, the lines `/help` prints, in its order. */
export function commands(p, options) {
  return send("GET", `/projects/${enc(p)}/commands`, options);
}

/** POST /projects/{p}/conversation (job): one turn with the planning agent, {text}. */
export function say(p, text, options = {}) {
  return send("POST", `/projects/${enc(p)}/conversation`, { body: { text }, signal: options.signal });
}

/** POST /projects/{p}/sync (job): {dry_run?, take?, path?}. */
export function sync(p, { dryRun, take, path, signal } = {}) {
  return send("POST", `/projects/${enc(p)}/sync`, { body: { dry_run: dryRun, take, path }, signal });
}

/** POST /projects/{p}/dispatch (job). */
export function dispatch(p, options) {
  return send("POST", `/projects/${enc(p)}/dispatch`, options);
}

/** GET /jobs/{id}: a job again, with state "running", "done" or "failed". */
export function job(id, options) {
  return send("GET", `/jobs/${enc(id)}`, options);
}

// --- jobs ----------------------------------------------------------------------------------------------------------

function sleep(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal && signal.aborted) {
      reject(new DOMException("aborted", "AbortError"));
      return;
    }
    const timer = setTimeout(() => {
      if (signal) signal.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    const onAbort = () => {
      clearTimeout(timer);
      reject(new DOMException("aborted", "AbortError"));
    };
    if (signal) signal.addEventListener("abort", onAbort, { once: true });
  });
}

/** Resolves at once when the tab is visible (or there is no document); else when it becomes visible. An abort rejects. */
function untilVisible(signal) {
  if (typeof document === "undefined" || !document.hidden) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const done = () => {
      document.removeEventListener("visibilitychange", onChange);
      if (signal) signal.removeEventListener("abort", onAbort);
    };
    const onChange = () => {
      if (document.hidden) return;
      done();
      resolve();
    };
    const onAbort = () => {
      done();
      reject(new DOMException("aborted", "AbortError"));
    };
    if (signal && signal.aborted) {
      reject(new DOMException("aborted", "AbortError"));
      return;
    }
    document.addEventListener("visibilitychange", onChange);
    if (signal) signal.addEventListener("abort", onAbort, { once: true });
  });
}

/**
 * Ask for a job every `every` milliseconds (at least 200) until its state is "done" or "failed", and return that last
 * job: job.result holds the operation's result when done, job.error the reason when failed. onUpdate is called with
 * each answer. An ApiError from the poll (a 404 for a job the service forgot, a lost connection) is thrown. While the tab
 * is hidden nothing is asked; the first poll after the tab is visible again happens at once, then the period continues.
 */
export async function pollJob(id, every = 1000, { signal, onUpdate } = {}) {
  const wait = Math.max(200, Number(every) || 1000);
  for (;;) {
    await untilVisible(signal);
    const current = await job(id, { signal });
    if (onUpdate) onUpdate(current);
    if (current.state === "done" || current.state === "failed") return current;
    if (current.state !== "running") throw new ApiError(200, "internal", "The service answered with a job state this page does not know.");
    await sleep(wait, signal);
  }
}
