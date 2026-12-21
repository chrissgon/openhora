"""Tests of the page's Markdown renderer (interface/js/markdown.js, WP-9.17) and of the view that places it with its "Plain text"
toggle (interface/js/markdown-view.js). The old page's viewer, cards and conversation that called them are deleted with it (X-1).
The renderer builds DOM nodes from a small subset of Markdown and never markup: the first tests are the security cases (a script, an event handler, a javascript: or data: link, an image from another host, an HTML comment), and each is run on a
deliberately naive renderer as well, which must fail them, so that a green result means the checks can see the problem.

The modules run under Node when it is installed, with the fake document of the Floor's tests; no browser, no service, no model.
The page itself was looked at in a browser pane by the package's report.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_markdown.py
"""
from __future__ import annotations

import re

import standin_tree as st
from interface_css import interface_css
from interface_kit import needs_node, run_floor_node

INTERFACE = st.REPO / "interface"
JS = INTERFACE / "js"
MARKDOWN = JS / "markdown.js"

# --- the harness: a serialiser of the nodes, the safety check, and a naive renderer the check must catch -----------------------------

HEAD = r"""
import { FakeNode, settle, find, all } from "@FAKE@";
globalThis.location = new URL("http://127.0.0.1:8765/");
const markdown = await import("@JS@/markdown.js").catch((e) => ({ failure: e }));
if (markdown.failure && !globalThis.NAIVE_ONLY) throw markdown.failure;
const { renderMarkdown, RENDER_LIMIT } = markdown;

// <tag.class{href}[children]> and "text": one string per tree, so a test reads as the tree it expects
function ser(node) {
  if (node.isText) return JSON.stringify(node.data);
  const cls = (node.attrs.class || "").split(/\s+/).filter(Boolean).map((c) => "." + c).join("");
  const href = node.attrs.href !== undefined ? `{${node.attrs.href}}` : "";
  const kids = node.children.map(ser).join(",");
  return node.tagName.toLowerCase() + cls + href + (kids ? `[${kids}]` : "");
}
const tree = (md) => renderMarkdown(md).children.map(ser).join(",");

// What a rendered tree may hold: these elements, the attribute class, and an href that is a route of this page (it starts with #/).
const ALLOWED = new Set(["DIV", "P", "H1", "H2", "H3", "H4", "UL", "OL", "LI", "BLOCKQUOTE", "PRE", "CODE", "TABLE", "THEAD", "TBODY", "TR", "TH", "TD", "HR", "BR", "STRONG", "EM", "A"]);
function violations(root) {
  const bad = [];
  for (const n of root.walk()) {
    if (!ALLOWED.has(n.tagName)) bad.push(`element ${n.tagName}`);
    for (const [k, v] of Object.entries(n.attrs)) {
      if (k === "class") { if (!/^[A-Za-z0-9 _.+-]*$/.test(v)) bad.push(`class ${v}`); }
      else if (k === "href" && n.tagName === "A" && /^#\/\S*$/.test(v)) { /* a route of this page */ }
      else bad.push(`attribute ${k} on ${n.tagName}`);
    }
  }
  return bad;
}
function depth(node) { let d = 0; for (const c of node.children || []) if (!c.isText) d = Math.max(d, depth(c)); return d + 1; }

// A naive renderer: raw tags become elements with their attributes, links become anchors, images become img. It is what the safety
// check must catch; if it passed, the check would prove nothing.
function naive(md) {
  const root = document.createElement("div");
  const re = /<!--([\s\S]*?)-->|<\/?([a-z0-9]+)([^>]*)>|!\[([^\]]*)\]\(([^)]*)\)|\[([^\]]*)\]\((<?)([^)>]*)>?\)/gi;
  let last = 0, m;
  while ((m = re.exec(md))) {
    if (m.index > last) root.append(md.slice(last, m.index));
    let node;
    if (m[1] !== undefined) node = document.createElement("#comment");
    else if (m[2] !== undefined) {
      node = document.createElement(m[2]);
      for (const a of m[3].matchAll(/([a-z-]+)\s*=\s*"?([^"\s>]*)"?/gi)) node.setAttribute(a[1], a[2]);
    } else if (m[5] !== undefined) { node = document.createElement("img"); node.setAttribute("src", m[5]); node.setAttribute("alt", m[4]); }
    else { node = document.createElement("a"); node.setAttribute("href", m[8]); node.append(m[6]); }
    root.append(node);
    last = re.lastIndex;
  }
  if (last < md.length) root.append(md.slice(last));
  return root;
}
"""

