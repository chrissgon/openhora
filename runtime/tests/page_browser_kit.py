"""The browser kit of the page's end-to-end tests: a headless Chromium driven over the DevTools pipe, the real local service on a
real socket serving the real `interface/` folder, and, behind the service, the real operations layer on a stand-in tree whose
adapter is a shell script (runtime/tests/standin_tree.py). No model, no container and no network: the browser may reach this
machine's own port and nothing else. Not a test file.

  - `Browser` starts Chromium headless with `--remote-debugging-pipe` (fds 3 and 4, NUL-delimited JSON), in its own session, with
    every host but the service's own mapped to "not found", and stops it with killpg. It is the standard library only.
  - `Page` is one tab: `goto`, `evaluate`, `wait_for` (a JavaScript expression that becomes truthy), `click` and `click_text` (a mouse
    press at the middle of the element, refused while another element covers that point, and made again when it made no click), `type_into` (the text is inserted into the focused
    field: no key is pressed), `posted` (the bodies the page sent to an address), `text`.
  - `live_service` runs `service.serve` in a thread on port 0 with the real operations module and returns its address and token.

A test skips, with the reason, when no Chromium is found (set `WB_E2E_CHROMIUM` to name one); where the browser is required, a
missing one is a failure: `WB_E2E_REQUIRED=1` says so, and so does GitHub Actions itself (`GITHUB_ACTIONS=true`), so neither
`checks.yml` nor `nightly.yml` has to be edited for CI to fail instead of skipping.
"""
from __future__ import annotations

import base64
import contextlib
import fcntl
import io
import itertools
import json
import os
import select
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import urllib.request

import pytest

CANDIDATES = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome")
WAIT = 20.0
# Runs before the page's own scripts on every document: a buffer of resource timings large enough to hold a whole walk, the list of what
# the page's content policy blocked (a blocked request is not a resource timing), each request the page's scripts make with `fetch`,
# with its method and the text of its body, and how many `click` events the document got.
RECORDER = ("performance.setResourceTimingBufferSize(10000); window.__blocked = []; window.__sent = []; window.__clicks = 0;"
            "document.addEventListener('click', () => { window.__clicks += 1; }, true);"
            "document.addEventListener('securitypolicyviolation', e => window.__blocked.push(e.blockedURI));"
            "const request = window.fetch.bind(window); window.fetch = (url, init) => {"
            "window.__sent.push({url: String(url), method: (init && init.method) || 'GET', body: init && typeof init.body === 'string' ? init.body : null});"
            "return request(url, init); };")
# The middle of an element, or null when another element is on top of that point: what a mouse would press there is not the element.
POINT = ("(n) => { n.scrollIntoView({block: 'center'}); const r = n.getBoundingClientRect(); const x = r.left + r.width / 2, y = r.top + r.height / 2;"
         "const top = document.elementFromPoint(x, y); return top && n.contains(top) ? [x, y] : null; }")


def chromium_path():
    named = os.environ.get("WB_E2E_CHROMIUM")
    if named:
        return named if os.access(named, os.X_OK) else None
    for name in CANDIDATES:
        found = shutil.which(name)
        if found:
            return found
    return None


def require_browser() -> str:
    found = chromium_path()
    if found is None:
        if os.environ.get("WB_E2E_REQUIRED") == "1":
            pytest.fail("WB_E2E_REQUIRED=1 and no Chromium was found (WB_E2E_CHROMIUM names one)")
        if os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail("GITHUB_ACTIONS=true and no Chromium was found: the end-to-end tests of the page must run in CI (WB_E2E_CHROMIUM names one)")
        pytest.skip("no Chromium found: set WB_E2E_CHROMIUM to run the end-to-end tests of the page")
    return found


class CdpError(Exception):
    pass


