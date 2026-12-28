#!/usr/bin/env node
// Check HTML pages in a headless browser: what a picture hides and a script can measure.
//
// Usage: node check_page.mjs --html <file.html>... --widths <w,w> --modes <light,dark> --colours <brief.md>
//                            [--blocks <folder>] --report <file.json> [--browser <path or name>]
//
// Each page is loaded at each width and in each colour scheme (prefers-color-scheme). It writes nothing in the
// pages. It renders the local files given and whatever they link, so give it only pages written in the project.
//
// Checks (a problem):
//   sideways  the page is wider than the width asked for
//   outside   a visible element passes the page's edge and is not inside a box that scrolls
//   cut       a text is wider than its box, which hides it with no ellipsis
//   colour    an opaque text, background or border colour that the brief (--colours) does not list: six-digit
//             values anywhere in it, three-digit ones only in its "Visual language" section
//   contrast  text under 4.5:1 (3:1 from 24 px, or 19 px bold) on the backgrounds behind it, translucent ones
//             blended down to the first opaque one; over an image or a gradient it is a warning, not a problem.
//             Disabled controls are not measured.
//   changed   (with --blocks) an element with data-block and data-state whose markup is not the one in the
//             block's file (spaces and comments ignored; src, href, srcset and poster compared by where they
//             point), an element with data-block and no data-state, a block the page uses that has no file, or
//             a page with no such element at all. A block file that no page given uses is a warning.
// Warnings too: a page with no visible element, and a stylesheet or an image that did not load.
// Not checked: opacity (a faded text is measured as if it were solid), pseudo-elements, the fills and strokes of an SVG, the text typed in a form control, what an
// element that is not an ancestor paints behind a text, and styles that change a block without changing its markup.
//
// Engine: a Chromium-family browser on the machine (--browser, then CHROME_BIN, then PATH, then the macOS
// application folders), driven through --remote-debugging-pipe. No package; nothing is installed.
//
// Prints JSON {ok, summary, counts, errors, warnings, failed_blocks} on stdout, one line per file, check and what:
// "<file> <width> <mode>[, <width> <mode>...] <first element>: <check>: <what>[ (and n more)]". failed_blocks
// names every block that has a problem. --report (a .json inside the working directory) gets the
// same with the script, the date, the arguments and "engine": it is null, and ok false, when no browser was found. Diagnostics go to stderr.
// Exit codes: 0 ok, 1 problems found, 2 usage error or no browser that can render.
import { existsSync, lstatSync, readFileSync, readdirSync, realpathSync, statSync, writeFileSync } from "node:fs";
import { dirname, extname, isAbsolute, join, relative, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { BROWSER_NAMES, findBrowser, openPage, withBrowser } from "./browser.mjs";

const USAGE =
  "Usage: node check_page.mjs --html <file.html>... --widths 1280,390 --modes light,dark --colours <brief.md> " +
  "[--blocks <folder>] --report <file.json> [--browser <path or name>]\n" +
  "Checks the pages at each width and colour scheme: sideways, outside, cut, colour, contrast and, with\n" +
  "--blocks, changed. Uses a browser on the machine (--browser, then CHROME_BIN, then PATH:\n" +
  `${BROWSER_NAMES.join(", ")}, then the macOS application paths). Writes only --report.\n` +
  "Prints JSON {ok, summary, counts, errors, warnings, failed_blocks}.\n" +
  "Exit codes: 0 ok, 1 problems found, 2 usage error or no browser that can render.";
const FLAGS = ["--html", "--widths", "--modes", "--colours", "--blocks", "--report", "--browser"];
const HEIGHT = 800;

function usage(message) {
  console.error(`Error: ${message}. See --help.`);
  process.exit(2);
}

function parse(argv) {
  const args = {};
  let flag = null;
  for (const a of argv) {
    if (a.startsWith("--")) {
      if (!FLAGS.includes(a)) usage(`unknown argument ${JSON.stringify(a)}`);
      flag = a;
      args[flag] ??= [];
    } else if (flag === "--html" || (flag && args[flag].length === 0)) {
      args[flag].push(a);
    } else {
      usage(`unexpected argument ${JSON.stringify(a)}`);
    }
  }
  for (const f of Object.keys(args)) if (args[f].length === 0) usage(`${f} needs a value`);
  for (const f of ["--html", "--widths", "--modes", "--colours", "--report"]) if (!args[f]) usage(`${f} is required`);
  return args;
}

// The report stays inside the working directory, is a .json and is no symlink.
function reportPath(value) {
  const cwd = realpathSync(process.cwd());
  const target = resolve(cwd, value);
  if (extname(target).toLowerCase() !== ".json") usage("--report must end in .json");
  let parent;
  try {
    parent = realpathSync(dirname(target));
  } catch {
    usage("--report must be in an existing folder");
  }
  const rel = relative(cwd, parent);
  if (rel.startsWith("..") || isAbsolute(rel)) usage("--report must be inside the working directory");
  try {
    if (lstatSync(target).isSymbolicLink()) usage("--report must not be a symlink");
  } catch {
    // does not exist yet: fine
  }
  return target;
}

function listed(text) {
  const colours = new Set();
  for (const [, hex] of text.matchAll(/#([0-9a-fA-F]{6})(?![0-9a-zA-Z])/g)) colours.add("#" + hex.toUpperCase());
  // Three digits are also how an issue or a ticket is written, so they count only where colours are listed.
  const visual = /^## Visual language[^\n]*\n([\s\S]*?)(?=^## |$(?![\s\S]))/m.exec(text)?.[1] ?? "";
  for (const [, hex] of visual.matchAll(/#([0-9a-fA-F]{3})(?![0-9a-zA-Z])/g)) {
    colours.add("#" + [...hex].map((c) => c + c).join("").toUpperCase());
  }
  return [...colours];
}

// ---------- the code that runs inside the page ----------

// The markup of each element with data-block, spaces and comments left out.
function blocksInPage() {
  // A file is the same file however the page that holds it writes the way there. A link inside the page stays.
  const where = (value) => {
    if (value.startsWith("#") || value.startsWith("data:")) return value;
    try {
      return new URL(value, document.baseURI).href;
    } catch {
      return value;
    }
  };
  const said = (name, value) => {
    if (["src", "href", "xlink:href", "poster"].includes(name)) return where(value);
    if (name === "srcset" && !value.includes("data:")) {
      return value.split(",").map((c) => c.trim().split(" ")).map(([u, ...rest]) => [where(u), ...rest].join(" ")).join(", ");
    }
    return value;
  };
  const norm = (node) => {
    if (node.nodeType === 3) return node.data.replace(/\s+/g, " ").trim();
    if (node.nodeType !== 1) return "";
    const tag = node.tagName.toLowerCase();
    const attributes = [...node.attributes]
      .map((a) => ` ${a.name}=${JSON.stringify(said(a.name, a.value.replace(/\s+/g, " ").trim()))}`)
      .sort()
      .join("");
    const children = [...(node.content || node).childNodes].map(norm).join("");
    return `<${tag}${attributes}>${children}</${tag}>`;
  };
  return [...document.querySelectorAll("[data-block]")].map((el) => ({
    block: el.getAttribute("data-block"),
    state: el.getAttribute("data-state"),
    markup: norm(el),
  }));
}

function checkInPage({ width, dark, colours }) {
  const problems = [];
  const warnings = [];
  const root = document.documentElement;
  const known = new Set(colours);
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 1;
  const pen = canvas.getContext("2d", { willReadFrequently: true });
  const seen = new Map();
  // Any CSS colour as [r, g, b, alpha 0..1].
  const rgba = (value) => {
    if (!seen.has(value)) {
      const m = /^rgba?\(([\d.]+), ([\d.]+), ([\d.]+)(?:, ([\d.]+))?\)$/.exec(value);
      if (m) seen.set(value, [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]]);
      else {
        pen.clearRect(0, 0, 1, 1);
        pen.fillStyle = value;
        pen.fillRect(0, 0, 1, 1);
        const d = pen.getImageData(0, 0, 1, 1).data;
        seen.set(value, [d[0], d[1], d[2], d[3] / 255]);
      }
    }
    return seen.get(value);
  };
  const hex = (c) => "#" + c.slice(0, 3).map((n) => Math.round(n).toString(16).padStart(2, "0")).join("").toUpperCase();
  const luminance = (c) => {
    const [r, g, b] = c.slice(0, 3).map((n) => {
      const s = n / 255;
      return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };

  const name = (el) => {
    let text = el.tagName.toLowerCase();
    if (el.id) text += "#" + el.id;
    else text += [...el.classList].slice(0, 3).map((c) => "." + c).join("");
    const block = el.closest("[data-block]");
    if (block) text += ` [${block.getAttribute("data-block")}/${block.getAttribute("data-state") || "?"}]`;
    const said = (el.textContent || "").replace(/\s+/g, " ").trim();
    if (said) text += ` "${said.length > 30 ? said.slice(0, 30) + "..." : said}"`;
    return text;
  };
  const blockOf = (el) => el?.closest("[data-block]")?.getAttribute("data-block") ?? null;
  const add = (el, check, what) => problems.push({ element: el ? name(el) : "page", check, what, block: blockOf(el) });
  const warn = (el, check, what) => warnings.push({ element: el ? name(el) : "page", check, what });
  const page = (el) => el === root || el === document.body;
  const ownText = (el) => [...el.childNodes].filter((n) => n.nodeType === 3 && n.data.trim() !== "");

  const visible = (el) => {
    if (!el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return false;
    const r = el.getBoundingClientRect();
    if (r.width <= 1 || r.height <= 1) return false; // nothing to see, the usual "for screen readers only" box included
    // Folded away: an ancestor that hides what passes it leaves nothing of this box.
    let left = r.left, right = r.right, top = r.top, bottom = r.bottom;
    for (let a = el.parentElement; a && !page(a); a = a.parentElement) {
      const s = getComputedStyle(a);
      if (!/hidden|clip/.test(s.overflowX + s.overflowY)) continue;
      const b = a.getBoundingClientRect();
      if (/hidden|clip/.test(s.overflowX)) { left = Math.max(left, b.left); right = Math.min(right, b.right); }
      if (/hidden|clip/.test(s.overflowY)) { top = Math.max(top, b.top); bottom = Math.min(bottom, b.bottom); }
      if (bottom - top <= 1) return false;
      // A box only partly cut stays visible: that is the fault "cut" and "outside" report.
      if (right - left <= 1) return false;
    }
    return true;
  };

  if (root.scrollWidth > width) add(null, "sideways", `the page is ${root.scrollWidth} px wide at a width of ${width}`);

  const elements = [root, ...(document.body ? [document.body, ...document.body.querySelectorAll("*")] : [])]
    .filter((el) => !["SCRIPT", "STYLE", "TEMPLATE", "NOSCRIPT"].includes(el.tagName));
  const shown = elements.filter((el) => page(el) || visible(el));
  const past = new Set();
  if (!shown.some((el) => !page(el)) && !(document.body && ownText(document.body).length)) {
    warn(null, "empty", "no visible element");
  }
  for (const what of new Set(window.__lost || [])) warn(null, "load", what);

  for (const el of shown) {
    const style = getComputedStyle(el);
    const inDrawing = el.ownerSVGElement !== undefined && el.ownerSVGElement !== null;

    if (!page(el) && !inDrawing) {
      const r = el.getBoundingClientRect();
      // Wholly beside a page that does not scroll there is a closed panel: nobody can reach it.
      const closed = r.right <= 0 || (r.left >= width - 0.5 && root.scrollWidth <= width);
      if ((r.right > width + 0.5 || r.left < -0.5) && !closed) {
        let boxed = false;
        for (let a = el.parentElement; a && !page(a); a = a.parentElement) {
          const s = getComputedStyle(a);
          if (/auto|scroll/.test(s.overflowX) || (s.textOverflow === "ellipsis" && s.overflowX !== "visible")) boxed = true;
        }
        if (!boxed) {
          past.add(el);
          if (!past.has(el.parentElement)) {
            add(el, "outside", `spans ${Math.round(r.left)} to ${Math.round(r.right)} px on a ${width} px page`);
          }
        }
      }
    }

    const texts = ownText(el);
    if (texts.length && !page(el)) {
      let inline = true; // an ellipsis reaches the text only through inline boxes
      for (let box = el; box && !page(box); box = box.parentElement) {
        const s = getComputedStyle(box);
        const isInline = s.display === "inline";
        if (!isInline && /auto|scroll/.test(s.overflowX)) break;
        if (!isInline && /hidden|clip/.test(s.overflowX)) {
          if (s.textOverflow === "ellipsis" && (box === el || inline)) break;
          const b = box.getBoundingClientRect();
          const left = b.left + parseFloat(s.borderLeftWidth);
          const right = b.right - parseFloat(s.borderRightWidth);
          const wide = texts.some((t) => {
            const range = document.createRange();
            range.selectNodeContents(t);
            return [...range.getClientRects()].some((r) => r.width > 0 && (r.right > right + 1 || r.left < left - 1));
          });
          if (wide) {
            add(el, "cut", `the text is wider than ${box === el ? "its box" : "the box " + name(box)}, with no ellipsis`);
            break;
          }
        }
        if (box !== el && !isInline) inline = false;
      }
    }

    const paints = [];
    const control = ["INPUT", "SELECT", "TEXTAREA"].includes(el.tagName) && !["checkbox", "radio", "range"].includes(el.type);
    if (texts.length || control) paints.push(["text", style.color]);
    paints.push(["background", style.backgroundColor]);
    for (const side of ["Top", "Right", "Bottom", "Left"]) {
      if (parseFloat(style[`border${side}Width`]) > 0 && !["none", "hidden"].includes(style[`border${side}Style`])) {
        paints.push(["border", style[`border${side}Color`]]);
      }
    }
    const told = new Set();
    for (const [kind, value] of paints) {
      const c = rgba(value);
      if (c[3] < 1 || known.has(hex(c)) || told.has(kind + hex(c))) continue;
      told.add(kind + hex(c));
      add(el, "colour", `${kind} colour ${hex(c)} is not in the brief`);
    }

    if (texts.length && !el.closest(':disabled, [aria-disabled="true"]')) {
      const veils = []; // translucent backgrounds, the nearest first
      let behind = null;
      let picture = false;
      for (let a = el; a; a = a.parentElement) {
        const s = getComputedStyle(a);
        if (s.backgroundImage !== "none") { picture = true; break; }
        const c = rgba(s.backgroundColor);
        if (c[3] >= 1) { behind = c; break; }
        if (c[3] > 0) veils.push(c);
      }
      if (picture) {
        warn(el, "contrast", "text over an image or a gradient: not measured");
      } else {
        const dim = dark && getComputedStyle(root).colorScheme.includes("dark");
        behind ??= dim ? [18, 18, 18, 1] : [255, 255, 255, 1];
        for (const veil of veils.reverse()) {
          behind = [0, 1, 2].map((i) => veil[i] * veil[3] + behind[i] * (1 - veil[3]));
        }
        const ink = rgba(style.color);
        const front = [0, 1, 2].map((i) => ink[i] * ink[3] + behind[i] * (1 - ink[3]));
        const [a, b] = [luminance(front), luminance(behind)];
        const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
        const size = parseFloat(style.fontSize);
        const need = size >= 24 || (size >= 19 && Number(style.fontWeight) >= 700) ? 3 : 4.5;
        if (ink[3] > 0 && ratio < need) {
          add(el, "contrast", `${(Math.floor(ratio * 100) / 100).toFixed(2)}:1, under ${need}:1 (${hex(front)} on ${hex(behind)})`);
        }
      }
    }
  }
  return { problems, warnings };
}

// Set up before the page loads: only an event says that a stylesheet or an image failed.
function watchLoads() {
  window.__lost = [];
  addEventListener("error", (e) => {
    const el = e.target;
    if (el.tagName === "LINK") window.__lost.push(`the stylesheet ${el.getAttribute("href")} did not load`);
    if (el.tagName === "IMG") window.__lost.push(`the image ${el.getAttribute("src")} did not load`);
  }, true);
}

// The first piece where two markups part, about 60 characters of each.
function differ(made, used) {
  let i = 0;
  while (i < made.length && made[i] === used[i]) i += 1;
  const piece = (text) => JSON.stringify(text.slice(Math.max(0, i - 20), Math.max(0, i - 20) + 60));
  return `block file ${piece(made)}, page ${piece(used)}`;
}

// ---------- main ----------

const argv = process.argv.slice(2);
if (argv.includes("--help") || argv.length === 0) {
  console.log(USAGE);
  process.exit(argv.length === 0 ? 2 : 0);
}
const args = parse(argv);
const pages = args["--html"];
const widths = args["--widths"][0].split(",").map(Number);
if (!widths.every((w) => Number.isInteger(w) && w > 0)) usage("--widths must be whole numbers of px, with commas");
const modes = args["--modes"][0].split(",");
if (!modes.every((m) => m === "light" || m === "dark")) usage("--modes must be light, dark or both");
for (const p of pages) if (!existsSync(p) || !statSync(p).isFile()) usage(`no such page: ${p}`);
const report = reportPath(args["--report"][0]);
let colours;
try {
  colours = listed(readFileSync(args["--colours"][0], "utf8"));
} catch (e) {
  usage(`cannot read --colours: ${e.message}`);
}
if (colours.length === 0) usage("--colours names no hex colour");
let blockFiles = null;
if (args["--blocks"]) {
  const folder = args["--blocks"][0];
  try {
    blockFiles = readdirSync(folder).filter((f) => f.endsWith(".html")).sort().map((f) => join(folder, f));
  } catch (e) {
    usage(`cannot read --blocks: ${e.message}`);
  }
  if (blockFiles.length === 0) usage("--blocks holds no .html file");
}
// The record of a run, for --report: what the lint of the results reads.
function writeReport(result, engine) {
  const today = new Date();
  const date = [today.getFullYear(), today.getMonth() + 1, today.getDate()]
    .map((n) => String(n).padStart(2, "0")).join("-");
  const record = { script: "check_page.mjs", date, arguments: {}, engine, ...result };
  for (const [flag, value] of Object.entries(args)) {
    if (flag !== "--report") record.arguments[flag] = flag === "--html" ? value : value[0];
  }
  try {
    writeFileSync(report, JSON.stringify(record, null, 2) + "\n");
  } catch (e) {
    usage(`cannot write the report: ${e.message}`);
  }
}

const found = findBrowser(args["--browser"]?.[0], Boolean(args["--browser"]));
if (!found) {
  const message =
    "no engine. No browser was found in CHROME_BIN, on PATH (" +
    `${BROWSER_NAMES.join(", ")}) or in the macOS application folders. Pass --browser <path> or set CHROME_BIN.`;
  // The report still says what was asked and that nothing was checked: "engine": null.
  writeReport({ ok: false, summary: "check_page FAILED: nothing was checked, no engine", errors: [message],
    warnings: [], failed_blocks: [] }, null);
  console.error(`Error: ${message}`);
  process.exit(2);
}
console.error(`Engine: system browser ${found.path} (from ${found.source}), debugging pipe`);

// One line per file, check and what: the views it shows in, the first element, and how many more there are.
const errors = new Map();
const warnings = new Map();
const failed = new Set();
const note = (into, file, view, { element, check, what }) => {
  const key = JSON.stringify([file, check, what]);
  if (!into.has(key)) into.set(key, { file, check, what, element, views: new Map() });
  const views = into.get(key).views;
  views.set(view, (views.get(view) || 0) + 1);
};
const lines = (map) =>
  [...map.values()].map(({ file, check, what, element, views }) => {
    const more = Math.max(...views.values()) - 1;
    return `${file} ${[...views.keys()].join(", ")} ${element}: ${check}: ${what}` + (more ? ` (and ${more} more)` : "");
  });
try {
  await withBrowser(found.path, async (browser) => {
    const open = (file, width, mode) =>
      openPage(browser, pathToFileURL(resolve(file)).href, {
        width, height: HEIGHT, dark: mode === "dark", first: `(${watchLoads})()`,
      });
    const made = new Map(); // block -> state -> the markups its file holds
    const holds = new Map(); // block file -> the blocks in it
    const used = new Set();
    for (const file of blockFiles || []) {
      const page = await open(file, widths[0], modes[0]);
      const here = await page.evaluate(`(${blocksInPage})()`);
      holds.set(resolve(file), { file, blocks: new Set(here.map((b) => b.block)) });
      for (const { block, state, markup } of here) {
        if (!made.has(block)) made.set(block, new Map());
        if (!made.get(block).has(state)) made.get(block).set(state, new Set());
        made.get(block).get(state).add(markup);
      }
      await page.close();
    }
    for (const file of pages) {
      let compare = blockFiles !== null;
      for (const width of widths) {
        for (const mode of modes) {
          const view = `${width} ${mode}`;
          const page = await open(file, width, mode);
          const got = await page.evaluate(
            `(${checkInPage})(${JSON.stringify({ width, dark: mode === "dark", colours })})`,
          );
          for (const p of got.problems) {
            note(errors, file, view, p);
            // A problem of a block's own file is that block's, wherever in the file it is.
            for (const b of p.block !== null ? [p.block] : holds.get(resolve(file))?.blocks ?? []) failed.add(b);
          }
          for (const p of got.warnings) note(warnings, file, view, p);
          if (compare) {
            compare = false; // the markup is the same at every width and mode
            const here = await page.evaluate(`(${blocksInPage})()`);
            const changed = (element, what) => note(errors, file, "- -", { element, check: "changed", what });
            if (here.length === 0) changed("page", "no element has data-block and data-state: nothing compared");
            for (const { block, state, markup } of here) {
              used.add(block);
              let what = null;
              if (state === null) what = "data-block without data-state";
              else if (!made.has(block)) what = "the block has no file";
              else if (!made.get(block).has(state)) what = "the block's file has no such state";
              else if (!made.get(block).get(state).has(markup)) {
                what = `the markup is not the block file's: ${differ([...made.get(block).get(state)][0], markup)}`;
              }
              if (what) {
                changed(`[${block}/${state ?? "?"}]`, what);
                failed.add(block);
              }
            }
          }
          await page.close();
        }
      }
    }
    for (const { file, blocks } of holds.values()) {
      if (![...blocks].some((b) => used.has(b))) {
        note(warnings, file, "- -", { element: "page", check: "changed", what: "no page given uses this block" });
      }
    }
  });
} catch (e) {
  console.error(`Error: the check could not run: ${e.message}`);
  process.exit(2);
}

const ok = errors.size === 0;
const counts = {
  pages: pages.length, views: pages.length * widths.length * modes.length, problems: errors.size, warnings: warnings.size,
};
const summary =
  `check_page ${ok ? "ok" : "FAILED"}: ${counts.problems} problems, ${counts.warnings} warnings; ` +
  `${counts.pages} pages, ${counts.views} views`;
const result = {
  ok, summary, counts, errors: lines(errors), warnings: lines(warnings), failed_blocks: [...failed].sort(),
};
writeReport(result, "system browser");
console.log(JSON.stringify(result, null, 2));
process.exitCode = ok ? 0 : 1; // not process.exit: it cuts an output that is piped
