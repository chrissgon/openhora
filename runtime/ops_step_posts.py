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

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import effects  # noqa: E402
import publish_payload  # noqa: E402

FIELDS = ("idempotency_key", "post_url", "published_at")
NOT_CONFIGURED = "not_configured"      # the code of a service error that says no publisher resolves for the platform (runtime/ops_step_seams.py StepServiceError)


def unasked(resolve, cls: str, root: str, platform: str, error: Exception, timeout: int) -> bool:
    """Whether the `--check` that ended in `error` could not ask the publisher at all (#1695): it gave no answer in time, or its program cannot start
    (providers/resolve.py `starts`). The reason's text is never read: a launcher ends with the same exit codes as a program's own refusal."""
    if getattr(error.__cause__, "kind", None) == "timeout":
        return True
    try:
        path = resolve.resolve(cls, root=root)["path"]
        env = publish_payload.environment(resolve, platform)
    except (resolve.UnknownClass, resolve.Unresolved, effects.EffectError):
        return False
    return not resolve.starts(path, env=env, timeout=timeout)


class PublishedPosts:
    """The provider's read-only verb `posts --platform <p> --since <iso>`, and (PB29) the posts published by hand, which the data folder's ledger holds. Nothing is
    published, scheduled or sent; no credential is read by this class. A platform no publisher serves has no provider part and no call; the posts published by hand are
    listed beside the provider's, each with `by_hand` true, and a key the provider also lists is not doubled."""

    def __init__(self, call, provider=None, hand=None):
        self._call = call      # call(platform, verb, args) -> dict; a failure is the caller's StepServiceError
        self._provider = provider      # provider(platform) -> the implementation; a service error with the code `not_configured` when nothing resolves
        self._hand = hand      # hand(platform, since) -> [{"idempotency_key", "post_url", "published_at", "by_hand": True}] from the ledger of posts published by hand

    def posts(self, platform: str, since: str) -> dict:
        """{"posts": [{"idempotency_key", "post_url", "published_at"}], "undated": [keys]}, as the provider answered, with every entry that is not
        three strings dropped, then the posts published by hand ({..., "by_hand": True}) whose key the provider does not list."""
        answer = {"posts": [], "undated": []}
        try:
            if self._provider is not None:
                self._provider(platform)
            answer = self._call(platform, "posts", ["--platform", platform, "--since", since])
        except Exception as e:      # a service error carries a closed `code`; only `not_configured` (no publisher for this platform) is met with an empty provider part
            if self._provider is None or getattr(e, "code", "") != NOT_CONFIGURED:
                raise
            answer = {"posts": [], "undated": []}
        kept = [p for p in (answer.get("posts") or []) if isinstance(p, dict) and all(isinstance(p.get(k), str) for k in FIELDS)]
        posts = [{k: p[k] for k in FIELDS} for p in kept]
        if self._hand is not None:
            listed = {p["idempotency_key"] for p in posts}
            posts += [{**{k: p[k] for k in FIELDS}, "by_hand": True} for p in self._hand(platform, since) if p["idempotency_key"] not in listed]
        return {"posts": posts, "undated": [k for k in (answer.get("undated") or []) if isinstance(k, str)]}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