class Browser:
    """One headless Chromium, with its own profile folder, driven over the pipe."""

    def __init__(self, path: str | None = None):
        self.profile = tempfile.mkdtemp(prefix="wb-e2e-")
        self.path = path or require_browser()
        self.sandboxed = os.environ.get("WB_E2E_NO_SANDBOX") != "1" and os.geteuid() != 0
        self._ids = itertools.count(1)
        self._buffer = b""
        self._lock = threading.Lock()
        self._start()
        if self.sandboxed:      # a machine with no usable sandbox (a container with no user namespaces): the page is our own, the network is shut
            try:
                self.call("Browser.getVersion", timeout=5)
            except CdpError:
                self._stop()
                self.sandboxed = False
                self._start()

    def _start(self) -> None:
        command = [self.path, "--headless=new", "--remote-debugging-pipe", f"--user-data-dir={self.profile}",
                   "--no-first-run", "--no-default-browser-check", "--disable-gpu", "--disable-extensions", "--disable-sync",
                   "--disable-background-networking", "--disable-component-update", "--disable-dev-shm-usage",
                   "--mute-audio", "--window-size=1280,900", "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                   "--no-proxy-server", "--force-color-profile=srgb", "about:blank"]
        if not self.sandboxed:
            command.insert(1, "--no-sandbox")
        commands_r, self._commands_w = os.pipe()
        self._replies_r, replies_w = os.pipe()
        # Chromium reads from descriptor 3 and writes to 4. The two ends it gets are copied above 10 first: os.pipe may itself hand out 3 or 4,
        # and a dup2 of a descriptor onto itself leaves it closed at exec. The originals stay open until the start is over, so that the
        # descriptors Popen opens for itself do not land on 3 or 4.
        high_r, high_w = (fcntl.fcntl(end, fcntl.F_DUPFD_CLOEXEC, 10) for end in (commands_r, replies_w))

        def child():
            os.setsid()
            os.dup2(high_r, 3)
            os.dup2(high_w, 4)

        try:
            self.process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                            close_fds=False, preexec_fn=child)
        finally:
            for end in (commands_r, replies_w, high_r, high_w):
                os.close(end)
        self._buffer = b""

    def _stop(self) -> None:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(self.process.pid, signal.SIGKILL)
        with contextlib.suppress(Exception):
            self.process.wait(5)
        for fd in (self._commands_w, self._replies_r):
            with contextlib.suppress(OSError):
                os.close(fd)

    # --- the protocol ------------------------------------------------------------------------------------------------

    def _read(self, timeout: float):
        ready, _, _ = select.select([self._replies_r], [], [], timeout)
        if not ready:
            return None
        chunk = os.read(self._replies_r, 1 << 20)
        if not chunk:
            raise CdpError("the browser closed its pipe")
        self._buffer += chunk
        return True

    def _next_message(self, timeout: float):
        end = time.monotonic() + timeout
        while True:
            if b"\0" in self._buffer:
                raw, self._buffer = self._buffer.split(b"\0", 1)
                return json.loads(raw)
            left = end - time.monotonic()
            if left <= 0 or self._read(left) is None:
                return None

    def call(self, method: str, params: dict | None = None, session: str | None = None, timeout: float = WAIT):
        with self._lock:
            number = next(self._ids)
            message = {"id": number, "method": method, "params": params or {}}
            if session:
                message["sessionId"] = session
            try:
                os.write(self._commands_w, json.dumps(message).encode() + b"\0")
            except BrokenPipeError:
                raise CdpError(f"the browser closed its pipe before {method}") from None
            end = time.monotonic() + timeout
            while True:
                reply = self._next_message(max(0.0, end - time.monotonic()))
                if reply is None:
                    raise CdpError(f"no reply to {method} within {timeout} s")
                if reply.get("id") == number:
                    if "error" in reply:
                        raise CdpError(f"{method}: {reply['error']}")
                    return reply.get("result", {})

    def page(self) -> "Page":
        target = self.call("Target.createTarget", {"url": "about:blank"})["targetId"]
        session = self.call("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
        return Page(self, session, target)

    def close(self) -> None:
        with contextlib.suppress(Exception):
            self.call("Browser.close", timeout=3)
        self._stop()
        shutil.rmtree(self.profile, ignore_errors=True)


class Page:
    def __init__(self, browser: Browser, session: str, target: str):
        self.browser, self.session, self.target = browser, session, target
        for domain in ("Page", "Runtime", "Log"):
            self.send(f"{domain}.enable")
        self.send("Page.addScriptToEvaluateOnNewDocument", {"source": RECORDER})
        self.send("Page.bringToFront")      # a hidden tab is not polled by the page ("pollJob asks nothing while the document is hidden")
        self.send("Emulation.setFocusEmulationEnabled", {"enabled": True})
        self.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 900, "deviceScaleFactor": 1, "mobile": False})

    def send(self, method, params=None, timeout: float = WAIT):
        return self.browser.call(method, params, session=self.session, timeout=timeout)

    def goto(self, url: str) -> None:
        self.send("Page.navigate", {"url": url})
        self.wait_for("document.readyState === 'complete'")

    def evaluate(self, expression: str):
        """The value of a JavaScript expression (a promise is awaited); a thrown error is raised here."""
        out = self.send("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in out:
            detail = out["exceptionDetails"]
            raise CdpError(detail.get("exception", {}).get("description") or detail.get("text", "a script error"))
        return out["result"].get("value")

    def wait_for(self, expression: str, timeout: float = WAIT, what: str | None = None):
        """Wait until the expression is truthy and return its value; on the timeout fail with the page's visible text."""
        end = time.monotonic() + timeout
        value = None
        while time.monotonic() < end:
            try:
                value = self.evaluate(expression)
            except CdpError:
                value = None
            if value:
                return value
            time.sleep(0.1)
        raise AssertionError(f"timed out after {timeout} s waiting for {what or expression}; the page shows: {self.text()[:1500]!r}")

    def reached(self) -> dict:
        """What the page asked for since it loaded: {"urls": every resource it fetched, "blocked": what its content policy refused}."""
        return self.evaluate("({urls: performance.getEntriesByType('resource').map(r => r.name), blocked: window.__blocked || []})")

    def text(self) -> str:
        try:
            return self.evaluate("document.body ? document.body.innerText : ''") or ""
        except CdpError:
            return ""

    def screenshot(self, path: str) -> None:
        data = self.send("Page.captureScreenshot", {"format": "png"})["data"]
        with open(path, "wb") as f:
            f.write(base64.b64decode(data))

    def click_text(self, text: str, selector: str = "button, a, [role=button], [role=tab], [role=menuitem]", timeout: float = WAIT) -> None:
        """A mouse press on the first visible element that matches `selector` and whose own label is `text` (exact, after trimming)."""
        find = ("(want) => { const nodes = [...document.querySelectorAll(%s)].filter(n => n.getClientRects().length);"
                "return nodes.find(n => (n.innerText || n.getAttribute('aria-label') || '').trim() === want)"
                " || nodes.find(n => (n.getAttribute('aria-label') || '').trim() === want); }") % json.dumps(selector)
        self._press("(%s)(%s)" % (find, json.dumps(text)), timeout, f"a control labelled {text!r}")

    def click(self, selector: str, timeout: float = WAIT) -> None:
        """A mouse press on the first visible element that matches."""
        self._press("[...document.querySelectorAll(%s)].find(n => n.getClientRects().length)" % json.dumps(selector), timeout, f"an element {selector}")

    def _press(self, element: str, timeout: float, what: str) -> None:
        """Wait until the element is there and nothing covers its middle, then move, press and release the mouse there, until the document
        gets a click from it or the time is up."""
        end = time.monotonic() + timeout
        missed = f"{what} (missing, covered by another element, or the press made no click)"
        while True:
            x, y = self.wait_for("(() => { const n = %s; return n ? (%s)(n) : null; })()" % (element, POINT), max(0.1, end - time.monotonic()), what=missed)
            before = self.evaluate("window.__clicks")
            for kind in ("mouseMoved", "mousePressed", "mouseReleased"):
                self.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "buttons": 1 if kind == "mousePressed" else 0,
                                                       "clickCount": 1})
            # the page may draw the element again between the press and the release; the browser then makes no click of the two: press again
            if self.evaluate("window.__clicks") != before:
                return
            if time.monotonic() >= end:
                raise AssertionError(f"timed out after {timeout} s waiting for {missed}; the page shows: {self.text()[:1500]!r}")
            time.sleep(0.1)

    def posted(self, ending: str) -> list:
        """The bodies, read as JSON, of the POST requests the page made to an address that ends with `ending`."""
        sent = self.evaluate("window.__sent.filter(r => r.method === 'POST' && r.url.endsWith(%s)).map(r => r.body)" % json.dumps(ending))
        return [json.loads(body) if body else {} for body in sent]

    def type_into(self, selector: str, text: str) -> None:
        self.wait_for(f"!!document.querySelector({json.dumps(selector)})", what=f"the field {selector}")
        self.evaluate(f"document.querySelector({json.dumps(selector)}).focus()")
        self.send("Input.insertText", {"text": text})

    def press(self, key: str, code: str | None = None, vk: int = 0) -> None:
        for kind in ("keyDown", "keyUp"):
            self.send("Input.dispatchKeyEvent", {"type": kind, "key": key, "code": code or key, "windowsVirtualKeyCode": vk,
                                                 **({"text": "\r"} if key == "Enter" and kind == "keyDown" else {})})


