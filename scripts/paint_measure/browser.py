"""What the zoom measure and the browser checks share (CITY-LOOK 7.3): the pinned Playwright, a static server on a free 127.0.0.1 port, the three views, and the copy of a
built demo with the injection that lets a page reach the world.

Browsers run only through `uv run --with playwright==1.63.0` (the pin; never an unpinned package, and nothing is downloaded: the pinned release's Chromium headless shell
is already cached on the machine, and a missing one is an error, not a download). A server and a browser started here are stopped by the context manager that started them.
"""
from __future__ import annotations

import contextlib
import functools
import http.server
import os
import re
import shutil
import sys
import threading
from pathlib import Path

PLAYWRIGHT = "playwright==1.63.0"
HERE = Path(__file__).resolve().parent
HOOKS = HERE / "hooks.js"

#: The views of the profiler's report: the desk at two pixel ratios, and the phone.
CONFIGS = {
    "desk1": {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 1},
    "desk2": {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2},
    "phone": {"viewport": {"width": 390, "height": 760}, "device_scale_factor": 3, "is_mobile": True, "has_touch": True},
}

#: Where the injection goes (7.3): the line after the statement that makes the world inside `mountWith`, in the copy's `js/app/mount/world.js`.
WORLD_FILE = Path("js") / "app" / "mount" / "world.js"
ANCHOR = re.compile(r"^([ \t]*)world = createWorld\(.*\);[ \t]*$", re.MULTILINE)
INJECTED = "globalThis.__wbWorld = world; globalThis.__wbPaint = paintOf();"


class AnchorError(Exception):
    """The injection point is not in the file exactly once."""


def inject(text: str) -> str:
    """`text` with the injected line after the one `world = createWorld(...)` statement. Raises `AnchorError` unless that statement is found exactly once."""
    found = ANCHOR.findall(text)
    if len(found) != 1:
        raise AnchorError(f"the anchor `world = createWorld(...);` is in js/app/mount/world.js {len(found)} times, not once")
    if INJECTED in text:
        raise AnchorError("the file already holds the injected line")
    return ANCHOR.sub(lambda m: f"{m.group(0)}\n{m.group(1)}{INJECTED}", text, count=1)


def prepared_copy(demo: Path, into: Path) -> Path:
    """Copy a built demo into `into/demo` and inject the globals into the copy (the built demo and the repository are never patched). Returns the copy."""
    copy = into / "demo"
    if copy.exists():
        shutil.rmtree(copy)
    shutil.copytree(demo, copy)
    target = copy / WORLD_FILE
    target.write_text(inject(target.read_text(encoding="utf-8")), encoding="utf-8")
    return copy


def playwright_command(script: Path, *args: str) -> list[str]:
    """The command that runs `script` with the pinned Playwright."""
    return ["uv", "run", "--with", PLAYWRIGHT, "python3", str(script), *args]


def ensure_playwright() -> None:
    """Re-run the current script under `uv run --with playwright==1.63.0` when Playwright is not importable here."""
    try:
        import playwright  # noqa: F401
        return
    except ImportError:
        pass
    os.execvp("uv", playwright_command(Path(sys.argv[0]).resolve(), *sys.argv[1:]))


class _Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".mjs": "text/javascript"}

    def log_message(self, *args):  # silence
        pass


class _Server(http.server.ThreadingHTTPServer):
    request_queue_size = 512        # the page asks for hundreds of modules at once; the default queue of 5 resets connections
    daemon_threads = True


@contextlib.contextmanager
def serve(root: Path):
    """Serve `root` as static files on a free 127.0.0.1 port; yields the port and stops the server on exit."""
    server = _Server(("127.0.0.1", 0), functools.partial(_Handler, directory=str(root)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@contextlib.contextmanager
def browser():
    """A Chromium headless shell of the pinned Playwright; yields (playwright, browser) and closes both on exit. `WB_CHROME` may name another executable."""
    from playwright.sync_api import sync_playwright

    pw = sync_playwright().start()
    try:
        exe = os.environ.get("WB_CHROME")
        b = pw.chromium.launch(executable_path=exe) if exe else pw.chromium.launch()
        try:
            yield pw, b
        finally:
            b.close()
    finally:
        pw.stop()


def new_context(b, cfg: str):
    """A page context of one view with the recorder's init script and reduced motion off."""
    ctx = b.new_context(reduced_motion="no-preference", **CONFIGS[cfg])
    ctx.add_init_script(path=str(HOOKS))
    return ctx


def open_demo(ctx, port: int):
    """Open the demo and take the autopilot over with a key press, on whatever screen the demo's tour has reached. Returns the page."""
    import time

    pg = ctx.new_page()
    pg.goto(f"http://127.0.0.1:{port}/index.html")
    time.sleep(1.5)
    pg.keyboard.press("Shift")
    time.sleep(0.3)
    return pg


def pixel(pg, x: float, y: float) -> list[int]:
    """The red, green and blue the page shows at a point (CSS px): a screenshot of that pixel, decoded in the page."""
    import base64

    shot = base64.b64encode(pg.screenshot(clip={"x": int(x), "y": int(y), "width": 1, "height": 1})).decode()
    return pg.evaluate("""async (b64) => {
      const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
      const bitmap = await createImageBitmap(new Blob([bytes], { type: "image/png" }));
      const c = document.createElement("canvas"); c.width = c.height = 1;
      const g = c.getContext("2d"); g.drawImage(bitmap, 0, 0, 1, 1);
      return [...g.getImageData(0, 0, 1, 1).data].slice(0, 3);
    }""", shot)


def open_city(ctx, port: int):
    """`open_demo`, then go to the city and wait for the first tiles. Returns the page."""
    pg = open_demo(ctx, port)
    pg.evaluate("location.hash = '#/city'")
    pg.wait_for_function("() => globalThis.__wbWorld && globalThis.__wbWorld.stats().tiles > 0", timeout=15000)
    return pg
