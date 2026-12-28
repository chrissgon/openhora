#!/usr/bin/env node
// Render an HTML file to a PNG or a JPEG image with a headless browser.
//
// Usage: node screenshot.mjs --html <file.html> --out <file.png|file.jpg|file.jpeg> --width <w> --height <h>
//                            [--max-bytes <n>] [--full-page] [--scale <n>] [--dark] [--reduced-motion] [--wait <ms>]
//                            [--browser <path or name>]
//
// What it renders: the local file given with --html, opened as a file:// URL, and whatever that page
// links (a remote stylesheet, a font, a script is fetched and run by the browser). Render only pages
// written in the project.
//
// Engine, in this order; the one used is named on stderr:
//   1. The `playwright` package, when it is resolvable from the working directory or NODE_PATH (pinned to
//      PLAYWRIGHT_VERSION below, latest on https://registry.npmjs.org/playwright/latest, read 2026-09-27)
//      and --browser is not given.
//   2. A browser already on the machine, driven through its own headless command line
//      (--headless --screenshot=<file> --window-size=<w>,<h>). It is looked for in --browser, then the
//      CHROME_BIN environment variable, then PATH (chromium, chromium-browser, google-chrome,
//      google-chrome-stable), then the usual macOS application paths. Nothing needs to be installed.
// This script never installs anything. With neither engine it stops and names the options.
//
// A width under 500: a browser's headless window has a floor of about 500 px, so through the command line a narrow
// page is laid out wider and cropped. For those widths the system browser is driven through --remote-debugging-pipe
// (browser.mjs) and the layout is set to the width asked for.
//
// Sandbox: the browser is always started with its sandbox first. Only when that start fails and the
// browser's own output says it has no usable sandbox (a container, a root user) is the same command
// retried once with --no-sandbox, and a warning on stderr says so. Without the sandbox the page's scripts
// run in an unconfined browser process, which is one more reason to render only the project's own pages.
//
// System-browser details: the colour scheme and reduced motion are forced by flags, so the result does
// not follow the machine's settings; --wait is given as virtual time, on top of 500 ms for the page to
// load and settle; with --full-page a first pass loads a temporary copy of the page that reports its
// height, and the screenshot is taken in a window that tall. The browser runs with a temporary profile
// that is deleted afterwards, and is stopped as soon as the image is written (some builds never exit on
// their own). A page script that reads the viewport height while loading may see a smaller value than
// --height in some builds; the layout that is captured uses the full --width x --height.
//
// --out must be a .png, .jpg or .jpeg inside the working directory, and the type follows the extension: PNG, or JPEG at
// JPEG_QUALITY below. --max-bytes <n>: an image of more than n bytes is a render error and nothing is written.
// Prints JSON {ok, out, width, height, pixel_width, pixel_height, bytes} on stdout: width and height are the
// CSS size asked, pixel_width, pixel_height and bytes those of the image as written, read from the file (with
// --scale 2 they are twice the CSS size). A system browser that writes an image of another size than
// asked (some builds ignore a --scale below 0.5) is a render error: nothing is written, exit 1; to check
// a thumbnail, render at the thumbnail's own --width and --height instead. Diagnostics go to stderr.
// Exit codes: 0 ok, 1 render error, 2 usage error or no engine.
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import { dirname, extname, join, relative, resolve, isAbsolute } from "node:path";
import { lstatSync, mkdtempSync, readFileSync, realpathSync, rmSync, statSync, writeFileSync } from "node:fs";
import { spawn } from "node:child_process";
import { tmpdir } from "node:os";
import {
  BASE_FLAGS, BROWSER_NAMES, SANDBOX_RE, SANDBOX_WARNING, findBrowser, onSignal, openPage, withBrowser,
} from "./browser.mjs";

// Under this width the headless command line cannot lay a page out.
const NARROW = 500;

const PLAYWRIGHT_VERSION = "1.63.0";
// The image type follows the extension of --out.
const FORMATS = { ".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg" };
// The JPEG quality, out of 100. The playwright engine sets it. A browser's headless command line has no switch for it and
// writes its own: about 80 in Chrome 159 (its quantization tables, read on 2026-12-18), so both engines give the same.
const JPEG_QUALITY = 80;
const INSTALL_HINT =
  `npm install --no-save playwright@${PLAYWRIGHT_VERSION} && npx playwright@${PLAYWRIGHT_VERSION} install chromium`;
const PROBE_ATTR = "data-screenshot-probe";
const PROBE_SCRIPT =
  `<script>addEventListener("load",function(){var d=document.documentElement,b=document.body;` +
  `d.setAttribute("${PROBE_ATTR}",Math.max(d.scrollHeight,b?b.scrollHeight:0))})</script>`;
