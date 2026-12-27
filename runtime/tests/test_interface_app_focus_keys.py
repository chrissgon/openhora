"""Every control that can hold the focus in a panel that is drawn again has a key, and no two have the same one (PAGE-STATES): the focus is given back by
that key and by nothing else.

The fixtures of the demo are drawn by the blocks themselves, over a fake document, in a copy of the interface whose `holdFocus` also hands each
part drawn again to the test: the demo frames of every screen are drawn, and every function of a gallery that draws its cells is called. A gallery the
walk calls nothing of fails the test.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_focus_keys.py
"""
from __future__ import annotations

import json
import shutil
import subprocess

from interface_kit import INTERFACE, NODE, needs_node
from test_interface_blocks import BLOCKS_DOM

SCRIPT = r"""
import "@FAKE@";
const problems = new Map();
const seen = new Set();
globalThis.__keys = (root, nodes) => {
  // the Reminders panel is another change's file (#1523): its controls are keyed with it
  if (String(root.getAttribute("aria-label")).startsWith("Reminders")) return;
  const where = String(root.getAttribute("class") || root.getAttribute("aria-label") || root.tagName).split(" ").filter((c) => c.startsWith("wb-"))[0] || root.tagName;
  seen.add(where);
  const found = new Map();
  for (const el of nodes) {
    const key = el.getAttribute("data-key");
    const name = `${el.tagName} ${el.getAttribute("class") || ""} "${el.getAttribute("aria-label") || el.textContent || ""}"`.slice(0, 150);
    if (key === null) problems.set(`no key: ${where}: ${name}`, 1);
    else if (found.has(key)) problems.set(`same key: ${where}: ${key} on ${name}`, 1);
    else found.set(key, el);
  }
};
const out = { problems: [], roots: [], failed: [], called: [] };
@BODY@
out.problems = [...problems.keys()];
out.roots = [...seen];
console.log(JSON.stringify(out));
process.exit(0);
"""


def walk(tmp_path, body: str) -> dict:
    copy = tmp_path / "interface"
    shutil.copytree(INTERFACE, copy)
    children = copy / "js" / "blocks" / "children.js"
    text = children.read_text(encoding="utf-8")
    signature = "export function holdFocus(root, instead) {"
    assert signature in text
    text = text.replace(signature, "export function holdFocus(root, instead) {\n  const give = held(root, instead);\n"
                        "  return () => { globalThis.__keys?.(root, focusables(root)); give(); };\n}\n\nfunction held(root, instead) {")
    children.write_text(text, encoding="utf-8")
    shutil.copy(copy / "demo" / "transport.js", copy / "js" / "transport.js")
    (tmp_path / "fake-dom.mjs").write_text(BLOCKS_DOM, encoding="utf-8")
    script = tmp_path / "walk.mjs"
    script.write_text(SCRIPT.replace("@BODY@", body).replace("@JS@", (copy / "js").as_uri()).replace("@DEMO@", (copy / "demo").as_uri())
                      .replace("@FAKE@", (tmp_path / "fake-dom.mjs").as_uri()), encoding="utf-8")
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr[-3000:]
    return json.loads(done.stdout.strip().splitlines()[-1])


@needs_node
def test_every_control_of_a_demo_screen_or_gallery_has_a_key_of_its_own(tmp_path):
    demos = sorted(p.stem for p in (INTERFACE / "demo").glob("*.js") if p.stem.startswith(("screen-", "gallery-")) and not p.stem.endswith("data"))
    seen = walk(tmp_path, r"""
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
for (const name of """ + json.dumps(demos) + r""") {
  let module = null;
  try { module = await import(`@DEMO@/${name}.js`); } catch (e) { out.failed.push(`${name}: ${String(e).slice(0, 200)}`); continue; }
  // what draws: a screen's `frames`, a gallery's block (`draw`) and its functions `ubNN` and `drawDecisionCard`
  const draws = [module, ...Object.values(module)].map((v) => (typeof v?.frames === "function" ? () => v.frames({ backdrop })
    : typeof v?.draw === "function" ? () => v.draw(document.createElement("div")) : null)).filter(Boolean);
  for (const [word, fn] of Object.entries(module)) {
    if (/^ub\d+$/.test(word)) draws.push(() => fn(document.createElement("div")));
    if (word === "drawDecisionCard") draws.push(() => fn(document.createElement("div"), (id, caption, node) => node));
  }
  for (const draw of draws) {
    try { draw(); out.called.push(name); }
    catch (e) { out.failed.push(`${name}: ${String(e).slice(0, 200)}`); }
  }
}
""")
    assert len(seen["roots"]) > 8, seen
    missed = [name for name in demos if name.startswith("gallery-") and name not in seen["called"]]
    assert not missed, f"galleries the walk calls nothing of: {missed}; not drawn: {seen['failed']}"
    assert not seen["problems"], f'{chr(10).join(seen["problems"])}\nnot drawn: {seen["failed"]}'
