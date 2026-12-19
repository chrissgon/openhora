"""Tests of the new page's preferences module (interface/js/app/prefs.js): the five preferences of the settings popover (SCREEN-21) kept in the tab's
sessionStorage, each under its own `openhora.pref.` key (world-layout NFR-9, connections-control REQ-28 and REQ-71, agents REQ-66); their defaults (dark,
important, automatic, off, on); a reload that keeps them (connections-control EDGE-47); a refused storage that keeps them in memory for the page load only
(agents EDGE-28); and the colour mode put on the root element. No browser: the module runs under Node with a stand-in `window.sessionStorage` that records
every key it is asked for, and a fresh import (a query on the module's URL) stands in for a reload of the page.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_prefs.py
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import standin_tree as st

JS = st.REPO / "interface" / "js"
PREFS = JS / "app" / "prefs.js"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed: the module is tested only by its text")

KEYS = ["openhora.pref.mode", "openhora.pref.bubbles", "openhora.pref.daylight", "openhora.pref.sound", "openhora.pref.seasons"]
DEFAULT_VALUES = {"mode": "dark", "bubbles": "important", "daylight": "automatic", "sound": False, "seasons": True, "storage": "ok"}

# A stand-in sessionStorage that records every key it is asked for, and a root element that records the colour mode's attribute.
KIT = r"""
const PREFS = "@JS@/app/prefs.js";
let loads = 0;
/** A fresh copy of the module, as a reload of the page gets. */
export const load = () => import(PREFS + "?load=" + (++loads));
export function storageOf(initial = {}) {
  const items = { ...initial };
  const asked = new Set();
  return {
    items, asked,
    getItem(k) { asked.add(k); return Object.prototype.hasOwnProperty.call(items, k) ? items[k] : null; },
    setItem(k, v) { asked.add(k); items[k] = String(v); },
    removeItem(k) { asked.add(k); delete items[k]; },
    clear() { asked.add("*clear*"); for (const k of Object.keys(items)) delete items[k]; },
    key(i) { return Object.keys(items)[i] ?? null; },
    get length() { return Object.keys(items).length; },
  };
}
export function rootOf() {
  const attrs = {};
  return { attrs, setAttribute(k, v) { attrs[k] = String(v); }, removeAttribute(k) { delete attrs[k]; }, getAttribute(k) { return k in attrs ? attrs[k] : null; } };
}
"""


def run_node(tmp_path: Path, body: str) -> dict:
    """Run `body` (an ES module that prints one JSON line) with Node and return what it printed."""
    (tmp_path / "kit.mjs").write_text(KIT.replace("@JS@", JS.as_uri()), encoding="utf-8")
    script = tmp_path / "check.mjs"
    script.write_text('import { load, storageOf, rootOf } from "./kit.mjs";\n' + body, encoding="utf-8")
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


@needs_node
def test_a_new_session_starts_on_the_defaults_and_the_colour_mode_is_dark(tmp_path):
    out = run_node(tmp_path, r"""
const store = storageOf();
globalThis.window = { sessionStorage: store };
const p = await load();
const root = rootOf();
const applied = p.applyMode(undefined, root);
console.log(JSON.stringify({
  names: p.NAMES, keys: p.KEYS, defaults: p.DEFAULTS, values: p.values(), words: p.NAMES.map((n) => p.get(n)),
  applied, attrs: root.attrs, written: store.items, asked: [...store.asked].sort(),
}));
""")
    assert out["names"] == ["mode", "bubbles", "daylight", "sound", "seasons"]
    assert out["keys"] == dict(zip(out["names"], KEYS)), "each preference has its own key of NFR-9"
    assert out["defaults"] == {"mode": "dark", "bubbles": "important", "daylight": "auto", "sound": "off", "seasons": "auto"}, "shared-contracts' stored defaults"
    assert out["values"] == DEFAULT_VALUES, "dark, important, automatic, off, on: in the settings block's words"
    assert out["words"] == ["dark", "important", "auto", "off", "auto"]
    assert out["applied"] == "dark" and out["attrs"] == {"data-pui-mode": "dark"}, "the colour mode is dark on the first load of a session (REQ-28)"
    assert out["written"] == {}, "reading writes nothing"
    assert set(out["asked"]) <= set(KEYS), "only the five keys are read"


@needs_node
def test_each_choice_is_kept_under_its_own_key_and_a_reload_reads_it_back(tmp_path):
    out = run_node(tmp_path, r"""
