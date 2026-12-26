// The caption review's pure part (package V1c-2): which words are selected, the closed edit objects the dialog sends (the objects of runtime/captions.py), the fields of
// a catalogue block's parameters and the rules that check what a person typed there. No DOM, no client and no state: longform/lobby-captions.js draws and sends. The page
// only builds the shapes the service accepts; the service (captions-edit) decides again, and its sentence for a refusal is shown as it came.

import { byteSize } from "../format.js";
/** The word of a view's `words` with this `index` (the list is in order, but an index is a number the service gave, not a position), or undefined. */
function wordAt(words, index) {
  return (Array.isArray(words) ? words : []).find((w) => w && w.index === index);
}

/** The selection after a click on the word `index`: a click starts a new range at that word. A word the list does not hold leaves the selection as it was. */
export function selection(prev, index, words) {
  return wordAt(words, index) ? { from: index, to: index } : (prev || null);
}

/** The range with one more word on its right, within the segment of its last word; unchanged at the segment's end or at the end of the list. */
export function grow(sel, words) {
  if (!sel) return sel;
  const last = wordAt(words, sel.to);
  const next = wordAt(words, sel.to + 1);
  if (!last || !next || next.segment !== last.segment) return sel;
  return { from: sel.from, to: sel.to + 1 };
}

/** The range with one word less on its right; never below one word. */
export function shrink(sel) {
  if (!sel || sel.to <= sel.from) return sel;
  return { from: sel.from, to: sel.to - 1 };
}

/** True when every word of the range is in the list and they all share one `segment` (a merge is refused across segments). */
export function sameSegment(sel, words) {
  if (!sel) return false;
  const first = wordAt(words, sel.from);
  if (!first) return false;
  for (let i = sel.from; i <= sel.to; i += 1) {
    const w = wordAt(words, i);
    if (!w || w.segment !== first.segment) return false;
  }
  return true;
}

/**
 * The closed edit of a word action, or null when the action does not fit the selection: "edit" {op, index, text} and "delete" {op, index} need one word;
 * "merge" {op, from, to, text} needs two or more words of one segment.
 */
export function editOf(kind, sel, words, text) {
  if (!sel) return null;
  if (kind === "edit" && sel.from === sel.to) return { op: "edit", index: sel.from, text: String(text) };
  if (kind === "delete" && sel.from === sel.to) return { op: "delete", index: sel.from };
  if (kind === "merge" && sel.from < sel.to && sameSegment(sel, words)) return { op: "merge", from: sel.from, to: sel.to, text: String(text) };
  return null;
}

/** Cut (confirmed true) or keep (false) one proposed retake. */
export function retakeEdit(id, confirmed) {
  return { op: "retake", id, confirmed: Boolean(confirmed) };
}

/** Anchor a beat to the selected words. */
export function anchorEdit(beat, sel) {
  return { op: "anchor", beat, word_from: sel.from, word_to: sel.to };
}

/** Clear the anchor of a beat. */
export function clearAnchor(beat) {
  return { op: "anchor", beat, clear: true };
}

/** Drop (true) or keep (false) the overlay of a beat. */
export function overlayEdit(beat, dropped) {
  return { op: "overlay", beat, dropped: Boolean(dropped) };
}

/** The kinds of effect of a review, each by the name a person reads (= captions.py EFFECT_KINDS; a test compares). */
const EFFECT_NAMES = { punch: "Zoom in", flash: "Flash", dip: "Dip", mono: "Black and white", tint: "Colour tint" };

export const effectLine = (e) => `${EFFECT_NAMES[e.kind] || "Effect"}${e.lost || e.word_from === null ? ": its words are gone" : ` over words ${e.word_from} to ${e.word_to}`}`;

/** The same for the transitions (= captions.py TRANSITION_KINDS; a test compares): one stands at a word, or at a beat. */
const TRANSITION_NAMES = { glitch: "Glitch", bloom: "Bloom", zoom_blur: "Zoom blur", blur_to_card: "Blur to a card", dip: "Dip", slide: "Slide", zoom: "Zoom" };

