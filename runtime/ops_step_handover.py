#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The `handover` service of a step kind (package PB29): `HandOvers`, what `prepare-week` (runtime/step_prepare_week.py) asks to write the hand-over records of a week
published by hand and to name the posts of earlier weeks that were missed or never marked. Split from runtime/ops_step_seams.py (size budget), which hands it its error
class and puts it in `services()`.

The service has three public methods and no others. Each is for a running `prepare-week` task and writes only the data folder's hand-over records of that task's own week:

  plan(task_id, platform, mode, lead_minutes, account_kind, posts)   one `waiting` record for each post, with the image `attach-image` recorded for that post (its path and
                     its sha256) or why there is none; a record already sent or marked is kept. Answers {"planned", "kept", "chats", "images"}
  earlier(platform, now)   the records of the platform that were missed, or were handed over and never marked, and not yet listed in a summary
  listed(ids)        sets `listed` on those records

It sends nothing, publishes nothing, opens no decision and schedules nothing: the hand-over goes from the messaging bridge's own tick (runtime/messaging_handover.py).

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import handover_record  # noqa: E402
import manual_document  # noqa: E402
import operations  # noqa: E402
import ops_step_week  # noqa: E402
import publish_document  # noqa: E402

HANDOVER_PARENT_KIND = ops_step_week.WEEK_PARENT_KIND      # runtime/step_prepare_week.py's kind (a test holds the two equal)
ATTACH_KIND = ops_step_week.ATTACH_KIND
EFFECT_KIND = "effect:" + publish_document.WORD      # the decision kind of a post's approval: the grant `approve-effect-publish`
POSTS_MAX = 14
HEX64 = re.compile(r"[0-9a-f]{64}")


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


