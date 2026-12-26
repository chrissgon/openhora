// The caption review of a new video (package V1c-2), a dialog the Videos section opens: the words by caption chunk, the retakes, the beats and the animations of the
// video, and "Add an animation" from the catalogue. Each action sends exactly one closed edit (longform/lobby-captions-model.js builds it) with the revision the page read;
// a stale revision is read again and said, and nothing is queued or retried by itself. At the review, "Continue" answers the review decision and runs the video; at the
// delivery card an edit already answered it by code and "Render again" runs the video. The page decides nothing: the service checks every edit, and its sentence for a
// refusal is shown as it came. No animation is drawn here (the sample of a block is text). The still comes only from this computer's own page and is shown from a blob
// URL. Every control is drawn only when the page may (js/permissions.js) and asks again when clicked. It lives with the Lobby's modules because a write may not be sent
// from the Building itself (test_interface_files.py); the Building only places it. Text from the service goes in as text.

import { LOST, NOT_ANSWERED, GONE, UNKNOWN, NOT_STARTED, newPress, begin, follow, keyOf as stepKey, running, kept, keep } from "./steps-running.js";
import { h } from "../dom.js";
import { withMarks } from "../blocks/hidden-text.js";
import { failureText } from "../cards/plan-rows.js";
import { can as pageMay } from "../permissions.js";
import { hostOf, onLoopback, LAN_MEDIA } from "../cards/deliver.js";
import {
  selection, grow, shrink, sameSegment, editOf, retakeEdit, anchorEdit, clearAnchor, overlayEdit, removeAnimation, removeEffect, effectLine, removeTransition, transitionLine, addAnimation, gradeEdit, clearGradeEdit, gradeSpanEdit, removeGradeEdit, slotGradeEdit, looksView,
  fieldsOf, paramsOf, WHY_TEXT, canEdit, RETAKE_REASONS, retakeState, wordsText,
  audioBedEdit, audioEventEdit, DRAFT_LABEL, DRAFT_LAN, DRAFT_AGAIN_LINE, DRAFT_STALE_LINE, blobSha256, draftLine, audioSfxRemoveEdit, soundView, importLine, soundCandidateLine, soundWarnings, soundRefusals,
  slotStockEdit, slotSearchEdit, slotAssetEdit, clearPickEdit, stockSlots, searchProblem, WANT_KINDS, candidateText, approvalSummary, scanView, explainView, explainPreviewView, directorView, layoutFieldsOf, addLayout, isWebCandidate, webLines, SCREEN_WORK_LINE,
} from "./lobby-captions-model.js";

export const TITLE = "Check the captions";
export const FIXED_LINE = "The face area, the cover and the theme cannot be changed on this page yet.";
export const STALE_TEXT = "The captions changed; they were read again.";
export const NO_REVIEW = "There is no review waiting for this video.";
export const GATE_LINE = "The delivery card was answered by your edit: the video renders again when you run it.";
export const READ_ONLY_LINE = "This video is not waiting for a review: its captions are read-only.";
const POLL_MS = 1000;
const OPTIONAL_HINT = "Optional; the renderer checks it";
export const SOUND_LAN = "The sounds of the video are chosen and approved only on the page opened where the platform runs.";
export const MEDIA_LAN = "The pictures of the media set are shown only on the page opened where the platform runs.";
export const MEDIA_CREDIT_LINE = "Credit to put in the caption";
export const NO_PICTURE = "The picture could not be shown, so it cannot be approved here.";
export const CLIP_LINE = "This clip is not played here: the sheet of the chosen pictures shows it.";
export const STILL_RUNNING = "A step you started is still running. This page waits for it.";
export const STEP_LINE = "This step is running. It can take a few minutes.";
// which part of the dialog shows each step, by the service's name of it
const STEP_PARTS = { "video-direct": "animations", "video-look-stills": "looks", "video-media-find": "media", "video-media-websearch": "media", "video-media-scan-explain": "media",
  "video-media-fetch-picks": "media", "audio-find": "sound", "audio-fetch": "sound", "video-run": "foot" };
export const MEDIA_WEB_NOTE = "They can also be searched on the web: no licence is checked, and each file found there needs its own approval after a copyright warning.";

const noun = (n, one, many) => `${n} ${n === 1 ? one : many}`;

/** The words of the caption counts line: each count is singular at 1 and plural otherwise ("1 retake", "2 retakes", "0 beats"). */
export function countsText(counts) {
  const c = counts || {};
  return [noun(c.words || 0, "word", "words"), `${c.edited || 0} edited`, noun(c.retakes || 0, "retake", "retakes"), noun(c.beats || 0, "beat", "beats"),
    noun(c.animations || 0, "animation", "animations")].join(", ");
}

/** "Words a to b" for a range. */
export function rangeText(sel) {
  return `Words ${sel.from} to ${sel.to}`;
}

/** True when the service refused an edit because the captions moved on since the page read them. */
export function isStale(error) {
  const word = error && typeof error.word === "string" ? error.word : "";
  const message = error && typeof error.message === "string" ? error.message : "";
  return word === "stale_revision" || /stale_revision|captions changed/i.test(message);
}

/** The sentence for the end of a run job, in the words the Videos section uses. */
export function resultText(job) {
  if (job && job.state === "failed") return (job.error && job.error.message) || "The step failed.";
  const result = (job && job.result) || {};
  if (result.started === false) return `The video is ready to run: ${result.reason || ""}`.trim();
  if (result.failed) return `The step failed: ${result.code}${result.field ? ` (${result.field})` : ""}`;
  return "The captions are ready to check.";
}

/** Whether the run job ended without a problem: the dialog closes only then. */
export function resultOk(job) {
  if (!job || job.state === "failed") return false;
  const result = job.result || {};
  return result.started !== false && !result.failed;
}

/** One sample of a catalogue block as a line: the values of its parameters, joined; an empty sample has no line. */
function sampleLine(entry) {
  const first = entry && Array.isArray(entry.samples) ? entry.samples[0] : null;
  let values = [];
  if (first && typeof first === "object") values = Object.values(first);
  else if (first !== null && first !== undefined) values = [first];
  const text = values.filter((v) => v !== null && v !== undefined && typeof v !== "object").map(String).join(", ");
  return text ? `Sample: ${text}` : "";
}

/** A press that only brought a preview back, with nothing run: said at the button. */
const NOT_SENT = "Nothing was sent. Read what would be sent and press the button again.";
/**
 * env: {api (the client), project (getter), refresh(), entry() (the GET /projects entry, for the policy), host() (tests: the page's host name)}.
 * Returns {el, open(task, mode)}; `el` is appended to the document once by the Building.
 */
const SET_UNREAD = "What was found before could not be read. Close this and open it again.";

