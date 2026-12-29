#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The effect kind of the pull-request skill: one commit made by the code provider, then the pull request opened.

A kind is a module of runtime/ with these names, and a row of the registry runtime/effects.py KINDS (the key is the
side-effect word the skill's manifest names in its gate, gate.effect). The approval path of runtime/ops.py calls them
and knows nothing else of the kind:

    PROVIDER_CLASS                       the class of provider that executes it (found through providers/resolve.py)
    refusal(cfg, current)                why a task of this kind cannot start, or None
    prompt_note(cfg, current)            optional: the lines of the run's prompt that say what the platform will do with the change
    head(cfg, task)                      the head branch the runtime names for the task
    prepare(current, copy, root, cfg, task, message)   puts the work copy in the form the skill was measured in
    parse(payload_text)                  the fields of the payload the skill showed at its gate, or None
    mismatch(parsed, cfg, task)          why the payload disagrees with the configuration, or cannot be shown whole, with its phrase, or None:
                                         asked before the effect document is made, and never of a stored one
    document(effect, cfg, request, payload, changeset, task, payload_file_sha256)   the effect document; it holds that hash
                                         as payload_file_sha256, which the approval compares with the payload file (GATE)
    body(doc, sha256)                    what the person reads before approving
    title(doc), describe(doc)            the pending decision's title; one line that says what is approved
    summary(doc)                         what the pending decision's payload records of the effect
    unconfigured(cfg)                    why the configuration cannot carry the effect, or None
    verify(doc, changeset, facts, protected)   before execution: nothing moved since the gate
    execute(doc, changeset_dir, work_dir, provider, key_prefix, run=None)   the effect, by code

Usage (a library): python3 runtime/effect_pull_request.py --help

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import changeset as changesets  # noqa: E402  (the same folder)
import effects  # noqa: E402
import hidden_text  # noqa: E402  (the characters nobody can see)
import operations  # noqa: E402  (the table of operations: the one place that spells the terminal's command)
import phrases  # noqa: E402
from reply_marks import LIST_MARK, MARKS, label  # noqa: E402

PROVIDER_CLASS = "integration:vcs"
DOCS_LISTED = 50      # lines of files under docs/ a prompt lists
GATE = True  # a skill's confirmation gate can name its word (runtime/effects.py)
POLICY = False  # a gate kind: the person approves its exact content, never a standing approval (runtime/effects.py)
APPROVAL_GROUP = "approve-effect-create"      # POL-1: the group a project's policy grants; until a card shows the change itself, on_cards keeps it from approving anything


def on_cards(doc) -> bool:
    """False: the card of a pull request shows the title, the body, the paths and each file's hash, not the code the hash covers, and approving
    code that was not seen is not approving the whole text. The grant `approve-effect-create` exists for the package that makes a card show
    the change; until then no pull request is approved from a messaging app, whatever the configuration lists."""
    return False
FENCE = re.compile(r"^\s*(```|~~~)")
BASE_HEAD = re.compile("^" + label("Base ← head") + r"[*`]*(?P<base>[^\s*`]+)[*`]*\s*←\s*[*`]*(?P<head>[^\s*`]+)[*`]*\s*$")
REPOSITORY, COMMITS, TITLE, BODY = (re.compile("^" + label(word)) for word in ("Repository", "Commits", "Title", "Body"))
STARTS = (("Base ← head:", re.compile("^" + label("Base ← head"))), ("Title:", TITLE), ("Body:", BODY))      # the lines a text must have
EffectError = effects.EffectError
HIDDEN_SAID = {"HIDDEN_CHARACTERS": "REFUSED_PR_HIDDEN", "HIDDEN_CHARACTERS_NEAR": "REFUSED_PR_HIDDEN_NEAR"}


def unconfigured(cfg: dict):
    """Why the configuration cannot carry this effect, or None."""
    return None if cfg.get("code") else "the configuration has no code: no pull request can be opened"


def refusal(cfg: dict, current):
    """Why a task whose skill has this gate cannot start, or None: it needs the configuration's code (the base
    branch) and a change set of its request to show."""
    if not cfg.get("code"):
        return "the configuration has no code (provider, repo, base): a task with a confirmation gate needs it"
    if current is None or not (current.get("files") or current.get("removed")):
        return "there is no change to open a pull request for"
    return None


def prompt_note(cfg: dict, current: dict) -> list:
    """The paragraph of the run's prompt that says what the platform will do with this task's change, and which of its files
    are under docs/: [] when the project's git no longer versions one of them, or cannot say, so that nothing untrue is said."""
    removed = set(current.get("removed") or [])
    docs = sorted(p for p in {f["path"] for f in current.get("files") or []} | removed if p.startswith("docs/"))
    try:
        if set(docs) - set(changesets.versioned_in(cfg["project"], docs)):
            return []
    except (changesets.ChangesetError, OSError, subprocess.SubprocessError):
        return []
    said = ("From the platform, not from the user: this step commits nothing, not even the state file, so list no approval "
            "record. After the user approves, the platform commits exactly the change. The change is closed: change, add and remove no file of the project, "
            "not even to fix what a report asks for. What you change is left out of the pull request. The change's files under docs/ are:")
    if not docs:
        return [said + " none."]
    lines = [f"- {'removed: ' if p in removed else ''}{json.dumps(hidden_text.shown_path(p), ensure_ascii=False)}"      # quoted: a name may read as a sentence
             for p in docs[:DOCS_LISTED]]
    return [said, *lines] + ([f"- and {len(docs) - DOCS_LISTED} more"] if len(docs) > DOCS_LISTED else [])


def head(cfg: dict, task: dict) -> str:
    """The head branch of a request's pull request: <branch_prefix>request-<request id> (choice K10)."""
    return f"{cfg['code']['branch_prefix']}request-{task['parent_id']}"


def prepare(current: dict, copy: str, root: str, cfg: dict, task: dict, message: str) -> None:
    """T23: a skill runs only up to its gate, in the form it was measured in: its branch with one commit on top of
    the base, and no remote."""
    changesets.as_branch(current, copy, root, base=cfg["code"]["base"], head=head(cfg, task), message=message)


def mismatch(parsed: dict, cfg: dict, task: dict):
    """Why the payload disagrees with the configuration, or, when it does not, that its title or its body holds a character nobody can see
    (runtime/hidden_text.py): the person would approve what no card can show. (the reason, the same
    as a phrase: runtime/refusal_note.py), or None when neither. The caller adds the last full stop."""
    if unconfigured(cfg):
        return unconfigured(cfg), ("REFUSED_PR_NOT_SET_UP", {})
    wanted_head = head(cfg, task)
    if (parsed["base"], parsed["head"]) != (cfg["code"]["base"], wanted_head):
        return (f"the payload's base and head ({parsed['base']} ← {parsed['head']}) are not the configuration's "
                f"({cfg['code']['base']} ← {wanted_head})"), ("REFUSED_PR_BRANCHES", {})
    unseen = hidden_text.refusal([parsed["title"], parsed["body"]])
    if unseen is None:
        return None
    said = (HIDDEN_SAID[unseen[0]], unseen[1])      # the skill wrote this text: the person answers the review, and writes nothing themselves
    return phrases.en(said[0]).format(**said[1]).rstrip("."), said


def title(doc: dict) -> str:
    """The title of the pending decision."""
    return phrases.en("PR_CARD_TITLE").format(title=doc['title'])      # said in the person's language when shown (phrases.heading)


def summary(doc: dict) -> dict:
    """What the pending decision's payload records of the effect."""
    return {"repo": doc["repo"], "base": doc["base"], "head": doc["head"]}


def describe(doc: dict) -> str:
    """What is approved, in one line."""
    return f"pull request {doc['head']} into {doc['base']} of {doc['repo']}: {doc['title']}"


def lacks(text: str) -> str:
    """The first line of the form that no line of the text begins, as the person and the next run read it, or "" when each is there."""
    lines = (text or "").replace("\r\n", "\n").split("\n")
    return next((word for word, start in STARTS if not any(start.match(line) for line in lines)), "")


def _alone(start, line: str) -> bool:
    """Whether the line is the label and nothing else."""
    found = start.match(line)
    return bool(found) and not line[found.end():].strip()


def _title(line: str):
    """The title of a `Title:` line, or None for another line. Marks opened before the label and closed at the end of the line (`**Title: ...**`) are not of the title."""
    found = TITLE.match(line)
    if not found:
        return None
    said, opened = line[found.end():].strip(), re.match(rf"[ \t]*{LIST_MARK}({MARKS})Title:(?![*_`])", line)
    marks = opened.group(1)[::-1] if opened else ""
    return said[:-len(marks)].rstrip() if marks and said.endswith(marks) else said


def parse(text: str):
    """{"base", "head", "title", "body"} of a payload in the pull-request skill's form, or None. The
    form, line by line: optionally "Repository: ...", which nothing reads (the configuration names the repository); "Base ← head: <base> ← <head>"; optionally "Commits:" and its "- ..."
    lines; "Title: <title>"; "Body:"; then the body, everything after it. A label may have the marks of runtime/reply_marks.py around it. One leading and
    one trailing code-fence line are dropped. Anything else is None."""
    lines = (text or "").replace("\r\n", "\n").split("\n")
    while lines and lines[-1] == "":
        lines.pop()
    if lines and FENCE.match(lines[0]):
        lines = lines[1:]
    if lines and FENCE.match(lines[-1]):
        lines = lines[:-1]
    if lines and REPOSITORY.match(lines[0]):
        lines = lines[1:]
    if len(lines) < 3:
        return None
    found = BASE_HEAD.match(lines[0])
    if not found:
        return None
    i = 1
    if _alone(COMMITS, lines[i]):
        i += 1
        while i < len(lines) and lines[i].startswith("- ") and _title(lines[i]) is None:
            i += 1
    title = _title(lines[i]) if i + 1 < len(lines) and _alone(BODY, lines[i + 1]) else None
    body = "\n".join(lines[i + 2:])
    if not title or not body.strip():
        return None
    return {"base": found.group("base"), "head": found.group("head"), "title": title,
            "body": body}


def document(effect: str, cfg: dict, request: dict, payload: dict, changeset: dict, task: dict, payload_file_sha256: str) -> dict:
    """The effect document: the exact content the person approves, bound by one hash. repo and base come from the
    project's configuration (cfg["code"]), never from the payload; head is the branch the runtime named
    (<branch_prefix>request-<id>); title and body are the parsed payload's, as the skill showed them; the files and
    the removed paths are the change set's, each file by its hash."""
    code_cfg = cfg["code"]
    return {"effect": effect, "provider": code_cfg["provider"], "repo": code_cfg["repo"],
            "base": code_cfg["base"], "head": head(cfg, task), "title": payload["title"], "body": payload["body"],
            "commit_message": payload["title"] + "\n", "payload_file_sha256": payload_file_sha256,
            "project_commit": changeset["project_commit"], "changeset_sha256": changeset["sha256"],
            "files": [{"path": f["path"], "sha256": f["sha256"], "executable": bool(f["executable"])}
                      for f in sorted(changeset["files"], key=lambda f: f["path"])],
            "removed": sorted(changeset["removed"])}


def _left_open(doc: dict) -> list:
    """The lines that name what the review left open (runtime/review_open.py), [] when it left nothing."""
    found = doc.get("review_left") or {}
    if not found.get("open"):
        return []
    out = [f"Left open by the review ({found['open']}):"]
    for point in found["points"]:
        first = " ".join(part for part in (point["number"], f"({point['severity']})" if point["severity"] else "", point["where"]) if part)
        out.append("- " + ": ".join(part for part in (first, point["what"]) if part))
    more = found["open"] - len(found["points"])
    return out + ([f"- and {more} more"] if more > 0 else []) + [""]


def body(doc: dict, sha256: str) -> str:
    """What the person reads before approving: what the review left open, the repository, base and head, the title, the body whole, each file
    with its hash, each removed path, the hash, and the command that approves."""
    nothing_else = "" if doc.get("documents") else ", and nothing else"      # documents that wait change too, and are named below
    lines = [f"Code opens this pull request after your approval{nothing_else}:", "", *_left_open(doc),
             f"Repository: {doc['repo']}", f"Base ← head: {doc['base']} ← {doc['head']}",
             f"Commit: one commit, made by the code provider with your own git and signature, over {doc['project_commit']}",
             f"Title: {doc['title']}", "Body:", doc["body"].rstrip("\n"), "", "Files:"]
    if doc.get("project_moved"):      # said above the title, and part of the document the hash covers
        lines.insert(lines.index(f"Title: {doc['title']}"), phrases.en("RUN_PROJECT_MOVED"))
    lines += [f"- {hidden_text.line_path(f['path'])}" + (" (executable)" if f["executable"] else "") + f" sha256 {f['sha256']}" for f in doc["files"]]
    if doc["removed"]:
        lines += ["Removed:"] + [f"- {hidden_text.line_path(rel)}" for rel in doc["removed"]]
    if doc.get("set_aside"):
        lines += ["", phrases.en("PR_FILES_SET_ASIDE")]
        lines += [f"- {hidden_text.line_path(path) or '(the whole set)'}" for path in doc["set_aside"][:50]]
        if len(doc["set_aside"]) > 50:
            lines.append(f"- and {len(doc['set_aside']) - 50} more")
    if doc.get("not_reviewed"):
        lines += ["", phrases.en("PR_FILES_NOT_REVIEWED")]
        lines += [f"- {hidden_text.line_path(path)}" + (f" {phrases.en('PR_FILE_REMOVED')}" if path in doc["removed"] else "") for path in doc["not_reviewed"]]
    if doc.get("left_out"):
        lines += ["", phrases.en("RUN_FILES_LEFT_OUT")]
        lines += [f"- {changesets.CARD_WORDS[item['state']]}: {hidden_text.line_path(item['path'])}" for item in doc["left_out"][:50]]
        if len(doc["left_out"]) > 50:
            lines.append(f"- and {len(doc['left_out']) - 50} more")
    if doc.get("left_in_project"):
        lines += ["", phrases.en("PR_DOCUMENTS_STAY")]
        lines += [f"- {hidden_text.line_path(rel)}" for rel in doc["left_in_project"]]
    if doc.get("documents"):
        lines += ["", phrases.en("PR_DOCUMENTS_WAIT")]
        lines += [f"- {hidden_text.line_path(item['path'])}" for item in doc["documents"]]
    if doc.get("not_placed"):
        lines += ["", phrases.en("PR_FILES_NOT_PLACED")]
        lines += [f"- {hidden_text.line_path(rel)}" for rel in doc["not_placed"]]
    lines += ["", operations.SEE_CHANGES, "", f"Hash of this effect: {sha256}",
              "Approve exactly this: " + operations.command_line(
                  "approve", "<project>", pending_id="<this pending decision's id>", sha256=sha256),
              "Or answer with what to change, or reject it: nothing is sent until you approve."]
    return "\n".join(lines) + "\n"


def verify(doc: dict, changeset: dict, facts: dict, protected) -> dict:
    """Before execution, the document's hash being the approved one already (effects.read_document): every stored
    file of the change set still has its hash (changeset.load() did it, and the document's files are the change
    set's); the change set still passes changeset.verify_for_commit with the project's versioned paths now and the
    protected paths accepted now. Returns the document. Raises EffectError("deviation")."""
    stored = [{"path": f["path"], "sha256": f["sha256"], "executable": bool(f["executable"])}
              for f in sorted(changeset["files"], key=lambda f: f["path"])]
    if (doc.get("files") != stored or doc.get("removed") != sorted(changeset["removed"])
            or doc.get("changeset_sha256") != changeset["sha256"]):
        raise EffectError("deviation", "the change set is not the one the effect names")
    try:
        changesets.verify_for_commit(changeset, facts, protected)
    except changesets.ChangesetError as e:
        raise EffectError("deviation", e.reason) from None
    return doc


def execute(doc: dict, changeset_dir: str, work_dir: str, provider: str, key_prefix: str, run=None) -> dict:
    """Run the code provider's verbs, as runtime/handlers/social_vote.py starts the same verb (the interpreter the script's header asks for, then the verb): the
    runtime passes no credential, the provider reads its own. In order: write the commit message, the title and the
    body into work_dir (a private folder); a dry run of commit-files from the document's project_commit, which must
    still be in the base branch's history with no path of the change touched since (the provider checks it again in
    the confirmed call, before its push), and whose branch must not exist yet (unless the key already committed); commit-files, one commit
    of exactly the change set's files, modes and removals; then, only when it succeeded, open-pr. Each verb has its
    own idempotency key (<key_prefix>-commit, <key_prefix>-pr): approving again after a failure replays what was
    done. Returns {"commit", "pushed", "pull_request": {"number", "url"}, "replayed"}. Raises EffectError."""
    os.makedirs(work_dir, mode=0o700, exist_ok=True)
    files = {}
    for name, text in (("message.txt", doc["commit_message"]), ("title.txt", doc["title"] + "\n"), ("body.md", doc["body"])):
        files[name] = os.path.join(work_dir, name)
        with open(files[name], "w", encoding="utf-8") as f:
            f.write(text)
    commit = ["commit-files", "--repo", doc["repo"], "--branch", doc["head"], "--from-branch", doc["base"],
              "--from-commit", doc["project_commit"], "--message-file", files["message.txt"]]
    for item in doc["files"]:
        commit += ["--file", f"{item['path']}={os.path.join(changeset_dir, 'files', *item['path'].split('/'))}",
                   "--mode", f"{item['path']}={'755' if item['executable'] else '644'}"]
    for rel in doc["removed"]:
        commit += ["--delete", rel]
    for rel in [item["path"] for item in doc["files"]] + doc["removed"]:
        commit += ["--allow", rel]
    commit += ["--idempotency-key", f"{key_prefix}-commit"]
    seen = effects.provider_call(provider, commit + ["--dry-run"], run)
    if seen.get("existing_status") != "committed":
        # A key the provider did not print refuses: nothing is taken as fine by its absence.
        if seen.get("base_commit") != doc["project_commit"] or seen.get("on_base") is not True:
            raise EffectError("deviation", "the base branch moved since the change was made: the change was made against "
                                           f"{doc['project_commit']}, which is not in the history of {doc['base']}")
        if seen.get("moved_paths") != []:
            named = ", ".join(str(p) for p in seen.get("moved_paths") or []) or "the code provider did not say which"
            raise EffectError("deviation", "the base branch moved since the change was made, over files of the change: "
                                           f"{named}")
        if seen.get("branch_exists"):
            raise EffectError("deviation", f"the branch {doc['head']} already exists on the remote and is not this request's")
    made = effects.provider_call(provider, commit + ["--confirmed"], run)
    opened = effects.provider_call(provider, ["open-pr", "--repo", doc["repo"], "--head", doc["head"], "--base", doc["base"],
                                      "--title-file", files["title.txt"], "--body-file", files["body.md"],
                                      "--idempotency-key", f"{key_prefix}-pr", "--confirmed"], run)
    return {"commit": made.get("commit"), "pushed": bool(made.get("pushed")),
            "pull_request": {"number": opened.get("number"), "url": opened.get("url")},
            "replayed": bool(made.get("replayed")) and bool(opened.get("replayed"))}


if __name__ == "__main__":
    print(__doc__.strip())
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
