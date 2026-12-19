#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The `published_posts` service of a step kind (package PB24): `PublishedPosts`, the posts the publisher's ledger records as published for one platform since
a time. Split from runtime/ops_step_seams.py (size budget), which hands it the provider call of its `PublisherReader`.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import sys

FIELDS = ("idempotency_key", "post_url", "published_at")


class PublishedPosts:
    """The provider's read-only verb `posts --platform <p> --since <iso>`. Nothing is published, scheduled or sent; no credential is read by this class."""

    def __init__(self, call):
        self._call = call      # call(platform, verb, args) -> dict; a failure is the caller's StepServiceError

    def posts(self, platform: str, since: str) -> dict:
        """{"posts": [{"idempotency_key", "post_url", "published_at"}], "undated": [keys]}, as the provider answered, with every entry that is not
        three strings dropped."""
        answer = self._call(platform, "posts", ["--platform", platform, "--since", since])
        kept = [p for p in (answer.get("posts") or []) if isinstance(p, dict) and all(isinstance(p.get(k), str) for k in FIELDS)]
        return {"posts": [{k: p[k] for k in FIELDS} for p in kept], "undated": [k for k in (answer.get("undated") or []) if isinstance(k, str)]}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