class HandOvers:
    """The hand-over records of a week (package PB29): see the module's docstring."""

    def __init__(self, ctx: dict, error):
        self._ctx, self._error = ctx, error

    def _caller(self, task_id) -> dict:
        store, conn = self._ctx["store"], self._ctx["conn"]
        if not isinstance(task_id, int) or isinstance(task_id, bool):
            raise self._error("refused")
        try:
            row = store.task_get(conn, task_id)
        except store.StoreError:
            raise self._error("refused") from None
        if row.get("step_kind") != HANDOVER_PARENT_KIND or row.get("state") != "running" or row.get("parent_id") is None:
            raise self._error("refused")
        return row

    def _attached(self, request_id: int) -> dict:
        """{(content path, image path): sha256} of the images the `attach-image` tasks of the request that are done attached, only entries with a hash."""
        store, conn = self._ctx["store"], self._ctx["conn"]
        out = {}
        for row in store.tasks_list(conn, request_id):
            if row.get("parent_id") != request_id or row.get("step_kind") != ATTACH_KIND or row.get("state") != "done":
                continue
            try:
                attached = row["step_state"]["steps"]["attach"]["result"]["attached"]
            except (KeyError, TypeError):
                continue
            for entry in attached if isinstance(attached, list) else []:
                if isinstance(entry, dict) and isinstance(entry.get("post"), str) and isinstance(entry.get("image"), str) and isinstance(entry.get("sha256"), str) \
                        and HEX64.fullmatch(entry["sha256"]):
                    out[(entry["post"], entry["image"])] = entry["sha256"]
                    out.setdefault((entry["post"], None), entry["image"])      # the one image attached to that post
        return out

    def _chats(self) -> int:
        """How many senders the project lists (every platform) may approve a post's effect: the senders a hand-over can go to."""
        cfg, count = self._ctx["cfg"], 0
        for platform, listed in sorted(((cfg.get("messaging") or {}).get("senders") or {}).items()):
            for ident in listed if isinstance(listed, list) else []:
                if operations.refusal("approve", "messaging", cfg.get("channels") or {}, EFFECT_KIND, sender=f"{platform}:{ident}") is None:
                    count += 1
        return count

    def plan(self, task_id: int, platform: str, mode: str, lead_minutes: int, account_kind, posts: list) -> dict:
        """Write one `waiting` hand-over record for each of `posts` ({"content", "slot", "image"}: the content file's path, its slot and its `- Image:` path or None) and
        answer {"planned", "kept", "chats", "images": {content: "ok" | "not_attached" | "other_image" | None}}. A record that is already sent, missed or marked is kept."""
        caller = self._caller(task_id)
        if mode not in manual_document.MODES or not isinstance(platform, str) or not publish_document.PLATFORM.fullmatch(platform) or not isinstance(posts, list) \
                or len(posts) > POSTS_MAX:
            raise self._error("refused")
        try:
            lead = manual_document.lead_minutes(lead_minutes)
            kind = manual_document.account_kind(account_kind) if account_kind is not None else None
        except ValueError:
            raise self._error("refused") from None
        attached, data_dir = self._attached(caller["parent_id"]), self._ctx["cfg"]["data_dir"]
        planned, kept, images = 0, 0, {}
        for post in posts:
            content, slot, image = (post.get("content"), post.get("slot"), post.get("image")) if isinstance(post, dict) else (None, None, None)
            found = publish_document.CONTENT_PATH.fullmatch(content) if isinstance(content, str) else None
            if not found or not isinstance(slot, str) or (image is not None and not isinstance(image, str)):
                raise self._error("refused")
            key, problem, held = found.group("key"), None, None
            if image is not None:
                if (content, image) in attached:
                    held = {"source": image, "sha256": attached[(content, image)]}
                    images[content] = "ok"
                else:
                    problem = "other_image" if (content, None) in attached else "not_attached"
                    images[content] = problem
            else:
                images[content] = None
            before = handover_record.read(data_dir, platform, key)
            if before is not None and before["state"] != "waiting":
                kept += 1
                continue
            try:
                handover_record.write(data_dir, {
                    "version": manual_document.VERSION, "id": manual_document.handover_id(platform, key), "platform": platform, "key": key, "content": content,
                    "task": task_id, "mode": mode, "account_kind": kind, "slot": slot, "lead_minutes": lead, "due_at": manual_document.due_at(slot, lead), "image": held,
                    "image_problem": problem, "state": "waiting", "sent_at": None, "late": False, "sent_to": [], "reminded_at": None, "address": None,
                    "marked_at": None, "listed": False})
            except (ValueError, OSError):
                raise self._error("handover_refused") from None
            planned += 1
        return {"planned": planned, "kept": kept, "chats": self._chats(), "images": images}

    def earlier(self, task_id: int, platform: str, now=None) -> list:
        """[{"id", "key", "slot", "status"}] of the platform's records that were missed or never marked and are not listed yet, oldest first, at most EARLIER_MAX."""
        self._caller(task_id)
        if not isinstance(platform, str) or not publish_document.PLATFORM.fullmatch(platform):
            raise self._error("refused")
        moment, out = now or _now(), []
        for record in handover_record.records(self._ctx["cfg"]["data_dir"], platform):
            status = manual_document.earlier_status(record, moment)
            if status is not None:
                out.append({"id": record["id"], "key": record["key"], "slot": record["slot"], "status": status})
        out.sort(key=lambda e: (manual_document._time(e["slot"]), e["id"]))
        return out[:manual_document.EARLIER_MAX]

    def listed(self, task_id: int, ids: list) -> int:
        """Set `listed` on the records named by `ids`; returns how many were set."""
        self._caller(task_id)
        data_dir, done = self._ctx["cfg"]["data_dir"], 0
        for value in ids if isinstance(ids, list) else []:
            try:
                platform, key = manual_document.parse_id(value)
            except ValueError:
                continue
            record = handover_record.read(data_dir, platform, key)
            if record is not None and not record["listed"]:
                try:
                    handover_record.write(data_dir, {**record, "listed": True})
                except (ValueError, OSError):
                    raise self._error("handover_refused") from None
                done += 1
        return done


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