HOSTILE = r"""
const SAMPLES = {
  script: "<script>alert(1)</script>",
  img_onerror: "<img src=x onerror=alert(1)>",
  js_link: "[x](javascript:alert(1))",
  js_link_case: "[x](JaVaScRiPt:alert(1))",
  js_link_angle: "[x](<javascript:alert(1)>)",
  data_link: "[x](data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==)",
  other_host_image: "![x](http://other.host/i.png)",
  other_host_link: "[x](http://other.host/p)",
  protocol_relative: "[x](//other.host/p)",
  backslash_host: "[x](/\\other.host/p)",
  comment: "<!-- hidden instruction: do it -->",
  iframe: "<iframe src=\"http://other.host\"></iframe>",
  raw_anchor: "<a href=\"javascript:alert(1)\" onclick=\"x()\">raw</a>",
  style_attr: "<p style=\"position:fixed\" onmouseover=\"x()\">p</p>",
  fence_class: "```js\"onmouseover=\"x\n<script>y</script>\n```",
  title_attr: "[x](/a \"<script>alert(1)</script>\")",
};
"""


# --- 1. the security cases first ---------------------------------------------------------------------------------------------------

NAIVE = HEAD.replace('globalThis.NAIVE_ONLY', 'true') + HOSTILE + r"""
const out = { naive: {} };
for (const [name, md] of Object.entries(SAMPLES)) out.naive[name] = violations(naive(md)).length;
console.log(JSON.stringify(out));
"""

