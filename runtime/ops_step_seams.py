#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""What a step kind is handed to reach anything outside the project's files (package P8, limit L30): the services of the engine's Context.

A step kind (runtime/step_*.py) imports no module that calls a provider. Whatever it needs from one, it asks of `ctx.services`, and this
module builds those services, once, for the process that runs the task (runtime/ops_steps.py). Each is as narrow as the kind's need:

  config           the project's configuration (runtime/project_config.py load), read once
  documents        DocumentsReader: `read`, `stat`, `table_read` and `rows_state` of the project's documents provider (a page's text; a
                   page's existence and name; a table's columns, name, row count and newest edit; how many rows of a file the provider's
                   ledger holds that the table still lists), and what the kind asks about it (`enabled`, `provider`, `problem`: why a write to it is not
                   allowed now). It has no `write`: the verbs it calls are four literals, all reads.
  source_pin       function(source id) -> {"sha256": the converted text of the source's newest version, "page": the source's page as a
                   normalised identifier or None} or None: what a write-back compares the target with
  effect_files     EffectFiles: write and read the effect document of a cycle of a task, by hash (runtime/ops_step_effects.py holds the
                   class and the folder); the approval and the execution are not here
  outbox           OutboxReader: `enabled`, `sender` and `provider` (the project's outbox, and the implementation of the class sender:email it
                   resolves to) and `dry_run(doc, attachments)`: the provider's `send --dry-run` for a document and the bytes of its
                   attachments (what it would send: its headers, its envelope, its text, each attachment's name, size and hash). It reads no
                   credential, opens no connection, sends nothing and has no way to: the one flag it adds to the provider's verb is that dry run
  account_mail     AccountMailReader (package W2): the project's `accounts` for an e-mail from the person's own account (`enabled`, `address`, `implementation`: the mailer
                   of the account), `reply_facts` (what the index of a snapshot recorded of the message a reply answers, through runtime/item_refs.py) and `dry_run(doc,
                   attachments)` (the account's mailer, which reads no credential, opens no connection and sends nothing), and `first_time(doc)` (EM6: the recipients of an
                   e-mail the person has neither received from, in the snapshots' indexes, nor sent to, in the effect files of the sends that landed; [] when that record is
                   incomplete). It has no way to send: the one flag it adds to the mailer's `send` is that dry run
  publisher        PublisherReader: `provider`, `check` and `preview` for a platform (PUBLISH-EFFECT): the implementation of the class
                   publisher:<platform> the project resolves to, the provider's `--check`, and the post as the publishing skill's own script builds it
                   with the provider's dry run of it (what it would send, and what its ledger holds under the key). It reads no credential of its
                   own, publishes nothing and has no way to: the one flag it adds to the provider's `publish` is that dry run
  published_posts  PublishedPosts (package PB24): `posts(platform, since)`, the provider's read-only verb `posts`: what the publisher's ledger records as published since a time. It reads the ledger file only, and the one verb it starts is that literal
  render           function(format, data) -> {"output", "tool_versions"}: the exporter (class exporter:document), called through the
                   resolver with the minimum environment; it makes a file from a text, on this machine, and changes nothing else
  calendar_read    CalendarReader (package W1): the project's `accounts` (`enabled`, `address`, `target`, `calendar_name`, `calendar_label`), the reference of an event
                   (`event_ref`: `created:<decision>` or `<source>#<n>`, through runtime/item_refs.py with the caller's channel and sender), `event_get` and `event_instances` (the calendar
                   writer's two reads, with the account's token, no other secret: one event, and the instances of one series in a window of two days at most) and `dry_run` (the writer's dry run of a document: no credential, no connection). It has no
                   way to write: the only verbs it starts are `event-get`, `event-instances` and a write verb with `--dry-run`
  tasks_read       TasksReader (package CB-5): the project's `accounts` (`enabled`, `address`, `list_name`, `target`), the id the writer is handed for a list (`resolve_list`: Microsoft's
                   default list is resolved by a read of the lists), `task_get` (the tasks writer's one read, with the account's token, no other secret) and `dry_run` (the writer's
                   dry run of a document: no credential, no connection). It has no way to write: the only verbs it starts are `task-get`, `lists` of the reader and a write verb with `--dry-run`
  files_read       FilesReader (package W4a): `meta(account, args)`, the ONE verb of the writers of files a step kind reaches, `file-meta`, a read of one
                   file or of a name in a folder of the person's own Drive or OneDrive (limit L58: the seam exposes only this; the write verbs are
                   runtime/effect_files.py's alone)
  file_grant       FileGrant (slice R2-A): `locate(account, root, id)`, whether a file is under a folder the project lists, by the walk the search makes (a read; it
                   writes nothing)
  held_files       HeldFiles (package W4a): `meta(attachment id)`, what a file a sender sent waits as (name, size, sha256, kind), read from the hold and
                   checked against its bytes; it moves nothing out of the hold
  file_source      FileSources (package W4a): `lookup(source id)`, a registered source's type, origin and the version of its newest copy
  accounts         AccountTargets (package W4a): `address(account)` and `target(account, section, name)` of the project's accepted `accounts` (limit L55)
  mailbox_read     MailboxReader (package W3): the project's `accounts` (`enabled`, `address`, `target`, `move_removes_inbox`), `message_meta` and `folder_get` (the mailbox
                   writer's two reads, with the account's token, no other secret) and `dry_run` (the writer's dry run of a document: no credential, no connection). It has
                   no way to write: the only verbs it starts are `message-meta`, `folder-get` and a write verb with `--dry-run`

  media_store      MediaStore (package V1b1): the recordings of runtime/media.py by closed names (`raw`, `path`, `read`, `write`, `remove`, `bind`, ...), the platform's data file and the
                   few workbench files the engine may be handed; it holds no delivery writer (that is runtime/effect_deliver.py's alone)
  media_engine     MediaEngine (package V1b1): `call(class, verb, args, timeout)` of the transcriber and the renderer, a closed list of verbs each, through the resolver's class default
  week             WeekPosts (package PB22): `add`, `added`, `bound`, `live`, `refusals` and `summary` for a running `prepare-week` task. It adds only `week-post` tasks, only to the
                   caller's own request; reads the images of the same request that were refused; and writes the week's summary record that the bridge sends. It approves nothing
  handover         HandOvers (package PB29, runtime/ops_step_handover.py): `plan`, `earlier` and `listed`, the hand-over records of a week published by hand; for a running `prepare-week` task, in the data folder only
  design_decision  DesignDecisions (package PB23): `add_record` adds the `design-decision` record task behind every attached post's week-post task; `approved` says whether all are done
  tool_check       ToolCheck (package V7c): `latest()`, the reference fetcher's `pin-latest` (class fetcher:video): one read of the tool's latest release metadata,
                   through the resolver with the minimum environment. It takes no verb and no argument, so it cannot start `pin-raise`, `build`, `fetch` or
                   `measure`; the one verb is a literal of this module, and it downloads nothing and writes no pin
  script_call      function(args, timeout) (package P9): the verb `run` of the provider of script:project, which runs a staged script in its sandbox, through the
                   resolver of the project's workbench, with the minimum environment and no secret. It takes no verb, so it cannot start `build` or `reap`.
                   This one and `deps` are handed to a task of the kind `project-script` alone, which checks the approved hashes before it calls them
  deps             function(args, timeout): the same for the verb `deps` alone, which builds the dependencies of a hashed lock file
  evidence_base    function(): the local evidence folder (limit L22), asked of the sources operations when it is called

So the write to a platform has no function in a step kind's reach: the only code that makes it is runtime/effect_write.py `execute`,
called from runtime/ops_step_effects.py `approve`. What Python cannot do is stop a module from importing another: that a step kind does
not is held by a static test (runtime/tests/test_steps_gate.py), a tripwire and not a wall, and by the review of a new kind.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import calendar_document  # noqa: E402
import documents  # noqa: E402
import effect_calendar  # noqa: E402
import effect_mailbox  # noqa: E402
import effect_tasks  # noqa: E402
import effects  # noqa: E402
import isolated  # noqa: E402
import item_refs  # noqa: E402
import media  # noqa: E402
import operations  # noqa: E402
import audio_library  # noqa: E402
import sound_guide  # noqa: E402
import media_stock  # noqa: E402
import files_document  # noqa: E402
import mail_address  # noqa: E402
import mail_refs  # noqa: E402
import mailbox_document  # noqa: E402
import ops_core as core  # noqa: E402
import ops_reminders  # noqa: E402
import ops_sources  # noqa: E402
import ops_step_effects  # noqa: E402
import phrases  # noqa: E402
import project_config  # noqa: E402
import publish_document  # noqa: E402
import publish_payload  # noqa: E402
import send_document  # noqa: E402
import sources  # noqa: E402
import tasks_document  # noqa: E402
import tasks_reader  # noqa: E402
import attachments  # noqa: E402
import week_network  # noqa: E402
import ops_step_posts, ops_step_week, ops_step_decision, ops_step_handover, handover_record  # noqa: E401, E402

READ_VERBS = ("read", "stat", "table-read", "rows-state")      # the only verbs of the documents provider a step kind can reach
SCRIPT_CLASS = "script:project"
SCRIPT_KIND, SCRIPT_SERVICES = "project-script", ("script_call", "deps")      # the one kind whose task is handed these two services (runtime/ops_steps.py drops them for any other)
SCRIPT_CALL_MARGIN = 180                     # seconds beyond the container's limit that the provider's own set-up and clean-up may take
OUTBOX_CLASS = "sender:email"
OUTBOX_TIMEOUT = 120
PUBLISHER_TIMEOUT = 120
EXPORTER_CLASS = "exporter:document"
EXPORTER_TIMEOUT = 300
CALENDAR_TIMEOUT = 120
CALENDAR_READ_VERBS = ("event-get", "event-instances")      # the only verbs of a calendar writer a step kind can reach with a credential (a write verb is reached with --dry-run and none); `event-instances` (CB-7, limit L58) lists the instances of a series in a window of at most two days: id, version, times and status, no title and no attendee
IMPLEMENTATION_ACCOUNT = {"google": "google", "outlook": "microsoft"}      # the implementation of a calendar source's origin (sources_mail.calendar_origin) -> the account
SENT_READ_MAX = 500      # EM6: the newest sent e-mails whose effect files are read to know who the person has written to
WEEK_PARENT_KIND = ops_step_week.WEEK_PARENT_KIND      # the names of runtime/step_prepare_week.py's and runtime/step_week_post.py's kinds, which this module cannot import (a test holds them equal)
WEEK_CHILD_KIND = ops_step_week.WEEK_CHILD_KIND
ATTACH_KIND = ops_step_week.ATTACH_KIND      # runtime/step_attach_image.py's kind: the images of a week that were refused are read from its tasks
SEND_STEP_KIND = "send-email"      # the name of runtime/step_send_email.py's kind, which this module cannot import (a test holds them equal)
SNAPSHOT_CLOCK = None      # the clock item_refs reads a snapshot's age against (None: the real one); a test replaces it
MAILBOX_TIMEOUT = 300
TASKS_TIMEOUT = 120
TASKS_READ_VERBS = ("task-get",)      # the only verb of a tasks writer a step kind can reach with a credential (a write verb is reached with --dry-run and none)
MAILBOX_READ_VERBS = ("message-meta", "folder-get")      # the only verbs of a mailbox writer a step kind can reach with a credential (a write verb is reached with --dry-run and none)
OUTPUT_MAX = 8 * 1024 * 1024       # the exporter's own cap (providers/exporter/container.py OUTPUT_CAP)


class StepServiceError(Exception):
    """A service failed in a way a kind turns into a closed code: `code` is a word, `reason` never reaches a state."""

    def __init__(self, code: str, reason: str = ""):
        super().__init__(f"{code} {reason}".strip())
        self.code, self.reason = code, reason


class DocumentsReader:
    """The project's documents provider, for reading only."""

    def __init__(self, cfg: dict, root: str):
        self._cfg, self._root = cfg, root

    def enabled(self) -> bool:
        return documents.enabled(self._cfg)

    def provider(self):
        return self._cfg[documents.KEY]["provider"] if self.enabled() else None

    def problem(self):
        """Why a write to the platform is not allowed now (its bounds expired), or None."""
        return project_config.bounds_problem(self._cfg, key=documents.KEY) if self.enabled() else None

    def _call(self, verb: str, target: str, extra=()) -> dict:
        assert verb in READ_VERBS
        try:
            return documents.call(self._cfg, self._root, verb, ["--id", target, *extra])
        except documents.DocumentsError as e:
            raise StepServiceError("not_configured" if e.kind == "not configured" else "provider_failed", e.detail) from None

    def read(self, target: str) -> dict:
        return self._call("read", target)

    def stat(self, target: str) -> dict:
        return self._call("stat", target)

    def rows_state(self, table: str, scope: str, table_bytes: bytes) -> dict:
        """How many of a table file's rows the provider's ledger already holds as written under a scope (an earlier approval of the same
        task) and the table still lists: the provider reads its ledger and lists the table (a read; it writes nothing). The rows are handed
        over as a private file, removed at once."""
        folder = tempfile.mkdtemp(prefix="openhora-rows-state-")
        try:
            path = os.path.join(folder, "table.json")
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as f:
                f.write(table_bytes)
            return self._call("rows-state", table, ["--scope", scope, "--table-file", path])
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def table_read(self, table: str) -> dict:
        """A table's columns, their hash, its row count and the time of its newest edit (the provider's table-read; it changes nothing)."""
        return self._call("table-read", table)


class OutboxReader:
    """The project's outbox, for a dry run only: what the provider would send for a document, nothing sent and no credential read."""

    def __init__(self, cfg: dict, root: str):
        self._cfg, self._root = cfg, root

    def enabled(self) -> bool:
        return self._cfg.get("outbox") is not None

    def sender(self) -> str:
        return self._cfg["outbox"]["from"]

    def _implementation(self):
        chosen = self._cfg["outbox"].get("provider", "auto")
        return None if chosen == "auto" else chosen

    def provider(self) -> str:
        """The implementation of the class sender:email that this project and this machine resolve to."""
        resolve = project_config.resolver(self._root)
        try:
            name = resolve.resolve(OUTBOX_CLASS, root=self._root, implementation=self._implementation())["implementation"]
        except (resolve.UnknownClass, resolve.Unresolved) as e:
            raise StepServiceError("not_configured", str(e)) from None
        if name in project_config.OWN_ACCOUNT_MAILERS:      # a variable chose a mailer of an own account: the outbox is an SMTP account
            raise StepServiceError("not_configured", "the outbox is an SMTP account; the mailers of the person's own accounts are not an outbox")
        return name

    def dry_run(self, doc: dict, attachments) -> dict:
        """The provider's dry run of `doc` (runtime/send_document.py): the subject, the text and each attachment are handed over as private
        files that are removed at once, and the provider starts with the minimum environment, with no secret in it."""
        return mailer_dry_run(self._root, self._implementation(), doc, attachments)


def mailer_dry_run(root: str, implementation, doc: dict, attachments) -> dict:
    """The dry run of a mailer of the class sender:email for `doc` (runtime/send_document.py): the subject, the text and each attachment are handed over as private
    files that are removed at once, and the mailer starts with the minimum environment, with no secret in it. `implementation` is None for the project's outbox
    ("auto") and the name of a mailer otherwise. StepServiceError with a closed code."""
    folder = tempfile.mkdtemp(prefix="openhora-dry-run-")
    try:
        def put(name: str, data: bytes) -> str:
            path = os.path.join(folder, name)
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            return path
        files = [put(f"attachment-{i}", data) for i, data in enumerate(attachments)]
        args = send_document.provider_args(doc, put("subject.txt", doc["subject"].encode("utf-8")), put("body.txt", doc["body"].encode("utf-8")),
                                           files) + ["--dry-run"]
        resolve = project_config.resolver(root)
        try:
            return resolve.call(OUTBOX_CLASS, "send", args, root=root, implementation=implementation, timeout=OUTBOX_TIMEOUT,
                                env=resolve.provider_environment(OUTBOX_CLASS, None, ()))
        except resolve.ProviderCallError as e:
            raise StepServiceError({"not-configured": "not_configured", "usage": "refused"}.get(e.kind, "provider_failed"), e.reason) from None
    finally:
        shutil.rmtree(folder, ignore_errors=True)


class AccountMailReader:
    """The person's own mail accounts, for reading only (package W2): where the platform may send from (the project's `accounts`), the message a reply answers, and the
    dry run of an e-mail by the account's mailer. It starts no verb that sends: `dry_run` hands the mailer `--dry-run` and no credential. A failure is a
    StepServiceError whose code is a closed word and whose reason, for a refusal, is a sentence written by code from the phrase table."""

    def __init__(self, ctx: dict):
        self._ctx, self._cfg, self._root = ctx, ctx["cfg"], os.path.dirname(HERE)

    def enabled(self, account) -> bool:
        return account in send_document.ACCOUNTS and project_config.account_entry(self._cfg, account) is not None

    def address(self, account) -> str:
        return project_config.account_entry(self._cfg, account)["address"]

    def implementation(self, account) -> str:
        """The mailer (an implementation of the class sender:email) that sends from the account: gmail for google, outlook for microsoft."""
        return send_document.ACCOUNTS[account]

    def reply_facts(self, reference, account, channel, sender=None) -> dict:
        """What the index of the snapshot recorded of the message `reference` names (`<source id>#<n>`), as a reply needs it (runtime/mail_refs.py): its sender, another
        address it asked replies to go to, its subject, the time of its snapshot, the service's id of the message, its Message-ID and, for Gmail, its conversation. The
        reference is resolved with the `channel` and the `sender` the operation wrote into the task's arguments (a messaging sender needs the group `ask-mail`);
        a caller that names none is refused, never read as the operations' own. StepServiceError `refused`, with the sentence, when it cannot be answered from this account."""
        try:
            if channel not in ("terminal", "page", "messaging"):
                raise StepServiceError("refused", mail_refs.ref_sentence("not_readable", reference))
            found = item_refs.resolve(self._ctx, reference, channel=channel, sender=sender, kinds=("mail",), clock=SNAPSHOT_CLOCK)
            return mail_refs.reply_facts(found, account)
        except item_refs.ItemRefError as e:
            raise StepServiceError("refused", mail_refs.ref_sentence(e.code, reference)) from None
        except mail_refs.MailRefError as e:
            raise StepServiceError("refused", e.sentence) from None
        except sources.SourcesError as e:
            raise StepServiceError("refused", " ".join(str(e).split())[:200]) from None

    def dry_run(self, doc: dict, attachments) -> dict:
        """The account's mailer's dry run of `doc`: what it would send, and nothing is sent, no credential is read and no connection is opened."""
        return mailer_dry_run(self._root, doc["provider"], doc, attachments)

    def first_time(self, doc: dict) -> list:
        """The recipients of an own-account e-mail the person has neither received from nor sent to (EM6), in the document's order; [] when the record is incomplete.
        Received from: every sender and Reply-To of the newest snapshot of every registered mail source (the operations' own reading, `channel=None`). Sent to: the
        recipients of the e-mails this runtime sent (of the newest SENT_READ_MAX approved effect decisions, read with a bounded query, the send-email ones that landed, whose effect file still hashes to the
        approved hash). A snapshot that cannot be read (stale, no index, changed outside the runtime) or no mail source makes the record incomplete, and an incomplete
        record flags no one: a partial one would flag people the person does write to. Nothing is written, logged or kept."""
        if not send_document.is_own(doc) or doc.get("reply"):
            return []
        known = set()
        try:
            mail = [row for row in sources.list_catalog(self._ctx, hashes=False) if row["type"] == "mail"]
            if not mail:
                return []
            for row in mail:
                for entry in item_refs.read_index(self._ctx, row["id"], channel=None, kinds=("mail",), clock=SNAPSHOT_CLOCK)["entries"]:
                    for key in ("from_address", "reply_to_address"):
                        try:
                            if entry.get(key):
                                known.add(mail_address.normalize_address(entry[key]))
                        except mail_address.AddressError:
                            continue
        except (item_refs.ItemRefError, sources.SourcesError):
            return []
        known.update(self._sent_to())
        return send_document.first_time(doc, known)

    def _sent_to(self) -> set:
        """The recipients of the newest e-mails the platform sent, from their effect files (checked against the hash the person approved)."""
        store, conn, cfg = self._ctx["store"], self._ctx["conn"], self._cfg
        landed = []
        for row in store.pending_effects_resolved(conn, SENT_READ_MAX):
            payload = row.get("payload") if isinstance(row.get("payload"), dict) else {}
            step, result = payload.get("step"), payload.get("result")
            if row.get("kind") == "effect" and row.get("resolution") == "approved" and isinstance(step, dict) and step.get("kind") == SEND_STEP_KIND \
                    and isinstance(result, dict) and result.get("sent") is True and row.get("payload_sha256"):
                landed.append(row)
        found = set()
        for row in landed:
            folder = os.path.join(cfg["data_dir"], ops_step_effects.EFFECTS_DIR, str(row["task_id"]))
            try:
                cycles = sorted(int(name) for name in os.listdir(folder) if name.isdigit())
            except OSError:
                continue
            for cycle in cycles:
                try:
                    sent = effects.read_document(os.path.join(folder, str(cycle), effects.EFFECT_FILE), row["payload_sha256"])
                except (effects.EffectError, OSError, ValueError):
                    continue
                found.update(a for key in ("to", "cc", "bcc") for a in (sent.get(key) or []) if isinstance(a, str))
                break
        return found


class PublisherReader:
    """The project's publisher for one platform, for a dry run only: the post as the publishing skill's script builds it and what the provider would
    send for it, nothing published and no credential read by this class. A failure is a StepServiceError whose code is a closed word."""

    def __init__(self, cfg: dict, root: str):
        self._cfg, self._root = cfg, root

    def _resolver(self):
        return project_config.resolver(self._root)

    def provider(self, platform: str) -> str:
        """The implementation of the class publisher:<platform> that this project and this machine resolve to."""
        resolve = self._resolver()
        try:
            return resolve.resolve(publish_payload.publisher_class(platform), root=self._root)["implementation"]
        except (resolve.UnknownClass, resolve.Unresolved) as e:
            raise StepServiceError("not_configured", str(e)) from None
        except effects.EffectError as e:
            raise StepServiceError("refused", e.reason) from None

    def _call(self, platform: str, verb, args: list) -> dict:
        resolve = self._resolver()
        try:
            return resolve.call(publish_payload.publisher_class(platform), verb, args, root=self._root, timeout=PUBLISHER_TIMEOUT,
                                env=publish_payload.environment(resolve, platform))
        except resolve.ProviderCallError as e:
            raise StepServiceError({"not-configured": "not_configured", "usage": "refused"}.get(e.kind, "provider_failed"), e.reason) from e

    def check(self, platform: str) -> dict:
        """The provider's `--check` for the platform (the provider reads its own token): its answer when it is ready and the token is not past its
        expiry, else StepServiceError not_configured."""
        try:
            ready = self._call(platform, None, ["--check", "--platform", platform])
        except StepServiceError as e:
            e.unasked = e.code != "not_configured" and ops_step_posts.unasked(self._resolver(), publish_payload.publisher_class(platform), self._root, platform, e, PUBLISHER_TIMEOUT)
            raise
        if publish_payload.token_problem(ready):
            raise StepServiceError("not_configured", publish_payload.token_problem(ready))
        return ready

    def preview(self, content: str, platform: str) -> dict:
        """{"post": {key, at, text, comment, image}, "dry_run": the provider's dry run without the ledger's lines, "ledger": the path it printed
        (or None), "recorded": what the ledger holds under the key ("published", "pending", None for nothing, or "unreported" when the provider does
        not say)}. The files the script wrote are handed to the provider where they are, in their private folder, which is removed when this returns.
        StepServiceError ledger_differs when the person's environment or a scheduled job for the key names another ledger (publish_payload.ledger_problem)."""
        try:
            built = publish_payload.build(self._root, self._cfg["project"], content, platform, work_dir=self._cfg["data_dir"])
        except publish_payload.PayloadError as e:
            raise StepServiceError("payload_refused", e.reason) from None
        except effects.EffectError as e:
            raise StepServiceError("refused", e.reason) from None
        try:
            paths = built.paths
            args = publish_document.provider_args(platform, built.key, paths["text"], paths["comment"], paths["image"])
            answer = self._call(platform, "publish", args + ["--dry-run"])
            try:
                shown = publish_document.stable_dry_run(answer, (built.folder,))
            except effects.EffectError as e:
                raise StepServiceError("provider_failed", e.reason) from None
            ledger = answer.get("ledger") if isinstance(answer.get("ledger"), str) else None
            why = publish_payload.ledger_problem(self._resolver(), self._root, platform, built.key, args, ledger)
            if why:
                raise StepServiceError("ledger_differs", why)
            return {"post": built.data(), "dry_run": shown, "ledger": ledger, "recorded": answer.get("existing_status", "unreported")}
        finally:
            built.cleanup()


def PublishedPosts(cfg: dict, root: str):
    """The posts the publisher's ledger records as published (PB24), and those published by hand (PB29): runtime/ops_step_posts.py, over the provider call of `PublisherReader`."""
    return ops_step_posts.PublishedPosts(PublisherReader(cfg, root)._call, PublisherReader(cfg, root).provider, lambda p, since: handover_record.published_since(cfg["data_dir"], p, since))


class CalendarReader:
    """The project's calendar writers, for reading only (package W1): where the platform may write (the project's `accounts`), what an event reference names, the
    one event a change or a removal is about, and the dry run of a request. It starts no verb that writes: `event_get` is the writer's read, and `dry_run` hands a
    write verb `--dry-run` and no credential. A failure is a StepServiceError whose code is a closed word."""

    def __init__(self, ctx: dict):
        self._ctx, self._cfg, self._root = ctx, ctx["cfg"], os.path.dirname(HERE)

    def enabled(self, account) -> bool:
        return project_config.account_entry(self._cfg, account) is not None

    def address(self, account) -> str:
        return project_config.account_entry(self._cfg, account)["address"]

    def target(self, account, name):
        """(the id of the calendar, None) the project lists under `name` (the first one when None), or (None, the sentence that refuses it): limit L55."""
        return project_config.account_target(self._cfg, account, "calendars", name)

    def calendar_name(self, account, name):
        """The name the calendar goes by: `name`, else the first one listed; None when the account lists none."""
        listed = (project_config.account_entry(self._cfg, account) or {}).get("calendars") or {}
        return name if name is not None else next(iter(listed), None)

    def calendar_label(self, account, calendar_id):
        """The name the project gives the calendar with this id, or None."""
        listed = (project_config.account_entry(self._cfg, account) or {}).get("calendars") or {}
        return next((n for n, i in listed.items() if i == calendar_id), None)

    def _fail(self, e: "effects.EffectError"):
        code = {"not-configured": "not_configured", "usage": "refused"}.get(e.kind, "provider_failed")
        raise StepServiceError(code, e.reason) from None

    def event_get(self, account: str, calendar_id: str, event_id: str) -> dict:
        """The writer's `event-get` for one event of a calendar: {"found": bool, "event": {...}}. The one verb that carries the account's token."""
        verb = "event-get"
        assert verb in CALENDAR_READ_VERBS
        implementation = calendar_document.IMPLEMENTATION[account]
        try:
            return effect_calendar.provider_call(self._root, implementation, verb, calendar_document.event_get_args({"calendar_id": calendar_id, "event_id": event_id}),
                                                 (calendar_document.SECRET[account],), CALENDAR_TIMEOUT)
        except effects.EffectError as e:
            self._fail(e)

    def event_instances(self, account: str, calendar_id: str, series_id: str, first: str, last: str) -> dict:
        """The writer's `event-instances` for one series of a calendar between two instants (each with its offset, at most two days apart): {"instances": [{id, etag, start, end, status,
        original_start}]}. A read with the account's token and no other secret, as `event_get` is (CB-7): the one place the runtime asks a provider which instances a series has."""
        verb = "event-instances"
        assert verb in CALENDAR_READ_VERBS
        implementation = calendar_document.IMPLEMENTATION[account]
        try:
            return effect_calendar.provider_call(self._root, implementation, verb, calendar_document.instances_args(calendar_id, series_id, first, last),
                                                 (calendar_document.SECRET[account],), CALENDAR_TIMEOUT)
        except effects.EffectError as e:
            self._fail(e)

    def dry_run(self, doc: dict) -> dict:
        """The writer's dry run of `doc` (runtime/calendar_document.py): the request it would send and its hash. The words of the person are handed over as a
        private file that is removed at once, and the writer starts with the minimum environment, with no secret in it and with no connection to open."""
        folder = tempfile.mkdtemp(prefix="openhora-calendar-dry-run-")
        try:
            args = calendar_document.provider_args(doc, effect_calendar.spec_file(folder, doc)) + ["--dry-run"]
            return effect_calendar.provider_call(self._root, doc["implementation"], calendar_document.verb_of(doc), args, (), CALENDAR_TIMEOUT)
        except effects.EffectError as e:
            self._fail(e)
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def event_ref(self, reference, channel=None, sender=None) -> dict:
        """What a reference to an event names: {"event_id", "account", "calendar" (the name the project gives the calendar, or None), "calendar_id" (the id the
        reference puts the event on), "reference" (for `<source>#<n>`: {"source", "n", "read_at"}, the snapshot it was read from; None for `created:`)}. The
        resolution is runtime/item_refs.py (package SNAP-IDX), with the caller's own `channel` and `sender`: a `<source>#<n>` into a snapshot of the person's calendar
        is usable only by a caller who may read it (a messaging sender needs the group `ask-mail`), and a `created:<decision>` needs no reading right. It FAILS
        CLOSED: the account is the one the SOURCE ROW's origin names (google or outlook, never the index), the calendar id is the origin's, and the caller compares
        both with the project's `accounts` exactly. Every refusal is a StepServiceError `refused` whose sentence is a phrase of the table (ACCT_REF_*)."""
        try:
            got = item_refs.resolve(self._ctx, reference, channel=channel, sender=sender, kinds=("calendar",), created=lambda ctx, pending: self._created_entry(ctx, pending, channel, sender), clock=SNAPSHOT_CLOCK)
        except item_refs.ItemRefError as e:
            raise StepServiceError("refused", ref_sentence(e.code, reference)) from None
        except sources.SourcesError:
            raise StepServiceError("refused", ref_sentence("integrity", reference)) from None
        entry = got.get("entry") if isinstance(got, dict) else None
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            raise StepServiceError("refused", ref_sentence("not_an_event", reference))
        if got["kind"] == "created":
            return {"event_id": entry["id"], "account": entry["account"], "calendar": entry["calendar"], "calendar_id": entry["calendar_id"], "reference": None}
        account = IMPLEMENTATION_ACCOUNT.get(got.get("implementation"))
        calendar_id = got.get("calendar")
        if account is None or not isinstance(calendar_id, str) or entry.get("calendar") != calendar_id:      # the index and the source row's origin must say the same
            raise StepServiceError("refused", ref_sentence("integrity" if account else "not_an_event", reference))
        return {"event_id": entry["id"], "account": account, "calendar": self.calendar_label(account, calendar_id), "calendar_id": calendar_id,
                "reference": {"source": got["source"], "n": got["n"], "read_at": got["read_at"]}}

    def _created_entry(self, ctx: dict, pending_id: int, channel=None, sender=None):
        """The `created` function of item_refs.resolve: what the approved card `pending_id` recorded of the event it created, or None. Minimal on purpose: the id,
        the account and the calendar (its name and the id recorded then). Whoever may read the person's mail and calendar (item_refs.may_read) may use it; a
        messaging sender without that right only for an event they asked for themselves (`asker`); for anyone else it answers None, the same answer as for a
        card that created nothing, so that a guess learns nothing."""
        store = ctx["store"]
        try:
            item = store.pending_get(ctx["conn"], pending_id)
        except store.StoreError:
            return None
        payload = item.get("payload") if isinstance(item.get("payload"), dict) else {}
        result = payload.get("result") if isinstance(payload.get("result"), dict) else {}
        step = payload.get("step") if isinstance(payload.get("step"), dict) else {}
        if item.get("kind") != "effect" or item.get("resolution") != "approved" or step.get("kind") != "calendar-event" or result.get("operation") != "create" \
                or not isinstance(result.get("event_id"), str) or result.get("account") not in calendar_document.ACCOUNTS:
            return None
        if not item_refs.may_read(ctx, channel, sender) and (not sender or result.get("asker") != sender):
            return None
        name = result.get("calendar") if isinstance(result.get("calendar"), str) else None
        listed = (project_config.account_entry(self._cfg, result["account"]) or {}).get("calendars") or {}
        recorded = result.get("calendar_id") if isinstance(result.get("calendar_id"), str) else None
        return {"id": result["event_id"], "account": result["account"], "calendar": name if name in listed else None, "calendar_id": recorded}


def ref_sentence(code: str, reference) -> str:
    """The sentence of a refused reference, from the phrase table (the family ACCT_REF_), with the source id the reference names when it names one."""
    source = reference.partition("#")[0] if isinstance(reference, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}#[0-9]{1,4}", reference.strip()) else "that source"
    english = phrases.TABLE[phrases.DEFAULT]
    key = "ACCT_REF_" + str(code).upper()
    return english.get(key, english["ACCT_REF_NOT_AN_EVENT"]).format(source=source)


class MailboxReader:
    """The project's mailbox writers, for reading only (package W3): where the platform may write (the project's `accounts`), the state of the messages a change is
    about, a folder's id, and the dry run of a request. It starts no verb that writes: `message_meta` and `folder_get` are the writer's reads, and `dry_run` hands a write
    verb `--dry-run` and no credential. A failure is a StepServiceError whose code is a closed word."""

    def __init__(self, ctx: dict):
        self._ctx, self._cfg, self._root = ctx, ctx["cfg"], os.path.dirname(HERE)

    def enabled(self, account) -> bool:
        return project_config.account_entry(self._cfg, account) is not None

    def address(self, account) -> str:
        return project_config.account_entry(self._cfg, account)["address"]

    def target(self, account, name):
        """(the id of the mail folder or label, None) the project lists under `name`, or (None, the sentence that refuses it): limit L55."""
        return project_config.account_target(self._cfg, account, "mail_folders", name)

    def move_removes_inbox(self, account) -> bool:
        return project_config.account_entry(self._cfg, account)["move_removes_inbox"] is True

    def _fail(self, e: "effects.EffectError"):
        code = {"not-configured": "not_configured", "usage": "refused"}.get(e.kind, "provider_failed")
        raise StepServiceError(code, e.reason) from None

    def _read(self, account: str, verb: str, args: list) -> dict:
        if verb not in MAILBOX_READ_VERBS:
            raise StepServiceError("refused", f"the mailbox service reads with {', '.join(MAILBOX_READ_VERBS)} and nothing else")
        implementation = mailbox_document.IMPLEMENTATION[account]
        try:
            return effect_mailbox.provider_call(self._root, implementation, verb, args, (mailbox_document.SECRET[account],), MAILBOX_TIMEOUT)
        except effects.EffectError as e:
            self._fail(e)

    def message_meta(self, account: str, ids: list) -> list:
        """The writer's `message-meta` for messages of the account: one row for each id, in the order asked, {"id", "found", ...} (subject and sender are another person's
        words). The one verb that carries the account's token to read mail."""
        got = self._read(account, "message-meta", ["--account", self.address(account), "--ids", ",".join(ids)])
        rows = got.get("messages") if isinstance(got, dict) else None
        if not isinstance(rows, list) or [r.get("id") if isinstance(r, dict) else None for r in rows] != list(ids):
            raise StepServiceError("provider_failed", "the writer's answer about the messages is not one this code understands")
        return rows

    def folder_get(self, account: str, folder: str) -> dict:
        """The writer's `folder-get` (Outlook): {"found": bool, "id"}."""
        return self._read(account, "folder-get", ["--account", self.address(account), "--folder", folder])

    def dry_run(self, doc: dict) -> dict:
        """The writer's dry run of `doc` (runtime/mailbox_document.py): the requests it would send and their hash. The words of the person are handed over as a private
        file that is removed at once, and the writer starts with the minimum environment, with no secret in it and with no connection to open."""
        folder = tempfile.mkdtemp(prefix="openhora-mailbox-dry-run-")
        try:
            args = mailbox_document.provider_args(doc, effect_mailbox.spec_file(folder, doc)) + ["--dry-run"]
            return effect_mailbox.provider_call(self._root, doc["implementation"], mailbox_document.verb_of(doc), args, (), MAILBOX_TIMEOUT)
        except effects.EffectError as e:
            self._fail(e)
        finally:
            shutil.rmtree(folder, ignore_errors=True)


class TasksReader:
    """The project's tasks writers and reader, for reading only (package CB-5): where the platform may write (the project's `accounts`), the id of a list, the one task a completion is
    about, and the dry run of a request. It starts no verb that writes: `task_get` is the writer's read, `resolve_list` is the reader's read of the lists, and `dry_run` hands a write verb
    `--dry-run` and no credential. A failure is a StepServiceError whose code is a closed word."""

    def __init__(self, ctx: dict):
        self._ctx, self._cfg, self._root = ctx, ctx["cfg"], os.path.dirname(HERE)

    def enabled(self, account) -> bool:
        return project_config.account_entry(self._cfg, account) is not None

    def address(self, account) -> str:
        return project_config.account_entry(self._cfg, account)["address"]

    def list_name(self, account, name):
        """The name the list goes by: `name`, else the first one listed; None when the account lists none."""
        listed = (project_config.account_entry(self._cfg, account) or {}).get("task_lists") or {}
        return name if name is not None else next(iter(listed), None)

    def target(self, account, name):
        """(the id of the list, None) the project lists under `name`, or (None, the sentence that refuses it): limit L55."""
        return project_config.account_target(self._cfg, account, "task_lists", name)

    def _fail(self, e):
        """A reader's error (a closed `code`) or a writer's (an effect error with a `kind`) as a StepServiceError."""
        if isinstance(e, tasks_reader.ReaderError):
            code = e.code if e.code in ("not_configured", "refused") else "provider_failed"
        else:
            code = {"not-configured": "not_configured", "usage": "refused"}.get(e.kind, "provider_failed")
        raise StepServiceError(code, str(e.reason)) from None

    def resolve_list(self, account: str, list_id: str) -> str:
        """The id the writer is handed for a list the project lists: `default` is Google's own word and, for Microsoft, the id of the list the service marks as its default one."""
        if list_id != "default":
            return list_id
        try:
            return tasks_reader.default_list(self._root, account)
        except tasks_reader.ReaderError as e:
            self._fail(e)

    def task_get(self, account: str, address: str, list_id: str, task_id: str) -> dict:
        """The writer's `task-get` for one task of a list: {"found": bool, "task": {...}}. The one verb that carries the account's token."""
        verb = "task-get"
        assert verb in TASKS_READ_VERBS
        implementation = tasks_document.IMPLEMENTATION[account]
        try:
            return effect_tasks.provider_call(self._root, implementation, verb, tasks_document.get_args({"address": address, "list_id": list_id, "task_id": task_id}),
                                              (tasks_document.SECRET[account],), TASKS_TIMEOUT)
        except effects.EffectError as e:
            self._fail(e)

    def dry_run(self, doc: dict) -> dict:
        """The writer's dry run of `doc` (runtime/tasks_document.py): the request it would send and its hash. The words of the person are handed over as a private file that is
        removed at once, and the writer starts with the minimum environment, with no secret in it and with no connection to open."""
        folder = tempfile.mkdtemp(prefix="openhora-tasks-dry-run-")
        try:
            args = tasks_document.provider_args(doc, effect_tasks.spec_file(folder, doc)) + ["--dry-run"]
            return effect_tasks.provider_call(self._root, doc["implementation"], tasks_document.verb_of(doc), args, (), TASKS_TIMEOUT)
        except effects.EffectError as e:
            self._fail(e)
        finally:
            shutil.rmtree(folder, ignore_errors=True)


EffectFiles = ops_step_effects.EffectFiles      # the class lives beside the folder it writes in


def source_pin(project: str):
    def look(source_id: str):
        found = core.context(project)
        try:
            latest = found["store"].source_latest(found["conn"], source_id)
            row = found["store"].source_get(found["conn"], source_id)
        except found["store"].StoreError:
            return None
        if not latest:
            return None
        try:
            page = sources.notion_page_id(row["origin"])
        except sources.SourcesError:
            page = None
        return {"sha256": latest["converted_sha256"], "page": page}
    return look


def _read_output(folder: str, name: str) -> bytes:
    """The one file the exporter left in the private out folder: a regular file with one link, opened without following a link, at most
    OUTPUT_MAX bytes, and nothing else in the folder."""
    path = os.path.join(folder, name)
    try:
        info = os.lstat(path)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        raise StepServiceError("render_failed") from None
    with os.fdopen(fd, "rb") as f:
        if info.st_mode & 0o170000 != 0o100000 or info.st_nlink != 1 or info.st_size > OUTPUT_MAX or sorted(os.listdir(folder)) != [name]:
            raise StepServiceError("render_failed")
        return f.read(OUTPUT_MAX + 1)


def renderer(root: str):
    def render(fmt: str, data: bytes) -> dict:
        resolver = project_config.resolver(root)
        folder = tempfile.mkdtemp(prefix="openhora-export-")
        try:
            source, out = os.path.join(folder, "input"), os.path.join(folder, "out")
            os.mkdir(out, 0o700)
            fd = os.open(source, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            try:
                done = resolver.call(EXPORTER_CLASS, "render", ["--format", fmt, "--input", source, "--out-dir", out], root=root,
                                     timeout=EXPORTER_TIMEOUT, env=resolver.provider_environment(EXPORTER_CLASS, None, ()))
            except resolver.ProviderCallError as e:
                raise StepServiceError("not_configured" if e.kind == "not-configured" else "render_failed") from None
            tools = done.get("tool_versions") if isinstance(done, dict) and isinstance(done.get("tool_versions"), dict) else {}
            return {"output": _read_output(out, f"output.{fmt}"), "tool_versions": tools}
        finally:
            shutil.rmtree(folder, ignore_errors=True)
    return render


# --- package V1b1: the media store and the media engine ---------------------------------------------------------------------------------------------

MEDIA_ENGINE_CLASSES = {"transcriber:speech": ("transcribe", "prosody"),
                        "renderer:video": ("analyse", "base", "align", "check", "render", "cover", "still", "preview", "verify",
                                           "block-params", "storyboard", "asset-sheet", "scan", "audio-normalise", "draft", "grade-picture")}     # block-params: the renderer's checker of a block's parameters, on the host, for "Add an animation" (V1b3, VD15); storyboard: a still per beat of a post's script, no recording (V5-1, VD14; runtime/ops_media_storyboard.py asks the ffmpeg engine only)
MEDIA_RENDERER_CLASS = "renderer:video"
MEDIA_REFERENCES = ("shared/references/video-presets.json",)      # the workbench files a media step may name for the engine
MEDIA_SETTINGS = ("transcriber_model", "language", "renderer", "loudness")                # the `media` settings of a project (the defaults are the kind's: runtime/step_media.py)
MEDIA_CHECKER_SKILL, MEDIA_CHECKER_SCRIPT = "mkt-social-copy", "check_script.py"      # the checker the renderer's `align` stages and runs in its container; named, never imported
PLATFORM_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")
PLATFORM_FILE_MAX = 1024 * 1024
REFUSAL_LINE = re.compile(r"refused: ([a-z_]{1,40}) ([A-Za-z0-9_.:\[\]-]{1,80})")   # the renderer's first line of a refusal (providers/renderer/ffmpeg.py main)
REASON_VERBS = ("block-params", "audio-normalise", "draft")      # the verbs whose closed refusal is kept: `block-params` names a parameter the person typed, `audio-normalise` (VQ-P5-2) a code of its closed list (audio_type, audio_too_long, audio_unreadable, audio_corrupt) and the field `input`, never a value, `draft` (VQ-P11) the code `draft_unsupported` of an engine that cannot draft


def _media_error(e) -> "StepServiceError":
    return StepServiceError(e.code if isinstance(getattr(e, "code", None), str) else "unreadable")


class MediaStore:
    """The media store (runtime/media.py) for the media step kind: the recording's files by closed names, the binding of the recording to the task, the
    platform's data file and the few workbench files the engine may be handed. Every `media.MediaError` is a `StepServiceError` of the same code."""

    def __init__(self, ctx: dict):
        self._ctx, self._cfg = ctx, ctx["cfg"]
        self._data, self._root = ctx["cfg"]["data_dir"], os.path.dirname(HERE)

    def catalogue(self) -> dict:
        """The block catalogue as data (runtime/media_animation.py read_catalogue) of this checkout: a read, no write and no provider call. `media_animation.CatalogueError` is
        raised as it is; the step kind maps it to its own failure."""
        import media_animation      # inside the method: media_animation imports this module, so a module-level import would be circular
        return media_animation.read_catalogue(self.root())

    def stock_scan(self, rid: str) -> dict:
        """P9-a's scan of the media set's files, as `media_stock.read_scan` cleaned it, {sha256: entry}: a read for the scan of a finished render (VQ-P9b-2), which hands the engine
        the lines and codes a picture already showed the person. Nothing is written; no entry (no stock folder, an unreadable file) is an empty dict."""
        try:
            return dict(media_stock.read_scan(self._data, rid)["assets"])
        except Exception:      # the scan of a set is a warning: a file that cannot be read declares nothing
            return {}

    def audio_items(self, ids) -> dict:
        """The library items (runtime/audio_library.py) named by `ids`, {id: item}: a read for the sounds of a video (VQ-P5-2). An id the library does not hold is `not_found`; a damaged index
        is `unreadable`. Nothing is written."""
        try:
            held = {i["id"]: i for i in audio_library.items(self._data)}
        except audio_library.LibError as e:
            raise StepServiceError(e.code if e.code in ("not_found",) else "unreadable") from None
        if any(i not in held for i in ids):
            raise StepServiceError("not_found")
        return {i: dict(held[i]) for i in ids}

    def audio_listing(self) -> list:
        """Every item of the library (runtime/audio_library.py), for the pre-fill of a new review's sounds (VQ-P5-4a): a read; `unreadable` for a damaged index. Nothing is written."""
        try:
            return [dict(i) for i in audio_library.items(self._data)]
        except audio_library.LibError:
            raise StepServiceError("unreadable") from None

    def sound_guide(self) -> dict:
        """The checked sound guide of the workbench the project names (runtime/sound_guide.py): `not_found` when the checkout has none, `unreadable` when it does not match. A read."""
        try:
            return sound_guide.load(self._cfg.get("workbench") or self.root())
        except sound_guide.GuideError as e:
            raise StepServiceError("not_found" if e.code == "guide_missing" else "unreadable") from None

    def audio_path(self, item: dict) -> str:
        """The path of a library item's file, for the render's `--audio` flag (a plain file opened without following a link)."""
        try:
            return audio_library.path_of(self._data, item)
        except audio_library.LibError as e:
            raise StepServiceError("not_found" if e.code == "not_found" else "unreadable") from None

    def audio_sha256(self, item: dict) -> str:
        """The sha256 of a library item's file as it is now."""
        try:
            return audio_library.sha256_of(self._data, item)
        except audio_library.LibError as e:
            raise StepServiceError("not_found" if e.code == "not_found" else "unreadable") from None

    def source_warnings(self, names) -> dict:
        """{source: warning} for the sources among `names` whose data file carries a warning (VQ-P5-3b: a sound drawn from such a source puts the warning in the delivery, once per source). Read
        as data from the workbench the project's configuration names, else the checkout this store runs from; a source with none, or one that cannot be read, is left out."""
        out, root = {}, self._cfg.get("workbench") or self.root()      # the project's own workbench root, the one the find read the source's file from
        for name in names:
            found = media_stock.warning_of(root, name) if isinstance(name, str) else None
            if found:
                out[name] = found
        return out

    def keep_sounds(self, task: int, rid: str, rows: list, warnings=()) -> None:
        """The licence rows of the sounds a render drew, kept as long as the credits record (a year; the render's own record lasts as long as the recording): this computer's page reads them
        (`video-credits`). With no rows the earlier record of the task goes."""
        try:
            if rows:
                media_stock.write_credits(self._data, task, media_stock.sounds_record(task, rid, rows, warnings=warnings), media_stock.SOUNDS_FOLDER)
            else:
                media_stock.remove_credits(self._data, task, media_stock.SOUNDS_FOLDER)
        except media_stock.StockError:
            raise StepServiceError("unreadable") from None

    def raw(self, rid: str) -> str:
        try:
            raw = media.load(self._data, rid)["raw"]
            if raw is None:
                raise StepServiceError("stale")
            return media.path_of(self._data, rid, raw["name"])
        except media.MediaError as e:
            raise _media_error(e) from None

    def path(self, rid: str, name: str, must_exist: bool = True) -> str:
        try:
            return media.path_of(self._data, rid, name, must_exist=must_exist)
        except media.MediaError as e:
            raise _media_error(e) from None

    def folder(self, rid: str) -> str:
        try:
            return media.folder_of(self._data, rid)
        except media.MediaError as e:
            raise _media_error(e) from None

    def read(self, rid: str, name: str, limit=None) -> bytes:
        try:
            return media.read_work(self._data, rid, name) if limit is None else media.read_work(self._data, rid, name, limit)
        except media.MediaError as e:
            raise _media_error(e) from None

    def write(self, rid: str, name: str, data: bytes) -> str:
        try:
            return media.write_work(self._data, rid, name, data)
        except media.MediaError as e:
            raise _media_error(e) from None

    def write_new(self, rid: str, name: str, data: bytes):
        """Write a work file only when it is not there (an exclusive create): the sha256, or None when it already existed and nothing was changed."""
        try:
            return media.create_work(self._data, rid, name, data)
        except media.MediaError as e:
            raise _media_error(e) from None

    def remove(self, rid: str, names) -> int:
        patterns = {p.pattern: p for p in (media.RENDER, media.COVER, media.STILL, media.PREVIEW, media.DRAFT)}
        items = [patterns.get(n, n) if isinstance(n, str) else n for n in names]      # a pattern string is compiled here; a name stays a name
        try:
            return media.remove_work(self._data, rid, items)
        except media.MediaError as e:
            raise _media_error(e) from None

    def sha256(self, rid: str, name: str) -> str:
        try:
            return media.sha256_of(self.path(rid, name))
        except media.MediaError as e:
            raise _media_error(e) from None

    def draft_seen_by(self, actor) -> bool:
        """Whether an answer by `actor` (the store's text: `terminal`, `page`, `page-lan`, `messaging:<platform>:<profile>:<id>`, ...) can be the person's word on a draft: only the terminal, the page
        on this computer, and a messaging sender who holds the grant under which a draft goes to a phone (`messaging-preview`, checked now against the accepted configuration) saw the draft."""
        if actor in ("terminal", "page"):
            return True
        parts = actor.split(":", 3) if isinstance(actor, str) else []
        if len(parts) != 4 or parts[0] != "messaging" or not parts[1] or not parts[3]:
            return False
        return operations.preview_held(self._cfg["channels"], f"{parts[1]}:{parts[3]}")

    def reference_sha256(self, rel: str) -> str:
        """The sha256 of one of the repository's reference files the media kind may name (VQ-P11-2: an input of a draft)."""
        try:
            return media.sha256_of(self.reference(rel))
        except media.MediaError as e:
            raise _media_error(e) from None

    def platform_sha256(self, platform: str) -> str:
        """The sha256 of a platform's data file (VQ-P11-2: an input of a draft)."""
        try:
            return media.sha256_of(self.platform_path(platform))
        except media.MediaError as e:
            raise _media_error(e) from None

    def settle_cover(self, rid: str, name: str) -> str:
        """Give a cover the engine wrote under a temporary cover name its final name, `cover-<sha256[:12]>.png` of its own bytes, as the delivery
        document requires. Returns the final name."""
        try:
            path = self.path(rid, name)
            final = f"cover-{media.sha256_of(path)[:12]}.png"
            if final != name:
                os.replace(path, self.path(rid, final, must_exist=False))
            return final
        except media.MediaError as e:
            raise _media_error(e) from None
        except OSError:
            raise StepServiceError("unreadable") from None

    def bind(self, rid: str, task_id: int) -> dict:
        ctx = self._ctx

        def may_replace(old: int) -> bool:
            try:
                return core._stored(ctx, ctx["store"].task_get, old)["state"] in ("cancelled", "failed")
            except core.OpsError:      # the old task is gone: nothing works on the recording
                return True
        try:
            return media.bind_task(self._data, rid, task_id, may_replace=may_replace)
        except media.MediaError as e:
            raise _media_error(e) from None

    def platform_path(self, platform: str) -> str:
        if not isinstance(platform, str) or not PLATFORM_NAME.fullmatch(platform):
            raise StepServiceError("not_found")
        return os.path.join(self._root, "shared", "references", "platforms", f"{platform}.json")

    def platform_file(self, platform: str) -> dict:
        path = self.platform_path(platform)
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as f:
                data = json.loads(f.read(PLATFORM_FILE_MAX + 1).decode("utf-8"))
        except OSError:
            raise StepServiceError("not_found") from None
        except (ValueError, UnicodeDecodeError, RecursionError):
            raise StepServiceError("unreadable") from None
        if not isinstance(data, dict):
            raise StepServiceError("unreadable")
        return data

    def reference(self, rel: str) -> str:
        if rel not in MEDIA_REFERENCES:
            raise StepServiceError("refused")
        return os.path.join(self._root, *rel.split("/"))

    def checker(self) -> str:
        return isolated.skill_script(self._root, MEDIA_CHECKER_SKILL, MEDIA_CHECKER_SCRIPT)

    def root(self) -> str:
        return self._root

    def setting(self, name: str):
        """The project's `media.<name>`, or None when it names none (the kind has the defaults)."""
        found = self._cfg.get("media")
        return found.get(name) if name in MEDIA_SETTINGS and isinstance(found, dict) else None

    def renderer(self):
        """The implementation of `renderer:video` the project's `media.renderer` names, or None when it is absent or `auto` (the resolver decides)."""
        found = self.setting("renderer")
        return None if found is None or found == "auto" else found


class MediaEngine:
    """The two engines of the media step, through the resolver: the transcriber and the renderer, a closed list of verbs each, the class's default
    implementation, or, for `renderer:video`, the implementation the project's `media.renderer` names. It reads no credential and keeps no reason,
    except the closed refusal line of `block-params` (a code and a field name, never a value)."""

    CLASSES = MEDIA_ENGINE_CLASSES

    def __init__(self, root: str, renderer=None):
        self._root = root
        self._renderer = renderer

    def call(self, cls: str, verb: str, args, timeout: int) -> dict:
        if cls not in self.CLASSES or verb not in self.CLASSES[cls]:
            raise StepServiceError("refused")
        resolver = project_config.resolver(self._root)
        named = {"implementation": self._renderer} if cls == MEDIA_RENDERER_CLASS and self._renderer else {}
        try:
            done = resolver.call(cls, verb, list(args), root=self._root, timeout=timeout, env=resolver.provider_environment(cls, None, ()), **named)
        except resolver.ProviderCallError as e:
            if e.kind == "not-configured":
                raise StepServiceError("not_configured") from None
            if verb == "scan" and e.kind == "timeout":      # VQ-P9b-2: the scan of a finished render names its timeout, so the delivery can say why it was not checked
                raise StepServiceError("engine_failed", "timeout") from None
            if e.kind != "usage" and e.exit_code == 1:
                found = REFUSAL_LINE.search(getattr(e, "stderr_tail", "") or "") if verb in REASON_VERBS else None
                reason = found.group(1) + " " + found.group(2) if found else ""
                raise StepServiceError("refused", reason) from None
            raise StepServiceError("refused" if e.kind == "usage" else "engine_failed") from None
        if not isinstance(done, dict):
            raise StepServiceError("engine_failed")
        return done


# --- package W4a: the files of the person's own accounts ------------------------------------------------------------------------------------------

WRITER_FILES_CLASS = "writer:files"
FILES_READ_VERB = "file-meta"        # the one verb of a writer of files this module starts: a read
FILES_SECRETS = {"google": "GOOGLE_ACCOUNT_TOKEN", "microsoft": "MICROSOFT_ACCOUNT_TOKEN"}
FILES_TIMEOUT = 120


class FilesReader:
    """The writers of files, for one read: `file-meta`. The writer starts with the minimum environment and the one account secret of the account, reads one
    file (or looks for a name in a folder) and prints what it saw. It sends GET only, and nothing here can start another verb of it."""

    def __init__(self, cfg: dict, root: str):
        self._cfg, self._root = cfg, root

    def meta(self, account: str, args: list) -> dict:
        implementation = files_document.IMPLEMENTATION.get(account)
        if implementation is None:
            raise StepServiceError("refused", "the account is google or microsoft")
        resolve = project_config.resolver(self._root)
        entry = project_config.account_entry(self._cfg, account)
        if entry is None:
            raise StepServiceError("not_configured", project_config.clean_name(account, 20))
        args = list(args) + ["--account", entry["address"]]      # the writer reads only with the token of this account
        try:
            return resolve.call(WRITER_FILES_CLASS, FILES_READ_VERB, args, root=self._root, implementation=implementation, timeout=FILES_TIMEOUT,
                                env=resolve.provider_environment(WRITER_FILES_CLASS, None, (FILES_SECRETS[account],)))
        except resolve.ProviderCallError as e:
            if e.kind == "not-configured":
                raise StepServiceError("not_configured", e.reason) from None
            raise StepServiceError("refused" if e.exit_code == 1 or e.kind == "usage" else "provider_failed", e.reason) from None


class FileGrant:
    """The grant of a folder, asked again (slice R2-A): is this file under that configured folder, by the walk the search makes (runtime/ops_file_read.py `locate`)? A reader of the
    person's own folders through the documents providers; it writes nothing."""

    def __init__(self, cfg: dict):
        self._cfg = cfg

    def locate(self, account: str, root: str, ident: str):
        import ops_file_read  # noqa: PLC0415  (loaded when a trash is prepared)
        return ops_file_read.locate(self._cfg, account, root, ident)


class HeldFiles:
    """The files a listed sender sent through a messaging app and that wait for an answer (ATT-1), as a step kind may ask about one: what it is, never the
    sender. It reads the bytes of the held file to check them against the hash the hold recorded, and keeps nothing."""

    def __init__(self, cfg: dict):
        self._cfg = cfg

    def meta(self, attachment_id: int) -> dict:
        ctx = core.context(self._cfg["project"])
        try:
            row = ctx["store"].attachment_get(ctx["conn"], attachment_id)
        except ctx["store"].StoreError:
            raise StepServiceError("gone", "no such file") from None
        if row["status"] != "held":
            raise StepServiceError("gone", row["status"])
        data = attachments.read_held(self._cfg["data_dir"], attachment_id)
        if data is None or len(data) != row["bytes"] or row["sha256"] != files_document.sha(data):
            raise StepServiceError("gone", "the held file is not there as it was kept")
        return {"id": row["id"], "name": row["name"], "bytes": row["bytes"], "sha256": row["sha256"], "kind": row["kind"]}


class FileSources:
    """The registered sources, for a replace: the type, the origin and the version of the newest copy the person read."""

    def __init__(self, cfg: dict):
        self._cfg = cfg

    def lookup(self, source_id: str):
        ctx = core.context(self._cfg["project"])
        try:
            row = sources.public_row(ctx["store"].source_get(ctx["conn"], source_id))
            latest = ctx["store"].source_latest(ctx["conn"], source_id)
        except ctx["store"].StoreError:
            return None
        return {"type": row["type"], "origin": row["origin"], "origin_version": latest.get("origin_version") if latest else None}


class AccountTargets:
    """The project's accepted `accounts` (runtime/project_config.py): the address of an account and the id of a folder it lists. Whatever the account's token
    could reach, only what the file lists is a target (limit L55)."""

    def __init__(self, cfg: dict):
        self._cfg = cfg

    def address(self, account: str) -> str:
        entry = project_config.account_entry(self._cfg, account)
        if entry is None:
            raise StepServiceError("not_configured", project_config.clean_name(account, 20))
        return entry["address"]

    def target(self, account: str, section: str, name=None) -> str:
        ident, why = project_config.account_target(self._cfg, account, section, name)
        if why:
            raise StepServiceError("refused", why)
        return ident


# --- package V7c: the check of the reference fetcher's tool ----------------------------------------------------------------------------------------

TOOL_CHECK_CLASS = "fetcher:video"
TOOL_CHECK_VERB = "pin-latest"       # the one verb this service starts: a literal, never an argument
TOOL_CHECK_TIMEOUT = 60
TOOL_CHECK_KEYS = ("ok", "current", "latest", "newer", "published_at", "size", "sha256")


class ToolCheck:
    """The reference fetcher's `pin-latest`, for the routine that tells the person a newer release exists. It has one method, which takes nothing:
    the verb is TOOL_CHECK_VERB and the arguments are empty, so no caller can reach `pin-raise` (which writes a pin), `build` (which downloads) or any
    verb that fetches. The provider starts with the minimum environment of its class. The answer is closed to the keys of TOOL_CHECK_KEYS."""

    def __init__(self, root: str):
        self._root = root

    def latest(self) -> dict:
        resolver = project_config.resolver(self._root)
        try:
            done = resolver.call(TOOL_CHECK_CLASS, TOOL_CHECK_VERB, [], root=self._root, timeout=TOOL_CHECK_TIMEOUT,
                                 env=resolver.provider_environment(TOOL_CHECK_CLASS, None, ()))
        except (resolver.UnknownClass, resolver.Unresolved):
            raise StepServiceError("not_configured") from None
        except resolver.ProviderCallError as e:
            raise StepServiceError("not_configured" if e.kind == "not-configured" else "check_failed") from None
        if not isinstance(done, dict):
            raise StepServiceError("check_failed")
        return {k: done.get(k) for k in TOOL_CHECK_KEYS}


class ChatNotice:
    """A line to the chats the project lists (package PB20): what a step says when it ends a run with nothing to ask, such as a week with no post planned. It is a
    reminder due now for each listed sender (runtime/ops_reminders.py), so it goes where every reminder goes: to that sender's own chat, through the messaging
    bridge, under the sender's own policy (a sender that does not hold the group `reminders` is not told) and the project's notices (`count` sends no words). It is a
    notice and never an effect: nothing is done in the world."""

    WHEN = "in 1m"

    def __init__(self, ctx: dict):
        self._ctx = ctx

    def send(self, text: str) -> int:
        """Make the reminder for each listed sender; returns how many were made. A sender the policy or a cap refuses is skipped."""
        cfg, made = self._ctx["cfg"], 0
        for platform, listed in sorted(((cfg.get("messaging") or {}).get("senders") or {}).items()):
            for ident in listed:
                try:
                    ops_reminders.remind(cfg["project"], when=self.WHEN, text=text, to=f"{platform}:{ident}")
                except core.OpsError:
                    continue
                made += 1
        return made


class WeekPosts(ops_step_week.WeekPosts):
    """The posts of a week (package PB22): runtime/ops_step_week.py, with this module's error class."""

    def __init__(self, ctx: dict, task_id=None):
        super().__init__(ctx, StepServiceError, task_id)


def script_provider(cfg: dict, verb: str):
    """A function(args, timeout) that calls the one verb `verb` ("run" or "deps", fixed here, so that the caller passes none) of the
    provider of script:project, through providers/resolve.py of the project's workbench, in a process that has the minimum environment
    and no secret. Nothing is resolved until it is called; the provider's error is not caught (the kind turns it into its closed word)."""
    def call(args: list, timeout: int) -> dict:
        resolver = project_config.resolver(cfg["workbench"])
        return resolver.call(SCRIPT_CLASS, verb, list(args), root=cfg["workbench"], timeout=timeout + SCRIPT_CALL_MARGIN,
                             env=resolver.provider_environment(SCRIPT_CLASS, None, ()))
    return call


def services(ctx: dict) -> dict:
    """The services of the Context for the task a process runs: `ctx` is the operations layer's context (ops_core.context)."""
    cfg, root = ctx["cfg"], os.path.dirname(HERE)
    return {"config": cfg, "documents": DocumentsReader(cfg, root), "source_pin": source_pin(cfg["project"]), "effect_files": EffectFiles(cfg),
            "outbox": OutboxReader(cfg, root), "publisher": PublisherReader(cfg, root), "render": renderer(root), "calendar_read": CalendarReader(ctx),
            "files_read": FilesReader(cfg, root), "file_grant": FileGrant(cfg), "held_files": HeldFiles(cfg), "file_source": FileSources(cfg), "accounts": AccountTargets(cfg), "account_mail": AccountMailReader(ctx), "mailbox_read": MailboxReader(ctx), "tasks_read": TasksReader(ctx),
            "media_store": MediaStore(ctx), "media_engine": MediaEngine(root, MediaStore(ctx).renderer()), "tool_check": ToolCheck(root),
            "published_posts": PublishedPosts(cfg, root), "notice": ChatNotice(ctx), "week": WeekPosts(ctx), "design_decision": ops_step_decision.DesignDecisions(ctx, StepServiceError), "week_platform": week_network.Platforms(), "handover": ops_step_handover.HandOvers(ctx, StepServiceError),
            "script_call": script_provider(cfg, "run"), "deps": script_provider(cfg, "deps"), "evidence_base": lambda: ops_sources._evidence_base()}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