const store = storageOf();
globalThis.window = { sessionStorage: store };
const p = await load();
const heard = [];
const stop = p.onChange((name, word) => heard.push([name, word]));
// the settings block's own values: a mode word, a bubbles word, "automatic"/"day"/"night", and the two switches as booleans
const kept = [p.set("mode", "light"), p.set("bubbles", "none"), p.set("daylight", "night"), p.set("sound", true), p.set("seasons", false)];
stop();
p.set("bubbles", "all");
const before = p.values();
const again = await load();                       // a reload of the tab: the same sessionStorage, a fresh module
const root = rootOf();
console.log(JSON.stringify({
  kept, heard, before, after: again.values(), applied: again.applyMode(undefined, root), attrs: root.attrs,
  written: store.items, asked: [...store.asked].sort(),
}));
""")
    assert out["kept"] == ["light", "none", "night", "on", "none"], "set returns the stored word"
    assert out["heard"] == [["mode", "light"], ["bubbles", "none"], ["daylight", "night"], ["sound", "on"], ["seasons", "none"]], "listeners hear each choice until stopped"
    assert out["written"] == {
        "openhora.pref.mode": "light", "openhora.pref.bubbles": "all", "openhora.pref.daylight": "night",
        "openhora.pref.sound": "on", "openhora.pref.seasons": "none",
    }, "each preference under its own key, in shared-contracts' words, and nothing else"
    expected = {"mode": "light", "bubbles": "all", "daylight": "night", "sound": True, "seasons": False, "storage": "ok"}
    assert out["before"] == expected
    assert out["after"] == expected, "a reload keeps the choices of the session (EDGE-47)"
    assert out["applied"] == "light" and out["attrs"] == {"data-pui-mode": "light"}
    assert set(out["asked"]) <= set(KEYS), "no key outside NFR-9's five is read or written"


@needs_node
def test_the_block_words_map_to_the_stored_words_and_back(tmp_path):
    out = run_node(tmp_path, r"""
globalThis.window = { sessionStorage: storageOf() };
const p = await load();
const out = {};
out.automatic = [p.set("daylight", "day"), p.values().daylight, p.set("daylight", "automatic"), p.values().daylight, p.get("daylight")];
out.sound = [p.set("sound", "on"), p.values().sound, p.set("sound", false), p.values().sound];
out.seasons = [p.set("seasons", "none"), p.values().seasons, p.set("seasons", true), p.values().seasons];
out.mode = [p.set("mode", "system"), p.values().mode];
out.wordOf = [p.wordOf("daylight", "automatic"), p.wordOf("daylight", "auto"), p.wordOf("sound", true), p.wordOf("seasons", false), p.wordOf("mode", "blue"), p.wordOf("sound", "loud")];
console.log(JSON.stringify(out));
""")
    assert out["automatic"] == ["day", "day", "auto", "automatic", "auto"], "the shown word is automatic, the stored word auto"
    assert out["sound"] == ["on", True, "off", False]
    assert out["seasons"] == ["none", False, "auto", True]
    assert out["mode"] == ["system", "system"]
    assert out["wordOf"] == ["auto", "auto", "on", "none", None, None]


@needs_node
def test_an_unknown_word_reads_as_the_default_and_an_unknown_value_changes_nothing(tmp_path):
    out = run_node(tmp_path, r"""
const store = storageOf({ "openhora.pref.mode": "blue", "openhora.pref.bubbles": "", "openhora.pref.daylight": "automatic", "openhora.pref.sound": "true", "openhora.pref.seasons": "none" });
globalThis.window = { sessionStorage: store };
const p = await load();
const read = p.values();
const refusedSets = [p.set("mode", "blue"), p.set("bubbles", true), p.set("sound", "loud"), p.set("daylight", "")];
const errors = [];
for (const bad of ["token", "colour", ""]) { try { p.set(bad, "dark"); errors.push(null); } catch (e) { errors.push(String(e.message)); } }
try { p.get("token"); errors.push(null); } catch (e) { errors.push(String(e.message)); }
console.log(JSON.stringify({ read, refusedSets, errors, written: store.items }));
""")
    assert out["read"] == {**DEFAULT_VALUES, "seasons": False}, "an unknown or empty word is the default; a known word is kept"
    assert out["refusedSets"] == ["dark", "important", "off", "auto"], "a value that is no word of its preference keeps the one in force"
    assert out["written"]["openhora.pref.mode"] == "blue" and out["written"]["openhora.pref.daylight"] == "automatic", "nothing was written for a refused value"
    assert all(e and e.startswith("not a preference") for e in out["errors"]), "a name outside the five is refused, so no sixth key is ever written"


@needs_node
def test_a_refused_storage_keeps_the_choices_for_the_page_load_and_a_reload_starts_on_the_defaults(tmp_path):
    out = run_node(tmp_path, r"""