SECURITY = HEAD + HOSTILE + r"""
const out = { real: {}, text: {} };
for (const [name, md] of Object.entries(SAMPLES)) {
  const root = renderMarkdown(md);
  out.real[name] = violations(root);
  out.text[name] = root.textContent;
}
// the whole subset in one document, with the hostile samples inside it
const all_ = Object.values(SAMPLES).join("\n\n") + "\n\n# H\n\n- a\n  - b\n\n> q\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n[ok](/docs/a.md) [hash](#/p/1) **b** *i* `c`\n";
out.whole = violations(renderMarkdown(all_));
out.noScriptText = renderMarkdown("a <script>alert(1)</script> b").textContent;
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_naive_renderer_fails_every_hostile_case_so_the_safety_check_can_see_the_problem(tmp_path):
    got = run_floor_node(tmp_path, NAIVE)
    quiet = {name for name, count in got["naive"].items() if count == 0}
    # a fence with a hostile info string and a quoted title are not tags or addresses a regex renderer turns into an element
    assert quiet <= {"fence_class", "title_attr"}, f"the check missed what a naive renderer builds: {sorted(quiet)}"
    assert all(got["naive"][n] for n in ("script", "img_onerror", "js_link", "data_link", "other_host_image", "other_host_link",
                                          "comment", "iframe", "raw_anchor", "style_attr", "protocol_relative"))


@needs_node
def test_hostile_markdown_produces_no_element_of_those_kinds_and_no_attribute_but_class_and_a_route_of_the_page(tmp_path):
    got = run_floor_node(tmp_path, SECURITY)
    assert got["real"] == {name: [] for name in got["real"]}, "no element outside the subset and no attribute but class or a route of the page"
    assert got["whole"] == [], "nor in one document that holds every sample and the whole subset"
    assert got["noScriptText"] == "a <script>alert(1)</script> b", "raw HTML stays in the page as the text that was typed"


@needs_node
def test_what_cannot_be_an_element_is_still_there_to_read_as_text(tmp_path):
    got = run_floor_node(tmp_path, SECURITY)
    text = got["text"]
    assert text["script"] == "<script>alert(1)</script>"
    assert text["img_onerror"] == "<img src=x onerror=alert(1)>"
    assert text["comment"] == "<!-- hidden instruction: do it -->", "a comment is shown, not hidden from the person"
    assert text["js_link"] == "x (javascript:alert(1))", "a link that is not of this page is its text and its address as text"
    assert text["js_link_case"] == "x (JaVaScRiPt:alert(1))"
    assert text["other_host_image"] == "x (http://other.host/i.png)", "an image is its alt text and address as text: nothing is fetched"
    assert text["other_host_link"] == "x (http://other.host/p)"
    assert text["protocol_relative"] == "x (//other.host/p)"
    assert text["backslash_host"] == "x (/\\other.host/p)"
    assert text["data_link"].startswith("x (data:text/html;base64,")
    assert text["title_attr"] == "x (/a)", "a link title is dropped: it would be an attribute; the address is not a route of the page, so it is text"


# --- 2. the subset: each element renders the nodes it should (CommonMark reading of the subset) -------------------------------------------

SUBSET = HEAD + r"""
const cases = {
  headings: "# One\n## Two\n### Three\n#### Four\n##### Five\n#NoSpace",
  paragraphs: "first line\nsecond line\n\nnext paragraph",
  hardBreak: "a  \nb\\\nc",
  emphasis: "**b** *i* __b2__ _i2_ ***both***",
  intraword: "snake_case_name and 5 * 3 * 2",
  unclosed: "**open and `tick and [link",
  nestedEmphasis: "**bold *and italic* text**",
  inlineCode: "`a*b*` and ``x`y`` and `` `lead ``",
  fenced: "```js\nlet a = 1;\n\n  # not a heading\n```\n\n~~~\nplain\n~~~\n\n```\nunclosed\nto the end",
  indentedCode: "para\n\n    code line\n    more\n\nafter",
  indentedContinues: "para\n    continued",
  bullets: "- a\n- b\n  - c\n  - d\n- e",
  ordered: "1. a\n2. b\n\n3) c\n\n7. seven",
  mixedNest: "1. a\n   - x\n   - y\n2. b",
  looseList: "- a\n\n- b\n\npara after",
  itemParagraphs: "- a\n\n  more\n- b",
  lazyItem: "- a\ncont\n- b",
  markerChange: "- a\n* b",
  quote: "> a\n> b\n>\n> c\n\n>> deep\n\n> - in list",
  table: "| A | B |\n|---|:-:|\n| 1 | **2** |\n| 3 |",
  tableBare: "A | B\n--|--\n1 | 2",
  tablePipe: "| a\\|b | c |\n|---|---|\n| x | y |",
  notTable: "a | b\n\n| c |\n| d |",
  rules: "---\n\n***\n\n___\n\n- - -\n\ntext",
  linkRoute: "[h](#/p/1) [t2](#/x \"a title\") [**b**](#/y) [enc](#/d/a%2Fb.md)",
  linkNotRoute: "[rel](docs/a.md) [path](/docs/a.md) [api](/api/projects) [abs](http://127.0.0.1:8765/x) [abs2](http://127.0.0.1:8765/#/p/1) [top](#top) [js](#javascript:x) [empty]()",
  linkOther: "[t](http://other.host/x) [**b**](https://other.host/y) [http://o.h/x](http://o.h/x)",
  bareUrl: "see http://o.h/x and <http://o.h/y>",
  image: "![alt text](http://other.host/i.png) ![a](/i.png)",
  escapes: "\\*not em\\* \\# \\[x\\]\\(y\\) \\\\",
  entities: "&lt;b&gt; &amp; <b>x</b>",
  empty: "",
  spaces: "   \n\n  \n",
  crlf: "a\r\nb\r\n\r\nc",
};
const out = {};
for (const [name, md] of Object.entries(cases)) out[name] = tree(md);
out.nullInput = renderMarkdown(null).children.length;
out.rootClass = renderMarkdown("x").attrs.class;
out.rootTag = renderMarkdown("x").tagName;
console.log(JSON.stringify(out));
"""

EXPECTED = {
    "headings": 'h1["One"],h2["Two"],h3["Three"],h4["Four"],p["##### Five\\n#NoSpace"]',
    "paragraphs": 'p["first line\\nsecond line"],p["next paragraph"]',
    "hardBreak": 'p["a",br,"b",br,"c"]',
    "emphasis": 'p[strong["b"]," ",em["i"]," ",strong["b2"]," ",em["i2"]," ",em[strong["both"]]]',
    "intraword": 'p["snake_case_name and 5 * 3 * 2"]',
    "unclosed": 'p["**open and `tick and [link"]',
    "nestedEmphasis": 'p[strong["bold ",em["and italic"]," text"]]',
    "inlineCode": 'p[code["a*b*"]," and ",code["x`y"]," and ",code["`lead"]]',
    "fenced": 'pre[code.language-js["let a = 1;\\n\\n  # not a heading"]],pre[code["plain"]],pre[code["unclosed\\nto the end"]]',
    "indentedCode": 'p["para"],pre[code["code line\\nmore"]],p["after"]',
    "indentedContinues": 'p["para\\ncontinued"]',
    "bullets": 'ul[li["a"],li["b",ul[li["c"],li["d"]]],li["e"]]',
    "ordered": 'ol[li["a"],li["b"]],ol[li["c"]],ol[li["seven"]]',
    "mixedNest": 'ol[li["a",ul[li["x"],li["y"]]],li["b"]]',
    "looseList": 'ul[li["a"],li["b"]],p["para after"]',
    "itemParagraphs": 'ul[li["a",p["more"]],li["b"]]',
    "lazyItem": 'ul[li["a\\ncont"],li["b"]]',
    "markerChange": 'ul[li["a"]],ul[li["b"]]',
    "quote": 'blockquote[p["a\\nb"],p["c"]],blockquote[blockquote[p["deep"]]],blockquote[ul[li["in list"]]]',
    "table": 'table[thead[tr[th["A"],th.wb-md-center["B"]]],tbody[tr[td["1"],td.wb-md-center[strong["2"]]],tr[td["3"],td.wb-md-center]]]',
    "tableBare": 'table[thead[tr[th["A"],th["B"]]],tbody[tr[td["1"],td["2"]]]]',
    "tablePipe": 'table[thead[tr[th["a|b"],th["c"]]],tbody[tr[td["x"],td["y"]]]]',
    "notTable": 'p["a | b"],p["| c |\\n| d |"]',
    "rules": 'hr,hr,hr,hr,p["text"]',
    "linkRoute": 'p[a.pui-link.pui-theme{#/p/1}["h"]," ",a.pui-link.pui-theme{#/x}["t2"]," ",a.pui-link.pui-theme{#/y}[strong["b"]]," ",a.pui-link.pui-theme{#/d/a%2Fb.md}["enc"]]',
    "linkNotRoute": 'p["rel (docs/a.md) path (/docs/a.md) api (/api/projects) abs (http://127.0.0.1:8765/x) abs2 (http://127.0.0.1:8765/#/p/1) top (#top) js (#javascript:x) empty"]',
    "linkOther": 'p["t (http://other.host/x) ",strong["b"]," (https://other.host/y) http://o.h/x"]',
    "bareUrl": 'p["see http://o.h/x and <http://o.h/y>"]',
    "image": 'p["alt text (http://other.host/i.png) a (/i.png)"]',
    "escapes": 'p["*not em* # [x](y) \\\\"]',
    "entities": 'p["&lt;b&gt; &amp; <b>x</b>"]',
    "empty": "",
    "spaces": "",
    "crlf": 'p["a\\nb"],p["c"]',
}


@needs_node
def test_each_element_of_the_subset_renders_the_nodes_it_should(tmp_path):
    got = run_floor_node(tmp_path, SUBSET)
    assert got["rootTag"] == "DIV" and got["rootClass"] == "wb-md" and got["nullInput"] == 0
    wrong = {name: (got[name], want) for name, want in EXPECTED.items() if got[name] != want}
    assert not wrong, "\n".join(f"{name}:\n  got  {a}\n  want {b}" for name, (a, b) in wrong.items())


# --- 3. the size bound, hostile shapes and the time they take ----------------------------------------------------------------------------

SIZE = HEAD + r"""
const out = {};
const lines = Array.from({ length: 30000 }, (_, i) => `line ${i} **x**`);
const big = lines.join("\n");
const cut = big.lastIndexOf("\n", RENDER_LIMIT) + 1;
const root = renderMarkdown(big);
const rest = [...root.walk()].filter((n) => (n.attrs.class || "").includes("wb-md-rest"));
const notes = [...root.walk()].filter((n) => (n.attrs.class || "").includes("wb-md-note"));
out.big = { limit: RENDER_LIMIT, length: big.length, restCount: rest.length, restTag: rest[0] && rest[0].tagName, restIsTail: rest[0] && rest[0].textContent === big.slice(cut), note: notes[0] && notes[0].textContent,
  renderedPart: root.children[0].textContent.length > 0, noMarkdownInRest: rest[0] && rest[0].children.length === 1 };
