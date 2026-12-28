"""What the tests that drive a real browser share: find one as browser.mjs does, and run a script with it."""
from __future__ import annotations

import os
import shutil

MAC_APPS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]
NAMES = ["chromium", "chromium-browser", "google-chrome", "google-chrome-stable"]
NODE = shutil.which("node")
BROWSER = next((p for p in [shutil.which(os.environ.get("CHROME_BIN") or "") if os.environ.get("CHROME_BIN") else None,
                            *(shutil.which(n) for n in NAMES), *MAC_APPS]
                if p and os.access(p, os.X_OK)), None)
