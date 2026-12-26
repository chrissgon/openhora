"""The test kit of the interface's tests: the paths, the Node check, the fake documents and the four Node runners that the
interface's tests share. Not a test file.

Its contents are copied, unchanged, from four test files of the old page (`test_interface_floor.py`, `test_interface_lobby.py`,
`test_interface_adjustments.py`, `test_interface_plates_meters.py`) and from `test_interface_scene.py`, whose fake document the
Lobby's runner writes. Those files are deleted with the old page; the tests that stay import from here instead, so that no
kept test imports a test file that is deleted. The four old files import these names from here too, under their old names,
until they go. `test_interface_kit.py` guards both: no kept test imports a deleted test file, and the copies are the same text.

The four runners differ in the fake document they write and in their time limit, as their old files did:
  run_floor_node        FAKE_DOM (the Floor's fake document), 60 s
  run_lobby_node        SCENE_DOM + LOBBY_EXTRA (the frame's fake document, with what the Lobby's modules use), 60 s
  run_adjustments_node  FAKE_DOM + ADJUSTMENTS_EXTRA (the Floor's, with the Lobby's additions and `dataset`; `find` is `where`), 90 s
  run_plates_node       FAKE_DOM, or the fake document passed as `dom`, 90 s
Each runs `body` (an ES module that prints one JSON line) with Node, replacing `@JS@` by the URI of interface/js and `@FAKE@`
by the URI of the fake document it wrote, and returns what the module printed.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

import standin_tree as st

INTERFACE = st.REPO / "interface"
JS = INTERFACE / "js"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed: the pure modules are tested only by their text")


# --- the fake documents ------------------------------------------------------------------------------------------------------

# For a call that follows work no number of turns bounds (a digest of crypto.subtle): `waitFor` waits until `holds`, at most `ms`, then fails with what
# `seen` gives. FAKE_DOM and the fake document of run_lobby_node export it.
WAIT_FOR = r"""
export async function waitFor(holds, seen, ms = 2000) {
  const end = Date.now() + ms;
  while (!holds()) {
    if (Date.now() >= end) throw new Error(`the condition did not hold within ${ms} ms; seen: ${JSON.stringify(seen())}`);
    await new Promise((r) => setTimeout(r, 1));
  }
}
"""

# The Floor's fake document (test_interface_floor.py): enough to build and press the cards.
FAKE_DOM = r"""
class FakeText { constructor(data) { this.data = String(data); this.parent = null; this.isText = true; } get textContent() { return this.data; } }
function matches(node, selector) {
  if (!node || node.isText) return false;
  for (const part of selector.split(",").map((s) => s.trim())) {
    let ok = true;
    const tag = part.match(/^[a-z][a-z0-9]*/);
    if (tag && node.tagName.toLowerCase() !== tag[0]) ok = false;
    for (const m of part.matchAll(/\.([A-Za-z0-9_-]+)/g)) if (!node.cls().includes(m[1])) ok = false;
    for (const m of part.matchAll(/#([A-Za-z0-9_-]+)/g)) if (node.attrs.id !== m[1]) ok = false;
    for (const m of part.matchAll(/\[([a-z-]+)(?:="?([^"\]]*)"?)?\]/g)) if (!(m[1] in node.attrs) || (m[2] !== undefined && node.attrs[m[1]] !== m[2])) ok = false;
    if (ok) return true;
  }
  return false;
}
export class FakeNode {
  get parentElement() { return this.parent; }
  constructor(tag) {
    this.tagName = tag.toUpperCase(); this.attrs = {}; this.children = []; this.parent = null; this.listeners = {};
    this.style = { setProperty: () => {} }; this.disabled = false; this.value = ""; this.open = false; this.focused = false;
    const owner = this;
    this.classList = {
      add: (...n) => { const s = new Set(owner.cls()); n.forEach((x) => s.add(x)); owner.attrs.class = [...s].join(" "); },
      remove: (...n) => { const s = new Set(owner.cls()); n.forEach((x) => s.delete(x)); owner.attrs.class = [...s].join(" "); },
      toggle: (n, on) => { const s = new Set(owner.cls()); const want = on === undefined ? !s.has(n) : on; want ? s.add(n) : s.delete(n); owner.attrs.class = [...s].join(" "); return want; },
      contains: (n) => owner.cls().includes(n),
    };
  }
  cls() { return (this.attrs.class || "").split(/\s+/).filter(Boolean); }
  get hidden() { return "hidden" in this.attrs; }
  set hidden(v) { if (v) this.attrs.hidden = ""; else delete this.attrs.hidden; }
  get id() { return this.attrs.id || ""; }
  get isConnected() { return true; }
  get children_() { return this.children; }
  setAttribute(n, v) { this.attrs[n] = String(v); }
  getAttribute(n) { return n in this.attrs ? this.attrs[n] : null; }
  removeAttribute(n) { delete this.attrs[n]; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener() {}
  append(...items) { for (const it of items) { const n = it instanceof FakeNode || it instanceof FakeText ? it : new FakeText(it); if (n.parent) n.parent.children = n.parent.children.filter((c) => c !== n); n.parent = this; this.children.push(n); } }
  replaceChildren(...items) { this.children.forEach((c) => { c.parent = null; }); this.children = []; this.append(...items); }
  remove() { if (this.parent) this.parent.children = this.parent.children.filter((c) => c !== this); this.parent = null; }
  contains(n) { for (let x = n; x; x = x.parent) if (x === this) return true; return false; }
  focus() { this.focused = true; globalThis.document.activeElement = this; }
  scrollIntoView() {}
  dispatchEvent() { return true; }
  showModal() { this.open = true; }
  close() { this.open = false; }
  set textContent(v) { this.replaceChildren(String(v)); }
  get textContent() { return this.children.map((c) => c.textContent).join(""); }
  *walk() { yield this; for (const c of this.children) if (c instanceof FakeNode) yield* c.walk(); }
  querySelectorAll(selector) {
    const parts = selector.trim().split(/\s+/);
    const last = parts[parts.length - 1];
    return [...this.walk()].filter((n) => {
      if (n === this || !matches(n, last)) return false;
      let at = n.parent;
      for (let i = parts.length - 2; i >= 0; i--) {
        while (at && at !== this && !matches(at, parts[i])) at = at.parent;
        if (!at || at === this) return false;
        at = at.parent;
      }
      return true;
    });
  }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
  closest() { return null; }
  click() { for (const fn of this.listeners.click || []) fn({ target: this, preventDefault() {}, stopPropagation() {} }); }
}
globalThis.Node = FakeNode;
const document = new FakeNode("document");
document.createElement = (tag) => new FakeNode(tag);
document.createTextNode = (t) => new FakeText(t);
document.createElementNS = (ns, tag) => new FakeNode(tag);
document.activeElement = null;
globalThis.document = document;
globalThis.window = { matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }), location: { hash: "#/" } };
// a wait of a minute or more (a send given up, mount/drawer.js) does not hold a finished run open
{ const real = globalThis.setTimeout; globalThis.setTimeout = (fn, ms, ...rest) => { const t = real(fn, ms, ...rest); if (ms >= 60000 && t && t.unref) t.unref(); return t; }; }
export async function settle() { for (let i = 0; i < 8; i++) await new Promise((r) => setTimeout(r, 0)); }
export function find(root, selector) { return root.querySelector(selector); }
export function all(root, selector) { return root.querySelectorAll(selector); }
export function text(node) { return node.textContent; }
""" + WAIT_FOR

# The shared frame's fake document (test_interface_scene.py), which the Lobby's runner writes.
SCENE_DOM = r"""
class FakeText { constructor(data) { this.data = String(data); this.parent = null; } get textContent() { return this.data; } }
class FakeNode {
  constructor(tag) {
    this.tagName = tag.toUpperCase(); this.attrs = {}; this.children = []; this.parent = null; this.listeners = {};
    this.dataset = {}; this.style = { setProperty: () => {} }; this.title = ""; this.disabled = false; this.value = "";
    const owner = this;
    this.classList = {
      add: (...n) => { const s = new Set(owner.cls()); n.forEach((x) => s.add(x)); owner.attrs.class = [...s].join(" "); },
      remove: (...n) => { const s = new Set(owner.cls()); n.forEach((x) => s.delete(x)); owner.attrs.class = [...s].join(" "); },
      toggle: (n, on) => { const s = new Set(owner.cls()); const want = on === undefined ? !s.has(n) : on; want ? s.add(n) : s.delete(n); owner.attrs.class = [...s].join(" "); return want; },
      contains: (n) => owner.cls().includes(n),
    };
  }
  cls() { return (this.attrs.class || "").split(/\s+/).filter(Boolean); }
  get hidden() { return "hidden" in this.attrs; }
  set hidden(v) { if (v) this.attrs.hidden = ""; else delete this.attrs.hidden; }
  get id() { return this.attrs.id || ""; }
  get isConnected() { return true; }
  setAttribute(n, v) { this.attrs[n] = String(v); }
  getAttribute(n) { return n in this.attrs ? this.attrs[n] : null; }
  removeAttribute(n) { delete this.attrs[n]; }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  removeEventListener() {}
  append(...items) { for (const it of items) { const n = it instanceof FakeNode || it instanceof FakeText ? it : new FakeText(it); if (n.parent) n.parent.children = n.parent.children.filter((c) => c !== n); n.parent = this; this.children.push(n); } }
  replaceChildren(...items) { this.children.forEach((c) => { c.parent = null; }); this.children = []; this.append(...items); }
  remove() { if (this.parent) this.parent.children = this.parent.children.filter((c) => c !== this); this.parent = null; }
  contains(n) { for (let x = n; x; x = x.parent) if (x === this) return true; return false; }
  focus() { globalThis.__focused = this; }
  set textContent(v) { this.replaceChildren(String(v)); }
  get textContent() { return this.children.map((c) => (c.attrs && c.attrs["aria-hidden"] === "true" ? "" : c.textContent)).join(""); }
  querySelectorAll() { return []; }
  closest() { return null; }
  showModal() {} close() {}
  dispatchEvent() { return true; }
  *walk() { yield this; for (const c of this.children) if (c instanceof FakeNode) yield* c.walk(); }
}
globalThis.Node = FakeNode;
const document = new FakeNode("document");
document.createElement = (tag) => new FakeNode(tag);
document.createTextNode = (t) => new FakeText(t);
document.createElementNS = (ns, tag) => new FakeNode(tag);
document.activeElement = null;
globalThis.document = document;
globalThis.window = { matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }), location: { hash: "#/" } };

