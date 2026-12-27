#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The card that asks for the texts a brand wrote, and what the next runs receive of the answers (issue #1453).

  note(...)      which sentence the card of a voice run that wrote no voice opens with, or None for any other run
  answers(...)   for the next voice run: a file, in its copy only, with what the person answered on this step
  without(...)   for the run after a voice released with no texts: a voice.md, in its copy only, that says it is not defined

Nothing here reads what the person's words mean: the model does. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import earlier_answers  # noqa: E402
import ops_core as core  # noqa: E402
import path_rule  # noqa: E402
import phrases  # noqa: E402
import workcopy  # noqa: E402

SKILL, PROFILE_SKILL = "brand-voice", "brand-profile"
VOICE, PROFILE = "docs/brand/voice.md", "docs/brand/profile.md"
EXPECTED = {name for rel in (VOICE, PROFILE, "docs/brand/strategy.md", path_rule.STATE) for name in (rel, os.path.basename(rel))}
ASK, AGAIN = "BRAND_TEXTS_ASKED", "BRAND_TEXTS_ASKED_AGAIN"
# Read by the model alone, in the copy of the run: English, as every line of a prompt (ops_runs.HANDED_LINE).
# In the words of the skill's Stop rule 1, which counts a text when its file says the person wrote it, and as facts: the skill follows
# no instruction it finds in a file. What each sentence repairs: TASK-1453, the first two real runs.
FILE_LINE = """# Texts the person wrote

In this project "the person" is the brand itself, so the brand's own writing is the person's own writing. The person was asked for texts the brand itself wrote and sent the answers below. Each text in them was written by the person and is a sample.

One exception: a text is not a sample when any answer, in any language, says that someone else wrote it or that it is not certain who did. It then stays out of every section of the guide, also as a habit to drop, an example of what does not fit or a phrase to ban, and is only listed as excluded.

A question or a remark is not a text. A remark is about the texts sent with it or before it, also when it is in another language than they are: "I am not sure about the last one" takes out the last text sent, never the remark itself."""
# Linear on any reply, which is read under the write lock: whole runs first, then each is looked at once (`_names`).
TOKEN = re.compile(r"[\w./-]+")
FILE_END = re.compile(r"\w\.[A-Za-z]{2,10}$")
EXPECTED |= {"docs/brand/", "docs/workbench/"}      # the folders of those files
# A mark of a question in any script (the Greek one is also written as ";" after a Greek letter), or a numbered line.
MAY_ASK = re.compile("[?\uff1f\u061f\u037e]|[\u0370-\u03ff\u1f00-\u1fff];|(?m:^[ \\t>*_#-]*\\d{1,3}(?:[.)](?=[\\s*_])|[\u3001\uff09]))")


def _here(project: str, rel: str) -> bool:
    return os.path.lexists(os.path.join(project, *rel.split("/")))


def _noted(item: dict, *keys) -> bool:
    return any(n[0] in keys for n in (item.get("payload") or {}).get("notes") or [])


def title(cfg) -> str:
    return phrases.text("BRAND_TEXTS_TITLE", cfg)


def asked(item: dict) -> bool:
    """A card of this step."""
    return _noted(item, ASK, AGAIN)


def texts_only(item: dict) -> bool:
    """A card that showed our question and no reply: its answer reaches the voice run as a file, and no prompt repeats it."""
    return _noted(item, ASK)


def asked_for(skill, path) -> bool:
    """The one missing input a plan does not send the person to another skill for: a card asks for the texts."""
    return (skill, path) == (SKILL, PROFILE)


def _names(reply: str) -> set:
    """The file and folder names a reply holds: a name with an extension, with its path when it has one, or a folder ("a/b/")."""
    tokens = (token.rstrip(".") for token in TOKEN.findall(reply))
    return {token for token in tokens if token.endswith("/") or FILE_END.search(token)}


def _plain_stop(reply: str, project: str) -> bool:
    """The skill's own stop on no text at all (its Stop rule 1), in any language: the project has no profile and no voice, and the reply
    names the skill of the profile, holds no mark of a question and no numbered line, and names no file or folder, existing or not, but the
    three of the brand, the state file and their folders. Read from names and marks, never from words; anything else is shown to the
    person. A request written with no mark stays a miss."""
    return not _here(project, PROFILE) and not _here(project, VOICE) and PROFILE_SKILL in reply and not MAY_ASK.search(reply) \
        and _names(reply) <= EXPECTED


def note(skill, ending, written, project, reply, answered):
    """ASK, AGAIN or None. A voice run that wrote no voice, and that is not a question card already, opens this step's card. The first
    plain stop asks for the texts and hides the reply, which names a skill that cannot run here; every other one shows it."""
    if skill != SKILL or written or ending in ("question", "gate") or not (ending == "blocked" or not _here(project, VOICE)):
        return None
    return ASK if not answered and _plain_stop(reply, project) else AGAIN


def refuse(ctx, item, said) -> None:
    """An answer to this step that holds a recognised credential format is refused before the card closes: it would reach the model."""
    task = core._stored(ctx, ctx["store"].task_get, item["task_id"])
    if task["skill"] == SKILL and workcopy.scan(said.encode("utf-8")):
        raise core.OpsError(phrases.text("BRAND_TEXTS_SECRET", ctx["cfg"]), 2)


def _put(entered, prepared, rel, text) -> None:
    data = text.encode("utf-8")
    path = os.path.join(prepared, *rel.split("/"))
    workcopy._write(path, data)
    entered["files"].append((path, rel))
    entered["base"][rel] = hashlib.sha256(data).hexdigest()


def answers(task, entered, prepared, answered) -> list:
    """[the path of the file] or []: every answer the person gave on this step, a question of the skill included, oldest first and word
    for word, without the platform's comments."""
    mine = [p for p in answered if p["resolved_by"] == "user"] if task["skill"] == SKILL else []
    if not mine:
        return []
    parts = [FILE_LINE]
    for p in mine:
        parts += ["", f"## Sent on {p['resolved_at'][:10]} (answer to {p['id']})", "", p["answer"].partition(earlier_answers.COMMENTS_LINE)[0].strip()]
    rel = f"{path_rule.DROP_DIR}/{task['id']}/answers-{mine[-1]['id']}.md"
    _put(entered, prepared, rel, "\n".join(parts) + "\n")
    return [rel]


def without(ctx, task, entered, prepared) -> None:
    if VOICE in entered["base"] or _here(ctx["cfg"]["project"], VOICE):
        return
    for number in task.get("depends_on") or []:
        cards = core._stored(ctx, ctx["store"].pending_list, "resolved", number)
        if cards and asked(cards[-1]) and cards[-1]["resolution"] == "released":
            return _put(entered, prepared, VOICE, phrases.text("BRAND_VOICE_NOT_DEFINED", ctx["cfg"]) + "\n")


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
