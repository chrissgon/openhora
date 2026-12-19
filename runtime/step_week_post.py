#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The step kind `week-post`: one post of a week, added by `prepare-week` (runtime/step_prepare_week.py) to the same request (package PB22, REQ-28). It is
`publish-post` (runtime/step_publish_post.py) with the dispatcher allowed to start it: its executor and its gate are `publish-post`'s own functions, so a
post of a week is prepared exactly as a single post is. It is started by the dispatcher on its own. It only reads, asks the publisher's check and dry run,
writes its effect document and opens one `effect` decision whose hash is the hash of that document. It publishes nothing: the approval of that decision's
exact hash schedules the post (package PB18), and nothing else does.

Arguments: {"post": "docs/marketing/content/<name>.md", "platform": "<platform>"}, as `publish-post`'s.

Why it may be unattended although its gate's word resolves a provider (decision of PB22, narrowing limit L30 for this one kind): what the dispatcher
starts is the preparation, which reads and dry-runs and opens a decision; the effect of the decision is run only by runtime/ops_step_effects.py, on the
approval of the hash. The exception is bound by this kind's name and by the identity of the two functions (runtime/tests/test_steps_gate.py).

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import publish_document  # noqa: E402
import step_publish_post  # noqa: E402  (the same module object that load_builtin imported: one registration of publish-post)
import steps  # noqa: E402

NAME = "week-post"

KIND = steps.register(steps.Kind(
    name=NAME,
    order=("prepare", step_publish_post.GATE_STEP),
    executors={"prepare": step_publish_post.prepare_post},
    gates={step_publish_post.GATE_STEP: steps.Gate(word=publish_document.WORD, open=step_publish_post.open_post, redo="prepare")},
    footprint=lambda args: (),
    check=step_publish_post.check,
    unattended=True,
))


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
