// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/social/lines.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; the lines are translated to English with their emoji removed; only the pools listed below; the placeholder nome is name; timeLine is not ported.
//
// MIT License
//
// Copyright (c) 2026 Márcio Junior // validate: allow english-only -- the copyright holder's name
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in all
// copies or substantial portions of the Software.
//
// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
// IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
// FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
// AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
// LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
// OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
// SOFTWARE.

// The short lines of idle figures (the bubbles): a fixed table, no model. `{name}` is the other figure's shown name and `{a}`, `{b}` the score. Nothing here
// depends on the speaker's gender, and no line states anything about real work, projects, colleagues, money or the clock (decision D7 of WP-IDLE). Pure.

/** @typedef {readonly string[]} Pool */

/** @type {Readonly<Record<string, Pool>>} */
export const POOLS = Object.freeze({
  invitePingpong: Object.freeze(["Table tennis?", "Up for a quick game?", "Come and play table tennis!"]),
  inviteTalk: Object.freeze(["Hi, all good?", "Hey, {name}!", "Got a minute?", "Hi, {name}! How is it going?"]),
  accept: Object.freeze(["Let's go!", "I'm in!", "Deal!", "Right now!", "Sure!", "You bet!"]),
  point: Object.freeze(["Point!", "Take that!", "Off the edge!", "Smash!", "Return that one!"]),
  cheer: Object.freeze(["Nice!", "Go, {name}!", "Whoa!", "What a shot!"]),
  final: Object.freeze(["{a} to {b}!", "I won {a} to {b}!"]),
  lose: Object.freeze(["That one did not count!", "Lucky you...", "Fine, fine..."]),
  walkover: Object.freeze(["I win by walkover!"]),
  smalltalk: Object.freeze(["Plans for the weekend?", "I need a holiday.", "What a day, huh.", "Nice and quiet here.", "One step at a time.", "Breathe... all is well.",
    "This coffee is strong!", "No coffee, no smile.", "I am reading a great book.", "I finished that book!"]),
  jokes: Object.freeze(["What do you call a bear with no teeth? A gummy bear.", "Why don't eggs tell jokes? They'd crack up.", "I used to hate facial hair, but then it grew on me.",
    "What do you call cheese that is not yours? Nacho cheese.", "I only know 25 letters of the alphabet. I don't know y."]),
  react: Object.freeze(["Really?!", "No way!", "True!", "Haha", "Tell me about it...", "Right.", "You're kidding!"]),
  laugh: Object.freeze(["Hahaha!", "Haha!"]),
  called: Object.freeze(["Oops, I'm needed!", "Off I go!", "Back in a moment!", "Got to go!"]),
});

/**
 * @typedef {{ name?: string, a?: number | string, b?: number | string }} LineVars
 */

/**
 * Fill the fields of a line. With no value for a field the line is dropped (null).
 * @param {string} line @param {LineVars} vars
 * @returns {string | null}
 */
export function fill(line, vars) {
  let ok = true;
  const out = line.replace(/\{(name|a|b)\}/g, (_, k) => {
    const v = /** @type {Record<string, string | number | undefined>} */ (vars)[k];
    if (v === undefined || v === "") {
      ok = false;
      return "";
    }
    return String(v);
  });
  return ok ? out : null;
}

/**
 * Draw a line of a pool (avoiding `avoid` and the lines that cannot be filled).
 * @param {Pool} pool @param {() => number} rng @param {LineVars} [vars] @param {string | null} [avoid]
 * @returns {string}
 */
export function pick(pool, rng, vars = {}, avoid = null) {
  const n = pool.length;
  const start = Math.floor(rng() * n);
  /** @type {string | null} */
  let fallback = null;
  for (let i = 0; i < n; i++) {
    const s = fill(pool[(start + i) % n], vars);
    if (s === null) continue;
    if (s !== avoid) return s;
    fallback = fallback ?? s;
  }
  return fallback ?? pool.find((l) => !/\{\w+\}/.test(l)) ?? "...";
}
