"""A size is said on the page as the runtime says it (CW6b): `byteSize` of `interface/js/format.js` gives what `phrases.size` of `runtime/phrases.py` gives, for the same numbers,
limits included, and every place of the page that says a size asks it.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_sizes.py
"""
from __future__ import annotations

import json
import random
import re

import pytest

import standin_tree as st
from interface_kit import INTERFACE, needs_node, run_lobby_node as run_node

drop, media, phrases, sources = st.load("drop"), st.load("media"), st.load("phrases"), st.load("sources")

#: Each unit's edges, the halves of a tenth (where the two languages round differently), the limits the page says, and numbers drawn with a fixed seed.
NUMBERS = sorted({0, 1, 2, 812, 999, 1000, 1001, 1049, 1050, 1150, 1250, 1350, 3500, 999949, 999950, 999999, 1000000, 1048576, 1050000, 1250000, 25 * 1000 ** 2,
                  drop.MAX_BYTES, 999999999, 10 ** 9, 1050000000, media.MEDIA_MAX_BYTES, 8 << 30}
                 | {k * 50 for k in range(20, 220)} | {random.Random(seed).randrange(1, 10 ** (3 + seed % 8)) for seed in range(300)})

SAID = r"""
import { byteSize } from "@JS@/format.js";
import * as places from "@JS@/app/models/places.js";
import * as longform from "@JS@/app/models/longform.js";
import * as held from "@JS@/longform/lobby-attachments.js";
import * as video from "@JS@/longform/lobby-video-model.js";
import { draftLine } from "@JS@/longform/lobby-captions-model.js";
import { HAND_OVER } from "@JS@/app/models/card.js";
const NS = @NS@;
const each = (f) => NS.map((n) => f(n));
console.log(JSON.stringify({
  said: each((n) => byteSize(n)), limits: each((n) => byteSize(n, true)),
  places: each((n) => places.sizeWords(n)), longform: each((n) => longform.sizeWords(n)), held: each((n) => held.sizeWords(n)), video: each((n) => video.sizeWords(n)),
  draft: each((n) => draftLine({ size: n })),
  asLimit: [places.sizeWords, video.sizeWords].map((f) => each((n) => f(n, true))),
  handOver: HAND_OVER, recording: video.fileProblem({ size: video.MAX_BYTES + 1 }), max: video.MAX_BYTES,
  plan: places.addPlan({ files: [{ name: "a.pdf", size: 26214401 }], cap: 26214400 })[0].refused,
}));
"""


@needs_node
def test_every_place_of_the_page_says_a_size_as_the_runtime_does(tmp_path):
    out = run_node(tmp_path, SAID.replace("@NS@", json.dumps(NUMBERS)))
    said = [phrases.size(n) for n in NUMBERS]
    limits = [phrases.size(n, limit=True) for n in NUMBERS]
    assert out["said"] == said
    assert out["limits"] == limits
    for name in ("places", "longform", "held", "video"):
        assert out[name] == said, name
    assert out["draft"] == [s if n > 0 else "" for n, s in zip(NUMBERS, said)]
    assert out["asLimit"] == [limits] * 2


@needs_node
def test_the_limits_the_page_says_are_the_runtimes_own_rounded_down_and_unchanged(tmp_path):
    out = run_node(tmp_path, SAID.replace("@NS@", "[]"))
    assert out["handOver"] == {"maxBytes": drop.MAX_BYTES, "limit": phrases.size(drop.MAX_BYTES, limit=True)}
    assert out["max"] == media.MEDIA_MAX_BYTES
    assert out["recording"] == f"A recording is at most {phrases.size(media.MEDIA_MAX_BYTES, limit=True)}."
    assert out["plan"] == f"a.pdf is larger than {phrases.size(26214400, limit=True)}."


@needs_node
def test_the_pages_caps_of_a_recording_and_of_a_source_file_are_the_runtimes(tmp_path):
    out = run_node(tmp_path, 'import { RECORDING_MAX_BYTES, SOURCE_MAX_BYTES } from "@JS@/format.js"; console.log(JSON.stringify([RECORDING_MAX_BYTES, SOURCE_MAX_BYTES]));')
    assert out == [media.MEDIA_MAX_BYTES, sources.ORIGINAL_CAP]


def test_no_text_of_the_page_or_of_the_demo_says_a_binary_unit():
    """Comments are left out: what a person reads is what stands in a string."""
    found = []
    for root in (INTERFACE / "js", INTERFACE / "demo"):
        for path in sorted(root.rglob("*.js")):
            if "vendor" in path.parts:
                continue
            code = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
            code = re.sub(r"(^|\s)//.*$", r"\1", code, flags=re.M)
            found += [f"{path.relative_to(INTERFACE)}: {line.strip()[:120]}" for line in code.splitlines() if re.search(r"\b[KMG]iB\b", line)]
    assert found == []