const USAGE =
  "Usage: node screenshot.mjs --html <file.html> --out <file.png|file.jpg|file.jpeg> --width <w> --height <h> " +
  "[--max-bytes <n>] [--full-page] [--scale <n>] [--dark] [--reduced-motion] [--wait <ms>] [--browser <path or name>]\n" +
  "Renders the local HTML file to an image inside the working directory. The type follows the extension of --out:\n" +
  `PNG for .png, JPEG for .jpg or .jpeg at quality ${JPEG_QUALITY} (a browser's headless command line writes its own,\n` +
  "about the same). --max-bytes: an image larger than that is a render error and nothing is written.\n" +
  "Uses the playwright package when it\n" +
  "is resolvable; otherwise a browser already on the machine (--browser, then CHROME_BIN, then PATH:\n" +
  `${BROWSER_NAMES.join(", ")}, then the macOS application paths) through its headless command line.\n` +
  "A width under 500 drives that browser through its debugging pipe, so the layout has that width.\n" +
  "--browser forces that browser. Installs nothing. Prints JSON {ok, out, width, height, pixel_width,\n" +
  "pixel_height, bytes}: the CSS size asked and the real size and bytes of the image written; an image of\n" +
  "another size than asked is a render error. The engine used and warnings go to stderr.\n" +
  "Exit codes: 0 ok, 1 render error, 2 usage error or no engine.";

const argv = process.argv.slice(2);
if (argv.includes("--help") || argv.length === 0) {
  console.log(USAGE);
  process.exit(argv.length === 0 ? 2 : 0);
}
const get = (flag, fallback) => {
  const i = argv.indexOf(flag);
  return i >= 0 ? argv[i + 1] : fallback;
};
const html = get("--html");
const out = get("--out");
const width = Number(get("--width"));
const height = Number(get("--height"));
if (!html || !out || !width || !height) {
  console.error("Error: --html, --out, --width and --height are required. See --help.");
  process.exit(2);
}
const scale = Number(get("--scale", "1"));
const wait = Number(get("--wait", "0"));
const maxBytes = argv.includes("--max-bytes") ? Number(get("--max-bytes")) : null;
if (maxBytes !== null && !(Number.isInteger(maxBytes) && maxBytes > 0)) {
  console.error("Error: --max-bytes must be a positive whole number of bytes. See --help.");
  process.exit(2);
}
if (!(scale > 0) || !(wait >= 0)) {
  console.error("Error: --scale must be a positive number and --wait a number of milliseconds. See --help.");
  process.exit(2);
}
const fullPage = argv.includes("--full-page");
const dark = argv.includes("--dark");
const reducedMotion = argv.includes("--reduced-motion");
// --out stays inside the working directory: a relative or absolute path whose real parent folder
// is under it, a .png name, and not an existing symlink.
const outError = (() => {
  const cwd = realpathSync(process.cwd());
  const target = resolve(cwd, out);
  if (!Object.hasOwn(FORMATS, extname(target).toLowerCase())) return "must end in .png, .jpg or .jpeg";
  let parent;
  try {
    parent = realpathSync(dirname(target));
  } catch {
    return "must be in an existing folder";
  }
  const rel = relative(cwd, parent);
  if (rel.startsWith("..") || isAbsolute(rel)) return "must be inside the working directory";
  try {
    if (lstatSync(target).isSymbolicLink()) return "must not be a symlink";
  } catch {
    // does not exist yet: fine
  }
  return null;
})();
if (outError) {
  console.error(`Error: --out ${JSON.stringify(out)} ${outError}. See --help.`);
  process.exit(2);
}
const format = FORMATS[extname(out).toLowerCase()];
const pageUrl = pathToFileURL(resolve(html)).href;

// ---------- engine 1: the playwright package ----------

async function loadPlaywright() {
  const require = createRequire(resolve(process.cwd(), "package.json"));
  try {
    const { chromium } = require("playwright");
    return { chromium, version: require("playwright/package.json").version };
  } catch {
    try {
      const { chromium } = await import("playwright");
      return chromium ? { chromium } : null;
    } catch {
      return null;
    }
  }
}