export function transitionLine(t) {
  const at = t.lost ? ": its place is gone" : t.beat !== undefined ? ` at beat ${t.beat}` : ` at word ${t.word}`;
  return `${TRANSITION_NAMES[t.kind] || "A"} transition${at}`;
}

export function removeTransition(id) {
  return { op: "transition", id, remove: true };
}

export function removeEffect(id) {
  return { op: "effect", id, remove: true };
}

/** Remove one animation of the review. */
export function removeAnimation(id) {
  return { op: "animation", id, remove: true };
}

/** Add an animation of the catalogue block `block` over the selected words, with the parameters typed. */
export function addAnimation(block, params, sel) {
  return { op: "animation", block, params, word_from: sel.from, word_to: sel.to };
}

/** Set the look of the whole video (VQ-P10b). */
export function gradeEdit(look) {
  return { op: "grade", look };
}

/** Clear the look of the whole video. */
export function clearGradeEdit() {
  return { op: "grade", clear: true };
}

/** A look over the selected words. */
export function gradeSpanEdit(look, sel) {
  return { op: "grade", look, word_from: sel.from, word_to: sel.to };
}

/** Remove one look span. */
export function removeGradeEdit(id) {
  return { op: "grade", id, clear: true };
}

/** Make a cutaway follow (true) or not follow (false) the look of its words. */
export function slotGradeEdit(slot, follow) {
  return { op: "slot_grade", slot, follow: Boolean(follow) };
}

const isId = (v) => typeof v === "string" && /^[a-z0-9-]{1,32}$/.test(v);
const isName = (v) => typeof v === "string" && /^still-[0-9a-f]{12}\.png$/.test(v);

/**
 * What the looks section draws, from `view.looks` of captions-read: {video: the look id of the whole video or null, available: [{id, name}] in the renderer's order, spans: [{id, look, name,
 * wordFrom, wordTo, lost}], stills: null or {face, looks: {id: file name}, slots: {slot: file name}}}. Only strings of the closed shapes, whole numbers and booleans are kept.
 */
export function looksView(view) {
  const l = view && typeof view === "object" && view.looks && typeof view.looks === "object" ? view.looks : {};
  const available = (Array.isArray(l.available) ? l.available : []).filter((a) => a && isId(a.id)).map((a) => ({ id: a.id, name: typeof a.name === "string" && a.name ? a.name : a.id }));
  const nameOf = (id) => (available.find((a) => a.id === id) || { name: id }).name;
  const int = (v) => (Number.isInteger(v) ? v : null);
  const spans = (Array.isArray(l.spans) ? l.spans : []).filter((s) => s && typeof s.id === "string" && isId(s.look)).map((s) => ({
    id: s.id, look: s.look, name: nameOf(s.look), wordFrom: int(s.word_from), wordTo: int(s.word_to), lost: s.lost === true,
  }));
  const raw = l.stills && typeof l.stills === "object" ? l.stills : null;
  let stills = null;
  if (raw && isName(raw.face)) {
    const pick = (map, key) => Object.fromEntries(Object.entries(map && typeof map === "object" ? map : {}).filter(([k, v]) => key(k) && isName(v)));
    stills = { face: raw.face, looks: pick(raw.looks, isId), slots: pick(raw.slots, (k) => typeof k === "string" && k.length > 0 && k.length <= 64) };
  }
  return { video: isId(l.video) ? l.video : null, available, spans, stills };
}

const FIELD_TYPES = Object.freeze(["text", "choice", "number", "icon", "color"]);

/**
 * The form fields of a catalogue entry, in the entry's order: [{name, type, required, max, maxItems, values}] for the types text, choice, number, icon and color.
 * An optional parameter of another type is left out. A required parameter of another type (an image or a clip: a slot) cannot be typed: the list is empty and its
 * `unsupported` is true. The list always has an `unsupported` boolean.
 */
