// @ts-check
// The long-form panel's models (SCREEN-16, FLOW-26): what `screens/long_form_panel.js` is given for the project's standing instructions, its held files
// and its routines, built from the service's answers (`instructions`, `attachments`, `routines`, and `routines` with an id for one routine's preview).
// Pure: no document, no client, no storage. The videos are not modelled here: the page mounts the kept video modules unchanged (`js/longform/`, the
// plan's Q-12), and they read and draw for themselves.
//
// No hash is drawn (connections-control decision 31): the instructions' base sha256 and a routine's content sha256 are kept by the mount beside what it
// drew and sent with the write, never shown. The words of a routine's schedule, state and last fire, of a held file and of a decision about one are the
// ones the kept form modules drew (`js/longform/lobby-routines.js`, `lobby-attachments.js`), restated here so that the new page does not depend on
// modules the switch may delete. A value the service did not give is left out, never guessed (D-4 of the interface plan).

import { byteSize } from "../../format.js";

/**
 * @typedef {import("../../blocks/place-forms.js").InstructionsModel} InstructionsModel
 * @typedef {import("../../blocks/place-forms.js").HeldModel} HeldModel
 * @typedef {import("../../blocks/place-forms.js").HeldFile} HeldFile
 * @typedef {import("../../blocks/place-forms.js").RoutinesModel} RoutinesModel
 * @typedef {import("../../blocks/place-forms.js").RoutineRow} RoutineRow
 * @typedef {import("../../blocks/place-forms.js").RoutinePreview} RoutinePreview
 * @typedef {import("../../screens/long_form_panel.js").LongForm} LongForm
 * @typedef {import("../routes.js").ObjectKind} ObjectKind
 * @typedef {import("../reads.js").ReadState} ReadState
 */

/**
 * The answer of `GET /projects/{p}/instructions` (runtime/instructions.py `state`).
 * @typedef {{ path?: string, present?: boolean, sha256?: string | null, characters?: number, cap?: number, problem?: string | null, text?: string }}
 *   InstructionsAnswer
 */

/**
 * One file of `GET /projects/{p}/attachments` (runtime/attachments.py `public`): never the sender's id.
 * @typedef {{ id?: string | number, platform?: string | null, profile?: string | null, name?: string, kind?: string | null, bytes?: number | null,
 *   target?: string | null, label?: string | null, status?: string, code?: string | null, source_id?: string | null, version?: number | null,
 *   save_only?: boolean, expires_at?: string | null, forwarded?: boolean | null }} AttachmentRow
 * @typedef {{ held?: AttachmentRow[], recent?: AttachmentRow[] }} AttachmentsAnswer
 */

/**
 * One routine of `GET /projects/{p}/routines` (runtime/ops_routines.py `_view`), and the answer for one id, which adds `fires` and, while it is not
 * approved, `approve`: what approving it needs.
 * @typedef {{ every?: string, at?: string, weekday?: number, minutes?: number, window_seconds?: number }} Schedule
 * @typedef {{ slot?: string, status?: string, reason?: string | null }} Fire
 * @typedef {{ sha256?: string, consent_needed?: boolean, warning?: string | null, warning_sha256?: string | null, command?: string }} Approve
 * @typedef {{ id?: number, name?: string, flow?: string, schedule?: Schedule, state?: string, current?: boolean, model_word?: string | null,
 *   last_fire?: Fire | null, sha256?: string | null, content?: Record<string, any> | null, problem?: string, approve?: Approve }} RoutineAnswer
 * @typedef {{ routines?: RoutineAnswer[] }} RoutinesAnswer
 */

/** The page's object kinds that the long-form panel shows, and the form each draws. */
export const FORM_OF = Object.freeze(/** @type {Partial<Record<ObjectKind, LongForm["kind"]>>} */ ({
  instructions: "instructions", "held-files": "held", routines: "routines", videos: "videos",
}));

/** The word the service takes for the base of a file that is not there (runtime/ops_instructions.py `_base`). */
export const NONE = "none";

/** How many of the latest decisions about held files are listed. */
export const LATEST = 5;

/** The sentence of a read that failed with no word of its own. */
export const READ_FAILED = "The read failed.";