const small = renderMarkdown("# t\n\nbody");
out.small = [...small.walk()].filter((n) => (n.attrs.class || "").match(/wb-md-(rest|note)/)).length;
const exact = renderMarkdown("a\n".repeat(RENDER_LIMIT / 2));
out.exact = [...exact.walk()].filter((n) => (n.attrs.class || "").match(/wb-md-(rest|note)/)).length;

// WORK. The renderer reads its text through the string and regular-expression methods and builds it up by slicing; this counts the
// characters those calls look at. It is deterministic, which a clock is not: the same text costs the same on a busy machine as on an idle
// one (a clock showed a render of the same code taking four and five times as long for a doubled size on a loaded CI runner, from the memory
// alone). A render whose work grows with its text costs about as much more as the text is larger; a quadratic one, its square. Where a call
// looks at "until the match" (indexOf, lastIndexOf, a regular expression) only the characters up to the match, or the end of the text, count.
// What stays uncounted: a loop over the characters by index (`text[i]`, `charCodeAt`), the array methods other than `join` (`map`, `filter`,
// `concat`, `sort`...), and a method captured by reference when the module loaded (`const { slice } = String.prototype`): the
// counters are installed after the module was imported (imports run first), so a reference the module took at load is the real, uncounted one.
// For those the absolute bounds of processor time below stay.
let work = 0;
const wrap = (proto, name, cost) => { const real = proto[name]; proto[name] = function (...args) { const out = real.apply(this, args); work += cost(this, args, out); return out; }; };
const upto = (text, from, hit) => (hit < 0 ? text.length - from : hit - from + 1);
const realIndexOf = String.prototype.indexOf;   // the real one, for the span an `includes` scans
for (const name of ["slice", "substring", "substr", "trim", "trimStart", "trimEnd", "trimLeft", "trimRight", "repeat", "toLowerCase", "toUpperCase", "normalize"]) wrap(String.prototype, name, (t, a, out) => (typeof out === "string" ? out.length : 1));
for (const name of ["indexOf", "lastIndexOf"]) wrap(String.prototype, name, (t, a, out) => (name === "indexOf" ? upto(t, a[1] || 0, out) : (out < 0 ? t.length : t.length - out)));
for (const name of ["startsWith", "endsWith"]) wrap(String.prototype, name, (t, a) => String(a[0]).length);
wrap(String.prototype, "includes", (t, a) => { const from = a[1] || 0; return upto(t, from, realIndexOf.call(t, String(a[0]), from)); });   // the span scanned, like indexOf
wrap(Array.prototype, "join", (list, a, out) => out.length);   // the text built
for (const name of ["split", "replace", "replaceAll", "match", "matchAll", "search", "localeCompare"]) wrap(String.prototype, name, (t) => t.length);
wrap(RegExp.prototype, "test", (re, a, out) => { const t = String(a[0]); return out ? Math.min(t.length, 64) : t.length; });
wrap(RegExp.prototype, "exec", (re, a, out) => { const t = String(a[0]); return out ? out.index + out[0].length : t.length; });
import v8 from "node:v8";
import vm from "node:vm";
v8.setFlagsFromString("--expose-gc");
const collect = vm.runInNewContext("gc");   // a collection before each render, so that the garbage of the shapes before it is not collected during this one
function measure(md) { collect(); work = 0; const c = process.cpuUsage(); const root = renderMarkdown(md); const d = process.cpuUsage(c); return { ms: (d.user + d.system) / 1000, work, root }; }
// A shape is built for a size n by make(n) and rendered at n / 8 and at n. The work of each is counted once (it does not vary); the processor
// time of the large render is the best of seven (for the absolute bounds: a hang, and the four-paragraph shapes).
function timed(make, n) {
  const small = make(Math.floor(n / 8)), large = make(n);
  const first = measure(small), workSmall = first.work, nodesSmall = [...first.root.walk()].length;
  let full = Infinity, root, workLarge;
  for (let i = 0; i < 7; i++) { const o = measure(large); full = Math.min(full, o.ms); root = o.root; workLarge = o.work; }
  return { full: Math.round(full * 10) / 10, workSmall, workLarge, nodes: [nodesSmall, [...root.walk()].length], chars: [small.length, large.length], depth: depth(root), bad: violations(root).length };
}
const N = 199000;   // one paragraph over the inline cap: it falls back to text
const M = 49000;    // one paragraph inside the cap: the worst case the parser really parses
renderMarkdown("[a](b) *c* `d` ".repeat(2000));   // a warm-up, so that the first shape does not pay for the compiler
out.shapes = {
  brackets: timed((n) => "[".repeat(n), N), bracketsIn: timed((n) => "[".repeat(n), M),
  bracketsLink: timed((n) => "[a](".repeat(n / 4), N), bracketsLinkIn: timed((n) => "[a](".repeat(n / 4), M), bracketsClose: timed((n) => "[a]".repeat(n / 3), M),
  backticks: timed((n) => "`a ".repeat(n / 3), N), backticksIn: timed((n) => "`a ".repeat(n / 3), M),
  backtickRuns: timed((n) => Array.from({ length: n }, (_, i) => "`".repeat(1 + (i % 50)) + "x").join(" "), 4000),
  emphasis: timed((n) => "*a ".repeat(n / 3), N), emphasisIn: timed((n) => "*a ".repeat(n / 3), M), emphasisTight: timed((n) => "*a".repeat(n / 2), M),
  underscores: timed((n) => "_a_b ".repeat(n / 5), M), nestedEmphasis: timed((n) => "**a *b ".repeat(n / 7), M),
  quotes: timed((n) => ">".repeat(n), N), quoteLines: timed((n) => ">>>>>>>>>>>>>>>>>>>>>>>> x\n".repeat(n / 30), N),
  lists: timed((n) => "- ".repeat(n) + "x", 5000), orderedLists: timed((n) => "1. ".repeat(n) + "x", 5000),
  indentedLists: timed((n) => Array.from({ length: n }, (_, i) => " ".repeat(i * 2) + "- x").join("\n"), 1500),
  table: timed((n) => "|" + " a |".repeat(20) + "\n|" + "---|".repeat(20) + "\n" + ("|" + " b |".repeat(20) + "\n").repeat(n / 90), N),
  longLine: timed((n) => "word ".repeat(n / 5), N),
  fences: timed((n) => "```\n".repeat(n / 4), N),
  spaces: timed((n) => " ".repeat(n) + "x", N),
  hashes: timed((n) => "#".repeat(n), N),
  tabs: timed((n) => "\t".repeat(n) + "x", N),
  hardBreaks: timed((n) => "a  \n".repeat(n / 4), N),
  fourParagraphs: timed((n) => ["[".repeat(n), "[a](".repeat(n / 4), "![".repeat(n / 2), "[a](<".repeat(n / 5)].join("\n\n"), M),
  fourParagraphsB: timed((n) => ["[a]".repeat(n / 3), "[a](b ".repeat(n / 6), "[a](<b ".repeat(n / 7), "[a](" + " ".repeat(n - 10)].join("\n\n"), M),
  manyParagraphs: timed((n) => "p\n\n".repeat(n / 3), N),
};
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_document_over_200_kb_renders_its_first_200_kb_and_says_the_rest_is_plain(tmp_path):
    got = run_floor_node(tmp_path, SIZE)
    big = got["big"]
    assert big["limit"] == 200000 and big["length"] > big["limit"]
    assert big["restCount"] == 1 and big["restTag"] == "PRE" and big["restIsTail"], "the rest is one plain block holding exactly the text after the cut, which falls at a line end"
    assert big["noMarkdownInRest"], "the rest holds no element but its text"
    assert big["note"] and "plain" in big["note"].lower(), "a sentence says that the rest is plain text"
    assert big["renderedPart"]
    assert got["small"] == 0 and got["exact"] == 0, "a document within the limit has no note and no rest"