export function fieldsOf(entry) {
  const specs = entry && entry.params && typeof entry.params === "object" ? entry.params : {};
  const fields = [];
  fields.unsupported = false;
  for (const [name, spec] of Object.entries(specs)) {
    const type = spec && typeof spec === "object" ? spec.type : undefined;
    const known = typeof type === "string" && FIELD_TYPES.includes(type);
    if (!known) {
      if (spec && spec.required) {
        const none = [];
        none.unsupported = true;
        return none;
      }
      continue;
    }
    fields.push({
      name,
      type,
      required: Boolean(spec.required),
      max: Number.isFinite(spec.max) ? spec.max : null,
      maxItems: Number.isFinite(spec.max_items) ? spec.max_items : null,
      values: Array.isArray(spec.values) ? spec.values.map(String) : [],
    });
  }
  return fields;
}

/**
 * The params object for `addAnimation` from what was typed (`typed` maps a field name to its text): {params}, or {problem} with the sentence to show. A required
 * field left empty, a text longer than its `max`, more " | " parts than `maxItems`, a choice that is not one of the values and a number that is not one are
 * problems; an empty optional field is left out; a number field is sent as a Number and every other as a string.
 */
export function paramsOf(fields, typed) {
  const params = {};
  const given = typed && typeof typed === "object" ? typed : {};
  for (const f of Array.isArray(fields) ? fields : []) {
    const raw = given[f.name] === undefined || given[f.name] === null ? "" : String(given[f.name]);
    const text = raw.trim();
    if (!text) {
      if (f.required) return { problem: `${f.name} is required.` };
      continue;
    }
    if (f.type === "number") {
      const n = Number(text);
      if (!Number.isFinite(n)) return { problem: `${f.name} must be a number.` };
      params[f.name] = n;
      continue;
    }
    if (f.max !== null && f.max !== undefined && text.length > f.max) return { problem: `${f.name} is at most ${f.max} characters.` };
    if (f.maxItems !== null && f.maxItems !== undefined && text.split(" | ").length > f.maxItems) {
      return { problem: `${f.name} has at most ${f.maxItems} parts, separated by " | ".` };
    }
    if (f.type === "choice" && Array.isArray(f.values) && f.values.length && !f.values.includes(text)) return { problem: `${f.name} must be one of: ${f.values.join(", ")}.` };
    params[f.name] = text;
  }
  return { params };
}

/** Why a catalogue block cannot be added now, by the service's word. */
export const WHY_TEXT = Object.freeze({
  kind: "Not an animation over words.",
  no_preset: "This engine has no way to draw it.",
  slot: "It needs a picture or a clip, which comes later.",
  engine: "Not drawn by this project's engine.",
  not_configured: "The video engine is not set up for this project.",
});

/** Why the rule proposed a retake, by the service's closed word (providers/renderer/_retakes.py REASONS). */
export const RETAKE_REASONS = Object.freeze({
  redo: "a whole sentence said again in other words",
  cut_off: "it was cut off",
  hesitation: "a hesitation came before the new take",
  continues: "said again and carried on",
  abandoned: "an unfinished sentence",
  pause: "said again after a pause",
  complete: "a complete sentence said twice",
  far: "too far apart to cut by rule",
});

/** The state of a retake row in words: the rule's or the person's, cut or kept. */
export function retakeState(r) {
  const who = r.decided === "person" ? "you" : "the rule";
  return `${r.confirmed ? "cut" : "kept"} by ${who}`;
}

/** The text of the words `from` to `to` of a view's `words`, in order, as one line. */
export function wordsText(words, from, to) {
  if (!Array.isArray(words) || typeof from !== "number" || typeof to !== "number") return "";
  return words.filter((w) => w && w.index >= from && w.index <= to).map((w) => w.text).join(" ");
}

/** True when the dialog may send an edit: only at the review or at the delivery card; a null mode is read-only. */
export function canEdit(mode) {
  return mode === "review" || mode === "gate" || mode === "draft";
}