export function createCaptionReview(env) {
  const titleId = "wb-cr-title";
  const heading = h("h3", { class: "wb-card-title wb-cr-title", id: titleId, text: TITLE });
  const body = h("div", { class: "wb-cr-body" });
  const card = h("div", { class: "pui-card wb-dialog-card" }, h("div", { class: "pui-card-content wb-dialog-content wb-cr-content" }, heading, body));
  const el = h("dialog", { class: "pui-modal wb-dialog wb-cr-dialog", "aria-labelledby": titleId }, card);

  let openedProject = null;    // the project the dialog was opened for: every read, press, key and link of this open names it, whatever the page shows behind
  let openedEntry = null;      // its entry, for the policy, should the page move on
  let task = null;
  let argMode = null;
  let data = null;             // the answer of captions-read
  let seenRevision = null;     // the revision of the captions last read: what a preview shows belongs to it
  let readError = "";
  let loading = false;
  let sel = null;              // {from, to}
  let fieldText = null;        // what the person typed in the word field; null = the words' own text
  let edited = false;          // an edit was saved in this dialog
  let busy = false;
  let notice = "";             // a plain line ("The captions changed...")
  let failure = "";            // the sentence of a refusal, as it came
  let stillUrl = "";
  let draftUrl = "";           // VQ-P11-2: the blob address of the draft the video waits at (this computer's own page only)
  let draftSha = "";           // the sha256 of the bytes on screen: what "Render it" approves, nothing else
  let draftLine_ = "";         // a plain line about the draft (why it is not shown)
  let sawDraft = false;        // the video waited at its draft in this dialog, so an edit means a new draft is asked for
  let stillLine = "";
  let catalogue = null;        // the answer of video-catalogue, read once per open
  let catalogueOpen = false;
  let addFor = null;           // the catalogue entry whose parameter form is open
  let typed = {};
  let formProblem = "";
  let focusKey = "";
  let pressedKeys = [];        // the button last pressed, then the one that stands for it once it is gone
  let scrolledTo = "";         // the line last brought into view
  let drawn = {};              // how many buttons of a label this draw has made: with the label, it is the place a press gives the keyboard back to
  let typedKept = "";          // a caption the service refused because the captions had changed: shown, so that it can be typed again
  let mediaPreview = null;     // the answer of video-media-find without confirm: the words and the sources a search would use
  let mediaFound = null;       // the answer of video-media-find with confirm: the candidates per slot
  let mediaFetched = null;     // the answer of video-media-fetch-picks
  let audioApproval = null;    // the answer of video-audio-approve: the set of sounds to read, or the approval
  let soundTyped = { music: "", sfx: "" };      // the words typed for a search of each kind of sound
  let soundFind = null;        // the answer of audio-find: the words that would go (confirmed false) or the candidates (confirmed true)
  let soundStep = null;        // {candidate, fetch: the answer of audio-fetch, keep: the answer of audio-keep without confirm}
  let soundUrl = null;         // the blob URL of the listen copy of the fetched sound
  let mediaApproval = null;    // the answer of video-media-approve without a hash: the set to read
  let webPreview = null;       // the answer of video-media-websearch without confirm: the words that would go to the model's web search
  let explainPreview = null;   // the answer of video-media-scan-explain without confirm: the text that would go to the model that explains it, and which model
  let ownInfo = {};            // slot -> the answer of video-media-approve-asset without confirm: the warning, the host, the page and the claim of a file found on the web
  let mediaLine = "";          // a plain line about the media set
  let soundLine = "";          // the same about the sounds: its section is drawn with or without picture slots
  let fetchPreview = null;     // the answer of video-media-fetch-picks without a hash: what would be downloaded and from where, with the sha256 "Download them" sends
  let answered = 0;            // counts the stored searches and downloads: what is read back never overwrites a newer answer
  let stepOp = "";             // the service's name of the step this open waits for
  let reviseText = "";         // the person's words for a revision of the director's last proposal (VQ-P8e)
  let mediaProblem = "";       // the sentence for search words the page can tell are wrong
  let sheetUrls = {};          // the name of a picture the renderer made -> its blob URL
  let lookUrls = {};           // VQ-P10b: the name of a look still -> its blob URL (this computer's own page only)
  let lookLine = "";           // a plain line about the look stills (why they are not shown)
  let lookSkipped = [];        // the cutaways the last press drew no still for, [{slot, message}]: the shape of the media step's own `skipped`
  let wordsTyped = {};         // slot -> {search, want} as typed
  let layoutExtra = { show: "", search: "", want: "image" };      // the extra fields of a layout the person adds
  let generation = 0;          // changes at every open and close: an answer of an earlier one is dropped
  let control = null;          // AbortController of the polls of this open
  const refs = new Map();
  const may = (op) => pageMay(env.project === openedProject && env.entry ? env.entry() : openedEntry, op);
  const loopback = () => onLoopback(hostOf(env));
  const modeNow = () => (data && "mode" in data ? data.mode : argMode);
  const project = () => openedProject;
  const editable = () => Boolean(data) && canEdit(modeNow()) && may("captions-edit");

  function revokeDraft() {
    if (draftUrl) URL.revokeObjectURL(draftUrl);
    draftUrl = "";
    draftSha = "";
  }

  async function loadDraft(mine) {
    draftLine_ = "";
    revokeDraft();
    if (!data || modeNow() !== "draft" || !data.draft) return;
    sawDraft = true;
    if (!loopback()) {
      draftLine_ = DRAFT_LAN;
      return;
    }
    if (!may("video-watch")) return;
    try {
      const blob = await env.api.videoWatch(project(), task, { signal: control ? control.signal : undefined });
      if (mine !== generation) return;
      const sha = await blobSha256(blob);
      if (mine !== generation) return;
      draftSha = sha;
      draftUrl = URL.createObjectURL(blob);
    } catch (e) {
      if (mine === generation) draftLine_ = failureText(e);
    }
  }

  function revokeStill() {
    if (stillUrl) URL.revokeObjectURL(stillUrl);
    stillUrl = "";
  }

  function revokeLooks() {
    for (const url of Object.values(lookUrls)) URL.revokeObjectURL(url);
    lookUrls = {};
  }

  /** Load the look stills the view lists, once each, as blob addresses: this computer's own page only, and only what the record under the current still lists. A failure leaves the names. */
  async function loadLooks(mine) {
    lookLine = "";
    const stills = looksView(data && data.view).stills;
    if (!stills) {
      revokeLooks();
      return;
    }
    if (!loopback()) {
      lookLine = LAN_MEDIA;
      return;
    }
    if (!may("video-look-still-file")) return;
    const wanted = new Set([...Object.values(stills.looks), ...Object.values(stills.slots)]);
    for (const name of Object.keys(lookUrls)) {
      if (!wanted.has(name)) {
        URL.revokeObjectURL(lookUrls[name]);
        delete lookUrls[name];
      }
    }
    await Promise.all([...wanted].filter((name) => !lookUrls[name]).map(async (name) => {
      try {
        const blob = await env.api.videoLookStillFile(project(), task, name, { signal: control ? control.signal : undefined });
        if (mine !== generation) return;
        lookUrls[name] = URL.createObjectURL(blob);
      } catch (e) {
        if (mine === generation) lookLine = failureText(e);
      }
    }));
  }

  /** Draw the looks on the still of the recording and on the cutaways' pictures (a job; it starts containers), then read the review again so that the stills are listed and shown. */
  function showLooks() {
    return mediaStep(() => env.api.videoLookStills(project(), task), "video-look-stills", ["looks"]);
  }

  async function looksDone(result) {
    lookSkipped = result && Array.isArray(result.skipped) ? result.skipped : [];
    busy = false;
    await read(true);
  }

  function revokeSheets() {
    for (const url of Object.values(sheetUrls)) URL.revokeObjectURL(url);
    sheetUrls = {};
  }

  /** Keep what was read and paid for, past this dialog. A preview is never kept: a new one is free, and its words may have changed. */
  function remember() {
    keep(keyOf(), { soundFind: soundFind && soundFind.confirmed === true ? soundFind : null,
      soundStep: soundStep && soundStep.fetch && soundStep.fetch.fetched === true ? { ...soundStep, keep: null } : null });
  }

  function cleanup() {
    stepOp = "";
    revokeDraft();
    generation += 1;
    if (control) control.abort();
    control = null;
    revokeStill();
    revokeSheets();
    revokeLooks();
    dropListen();
    soundFind = null;
    soundStep = null;
    busy = false;
  }

  function close() {
    cleanup();
    if (el.open !== false && typeof el.close === "function") el.close();
  }

  el.addEventListener("close", cleanup);
  el.addEventListener("cancel", (event) => {
    if (busy) event.preventDefault();      // Escape closes unless a send is in flight
  });

  /** A line about the last press stands in the row of the button that was pressed, so that it is seen where the person is; with no such button, at the top. */
  function atPressed(line) {
    const target = pressedKeys.map((key) => refs.get(key)).find(Boolean);
    const row = target && target.parentElement;
    if (row) row.append(line);
    return Boolean(row);
  }

  function button(label, onClick, options = {}) {
    const b = h("button", { class: `pui-btn pui-surface pui-outline wb-small-button wb-cr-button${options.extra ? ` ${options.extra}` : ""}`, type: "button", text: label });
    b.disabled = Boolean(options.disabled) || (busy && !options.always);
    if (options.name) b.setAttribute("aria-label", options.name);      // the name a screen reader says, when the visible label alone does not say what it is for
    if (busy && options.busyLabel) b.setAttribute("aria-busy", "true");
    const name = options.name || label;
    drawn[name] = (drawn[name] || 0) + 1;
    const key = options.key || `b:${name}#${drawn[name]}`;
    b.addEventListener("click", (event) => { focusKey = options.after || key; pressedKeys = [key, options.after || key]; onClick(event); });
    b.addEventListener("keydown", (event) => { if (event.repeat && (event.key === "Enter" || event.key === " ")) event.preventDefault(); });      // the keyboard is moved after a press: a held key must not press what it lands on
    refs.set(key, b);
    return b;
  }

  function section(title, ...children) {
    return h("section", { class: "wb-cr-sec" }, h("h4", { class: "wb-cr-head", text: title }), ...children);
  }

  function wordOf(index) {
    return data.view.words.find((w) => w.index === index);
  }

  function inSel(index) {
    return Boolean(sel) && index >= sel.from && index <= sel.to;
  }

  // ---- reading ---------------------------------------------------------------------------------------------------------------------------

  /** A preview shows what a confirm would send, and a set what an approval would approve: both belong to the words they were read for. */
  function dropPreviews() {
    mediaPreview = null;
    webPreview = null;
    explainPreview = null;
    mediaApproval = null;
    audioApproval = null;
    ownInfo = {};
    mediaLine = "";
    fetchPreview = null;
  }

  async function loadStill(mine) {
    stillLine = "";
    if (!data || data.still === null || data.still === undefined) return;
    if (!loopback()) {
      stillLine = LAN_MEDIA;
      return;
    }
    if (!may("video-still")) return;
    try {
      const blob = await env.api.videoStill(project(), task, { signal: control ? control.signal : undefined });
      if (mine !== generation) return;
      revokeStill();
      stillUrl = URL.createObjectURL(blob);
    } catch (e) {
      if (mine === generation) stillLine = failureText(e);
    }
  }

  async function read(keep) {
    const mine = generation;
    loading = true;
    try {
      const answer = await env.api.captionsRead(project(), task, { signal: control ? control.signal : undefined });
      if (mine !== generation) return;
      data = answer;
      readError = "";
      const revision = data && data.view ? data.view.revision : null;
      if (seenRevision !== null && revision !== seenRevision) dropPreviews();
      seenRevision = revision;
      const words = data && data.view ? data.view.words : [];
      const there = (i) => words.some((w) => w.index === i);
      if (!(keep && sel && there(sel.from) && there(sel.to))) {
        sel = null;
        fieldText = null;
      }
      revokeStill();
      await loadStill(mine);
      await loadLooks(mine);
      await loadDraft(mine);
    } catch (e) {
      if (mine !== generation) return;
      data = null;
      readError = failureText(e);
    }
    if (mine !== generation) return;
    loading = false;
    draw();
  }

  async function readCatalogue() {
    if (catalogue) return;
    if (!may("video-catalogue")) {
      failure = "The page may not read the catalogue.";
      return;
    }
    const mine = generation;
    try {
      const answer = await env.api.videoCatalogue(project(), { signal: control ? control.signal : undefined });
      if (mine === generation) catalogue = answer;
    } catch (e) {
      if (mine === generation) failure = failureText(e);
    }
  }

  // ---- sending ---------------------------------------------------------------------------------------------------------------------------

  async function sendEdit(given) {
    const list = Array.isArray(given) ? given : [given];
    if (busy || !given || !editable()) return;
    const mine = generation;
    busy = true;
    failure = "";
    notice = "";
    typedKept = "";
    draw();
    try {
      await env.api.captionsEdit(project(), task, data.view.revision, list);
      if (mine !== generation) return;
      edited = true;
      for (const e of list) if (e.op === "slot_search") delete wordsTyped[e.slot];      // sent: the field shows what the review holds from here on
      dropPreviews();      // the saved words are no longer the ones any preview or set shows
      addFor = null;
      catalogueOpen = false;
      formProblem = "";
      busy = false;
      await read(true);
      return;
    } catch (e) {
      if (mine !== generation) return;
      failure = isStale(e) ? "" : failureText(e);
      if (isStale(e)) {
        notice = STALE_TEXT;
        typedKept = list.map((e) => e.text).find((t) => typeof t === "string" && t) || "";
        sel = null;
        fieldText = null;
        busy = false;
        await read(false);
        return;
      }
    }
    busy = false;
    draw();
  }

  const keyOf = () => stepKey(project(), task);

  /** The end of a kept step, or a failed one that says how it ended is not known. A lost connection keeps every control off and is said until the service answers again. */
  async function ended(key, step) {
    const mine = generation;
    const signal = control ? control.signal : undefined;
    let job;
    try {
      job = await follow(env.api, key, step, { signal, every: POLL_MS, firstWait: env.retryMs,
        onLost: (line) => { if (mine === generation && notice !== line) { notice = line; draw(); } },
        onBack: () => { if (mine === generation && (notice === LOST || notice === NOT_ANSWERED || notice === UNKNOWN)) { notice = ""; draw(); } } });
    } catch (e) {
      if (e && e.status === 401) return new Promise(() => {});      // the page is asking for the sign-in again: the step stays kept and every control off
      throw e;
    }
    if (job && job.notStarted) return { state: "failed", gone: true, error: { message: NOT_STARTED } };
    return job || { state: "failed", gone: true, error: { message: GONE } };
  }

  /** Start a step and wait for its end. `done` names what stores the answer, so that it is stored the same way when the dialog was closed in between. */
  async function runJob(op, call, done) {
    const key = keyOf();
    const signal = control ? control.signal : undefined;      // taken before the request: a dialog closed while it is on its way polls nothing
    stepOp = op;
    draw();
    const step = await begin(key, { project: project(), task, op, done, press: call.press }, () => call({ press: call.press }));
    if (signal && signal.aborted) throw new DOMException("aborted", "AbortError");
    return ended(key, step);
  }

  /** What stores the answer of each step, by name. */
  const DONE = {
    looks: () => looksDone,
    find: () => foundDone,
    web: () => webDone,
    explain: () => explainDone,
    fetch: () => fetchDone,
    sounds: (kind, words) => soundsDone(words),
    listen: (candidate) => listenDone(candidate),
    direct: () => directDone,
    run: () => async (result) => { notice = resultText({ state: "done", result }); },
  };

  /** A step left running when the dialog was closed: every control stays off until its job ends, then its answer is stored as if the dialog had stayed open. */
  async function waitFor(key, step) {
    const mine = generation;
    stepOp = step.op;
    draw();
    try {
      const job = await ended(key, step);
      if (mine !== generation) return;
      notice = "";
      if (job.state === "failed") failure = (job.error && job.error.message) || "The step failed.";
      else {
        const [name, ...args] = step.done;
        await readAfterStale(job.result, name);
        if (mine !== generation) return;
        const stored = DONE[name](...args)(job.result || {}, mine);
        remember();
        await stored;
        sayStale(job.result);
      }
    } catch (e) {
      if (mine !== generation) return;
      notice = "";
      failure = failureText(e);
    }
    busy = false;
    stepOp = "";
    if (env.refresh) await env.refresh();
    if (mine !== generation) return;
    await read(true);
    await loadSet();
  }

  /** A confirm answered `stale` did nothing because what would be sent has changed: the review is read again, so that it shows what the new preview is about. What the
   *  person typed and has not sent stays in its fields. The director's own end reads it. */
  async function readAfterStale(result, name) {
    if (result && typeof result.stale === "string" && name !== "direct") await read(true);
  }

  /** What was sent is not what is there now: the service did nothing and says so; the new preview it answered is already stored. */
  function sayStale(result) {
    if (result && typeof result.stale === "string") failure = result.stale;
  }

  /** What the service holds of this video's search and download, read back so that a review opened again does not search again. */
  async function loadSet() {
    if (!(modeNow() === "review" && loopback() && may("video-media-set"))) return;
    const mine = generation;
    const before = answered;
    try {
      const set = await env.api.videoMediaSet(project(), task, { signal: control ? control.signal : undefined });
      if (mine !== generation || before !== answered) return;
      const skipped = mediaFound ? mediaFound.skipped : undefined;      // the slots a web search left out are not stored
      mediaFound = set.found ? (skipped ? { ...set.found, skipped } : set.found) : null;
      mediaFetched = set.fetched || null;
      await redraw(mine);
    } catch {
      if (mine !== generation) return;
      mediaProblem = SET_UNREAD;
      draw();
    }
  }

  async function continueVideo() {
    if (busy || modeNow() !== "review" || !may("answer") || !may("video-run")) return;
    const mine = generation;
    busy = true;
    failure = "";
    notice = "";
    draw();
    let gone = false;      // the service did not know the step: the review is then read again, as the sentence says
    let ok = false;
    try {
      const listed = await env.api.pending(project());
      const rows = Array.isArray(listed) ? listed : (listed && Array.isArray(listed.pending) ? listed.pending : []);
      const row = rows.find((r) => r && r.task_id === task && r.kind === "question");
      if (mine !== generation) return;
      if (!row) {
        notice = NO_REVIEW;
      } else {
        await env.api.answer(project(), row.id, "continue");
        if (mine !== generation) return;
        const job = await runJob("video-run", () => env.api.videoRun(project(), task), ["run"]);
        if (mine !== generation) return;
        notice = resultText(job);
        gone = Boolean(job.gone);
        ok = resultOk(job);
      }
    } catch (e) {
      if (mine !== generation) return;
      failure = failureText(e);
    }
    busy = false;
    if (env.refresh) await env.refresh();
    if (mine !== generation) return;
    if (ok) {
      close();
      return;
    }
    if (gone) await read(true);
    else draw();
  }

  /** "Render it": the word on this draft (read its hash, approve exactly it), then the question's answer and the run. Each step is a call of its own, and the service decides each. */
  async function renderIt() {
    if (busy || modeNow() !== "draft" || !may("video-draft-approve") || !may("answer") || !may("video-run") || !loopback()) return;
    const mine = generation;
    busy = true;
    failure = "";
    notice = "";
    draw();
    let ok = false;
    try {
      if (!draftSha) {      // the page could not tell which draft is on screen: it approves nothing
        failure = "This page could not read the draft it shows, so it cannot approve it.";
        busy = false;
        draw();
        return;
      }
      await env.api.videoDraftApprove(project(), task, draftSha);      // exactly the bytes that were shown, never a hash read again at the click
      if (mine !== generation) return;
      const listed = await env.api.pending(project());
      const rows = Array.isArray(listed) ? listed : (listed && Array.isArray(listed.pending) ? listed.pending : []);
      let row = null;
      let asked = false;
      for (const r of rows.filter((x) => x && x.task_id === task && x.kind === "question")) {      // the question of the draft that was approved, never the first open question
        asked = true;
        const whole = await env.api.pendingItem(project(), r.id);
        if (mine !== generation) return;
        if (whole && whole.payload && whole.payload.draft_sha256 === draftSha) {
          row = r;
          break;
        }
      }
      if (mine !== generation) return;
      if (!row) {
        notice = asked ? DRAFT_STALE_LINE : NO_REVIEW;      // no open question names this draft: nothing is answered, and the current draft is loaded below
      } else {
        await env.api.answer(project(), row.id, "continue");
        if (mine !== generation) return;
        const job = await runJob("video-run", () => env.api.videoRun(project(), task), ["run"]);
        if (mine !== generation) return;
        notice = resultText(job);
        ok = resultOk(job);
      }
    } catch (e) {
      if (mine !== generation) return;
      failure = failureText(e);
      if (/stale_hash|draft_changed|draft_missing/.test(failure)) {      // a newer draft (or none) than the one on screen: say so and show what is there now
        notice = DRAFT_STALE_LINE;
        failure = "";
      }
    }
    busy = false;
    if (env.refresh) await env.refresh();
    if (mine !== generation) return;
    if (ok) {
      close();
      return;
    }
    await read(true);
  }

  function draftSection() {
    if (modeNow() !== "draft" || !data || !data.draft) return null;
    const parts = [];
    if (draftUrl) {
      parts.push(h("video", { class: "wb-cr-draft", controls: "", playsinline: "", src: draftUrl, "aria-label": DRAFT_LABEL }),
        h("p", { class: "wb-steps-note wb-cr-note wb-cr-draft-label", text: DRAFT_LABEL }));
      const facts = draftLine(data.draft);
      if (facts) parts.push(h("p", { class: "wb-steps-note wb-cr-note", text: facts }));
    }
    if (draftLine_) parts.push(h("p", { class: "wb-steps-note wb-cr-note", text: draftLine_ }));
    return section("Draft", ...parts);
  }

  async function renderAgain() {
    if (busy || !may("video-run")) return;
    const mine = generation;
    busy = true;
    failure = "";
    notice = "";
    draw();
    let gone = false;      // the service did not know the step: the review is then read again, as the sentence says
    try {
      const job = await runJob("video-run", () => env.api.videoRun(project(), task), ["run"]);
      if (mine !== generation) return;
      notice = resultText(job);
      gone = Boolean(job.gone);
    } catch (e) {
      if (mine !== generation) return;
      failure = failureText(e);
    }
    busy = false;
    if (env.refresh) await env.refresh();
    if (mine !== generation) return;
    if (gone) await read(true);
    else draw();
  }

  // ---- the media set (V9b-3a) ------------------------------------------------------------------------------------------------------------

  async function loadSheet(name, mine) {
    if (!loopback()) {
      mediaLine = MEDIA_LAN;
      return;
    }
    if (!may("video-media-sheet-file")) return;
    try {
      const blob = await env.api.videoMediaFile(project(), task, name, { signal: control ? control.signal : undefined });
      if (mine !== generation) return;
      if (sheetUrls[name]) URL.revokeObjectURL(sheetUrls[name]);
      sheetUrls[name] = URL.createObjectURL(blob);
    } catch (e) {
      if (mine !== generation) return;
      dropSheet(name);
      mediaLine = failureText(e);
    }
  }

  function dropSheet(name) {
    if (sheetUrls[name]) URL.revokeObjectURL(sheetUrls[name]);
    delete sheetUrls[name];
  }

  /** In place of an approval whose picture is not on the page. */
  function noPicture(name) {
    return [h("p", { class: "wb-cr-line wb-cr-problem wb-cr-no-picture", role: "status", text: NO_PICTURE }),
      h("div", { class: "wb-cr-actions" }, button("Try again", () => mediaStep(() => loadSheet(name, generation), false, () => {})))];
  }

  /** One call of the media set. A job is `{op, call, done}` (find, fetch, the director); anything else is `call()`, whose answer `done` keeps at once (approve, keep). A refusal is shown as it came. */
  async function mediaStep(call, asJob, done) {
    if (busy) return;
    const mine = generation;
    busy = true;
    failure = "";
    notice = "";
    mediaLine = "";
    soundLine = "";
    draw();
    try {
      let result;
      if (asJob) {
        const job = await runJob(asJob, call, done);
        if (mine !== generation) return;
        if (job.state === "failed") {
          failure = (job.error && job.error.message) || "The step failed.";
          busy = false;
          stepOp = "";
          if (job.gone) await read(true);
          else draw();
          return;
        }
        result = job.result;
        const [name, ...args] = done;
        await readAfterStale(result, name);
        if (mine !== generation) return;
        const stored = DONE[name](...args)(result, mine);
        remember();
        await stored;
        sayStale(result);
      } else {
        result = await call();
        if (mine !== generation) return;
        await done(result, mine);
        if (mine !== generation) return;      // closed while it was drawn: the close kept what there was, and this open is empty now
        remember();
      }
    } catch (e) {
      if (mine !== generation) return;
      failure = failureText(e);
    }
    busy = false;
    stepOp = "";
    if (mine === generation) draw();
  }

  /** The press that sends what a preview showed: the preview is put away as it is sent, whatever comes back, so that the next one needs a new preview. */
  function send(clear, op, call, done) {
    if (busy) return null;
    clear();
    remember();      // the preview that was put away must not come back with the kept step
    return mediaStep(call, op, done);
  }

  /** A preview a button may confirm: it says what would be sent, and holds the sha256 that the confirm gives back. */
  const isPreview = (p) => Boolean(p) && p.confirmed === false && Boolean(String(p.message || "").trim()) && typeof p.sha256 === "string";

  const mediaMay = (op) => may(op) && editable() && modeNow() === "review";

  /** The request of a press: one that confirms (it has a sha256) carries an id of its own, by which its job can be asked for if the answer is lost. */
  const pressed = (hash, call) => Object.assign((more) => call(more), hash ? { press: newPress() } : {});

  function findMedia(hash) {
    return send(() => { if (hash) mediaPreview = null; }, "video-media-find", pressed(hash, (more) => env.api.videoMediaFind(project(), task, hash, more)), ["find"]);
  }

  /** The answer of a search of either kind, in place of what an earlier one left. */
  async function searchStored(result, mine) {
    answered += 1;
    mediaFound = result;
    mediaPreview = null;
    mediaFetched = null;
    mediaApproval = null;
    fetchPreview = null;
    revokeSheets();
    mediaLine = result.message || "";
    if (result.sheet) await loadSheet(result.sheet, mine);
  }

  async function foundDone(result, mine) {
    if (result.confirmed === true) return searchStored(result, mine);
    mediaPreview = result;
    mediaLine = result.stale ? "" : result.message || "";      // under the refusal the preview's own line says it once
  }

  function searchWeb(hash) {
    return send(() => { if (hash) webPreview = null; }, "video-media-websearch", pressed(hash, (more) => env.api.videoMediaWebsearch(project(), task, hash, more)), ["web"]);
  }

  async function webDone(result, mine) {
    if (result.confirmed === true) {
      webPreview = null;
      ownInfo = {};
      return searchStored(result, mine);
    }
    webPreview = result;
    mediaLine = result.stale ? "" : result.message || "";
  }

  /** What the scan found in the pictures (P9-a): the heading, then one line per row, with the text a picture holds drawn apart, as a quotation ("As read:"), each line as text inside quotation marks;
   *  a warning only, the approval below it is never held back. */
  function scanParts(scan) {
    const view = scanView(scan);
    if (!view || (!view.rows.length && !view.cleanLines.length)) return [];
    const out = [h("p", { class: "wb-cr-line wb-cr-scan-head", text: view.heading })];
    for (const row of view.rows) {
      out.push(h("p", { class: "wb-cr-line wb-cr-scan-row", text: row.sentence }));
      if (row.quote.length) out.push(h("div", { class: "wb-cr-scan-quote", role: "group", "aria-label": view.quoteLabel }, h("p", { class: "wb-steps-note wb-cr-note", text: view.quoteLabel }), ...row.quote.map((line) => h("p", { class: "wb-cr-scan-line", text: `\u201c${line}\u201d` }))));
    }
    for (const line of view.cleanLines) out.push(h("p", { class: "wb-steps-note wb-cr-note wb-cr-scan-clean", text: line }));
    if (view.scope) out.push(h("p", { class: "wb-steps-note wb-cr-note wb-cr-scan-scope", text: view.scope }));
    return out;
  }

  /** The text found, explained on request (P9-a3): the button (this is the only way the text leaves this computer), then what would be sent and to whom with the button that sends it, then what the model said,
   *  each finding as the quoted text, its concern and the explanation, all as text and marked "not checked". */
  function explainParts(explained) {
    const view = explainView(explained);
    const out = [];
    if (!view) return out;
    if (view.available && may("video-media-scan-explain") && view.button) out.push(h("div", { class: "wb-cr-actions" }, button(view.button, () => explainText())));
    const preview = explainPreviewView(explainPreview);
    if (preview) {
      out.push(h("p", { class: "wb-cr-line wb-cr-media-words wb-cr-explain-words", text: preview.message }));
      if (preview.note) out.push(h("p", { class: "wb-steps-note wb-cr-note", text: preview.note }));
      for (const s of preview.slots) out.push(h("div", { class: "wb-cr-scan-quote", role: "group", "aria-label": s.slot }, h("p", { class: "wb-steps-note wb-cr-note", text: s.slot }), ...s.lines.map((line) => h("p", { class: "wb-cr-scan-line", text: `\u201c${line}\u201d` }))));
      for (const line of preview.leftOut) out.push(h("p", { class: "wb-steps-note wb-cr-note", text: line }));
      const hash = isPreview(explainPreview) ? explainPreview.sha256 : "";
      if (preview.confirm && hash) out.push(h("div", { class: "wb-cr-actions" }, button(preview.confirm, () => explainText(hash))));
    }
    if (view.slots.length) {
      out.push(h("p", { class: "wb-cr-line wb-cr-explain-by", text: view.by }));
      for (const s of view.slots) {
        out.push(h("p", { class: "wb-cr-line wb-cr-explain-slot", text: s.slot }));
        for (const f of s.findings) {
          out.push(h("div", { class: "wb-cr-scan-quote wb-cr-explain-finding", role: "group", "aria-label": s.slot }, h("p", { class: "wb-cr-scan-line", text: `\u201c${f.quote}\u201d` })));
          out.push(h("p", { class: "wb-steps-note wb-cr-note wb-cr-explain-text", text: f.label ? `${f.label}: ${f.explanation}` : f.explanation }));
        }
      }
    }
    return out;
  }

  /** Without a hash: what would be sent and to which model, shown with the button that sends it; with the preview's, the model runs and its explanation is kept and shown. */
  function explainText(hash) {
    return send(() => { if (hash) explainPreview = null; }, "video-media-scan-explain", pressed(hash, (more) => env.api.videoMediaScanExplain(project(), task, hash, more)), ["explain"]);
  }

  async function explainDone(result, mine) {
    if (result.confirmed !== true) {
      explainPreview = result;
      return;
    }
    explainPreview = null;
    // the set is read first when this open has not read it: the explanation is drawn inside it
    if (!mediaApproval) {
      const read = await env.api.videoMediaApprove(project(), task);
      if (mine !== generation) return;
      mediaApproval = read;
      await loadSheet("sheet.png", mine);
    }
    if (result && result.explained) mediaApproval = Object.assign({}, mediaApproval, { explained: result.explained });
    mediaLine = result && result.supervised ? result.supervised_note || "" : "";
  }

  /** After the set is approved, the warning of each file found on the web that still needs its own approval (the service asks nothing of the person here; it answers the text). */
  async function loadOwn(answer, mine) {
    if (!answer || !answer.approved || !may("video-media-approve-asset")) return;
    const summary = approvalSummary(answer);
    for (const slot of summary.own) {
      const asset = summary.assets.find((a) => a && a.slot === slot);
      if (!asset || typeof asset.sha256 !== "string") continue;
      const info = await env.api.videoMediaApproveAsset(project(), task, slot, asset.sha256);
      if (mine !== generation) return;
      ownInfo[slot] = Object.assign({}, info, { sha256: asset.sha256 });
      if (info && info.file) await loadSheet(info.file, mine);
    }
  }

  function approveOwn(slot) {
    const info = ownInfo[slot];
    if (!info) return null;
    return mediaStep(() => env.api.videoMediaApproveAsset(project(), task, slot, info.sha256, info.sha256.slice(0, 12)), false, async (result) => {
      if (!result || !result.approved) return;
      const own = mediaApproval && Array.isArray(mediaApproval.needs_own_approval) ? mediaApproval.needs_own_approval : [];
      mediaApproval = Object.assign({}, mediaApproval, { needs_own_approval: own.filter((x) => x !== slot), own_approved: [...(mediaApproval.own_approved || []), slot] });
      delete ownInfo[slot];
      mediaLine = `The file for slot ${slot} is approved.`;
    });
  }

  /** What would be downloaded and from where, asked of the service: it downloads nothing and voids nothing. */
  function previewFetch() {
    return send(() => { fetchPreview = null; }, "video-media-fetch-picks", () => env.api.videoMediaFetchPicks(project(), task), ["fetch"]);
  }

  function fetchPicks() {
    if (busy || !isPreview(fetchPreview)) return null;
    const hash = fetchPreview.sha256;
    // the earlier files leave the page when the download is done or has failed: a stale answer deleted nothing
    const stood = Boolean(mediaFetched || mediaApproval);
    const earlier = mediaFetched;
    const mine = generation;      // taken before the call: what comes back late is this video's alone
    const count = answered;
    return send(() => { fetchPreview = null; }, "video-media-fetch-picks", pressed(hash, (more) => env.api.videoMediaFetchPicks(project(), task, hash, more)), ["fetch"]).then(() => {
      if (mine !== generation || busy || count !== answered || !failure || fetchPreview) return null;
      dropFetched();
      draw();
      return stood ? standing(earlier) : null;
    });
  }

  function dropFetched() {
    mediaFetched = null;
    mediaApproval = null;
    ownInfo = {};
    for (const name of Object.keys(sheetUrls)) if (name === "sheet.png" || name.startsWith("asset-")) dropSheet(name);
  }

  /** What the service still holds after a download that did not happen. When it holds nothing, nothing is shown and the refusal stays said. */
  async function standing(earlier) {
    const mine = generation;
    if (busy || !failure || !mediaMay("video-media-approve")) return;
    try {
      const read = await env.api.videoMediaApprove(project(), task);
      if (mine !== generation) return;
      mediaApproval = read;
      mediaFetched = earlier;
      await loadSheet("sheet.png", mine);
      if (earlier) await loadPictures(mine, earlier);
      await loadOwn(read, mine);
    } catch {
      return;
    }
    if (mine !== generation) return;
    remember();
    draw();
  }

  async function fetchDone(result, mine) {
    if (result.confirmed !== true) {
      fetchPreview = result;
      mediaLine = "";
      return;
    }
    answered += 1;
    fetchPreview = null;
    mediaApproval = null;
    ownInfo = {};
    mediaFetched = result;
    revokeSheets();
    mediaLine = result.message || "";
    await loadPictures(mine, result);
  }

  async function loadPictures(mine, fetched) {
    await loadSheet(fetched.sheet, mine);
    for (const a of fetched.assets || []) if (a && a.file) await loadSheet(a.file, mine);
  }

  function readApproval() {
    return mediaStep(() => env.api.videoMediaApprove(project(), task), false, async (result, mine) => {
      mediaApproval = result;
      explainPreview = null;
      ownInfo = {};
      await loadSheet("sheet.png", mine);      // the picture of the set as it is read now
      await loadOwn(result, mine);
    });
  }

  function approveMedia() {
    const summary = approvalSummary(mediaApproval);
    const read = mediaApproval;
    return mediaStep(() => env.api.videoMediaApprove(project(), task, summary.hash), false, async (result, mine) => {
      mediaApproval = result && result.approved && !result.set && read ? Object.assign({}, result, { set: read.set }) : result;      // the set that was read is the set that was approved (the hash says so)
      ownInfo = {};
      mediaLine = result.approved ? "The media set is approved." : "";
      await loadOwn(mediaApproval, mine);
    });
  }

  function candidatesOf(slot) {
    const row = mediaFound && Array.isArray(mediaFound.slots) ? mediaFound.slots.find((s) => s.slot === slot) : null;
    return row && Array.isArray(row.candidates) ? row.candidates : [];
  }

  function slotBox(view, s) {
    const typed = wordsTyped[s.slot] || { search: s.search, want: s.want };
    const box = h("li", { class: "wb-cr-item wb-cr-media-slot" }, h("p", { class: "wb-cr-line", text: `Slot ${s.slot}${s.description ? `: ${s.description}` : ""}` }));
    const words = h("input", { class: "pui-input wb-field-input wb-cr-field", type: "text", maxlength: "60", "aria-label": `Search words for ${s.slot}` });
    words.value = typed.search;
    const want = h("select", { class: "pui-input wb-field-input wb-cr-field", "aria-label": `Kind for ${s.slot}` }, ...WANT_KINDS.map((k) => h("option", { value: k }, k)));
    want.value = typed.want;
    words.disabled = busy;
    want.disabled = busy;
    const keep = () => { wordsTyped[s.slot] = { search: words.value, want: want.value }; };
    words.addEventListener("input", keep);
    want.addEventListener("change", keep);
    box.append(h("label", { class: "wb-cr-label" }, "Search words (English)", words), h("label", { class: "wb-cr-label" }, "Looking for", want));
    box.append(h("div", { class: "wb-cr-actions" }, button("Use these words", () => {
      if (busy) return;
      keep();
      const found = wordsTyped[s.slot];
      mediaProblem = searchProblem(found.search);
      if (mediaProblem) {
        draw();
        return;
      }
      sendEdit(s.layout ? [slotSearchEdit(s.slot, found.search, found.want)] : [slotStockEdit(s.slot), slotSearchEdit(s.slot, found.search, found.want)]);
    })));
    if (s.pick) {
      box.append(h("p", { class: "wb-cr-line", text: `Picked: ${s.pick}` }), h("div", { class: "wb-cr-actions" }, button("Clear the pick", () => sendEdit(clearPickEdit(s.slot)))));
    }
    const list = candidatesOf(s.slot);
    if (list.length) {
      const ul = h("ul", { class: "wb-cr-list", "aria-label": `Candidates for ${s.slot}` });
      for (const c of list) {
        const web = isWebCandidate(c);
        const lines = web ? webLines(c) : [];
        const li = h("li", { class: "wb-cr-item wb-cr-candidate" }, withMarks(h("p", { class: "wb-cr-line" }), `Picture ${c.col}: ${web ? lines[0] : candidateText(c)}${c.title ? `, "${c.title}"` : ""}`));
        for (const line of lines.slice(1)) li.append(withMarks(h("p", { class: "wb-steps-note wb-cr-note wb-cr-web" }), line));      // what the page claims: text from the web, never a link and never checked
        if (c.page) li.append(withMarks(h("p", { class: "wb-steps-note wb-cr-note wb-cr-page" }), `Page: ${c.page}`));      // the page address is text, never a link and never an image from another host
        li.append(h("div", { class: "wb-cr-actions" }, button(s.pick === c.pick ? "Picked" : "Pick this", () => sendEdit(slotAssetEdit(s.slot, c.pick)), { disabled: s.pick === c.pick })));
        ul.append(li);
      }
      box.append(ul);
    }
    box.append(...slotLookParts(view, s));      // after the search and the candidates, so what a person types first stays first
    return box;
  }

  /** The look a cutaway takes (VQ-P10b): the line that says which look its words are predicted to have, the switch "Follow the look" and, when the stills are drawn, the picture as graded. */
  function slotLookParts(view, s) {
    const looks = looksView(view);
    const name = s.look ? (looks.available.find((a) => a.id === s.look) || { name: s.look }).name : "";
    const parts = [h("p", { class: "wb-cr-line wb-cr-slot-look", text: name ? `Look on these words: ${name}` : "No look on these words" })];
    const graded = looks.stills && looks.stills.slots[s.slot];
    if (graded && lookUrls[graded]) parts.push(h("img", { class: "wb-cr-still wb-cr-look-still wb-cr-slot-still", src: lookUrls[graded], alt: `The picture of ${s.slot} with the look ${name}` }));
    if (editable()) {
      const box = h("input", { type: "checkbox", class: "pui-checkbox wb-cr-follow", "aria-label": `Follow the look for ${s.slot}` });
      box.checked = s.follow === true;
      box.disabled = busy;
      box.addEventListener("change", () => sendEdit(slotGradeEdit(s.slot, !s.follow)));
      parts.push(h("label", { class: "wb-cr-label wb-cr-check" }, box, " Follow the look"));
    }
    return parts;
  }

  function sheetImage(name, alt) {
    return sheetUrls[name] ? h("img", { class: "wb-cr-still wb-cr-sheet", src: sheetUrls[name], alt }) : null;
  }

  function pickOf(label, current, choices, onPick) {
    const select = h("select", { class: "pui-input wb-field-input wb-cr-field", "aria-label": label }, h("option", { value: "" }, "none"), ...choices.map((i) => h("option", { value: i.id }, i.id)));
    select.value = choices.some((i) => i.id === current) ? current : "";
    select.disabled = busy;
    select.addEventListener("change", () => { pressedKeys = []; onPick(select.value); });
    return h("label", { class: "wb-cr-label" }, label, select);
  }

  function readSounds() {
    return mediaStep(() => env.api.videoAudioApprove(project(), task), false, async (result) => { audioApproval = result; });
  }

  function approveSounds() {
    const read = audioApproval;
    return mediaStep(() => env.api.videoAudioApprove(project(), task, read.sha256), false, async (result) => {
      audioApproval = result && result.approved ? Object.assign({}, result, { set: read.set, needed: true }) : result;
      soundLine = result && result.approved ? "The sounds are approved." : "";
    });
  }

  function dropListen() {
    if (soundUrl) URL.revokeObjectURL(soundUrl);
    soundUrl = null;
  }

  function findSound(kind, hash) {
    const words = hash ? soundFind.asked : soundTyped[kind].trim();      // the confirm sends the words that were previewed, not what the field holds now
    if (!words) return null;
    return send(() => { if (hash) soundFind = null; }, "audio-find", pressed(hash, (more) => env.api.audioFind(project(), kind, words, hash, more)), ["sounds", kind, words]);
  }

  function soundsDone(words) {
    return async (result) => {
      if (result.confirmed === true) { dropListen(); soundStep = null; }
      soundFind = { ...result, asked: words };
      soundLine = result.stale ? "" : result.message || "";
    };
  }

  function fetchSound(candidate, hash) {
    const find = soundFind.find;
    return send(() => { if (hash) soundStep = null; }, "audio-fetch", pressed(hash, (more) => env.api.audioFetch(project(), find, candidate, hash, more)), ["listen", candidate]);
  }

  function listenDone(candidate) {
    return async (result, mine) => {
      dropListen();
      soundStep = { candidate, fetch: result, keep: null };
      soundLine = result.stale ? "" : result.message || "";
      if (result.listen) await loadListen(mine, result.listen);
    };
  }

  async function loadListen(mine, name) {
    if (!may("audio-listen-file")) return;
    const blob = await env.api.audioListenFile(project(), name, { signal: control ? control.signal : undefined });
    if (mine !== generation) return;
    soundUrl = URL.createObjectURL(blob);
  }

  function keepSound(candidate, confirm) {
    if (busy) return null;
    const find = soundFind.find;
    if (confirm) soundStep = Object.assign({}, soundStep, { keep: null });      // the preview is put away as it is sent
    return mediaStep(() => env.api.audioKeep(project(), find, candidate, "", confirm), false, async (result) => {
      if (confirm) {
        if (result && result.stored === true) {
          dropListen();
          soundStep = null;
          soundFind = null;
        }
        if (result && result.stored === true) soundLine = result.replayed ? "That sound was already in the library." : "The sound is kept in the library.";
        else soundLine = (result && result.message) || "The sound was not kept.";
        await read(true);
      } else {
        soundStep = Object.assign({}, soundStep, { keep: result });
      }
    });
  }

  /** The search of one kind of sound on the internet (VQ-P5-3b): words, a preview of what would be sent, the candidates with the warning of their source, Listen and Keep. */
  function soundSearchParts(kind, label) {
    const parts = [];
    const input = h("input", { class: "pui-input wb-field-input wb-cr-field", type: "text", maxlength: "60", "aria-label": `Words to search ${label} online`, value: soundTyped[kind] });
    input.disabled = busy;
    input.addEventListener("input", () => { soundTyped[kind] = input.value; });
    parts.push(h("label", { class: "wb-cr-label" }, `Find ${label} online`, input));
    const actions = h("div", { class: "wb-cr-actions" }, button(`Find ${label}`, () => findSound(kind), { key: `find-${kind}` }));
    parts.push(actions);
    if (soundFind && soundFind.kind === kind) {
      if (soundFind.confirmed === false) parts.push(h("p", { class: "wb-cr-line wb-cr-media-words", text: soundFind.message || "" }));
      for (const w of soundWarnings(soundFind.warnings)) parts.push(h("p", { class: "wb-cr-line wb-cr-warning", role: "note", text: w }));
      for (const line of soundRefusals(soundFind.refused)) parts.push(h("p", { class: "wb-cr-line wb-cr-problem", role: "note", text: line }));      // a source that did not answer, in words
      if (isPreview(soundFind)) { const { sha256 } = soundFind; parts.push(h("div", { class: "wb-cr-actions" }, button("Send the words and search", () => findSound(kind, sha256), { after: `find-${kind}` }))); }
      const list = Array.isArray(soundFind.candidates) ? soundFind.candidates : [];
      if (soundFind.confirmed === true && !list.length) parts.push(h("p", { class: "wb-cr-line", text: "Nothing usable was found for those words." }));
      if (list.length) {
        const ul = h("ul", { class: "wb-cr-list", "aria-label": `Sounds found for ${label}` });
        for (const c of list) {
          const li = h("li", { class: "wb-cr-item wb-cr-candidate" }, withMarks(h("p", { class: "wb-cr-line" }), soundCandidateLine(c)));
          if (typeof c.page === "string" && c.page) li.append(withMarks(h("p", { class: "wb-steps-note wb-cr-note wb-cr-page" }), `Page: ${c.page}`));      // text, never a link
          li.append(h("div", { class: "wb-cr-actions" }, button("Listen", () => fetchSound(c.candidate), { key: `listen-${c.candidate}` })));
          if (soundStep && soundStep.candidate === c.candidate) {
            const f = soundStep.fetch || {};
            if (f.message) li.append(h("p", { class: "wb-steps-note wb-cr-note", text: f.message }));
            for (const w of soundWarnings(f.warnings)) li.append(h("p", { class: "wb-cr-line wb-cr-warning", role: "note", text: w }));
            const hash = isPreview(f) ? f.sha256 : "";      // the sha256 of the preview this button is drawn under
            if (f.fetched === false && hash) li.append(h("div", { class: "wb-cr-actions" }, button("Download to listen", () => fetchSound(c.candidate, hash), { after: `listen-${c.candidate}` })));
            if (f.fetched === true) {
              if (soundUrl) li.append(h("audio", { class: "wb-cr-audio", controls: "", src: soundUrl, "aria-label": `Listen to ${c.candidate}` }));
              li.append(h("div", { class: "wb-cr-actions" }, button("Keep", () => keepSound(c.candidate, false))));
            }
            const k = soundStep.keep;
            if (k && k.preview) {
              li.append(h("p", { class: "wb-cr-line", text: `It would be kept as ${k.preview.id}, ${k.preview.licence}.` }));
              if (k.preview.credit) li.append(h("p", { class: "wb-steps-note wb-cr-note wb-cr-credit", text: `Credit: ${k.preview.credit}` }));
              if (typeof k.warning === "string" && k.warning) li.append(h("p", { class: "wb-cr-line wb-cr-warning", role: "note", text: k.warning }));
              li.append(h("div", { class: "wb-cr-actions" }, button("Keep this sound", () => keepSound(c.candidate, true))));
            }
          }
          ul.append(li);
        }
        parts.push(ul);
      }
    }
    return parts;
  }

  /** The sound section, always with its own line. */
  function soundBox(...parts) {
    return section("Sound", ...parts, soundLine ? h("p", { class: "wb-steps-note wb-cr-notice wb-cr-sound-line", role: "status", text: soundLine }) : null);
  }

  function soundSection(view) {
    if (!mediaMay("video-audio-approve")) return null;
    if (!loopback()) return section("Sound", h("p", { class: "wb-steps-note wb-cr-note", text: SOUND_LAN }));      // the choice and the approval of sounds are never taken over the local network: no picker is drawn
    const s = soundView(view.audio);
    const searchParts = () => (mediaMay("audio-find") ? [...soundSearchParts("music", "music"), ...soundSearchParts("sfx", "sound effects")] : []);
    const parts = [h("p", { class: "wb-steps-note wb-cr-note", text: "Music and sound effects come from your own library. A search on the internet sends nothing until you confirm the words." })];
    if (data && data.audio_starter) parts.push(h("p", { class: "wb-steps-note wb-cr-note", text: data.audio_starter }));      // the one line that names the command that fetches the starter sounds (text, never HTML)
    if (!s.music.length && !s.effects.length) {
      parts.push(h("p", { class: "wb-cr-line", text: "Your audio library is empty." }), h("p", { class: "wb-steps-note wb-cr-note", text: importLine(data && data.audio_import) }));
      parts.push(...searchParts());
      return soundBox(...parts);
    }
    parts.push(pickOf("Music under the speech", s.bed ? s.bed.item : "", s.music, (item) => sendEdit(audioBedEdit(item))));
    for (const e of s.events) parts.push(pickOf(`Sound effect at each ${e.event}`, e.item, s.effects, (item) => sendEdit(audioEventEdit(e.event, item))));
    for (const r of s.sfx) {
      const where = r.word !== null ? `word ${r.word}` : `beat ${r.beat}`;
      parts.push(h("p", { class: "wb-cr-line", text: `Added effect ${r.id}: ${r.item} at ${where}${r.lost ? " (its place is gone)" : ""}${r.missing ? " (not in the library any more)" : ""}` }),
        h("div", { class: "wb-cr-actions" }, button("Remove", () => sendEdit(audioSfxRemoveEdit(r.id)))));
    }
    const chosen = Boolean(s.bed) || s.events.some((e) => e.item) || s.sfx.length > 0;
    parts.push(...searchParts());
    parts.push(h("div", { class: "wb-cr-actions" }, button("Read the sounds", readSounds, { disabled: !chosen })));
    if (audioApproval && audioApproval.needed) {
      parts.push(h("p", { class: "wb-cr-line", text: audioApproval.approved ? "These sounds are approved." : `These sounds have the hash ${audioApproval.sha256}.` }));
      for (const line of Array.isArray(audioApproval.lines) ? audioApproval.lines : []) if (typeof line === "string") parts.push(h("p", { class: "wb-steps-note wb-cr-note", text: line }));      // the person's own words, drawn as text
      if (!audioApproval.approved) parts.push(h("div", { class: "wb-cr-actions" }, button("Approve these sounds", approveSounds)));
    }
    return soundBox(...parts);
  }

  function mediaSection(view) {
    const slots = stockSlots(view).filter((s) => s.layout || s.choice === "stock" || s.search);
    const eligible = stockSlots(view);
    if (!eligible.length || !mediaMay("video-media-find")) return null;
    if (!loopback()) return section("Pictures", h("p", { class: "wb-steps-note wb-cr-note", text: MEDIA_LAN }));      // the search, the fetch and the approval are never taken over the local network
    const web = may("video-media-websearch");
    const parts = [h("p", { class: "wb-steps-note wb-cr-note", text: "Pictures come from libraries that allow their reuse; nothing is sent until you confirm the words." + (web ? " " + MEDIA_WEB_NOTE : "") })];
    if (mediaProblem) parts.push(h("p", { class: "wb-form-error wb-cr-problem", role: "alert", text: mediaProblem }));
    const ul = h("ul", { class: "wb-cr-list", "aria-label": "Slots with a picture" });
    for (const s of eligible) ul.append(slotBox(view, s));
    parts.push(ul);
    const ready = slots.length > 0 && slots.every((s) => s.search);
    const actions = h("div", { class: "wb-cr-actions" }, button("Find media", () => findMedia(), { disabled: !ready, key: "find" }));
    if (web) actions.append(button("Search the web", () => searchWeb(), { disabled: !ready, key: "web" }));
    parts.push(actions);
    if (mediaPreview) parts.push(h("p", { class: "wb-cr-line wb-cr-media-words", text: mediaPreview.message || "" }));
    if (isPreview(mediaPreview)) { const { sha256 } = mediaPreview; parts.push(h("div", { class: "wb-cr-actions" }, button("Send the words and search", () => findMedia(sha256), { after: "find" }))); }
    if (webPreview) {
      parts.push(h("p", { class: "wb-cr-line wb-cr-media-words wb-cr-web-words", text: webPreview.message || "" }));
      for (const k of webPreview.skipped || []) parts.push(h("p", { class: "wb-steps-note wb-cr-note", text: `Slot ${k.slot}: ${k.message}` }));
    }
    if (web && isPreview(webPreview)) { const { sha256 } = webPreview; parts.push(h("div", { class: "wb-cr-actions" }, button("Send the words and search the web", () => searchWeb(sha256), { after: "web" }))); }
    if (mediaFound && Array.isArray(mediaFound.skipped)) for (const k of mediaFound.skipped) parts.push(h("p", { class: "wb-steps-note wb-cr-note", text: `Slot ${k.slot}: ${k.message}` }));
    const preview = sheetImage("sheet-preview.png", "The candidates, drawn on a sheet");
    if (preview) parts.push(preview);
    const wanted = slots.filter((s) => candidatesOf(s.slot).length);      // a slot with no candidate is left without a picture: the service takes that
    const picks = wanted.filter((s) => candidatesOf(s.slot).some((c) => c.pick === s.pick));
    const missing = wanted.filter((s) => !picks.includes(s));
    const picked = picks.length > 0 && !missing.length;
    if (mediaFound && picks.length) parts.push(h("div", { class: "wb-cr-actions" }, button("Fetch the picks", previewFetch, { disabled: !picked, key: "fetch", after: "download" })));
    if (mediaFound && picked && isPreview(fetchPreview)) {
      const named = (Array.isArray(fetchPreview.picks) ? fetchPreview.picks : []).map((p) => withMarks(h("li", { class: "wb-cr-line wb-cr-fetch-pick" }), p.title ? `${p.slot}: ${p.title}, from ${p.source} (${p.pick})` : `${p.slot}: ${p.pick}, from ${p.source}`));
      parts.push(h("p", { class: "wb-cr-line wb-cr-fetch-words", role: "status", text: fetchPreview.message }), named.length ? h("ul", { class: "wb-cr-list", "aria-label": "Files to download" }, ...named) : null,
        h("div", { class: "wb-cr-actions" }, button("Download them", fetchPicks, { key: "download", after: "fetch" })));
    }
    if (mediaFound && picks.length && missing.length) parts.push(h("p", { class: "wb-steps-note wb-cr-note wb-cr-missing", text: `Slot ${missing.map((s) => s.slot).join(", ")} still needs a pick.` }));
    const final = sheetImage("sheet.png", "The pictures that were picked");
    if (final) parts.push(final);
    if (mediaFetched) {
      for (const a of mediaFetched.assets || []) {
        const img = a && a.file ? sheetImage(a.file, `The picture for slot ${a.slot}`) : null;
        if (img) parts.push(img);
      }
      for (const line of mediaFetched.provided || []) parts.push(h("p", { class: "wb-steps-note wb-cr-note wb-cr-provided", text: line }));      // "Media provided by <source> (<link>)": plain text, never a link
    }
    if (slots.length) parts.push(h("div", { class: "wb-cr-actions" }, button("Read the media set", readApproval)));      // the set may stand from before this page was open: the service says when there is none
    if (mediaApproval) {
      const summary = approvalSummary(mediaApproval);
      parts.push(h("p", { class: "wb-cr-line", text: summary.approved ? "This media set is approved." : `This set has the hash ${summary.hash}.` }));
      for (const a of summary.assets) parts.push(h("p", { class: "wb-steps-note wb-cr-note", text: `${a.slot}: ${a.source}, ${a.licence}, ${a.width}x${a.height}` }));
      for (const line of (mediaApproval && mediaApproval.provided) || []) parts.push(h("p", { class: "wb-steps-note wb-cr-note wb-cr-provided", text: line }));
      parts.push(...scanParts(mediaApproval.scan));
      if (loopback()) parts.push(...explainParts(mediaApproval.explained));
      if (summary.credits.length) {
        parts.push(h("p", { class: "wb-cr-line", text: MEDIA_CREDIT_LINE }));
        for (const line of summary.credits) parts.push(h("p", { class: "wb-steps-note wb-cr-note wb-cr-credit", text: line }));
      }
      if (summary.own.length) parts.push(h("p", { class: "wb-steps-note wb-cr-note", text: `These files need their own approval: ${summary.own.join(", ")}.` }));
      // nothing is approved unseen; a file found on the web is approved after the set, one by one, below
      if (!summary.approved) parts.push(...(sheetUrls["sheet.png"] ? [h("div", { class: "wb-cr-actions" }, button("Approve the media", approveMedia))] : noPicture("sheet.png")));
      if (summary.approved) {
        for (const slot of summary.own) {
          const info = ownInfo[slot];
          if (!info) continue;
          const box = h("div", { class: "wb-cr-item wb-cr-own" }, h("p", { class: "wb-cr-line", text: `Slot ${slot}` }), h("p", { class: "wb-cr-line wb-cr-warning", role: "note", text: info.warning || "" }));
          box.append(h("p", { class: "wb-steps-note wb-cr-note", text: `Claimed by the page, not checked: ${info.licence_claim || "none stated"}` }));
          if (info.screen_work) box.append(h("p", { class: "wb-steps-note wb-cr-note", text: SCREEN_WORK_LINE }));
          box.append(...scanParts(info.scan));
          const clip = info.file === "sheet.png";      // a clip is shown by the sheet of the set; a picture by the file whose name holds the sha256 that is approved
          const name = clip ? "sheet.png" : `asset-${info.sha256.slice(0, 12)}.png`;
          const img = info.file === name ? sheetImage(name, `The file for slot ${slot}`) : null;
          if (clip) box.append(h("p", { class: "wb-steps-note wb-cr-note", text: CLIP_LINE }));
          if (img) box.append(img, h("div", { class: "wb-cr-actions" }, button("Approve this file", () => approveOwn(slot))));
          else box.append(...noPicture(name));
          parts.push(box);
        }
      }
    }
    if (mediaLine) parts.push(h("p", { class: "wb-steps-note wb-cr-notice", role: "status", text: mediaLine }));
    return section("Pictures", ...parts);
  }

  // ---- drawing ---------------------------------------------------------------------------------------------------------------------------

  function wordsSection(view) {
    const canPick = editable();
    const row = (indices) => {
      const box = h("div", { class: "wb-cr-words" });
      for (const index of indices) {
        const w = wordOf(index);
        if (!w) continue;
        const classes = ["wb-cr-word"];
        if (w.left_out) classes.push("wb-cr-left-out");
        if (w.estimated) classes.push("wb-cr-estimated");
        if (w.edited) classes.push("wb-cr-edited");
        const notes = [];
        if (w.left_out) notes.push(`left out of the captions (${w.left_out})`);
        if (w.estimated) notes.push("its timing is estimated");
        if (w.edited) notes.push("you edited this word");
        const attrs = { class: classes.join(" "), title: notes.length ? `Word ${w.index}: ${notes.join(", ")}` : `Word ${w.index}` };
        if (!canPick) {
          box.append(h("span", attrs, w.text));
          continue;
        }
        const b = h("button", { ...attrs, type: "button", "aria-pressed": String(inSel(w.index)) }, w.text);
        b.disabled = busy;
        b.addEventListener("click", () => {
          if (busy || !editable()) return;
          sel = selection(sel, w.index, view.words);
          fieldText = null;
          focusKey = `word-${w.index}`;
          draw();
        });
        refs.set(`word-${w.index}`, b);
        box.append(b);
      }
      return box;
    };
    const shown = new Set();
    const rows = [];
    for (const chunk of view.chunks || []) {
      const list = Array.isArray(chunk.words) ? chunk.words : [];
      list.forEach((i) => shown.add(i));
      rows.push(row(list));
    }
    const rest = view.words.map((w) => w.index).filter((i) => !shown.has(i));
    const parts = [...rows];
    if (rest.length) parts.push(h("p", { class: "wb-steps-note wb-cr-note", text: "Left out of the captions:" }), row(rest));
    if (!view.words.length) parts.push(h("p", { class: "wb-steps-note wb-cr-note", text: "There are no words." }));
    if (canPick) parts.push(selectionTools(view));
    return section("Words", ...parts);
  }

  function selectionTools(view) {
    const tools = h("div", { class: "wb-cr-tools" });
    if (!sel) {
      tools.append(h("p", { class: "wb-steps-note wb-cr-note", text: "Select a word to change it, merge it with the next, or anchor a beat or an animation to it." }));
      return tools;
    }
    const single = sel.from === sel.to;
    const own = view.words.filter((w) => w.index >= sel.from && w.index <= sel.to).map((w) => w.text).join(" ");
    const value = fieldText === null ? own : fieldText;
    tools.append(h("p", { class: "wb-cr-range", role: "status", text: rangeText(sel) }));
    tools.append(h("div", { class: "wb-cr-actions" },
      button("One more word", () => { sel = grow(sel, view.words); fieldText = null; focusKey = "grow"; draw(); }, { key: "grow" }),
      button("One word less", () => { sel = shrink(sel); fieldText = null; focusKey = "shrink"; draw(); }, { key: "shrink" })));
    const mergeable = !single && sameSegment(sel, view.words);
    if (single || mergeable) {
      const field = h("input", { class: "pui-input wb-field-input wb-cr-field", type: "text", value, "aria-label": single ? "Text of the word" : "Text of the merged words" });
      field.value = value;
      field.disabled = busy;
      field.addEventListener("input", () => { fieldText = field.value; });
      const actions = h("div", { class: "wb-cr-actions" });
      if (single) {
        actions.append(
          button("Save the word", () => sendEdit(editOf("edit", sel, view.words, fieldText === null ? own : fieldText))),
          button("Remove the word", () => sendEdit(editOf("delete", sel, view.words))));
      } else {
        actions.append(button("Merge the words", () => sendEdit(editOf("merge", sel, view.words, fieldText === null ? own : fieldText))));
      }
      tools.append(field, actions);
      if (single) tools.append(h("p", { class: "wb-steps-note wb-cr-note", text: "A text with spaces splits the word into several." }));
    } else {
      tools.append(h("p", { class: "wb-steps-note wb-cr-note", text: "These words are in different segments: they cannot be merged." }));
    }
    return tools;
  }

  function retakesSection(view) {
    if (!view.retakes.length) return null;
    const list = h("ul", { class: "wb-cr-list", "aria-label": "Retakes" });
    for (const r of view.retakes) {
      const why = r.decided === "rule" && RETAKE_REASONS[r.reason] ? ` (${RETAKE_REASONS[r.reason]})` : "";
      const li = h("li", { class: "wb-cr-item" },
        h("p", { class: "wb-cr-line", text: `Retake ${r.id}: ${r.kind}, ${r.seconds} s, words ${r.word_from} to ${r.word_to}, ${retakeState(r)}${why}` }),
        h("p", { class: r.confirmed ? "wb-cr-line wb-cr-retake-words wb-cr-cut" : "wb-cr-line wb-cr-retake-words", text: wordsText(view.words, r.word_from, r.word_to) }));
      if (editable()) li.append(h("div", { class: "wb-cr-actions" }, button(r.confirmed ? "Keep it" : "Cut it", () => sendEdit(retakeEdit(r.id, !r.confirmed)))));
      list.append(li);
    }
    return section("Retakes", list);
  }

  function beatWords(b) {
    const span = b.word_from === null || b.word_from === undefined ? "" : ` over words ${b.word_from} to ${b.word_to}`;
    const status = [];
    if (b.anchored) status.push(`anchored${span}`);
    else if (b.matched) status.push(`matched${span}`);
    else if (b.below_threshold) status.push("below the threshold: no words matched");
    else status.push("not matched");
    if (b.dropped) status.push("overlay dropped");
    return status.join(", ");
  }

  function beatsSection(view) {
    if (!view.beats.length) return null;
    const list = h("ul", { class: "wb-cr-list", "aria-label": "Beats" });
    for (const b of view.beats) {
      const score = typeof b.score === "number" ? `, score ${b.score.toFixed(2)}` : "";
      const li = h("li", { class: "wb-cr-item" }, h("p", { class: "wb-cr-line", text: `Beat ${b.beat}: ${b.preset}${score}; ${beatWords(b)}` }));
      if (editable()) {
        const actions = h("div", { class: "wb-cr-actions" });
        if (sel) actions.append(button("Anchor to the selected words", () => sendEdit(anchorEdit(b.beat, sel))));
        if (b.anchored) actions.append(button("Clear the anchor", () => sendEdit(clearAnchor(b.beat))));
        actions.append(button(b.dropped ? "Keep the overlay" : "Drop the overlay", () => sendEdit(overlayEdit(b.beat, !b.dropped))));
        li.append(actions);
      }
      list.append(li);
    }
    return section("Beats", list);
  }

  function overlapOf(view, a) {
    const hit = view.beats.find((b) => !b.dropped && b.word_from !== null && b.word_to !== null && a.word_from !== null
      && b.word_from <= a.word_to && b.word_to >= a.word_from);
    return hit ? `, overlaps beat ${hit.beat}` : ", overlaps a beat";
  }

  function animationsSection(view) {
    const parts = [];
    if (view.animations.length) {
      const list = h("ul", { class: "wb-cr-list", "aria-label": "Animations" });
      for (const a of view.animations) {
        const text = `${a.block} over words ${a.word_from} to ${a.word_to}${a.lost ? ", lost" : ""}${a.overlaps_beat ? overlapOf(view, a) : ""}`;
        const li = h("li", { class: "wb-cr-item" }, h("p", { class: "wb-cr-line", text }));
        const made = director().items[a.id];      // VQ-P8e: a card the director proposed shows where its text comes from and why, as plain text
        if (made && made.mark) li.append(h("p", { class: "wb-steps-note wb-cr-note wb-cr-director-mark", text: made.mark }));
        if (made && made.why) li.append(h("p", { class: "wb-steps-note wb-cr-note wb-cr-director-why", text: made.why }));
        if (editable()) li.append(h("div", { class: "wb-cr-actions" }, button("Remove", () => sendEdit(removeAnimation(a.id)))));
        list.append(li);
      }
      parts.push(list);
    } else {
      parts.push(h("p", { class: "wb-steps-note wb-cr-note", text: "No animation yet." }));
    }
    // the director may propose effects and transitions, and each is drawn in the video
    const effects = [...(Array.isArray(view.effects) ? view.effects : []).map((e) => ({ id: e.id, line: effectLine(e), edit: removeEffect(e.id) })),
      ...(Array.isArray(view.transitions) ? view.transitions : []).map((t) => ({ id: t.id, line: transitionLine(t), edit: removeTransition(t.id) }))];
    if (effects.length) {
      const list = h("ul", { class: "wb-cr-list", "aria-label": "Effects" });
      for (const e of effects) {
        const li = h("li", { class: "wb-cr-item" }, h("p", { class: "wb-cr-line", text: e.line }));
        const made = director().items[e.id];
        if (made && made.why) li.append(h("p", { class: "wb-steps-note wb-cr-note wb-cr-director-why", text: made.why }));
        if (editable()) li.append(h("div", { class: "wb-cr-actions" }, button("Remove", () => sendEdit(e.edit))));
        list.append(li);
      }
      parts.push(list);
    }
    parts.push(...directorParts());
    if (editable()) parts.push(addSection(view));
    return section("Animations", ...parts);
  }

  function director() {
    return directorView(data && data.director);
  }

  /** The looks of the video (VQ-P10b): the look of the whole video, each look of the renderer with its picture once the stills are drawn and the buttons that apply it to the whole video or to the selected words,
   *  and the spans of words that have a look of their own. Read-only: names and pictures, no button. */
  function looksSection(view) {
    const looks = looksView(view);
    if (!looks.available.length) return null;
    const nameOf = (id) => (looks.available.find((a) => a.id === id) || { name: id }).name;
    const parts = [h("p", { class: "wb-cr-line wb-cr-look-video", text: looks.video ? `Whole video: ${nameOf(looks.video)}` : "Whole video: no look" })];
    const ul = h("ul", { class: "wb-cr-list wb-cr-looks", "aria-label": "Looks" });
    for (const a of looks.available) {
      const li = h("li", { class: "wb-cr-item wb-cr-look" }, h("p", { class: "wb-cr-line", text: a.name }));
      const file = looks.stills && looks.stills.looks[a.id];
      if (file && lookUrls[file]) li.append(h("img", { class: "wb-cr-still wb-cr-look-still", src: lookUrls[file], alt: `The still of the recording with the look ${a.name}` }));
      if (editable()) {
        li.append(h("div", { class: "wb-cr-actions" },
          button("Whole video", () => sendEdit(gradeEdit(a.id)), { name: `Whole video: ${a.name}` }),
          button("Selected words", () => sendEdit(gradeSpanEdit(a.id, sel)), { disabled: !sel, name: `Selected words: ${a.name}` })));
      }
      ul.append(li);
    }
    parts.push(ul);
    if (editable() && !sel) parts.push(h("p", { class: "wb-steps-note wb-cr-note wb-cr-look-hint", text: "Select the words first, to put a look on them." }));      // why "Selected words" is disabled
    if (editable() && looks.video) parts.push(h("div", { class: "wb-cr-actions" }, button("No look", () => sendEdit(clearGradeEdit()))));
    if (looks.spans.length) {
      const list = h("ul", { class: "wb-cr-list", "aria-label": "Looks over words" });
      for (const span of looks.spans) {
        const text = span.lost ? `${span.name}: Its words are gone: remove it.` : `${span.name}: ${wordsText(view.words, span.wordFrom, span.wordTo)}`;
        const li = h("li", { class: "wb-cr-item wb-cr-look-span" }, h("p", { class: "wb-cr-line", text }));
        const made = director().items[span.id];
        if (made && made.mark) li.append(h("p", { class: "wb-steps-note wb-cr-note wb-cr-director-mark", text: made.mark }));
        if (made && made.why) li.append(h("p", { class: "wb-steps-note wb-cr-note wb-cr-director-why", text: made.why }));
        if (editable()) li.append(h("div", { class: "wb-cr-actions" }, button("Remove", () => sendEdit(removeGradeEdit(span.id)), { name: `Remove ${span.name}` })));
        list.append(li);
      }
      parts.push(list);
    }
    if (!loopback()) parts.push(h("p", { class: "wb-steps-note wb-cr-note", text: LAN_MEDIA }));      // the stills are frames of the recording: this computer's own page only
    else if (editable() && may("video-look-stills") && data.still !== null && data.still !== undefined) parts.push(h("div", { class: "wb-cr-actions" }, button("Show the looks on my frame", showLooks)));
    if (lookLine && loopback()) parts.push(h("p", { class: "wb-steps-note wb-cr-note", text: lookLine }));
    if (loopback()) for (const k of lookSkipped) parts.push(h("p", { class: "wb-steps-note wb-cr-note", text: `Slot ${k.slot}: ${k.message}` }));
    return section("Look", ...parts);
  }

  /** The director's proposal (VQ-P8e): the button, said with what it sends and to whom; after a proposal, what could not be applied, the note that the skill is not proven, and a field for the person's words with
   *  "Ask for changes". Only at the review, only when the service offers it and the page may call it. */
  function directorParts() {
    const view = director();
    const out = [];
    if (view.note) out.push(h("p", { class: "wb-steps-note wb-cr-note wb-cr-director-note", text: view.note }));
    for (const line of view.notApplied) out.push(h("p", { class: "wb-steps-note wb-cr-note wb-cr-director-left", text: line }));
    if (!(editable() && modeNow() === "review" && loopback() && view.available && may("video-direct"))) return out;
    out.push(h("p", { class: "wb-steps-note wb-cr-note wb-cr-director-sent", text: view.sent }));
    out.push(h("div", { class: "wb-cr-actions" }, button(view.button, () => proposeEdit(""))));
    if (view.revisable) {
      const field = h("input", { class: "pui-input wb-field-input wb-cr-field wb-cr-director-field", type: "text", maxlength: "1000", "aria-label": "What to change" });
      field.value = reviseText;
      // off while the field is empty: with no words it would start a whole new proposal, which is paid for
      const revise = button(view.reviseButton, () => { if (reviseText.trim()) proposeEdit(reviseText.trim()); }, { disabled: !reviseText.trim() });
      field.addEventListener("input", () => { reviseText = field.value; revise.disabled = busy || !reviseText.trim(); });
      out.push(h("div", { class: "wb-cr-actions" }, field, revise));
    }
    return out;
  }

  /** Ask the director for the edit (or, with the person's words, for a revision of its last proposal): a job; its result says how many edits were applied, and the review is read again. */
  function proposeEdit(words) {
    const hash = director().sha256;      // of what the review shows would be sent: with another, nothing runs
    return mediaStep(pressed(hash, (more) => env.api.videoDirect(project(), task, words, hash, more)), "video-direct", ["direct"]);
  }

  async function directDone(result) {
    if (result.confirmed !== true) {      // nothing ran: the person's words stay, and the review is read again for what would be sent now; no second press is made for them
      await read(true);
      if (typeof result.stale !== "string") failure = NOT_SENT;      // the review held no sha256, so no `stale` sentence came either: the press is not left silent
      return;
    }
    reviseText = "";
    notice = result && typeof result.message === "string" ? result.message : "";
    busy = false;
    stepOp = "";
    await read(true);
  }

  function addSection(view) {
    const box = h("div", { class: "wb-cr-add" });
    const max = catalogue && Number.isFinite(catalogue.animations_max) ? catalogue.animations_max : null;
    if (max !== null && view.counts.animations >= max) {
      box.append(h("p", { class: "wb-steps-note wb-cr-note", text: `This video has the most animations it can have (${max}).` }));
      return box;
    }
    box.append(h("div", { class: "wb-cr-actions" }, button(catalogueOpen ? "Hide the catalogue" : "Add an animation", async () => {
      if (busy) return;
      if (catalogueOpen) {
        catalogueOpen = false;
        addFor = null;
        draw();
        return;
      }
      catalogueOpen = true;
      draw();
      await readCatalogue();
      draw();
    })));
    if (catalogueOpen && catalogue) box.append(catalogueView(view));
    return box;
  }

  function catalogueView(view) {
    const blocks = Array.isArray(catalogue.blocks) ? catalogue.blocks : [];
    const order = [...blocks.filter((b) => b.addable), ...blocks.filter((b) => !b.addable)];
    const list = h("ul", { class: "wb-cr-list wb-cr-catalogue", "aria-label": "Animation catalogue" });
    for (const entry of order) {
      const li = h("li", { class: "wb-cr-item" }, h("p", { class: "wb-cr-line" }, h("strong", { text: entry.name })));
      if (entry.use_when) li.append(h("p", { class: "wb-steps-note wb-cr-note", text: entry.use_when }));
      const sample = sampleLine(entry);
      if (sample) li.append(h("p", { class: "wb-steps-note wb-cr-note", text: sample }));
      if (entry.addable) {
        li.append(h("div", { class: "wb-cr-actions" }, button("Use this", () => {
          if (busy) return;
          addFor = entry;
          typed = {};
          layoutExtra = { show: "", search: "", want: "image" };
          formProblem = "";
          draw();
        })));
        if (addFor && addFor.name === entry.name) li.append(paramForm(view, entry));
      } else {
        li.append(h("p", { class: "wb-steps-note wb-cr-why", text: WHY_TEXT[entry.why] || "It cannot be added now." }));
      }
      list.append(li);
    }
    return list;
  }

  function layoutExtraFields(form) {
    const show = h("input", { class: "pui-input wb-field-input wb-cr-field", type: "text", maxlength: "80", "aria-label": "What it shows" });
    show.value = layoutExtra.show;
    const search = h("input", { class: "pui-input wb-field-input wb-cr-field", type: "text", maxlength: "60", "aria-label": "Search words (English)" });
    search.value = layoutExtra.search;
    const want = h("select", { class: "pui-input wb-field-input wb-cr-field", "aria-label": "Looking for" }, ...WANT_KINDS.map((k) => h("option", { value: k }, k)));
    want.value = layoutExtra.want;
    for (const node of [show, search, want]) node.disabled = busy;
    const keep = () => { layoutExtra = { show: show.value, search: search.value, want: want.value }; };
    show.addEventListener("input", keep);
    search.addEventListener("input", keep);
    want.addEventListener("change", keep);
    form.append(h("label", { class: "wb-cr-label" }, "What it shows (optional)", show), h("label", { class: "wb-cr-label" }, "Search words (optional)", search),
      h("label", { class: "wb-cr-label" }, "Looking for", want),
      h("p", { class: "wb-steps-note wb-cr-note", text: "Its picture is chosen below, in Pictures, after the words are saved." }));
  }

  function paramForm(view, entry) {
    const layout = entry.kind === "layout";
    const fields = layout ? layoutFieldsOf(entry) : fieldsOf(entry);
    const form = h("div", { class: "wb-cr-form" });
    if (fields.unsupported) {
      form.append(h("p", { class: "wb-steps-note wb-cr-why", text: WHY_TEXT.slot }));
      return form;
    }
    form.append(h("p", { class: "wb-cr-range", text: sel ? `Over ${rangeText(sel).toLowerCase()}` : "Select the words first" }));
    for (const f of fields) {
      const label = h("label", { class: "wb-cr-label" }, `${f.name}${f.required ? " (required)" : ""}`);
      let input;
      if (f.type === "choice") {
        input = h("select", { class: "pui-input wb-field-input wb-cr-field" }, ...(f.required ? [] : [h("option", { value: "" }, "(none)")]), ...f.values.map((v) => h("option", { value: v }, v)));
        input.value = typed[f.name] !== undefined ? typed[f.name] : (f.required && f.values.length ? f.values[0] : "");
        if (f.required && typed[f.name] === undefined && f.values.length) typed[f.name] = f.values[0];
      } else {
        input = h("input", { class: "pui-input wb-field-input wb-cr-field", type: f.type === "number" ? "number" : "text", ...(f.type === "text" && f.max ? { maxlength: String(f.max) } : {}) });
        input.value = typed[f.name] !== undefined ? typed[f.name] : "";
      }
      input.disabled = busy;
      const update = () => { typed[f.name] = input.value; };
      input.addEventListener("input", update);
      input.addEventListener("change", update);
      label.append(input);
      form.append(label);
      if (f.type === "icon" || f.type === "color") form.append(h("p", { class: "wb-steps-note wb-cr-note", text: OPTIONAL_HINT }));
      if (f.type === "text" && f.maxItems) form.append(h("p", { class: "wb-steps-note wb-cr-note", text: `Up to ${f.maxItems} parts, separated by " | ".` }));
    }
    if (layout) layoutExtraFields(form);
    if (formProblem) form.append(h("p", { class: "wb-form-error wb-cr-problem", role: "alert", text: formProblem }));
    form.append(h("div", { class: "wb-cr-actions" }, button("Add the animation", () => {
      if (busy || !sel || !editable()) return;
      const made = paramsOf(fields, typed);
      if (made.problem) {
        formProblem = made.problem;
        draw();
        return;
      }
      if (layout && layoutExtra.search) {
        const problem = searchProblem(layoutExtra.search);
        if (problem) {
          formProblem = problem;
          draw();
          return;
        }
      }
      formProblem = "";
      sendEdit(layout ? addLayout(entry.name, made.params, sel, layoutExtra.show.trim(), layoutExtra.search.trim(), layoutExtra.want) : addAnimation(entry.name, made.params, sel));
    }, { disabled: !sel })));
    return form;
  }

  function stillSection() {
    if (!data || data.still === null || data.still === undefined) return null;
    const parts = [];
    if (stillUrl) parts.push(h("img", { class: "wb-cr-still", src: stillUrl, alt: "The still of the recording, with the face box" }));
    if (stillLine) parts.push(h("p", { class: "wb-steps-note wb-cr-note", text: stillLine }));
    return parts.length ? section("Still", ...parts) : null;
  }

  /** The slots, only where Pictures does not list them (not on the local network, or with no search of pictures here): they are changed there, so they are not among what cannot be. */
  function slotsSection(view) {
    const slots = Array.isArray(view.slots) ? view.slots : [];
    if (!slots.length || (mediaMay("video-media-find") && loopback())) return null;
    return section("Picture slots",
      ...slots.map((s) => h("p", { class: "wb-steps-note wb-cr-note",
        text: `Slot ${s.slot}: ${s.type === "image|clip" ? "image or clip" : s.type}${typeof s.beat === "number" ? `, beat ${s.beat}` : ""}${s.description ? `, ${s.description}` : ""}` })));
  }

  function fixedSection(view) {
    return section("Set when the video was made",
      h("p", { class: "wb-steps-note wb-cr-note", text: `Face area: ${view.face_box ? "set" : "not set"}` }),
      h("p", { class: "wb-steps-note wb-cr-note", text: `Cover: ${Number.isFinite(view.cover_offset_ms) ? `${view.cover_offset_ms / 1000} s into the video` : "not set"}` }),
      h("p", { class: "wb-steps-note wb-cr-note", text: `Theme: ${typeof view.theme === "string" ? view.theme : "not set"}` }),
      h("p", { class: "wb-steps-note wb-cr-note", text: FIXED_LINE }));
  }

  function footer() {
    const mode = modeNow();
    const foot = h("div", { class: "wb-cr-footer" });
    if (mode === "review" && may("answer") && may("video-run")) {
      foot.append(button("Continue", continueVideo, { extra: "pui-solid pui-theme", busyLabel: true }));
    }
    if (mode === "draft" && may("video-draft-approve") && may("answer") && may("video-run") && loopback()) {
      foot.append(button("Render it", renderIt, { extra: "pui-solid pui-theme", busyLabel: true }));
    }
    if (sawDraft && edited && mode !== "draft") {
      foot.append(h("p", { class: "wb-steps-note wb-cr-note", text: DRAFT_AGAIN_LINE }));
      if (may("video-run")) foot.append(button("Make a new draft", renderAgain, { busyLabel: true }));
    }
    if (mode === "gate" && edited) {
      foot.append(h("p", { class: "wb-steps-note wb-cr-note", text: GATE_LINE }));
      if (may("video-run")) foot.append(button("Render again", renderAgain, { busyLabel: true }));
    }
    if (!canEdit(mode)) foot.append(h("p", { class: "wb-steps-note wb-cr-note", text: READ_ONLY_LINE }));
    foot.append(button("Close", close, { always: true, key: "close" }));
    return foot;
  }

  function draw() {
    refs.clear();
    drawn = {};
    const parts = [];
    let topNotice = null;
    let topFailure = null;
    if (loading && !data) {
      parts.push(h("p", { class: "wb-steps-note", role: "status", text: "Loading the captions..." }));
    } else if (!data) {
      parts.push(h("p", { class: "notice pui-soft pui-error wb-notice-card", role: "alert", text: readError || "The captions could not be read." }));
    } else {
      const view = data.view;
      parts.push(h("p", { class: "wb-cr-counts", text: countsText(view.counts) }));
      if (notice) parts.push((topNotice = h("p", { class: "wb-steps-note wb-cr-notice", role: "status", text: notice })));
      if (typedKept) parts.push(typedLine());
      if (failure) parts.push((topFailure = h("p", { class: "notice pui-soft pui-error wb-notice-card", role: "alert", text: failure })));
      const still = stillSection();
      const at = busy ? STEP_PARTS[stepOp] : undefined;
      for (const [name, piece] of [["draft", draftSection()], ["still", still], ["words", wordsSection(view)], ["retakes", retakesSection(view)], ["beats", beatsSection(view)],
        ["animations", animationsSection(view)], ["looks", looksSection(view)], ["media", mediaSection(view)], ["slots", slotsSection(view)], ["sound", soundSection(view)], ["fixed", fixedSection(view)]]) {
        if (!piece) continue;
        if (name === at) {
          piece.setAttribute("aria-busy", "true");
          piece.append(h("p", { class: "wb-steps-note wb-cr-running", role: "status", text: STEP_LINE }));
        }
        parts.push(piece);
      }
      if (at === "foot") parts.push(h("p", { class: "wb-steps-note wb-cr-running", role: "status", text: STEP_LINE }));
    }
    if (!data) {
      if (notice) parts.push(h("p", { class: "wb-steps-note wb-cr-notice", role: "status", text: notice }));
      if (typedKept) parts.push(typedLine());
      if (!loading && readError && seenRevision !== null) parts.push(h("div", { class: "wb-cr-actions" }, button("Try again", () => { loading = true; draw(); read(false); }, { always: true })));
    }
    parts.push(data ? footer() : h("div", { class: "wb-cr-footer" }, button("Close", close, { always: true, key: "close" })));
    let shown = parts.filter(Boolean);
    const moved = [];
    const atRow = (top, attrs) => {
      const line = h("p", attrs);
      if (!top || !atPressed(line)) return;
      shown = shown.filter((part) => part !== top);
      moved.push(line);
    };
    if (failure) atRow(topFailure, { class: "notice pui-soft pui-error wb-notice-card wb-cr-at", role: "alert", text: failure });
    if (busy && notice && notice !== STILL_RUNNING) atRow(topNotice, { class: "wb-steps-note wb-cr-notice wb-cr-at", role: "status", text: notice });
    body.replaceChildren(...shown);
    // brought into view once, when it is new: a redraw while the person reads elsewhere must not take them back
    const said = moved.map((line) => line.textContent).join("\n");
    if (said && said !== scrolledTo) for (const line of moved) if (typeof line.scrollIntoView === "function") line.scrollIntoView({ block: "nearest" });
    scrolledTo = said;
    const target = refs.get(focusKey);
    if (target && !target.disabled && typeof target.focus === "function") target.focus();
    if (!busy && !loading) focusKey = "";      // while a step runs, its control is off: the keyboard goes back to it when it is on again
  }

  const typedLine = () => h("p", { class: "wb-steps-note wb-cr-typed", text: `What you typed: ${typedKept}` });

  /** The pictures and the listen copy of what was kept, asked for again. */
  async function redraw(mine) {
    try {
      if (mediaFound && mediaFound.sheet && !mediaFetched) await loadSheet(mediaFound.sheet, mine);
      if (mediaFetched) await loadPictures(mine, mediaFetched);
      if (soundStep && soundStep.fetch.listen) await loadListen(mine, soundStep.fetch.listen);
    } catch (e) {
      if (mine === generation) failure = failureText(e);
    }
    if (mine === generation) draw();
  }

  return {
    el,
    /** Open the review of the video whose task is `task`, in `mode` ("review", "gate" or null); the service's own mode wins. */
    async open(openTask, mode) {
      cleanup();
      control = typeof AbortController === "function" ? new AbortController() : null;
      openedProject = env.project;
      openedEntry = env.entry ? env.entry() : null;
      task = openTask;
      argMode = mode === undefined ? null : mode;
      data = null;
      seenRevision = null;
      readError = "";
      sel = null;
      fieldText = null;
      edited = false;
      sawDraft = false;
      notice = "";
      failure = "";
      stillLine = "";
      catalogue = null;
      catalogueOpen = false;
      addFor = null;
      typed = {};
      formProblem = "";
      mediaPreview = null;
      mediaFound = null;
      mediaFetched = null;
      mediaApproval = null;
      audioApproval = null;
      webPreview = null;
      explainPreview = null;
      ownInfo = {};
      mediaLine = "";
      fetchPreview = null;
      mediaProblem = "";
      wordsTyped = {};
      pressedKeys = [];
      revokeLooks();
      lookLine = "";
      lookSkipped = [];
      soundTyped = { music: "", sfx: "" };
      reviseText = "";
      typedKept = "";
      focusKey = "";
      layoutExtra = { show: "", search: "", want: "image" };
      const key = keyOf();
      const before = kept(key);
      soundFind = before ? before.soundFind : null;
      soundStep = before ? before.soundStep : null;
      const left = running(key);
      if (left) {
        busy = true;
        notice = STILL_RUNNING;
      }
      loading = true;
      draw();
      if (!el.open && typeof el.showModal === "function") el.showModal();
      const mine = generation;
      await read(false);
      if (before && mine === generation) await redraw(mine);
      if (mine === generation) await loadSet();
      if (left && mine === generation) waitFor(key, left);      // not waited for here: the dialog is open and drawn
    },
  };
}
