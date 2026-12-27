// @ts-check
// The mount of SCREEN-4, the agent drawer (`#/p/<id>/agent/<name>`), owned by package C-3. It puts the drawer screen in the base's frame (D-2), registers
// the reads it needs (`reads.use`: the project's agents and status, which the shell already holds, the agent's profile, and the project conversation for
// every agent; the timeline, memory, standing approvals, autonomous work, delegations, holders of agent-chains and live states of the routes the service
// does not have yet, read through their client functions under the client's mock rule), builds the drawer's model from them on every draw
// (`models/drawer.js`) and wires the drawer's handlers to the client:
//   - Mode: a narrower mode only (`set-mode`; agents REQ-80): a wider word is never sent, and Resume sends nothing, it opens the Settings tab where the
//     wider modes are terminal commands to copy. Pause is `set-mode` with `stopped`.
//   - Model: a row whose fixing needs no consent is `set-model`; one that needs it draws the service's warning, and "I consent" sends `give-consent`
//     with the model, the mode and the configuration's hash of the `agents` answer that drew it, and the sha256 of the warning text it drew, hashed
//     here with `crypto.subtle` (agents REQ-31, REQ-32). Without `crypto.subtle` no button is drawn, only the command.
//   - Profile: Save is `profile-set` with the sha256 of the `profile` answer the field was filled from, which the block gives back with the text (a draft
//     kept over a newer answer keeps the older hash, so the service refuses it rather than write over the change; "Save mine instead" sends the hash of
//     the newer version drawn); Accept and Reject send the drawn
//     proposal's sha256.
//   - Chat: `say` in the agent's conversation (G-32): the planning agent's is the project conversation (D-10), any other's `agent:<name>`.
//   - What is typed and not sent (KEEP-TYPED) is kept in the page's store (`unsent.js`) by project and agent: the drawer mirrors it, so it comes back
//     after the drawer closed, the project changed or the token was asked again. A refused line stays until it is sent again or discarded.
//   - Memory (G-37): Edit saves with the sha256 of the item's text the person typed over, kept with it (a changed item is refused); Erase sends the drawn item's sha256; Erase all memories and Erase the chat
//     (with the memories made from it when the box is checked) are their own writes. The erase dialog stays open across redraws until it is confirmed or
//     cancelled (the dialog's `ERASE_CANCELLED` event).
// A hash or a configuration is never read at the click: what was drawn is what is sent (the plan's section 7.3, paths 5 and 6). A read the service answers
// 404 (an older service) draws the one sentence of `NOT_AVAILABLE` in its part (D-4).

import { lineText } from "../../permissions.js";
import { createScreen } from "../../screens/agent_drawer.js";
import { createUnsent } from "../unsent.js";
import { sameText } from "../../blocks/unsaved.js";
import { agentHash, auditHash, controlHash, guideHash, taskHash, teamHash } from "../routes.js";
import { openCard } from "./card.js";
import { keepFieldEscape, openTask } from "./detail.js";
import { PLANNING } from "../models/chrome.js";
import { threadsOpen } from "../models/gaps.js";
import { panelStateOf } from "../models/panel-state.js";
import { DECIDE_ON_CARD, chatKey, drawerOf, fixedRow, isNarrower, modelWord, profileBase, sentLeft, typedDecision } from "../models/drawer.js";
import { ERASE_CANCELLED } from "../../blocks/agent-profile.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../models/drawer.js").DrawerMemory} DrawerMemory
 * @typedef {import("../models/drawer.js").DrawnConsent} DrawnConsent
 * @typedef {import("../models/drawer.js").DrawnProfile} DrawnProfile
 * @typedef {import("../models/drawer.js").AgentsAnswer} AgentsAnswer
 * @typedef {import("../models/drawer.js").AgentRow} AgentRow
 * @typedef {import("../models/drawer.js").Read<any>} AnyRead
 * @typedef {import("../models/drawer.js").DrawnMemory} DrawnMemory
 * @typedef {import("../../screens/agent_drawer.js").EraseDialog} EraseDialog
 */

/** The names of the reads the drawer holds. */
const READS = /** @type {const} */ (["agents", "status", "profile", "conversation", "timeline", "memories", "standing", "autonomy", "delegations", "holding", "states"]);

/** The SubtleCrypto of the page, or null where the browser has none (a plain-http origin other than the loopback). */
export function subtleOf() {
  const found = /** @type {{ crypto?: { subtle?: SubtleCrypto } }} */ (globalThis).crypto;
  return found && found.subtle && typeof found.subtle.digest === "function" ? found.subtle : null;
}

/**
 * The sha256 of a text, in hexadecimal: the proof that the page drew the exact warning (give-consent). Ported from the old page's agent tab.
 * @param {string} text @param {SubtleCrypto} subtle
 */