// ---- the draft of the edit (package VQ-P11-2) -------------------------------------------------------------------------------------------------------------------------------
export const DRAFT_LABEL = "draft: smaller and faster than the final video; changes are asked here";
export const DRAFT_LAN = "The draft is watched and approved only on the page opened where the platform runs.";
export const DRAFT_AGAIN_LINE = "The captions changed: the old draft was deleted. Make a new draft to look at it again.";

export const DRAFT_STALE_LINE = "A newer draft was made: the draft you were looking at is not the current one. The new draft is shown; look at it, then render it.";

/** The sha256 of the bytes of a Blob, as 64 lowercase hex characters, or "" when this page cannot compute it (then nothing is approved): what the person looked at, and what "Render it" approves. */
export async function blobSha256(blob) {
  try {
    const bytes = await blob.arrayBuffer();
    const digest = await globalThis.crypto.subtle.digest("SHA-256", bytes);
    return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
  } catch (e) {
    return "";
  }
}

/** The line under the draft: its size and length, from the service's own numbers (only numbers are kept), or "" when the view holds no draft. */
export function draftLine(draft) {
  if (!draft || typeof draft !== "object") return "";
  const seconds = typeof draft.seconds === "number" && draft.seconds > 0 ? `${Math.round(draft.seconds * 10) / 10} s` : "";
  const size = typeof draft.size === "number" && draft.size > 0 ? byteSize(draft.size) : "";
  return [seconds, size].filter(Boolean).join(", ");
}

// ---- the media set (package V9b-3a): the words for a slot's pictures, the picks, and the layouts an animation can add -------------------------------------------------------------