// the browser blocks storage: the getter itself throws (EDGE-28)
globalThis.window = {};
Object.defineProperty(globalThis.window, "sessionStorage", { get() { throw new Error("SecurityError"); } });
const p = await load();
const first = p.values();
p.set("bubbles", "none"); p.set("mode", "light"); p.set("sound", true);
const held = p.values();
const again = await load();
console.log(JSON.stringify({ first, held, reloaded: again.values() }));
""")
    assert out["first"] == {**DEFAULT_VALUES, "storage": "refused"}, "the defaults, and the popover can say the storage is refused"
    assert out["held"] == {**DEFAULT_VALUES, "bubbles": "none", "mode": "light", "sound": True, "storage": "refused"}, "the choice holds for the page load"
    assert out["reloaded"] == {**DEFAULT_VALUES, "storage": "refused"}, "a reload returns to the defaults, as with no storage at all"


@needs_node
def test_a_write_the_storage_refuses_still_holds_in_memory_and_says_refused(tmp_path):
    out = run_node(tmp_path, r"""
const store = storageOf();
store.setItem = () => { throw new Error("QuotaExceededError"); };
globalThis.window = { sessionStorage: store };
const p = await load();
const before = p.storageState();
const kept = p.set("daylight", "day");
const nothing = (() => { delete globalThis.window; return null; })();
const p2 = await load();
console.log(JSON.stringify({ before, kept, after: p.values(), items: store.items, noWindow: p2.values(), noWindowMode: p2.applyMode() }));
""")
    assert out["before"] == "ok"
    assert out["kept"] == "day" and out["after"]["daylight"] == "day" and out["after"]["storage"] == "refused"
    assert out["items"] == {}
    assert out["noWindow"] == {**DEFAULT_VALUES, "storage": "refused"} and out["noWindowMode"] == "dark", "no window at all: the defaults, nothing to set"


@needs_node
def test_the_colour_mode_is_put_on_the_root_and_system_removes_it(tmp_path):
    out = run_node(tmp_path, r"""
globalThis.window = { sessionStorage: storageOf() };
const p = await load();
const root = rootOf();
const steps = [];
for (const mode of ["light", "system", "dark", "blue"]) { const applied = p.applyMode(mode, root); steps.push([applied, root.getAttribute(p.MODE_ATTRIBUTE)]); }
console.log(JSON.stringify({ attribute: p.MODE_ATTRIBUTE, steps }));
""")
    assert out["attribute"] == "data-pui-mode", "the library's own attribute, as js/mode.js set it"
    assert out["steps"] == [["light", "light"], ["system", None], ["dark", "dark"], ["dark", "dark"]], "system leaves the scheme to the system; an unknown word is dark"


@needs_node
def test_the_token_and_every_other_key_stay_untouched(tmp_path):
    out = run_node(tmp_path, r"""
const store = storageOf({ "workbench.session.credential": "x".repeat(40), "openhora.token": "y".repeat(40), "other": "z" });
globalThis.window = { sessionStorage: store };
const p = await load();
for (const n of p.NAMES) p.get(n);
p.set("mode", "light"); p.set("seasons", false); p.values(); p.storageState();
console.log(JSON.stringify({ items: store.items, asked: [...store.asked].sort() }));
""")
    assert out["items"]["workbench.session.credential"] == "x" * 40 and out["items"]["openhora.token"] == "y" * 40 and out["items"]["other"] == "z"
    assert set(out["asked"]) <= set(KEYS), f"the module asked for keys outside NFR-9's five: {out['asked']}"


def test_the_module_is_checked_imports_nothing_at_run_time_and_stores_only_in_the_session():
    text = PREFS.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check\n")
    assert not re.search(r"^\s*import\b", text, re.M), "a leaf module: only a type is imported, in a JSDoc comment"
    assert "localStorage" not in text and "document.cookie" not in text and "indexedDB" not in text
    assert sorted(set(re.findall(r'"(openhora\.[^"]*)"', text))) == sorted(KEYS)