export function accessibleName(node) {
  const label = node.attrs["aria-label"];
  if (label && label.trim()) return label.trim();
  return node.textContent.trim();
}
export { FakeNode };
"""

# What the fake document of the frame's tests lacks and the Lobby's modules use (test_interface_lobby.py, its FAKE_EXTRA).
LOBBY_EXTRA = r"""
FakeNode.prototype.insertBefore = function (node, ref) {
  if (node.parent) node.parent.children = node.parent.children.filter((c) => c !== node);
  node.parent = this;
  const at = ref ? this.children.indexOf(ref) : -1;
  if (at < 0) this.children.push(node); else this.children.splice(at, 0, node);
};
Object.defineProperty(FakeNode.prototype, "parentElement", { configurable: true, get() { return this.parent; } });
Object.defineProperty(FakeNode.prototype, "lastElementChild", { get() { return this.children[this.children.length - 1]; } });
Object.defineProperty(FakeNode.prototype, "options", { get() { return this.children; } });
Object.defineProperty(FakeNode.prototype, "tabIndex", { set(v) { this.attrs.tabindex = String(v); }, get() { return Number(this.attrs.tabindex || 0); } });
const setAttr = FakeNode.prototype.setAttribute;
FakeNode.prototype.setAttribute = function (n, v) { setAttr.call(this, n, v); if (n === "value") this.value = String(v); };
globalThis.Node = class { static [Symbol.hasInstance](x) { return x instanceof FakeNode || x instanceof FakeText; } };   // a text node is a Node
FakeNode.prototype.toggleAttribute = function (n, on) { if (on) this.attrs[n] = ""; else delete this.attrs[n]; };
export function click(node) { (node.listeners.click || []).forEach((fn) => fn({ preventDefault() {}, target: node })); }
export function press(node, init) { let stopped = false; (node.listeners.keydown || []).forEach((fn) => fn({ preventDefault() { stopped = true; }, ...init })); return stopped; }
export const textOf = (n) => n.textContent;
export const find = (root, pick) => [...root.walk()].filter(pick);
export const byClass = (root, name) => find(root, (n) => (n.attrs.class || "").split(/\s+/).includes(name));
"""

# The Floor's fake document, with what the Lobby's modules use added (insertBefore and the like); its own predicate `find` is `where`
# here (test_interface_adjustments.py, its FAKE_EXTRA).
ADJUSTMENTS_EXTRA = (LOBBY_EXTRA + """
Object.defineProperty(FakeNode.prototype, "dataset", { get() { return this._dataset || (this._dataset = {}); } });
""").replace("export const find =", "export const where =").replace("=> find(root, (n)", "=> where(root, (n)")


# --- the four Node runners ---------------------------------------------------------------------------------------------------

def run_floor_node(tmp_path: Path, body: str) -> dict:
    """Run `body` (an ES module that prints one JSON line) with Node and return what it printed."""
    script = tmp_path / "check.mjs"
    script.write_text(body.replace("@JS@", JS.as_uri()).replace("@FAKE@", (tmp_path / "fake-dom.mjs").as_uri()), encoding="utf-8")
    (tmp_path / "fake-dom.mjs").write_text(FAKE_DOM, encoding="utf-8")
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def run_lobby_node(tmp_path: Path, body: str) -> dict:
    """Run `body` (an ES module that prints one JSON line) with Node and return what it printed."""
    fake = tmp_path / "fake-dom.mjs"
    fake.write_text(SCENE_DOM + LOBBY_EXTRA + WAIT_FOR, encoding="utf-8")
    script = tmp_path / "check.mjs"
    script.write_text(body.replace("@JS@", JS.as_uri()).replace("@FAKE@", fake.as_uri()), encoding="utf-8")
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def run_adjustments_node(tmp_path: Path, body: str) -> dict:
    """Run `body` (an ES module that prints one JSON line) with Node and return what it printed."""
    fake = tmp_path / "fake-dom.mjs"
    fake.write_text(FAKE_DOM + ADJUSTMENTS_EXTRA, encoding="utf-8")
    script = tmp_path / "check.mjs"
    script.write_text(body.replace("@JS@", JS.as_uri()).replace("@FAKE@", fake.as_uri()), encoding="utf-8")
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=90)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def run_plates_node(tmp_path: Path, body: str, dom: str | None = None) -> dict:
    """Run `body` (an ES module that prints one JSON line) with Node and return what it printed."""
    script = tmp_path / "check.mjs"
    script.write_text(body.replace("@JS@", JS.as_uri()).replace("@FAKE@", (tmp_path / "fake-dom.mjs").as_uri()), encoding="utf-8")
    (tmp_path / "fake-dom.mjs").write_text(dom or FAKE_DOM, encoding="utf-8")
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=90)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])
