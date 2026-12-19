#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The effect kind registered under the side-effect word `publish` (runtime/effects.py KINDS): a facade over the two things the word does (package
PUBLISH-EFFECT). Before this package the word had one module, runtime/effect_reply.py, the reply to a comment under a standing approval. A registry
has one module for a word, so this module is the registry's row and holds both:

  the policy path (unchanged)   the names of runtime/effect_reply.py, re-exported as they are: POLICY, PROVIDER_CLASS, policy_platform,
                                policy_effect, policy_argv, resolve_targets, policy_judgement (and the constants a test reads). The document
                                is the one a handler hands to ops.execute_under_policy; `GATE` is False, so no skill's confirmation gate opens
                                an effect of this kind (a skill that publishes still opens a review, as before). effect_reply.py is not edited.
  the step path (new)           a post prepared by a step task of the kind `publish-post` (runtime/step_publish_post.py), approved by the hash of
                                its exact content, scheduled once for its slot, where a job publishes it. The names of runtime/effect_send.py: the document (runtime/
                                publish_document.py: `document`, `check`, `title`, `body`, `summary`), `describe`, `execute`, and
                                PROVIDER_CLASS, GATE, POLICY, STEP, NOTHING_DONE, FORGETS_KEYS, `preflight`, `caller`, `idempotency_key`,
                                `is_long`, `on_cards`, `card_image`, APPROVAL_GROUP.

`describe` answers for both documents: a step document has the key `operation` ("post"), a reply's has not. `POLICY` is True for the word and
`STEP` is True; runtime/ops.py's list of the words a standing approval's bounds may name (`_bounds_words`) drops a word only when it is a STEP kind
and not a POLICY one (effects.step_only_words), so the reply's bounds keep naming `publish`. What a standing approval covers is the reply to a
comment on a post the project published, and no bound can name a post: the step path's approval is the hash of the exact text, each time.