async function renderWithPlaywright(browser) {
  const page = await browser.newPage({
    viewport: { width, height },
    deviceScaleFactor: scale,
    colorScheme: dark ? "dark" : "light",
    reducedMotion: reducedMotion ? "reduce" : "no-preference",
  });
  await page.goto(pageUrl, { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(wait);
  const image = await page.screenshot({ fullPage, type: format, ...(format === "jpeg" ? { quality: JPEG_QUALITY } : {}) });
  await browser.close();
  return image;
}

// ---------- engine 2: a browser on the machine, through its headless command line ----------

// Start the browser, wait until ready() is true or the browser exits, then stop it and everything it started.
function launch(bin, args, ready, timeoutMs) {
  return new Promise((done) => {
    let stdout = "";
    let stderr = "";
    let settled = false;
    let poll;
    let timer;
    const child = spawn(bin, args, { stdio: ["ignore", "pipe", "pipe"], detached: process.platform !== "win32" });
    const kill = () => {
      try {
        process.kill(-child.pid, "SIGKILL");
      } catch {
        try {
          child.kill("SIGKILL");
        } catch {
          // already gone
        }
      }
    };
    const off = onSignal(kill);
    const finish = (result) => {
      if (settled) return;
      settled = true;
      off();
      clearInterval(poll);
      clearTimeout(timer);
      kill();
      done({ stdout, stderr, ...result });
    };
    child.stdout.on("data", (d) => (stdout += d));
    child.stderr.on("data", (d) => (stderr += d));
    child.on("error", (e) => finish({ ok: false, why: e.message }));
    // Output may still be in the pipe when the process exits: read it for a moment before judging.
    child.on("exit", (code) =>
      setTimeout(() => finish({ ok: ready(true, stdout), why: `the browser exited with code ${code}` }), 150));
    poll = setInterval(() => ready(false, stdout) && finish({ ok: true }), 100);
    timer = setTimeout(() => finish({ ok: false, why: `no result after ${timeoutMs} ms` }), timeoutMs);
  });
}

function pngSize(png) {
  if (png.length < 24 || png.toString("latin1", 12, 16) !== "IHDR") throw new Error("the browser's output is not a PNG");
  return { w: png.readUInt32BE(16), h: png.readUInt32BE(20) };
}

// The size in a JPEG's start-of-frame segment, read the way the runtime's attach-image step reads it.
function jpegSize(jpg) {
  if (jpg.length < 4 || jpg[0] !== 0xff || jpg[1] !== 0xd8 || jpg[2] !== 0xff) throw new Error("the browser's output is not a JPEG");
  let i = 2;
  while (i + 4 <= jpg.length) {
    if (jpg[i] !== 0xff) { i += 1; continue; }
    const marker = jpg[i + 1];
    if (marker === 0xff) { i += 1; continue; }
    if (marker === 0x01 || marker === 0xd8 || (marker >= 0xd0 && marker <= 0xd7)) { i += 2; continue; }
    if (marker === 0xd9) break;
    const length = jpg.readUInt16BE(i + 2);
    if (marker >= 0xc0 && marker <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(marker)) {
      if (i + 9 > jpg.length) break;
      return { w: jpg.readUInt16BE(i + 7), h: jpg.readUInt16BE(i + 5) };
    }
    i += 2 + length;
  }
  throw new Error("the browser's JPEG has no readable size");
}

const imageSize = (image) => (format === "jpeg" ? jpegSize(image) : pngSize(image));

// A copy of the page that reports its own size, in the temporary folder; relative links keep resolving
// against the original folder through a <base> element.
function measuringCopy(dir) {
  let text = readFileSync(resolve(html), "utf8");
  if (!/<base\b/i.test(text)) {
    const base = `<base href="${pathToFileURL(dirname(resolve(html))).href}/">`;
    const anchor = /<head\b[^>]*>/i.exec(text) || /<html\b[^>]*>/i.exec(text) || /<!doctype[^>]*>/i.exec(text);
    const at = anchor ? anchor.index + anchor[0].length : 0;
    text = text.slice(0, at) + base + text.slice(at);
  }
  const file = join(dir, "measure.html");
  writeFileSync(file, text + PROBE_SCRIPT);
  return pathToFileURL(file).href;
}

async function renderWithSystemBrowser(bin) {
  const dir = mkdtempSync(join(tmpdir(), "screenshot-"));
  const off = onSignal(() => rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }));
  try {
    const shot = join(dir, format === "jpeg" ? "shot.jpg" : "shot.png");
    const timeoutMs = 60000 + wait;
    let noSandbox = false;
    const pass = async (windowHeight, extra, url, ready) => {
      for (;;) {
        const args = [
          ...BASE_FLAGS, `--user-data-dir=${join(dir, "profile")}`, `--window-size=${width},${windowHeight}`,
          `--force-device-scale-factor=${scale}`, `--blink-settings=preferredColorScheme=${dark ? 0 : 1}`,
          `--virtual-time-budget=${500 + wait}`,
          ...(reducedMotion ? ["--force-prefers-reduced-motion"] : []),
          ...(noSandbox ? ["--no-sandbox"] : []),
          ...extra, url,
        ];
        const result = await launch(bin, args, ready, timeoutMs);
        if (result.ok || noSandbox || !SANDBOX_RE.test(result.stderr + result.stdout)) return result;
        noSandbox = true;
        console.error(SANDBOX_WARNING);
      }
    };
    const tail = (r) => (r.stderr || r.stdout).trim().split("\n").slice(-3).join(" | ");

    // --full-page only: a first pass measures the page height at this width.
    let target = height;
    if (fullPage) {
      const probeRe = new RegExp(`${PROBE_ATTR}="(\\d+)"`);
      const probe = await pass(height, ["--dump-dom"], measuringCopy(dir), (_final, stdout) => probeRe.test(stdout));
      const measured = probeRe.exec(probe.stdout);
      if (!measured) throw new Error(`could not measure the page height (${probe.why}). ${tail(probe)}`);
      target = Math.max(height, Number(measured[1]));
    }

    // The screenshot. It is ready when the file exists and has stopped growing, or when the browser exits.
    let last = -1;
    const written = (final) => {
      let size = 0;
      try {
        size = statSync(shot).size;
      } catch {
        return false;
      }
      const stable = size > 0 && (final || size === last);
      last = size;
      return stable;
    };
    const capture = await pass(target, [`--screenshot=${shot}`], pageUrl, written);
    if (!capture.ok) throw new Error(`the browser wrote no screenshot (${capture.why}). ${tail(capture)}`);
    return asAsked(readFileSync(shot), target);
  } finally {
    off();
    try {
      rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
    } catch {
      console.error(`Warning: could not delete the temporary folder ${dir}.`);
    }
  }
}