@contextlib.contextmanager
def live_service(ops_module, project_path: str, *, dispatch_every=None):
    """The real service, on a real socket of 127.0.0.1, serving the real `interface/` folder over `ops_module`. Yields
    (base url, token). The jobs the service started are ended when the block ends."""
    import standin_tree as st
    svc = st.load("service")
    out, token_file = io.StringIO(), os.path.join(tempfile.mkdtemp(prefix="wb-e2e-token-"), "token")
    holder, ready, stop, logs = {}, threading.Event(), threading.Event(), []

    def on_ready(service):
        holder["service"] = service
        ready.set()

    def run():
        holder["code"] = svc.serve([project_path], port=0, poll_every=0, dispatch_every=dispatch_every, token_file=token_file,
                                   ops_module=ops_module, stop=stop, ready=on_ready, out=out, log=logs.append)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    try:
        assert ready.wait(WAIT), f"the service did not start: {logs}"
        service = holder["service"]
        yield f"http://127.0.0.1:{service.port}", service.token
    finally:
        stop.set()
        thread.join(60)
        shutil.rmtree(os.path.dirname(token_file), ignore_errors=True)


def fetch(url: str, token: str | None = None) -> bytes:
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"} if token else {})
    with urllib.request.urlopen(request, timeout=10) as reply:
        return reply.read()
