// @ts-check
// The mount of SCREEN-1, the entry gate on the loopback page (the plan's section 3.2): drawn by the shell in place of every base while the page holds no
// token, and again after the service refused the token (a 401). It reads `GET /token-file` with no token (`api.tokenFile`, answered on the loopback
// socket only) to show the command, built by the service, that copies the token on the browser's system; Continue checks the pasted text's shape, keeps
// it with `setToken` (the token module's one writer besides the old page) and tells the shell, which reads the project list with it. The token is never
// drawn, never put in a URL and never logged; the command is the service's string, picked by system and joined with nothing (R4D-4).
// The colour-mode button cycles System, Light, Dark through the preferences (`prefs.js`). The LAN page (the pairing sheet) waits for the pairing routes
// (G-38): until they land the gate shows the token prompt on every page, as today's page does.

import { markImage } from "../../brand.js";
import { looksLikeToken, setToken as realSetToken } from "../../token.js";
import { createScreen } from "../../screens/entry_gate.js";

/**
 * @typedef {"desk" | "phone"} Layout
 * @typedef {"system" | "dark" | "light"} Mode
 * @typedef {"macos" | "linux" | "windows"} System
 * @typedef {import("../../screens/entry_gate.js").LoopbackModel} LoopbackModel
 * @typedef {import("../../blocks/copy.js").Copier} Copier
 * @typedef {import("../../blocks/copy.js").Later} Later
 * @typedef {{ userAgent?: string, touchPoints?: number }} Hints
 */

/**
 * What the shell gives the gate. `error` is the sentence drawn under the field when the gate opens (the refusal of a token the service did not accept);
 * `onToken` is called once a token of the right shape is kept. `host` is the address the page was opened on; `platform` and `hints` name the browser's
 * system (the browser's own when left out). `setToken`, `copy` and `later` are for a test.
 * @typedef {{
 *   layout: Layout, api: { tokenFile: (options?: { signal?: AbortSignal }) => Promise<unknown> }, prefs: typeof import("../prefs.js"),
 *   onToken: () => void, error?: string | null, host?: string, platform?: string, hints?: Hints, setToken?: (token: string) => void,
 *   copy?: Copier, later?: Later,
 * }} EntryContext
 */

/** The refusal of a token the service did not accept (today's words, `views/token-prompt.js` by way of `main.js`'s `onAuthFailure`). */
export const REFUSED = "The token was not accepted. The service writes a new token every time it starts: read the token file again.";
/** The refusal of pasted text that is not a token's shape (flows.md SCREEN-1, today's words). */
export const MALFORMED = "That does not look like the token: it is one line of 32 or more characters, with no spaces.";
/** How long the read of the token file's command may take before the gate gives up on it. */
export const TOKEN_FILE_MS = 4000;

/** The colour modes in the order the gate's button cycles them. */
export const MODES = Object.freeze(/** @type {Mode[]} */ (["system", "light", "dark"]));

/** The entry of the service's `commands` for each system: the page picks one of the strings the service built. */
const COMMAND_KEY = Object.freeze(/** @type {Record<System, string>} */ ({ macos: "macos", linux: "linux", windows: "powershell" }));

/**
 * The system a browser's platform string names, or null for any other. The string is a hint, not a fact: an Android browser that says "Linux" and a
 * touch device that says "MacIntel" (an iPad in its desktop mode) have no terminal to run the command in, so both are unknown (today's `systemOf`).
 * @param {unknown} platform
 * @param {Hints} [hints]
 * @returns {System | null}
 */
export function systemOf(platform, hints = {}) {
  if (typeof platform !== "string") return null;
  if (/android/i.test(String(hints.userAgent || ""))) return null;
  if (/^win/i.test(platform)) return "windows";
  if (/^mac/i.test(platform)) return Number(hints.touchPoints) > 1 ? null : "macos";
  if (/^linux|^x11/i.test(platform)) return "linux";
  return null;
}

/**
 * The service's command for the system, or "" when the answer names none (an older service, a path with no safe command, a system not told apart).
 * @param {unknown} answer the answer of `GET /token-file`
 * @param {System | null} system
 */
export function commandOf(answer, system) {
  if (!system || !answer || typeof answer !== "object") return "";
  const commands = /** @type {{ commands?: unknown }} */ (answer).commands;
  if (!commands || typeof commands !== "object") return "";
  const found = /** @type {Record<string, unknown>} */ (commands)[COMMAND_KEY[system]];
  return typeof found === "string" ? found : "";
}

/** The browser's platform string and hints, read once. @returns {{ platform: string, hints: Hints }} */
function browserSystem() {
  if (typeof navigator === "undefined" || !navigator) return { platform: "", hints: {} };
  const data = /** @type {{ userAgentData?: { platform?: string } }} */ (/** @type {unknown} */ (navigator)).userAgentData;
  return {
    platform: String((data && data.platform) || navigator.platform || ""),
    hints: { userAgent: String(navigator.userAgent || ""), touchPoints: Number(navigator.maxTouchPoints) || 0 },
  };
}

/** The mark as a decorative image (the gate names the product beside it). @param {number} size */
const mark = (size) => markImage(size, "");

/**
 * Draw the gate. Returns its element (the shell puts it in the page) and `dispose`, which drops a token-file read still in flight.
 * @param {EntryContext} ctx
 */
export function mount(ctx) {
  const keep = ctx.setToken || realSetToken;
  const found = ctx.platform === undefined ? browserSystem() : { platform: ctx.platform, hints: ctx.hints || {} };
  const known = systemOf(found.platform, found.hints);
  // a system the gate cannot tell apart gets no name and no command: the block then names no system (the model's `system` is left out, not guessed)
  let model = /** @type {LoopbackModel} */ ({
    page: "loopback", host: ctx.host || "127.0.0.1", mode: modeOf(ctx.prefs.get("mode")), ...(known ? { system: known } : {}), command: "", error: ctx.error || null,
  });
  let live = true;
  const screen = createScreen({
    layout: ctx.layout, mark,
    handlers: {
      continue: (text) => {
        const pasted = String(text || "").trim();
        if (!looksLikeToken(pasted)) { draw({ error: MALFORMED, value: "" }); return; }
        keep(pasted);
        ctx.onToken();
      },
      mode: () => {
        const next = MODES[(MODES.indexOf(modeOf(ctx.prefs.get("mode"))) + 1) % MODES.length];
        ctx.prefs.set("mode", next);
        ctx.prefs.applyMode(next);
        draw({ mode: next });
      },
      ...(ctx.copy ? { copy: ctx.copy } : {}),
      ...(ctx.later ? { later: ctx.later } : {}),
    },
  });

  /** @param {Partial<LoopbackModel>} change */
  function draw(change) {
    if (!live) return;
    model = { ...model, ...change };
    screen.set(model);
  }

  draw({});
  const controller = typeof AbortController === "undefined" ? null : new AbortController();
  const timer = controller ? setTimeout(() => controller.abort(), TOKEN_FILE_MS) : null;
  ctx.api.tokenFile(controller ? { signal: controller.signal } : {})
    .then((answer) => { if (known) draw({ command: commandOf(answer, known) }); })
    .catch(() => { /* an older service, or no answer: the gate keeps the field and the steps */ })
    .finally(() => { if (timer !== null) clearTimeout(timer); });

  return {
    el: screen.el,
    dispose() {
      live = false;
      if (controller) controller.abort();
    },
  };
}

/** A stored colour mode as the gate's button names it. @param {string} word @returns {Mode} */
function modeOf(word) {
  return word === "dark" || word === "light" ? word : "system";
}
