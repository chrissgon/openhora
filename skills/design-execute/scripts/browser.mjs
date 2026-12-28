// The browser part of screenshot.mjs and check_page.mjs: find a Chromium-family browser on the machine and,
// when a command line is not enough, drive it through --remote-debugging-pipe (the DevTools protocol on the
// browser's file descriptors 3 and 4, one JSON message per NUL byte). No package and no network port.
//
// Sandbox: the browser is always started with its sandbox first. Only when that start fails and the browser's
// own output says it has no usable sandbox (a container, a root user) is it started once more with --no-sandbox,
// and a warning on stderr says so.
//
// Not a command: it is imported.
import { accessSync, constants, mkdtempSync, rmSync, statSync } from "node:fs";
import { spawn } from "node:child_process";
import { delimiter, join, sep } from "node:path";
import { homedir, tmpdir } from "node:os";

export const BROWSER_NAMES = ["chromium", "chromium-browser", "google-chrome", "google-chrome-stable"];
export const MAC_APPS = [
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/Applications/Chromium.app/Contents/MacOS/Chromium",
];
export const SANDBOX_RE = /no usable sandbox|without --no-sandbox|SUID sandbox helper/i;
export const SANDBOX_WARNING = "Warning: the browser reported no usable sandbox; retrying once with --no-sandbox.";

// The switches every start of a browser gets. No OS keychain: with a throwaway home (a test, an eval run, a
// scheduled job) the browser finds no keychain and the system asks the person to create one.
export const BASE_FLAGS = [
  "--headless", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync",
  "--disable-background-networking", "--disable-component-update", "--mute-audio", "--hide-scrollbars",
  "--disable-gpu", "--use-mock-keychain", "--password-store=basic",
];

function executable(p) {
  try {
    accessSync(p, constants.X_OK);
    return statSync(p).isFile();
  } catch {
    return false;
  }
}

function onPath(name) {
  for (const dir of (process.env.PATH || "").split(delimiter)) {
    if (dir && executable(join(dir, name))) return join(dir, name);
  }
  return null;
}

// A value with a folder in it is a path; a bare name is looked up on PATH.
function runnable(value) {
  if (!value) return null;
  if (value.includes("/") || value.includes(sep)) return executable(value) ? value : null;
  return onPath(value);
}

// Returns {path, source}, or null when there is none. `flag` is the value of --browser (undefined when the flag
// is not given); a --browser that cannot be run is a usage error (exit 2).
export function findBrowser(flag, given) {
  if (given) {
    const found = runnable(flag);
    if (!found) {
      console.error(`Error: --browser ${JSON.stringify(flag ?? "")} is not an executable file or a command on PATH.`);
      process.exit(2);
    }
    return { path: found, source: "--browser" };
  }
  const env = process.env.CHROME_BIN;
  if (env) {
    const found = runnable(env);
    if (found) return { path: found, source: "CHROME_BIN" };
    console.error(`Warning: CHROME_BIN is set to ${JSON.stringify(env)}, which cannot be run; looking on PATH.`);
  }
  for (const name of BROWSER_NAMES) {
    const found = onPath(name);
    if (found) return { path: found, source: "PATH" };
  }
  for (const app of [...MAC_APPS, ...MAC_APPS.map((a) => join(homedir(), a))]) {
    if (executable(app)) return { path: app, source: "the application folder" };
  }
  return null;
}

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

// What to undo when the script is stopped by a signal: stop a browser, delete its profile. Newest first.
const cleanups = [];
const stopped = (signal) => {
  for (const cleanup of [...cleanups].reverse()) {
    try {
      cleanup();
    } catch {
      // the rest still has to run
    }
  }
  process.exit(signal === "SIGINT" ? 130 : 143);
};

// Register one cleanup until the function returned is called.
export function onSignal(cleanup) {
  if (cleanups.length === 0) for (const s of ["SIGTERM", "SIGINT"]) process.on(s, stopped);
  cleanups.push(cleanup);
  return () => {
    cleanups.splice(cleanups.indexOf(cleanup), 1);
    if (cleanups.length === 0) for (const s of ["SIGTERM", "SIGINT"]) process.removeListener(s, stopped);
  };
}