/**
 * The sentence each form shows in place of its content where the transport does not carry its routes (the mock and the preview builds answer them 404
 * `not_mocked`; connections-control decision 28): never the transport's own message, and no write control.
 */
export const NOT_MOCKED = Object.freeze(/** @type {Record<LongForm["kind"], string>} */ ({
  instructions: "The instructions open on the running service, not in this preview.",
  held: "The held files open on the running service, not in this preview.",
  routines: "The routines open on the running service, not in this preview.",
  videos: "The videos open on the running service, not in this preview.",
}));

/** Whether a read was answered by a transport that does not carry the long forms' routes. @param {ReadState | null | undefined} state */
export function notMocked(state) {
  return Boolean(state && state.error && state.error.word === "not_mocked");
}

/**
 * The form a long-form route shows, or null for a kind that is not a long form.
 * @param {ObjectKind | null | undefined} kind
 * @returns {LongForm["kind"] | null}
 */
export function formOf(kind) {
  return kind ? FORM_OF[kind] || null : null;
}

/** @param {unknown} value @returns {value is Record<string, any>} */
const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);

/** @param {unknown} value */
const text = (value) => (typeof value === "string" ? value : value === null || value === undefined ? "" : String(value));

/**
 * The sentence of a read's error, or the failure's own words when it has none.
 * @param {ReadState | null | undefined} state
 */
export function readError(state) {
  const error = state && state.error;
  return error && typeof error.message === "string" && error.message ? error.message : READ_FAILED;
}

/**
 * Whether a read can be drawn: it answered once (its last answer stays when a later read failed), or it failed before any answer (its error state).
 * @param {ReadState | null | undefined} state
 */
export function drawable(state) {
  return Boolean(state && state.loaded);
}

/** Whether a read failed before it ever answered: the form draws its failure and Try again. @param {ReadState | null | undefined} state */
const failedFirst = (state) => Boolean(state && state.loaded && state.error && state.value === undefined);

// --- the instructions --------------------------------------------------------------------------------------------------------------------------

/**
 * The base sha256 a Save of the instructions sends: the one the service gave with the text that was drawn, or the word for a file that was not there.
 * @param {InstructionsAnswer | null | undefined} answer
 */
export function instructionsBase(answer) {
  return isObject(answer) && typeof answer.sha256 === "string" && answer.sha256 ? answer.sha256 : NONE;
}

/**
 * The instructions' model. `answer` is the answer whose text is drawn (the mount keeps it while the person types); `text`, when given, is the text the
 * person sent (drawn while it is saved, and after a refusal with its reason); `refused` is the service's sentence for a refused Save. A text the service
 * says would stop a run (`problem`) is shown under the field until the person saves.
 * @param {{ state: ReadState | null, answer: InstructionsAnswer | null, text?: string | null, refused?: string | null }} input
 * @returns {InstructionsModel}
 */
export function instructionsModel({ state, answer, text: sent = null, refused = null }) {
  if (!isObject(answer)) {
    return failedFirst(state) ? { state: "error", error: readError(state), text: "" } : { state: "ready", text: sent === null ? "" : sent, refused };
  }
  const problem = typeof answer.problem === "string" && answer.problem ? answer.problem : null;
  return { state: "ready", text: sent === null ? text(answer.text) : sent, refused: refused || problem };
}

// --- the held files ----------------------------------------------------------------------------------------------------------------------------

/** A size for a person (`format.js` `byteSize`); nothing when the service gave none. @param {unknown} count */
export function sizeWords(count) {
  const n = Number(count);
  if (count === null || count === undefined || !Number.isFinite(n) || n < 0) return "";
  return byteSize(n);
}

/** Where a held file came from: `telegram, profile staff` (the profile only when it is not the default one). @param {AttachmentRow} row */
export function fromWords(row) {
  const profile = row.profile && row.profile !== "default" ? `, profile ${row.profile}` : "";
  return `${row.platform ? row.platform : "a messaging app"}${profile}`;
}

/** What adding a held file makes: a new source, or the next version of the one it names; "" for a picture that is only saved. @param {AttachmentRow} row */
export function becomesWords(row) {
  if (row.save_only || !row.target) return "";
  return row.label === "refresh" ? `a new version of the source ${row.target}` : `the new source ${row.target}`;
}