Execution (`execute`, the step path's only place an approval is executed; reached from runtime/ops_step_effects.py `approve` and nowhere else). Since
package PB18 it SCHEDULES and publishes nothing (docs/decisions/2026-12-09-pb18-approval-schedules-the-job-publishes.md). It refuses unless `approval`
is the person's approval of exactly this document (scope action, status pending-execution, payload_sha256 the hash of the document's canonical text) and
`key` is the document's own. A slot that is past or within two minutes is `late` (LateError: nothing is scheduled, and the decision is answered with the
question "publish now, or at the next free slot of the week?"). Then the post is built again by the publishing skill's own script
(runtime/publish_payload.py) in a private folder, and the document must still be that post: the key, the slot, the text, the first comment and the
image (its source file opened with no link on the way and its hash) are compared, and another is `stale` (nothing is scheduled, the decision is
answered and the task starts over from `prepare`). The provider's dry run is made again and, without the ledger's lines and the private folder's path,
must equal the one in the document (else `deviation`; where a published key's dry run names the post it holds, the document's placeholder stands for
it), and print the document's ledger; the person's ledger variable and the scheduled jobs pinned to this key are read too (else `deviation`). A key the
ledger holds as `published` is not scheduled (the result says so); one it holds as anything else is `unknown`. The image's file in the project is read
again and must have `image.sha256` (else `stale`). The approved bytes are copied into the snapshot folder (runtime/publish_schedule.py) and ONE job of
the class `scheduler:job` is scheduled at the slot (the scheduler's dry run, then its confirmed call with its digest): the job
(runtime/publish_job.py) is the only code that calls `publish --confirmed`. Results: `scheduled` (the job's id and digest), `already_published` (nothing
scheduled), or a refusal with nothing scheduled and nothing published (the ledger holds nothing under the key).

The key is the publishing skill's: the content file's name without `.md`. The ledger is the provider's, in the data folder both paths see
(runtime/publish_payload.py PASSES), and the job is given the path the document names, so a post published by either path is not published again by the other.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import effect_reply  # noqa: E402
import effect_send  # noqa: E402  (read_project_file: the one reader of a project file with no link on the way)
import effects  # noqa: E402
import project_config  # noqa: E402
import publish_document  # noqa: E402
import publish_payload  # noqa: E402
import publish_schedule  # noqa: E402
from publish_schedule import LateError  # noqa: E402,F401  (the late approval: the question is asked, nothing is scheduled)
from publish_document import WORD, document, check, title, summary, body, sha  # noqa: E402,F401  (the pure half, re-exported)

# --- the policy path: the reply to a comment under a standing approval, exactly as effect_reply.py states it --------------------------------------
PROVIDER_CLASS = effect_reply.PROVIDER_CLASS      # publisher:<platform>
GATE = False      # no skill's confirmation gate names this word: the gate path never opens an effect of this kind
POLICY = True
VERB = effect_reply.VERB
TARGET_CLASS = effect_reply.TARGET_CLASS
policy_platform = effect_reply.policy_platform
policy_effect = effect_reply.policy_effect
policy_argv = effect_reply.policy_argv
resolve_targets = effect_reply.resolve_targets
policy_judgement = effect_reply.policy_judgement

# --- the step path: a post, approved by the hash of its exact content -------------------------------------------------------------------------
STEP = True       # opened by a step task (runtime/steps.py, Gate) and approved through runtime/ops_step_effects.py
FORGETS_KEYS = False      # the provider's ledger keeps a key for ever, so an old decision is no reason to refuse
APPROVAL_GROUP = "approve-effect-publish"      # decision POL-1: the group a project's policy grants to let a messaging app approve a post
NOTHING_DONE = "nothing was published"      # the words ops_step_effects.py starts a refusal with
SCHEDULE_TIMEOUT = 120
SCHEDULER_PASSES = ("SCHEDULER_HOME", "UV_PYTHON", "XDG_DATA_HOME", "XDG_CONFIG_HOME", "SCHEDULER_UNITS_DIR")      # what the scheduler reads from its environment
CALL_TIMEOUT = 420        # seconds: an image upload, the post, and the first comment's retries
CHECK_TIMEOUT = 90
UNKNOWN_NEXT = ("the outcome is unknown: look at the profile for the post. The effect stays open and nothing was scheduled by this attempt. Approving "
                "it again with the same hash asks the provider's ledger first: a key it holds as published is not scheduled again. A key it holds "
                "as pending stays blocked, for this path and for the publishing skill's job, until you settle it with the provider's `resolve` verb "
                "(providers/publisher/README.md): give it the post's id if the post is there, or --not-published if it is not, after which "
                "approving again schedules it")
SCHEDULE_UNKNOWN_NEXT = ("the scheduler did not answer the call that sets the job, so the job `{job}` MAY exist and publish the post at its slot. "
                         "The effect stays open. Read the scheduler's `list`: if the job is there and the post should not go out, cancel it with the "
                         "scheduler's `cancel --id {job} --confirmed`; if it is not there, approve again with the same hash")
STALE_NOTE = ("Nothing was published by this attempt: the post file, its first comment or its image is not what the task read (it was edited, "
              "replaced or can no longer be built). The task starts over from the step that reads; start it again to be asked about the post as it "
              "is now.")


class StaleError(effects.EffectError):
    """The post is not what the task read."""

    def __init__(self, reason: str):
        super().__init__("stale", reason)
        self.answer = STALE_NOTE


class UnknownError(effects.EffectError):
    """The outcome of the publication is not known."""
    next = UNKNOWN_NEXT

    def __init__(self, reason: str):
        super().__init__("unknown", reason)


def describe(doc: dict) -> str:
    """What is approved or done, in one line: for a step document (it has `operation`) the post, for the policy's document the reply."""
    if isinstance(doc, dict) and doc.get("operation") == publish_document.OPERATION:
        return publish_document.describe(doc)
    return effect_reply.describe(doc)


def is_long(doc) -> bool:
    """Whether the publication is made without the project's write lock, under the lock of the decision: every one is. It takes a request to the
    platform, an upload when there is an image and the first comment's retries, and an answer of the decision must be refused while it runs, and a
    cancel of its request must leave the decision open (ops_cancel): the post would otherwise go out after the decision was closed, and its record
    would be refused."""
    return isinstance(doc, dict)


def card_image(doc):
    """The sha256 of the image a messaging card of this post must have delivered, in the chat the card is in, before the card may offer the
    approval (package PB19; runtime/messaging_post_image.py, runtime/messaging_bridge.py `approve_effect`); None for a post with no image and
    for the reply's document. EffectError usage when a post's image has no valid sha256 (effect_facts then fails closed: not on a card)."""
    if not (isinstance(doc, dict) and doc.get("operation") == publish_document.OPERATION):
        return None
    image = doc.get("image")
    if image is None:
        return None
    sha = image.get("sha256") if isinstance(image, dict) else None
    if not isinstance(sha, str) or not publish_document.SHA256.fullmatch(sha):
        raise effects.EffectError("usage", "the post's image has no sha256")
    return sha


def on_cards(doc) -> bool:
    """Whether the whole post can be on a messaging card: the text is; the image is too, as a file the bridge sends first and the provider
    confirms in that chat (`card_image`, package PB19). The reply's document (no `operation`) is as before."""
    if not (isinstance(doc, dict) and doc.get("image")):
        return True
    return card_image(doc) is not None


def idempotency_key(doc: dict, default: str) -> str:
    """The document's own key (the content file's name, the publishing skill's key), not the pending decision's."""
    return doc["idempotency_key"]


def _resolve(root: str):
    return project_config.resolver(root)


def preflight(cfg: dict, doc: dict, root: str):
    """(exit code, sentence) when the project is not configured for this publication now, else None: the class publisher:<platform> resolves to the
    provider the document was prepared for, and that provider's check says it is ready with a token not past its expiry. Nothing is published when
    it answers."""
    platform = doc.get("platform")
    try:
        cls = publish_payload.publisher_class(platform)
    except effects.EffectError as e:
        return 1, f"nothing was published: {e.reason}"
    resolve = _resolve(root)
    try:
        name = resolve.resolve(cls, root=root)["implementation"]
    except (resolve.UnknownClass, resolve.Unresolved) as e:
        return 3, f"nothing was published: the publisher does not resolve: {e}"
    if name != doc.get("provider"):
        return 1, "nothing was published: the project's publisher is not the one the post was prepared for"
    try:
        ready = resolve.call(cls, None, ["--check", "--platform", platform], root=root, timeout=CHECK_TIMEOUT,
                             env=publish_payload.environment(resolve, platform))
    except resolve.ProviderCallError as e:
        return (3 if e.kind == "not-configured" else 1), f"nothing was published: the publisher's check failed: {e.reason}"
    why = publish_payload.token_problem(ready)
    if why:
        return 3, f"nothing was published: {why}: renew it (the provider's auth.py, run by you), then approve again"
    return None


def _platform_in(args) -> str:
    found = args.index("--platform") if "--platform" in args else -1
    if found < 0 or found + 1 >= len(args):
        raise effects.EffectError("usage", "the publisher is called with --platform")
    return args[found + 1]


class Call:
    """The `call(verb, args)` that reaches the publisher the platform in `args` resolves to, and, beside it, `build`, which runs the publishing
    skill's script for a document. The provider starts with the minimum environment and the data folder's variable: no secret of this process
    reaches it (it reads its token from the secret store). This call refuses any argument list that holds `--confirmed` (the runtime never
    publishes: only the job does); `scheduler` is the scheduler's, and a `--confirmed` call of it that times out is `unknown` (the job may exist)."""

    def __init__(self, cfg: dict, root: str):
        self.cfg, self.root = cfg, root

    def __call__(self, verb, args):
        platform = _platform_in(args)
        if "--confirmed" in args:      # the runtime never publishes: `publish --confirmed` is the job's alone (runtime/publish_job.py)
            raise effects.EffectError("deviation", f"{verb}: the runtime does not call the publisher with --confirmed; only the scheduled job publishes")
        resolve = _resolve(self.root)
        try:
            return resolve.call(publish_payload.publisher_class(platform), verb, args, root=self.root, timeout=CALL_TIMEOUT,
                                env=publish_payload.environment(resolve, platform))
        except resolve.ProviderCallError as e:
            raise effects.EffectError({"usage": "usage", "not-configured": "not-configured"}.get(e.kind, "provider"), f"{verb}: {e.reason}") from None

    def build(self, doc: dict, project: str, work_dir=None):
        return publish_payload.build(self.root, project, doc["content"], doc["platform"], work_dir)

    def scheduler(self, verb, args):
        """The scheduler provider (class scheduler:job): `schedule` with a dry run and then the confirmed call. Nothing here publishes."""
        resolve = _resolve(self.root)
        try:
            return resolve.call("scheduler:job", verb, args, root=self.root, timeout=SCHEDULE_TIMEOUT,
                                env=resolve.provider_environment("scheduler:job", None, SCHEDULER_PASSES))
        except resolve.ProviderCallError as e:
            if e.kind == "timeout" and "--confirmed" in args:      # the job MAY have been set: the effect stays open and says how to look
                job = args[args.index("--id") + 1] if "--id" in args and args.index("--id") + 1 < len(args) else "publish-<key>"
                error = UnknownError(f"the scheduler: {verb}: {e.reason}")
                error.next = SCHEDULE_UNKNOWN_NEXT.format(job=job)
                raise error from None
            raise effects.EffectError("not-configured" if e.kind == "not-configured" else "provider", f"the scheduler: {verb}: {e.reason}") from None

    def job_facts(self, doc: dict) -> dict:
        """What the job needs of the publisher: its script and how it is started (`uv run`, or the system interpreter when it has no dependencies)."""
        resolve = _resolve(self.root)
        try:
            path = resolve.resolve(publish_payload.publisher_class(doc["platform"]), root=self.root)["path"]
            launcher = [("python3" if w == sys.executable else w) for w in resolve.interpreter_for(path)]
        except (resolve.UnknownClass, resolve.Unresolved, resolve.ProviderCallError) as e:
            raise effects.EffectError("not-configured", f"the publisher cannot be found for the job: {e}") from None
        folders = (self.cfg.get("raw") or {}).get("path")      # runtime.json's "path": the folders to put first on the job's PATH, so that uv resolves
        return {"publisher": path, "launcher": launcher,
                "folders": [f for f in folders if isinstance(f, str) and os.path.isabs(f)] if isinstance(folders, list) else []}

    def ledger_problem(self, doc: dict, args: list):
        """Why the ledger of the document may not be the one that decides whether this key was published (publish_payload.ledger_problem), or None."""
        return publish_payload.ledger_problem(_resolve(self.root), self.root, doc["platform"], doc["idempotency_key"], args, doc["ledger"])


def caller(cfg: dict, root: str):
    """The `call` that reaches the provider (see Call)."""
    return Call(cfg, root)


def _same_as_document(built, doc: dict) -> None:
    """StaleError unless the post just built is the document's: the key, the slot, the text, the first comment, the image."""
    image, theirs = doc["image"], built.image
    same_image = (image is None and theirs is None) or (image is not None and theirs is not None and
                                                         all(image[k] == theirs[k] for k in ("source", "name", "bytes", "sha256")))
    if built.key != doc["idempotency_key"] or built.at != doc["slot"] or built.text != doc["text"] or built.comment != doc["comment"] or not same_image:
        raise StaleError("the post is not the one the task read")


def now():
    """The clock (a test replaces it): the moment an approval is executed, an aware UTC time."""
    return datetime.datetime.now(datetime.timezone.utc)


def execute(doc: dict, approval: dict, call, key: str, work_dir=None, project=None) -> dict:
    """The execution of an approved post: it SCHEDULES, it publishes nothing (package PB18; docs/decisions/2026-12-09-pb18-approval-schedules-the-job-publishes.md).
    It refuses unless `approval` is the person's approval of exactly this document: scope action, status pending-execution, and a payload_sha256 equal
    to the hash of the document's canonical text (EffectError deviation), and unless `key` is the document's own. A slot that has passed or is too near
    is LateError (nothing is scheduled; the decision is answered with the question). Then the document is checked again, the post is built again with
    the publishing skill's script (`call.build`) and must still be the document's (StaleError), the provider's dry run must equal the document's
    (EffectError deviation), the image's file in the project must still have the document's sha256 (StaleError), and one job of the scheduler is
    scheduled at the slot (`call.scheduler`), over a snapshot of the approved bytes in the runtime's data folder `work_dir`. A key the ledger holds as
    published is not scheduled (the result says so); one it holds otherwise is UnknownError. `call(verb, args)` is the seam of the publisher: the
    provider's one JSON object, or EffectError. `project` is the project's folder. Returns publish_document.facts."""
    if not isinstance(approval, dict) or approval.get("scope") != "action" or approval.get("status") != "pending-execution" \
            or approval.get("payload_sha256") != sha(effects._text(doc)):
        raise effects.EffectError("deviation", "there is no approval of this exact content: nothing is published")
    check(doc)
    if key != doc["idempotency_key"]:
        raise effects.EffectError("deviation", "the key is not the one this post derives from its file: nothing is published")
    if doc["person_urn"] is None:      # the account is always bound: the job checks the member the publisher's check names against this one
        raise effects.EffectError("deviation", "the publisher's check named no account when the post was prepared: nothing is scheduled; prepare it again")
    if publish_schedule.is_late(doc["slot"], now()):
        raise LateError(doc)
    builder, scheduler, job_facts = (getattr(call, name, None) for name in ("build", "scheduler", "job_facts"))
    if builder is None or scheduler is None or job_facts is None or not project or not work_dir or not getattr(call, "root", None):
        raise effects.EffectError("not-configured", "the post cannot be scheduled without the project, the publishing skill's script, the scheduler and "
                                  "the runtime's data folder: nothing is published")
    digest = approval["payload_sha256"]
    try:
        built = builder(doc, project, work_dir)
    except publish_payload.PayloadError as e:
        raise StaleError(f"the post can no longer be built as the task read it ({e.reason})") from None
    try:
        _same_as_document(built, doc)
        paths = built.paths
        args = publish_document.provider_args(doc["platform"], doc["idempotency_key"], paths["text"], paths["comment"], paths["image"])
        shown = call("publish", args + ["--dry-run"])
        if not publish_document.same_dry_run(doc["dry_run"], publish_document.stable_dry_run(shown, (built.folder,))):
            raise effects.EffectError("deviation", "the provider would publish something other than the post that was previewed: nothing is published")
        if doc["ledger"] is None:      # the job is given the ledger the document names; with none named it could publish under another one
            raise effects.EffectError("deviation", "the post was prepared with no ledger named: nothing is scheduled; prepare it again")
        if shown.get("ledger") != doc["ledger"]:
            raise effects.EffectError("deviation", "the publisher's ledger is not the one the post was prepared with: nothing is published")
        why = getattr(call, "ledger_problem", lambda doc, args: None)(doc, args)
        if why:
            raise effects.EffectError("deviation", f"{why}: nothing is published")
        held = shown.get("existing_status")
        if held == "published":      # the ledger holds the key already, from the skill's job or an earlier job: there is nothing to schedule
            return publish_document.facts(doc, {"already_published": True})
        if held not in (None, ""):
            raise UnknownError(f"the publisher's ledger holds this key as {held}: the post may or may not be out")
        if doc["image"] is not None:      # the first of the image's two checks (the job makes the second, at the slot): the file in the project, now
            try:
                original = effect_send.read_project_file(project, doc["image"]["source"], publish_document.IMAGE_MAX)
            except (OSError, ValueError):
                raise StaleError("the image is missing, is a link or is not a regular file of the project") from None
            if hashlib.sha256(original).hexdigest() != doc["image"]["sha256"]:
                raise StaleError("the image in the project is not the one whose sha256 the post states")
        files = publish_schedule.write_snapshot(work_dir, doc, built, digest)
    finally:
        built.cleanup()
    facts = job_facts(doc)
    job = publish_schedule.command_file(doc, files, digest, root=call.root, project=project, data_dir=work_dir, **facts)
    command = publish_schedule.write_command_file(publish_schedule.snapshot_folder(work_dir, doc["idempotency_key"], digest), job)
    job_id = publish_schedule.job_id(doc["idempotency_key"])
    if publish_schedule.is_late(doc["slot"], now()):      # the clock is read again at the last moment before the scheduler is asked
        raise LateError(doc)
    plan = ["--id", job_id, "--at", doc["slot"], "--command-file", command]
    dry = scheduler("schedule", plan + ["--dry-run"])
    approved = dry.get("approved") if isinstance(dry, dict) else None
    if not isinstance(approved, str) or len(approved) != 64:
        raise effects.EffectError("provider", "the scheduler's dry run did not state the digest of the job: nothing is scheduled")
    scheduler("schedule", plan + ["--confirmed", "--approved", approved])
    return publish_document.facts(doc, {"job": job_id, "digest": approved})


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