// One started browser: send(method, params, sessionId) and once(method, sessionId), then close().
function connect(bin, args, timeoutMs) {
  const child = spawn(bin, [...args, "about:blank"], {
    stdio: ["ignore", "pipe", "pipe", "pipe", "pipe"],
    detached: process.platform !== "win32",
  });
  let output = "";
  let buffer = Buffer.alloc(0);
  let nextId = 0;
  let gone = null;
  const calls = new Map();
  const waiting = [];

  const fail = (why) => {
    if (gone) return;
    gone = why;
    for (const call of calls.values()) call.reject(new Error(why));
    for (const w of waiting.splice(0)) w.reject(new Error(why));
    calls.clear();
  };
  child.stdout.on("data", (d) => (output += d));
  child.stderr.on("data", (d) => (output += d));
  child.on("error", (e) => fail(e.message));
  // Output may still be in the pipe when the process exits: read it for a moment before judging.
  child.on("exit", (code) => setTimeout(() => fail(`the browser exited with code ${code}`), 150));
  child.stdio[3].on("error", () => {});
  child.stdio[4].on("error", () => {});
  child.stdio[4].on("data", (chunk) => {
    buffer = Buffer.concat([buffer, chunk]);
    for (let end = buffer.indexOf(0); end >= 0; end = buffer.indexOf(0)) {
      const message = JSON.parse(buffer.toString("utf8", 0, end));
      buffer = buffer.subarray(end + 1);
      if (message.id !== undefined) {
        const call = calls.get(message.id);
        calls.delete(message.id);
        if (!call) continue;
        if (message.error) call.reject(new Error(`${call.method}: ${message.error.message}`));
        else call.resolve(message.result);
      } else {
        // A dialog blocks the page until somebody answers it: dismiss it.
        if (message.method === "Page.javascriptDialogOpening") {
          child.stdio[3].write(JSON.stringify({ id: ++nextId, method: "Page.handleJavaScriptDialog",
            params: { accept: false }, sessionId: message.sessionId }) + "\0");
        }
        const i = waiting.findIndex((w) => w.method === message.method && w.sessionId === message.sessionId);
        if (i >= 0) waiting.splice(i, 1)[0].resolve(message.params);
      }
    }
  });

  const timed = (promise, what) =>
    new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error(`no result after ${timeoutMs} ms (${what})`)), timeoutMs);
      promise.then(
        (v) => { clearTimeout(timer); resolve(v); },
        (e) => { clearTimeout(timer); reject(e); },
      );
    });

  return {
    output: () => output,
    send(method, params = {}, sessionId) {
      if (gone) return Promise.reject(new Error(gone));
      const id = ++nextId;
      const reply = new Promise((resolve, reject) => calls.set(id, { method, resolve, reject }));
      child.stdio[3].write(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }) + "\0");
      return timed(reply, method);
    },
    once(method, sessionId) {
      const event = new Promise((resolve, reject) => waiting.push({ method, sessionId, resolve, reject }));
      event.catch(() => {});
      return { wait: () => timed(event, method) };
    },
    kill() {
      try {
        process.kill(-child.pid, "SIGKILL");
      } catch {
        try {
          child.kill("SIGKILL");
        } catch {
          // already gone
        }
      }
      for (const stream of child.stdio) stream?.destroy();
    },
  };
}

// Start the browser with a temporary profile, run work(browser), then stop it and delete the profile.
export async function withBrowser(bin, work, { timeoutMs = 60000 } = {}) {
  const dir = mkdtempSync(join(tmpdir(), "browser-"));
  let browser = null;
  const remove = () => rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
  const off = onSignal(() => {
    browser?.kill();
    remove();
  });
  try {
    for (let noSandbox = false; ; noSandbox = true) {
      const args = [...BASE_FLAGS, "--remote-debugging-pipe", `--user-data-dir=${join(dir, "profile")}`,
        ...(noSandbox ? ["--no-sandbox"] : [])];
      browser = connect(bin, args, timeoutMs);
      try {
        await browser.send("Browser.getVersion");
        break;
      } catch (e) {
        browser.kill();
        if (!noSandbox && SANDBOX_RE.test(browser.output())) {
          console.error(SANDBOX_WARNING);
          continue;
        }
        const tail = browser.output().trim().split("\n").slice(-3).join(" | ");
        throw new Error(`the browser did not start (${e.message}). ${tail}`);
      }
    }
    return await work(browser);
  } finally {
    if (browser) browser.kill();
    off();
    try {
      remove();
    } catch {
      console.error(`Warning: could not delete the temporary folder ${dir}.`);
    }
  }
}

// A page in a layout of exactly width x height CSS px (no window floor), in the colour scheme asked, loaded and
// settled. Returns {evaluate(expression), resize(height), capture(options), close()}.
export async function openPage(browser, url, { width, height, scale = 1, dark = false, reducedMotion = false, wait = 0, first }) {
  const { targetId } = await browser.send("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await browser.send("Target.attachToTarget", { targetId, flatten: true });
  const send = (method, params) => browser.send(method, params, sessionId);
  const resize = (h) =>
    send("Emulation.setDeviceMetricsOverride", { width, height: h, deviceScaleFactor: scale, mobile: false });
  await send("Page.enable");
  if (first) await send("Page.addScriptToEvaluateOnNewDocument", { source: first }); // runs before the page's own
  await resize(height);
  await send("Emulation.setScrollbarsHidden", { hidden: true });
  await send("Emulation.setEmulatedMedia", {
    features: [
      { name: "prefers-color-scheme", value: dark ? "dark" : "light" },
      { name: "prefers-reduced-motion", value: reducedMotion ? "reduce" : "no-preference" },
    ],
  });
  const loaded = browser.once("Page.loadEventFired", sessionId);
  const navigation = await send("Page.navigate", { url });
  if (navigation.errorText) throw new Error(`could not open ${url}: ${navigation.errorText}`);
  await loaded.wait();
  const evaluate = async (expression) => {
    const r = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) throw new Error(`the page check failed: ${r.exceptionDetails.text}`);
    return r.result.value;
  };
  await evaluate("document.fonts.ready.then(() => true)");
  await sleep(500 + wait);
  return {
    evaluate,
    resize,
    async capture(params) {
      return Buffer.from((await send("Page.captureScreenshot", params)).data, "base64");
    },
    close: () => browser.send("Target.closeTarget", { targetId }),
  };
}