/** The line of a decision that is over: `added as <id>, version <n>`, `refused (code)`, `discarded`, `expired`. @param {AttachmentRow} row */
export function decidedWords(row) {
  if (row.status === "added") return `added as ${text(row.source_id)}, version ${text(row.version)}`;
  if (row.status === "refused") return `refused${row.code ? ` (${row.code})` : ""}`;
  return text(row.status);
}

/** The sentence under a picture that is never added as a source. */
export const SAVE_ONLY = "It is a picture to save to a Drive or OneDrive from the messaging app; it is never added as a source.";

/**
 * The sentence of a file that came in a forwarded message, in the words of the card on the messaging app (`runtime/phrases_parts/fwd-card.en.json`); "" for any
 * other, and when it is not known. `email` is the one platform whose message is an e-mail. @param {AttachmentRow} row
 */
export function forwardedWords(row) {
  if (row.forwarded !== true) return "";
  return row.platform === "email" ? "It came inside a forwarded e-mail." : "It came in a forwarded message.";
}

/**
 * One held file as the block draws it: its name, what it is, and a line with where it came from (and whether it was forwarded), what adding it makes and when it is deleted.
 * `note` is the service's sentence for the last answer to this file (a refusal), put after the line.
 * @param {AttachmentRow} row
 * @param {string | null} [note]
 * @returns {HeldFile}
 */
export function heldFile(row, note = null) {
  const size = sizeWords(row.bytes);
  const what = `(${[row.kind || "file", size].filter(Boolean).join(", ")})`;
  const becomes = becomesWords(row);
  const adding = becomes ? `Adding it makes ${becomes}.` : SAVE_ONLY;
  const expires = row.expires_at ? ` It is deleted on ${text(row.expires_at).slice(0, 10)} if you do not answer.` : "";
  const forwarded = forwardedWords(row);
  const line = `From ${fromWords(row)}. ${forwarded ? `${forwarded} ` : ""}${adding}${expires}${note ? ` ${note}` : ""}`;
  return { id: text(row.id), name: text(row.name), what, line };
}

/**
 * The held files' model: the files that wait, oldest first as the service lists them, and the latest decisions, newest first.
 * @param {{ state: ReadState | null, notes?: Record<string, string> }} input
 * @returns {HeldModel}
 */
export function heldModel({ state, notes = {} }) {
  if (failedFirst(state) || !state) return { state: "error", error: readError(state), files: [], decisions: [] };
  const answer = /** @type {AttachmentsAnswer} */ (isObject(state.value) ? state.value : {});
  const held = Array.isArray(answer.held) ? answer.held.filter(isObject) : [];
  const recent = Array.isArray(answer.recent) ? answer.recent.filter(isObject).slice(0, LATEST) : [];
  return {
    state: "ready",
    files: held.map((row) => heldFile(row, notes[text(row.id)] || null)),
    decisions: recent.map((row) => `${text(row.name)}: ${decidedWords(row)}`),
  };
}

/**
 * A held file of the answer by its id, or null.
 * @param {ReadState | null} state
 * @param {string} id
 * @returns {AttachmentRow | null}
 */
export function heldRow(state, id) {
  const answer = state && isObject(state.value) ? /** @type {AttachmentsAnswer} */ (state.value) : {};
  const held = Array.isArray(answer.held) ? answer.held.filter(isObject) : [];
  return held.find((row) => text(row.id) === id) || null;
}

// --- the routines ------------------------------------------------------------------------------------------------------------------------------