export async function sha256Hex(text, subtle) {
  const bytes = await subtle.digest("SHA-256", new TextEncoder().encode(String(text)));
  return Array.from(new Uint8Array(bytes)).map((b) => b.toString(16).padStart(2, "0")).join("");
}

/** The sentence of a refused write: the service's own, else a plain one. @param {unknown} e @param {string} fallback */
function refusal(e, fallback) {
  const message = e && typeof e === "object" && "message" in e ? String(/** @type {{ message: unknown }} */ (e).message || "") : "";
  return message || fallback;
}

/**
 * A hold on one read: the cache's handle, or, for a read whose function the client lacks (an older client), a read that answered "not there" (404), which
 * the model draws as its part's "not available" state.
 * @typedef {{ state: () => import("../reads.js").ReadState, release: () => void,
 *   mark?: () => number, since?: (mark: number) => boolean, fresh?: () => Promise<unknown> }} Held
 */

/** The hold of a read the client has no function for. @type {Held} */
const MISSING = Object.freeze({
  state: () => ({ value: undefined, error: { status: 404, word: "not_found", message: "", next: null }, loaded: true }),
  release: () => {},
});

/**
 * Register a read with the cache when the client has its function, else the missing read.
 * @param {MountContext["reads"]} reads @param {import("../reads.js").ReadKey} key @param {unknown} fn @param {...unknown} args
 * @returns {Held}
 */
function use(reads, key, fn, ...args) {
  return typeof fn === "function" ? reads.use(key, /** @type {(...a: any[]) => Promise<unknown>} */ (fn), ...args) : MISSING;
}

/** A hold's state as the model reads it. @param {Held | null} handle @returns {AnyRead} */
function stateOf(handle) {
  if (!handle) return { value: null, error: null, loaded: false };
  const s = handle.state();
  return { value: s.value === undefined ? null : s.value, error: s.error, loaded: s.loaded };
}

/** No read held. @returns {Record<typeof READS[number], Held | null>} */
function emptyHandles() {
  return /** @type {Record<typeof READS[number], Held | null>} */ (Object.fromEntries(READS.map((name) => [name, null])));
}

/** A send with no answer after this long is given up: the text stays, unsent, and the person may send again. */
const SEND_WAIT_MS = 60000;
const NO_ANSWER = new Error("no answer to the send");
/** Said by the field until the next send or edit of that conversation, or until the line is seen in it. */
export const NO_ANSWER_WORDS = "No answer came. Your message may have arrived: look above before you send it again.";

