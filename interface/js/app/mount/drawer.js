// @ts-check
// The mount of SCREEN-4, the agent drawer (`#/p/<id>/agent/<name>`), owned by package C-3. It puts the drawer screen in the base's frame (D-2), registers
// the reads it needs (`reads.use`: the project's agents and status, which the shell already holds, the agent's profile, and the project conversation for
// the planning agent), builds the drawer's model from them on every draw (`models/drawer.js`) and wires the drawer's handlers to the client:
//   - Mode: a narrower mode only (`set-mode`; agents REQ-80): a wider word is never sent, and Resume sends nothing, it opens the Settings tab where the
//     wider modes are terminal commands to copy. Pause is `set-mode` with `stopped`.
//   - Model: a row whose fixing needs no consent is `set-model`; one that needs it draws the service's warning, and "I consent" sends `give-consent`
//     with the model, the mode and the configuration's hash of the `agents` answer that drew it, and the sha256 of the warning text it drew, hashed
//     here with `crypto.subtle` (agents REQ-31, REQ-32). Without `crypto.subtle` no button is drawn, only the command.
//   - Profile: Save is `profile-set` with the sha256 of the `profile` answer that drew the text; Accept and Reject send the drawn proposal's sha256.
//   - Chat: only the planning agent's sends (`say`, the project conversation, D-10 and D-15); any other agent's sends nothing until G-32.
// A hash or a configuration is never read at the click: what was drawn is what is sent (the plan's section 7.3, paths 5 and 6). Memory, the timeline,
// the standing approvals and autonomous work's estimate have no read yet and draw the one sentence of `NOT_AVAILABLE` (D-4).