const DAYS = ["", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

/** The words of a schedule: "every day at 08:00", "every Monday at 08:00", "every 30 minutes". @param {Schedule | null | undefined} schedule */
export function scheduleWords(schedule) {
  if (!isObject(schedule)) return "";
  if (schedule.every === "minutes") return `every ${text(schedule.minutes)} minutes`;
  if (schedule.every === "week") return `every ${DAYS[Number(schedule.weekday)] || "week"} at ${text(schedule.at)}`;
  return `every day at ${text(schedule.at)}`;
}

/** The line of a routine's state; an active one says whether its content is still the approved one. @param {RoutineAnswer} r */
export function stateWords(r) {
  if (r.state === "active") return r.current === false ? "active, but its content changed since you approved it" : "active";
  if (r.state === "paused" && r.current === false && !r.problem) {
    return `paused; its content changed since you approved it: resumed, it stops at its next slot (${scheduleWords(r.schedule)}) and asks you to approve the new content`;
  }
  if (r.state === "paused") return `paused; resumed, it fires at its next slot (${scheduleWords(r.schedule)}); the slots passed while paused are not made up`;
  /** @type {Record<string, string>} */
  const words = { draft: "draft: not approved", paused: "paused", stopped: "stopped: approve its new content", cancelled: "cancelled" };
  return words[text(r.state)] || text(r.state);
}

/** The line of the last fire: its slot and what became of it. @param {Fire | null | undefined} fire */
export function fireWords(fire) {
  if (!isObject(fire)) return "Not fired yet.";
  return `Last fire ${text(fire.slot)}: ${text(fire.status)}${fire.reason ? ` (${fire.reason})` : ""}.`;
}

/**
 * The routine's own language in the content of an approval, as the service gives it, or null: the line drawn and what an approval says it showed.
 * A value that is not a non-empty string draws nothing and is not sent, so the service refuses the approval.
 * @param {unknown} content
 * @returns {string | null}
 */
export function languageOf(content) {
  return isObject(content) && typeof content.language === "string" && content.language ? content.language : null;
}

/**
 * What an approval covers, as the person approves it: the schedule, the flow with its template's hash, the fixed arguments, the skills with their X.Y,
 * the eval image, the model and the consent, the providers, the project
 * scripts with their destinations, and the standing instructions (by their file, never their hash). `content` is the service's, shown as it is.
 * @param {Record<string, any> | null | undefined} content
 * @returns {Array<[string, string]>}
 */
export function contentLines(content) {
  const c = isObject(content) ? content : {};
  const flow = isObject(c.flow) ? c.flow : {};
  const args = isObject(flow.params) ? Object.entries(flow.params).map(([k, v]) => `${k}=${text(v)}`).join(", ") : "";
  const skills = isObject(c.skills) ? Object.entries(c.skills).map(([k, v]) => `${k} ${text(v)}`).join(", ") : "";
  const consent = isObject(c.consent) && c.consent.given ? "given by you for this model" : "not given";
  const schedule = isObject(c.schedule) ? c.schedule : null;
  const window = schedule && schedule.window_seconds ? `, a missed slot is made up for ${schedule.window_seconds} s` : "";
  const scripts = Array.isArray(c.scripts) ? c.scripts.filter(isObject).map((s) => {
    const to = Array.isArray(s.destinations) && s.destinations.length ? `sends to ${s.destinations.map(text).join(", ")}` : "sends nowhere";
    return `${text(s.script)} (${to})`;
  }).join("; ") : "";
  const instructions = typeof c.instructions === "string" && c.instructions
    ? "the project's instructions file as it is now; a change to it stops the routine at its next slot and asks you"
    : "none; adding an instructions file stops the routine at its next slot and asks you";
  return [
    ["Schedule", `${scheduleWords(schedule)}${window}`],
    ["Flow", `${text(flow.name)}${flow.template_sha256 ? ` (template ${flow.template_sha256})` : ""}`],
    ["Fixed arguments", args || "none"],
    ["Skills", skills || "none"],
    ["Eval image", text(c.image)],
    ["Model", text(c.model)],
    ...(languageOf(c) ? [/** @type {[string, string]} */ (["Language", languageOf(c)])] : []),
    ["Consent", consent],
    ["Providers", Array.isArray(c.providers) && c.providers.length ? c.providers.map(text).join(", ") : "none"],
    ["Scripts", scripts || "none"],
    ["Standing instructions", instructions],
  ];
}

/** Whether a routine waits for an approval of its content: a draft, or one stopped because its content changed. @param {RoutineAnswer} r */
export const waitsApproval = (r) => r.state === "draft" || r.state === "stopped";

/**
 * The routines the panel lists: every routine but a cancelled one, which offers nothing more (its record stays in the service).
 * @param {ReadState | null} state
 * @returns {RoutineAnswer[]}
 */
export function listed(state) {
  const answer = state && isObject(state.value) ? /** @type {RoutinesAnswer} */ (state.value) : {};
  const all = Array.isArray(answer.routines) ? answer.routines.filter(isObject) : [];
  return all.filter((r) => r.state !== "cancelled" && typeof r.name === "string" && r.name);
}

/**
 * One routine as the block lists it. `note` is the service's sentence for the last thing sent about it (a refusal, a result), put after its state.
 * @param {RoutineAnswer} r
 * @param {string | null} [note]
 * @returns {RoutineRow}
 */
export function routineRow(r, note = null) {
  const state = `${stateWords(r)}${r.problem ? `. ${r.problem}` : ""}${note ? `. ${note}` : ""}`;
  return { name: text(r.name), flow: text(r.flow), schedule: scheduleWords(r.schedule), state, lastFire: fireWords(r.last_fire),
    paused: r.state === "paused", draft: waitsApproval(r) };
}

/**
 * The preview of one routine's approval, from the answer of `routines` with its id, or null when it waits for no approval. The consent's warning is
 * the service's text whole (the routine's own consent covers it); the content's hash is not drawn (decision 31): the mount keeps it beside this preview.
 * @param {RoutineAnswer | null | undefined} answer
 * @returns {RoutinePreview | null}
 */
export function routinePreview(answer) {
  if (!isObject(answer) || !isObject(answer.approve) || typeof answer.approve.sha256 !== "string" || !answer.approve.sha256) return null;
  const a = answer.approve;
  const warning = a.consent_needed && typeof a.warning === "string" && a.warning ? a.warning : null;
  return { name: text(answer.name), schedule: scheduleWords(answer.schedule), flow: text(answer.flow), model: text(answer.model_word),
    covers: contentLines(answer.content), warning };
}

/**
 * The routines' model.
 * @param {{ state: ReadState | null, preview?: RoutinePreview | null, canWrite: boolean, notes?: Record<string, string> }} input
 * @returns {RoutinesModel}
 */
export function routinesModel({ state, preview = null, canWrite, notes = {} }) {
  if (failedFirst(state) || !state) return { state: "error", error: readError(state), routines: [], canWrite };
  return { state: "ready", routines: listed(state).map((r) => routineRow(r, notes[text(r.name)] || null)), preview, canWrite };
}

/**
 * The routine of the list with this name (the block's handlers carry the name), or null.
 * @param {ReadState | null} state
 * @param {string} name
 */
export function routineNamed(state, name) {
  return listed(state).find((r) => r.name === name) || null;
}

/**
 * The flows a new routine may start, from the answer of `flows`: a flow that loads and takes no file (nobody is there to hand a file over).
 * @param {unknown} answer
 * @returns {Array<{ flow: string, title: string }>}
 */
export function routineFlows(answer) {
  const flows = isObject(answer) && Array.isArray(answer.flows) ? answer.flows.filter(isObject) : [];
  return flows.filter((f) => typeof f.flow === "string" && f.flow && !f.error && !(Array.isArray(f.params) ? f.params : []).some((p) => isObject(p) && p.type === "file"))
    .map((f) => ({ flow: f.flow, title: typeof f.title === "string" && f.title ? f.title : f.flow }));
}

/**
 * The fields of a new routine as the person typed them, in the shape `routine-create` takes: the minutes for a routine every so many minutes, else the
 * hour, and the weekday for a weekly one; the model, the providers and the fixed arguments only when typed. The service checks every value.
 * @param {{ name: string, flow: string, every: string, at: string, weekday: string, minutes: string, model: string, providers: string, params: string }} typed
 * @returns {Record<string, unknown>}
 */
export function routineFields(typed) {
  /** @type {Record<string, unknown>} */
  const fields = { name: typed.name.trim(), flow: typed.flow, every: typed.every };
  if (typed.every === "minutes") fields.minutes = Number(typed.minutes);
  else fields.at = typed.at.trim();
  if (typed.every === "week") fields.weekday = Number(typed.weekday);
  if (typed.model.trim()) fields.model = typed.model.trim();
  const list = (/** @type {string} */ value) => value.split(",").map((t) => t.trim()).filter(Boolean);
  if (list(typed.providers).length) fields.providers = list(typed.providers);
  if (list(typed.params).length) fields.params = list(typed.params);
  return fields;
}