/** The answer of a send, or `NO_ANSWER`. @param {Promise<unknown>} sent */
const answered = (sent) => new Promise((resolve, reject) => {
  const timer = setTimeout(() => reject(NO_ANSWER), SEND_WAIT_MS);
  sent.then(resolve, reject).finally(() => clearTimeout(timer));
});

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  /** @type {string | null} the project and the agent the reads and the memory below belong to */
  let held = null;
  /** @type {Record<typeof READS[number], Held | null>} */
  let handles = emptyHandles();
  /** @type {DrawerMemory} */
  let memory = {};
  /** The focus is asked into the drawer: the message field on Chat, which may not be drawn yet, else the tab shown. */
  let toWrite = false;
  /** The drawer was taken away: an answer that comes back late draws nothing. */
  let gone = false;
  /** What the last draw bound the writes to (section 7.3): replaced on every draw, read at the click and never fetched there. */
  /** @type {DrawnConsent | null} */
  let drawnConsent = null;
  /** @type {DrawnProfile | null} */
  let drawnProfile = null;
  /** @type {AgentRow | null} the agent row of the last draw */
  let drawnAgent = null;
  /** The newest line of the conversation drawn: a line pressed now is stored after it. */
  let newestLine = 0;
  /** @type {DrawnMemory[]} the memory items the last draw drew, with their hashes */
  let drawnMemories = [];
  /** The profile's text as the last draw drew it: what a typed one is compared with. */
  let drawnText = "";
  /** How many memories were made from the agent's chat, by the last draw. */
  let chatMemories = 0;
  let busy = false;
  /** The store a context built by hand does not give (a test). */
  const spare = createUnsent();
  const store = () => ctx.unsent || spare;
  /** The store knows the places this mount shows by this. */
  const shower = {};

  const project = () => /** @type {string} */ (ctx.route.project || "");
  const agent = () => /** @type {string} */ (ctx.route.agent || "");

  /** Copy a command: true when the clipboard took it. @param {string} text */
  async function copy(text) {
    const nav = typeof navigator === "undefined" ? null : navigator;
    try {
      if (nav && nav.clipboard) { await nav.clipboard.writeText(text); return true; }
    } catch (e) {
      // the clipboard refused: the command stays on the screen to select
    }
    return false;
  }

  /** The store's key of one place of the route's agent. @param {import("../unsent.js").Place} place */
  const keyOf = (place) => store().key(project(), place, agent());
  /** A call refused for its token says nothing of what was sent. @param {unknown} e */
  const unauthorized = (e) => Boolean(e && typeof e === "object" && /** @type {{ status?: unknown }} */ (e).status === 401);

  /** @param {string} kind @param {string} value */
  function href(kind, value) {
    const p = project();
    if (!p) return "#";
    if (kind === "agent") return agentHash(p, value);
    if (kind === "task") return taskHash(p, Number(value));
    if (kind === "team") return teamHash(p);
    if (kind === "guide") return guideHash(p);
    if (kind === "audit") return auditHash(p, value ? { agent: value } : undefined);
    if (kind === "holders") return controlHash(p, "connections");
    return "#";
  }

  /** Run one write at a time; `fail` gets the service's sentence of a refusal, and the error. @param {() => Promise<unknown>} send @param {(text: string, error: unknown) => void} fail */
  async function write(send, fail) {
    if (busy) return false;
    busy = true;
    try {
      await send();
      return true;
    } catch (e) {
      fail(refusal(e, "The service refused it."), e);
      return false;
    } finally {
      busy = false;
      draw();
    }
  }

  /** @param {string} op */
  const allowed = (op) => ctx.can(op);

  /** The read of the conversation as the cache holds it now, or null (none held, or a client that has no conversation). */
  function conversationRead() {
    const held = handles.conversation;
    return held && "since" in held ? /** @type {import("../reads.js").ReadHandle} */ (held) : null;
  }

  /**
   * Let go the lines the service took that the conversation read answers for. A line whose send or job ended while no conversation was held counts from
   * now; a job's end asks one read more, which then says what was stored. A line whose job could not be followed waits for such a read too: when that
   * read lacks it, it is given back as not sent, so that no line goes without being in the conversation or with the person; a later read that holds it
   * after all takes it away.
   */
  function settleSent() {
    const read = conversationRead();
    const key = keyOf("chat");
    let lines = store().get(key)?.lines || [];
    if (!read || !lines.some((l) => l.sent || l.lost)) return;
    const fresh = lines.some((l) => l.ended === true || l.lost === true);
    if (fresh || lines.some((l) => l.sent === true)) {
      const mark = read.mark();
      lines = lines.map((l) => ({ ...l, ...(l.sent === true ? { sent: mark } : {}), ...(l.ended === true ? { ended: mark } : {}), ...(l.lost === true ? { lost: mark } : {}) }));
      store().put(key, { lines });
      if (fresh) read.fresh().then(() => draw());
    }
    const lost = new Set(lines.filter((l) => typeof l.lost === "number" && read.since(l.lost)).map((l) => l.job));
    const left = sentLeft(lines, /** @type {import("../models/drawer.js").ConversationAnswer | null} */ (stateOf(read).value), (mark) => read.since(mark));
    const back = (left || lines).filter((l) => l.sent && lost.has(l.job));
    if (back.length) {
      const given = (left || lines).map((l) => (back.includes(l) ? { ...l, sent: undefined } : l));
      store().put(key, { lines: given, note: NO_ANSWER_WORDS, unanswered: given[(left || lines).indexOf(back[0])] });
    } else if (left) store().put(key, { lines: left });
  }

  /**
   * Follow a chat line's job to its end; when it failed, the line goes back at once among the unsent ones of the chat it was sent to, shown or not,
   * with the job's sentence under it (the job's answer does not say whether the line was stored: a stored one takes its place when a read holds it).
   * A poll that failed, or stopped, says nothing of the line: the next conversation read shows whether it was stored (`settleSent`).
   * @param {import("../reads.js").Job} job @param {string} key the store's key of the chat the line was sent to @param {{ text: string, after: number }} line
   */
  async function follow(job, key, line) {
    const own = String(job.job);
    const kept = store();
    const trip = kept.begin(key);
    /** @type {import("../reads.js").Job | null} */
    let last = null;
    try {
      last = await ctx.reads.follow(job, { wait: false });     // the refusal waits for no read
    } catch (e) {
      last = null;
    }
    const lines = kept.get(key)?.lines || [];
    if (!last || last.state !== "failed") {
      // ended, or no longer followed: the next read of the conversation says what was stored
      const how = last ? { ended: /** @type {const} */ (true) } : { lost: /** @type {const} */ (true) };
      const patch = lines.some((l) => l.job === own) ? { lines: lines.map((l) => (l.job === own ? { ...l, ...how } : l)) } : {};
      trip.unknown({ onWay: false, ...patch });
    } else {
      const error = /** @type {{ error?: { message?: unknown } }} */ (last).error;
      const words = error && typeof error.message === "string" && error.message ? error.message : "The service refused it.";
      // where it stands now: after the stored line that answered for an earlier send of the same words, and before a later send of them
      const held = lines.find((l) => l.job === own);
      const failed = { ...line, after: held?.after ?? line.after, ...(held?.until === undefined ? {} : { until: held.until }) };
      trip.refused(words, { onWay: false, lines: [...lines.filter((l) => l.job !== own), failed], note: words });
      // one read of its own: the reload a job's end asks may wait behind another read, and a stored line reads "not sent" until this one comes
      if (keyOf("chat") === key) conversationRead()?.fresh().then(() => draw());
    }
    draw();
  }

  /**
   * One save of a text the person typed: kept until the service takes it, and kept with the service's sentence when it refuses it.
   * @param {"profile" | "memory"} place @param {string} text @param {string} base the hash this press sends @param {string} from the hash of the
   * saved text read at the press @param {() => Promise<unknown>} send @param {{ item?: number }} of the memory item
   */
  function save(place, text, base, from, send, of) {
    const kept = store();
    const key = keyOf(place);
    // the hash kept with the text stays the one it was typed over, whatever this press sends
    const own = kept.get(key)?.base || base;
    kept.put(key, { ...of, text, base: own, from, refused: null, late: null });
    const trip = kept.begin(key);
    const read = handles[place === "profile" ? "profile" : "memories"];
    write(async () => {
      const got = /** @type {{ sha256?: unknown } | null | undefined} */ (await send());
      // until a read that starts from here comes, the text written stands for the saved one
      trip.taken({ after: text, from, wait: read?.mark?.() ?? 0, written: typeof got?.sha256 === "string" ? got.sha256 : null, ...(of.item ? { was: of.item } : {}) });
      read?.fresh?.().then(() => draw());
    }, (words, error) => {
      // says nothing: a refusal of a text the person discarded meanwhile or that is read as saved after all, and a "changed since you read it" of a
      // text that the read after an earlier Save has rebased meanwhile
      const rebased = /** @type {{ status?: unknown } | null} */ (error)?.status === 409 && kept.get(key)?.base !== own;
      if (unauthorized(error) || rebased || typeof kept.get(key)?.text !== "string") trip.unknown();
      else trip.refused(words);
    });
  }

  /**
   * Settle what is kept of the Profile text and of the memory in edit with what is read, and give back the two reads as they are to be drawn.
   */
  function saved() {
    let profile = stateOf(handles.profile);
    let memories = stateOf(handles.memories);
    const read = /** @type {Record<string, any> | null | undefined} */ (profile.value);
    if (read && typeof read.text === "string") {
      const held = handles.profile;
      const { ahead } = store().settle(keyOf("profile"), read.text, profileBase(read), sameText, (wait) => held?.since?.(wait) ?? true);
      if (ahead) profile = { ...profile, value: { ...read, text: ahead.text, sha256: ahead.hash, present: ahead.hash !== "none" } };
    }
    const edited = store().get(keyOf("memory"));
    const id = edited?.item ?? edited?.was;     // a memory saved and closed, until it is read
    const list = /** @type {{ items?: any[] } | null | undefined} */ (memories.value);
    const item = list && Array.isArray(list.items) ? list.items.find((m) => m && m.id === id) : null;
    if (item) {
      const held = handles.memories;
      const { ahead } = store().settle(keyOf("memory"), String(item.text || ""), String(item.sha256), sameText, (wait) => held?.since?.(wait) ?? true);
      if (ahead) memories = { ...memories, value: { ...list, items: /** @type {any[]} */ (list?.items).map((m) => (m === item ? { ...m, text: ahead.text, sha256: ahead.hash } : m)) } };
    }
    return { profile, memories };
  }

  const screen = createScreen({
    frame: first.frame || undefined, layout: first.layout, agentLook: first.agentLook,
    handlers: {
      drawer: {
        lookOf: first.agentLook,
        href,
        onCopy: (text) => copy(text),
        onClose: () => ctx.close(),
        onTab: (tab) => { memory.tab = tab; draw(); },     // the store is told at once which places the tab shows
        textOf: (place) => (project() && agent() ? { ...store().get(keyOf(place)), turn: store().turn(keyOf(place)) } : null),
        onText: (place, value, base) => {
          if (!project() || !agent()) return;
          const kept = store();
          const key = keyOf(place);
          if (place === "chat") {
            const givenUp = Boolean(kept.get(key)?.unanswered);
            kept.put(key, { text: value === "" ? null : value, ...(givenUp ? { note: null, unanswered: null } : {}) });
            if (givenUp) draw();
            return;
          }
          if (place === "profile") {
            if (sameText(value, drawnText)) {
              const said = kept.get(key)?.refused;
              kept.put(key, { text: null, base: null, refused: null, late: null });
              if (said) draw();
            } else kept.put(key, { text: value, base: base || drawnProfile?.base || null });
            return;
          }
          const item = drawnMemories.find((m) => m.id === kept.get(key)?.item);
          if (!item) return;
          if (sameText(value, item.text)) kept.put(key, { text: null, base: null });
          else kept.put(key, { text: value, base: base || item.sha256 });
        },
        onDiscardText: (place) => { store().drop(keyOf(place)); draw(); },
        onDiscardLine: (id) => {
          const key = keyOf("chat");
          const lines = store().get(key)?.lines || [];
          const gone = lines[-id - 1];
          if (!gone) return;
          const rest = lines.filter((line) => line !== gone);
          // the reason goes with the last refused line it was said for
          const spent = !rest.some((line) => line.refused) && (gone.refused || !rest.some((line) => !line.sent));     // a line on its way says nothing of it
          store().put(key, spent ? { lines: rest, note: null, refused: null, late: null } : { lines: rest });
          draw();
          screen.drawer.composer()?.field.focus();
        },
        onFollow: () => { if (ctx.follow) ctx.follow(project(), agent()); },
        onShowMore: () => {},
        // a decision or a task opened from the drawer names the drawer: its head shows "Back to <agent>", and Back or Escape returns here (FLOW-4 step 7)
        onReadAgain: () => ctx.reload(),
        onOpenDecision: (id) => openCard(ctx, project(), id, { name: agent(), hash: agentHash(project(), agent()) }),
        onOpenTask: (id) => openTask(ctx, project(), id, { name: agent(), hash: agentHash(project(), agent()) }),
        onPause: () => {
          const row = drawnAgent;
          if (!row || !isNarrower(row.mode, "stopped")) return;
          const name = agent();
          memory.settingsError = null;
          write(() => ctx.api.setMode(project(), name, "stopped"), (text) => { memory.settingsError = text; });
        },
        // Resume sends nothing (agents REQ-80): a wider mode is set in the terminal, so the Settings tab opens on the Mode section and its commands
        onResume: () => {
          memory.tab = "Settings";
          ctx.go(agentHash(project(), agent()));
          draw();
        },
        onMode: (word) => {
          const row = drawnAgent;
          if (!row || !isNarrower(row.mode, word)) return;   // only a narrower mode is ever sent from the page
          const name = agent();
          memory.settingsError = null;
          write(() => ctx.api.setMode(project(), name, word), (text) => { memory.settingsError = text; });
        },
        // a pick only picks (decision D6 of API-B5): the row is drawn picked, with its Fix button, or with the consent's warning; nothing is sent
        onPick: (id) => {
          const row = drawnAgent;
          if (!row) return;
          memory.chosen = id === fixedRow(row) ? null : id;
          memory.settingsError = null;
          draw();
        },
        // the Fix press: the one write of a model; a row whose fixing needs the consent is never sent here (the consent is its own write)
        onModel: (id) => {
          const row = drawnAgent;
          if (!row) return;
          const word = modelWord(id);
          const entry = (row.model_commands || []).find((c) => c && c.model === word);
          if (entry && entry.consent === true) return;
          if (id === fixedRow(row)) { memory.chosen = null; draw(); return; }
          const name = agent();
          memory.settingsError = null;
          write(async () => { await ctx.api.setModel(project(), name, word); memory.chosen = null; },
            (text) => { memory.chosen = null; memory.settingsError = text; });
        },
        onConsent: () => {
          const drawn = drawnConsent;   // the warning, the model, the mode and the configuration of the answer that drew the section
          if (!drawn) return;
          const subtle = subtleOf();
          if (!subtle) return;
          const name = agent();
          const p = project();
          memory.settingsError = null;
          write(async () => {
            const warning = await sha256Hex(drawn.warning, subtle);
            await ctx.api.giveConsent(p, name, { model: drawn.model, mode: drawn.mode, config_sha256: drawn.config, warning_sha256: warning });
            memory.chosen = null;
          }, (text) => { memory.settingsError = text; });
        },
        // the base is the one the field gives back, the hash of the text it was filled from: never the newest answer's (a base belongs to its text)
        onSaveProfile: (text, base) => {
          if (!drawnProfile || typeof base !== "string" || !base) { memory.profileError = "The profile is not read yet."; draw(); return; }
          if (!allowed("profile-set")) { memory.profileError = lineText(["profile-set"]); draw(); return; }
          const p = project();
          const name = agent();
          memory.profileError = null;
          if (busy) return;     // the text stays for the next press
          save("profile", text, base, drawnProfile.base, () => ctx.api.profileSet(p, name, text, base), {});
        },
        onAccept: () => {
          const drawn = drawnProfile;
          if (!drawn || !drawn.proposal) return;
          if (!allowed("profile-accept")) { memory.profileError = lineText(["profile-accept"]); draw(); return; }
          const sha = drawn.proposal;
          const name = agent();
          memory.profileError = null;
          write(() => ctx.api.profileAccept(project(), name, sha), (t) => { memory.profileError = t; });
        },
        onReject: () => {
          const drawn = drawnProfile;
          if (!drawn || !drawn.proposal) return;
          if (!allowed("profile-reject")) { memory.profileError = lineText(["profile-reject"]); draw(); return; }
          const sha = drawn.proposal;
          const name = agent();
          memory.profileError = null;
          write(() => ctx.api.profileReject(project(), name, sha), (t) => { memory.profileError = t; });
        },
        // the agent's own conversation (G-32): the planning agent's is the project conversation (D-10), any other's `agent:<name>`
        // the job a `say` answers with (202) is followed to its end, as the feed's Team column does: the service gives its id as a number, the read cache
        // follows ids written as text; a job that failed puts the line back among the unsent ones, which the chat draws as "not sent"
        // a line the policy withholds, or a typed decision command, is not sent: the chat says why (decisions REQ-23, REQ-24)
        onSend: (text) => {
          if (!text.trim() || !project()) return;
          if (agent() !== PLANNING && !threadsOpen(ctx.api)) return;
          const kept = store();
          const key = keyOf("chat");
          if (busy || kept.get(key)?.posting) return;     // a press while another write is out changes nothing: the text stays for the next one
          if (!allowed("say")) { kept.put(key, { note: null }); draw(); return; }        // the withheld line is drawn by chatWith (sayWithheld)
          if (typedDecision(text)) { kept.put(key, { note: DECIDE_ON_CARD }); draw(); return; }      // the draft stays in the composer
          const p = project();
          const name = agent();
          const line = { text, after: newestLine };
          // the same words pressed again: what the service stores from here on is this press's, not the older one's
          const lines = (kept.get(key)?.lines || []).map((l) => (l.until === undefined && l.text.trim() === text.trim() ? { ...l, until: newestLine } : l));
          kept.put(key, { text, note: null, unanswered: null, refused: null, late: null, lines, onWay: true, posting: true });
          const trip = kept.begin(key);
          draw();
          write(async () => {
            const job = await answered(name === PLANNING ? ctx.api.say(p, text) : ctx.api.say(p, text, { conversation: chatKey(name) }));
            const id = job && typeof job === "object" ? /** @type {{ job?: unknown }} */ (job).job : undefined;
            const polled = typeof id === "string" || typeof id === "number";
            // taken: a refused line with the same words was this one, sent again
            // drawn from this answer, until the conversation read holds it
            const taken = { ...line, sent: conversationRead()?.mark() ?? /** @type {const} */ (true), ...(polled ? { job: String(id) } : { ended: /** @type {const} */ (true) }) };
            trip.taken({ posting: false, onWay: polled, lines: [...(kept.get(key)?.lines || []).filter((l) => !(l.refused && l.text.trim() === text.trim())), taken] });
            if (polled) follow({ .../** @type {object} */ (job), job: String(id), project: p }, key, line);
          }, (words, error) => {
            if (unauthorized(error)) { trip.unknown({ posting: false, onWay: false }); return; }
            // the text stays in the field on purpose: the person looks, and decides whether to send it again
            if (error === NO_ANSWER) { trip.unknown({ posting: false, onWay: false, note: NO_ANSWER_WORDS, unanswered: line }); return; }
            const now = kept.get(key);
            trip.refused(words, { posting: false, onWay: false, lines: [...(now?.lines || []), { ...line, refused: true }], note: words,
              text: now?.text === text ? null : now?.text });
          });
        },
        // memory (G-37): the item in edit, the filter and the erase dialog are kept here, so that a redraw keeps them; the writes send what was drawn
        onFilter: (on) => { memory.filter = on; draw(); },
        onEditMemory: (id) => {
          const key = keyOf("memory");
          {
            const entry = store().get(key);
            if ((entry?.item ?? entry?.was) !== id) store().drop(key);
            store().put(key, { item: id });
          }
          memory.memoryError = null;
          draw();
        },
        onCancelMemory: () => { store().drop(keyOf("memory")); draw(); },
        onSaveMemory: (text, base) => {
          const entry = store().get(keyOf("memory"));
          const item = drawnMemories.find((m) => m.id === entry?.item);
          if (!entry || !item) { store().drop(keyOf("memory")); draw(); return; }
          if (busy) { draw(); return; }     // the screen closed the editor at the press: it is drawn again
          const p = project();
          const name = agent();
          const sha = base || entry.base || item.sha256;
          save("memory", text, sha, item.sha256, () => ctx.api.memoryEdit(p, name, item.id, text, sha), { item: item.id });
        },
        onEraseChat: () => { memory.dialog = { kind: "chat", memories: chatMemories }; draw(); },
        onEraseMemory: (id) => {
          const item = drawnMemories.find((m) => m.id === id);
          memory.dialog = item ? { kind: "memory", id, text: item.text } : null;
          draw();
        },
        onEraseAll: () => { memory.dialog = { kind: "all", count: drawnMemories.length }; draw(); },
      },
      // an erase confirmed in its dialog: the chat (with the memories made from it when the box was checked), one memory by its drawn hash, or all
      onErase: (spec, also) => {
        memory.dialog = null;
        memory.memoryError = null;
        const p = project();
        const name = agent();
        /** @param {string} t */
        const fail = (t) => { memory.memoryError = t; };
        if (spec.kind === "chat") write(() => ctx.api.threadErase(p, name, { withMemories: also }), fail);
        else if (spec.kind === "all") write(() => ctx.api.memoryEraseAll(p, name), fail);
        else {
          const item = drawnMemories.find((m) => m.id === spec.id);
          if (item) write(() => ctx.api.memoryErase(p, name, item.id, item.sha256), fail);
          else draw();
        }
      },
    },
  });

  // an erase dialog cancelled (Cancel, Close, Escape): it is gone, and the next draw does not stand it up again
  screen.el.addEventListener(ERASE_CANCELLED, () => { memory.dialog = null; });

  // a focused field with typed text (the chat's composer, the Profile text, a memory in edit) keeps Escape: the press stops before the block closes
  keepFieldEscape(screen.drawer.el);
  // the drawer closes itself on Escape (its block calls onClose): the press is marked used, so that the shell's own Escape does not close a second layer
  screen.drawer.el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => {
    if (event.key !== "Escape" || event.defaultPrevented || event.isComposing) return;
    const target = /** @type {HTMLElement | null} */ (event.target);
    if (target && typeof target.closest === "function" && target.closest("dialog, [role=dialog]")) return;
    event.preventDefault();
  });

  /** Hold the reads of the route's project and agent, and let the earlier ones go. */
  function hold() {
    const p = project();
    const name = agent();
    const key = `${p}/${name}`;
    if (held === key) return;
    release();
    held = key;
    memory = {};
    if (!p || !name) return;
    const reads = ctx.reads;
    const api = ctx.api;
    handles = {
      agents: use(reads, { project: p, read: "agents" }, api.agents, p),
      status: use(reads, { project: p, read: "status" }, api.status, p),
      profile: use(reads, { project: p, read: "profile" }, api.profile, p, name),
      conversation: name !== PLANNING && !threadsOpen(api) ? MISSING : use(reads, { project: p, read: "conversation" }, api.conversation, p, { conversation: chatKey(name) }),
      timeline: use(reads, { project: p, read: "timeline" }, api.timeline, p, { agent: name }),
      memories: use(reads, { project: p, read: "memories" }, api.memories, p, name),
      standing: use(reads, { project: p, read: "standing-list" }, api.standingList, p),
      autonomy: use(reads, { project: p, read: "autonomous-work" }, api.autonomousWork, p, name),
      delegations: use(reads, { project: p, read: "delegations" }, api.delegations, p),
      holding: use(reads, { project: p, read: "chain-holding" }, api.chainHolding, p),
      states: use(reads, { project: p, read: "agent-states" }, api.agentStates, p),
    };
  }

  function release() {
    for (const handle of Object.values(handles)) if (handle) handle.release();
    handles = emptyHandles();
    held = null;
  }

  /** A line given up with no answer that the conversation holds after all: its sentence goes. */
  function seenAfterAll() {
    const key = keyOf("chat");
    const line = store().get(key)?.unanswered;
    if (!line) return;
    const said = /** @type {{ messages?: Record<string, unknown>[] } | null} */ (stateOf(handles.conversation).value);
    const there = (said && Array.isArray(said.messages) ? said.messages : [])
      .some((m) => (m.role === "user" || m.author === "person") && Number(m.id) > line.after && String(m.text || "").trim() === line.text.trim());
    if (there) store().put(key, { note: null, unanswered: null });
  }

  /** Build the model from the reads and draw it; what it drew becomes what the writes send. */
  function draw() {
    const p = project();
    const name = agent();
    if (gone || !p || !name) return;
    const pending = ctx.reads.pending(p);
    const entry = ctx.projects.find((e) => e.id === p);
    // what the tab shows of the store: a refusal that arrives for it draws here, and one that was waiting has been seen
    const tab = memory.tab || "Now";
    store().show(shower, tab === "Chat" ? [keyOf("chat")] : tab === "Profile" ? [keyOf("profile"), keyOf("memory")] : [], draw);
    const reads = saved();
    seenAfterAll();
    settleSent();
    const chat = store().get(keyOf("chat"));
    const profiled = store().get(keyOf("profile"));
    const edited = store().get(keyOf("memory"));
    // a project not accepted gives no agents, whatever was read before
    const accepted = ctx.service.state !== "not-accepted" && !(entry && entry.config && entry.config.accepted === false);
    // settings that wait give no agents, whatever was read before; a 412 with no command of an accepted project says only that the read failed
    const waits = !accepted && !(/** @type {{ accepted?: boolean }} */ (ctx.service).accepted);
    const said = panelStateOf(waits ? { ...ctx.service, state: "not-accepted" } : ctx.service, waits ? [{}] : [stateOf(handles.agents)]);
    const out = drawerOf({
      project: p, projectName: entry && entry.name ? entry.name : p, agent: name, said: said && said.kind !== "loading" ? said : null, now: new Date(),
      canConsent: Boolean(subtleOf()) && ctx.can("give-consent"),
      agents: stateOf(handles.agents), status: stateOf(handles.status), profile: reads.profile, conversation: stateOf(handles.conversation),
      timeline: stateOf(handles.timeline), memories: reads.memories, standing: stateOf(handles.standing), autonomy: stateOf(handles.autonomy),
      delegations: stateOf(handles.delegations), holding: stateOf(handles.holding), states: stateOf(handles.states),
      pending: pending ? { value: /** @type {any} */ (pending.value) || null, error: pending.error, loaded: pending.loaded } : { value: null, error: null, loaded: false },
      memory: { ...memory, unsent: chat?.lines || [], sayNote: chat?.note || null, onWay: Boolean(chat?.onWay),
        profileError: memory.profileError || profiled?.refused || null, editing: edited?.item ? { id: edited.item, error: edited.refused || null } : null }, threadClosed: agent() !== PLANNING && !threadsOpen(ctx.api),
      sayWithheld: ctx.can("say") ? null : lineText(["say"]),
    });
    const talk = /** @type {{ messages?: { id?: unknown }[] } | null} */ (stateOf(handles.conversation).value);
    newestLine = (talk && Array.isArray(talk.messages) ? talk.messages : []).reduce((most, m) => Math.max(most, Number(m.id) || 0), 0);
    drawnConsent = out.consent;
    drawnProfile = out.profile;
    drawnMemories = out.memories;
    drawnText = out.drawer.profile?.profile.text || "";
    // a memory in edit that was erased takes what was typed for it with it
    if (edited?.item && !out.memories.some((m) => m.id === edited.item) && stateOf(handles.memories).value) store().drop(keyOf("memory"));
    chatMemories = out.chatMemories;
    const answer = /** @type {AgentsAnswer | null} */ (stateOf(handles.agents).value);
    drawnAgent = answer && Array.isArray(answer.agents) ? answer.agents.find((a) => a && a.name === name) || null : null;
    screen.set({ drawer: out.drawer && { ...out.drawer, scope: p }, dialog: memory.dialog || null, chatMemories: out.chatMemories });
    if (toWrite && memory.tab && memory.tab !== "Chat") {
      const shownTab = screen.drawer.tabs.find((t) => t.textContent === memory.tab);
      if (shownTab && shownTab.isConnected) { toWrite = false; shownTab.focus(); }
    }
    const written = toWrite ? screen.drawer.composer() : null;
    if (written && written.el.isConnected) { toWrite = false; written.field.focus(); }
  }

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    hold();
    draw();
  }

  update(first);

  return {
    update,
    /**
     * The tour or a link shows a tab of the drawer (it presses nothing and sends nothing): false while the drawer does not hold that agent. `write`: the
     * focus goes into the drawer, to the message field on Chat once it is there, else to the tab.
     * @param {string} name @param {"Chat" | "Profile" | "Settings"} tab @param {boolean} [write]
     */
    showTab(name, tab, write) {
      hold();
      if (!name || agent() !== name) return false;
      memory.tab = tab;
      toWrite = Boolean(write);
      draw();
      return true;
    },
    dispose() {
      gone = true;
      store().show(shower, [], null);
      release();
      drawnConsent = null;
      drawnProfile = null;
      drawnAgent = null;
      screen.set({ drawer: null });
    },
  };
}