import { lineText } from "../../permissions.js";
import { createScreen } from "../../screens/agent_drawer.js";
import { agentHash, auditHash, cardHash, controlHash, guideHash, taskHash, teamHash } from "../routes.js";
import { PLANNING } from "../models/chrome.js";
import { drawerOf, fixedRow, isNarrower, modelWord } from "../models/drawer.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../models/drawer.js").DrawerMemory} DrawerMemory
 * @typedef {import("../models/drawer.js").DrawnConsent} DrawnConsent
 * @typedef {import("../models/drawer.js").DrawnProfile} DrawnProfile
 * @typedef {import("../models/drawer.js").AgentsAnswer} AgentsAnswer
 * @typedef {import("../models/drawer.js").AgentRow} AgentRow
 * @typedef {import("../models/drawer.js").Read<any>} AnyRead
 */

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
 * @typedef {{ state: () => import("../reads.js").ReadState, release: () => void }} Held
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

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  /** @type {string | null} the project and the agent the reads and the memory below belong to */
  let held = null;
  /** @type {{ agents: Held | null, status: Held | null, profile: Held | null, conversation: Held | null }} */
  let handles = { agents: null, status: null, profile: null, conversation: null };
  /** @type {DrawerMemory} */
  let memory = {};
  /** What the last draw bound the writes to (section 7.3): replaced on every draw, read at the click and never fetched there. */
  /** @type {DrawnConsent | null} */
  let drawnConsent = null;
  /** @type {DrawnProfile | null} */
  let drawnProfile = null;
  /** @type {AgentRow | null} the agent row of the last draw */
  let drawnAgent = null;
  let busy = false;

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

  /** Run one write at a time; `fail` gets the service's sentence of a refusal. @param {() => Promise<unknown>} send @param {(text: string) => void} fail */
  async function write(send, fail) {
    if (busy) return false;
    busy = true;
    try {
      await send();
      return true;
    } catch (e) {
      fail(refusal(e, "The service refused it."));
      return false;
    } finally {
      busy = false;
      draw();
    }
  }

  /** @param {string} op */
  const allowed = (op) => ctx.can(op);

  const screen = createScreen({
    frame: first.frame || undefined, layout: first.layout, agentLook: first.agentLook,
    handlers: {
      drawer: {
        lookOf: first.agentLook,
        href,
        onCopy: (text) => copy(text),
        onClose: () => ctx.close(),
        onTab: (tab) => { memory.tab = tab; },
        onFollow: () => {},
        onShowMore: () => {},
        onOpenDecision: (id) => ctx.go(cardHash(project(), id)),
        onOpenTask: (id) => ctx.go(taskHash(project(), id)),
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
        onModel: (id) => {
          const row = drawnAgent;
          if (!row) return;
          const word = modelWord(id);
          const entry = (row.model_commands || []).find((c) => c && c.model === word);
          memory.chosen = id;
          memory.settingsError = null;
          if (entry && entry.consent === true) { draw(); return; }   // drawn with the warning; the consent is its own write
          if (id === fixedRow(row)) { memory.chosen = null; draw(); return; }
          const name = agent();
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
        onSaveProfile: (text) => {
          const drawn = drawnProfile;
          if (!drawn) { memory.profileError = "The profile is not read yet."; draw(); return; }
          if (!allowed("profile-set")) { memory.profileError = lineText(["profile-set"]); draw(); return; }
          const name = agent();
          memory.profileError = null;
          write(() => ctx.api.profileSet(project(), name, text, drawn.base), (t) => { memory.profileError = t; });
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
        // only the planning agent's chat is a conversation the service has (D-15); any other agent's sends nothing until G-32
        onSend: (text) => {
          if (agent() !== PLANNING || !text.trim()) return;
          const p = project();
          const composer = screen.drawer.composer();
          write(async () => {
            const job = await ctx.api.say(p, text);
            if (composer) composer.clear();
            if (job && typeof job === "object" && typeof /** @type {{ job?: unknown }} */ (job).job === "string") {
              ctx.reads.follow(/** @type {import("../reads.js").Job} */ (job)).catch(() => {});
            }
          }, () => { memory.unsent = [...(memory.unsent || []), text]; if (composer) composer.clear(); });
        },
        // memory and the chat's erasure have no operation yet (G-37): an erase dialog the screen opened is closed again and sends nothing
        onEditMemory: () => draw(),
        onEraseMemory: () => draw(),
        onEraseAll: () => draw(),
        onEraseChat: () => draw(),
      },
      onErase: () => {},
    },
  });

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
    handles = {
      agents: use(reads, { project: p, read: "agents" }, ctx.api.agents, p),
      status: use(reads, { project: p, read: "status" }, ctx.api.status, p),
      profile: use(reads, { project: p, read: "profile" }, ctx.api.profile, p, name),
      conversation: name === PLANNING ? use(reads, { project: p, read: "conversation" }, ctx.api.conversation, p, { conversation: "project" }) : null,
    };
  }

  function release() {
    for (const handle of Object.values(handles)) if (handle) handle.release();
    handles = { agents: null, status: null, profile: null, conversation: null };
    held = null;
  }

  /** Build the model from the reads and draw it; what it drew becomes what the writes send. */
  function draw() {
    const p = project();
    const name = agent();
    if (!p || !name) return;
    const pending = ctx.reads.pending(p);
    const entry = ctx.projects.find((e) => e.id === p);
    const out = drawerOf({
      project: p, projectName: entry && entry.name ? entry.name : p, agent: name, accepted: ctx.service.state !== "not-accepted", now: new Date(),
      canConsent: Boolean(subtleOf()) && ctx.can("give-consent"),
      agents: stateOf(handles.agents), status: stateOf(handles.status), profile: stateOf(handles.profile), conversation: stateOf(handles.conversation),
      pending: pending ? { value: /** @type {any} */ (pending.value) || null, error: pending.error, loaded: pending.loaded } : { value: null, error: null, loaded: false },
      memory,
    });
    drawnConsent = out.consent;
    drawnProfile = out.profile;
    const answer = /** @type {AgentsAnswer | null} */ (stateOf(handles.agents).value);
    drawnAgent = answer && Array.isArray(answer.agents) ? answer.agents.find((a) => a && a.name === name) || null : null;
    screen.set({ drawer: out.drawer, dialog: null });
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
    dispose() {
      release();
      drawnConsent = null;
      drawnProfile = null;
      drawnAgent = null;
      screen.set({ drawer: null });
    },
  };
}