export const WANT_KINDS = Object.freeze(["image", "clip"]);
export const SEARCH_WORDS_MAX = 6;
const SEARCH_RULE = /^[A-Za-z][A-Za-z' -]{1,59}$/;      // = providers/stock/_stock.py SEARCH: the service checks again and its sentence is shown as it came

/** The sentence that says why the search words are not acceptable, or "" when they are: 1 to 6 words of English letters, apostrophes and hyphens. */
export function searchProblem(text) {
  const t = typeof text === "string" ? text : "";
  if (!SEARCH_RULE.test(t) || t !== t.trim()) return "Write 1 to 6 English words, with letters only.";
  if (t.split(/\s+/).length > SEARCH_WORDS_MAX) return "Write 1 to 6 English words, with letters only.";
  return "";
}

/** Give a slot the choice `stock` (its picture comes from the media set). */
export function slotStockEdit(slot) {
  return { op: "slot", slot, choice: "stock" };
}

/** The words to search for a slot and the kind of file wanted. */
export function slotSearchEdit(slot, search, want) {
  return { op: "slot_search", slot, search, want: WANT_KINDS.includes(want) ? want : "image" };
}

/** Pick one candidate (`<source>:<item>`) for a slot. */
export function slotAssetEdit(slot, pick) {
  return { op: "slot_asset", slot, pick };
}

/** Clear the pick of a slot. */
export function clearPickEdit(slot) {
  return { op: "slot_asset", slot, clear: true };
}

/** The slots of a view that take a picture from the media set: the rows of `view.slots` (a script slot or the slot of an added layout), each with its words and its pick. */
export function stockSlots(view) {
  return (view && Array.isArray(view.slots) ? view.slots : []).map((s) => ({
    slot: s.slot, description: s.description || "", kind: s.type, choice: s.choice || null, search: s.search || "", want: s.want || "image", pick: s.pick || null, file: s.file || null,
    layout: Boolean(s.animation), follow: s.follow === true, look: typeof s.look === "string" ? s.look : null,
  }));
}

/** The form fields of a layout block of the catalogue (a block with one picture parameter): the parameters it can type, without the picture, which is chosen in the media set. */
export function layoutFieldsOf(entry) {
  const typeable = {};
  for (const [name, spec] of Object.entries(entry && entry.params && typeof entry.params === "object" ? entry.params : {})) {
    const type = spec && typeof spec === "object" ? spec.type : undefined;
    if (Array.isArray(type) || type === "image" || type === "clip") continue;
    typeable[name] = spec;
  }
  return fieldsOf({ params: typeable });
}

/** An animation edit that adds a layout over the selected words, with the words that say what it shows and what to search. */
export function addLayout(block, params, sel, show, search, want) {
  const edit = addAnimation(block, params, sel);
  if (show) edit.show = show;
  if (search) {
    edit.search = search;
    edit.want = WANT_KINDS.includes(want) ? want : "image";
  }
  return edit;
}

/** What a candidate says about itself, as text: its source, its licence (a licence nobody checked is said so), its author and its size. */
export function candidateText(c) {
  const licence = c.licence === "unverified" ? "licence not checked" : c.licence;
  const who = c.author ? `, by ${c.author}` : "";
  const size = c.seconds ? `${c.width}x${c.height}, ${c.seconds} s` : `${c.width}x${c.height}`;
  return `${c.source}: ${licence}${who}, ${size}`;
}

export const WEB_TILE = "Found on the web, licence not checked";
export const SCREEN_WORK_LINE = "A still of a film, series, anime, TV show, game or music video";
export const NO_PREVIEW_LINE = "No preview: this clip is drawn on the sheet after it is fetched, before you approve it";

/** Whether a candidate came from the open web (its licence is `unverified`: nobody checked it). */
export function isWebCandidate(c) {
  return Boolean(c) && c.licence === "unverified";
}

/** The lines a web candidate's tile shows, as text: where it was found, what its page claims (a claim, never checked), the site's terms and the size when the page gave them, and a note for a still of a
 *  screen work. The page address is a separate line the view draws as plain text. */
export function webLines(c) {
  const lines = [`${WEB_TILE}: ${c.page_host || ""}`.replace(/: $/, ""), `Claimed by the page, not checked: ${c.licence_claim || "none stated"}`];
  if (c.site_terms) lines.push(`Site terms, as written: ${c.site_terms}`);
  if (c.resolution) lines.push(`Size claimed: ${c.resolution}`);
  if (c.screen_work) lines.push(SCREEN_WORK_LINE);
  if (c.preview === false) lines.push(NO_PREVIEW_LINE);
  return lines;
}

/** The credit lines of an approved set, and the slots that need an approval of their own, from the answer of `video-media-approve`. */
export function approvalSummary(answer) {
  const a = answer || {};
  return { approved: Boolean(a.approved), hash: typeof a.sha256 === "string" ? a.sha256 : "", credits: Array.isArray(a.credits) ? a.credits : [],
    own: Array.isArray(a.needs_own_approval) ? a.needs_own_approval : [], assets: a.set && Array.isArray(a.set.assets) ? a.set.assets : [] };
}

/** The explanation of the text a scan found (P9-a3), from the `explained` of `video-media-approve` or of `video-media-scan-explain` with `confirm`: whether the button is offered, its label, the sentence "Explained by <model>,
 *  not checked:", and for each slot its findings (the quoted text, the label of its concern and the explanation: text a model wrote about third-party text, drawn as text). Only strings are kept; null when there is none. */
export function explainView(explained) {
  if (!explained || typeof explained !== "object") return null;
  const text = (v) => (typeof v === "string" ? v : "");
  const slots = (Array.isArray(explained.slots) ? explained.slots : []).filter((s) => s && typeof s.slot === "string")
    .map((s) => ({ slot: s.slot, findings: (Array.isArray(s.findings) ? s.findings : []).filter((f) => f && typeof f.quote === "string" && typeof f.explanation === "string")
      .map((f) => ({ quote: f.quote, label: text(f.concern_label), explanation: f.explanation })) }));
  return { available: Boolean(explained.available), button: text(explained.button), by: text(explained.by), slots };
}

/** The director's part of the caption review (VQ-P8e), from the `director` of the review's read: whether the button "Propose the edit" is offered, its label and the sentence that says what it sends, to which model and
 *  at most how much, whether a revision may be asked for, the note that the skill is not proven, for each row the director created that is still there its mark (as the label the service gave) and its reason, and the
 *  edits that could not be applied (the op, a closed code and a field). Only strings are kept; every value is drawn as text, never as markup. An empty director when there is none. */
export function directorView(director) {
  const d = director && typeof director === "object" ? director : {};
  const text = (v) => (typeof v === "string" ? v : "");
  const labels = d.mark_labels && typeof d.mark_labels === "object" ? d.mark_labels : {};
  const items = {};
  for (const [id, row] of Object.entries(d.items && typeof d.items === "object" ? d.items : {})) {
    if (!row || typeof row !== "object") continue;
    const mark = typeof row.mark === "string" && typeof labels[row.mark] === "string" ? labels[row.mark] : "";
    items[id] = { mark, why: text(row.why) };
  }
  const left = (Array.isArray(d.not_applied) ? d.not_applied : []).filter((n) => n && typeof n.op === "string")
    .map((n) => `${n.op}: ${text(n.code)}${n.field ? " " + text(n.field) : ""}`);
  return { available: d.available === true, sha256: text(d.sha256), button: text(d.button) || "Propose the edit", sent: text(d.sent), revisable: d.revisable === true, reviseButton: text(d.revise_button) || "Ask for changes",
    note: text(d.supervised_note), items, notApplied: left };
}

/** What would be sent to the model that explains the text found (P9-a3), from `video-media-scan-explain` without `confirm`: the sentence that says what goes to whom, the label of the button that sends it, the lines
 *  that would be sent for each slot (the exact strings, drawn as quotations), the slots left out with their sentence, and the note that the skill is not proven. Only strings are kept; null when there is none. */
export function explainPreviewView(preview) {
  if (!preview || typeof preview !== "object") return null;
  const text = (v) => (typeof v === "string" ? v : "");
  const qrText = (q) => (q && typeof q === "object" ? text(q.host) || text(q.scheme) || text(q.text) : "");
  const slots = (Array.isArray(preview.slots) ? preview.slots : []).filter((s) => s && typeof s.slot === "string")
    .map((s) => ({ slot: s.slot, lines: [...(Array.isArray(s.lines) ? s.lines.filter((x) => typeof x === "string") : []), ...(Array.isArray(s.qr) ? s.qr.map(qrText) : [])].filter(Boolean) }));
  return { message: text(preview.message), confirm: text(preview.confirm), note: preview.supervised ? text(preview.supervised_note) : "", slots,
    leftOut: (Array.isArray(preview.left_out) ? preview.left_out : []).filter((r) => r && typeof r.message === "string").map((r) => r.message) };
}

/** The scan of a set's pictures and clips as the page draws it (P9-a), from the `scan` of `video-media-approve` and of the one file's box: the project-language sentences the host wrote, each row's
 *  quoted lines apart (the text a picture holds is the picture's, "as read by the computer, not checked": it is drawn as a quotation and never joined to a sentence), and the slots with nothing found.
 *  Only strings are kept; null when the answer has no scan. */
export function scanView(scan) {
  if (!scan || typeof scan !== "object") return null;
  const text = (v) => (typeof v === "string" ? v : "");
  const lines = (v) => (Array.isArray(v) ? v.filter((x) => typeof x === "string" && x) : []);
  const rows = (Array.isArray(scan.rows) ? scan.rows : []).filter((r) => r && typeof r.sentence === "string").map((r) => ({ sentence: r.sentence, quote: lines(r.quote) }));
  return { state: text(scan.state), heading: text(scan.heading), scope: text(scan.scope), quoteLabel: text(scan.quote_label), rows, cleanLines: lines(scan.clean_lines) };
}

// --- the sounds of a video (VQ-P5-2): the person's own music and sound effects, chosen from the project's audio library ---

/** The kinds of event that can have a sound effect, in the order the page shows them (= the `event` of the `audio_event` edit). */
export const AUDIO_EVENTS = ["cut", "card", "keyword", "transition"];

/** The bed of the video: a music item of the library, or null to take it away. */
export function audioBedEdit(item) {
  return { op: "audio_bed", item: item || null };
}

/** The sound effect of one kind of event: an item of the library, or null for none. */
export function audioEventEdit(event, item) {
  return { op: "audio_event", event, item: item || null };
}

/** Take an added sound effect away. */
export function audioSfxRemoveEdit(id) {
  return { op: "audio_sfx_remove", id };
}

/** The sound block of the captions view as the page draws it: the bed, the effect of each event, the added effects and the library by kind. Only strings and numbers are kept; a view
 *  with no `audio` block (an older answer) reads as no choice and an empty library. */
export function soundView(audio) {
  const a = audio && typeof audio === "object" ? audio : {};
  const text = (v) => (typeof v === "string" ? v : "");
  const items = (list) => (Array.isArray(list) ? list : []).filter((i) => i && typeof i.id === "string")
    .map((i) => ({ id: i.id, seconds: typeof i.seconds === "number" ? i.seconds : null, licence: text(i.licence) }));
  const lib = a.library && typeof a.library === "object" ? a.library : {};
  const events = a.events && typeof a.events === "object" ? a.events : {};
  return {
    bed: a.bed && typeof a.bed.item === "string" ? { item: a.bed.item, missing: Boolean(a.bed.missing) } : null,
    events: AUDIO_EVENTS.map((event) => ({ event, item: events[event] && typeof events[event].item === "string" ? events[event].item : "", missing: Boolean(events[event] && events[event].missing) })),
    sfx: (Array.isArray(a.sfx) ? a.sfx : []).filter((r) => r && typeof r.id === "string").map((r) => ({ id: r.id, item: text(r.item), word: Number.isInteger(r.word) ? r.word : null,
      beat: Number.isInteger(r.beat) ? r.beat : null, missing: Boolean(r.missing), lost: Boolean(r.lost) })),
    music: items(lib.music),
    effects: items(lib.sfx),
  };
}

/** The words of one sound a search found (VQ-P5-3b): the handle, the title, the author, the licence, the length and the source, as text. Everything comes from a source's answer, so each part is
 *  read as a string or a number and drawn as text, never as a link. */
export function soundCandidateLine(c) {
  const k = c && typeof c === "object" ? c : {};
  const text = (v) => (typeof v === "string" ? v : "");
  const seconds = typeof k.seconds === "number" ? ` ${Math.round(k.seconds * 10) / 10} s,` : "";
  const by = text(k.author) ? ` by ${text(k.author)},` : "";
  return `${text(k.candidate)}: "${text(k.title)}"${by} ${text(k.licence)},${seconds} from ${text(k.source)}`;
}

/** The sentences a source asks to be shown with its sounds: one per source, each as text (the answer's `warnings` rows). */
export function soundWarnings(warnings) {
  return (Array.isArray(warnings) ? warnings : []).filter((w) => w && typeof w.warning === "string" && w.warning)
    .map((w) => `${typeof w.source === "string" ? w.source : "source"}: ${w.warning}`);
}

/** The words for a source that refused a search (the answer's `refused` rows: the source's name and one closed code). `not_ready` is a source whose key or terms are not set up. */
const REFUSAL_WORDS = { not_ready: "not set up yet (no key, or its terms are not read)", timeout: "took too long to answer", usage: "refused these words", failed: "did not answer" };
export function soundRefusals(refused) {
  return (Array.isArray(refused) ? refused : []).filter((r) => r && typeof r.source === "string" && typeof r.code === "string")
    .map((r) => `${r.source}: ${REFUSAL_WORDS[r.code] || "did not answer"}`);
}

/** What the page says when the library is empty: the terminal's `audio-import` takes a path on this computer, which the page never reads. The command is the service's (`audio_import` of the captions
 *  answer, with the project and the real flags), never built on the page; without one the page says where to look. */
export function importLine(command) {
  return typeof command === "string" && command ? `Add a sound in the terminal, with your own words on its licence: ${command}` : "Add a sound in the terminal with the audio-import command.";
}