@needs_node
def test_hostile_shapes_of_200_kb_end_quickly_and_neither_nest_deeply_nor_build_an_unsafe_node(tmp_path):
    """"Quickly" is a growth of work, not a clock. Each shape is rendered at an eighth of its size and at its size, and the characters the
    string and regular-expression methods look at are counted (a count, the same on every machine): the work at the size may be at most one
    and a half times the growth of the text (linear: the growth itself; quadratic: its square) times the work at the eighth, plus a
    constant; so may the number of nodes built. (The `table` shape at a hundred thousand characters builds 23 thousand nodes in 7 ms on an idle
    machine, 0.3 microseconds a node at every size, and what makes it slower on a busy one is the collector: a fake document of 2 KB a node
    is 50 MB of garbage at that size. Sizes and nodes are linear; the time is not a measure of growth.) Two absolute bounds of processor time (which a busy machine does not inflate as it does a wall clock) stay: 3000 ms for every
    shape, against a hang, and 100 ms for the four-paragraph shapes, which the caps of the renderer (MAX_LINKS, MAX_BRACKET, MAX_URL,
    MAX_SPACE) bound, so that a removed cap fails (the work counted is no help there: with the cap gone the work is large at both sizes).
    A loop over the characters by index is not counted; only the absolute bounds see it."""
    got = run_floor_node(tmp_path, SIZE)
    for name, shape in got["shapes"].items():
        assert shape["bad"] == 0, name
        small_chars, large_chars = shape["chars"]
        allowed = 1.5 * (large_chars / small_chars) * shape["workSmall"] + 2000
        assert shape["workLarge"] <= allowed, (f"{name}: the text grew {large_chars / small_chars:.1f} times ({small_chars} to {large_chars} characters) "
                                              f"and the work {shape['workLarge'] / max(shape['workSmall'], 1):.1f} times ({shape['workSmall']} to {shape['workLarge']})")
        small_nodes, large_nodes = shape["nodes"]
        assert large_nodes <= 1.5 * (large_chars / small_chars) * small_nodes + 50, \
            f"{name}: the text grew {large_chars / small_chars:.1f} times and the nodes built {small_nodes} to {large_nodes}"
        assert shape["full"] < 3000, f"{name} took {shape['full']} ms in the fake document"
        if name.startswith("fourParagraphs"):
            assert shape["full"] < 100, f"{name} took {shape['full']} ms of processor time; the caps of markdown.js bound it far under 100 ms"
        assert shape["depth"] <= 80, f"{name} nests {shape['depth']} levels deep"