function asAsked(image, cssHeight) {
  const got = imageSize(image);
  const want = { w: Math.round(width * scale), h: Math.round(cssHeight * scale) };
  if (got.w !== want.w || got.h !== want.h) {
    throw new Error(
      `the browser wrote a ${got.w} x ${got.h} px image; ${want.w} x ${want.h} was asked, so nothing was written` +
        (scale < 0.5 ? ". This browser does not apply a --scale below 0.5: render at the smaller --width and --height instead" : ""),
    );
  }
  return image;
}

async function renderNarrow(bin) {
  return withBrowser(bin, async (browser) => {
    const page = await openPage(browser, pageUrl, { width, height, scale, dark, reducedMotion, wait });
    let target = height;
    if (fullPage) {
      const measured = await page.evaluate(
        "Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0)",
      );
      target = Math.max(height, measured);
      await page.resize(target);
    }
    return asAsked(
      await page.capture({ format, ...(format === "jpeg" ? { quality: JPEG_QUALITY } : {}) }),
      target,
    );
  }, { timeoutMs: 60000 + wait });
}

// ---------- main ----------

try {
  let image = null;
  const pw = argv.includes("--browser") ? null : await loadPlaywright();
  if (pw) {
    if (pw.version && pw.version !== PLAYWRIGHT_VERSION) {
      console.error(`Warning: playwright ${pw.version} found; this script is pinned to ${PLAYWRIGHT_VERSION}.`);
    }
    let browser = null;
    try {
      browser = await pw.chromium.launch();
    } catch (e) {
      console.error(
        `Warning: playwright could not start its browser (${String(e.message).split("\n")[0]}); ` +
          "trying a browser on the machine.",
      );
    }
    if (browser) {
      console.error(`Engine: playwright${pw.version ? " " + pw.version : ""}`);
      image = await renderWithPlaywright(browser);
    }
  }
  if (!image) {
    const found = findBrowser(get("--browser"), argv.includes("--browser"));
    if (!found) {
      console.error(
        "Error: no engine. The playwright package is not resolvable and no browser was found in CHROME_BIN, on PATH (" +
          `${BROWSER_NAMES.join(", ")}) or in the macOS application folders. Options: pass --browser <path>, ` +
          "set CHROME_BIN, or, if the user chooses to install the package, the pinned commands are: " + INSTALL_HINT,
      );
      process.exit(2);
    }
    const narrow = width < NARROW;
    console.error(`Engine: system browser ${found.path} (from ${found.source}), ` +
      (narrow ? "debugging pipe (a width under 500)" : "headless command line"));
    image = await (narrow ? renderNarrow : renderWithSystemBrowser)(found.path);
  }
  imageSize(image);
  if (maxBytes !== null && image.length > maxBytes) {
    throw new Error(
      `the ${format === "jpeg" ? "JPEG" : "PNG"} image is ${image.length} bytes, more than --max-bytes ${maxBytes}, so nothing was written`,
    );
  }
  writeFileSync(resolve(out), image);
  const written = imageSize(readFileSync(resolve(out)));
  console.log(JSON.stringify({
    ok: true, out, width, height, pixel_width: written.w, pixel_height: written.h, bytes: statSync(out).size,
  }));
} catch (e) {
  console.error(`Error: render failed: ${e.message}`);
  process.exit(1);
}