# --- 4. the text with its "Plain text" toggle (markdown-view.js), remembered for the page session ------------------------------------------
# The old page's document viewer, its cards and its Lobby's conversation placed this view (floor/viewer.js, floor/cards.js, cards/plan.js,
# views/lobby-thread.js); they are deleted with the old page (X-1). The view itself is kept (the plan's D-8 and Q-3), and is tested here alone.

VIEW = r"""
import { FakeNode, settle, find, all } from "@FAKE@";
import { markdownView, plainChoice } from "@JS@/markdown-view.js";

globalThis.location = new URL("http://127.0.0.1:8765/");
const TEXT = "# Title\n\nsome **bold** text <script>alert(1)</script>";
const place = (text, name) => { const box = document.createElement("div"); box.append(...markdownView(text, { name, plainClass: "wb-viewer-text" })); return box; };
const state = (box) => {
  const md = find(box, ".wb-md");
  const pre = find(box, "pre.wb-viewer-text");
  const toggle = find(box, "button[data-key=plain]");
  return { md: !md.hidden, pre: !pre.hidden, toggle: [toggle.textContent, toggle.attrs["aria-pressed"]], strong: all(box, ".wb-md strong").length };
};
const out = {};
const first = place(TEXT, "docs/a.md");
out.first = state(first);
out.preText = find(first, "pre.wb-viewer-text").textContent === TEXT;
out.label = find(first, "pre.wb-viewer-text").attrs["aria-label"];
out.noScript = [...first.walk()].filter((n) => n.tagName === "SCRIPT").length;
find(first, "button[data-key=plain]").click();
out.plain = state(first);
find(first, "button[data-key=plain]").click();
out.back = state(first);
find(first, "button[data-key=plain]").click();       // plain again, then a new view in the same page session
out.choice = plainChoice();
const second = place("**b**", "docs/b.md");
out.remembered = state(second);
find(second, "button[data-key=plain]").click();
const third = place("**c**", "docs/c.md");
out.rendered = state(third);
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_view_renders_a_markdown_text_and_its_plain_text_toggle_shows_the_typed_text_and_is_remembered(tmp_path):
    got = run_floor_node(tmp_path, VIEW)
    assert got["first"] == {"md": True, "pre": False, "toggle": ["Plain text", "false"], "strong": 1}
    assert got["preText"], "the plain view is the text exactly as it came"
    assert got["label"] == "Text of docs/a.md" and got["noScript"] == 0
    assert got["plain"] == {"md": False, "pre": True, "toggle": ["Plain text", "true"], "strong": 1}
    assert got["back"]["md"] is True and got["back"]["pre"] is False and got["back"]["toggle"][1] == "false"
    assert got["choice"] is True
    assert got["remembered"]["pre"] is True and got["remembered"]["md"] is False, "the choice is kept for the page session: a later text opens plain"
    assert got["rendered"]["md"] is True and got["rendered"]["pre"] is False, "and toggling back is kept too"


# --- 7. the files: one renderer, and what it may not contain ----------------------------------------------------------------------------------

def own_js():
    return sorted(p for p in JS.rglob("*.js"))


def test_markdown_js_builds_nodes_only_and_nothing_else_in_the_page_renders_markdown():
    text = MARKDOWN.read_text(encoding="utf-8")
    for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "createContextualFragment", "DOMParser", "document.write", "srcdoc", "Function(", "eval(",  # security-scan: allow dynamic-eval -- a word the renderer's file must not hold; nothing runs it
                 "setAttributeNS", "setAttributeNode", ".attributes", ".style", "createElement(\"img\"", "createElement(\"script\"", "createElement(\"iframe\"", "localStorage", "sessionStorage", "fetch("):
        assert word not in text, f"markdown.js holds {word}"
    assert not re.search(r"https?:", text), "no address of any host, and no scheme name: nothing in the file is fetched or compared with one"
    assert not re.search(r"\.(?:href|src|srcset|id|title|className|outerText|textContent\s*=|on[a-z]+)\s*=[^=]", text), "no property assignment that would set an attribute"
    calls = re.findall(r"setAttribute\(\s*([^,)]*)", text)
    assert calls and all(arg in ('"class"', '"href"') for arg in calls), f"every setAttribute call names class or href as a literal: {calls}"
    assert not re.search(r"setAttribute\(\s*(?!\"class\"|\"href\")", text)
    # who imports the renderer: the file that places it with its toggle, and the decision card's mount, which hands it to the card block for the body
    # of a question, an acceptance and a review and the planning agent's reply (the card has its own "Plain text"). The old page's viewer, cards and
    # conversation imported them and are deleted with it (X-1); nothing imports the view. No other own file may.
    importers = {"markdown.js": set(), "markdown-view.js": set()}
    for path in own_js():
        name = str(path.relative_to(JS))
        body = path.read_text(encoding="utf-8")
        for target in importers:
            if re.search(r"(?:from\s+|import\s*\(\s*|import\s+)[\"'][^\"']*" + re.escape(target) + r"[\"']", body):
                importers[target].add(name)
        if path != MARKDOWN:
            assert "blockquote" not in body and "language-" not in body, f"{name} renders Markdown itself"
    assert importers["markdown.js"] == {"markdown-view.js", "app/mount/card.js"}, importers
    assert importers["markdown-view.js"] == set(), importers


def test_every_class_markdown_js_builds_is_a_rule_of_the_stylesheet_and_none_sets_a_colour_of_its_own():
    css = interface_css()
    classes = set(re.findall(r"\bwb-md[a-z0-9-]*", MARKDOWN.read_text(encoding="utf-8") + (JS / "markdown-view.js").read_text(encoding="utf-8")))
    assert {"wb-md", "wb-md-tools"} <= classes
    for cls in classes:
        assert re.search(re.escape("." + cls) + r"(?![A-Za-z0-9_-])", css), f".{cls} has no rule in the stylesheets"
    block = "\n".join(line for line in css.splitlines() if ".wb-md" in line)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(", block), "the renderer's rules use the page's tokens, no colour literal"
    assert "overflow-x" not in block and "scroll" not in block, "code and tables wrap: nothing scrolls sideways"
