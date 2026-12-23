# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The messaging bridge's access to a messenger provider (class messenger:<platform>, providers/messenger/README.md):
the four verbs as methods, started through providers/resolve.py, the one function that resolves a class and runs a
provider's verb. The bridge names no implementation: the class, and the platform as a parameter, choose it.

The neutral message is handed to the provider in a file of mode 0600 that is removed afterwards. The provider reads its
own credential; nothing here sees or passes one.

A provider that declares `listen: true` is not called once per verb: the Messenger starts its `listen` verb once and keeps
it (`ListenSession`, the protocol in providers/messenger/README.md). Updates arrive from its output, a send is a request
on its input answered on its output, and a provider that exits is started again with a backoff, or stops the bridge when
it says it is not configured.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import importlib.util
import itertools
import json
import os
import queue
import re
import signal
import sys
import tempfile
import threading
import time
import unicodedata
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import person_text  # noqa: E402  (the same folder: the highest limit of a person's text)

ROOT = os.path.dirname(HERE)
CAPABILITY_KEYS = {"max_text": int, "buttons": bool, "max_buttons": int, "max_button_label": int, "lists": bool,
                   "max_list_rows": int, "url_buttons": bool, "reply_context": bool, "documents": bool}
OPTIONAL_KEYS = {"listen": bool, "actions_need_reply": bool, "attachments": bool, "max_attachment_bytes": int, "typing": bool,
                 "send_files": bool, "max_send_bytes": int, "max_photo_bytes": int, "photo_types": list, "send_types": list,
                 "max_video_bytes": int, "video_types": list}   # a capability a provider may leave out; absent is stored as False (0 for a number)
# actions_need_reply: the bridge acts on a typed approve, reject, release or answer only when the update is a reply to the card of that decision
# (e-mail: an address proves little, and a reply that names the card's random Message-ID also proves the card reached the person)
# attachments: the provider maps a file a sender sends into the update's `attachments` and serves `fetch-attachment` (and the listen op `fetch`); without it the bridge
# typing: the provider serves the verb `typing --chat <id>` (the platform's "typing..." indicator, S10); a platform without it is simply not asked
# sends no attachment intent anywhere and answers "This app's connection does not take files yet." max_attachment_bytes: the most the platform serves for one file (0: none said)
# send_files (S18): the provider takes a `file` entry in the neutral message and sends the file at its path, as a photo or as a document; max_send_bytes the most it sends as a document, max_photo_bytes the most as a
# photo, photo_types the image types (subtypes read from the bytes: png, jpeg...) it shows as a photo, send_types the types of file it takes at all; without send_files no file is ever handed to it
# video (V1d-2): max_video_bytes the most it sends as a video (the preview of a delivery), video_types the video types (the subtype read from the bytes: mp4) it takes; absent: it sends no video
SEND_SECONDS = 60
FILE_SEND_EXTRA = 120              # seconds more for a send with a file: a provider makes up to four calls of its own (the text, its plain resend, the file; Telegram: 30 s each), so the bridge never gives up before it does
TYPING_SECONDS = 15                # the typing indicator is a small call; the bridge does not wait for it
MAX_LINE = 1 << 20                 # the longest line of the listen protocol, either way, without its newline
READY_SECONDS = 180                # the first start of a provider with pinned dependencies installs them
BACKOFF = (1.0, 300.0)             # the first wait before a restart and its ceiling; each wait doubles the last
RESET_AFTER = 600.0                # a provider ready this long has earned the first wait again
MAX_STARTS = 200                   # starts per rolling window: a platform may reset a credential that connects too often
START_WINDOW = 86400.0
GONE_LINE = "gone"                 # the last non-empty line of stderr of a `fetch-attachment` that exits 1 for a reference the platform no longer serves
FETCH_SECONDS = 150                # one fetch of an attachment (the provider's own limit is 120 s; the connect, the stream and the hash fit in the rest)
ATTACHMENTS_MAX = 10               # elements of an update's `attachments`
ATTACHMENT_NAME_MAX = 1024         # characters of a name an update may carry (the bridge cuts it to 100 for a person)
ATTACHMENT_TYPE_MAX = 127          # a media type is `type/subtype` of at most 127 characters (RFC 6838)
MEDIA_TYPE = re.compile(r"[a-z0-9][a-z0-9!#$&^_.+-]*/[a-z0-9][a-z0-9!#$&^_.+-]*")
MEDIA_WORDS = ("photo", "voice", "video", "audio", "sticker")     # what a provider names a medium it has no media type for (attachments.MEDIA_KINDS)
STDIN_WAIT, TERM_WAIT = 10.0, 5.0  # the stop: after stdin ends, then after SIGTERM, before SIGKILL
UPDATE_QUEUE = 1000
STDERR_TAIL = 300
ERROR_KINDS = ("usage", "not-configured", "failed", "paused", "skipped", "too-large")   # "skipped" and "too-large" are not the state of the run: a message the provider gave up (ListenSession.take_unread) or one over its limit (take_too_large)
ANSWER_KINDS = ("usage", "not-configured", "failed", "deferred", "gone")   # "paused" is an error-event kind only: a send answer cannot be paused today; the kinds of a send or a fetch that did not go out; "gone" is a fetch of a reference the platform no longer serves; "deferred" is not an error: the platform cannot take it yet and the bridge keeps the card
PAUSED_WAIT = 300.0                # a provider that exits 3 after an error event of kind "paused" (its session is gone) is asked again after this
PAUSED_REPEAT = 86400.0            # the line that says it is paused is written again this often while it stays paused


class Sent(str):
    """The id of the message a send answered, a str as it always was, with `document_failed`: true when the text went out and the document that
    was to follow it did not (the provider's answer says so). A card whose approval needs its whole text delivered reads it
    (messaging_bridge.send_card): the id alone never said the document arrived."""

    def __new__(cls, value, document_failed: bool = False):
        found = super().__new__(cls, value)
        found.document_failed = bool(document_failed)
        return found


class MessengerError(Exception):
    """A provider verb failed. `kind` is the resolver's word (usage, not-configured, failed, timeout)."""

    def __init__(self, kind: str, reason: str):
        super().__init__(f"{kind}: {reason}")
        self.kind, self.reason = kind, reason


def resolver(root: str = ROOT):
    path = os.path.join(root, "providers", "resolve.py")
    name = "workbench_messaging_resolve"
    module = sys.modules.get(name)
    if module is None or getattr(module, "__file__", None) != path:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return module


class Messenger:
    def __init__(self, platform: str, root: str = ROOT, implementation=None, session_options=None):
        self.platform, self.root, self.implementation = platform, root, implementation
        self.module = resolver(root)
        self._caps = None
        self.session = None                  # a ListenSession, once open_session started one
        self.session_options = session_options or {}
        self.deliveries = None               # messaging_delivery.Deliveries, set by the bridge's shell before open_session

    def _call(self, verb: str, args: list, timeout: int = SEND_SECONDS) -> dict:
        try:
            return self.module.call(f"messenger:{self.platform}", verb, ["--platform", self.platform, *args], root=self.root,
                                    implementation=self.implementation, timeout=timeout)
        except self.module.ProviderCallError as e:
            if verb == "fetch-attachment" and e.kind == "failed" and getattr(e, "exit_code", None) == 1 and getattr(e, "stderr_last", None) == GONE_LINE:
                raise MessengerError("gone", "the platform no longer serves the file") from None      # exit 1 and the LAST non-empty line of stderr is exactly `gone`
            raise MessengerError(e.kind, e.stderr_tail or e.reason) from None

    def capabilities(self) -> dict:
        """The provider's capabilities, read once and checked: every key present with the right type."""
        if self._caps is None:
            found = self._call("capabilities", [])
            for key, kind in CAPABILITY_KEYS.items():
                if type(found.get(key)) is not kind:
                    raise MessengerError("failed", f"capabilities lacks {key}")
            for key, kind in OPTIONAL_KEYS.items():
                if key in found and type(found[key]) is not kind:
                    raise MessengerError("failed", f"capabilities has a {key} that is not a {kind.__name__}")
            if found.get("max_attachment_bytes", 0) < 0:
                raise MessengerError("failed", "capabilities has a max_attachment_bytes below 0")
            if found.get("max_send_bytes", 0) < 0 or found.get("max_photo_bytes", 0) < 0:
                raise MessengerError("failed", "capabilities has a send limit below 0")
            self._caps = {key: found[key] for key in CAPABILITY_KEYS}
            self._caps.update({key: found.get(key, kind()) for key, kind in OPTIONAL_KEYS.items() if kind is not bool})
            self._caps.update({key: found.get(key, False) for key, kind in OPTIONAL_KEYS.items() if kind is bool})
        return self._caps

    def open_session(self, log=None) -> None:
        """For a provider that listens: start its long-lived verb. A provider that does not listen: nothing."""
        if self.session is None and self.capabilities()["listen"]:
            self.session = ListenSession(self.module, self.platform, self.root, self.implementation, log=log,
                                         **{"deliveries": self.deliveries, **self.session_options})
            self.session.start()

    def close_session(self) -> None:
        if self.session is not None:
            self.session.close()

    def take_unread(self) -> int:
        """How many messages the provider gave up since the last call (error events of kind `skipped`), and forget them. 0 for a provider that
        does not listen: a provider that is polled writes no events."""
        return self.session.take_unread() if self.session is not None else 0

    def take_too_large(self) -> int:
        """How many messages the provider set aside for their size since the last call (error events of kind `too-large`), and forget them. 0 for a
        provider that does not listen."""
        return self.session.take_too_large() if self.session is not None else 0

    def receive(self, offset: int, timeout: int) -> dict:
        if self.session is not None:
            raise MessengerError("usage", "a provider that listens delivers its updates on its own; receive does not apply")
        found = self._call("receive", ["--offset", str(int(offset)), "--timeout", str(int(timeout))], timeout=int(timeout) + 60)
        if not isinstance(found.get("updates"), list) or type(found.get("next_offset")) is not int:
            raise MessengerError("failed", "receive did not return updates and next_offset")
        return found

    def send(self, chat: str, message: dict) -> str:
        if self.session is not None:
            return self.session.send(chat, message)
        fd, path = tempfile.mkstemp(prefix="messenger-message-", suffix=".json")
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(message, f)
            found = self._call("send", ["--chat", str(chat), "--message-file", path], timeout=SEND_SECONDS + (FILE_SEND_EXTRA if message.get("file") else 0))
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass
        if not isinstance(found.get("message_id"), str):
            raise MessengerError("failed", "send did not return a message_id")
        return Sent(found["message_id"], found.get("document_failed") is True)

    def typing(self, chat: str) -> bool:
        """Show the platform's typing indicator in `chat` once (S10). False, and nothing asked, for a platform that does not declare `typing` and for a provider that listens
        (its protocol has no such op); a failed call is the caller's to ignore (MessengerError)."""
        if self.session is not None or not self.capabilities().get("typing"):
            return False
        self._call("typing", ["--chat", str(chat)], timeout=TYPING_SECONDS)
        return True

    def fetch(self, ref: str, out_dir: str, max_bytes: int) -> dict:
        """Ask the provider to fetch the attachment `ref` of this platform into `<out_dir>/content`, at most `max_bytes`. Returns {"bytes", "sha256"}, checked
        for shape. MessengerError `gone` when the platform no longer serves it. The bridge passes a reference the provider handed it in an update, a folder it made and
        a number: never an address."""
        if not isinstance(ref, str) or not ref or not isinstance(max_bytes, int) or isinstance(max_bytes, bool) or max_bytes < 1:
            raise MessengerError("usage", "a fetch names a reference and a positive byte cap")
        if self.session is not None:
            found = self.session.fetch(ref, out_dir, max_bytes)
        else:
            found = self._call("fetch-attachment", ["--ref", ref, "--out", out_dir, "--max-bytes", str(max_bytes)], timeout=FETCH_SECONDS)
        if type(found.get("bytes")) is not int or found["bytes"] < 0 or not isinstance(found.get("sha256"), str) or len(found["sha256"]) != 64 \
                or any(c not in "0123456789abcdef" for c in found["sha256"]):
            raise MessengerError("failed", "fetch did not return the byte count and the sha256")
        return {"bytes": found["bytes"], "sha256": found["sha256"]}

    def ack(self, action_ref: str) -> None:
        if self.session is not None:
            return   # a provider that listens acknowledges its own taps at once and has no ack request
        self._call("ack", ["--action-ref", str(action_ref)])



_REDACT = []


def redact_module():
    """scripts/redact.py of this checkout (the credential formats the scan and the skills share), loaded by path."""
    if not _REDACT:
        spec = importlib.util.spec_from_file_location("workbench_messaging_redact", os.path.join(ROOT, "scripts", "redact.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _REDACT.append(module)
    return _REDACT[0]


def line_of(value: dict) -> bytes:
    """One protocol line: ASCII JSON and a newline (what the bridge writes; the provider writes the same way)."""
    return json.dumps(value, ensure_ascii=True).encode("ascii") + b"\n"


def valid_update(raw):
    """The update the bridge handles, or None when `raw` is not one: a private chat, a non-empty sender and chat, and text,
    action and reply_to each a string or null. `action_ref` is always null here: the provider has already acknowledged. `forwarded` is
    always there, a boolean (`forwarded_of`). `text_length` is there only for a text the provider found too long to send, over the highest limit a project may set (person_text.CEILING): the text is then null."""
    if not isinstance(raw, dict) or raw.get("private") is not True:
        return None
    for key in ("sender", "chat"):
        if not isinstance(raw.get(key), str) or not raw[key]:
            return None
    for key in ("text", "action", "reply_to"):
        if raw.get(key) is not None and not isinstance(raw[key], str):
            return None
    out = {"sender": raw["sender"], "chat": raw["chat"], "private": True, "text": raw.get("text"), "action": raw.get("action"),
           "action_ref": None, "reply_to": raw.get("reply_to"), "forwarded": forwarded_of(raw)}
    if raw.get("attachments") is not None:
        found = valid_attachments(raw["attachments"])
        if found is None:
            return None
        if found:
            out["attachments"] = found      # the key is there only when the update carries a file
    if raw.get("text_length") is not None:      # INBOUND-TEXT-CAP: a text the provider did not send whole: only its length comes, never a part of it
        if type(raw["text_length"]) is not int or raw["text_length"] <= person_text.CEILING or raw.get("text") is not None or raw.get("action") is not None:
            return None
        out["text_length"] = raw["text_length"]
    if raw.get("missed") is True:      # a message nobody saw, told of and never served (messaging_stop): the mark comes with no word of it
        if any(raw.get(key) is not None for key in ("text", "action", "attachments")):
            return None
        out["missed"] = True
    return out


def forwarded_of(raw: dict) -> bool:
    """Whether the provider marked the update as forwarded (FWD): `forwarded` absent or `false` is no; `true`, and any other value (a string, a number, `null`), is yes. An
    unreadable mark fails closed: a forward is never a request, and a line wrongly taken for one costs the person one sentence."""
    return "forwarded" in raw and raw["forwarded"] is not False


def valid_attachments(raw):
    """The `attachments` of an update, checked, or None when they are not valid (the update is then dropped, logged by class): a list of at most ATTACHMENTS_MAX
    objects with `ref` (a string of 1 to 512 characters, opaque to the bridge), `name` (a string or null), `size` (a whole number of bytes, not a boolean, or null) and
    `type` (a string or null: a media type, or photo, voice, video, audio, sticker). Only these four keys are kept."""
    if not isinstance(raw, list) or len(raw) > ATTACHMENTS_MAX:
        return None
    out = []
    for item in raw:
        if not isinstance(item, dict) or not isinstance(item.get("ref"), str) or not 1 <= len(item["ref"]) <= 512:
            return None
        for key in ("name", "type"):
            if item.get(key) is not None and not isinstance(item[key], str):
                return None
        size = item.get("size")
        if size is not None and (type(size) is not int or size < 0):
            return None
        out.append({"ref": item["ref"], "name": clean_attachment_name(item.get("name")), "size": size, "type": clean_attachment_type(item.get("type"))})
    return out


def clean_attachment_name(name):
    """A name from a platform, as the bridge keeps it: control, format, separator and unassigned characters out (a bidirectional override cannot disguise an
    extension), white space collapsed, at most ATTACHMENT_NAME_MAX characters; None for none or for a name that leaves nothing."""
    if not isinstance(name, str):
        return None
    text = "".join(c if unicodedata.category(c) not in ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp") else " " for c in name[:4 * ATTACHMENT_NAME_MAX])
    return " ".join(text.split())[:ATTACHMENT_NAME_MAX] or None


def clean_attachment_type(kind):
    """A declared type, or None: `type/subtype` of at most ATTACHMENT_TYPE_MAX characters made of the characters a media type has (parameters after `;` are
    dropped), or one of MEDIA_WORDS. Anything else is not a type: the bytes decide what the file is."""
    if not isinstance(kind, str):
        return None
    word = kind[:ATTACHMENT_TYPE_MAX + 200].split(";", 1)[0].strip().lower()
    if word in MEDIA_WORDS:
        return word
    return word if len(word) <= ATTACHMENT_TYPE_MAX and MEDIA_TYPE.fullmatch(word) else None


class Run:
    """One start of the provider process, with the state only that start has."""

    def __init__(self, proc):
        self.proc = proc
        self.out = queue.Queue()      # (request id, line) for the writer thread; None ends it (stdin closes)
        self.ready_at = None
        self.code = None              # the exit code, once the process has exited
        self.reason = None            # the reason of the last error event it wrote
        self.kind = None              # and its kind (a word of ERROR_KINDS, else "other")
        self.tail = ""                # the last STDERR_TAIL characters it wrote to stderr
        self.threads = []
        self.stale = False            # set once the run has ended: a reader still stuck on its pipe feeds nothing

    @property
    def ready(self) -> bool:
        return self.ready_at is not None and self.code is None

    @property
    def exited(self) -> bool:
        return self.code is not None


class ListenSession:
    """One long-lived provider process that receives and sends (`listen`), kept running for as long as the bridge does.

    Threads per start: a writer (the only one that touches stdin), a reader (parses stdout, never blocks and never takes the
    writer's queue), a drain of stderr (keeps the last 300 characters, never logs them) and a watcher on `proc.wait()`
    (an exit is the leader's, never the end of stdout: a grandchild may keep that open). One supervisor thread starts the
    process, waits for `ready`, and decides after an exit: 2 or 3 stops the bridge (`fatal`), anything else starts again
    after a backoff. Delivery is at least once: a send in flight when the process dies fails, and the bridge sends the card
    again after the next ready. The options are injectable so tests need no clock."""

    def __init__(self, module, platform, root, implementation, log=None, ready_seconds=READY_SECONDS, send_seconds=SEND_SECONDS,
                 fetch_seconds=FETCH_SECONDS, backoff=BACKOFF, reset_after=RESET_AFTER, stdin_wait=STDIN_WAIT, term_wait=TERM_WAIT, max_starts=MAX_STARTS,
                 window=START_WINDOW, clock=time.monotonic, queue_size=UPDATE_QUEUE, env=None, join_wait=5.0,
                 paused_wait=PAUSED_WAIT, paused_repeat=PAUSED_REPEAT, deliveries=None):
        self.module, self.platform, self.root, self.implementation = module, platform, root, implementation
        self.log = log or (lambda text: print(text, file=sys.stderr, flush=True))
        self.ready_seconds, self.send_seconds, self.backoff, self.reset_after = ready_seconds, send_seconds, backoff, reset_after
        self.fetch_seconds = fetch_seconds
        self.stdin_wait, self.term_wait, self.max_starts, self.window = stdin_wait, term_wait, max_starts, window
        self.clock, self.env, self.join_wait = clock, env, join_wait
        self.paused_wait, self.paused_repeat, self.paused_logged = paused_wait, paused_repeat, None
        self.queue_size = queue_size
        self.deliveries = deliveries             # messaging_delivery.Deliveries, which records what the platform did not deliver; None: a log line only
        self.inbox = deque()                     # the updates, bounded by queue_size
        self.inbox_cv = threading.Condition()    # its own lock: the reader takes it for an instant and never waits on it
        self.woken = False
        self.skip_noted = False                  # one log line for a burst of skipped events, until the bridge takes the count
        self.unread = 0                          # messages the provider gave up (error events of kind "skipped") and the bridge has not taken; under inbox_cv
        self.too_large_noted = False             # the same, for the events of kind "too-large"
        self.too_large = 0                       # messages the provider set aside for their size (error events of kind "too-large") and the bridge has not taken; under inbox_cv
        self.cv = threading.Condition()          # guards run, closing, fatal, generation
        self.run = None
        self.closing = threading.Event()
        self.fatal = None                        # the sentence that stops the bridge, once there is one
        self.generation = 0                      # how many `ready` events have been seen
        self.waiting = {}                        # request id -> [Event, answer]
        self.waiting_lock = threading.Lock()     # its own lock: the reader never waits for anyone else's
        self.ids = itertools.count(1)            # keeps counting across restarts
        self.starts = deque()
        self.delay = backoff[0]
        self.full_noted = False
        self.undelivered_noted = False
        self.thread = None

    # --- the bridge's side -------------------------------------------------------------------------------------

    def start(self) -> None:
        self.thread = threading.Thread(target=self.supervise, name="listen-supervisor", daemon=True)
        self.thread.start()

    def is_ready(self) -> bool:
        with self.cv:
            return self.run is not None and self.run.ready and self.fatal is None

    def next_update(self, timeout: float):
        """The next update, or None when none came within `timeout` or the session's state changed (look again)."""
        with self.inbox_cv:
            if not self.inbox and not self.woken:
                self.inbox_cv.wait(max(0.0, timeout))
            self.woken = False
            return self.inbox.popleft() if self.inbox else None

    def wake(self) -> None:
        with self.inbox_cv:
            self.woken = True
            self.inbox_cv.notify_all()

    def take_unread(self) -> int:
        """The number of messages the provider gave up since the last call, and reset it. Only the count: what the provider said of them is never kept."""
        with self.inbox_cv:
            found, self.unread, self.skip_noted = self.unread, 0, False
            return found

    def take_too_large(self) -> int:
        """The number of messages set aside for their size since the last call, and reset it. Only the count."""
        with self.inbox_cv:
            found, self.too_large, self.too_large_noted = self.too_large, 0, False
            return found

    def send(self, chat: str, message: dict) -> str:
        with self.cv:
            run = self.run
            if self.closing.is_set() or run is None or not run.ready:
                raise MessengerError("failed", "the messenger provider is not ready")
        number = next(self.ids)
        line = line_of({"id": number, "op": "send", "chat": str(chat), "message": message})
        if len(line) - 1 > MAX_LINE:
            raise MessengerError("usage", "the message is over the limit of one protocol line")
        answer = self.request(run, number, line, "send", self.send_seconds + (FILE_SEND_EXTRA if message.get("file") else 0))
        if answer.get("ok") is True:
            return Sent(answer["message_id"], answer.get("document_failed") is True)
        raise MessengerError(answer.get("kind", "failed"), answer.get("reason", "the send failed"))

    def fetch(self, ref: str, out_dir: str, max_bytes: int) -> dict:
        """The listen op `fetch`: the provider downloads the attachment `ref` into `<out_dir>/content`, at most `max_bytes`, and answers {"bytes", "sha256"}; a failure
        is the same line as a send's (kind `gone` for a reference the platform no longer serves). The wait is `fetch_seconds`, not the send's."""
        with self.cv:
            run = self.run
            if self.closing.is_set() or run is None or not run.ready:
                raise MessengerError("failed", "the messenger provider is not ready")
        number = next(self.ids)
        line = line_of({"id": number, "op": "fetch", "ref": str(ref), "out": str(out_dir), "max_bytes": int(max_bytes)})
        answer = self.request(run, number, line, "fetch", self.fetch_seconds)
        if answer.get("ok") is True:
            return {"bytes": answer.get("bytes"), "sha256": answer.get("sha256")}
        raise MessengerError(answer.get("kind", "failed"), answer.get("reason", "the fetch failed"))

    def request(self, run, number: int, line: bytes, op: str, seconds: float) -> dict:
        """Write one request line and wait for its answer (the one path of a send and a fetch). The waiting entry remembers the op, so that the reader
        knows the shape of the answer it must be."""
        entry = [threading.Event(), None, op]
        with self.waiting_lock:
            self.waiting[number] = entry
        if run.exited or self.closing.is_set():   # exit_loop and close() set their flag before they fail the waiting requests, so one of them sees this request
            with self.waiting_lock:
                self.waiting.pop(number, None)
            raise MessengerError("failed", "the messenger provider exited or is stopping")
        run.out.put((number, line))
        if not entry[0].wait(seconds):
            with self.waiting_lock:
                self.waiting.pop(number, None)
            raise MessengerError("failed", "the messenger provider did not answer in time")
        return entry[1]

    def close(self) -> None:
        """Stop: close the provider's stdin, wait stdin_wait, SIGTERM to its group, wait term_wait, SIGKILL, by group only.
        The worst case is stdin_wait + term_wait + 2 s after the kill + 2 s for the supervisor: 19 s with the defaults, so
        the jobs' 120 s and this fit the service's 150 s (runtime/service_bridge.py)."""
        with self.cv:
            self.closing.set()
            run = self.run
            self.cv.notify_all()
        if run is not None and not run.exited:
            run.out.put(None)
            for sig, wait in ((None, self.stdin_wait), (signal.SIGTERM, self.term_wait), (signal.SIGKILL, 2.0)):
                if sig is not None:
                    self.signal_group(run, sig)
                if self.wait_exit(run, wait):
                    break
        end = time.monotonic() + 2.0
        if self.thread is not None:
            self.thread.join(2.0)
        for thread in run.threads if run is not None else []:      # what the provider wrote last reaches the inbox (messaging_stop)
            if thread.name == "listen-read_loop":
                thread.join(max(0.0, end - time.monotonic()))
        self.fail_waiting("the messenger provider was stopped")

    # --- the process -------------------------------------------------------------------------------------------

    def signal_group(self, run: Run, sig) -> None:
        try:
            os.killpg(run.proc.pid, sig)   # its own session: the group id is its pid
        except (ProcessLookupError, PermissionError):
            pass

    def wait_exit(self, run: Run, seconds: float) -> bool:
        end = self.clock() + seconds
        with self.cv:
            while not run.exited:
                left = end - self.clock()
                if left <= 0:
                    return False
                self.cv.wait(min(left, 0.2))
        return True

    def fail_waiting(self, reason: str) -> None:
        with self.waiting_lock:
            pending, self.waiting = self.waiting, {}
        for entry in pending.values():
            entry[1] = {"ok": False, "kind": "failed", "reason": reason}
            entry[0].set()

    def answer(self, number, answer: dict) -> bool:
        with self.waiting_lock:
            entry = self.waiting.pop(number, None)
        if entry is None:
            return False
        entry[1] = answer
        entry[0].set()
        return True

    def allow_start(self) -> bool:
        now = self.clock()
        while self.starts and now - self.starts[0] >= self.window:
            self.starts.popleft()
        if len(self.starts) >= self.max_starts:
            return False
        self.starts.append(now)
        return True

    def supervise(self) -> None:
        while not self.closing.is_set():
            if not self.allow_start():
                self.stop_bridge(f"the messenger provider was started {self.max_starts} times in 24 hours; the bridge stops so "
                                 "that the platform does not reset the bot's credential. Find why it keeps ending, then start the bridge again")
                return
            with self.cv:
                if self.closing.is_set():
                    return
                try:
                    proc = self.module.start(f"messenger:{self.platform}", "listen", ["--platform", self.platform], root=self.root,
                                             implementation=self.implementation, env=self.env)
                except self.module.ProviderCallError as e:
                    if e.kind == "not-configured":
                        self.fatal = e.reason
                        self.cv.notify_all()
                        self.wake()
                        return
                    proc = None
                    self.log(f"the messenger provider could not be started ({e.kind})")
                if proc is not None:
                    self.run = run = self.launch(proc)
            if proc is None:
                if not self.pause():
                    return
                continue
            self.watch(run)
            if self.closing.is_set():
                return
            code = run.code
            if run.ready_at is not None:
                self.paused_logged = None   # it was connected: the next pause is news again
            if code == 3 and run.kind == "paused":
                if not self.wait_paused(run):
                    return
                continue
            if code in (2, 3):
                self.stop_bridge(run.reason or run.tail or f"the messenger provider exited with {code}")
                return
            self.log(f"the messenger provider exited ({code}); starting it again")
            self.settle_delay(run)
            if not self.pause():
                return

    def wait_paused(self, run: Run) -> bool:
        """The provider's session is gone (exit 3 after an error event of kind "paused"): not fatal. This start is not charged to
        the ceiling, the backoff is left as it is, the reason is logged (again every paused_repeat seconds while it stays
        paused, never more often) and the provider is asked again after paused_wait seconds. False when the session is closing."""
        if self.starts:
            self.starts.pop()   # the timestamp of this start: the last one allow_start added
        now = self.clock()
        if self.paused_logged is None or now - self.paused_logged >= self.paused_repeat:
            self.paused_logged = now
            reason = redact_module().mask_secret_line(" ".join(str(run.reason or "no reason given").split()), limit=STDERR_TAIL)
            self.log(f"the messenger provider is paused and is asked again every {int(self.paused_wait)} seconds: {reason}")
        return not self.closing.wait(self.paused_wait)

    def settle_delay(self, run: Run) -> None:
        """The backoff starts again from its first wait only when the provider stayed ready for reset_after."""
        if run.ready_at is not None and self.clock() - run.ready_at >= self.reset_after:
            self.delay = self.backoff[0]

    def pause(self) -> bool:
        """The backoff before a restart. False when the session is closing."""
        wait, self.delay = self.delay, min(self.backoff[1], self.delay * 2)
        return not self.closing.wait(wait)

    def stop_bridge(self, reason: str) -> None:
        with self.cv:
            # the reason is shown to the person: whatever the provider wrote, credential formats and long key-like runs are masked
            text = redact_module().mask_secret_line(" ".join(str(reason).split()), limit=STDERR_TAIL)
            self.fatal = text or "the messenger provider stopped"
            self.cv.notify_all()
        self.wake()

    def launch(self, proc) -> Run:
        run = Run(proc)
        for target in (self.write_loop, self.read_loop, self.drain_loop, self.exit_loop):
            run.threads.append(threading.Thread(target=target, args=(run,), name="listen-" + target.__name__, daemon=True))
        for thread in run.threads:
            thread.start()
        return run

    def watch(self, run: Run) -> None:
        """Wait for ready (up to ready_seconds; missing it is a crash) and then for the exit; join the readers."""
        end, killed = self.clock() + self.ready_seconds, False
        with self.cv:
            while not run.exited and not self.closing.is_set():
                left = end - self.clock()
                if run.ready_at is None and not killed and left <= 0:
                    self.log("the messenger provider did not become ready in time; stopping it")
                    self.signal_group(run, signal.SIGKILL)
                    killed = True
                self.cv.wait(0.5 if run.ready_at is not None or killed else max(0.01, min(left, 0.5)))
        if run.exited and not self.closing.is_set():   # while closing there is no time for joins (see close)
            for thread in run.threads:
                thread.join(self.join_wait)
            run.stale = True
            if not any(t.is_alive() for t in run.threads):
                for stream in (run.proc.stdout, run.proc.stderr):
                    stream.close()

    def exit_loop(self, run: Run) -> None:
        code = run.proc.wait()
        self.signal_group(run, signal.SIGKILL)   # whatever it left behind
        with self.cv:
            run.code = code
            self.cv.notify_all()
        self.fail_waiting("the messenger provider exited")
        run.out.put(None)   # the writer ends and closes stdin
        self.wake()

    def write_loop(self, run: Run) -> None:
        stdin = run.proc.stdin
        while True:
            item = run.out.get()
            if item is None:
                break
            number, line = item
            if run.exited:
                self.answer(number, {"ok": False, "kind": "failed", "reason": "the messenger provider exited"})
                continue
            try:
                stdin.write(line)
                stdin.flush()
            except (OSError, ValueError):
                self.answer(number, {"ok": False, "kind": "failed", "reason": "the messenger provider's input is closed"})
        try:
            stdin.close()
        except (OSError, ValueError):
            pass

    def drain_loop(self, run: Run) -> None:
        stream = run.proc.stderr
        while True:
            try:
                chunk = stream.read1(4096)
            except (OSError, ValueError):
                break
            if not chunk:
                break
            run.tail = " ".join((run.tail + " " + chunk.decode("utf-8", "replace")).split())[-STDERR_TAIL:]

    def read_loop(self, run: Run) -> None:
        stream = run.proc.stdout
        while True:
            try:
                line = stream.readline(MAX_LINE + 1)
            except (OSError, ValueError):
                return
            if not line:
                return
            if not line.endswith(b"\n"):
                if len(line) > MAX_LINE:
                    self.log("a line over the limit was dropped")
                    while line and not line.endswith(b"\n"):   # the rest of it, up to the next newline
                        try:
                            line = stream.readline(MAX_LINE + 1)
                        except (OSError, ValueError):
                            return
                    continue
                self.log("a line that did not end was dropped")
                return
            self.take(run, line[:-1])

    def take(self, run: Run, raw: bytes) -> None:
        """One line from the provider. Logged by class, never by content."""
        if run.stale:
            return
        try:
            found = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError, RecursionError):
            self.log("a line that is not JSON was dropped")
            return
        if not isinstance(found, dict):
            self.log("a line that is not an object was dropped")
            return
        event = found.get("event")
        if event == "ready":
            with self.cv:
                run.ready_at = self.clock()
                self.generation += 1
                self.cv.notify_all()
            self.wake()
        elif event == "update":
            update = valid_update(found.get("update"))
            if update is None:
                self.log("an update that is not valid was dropped")
                return
            update = dict(update, received=time.time())      # 1c: when it entered the inbox, not when `next_update` hands it over; a provider's own value is never kept
            with self.inbox_cv:
                room = len(self.inbox) < self.queue_size
                if room:
                    self.inbox.append(update)
                    self.inbox_cv.notify_all()
            if room:
                self.full_noted = False
            elif not self.full_noted:
                self.full_noted = True
                self.log("the update queue is full; the newest updates are dropped")
        elif event == "error" and found.get("kind") == "skipped":
            with self.inbox_cv:      # a skip is not the state of the run: `kind` and `reason` stay as they were, and the reason is never stored, logged or forwarded
                self.unread += 1
                first, self.skip_noted = not self.skip_noted, True
            if first:      # one line for a burst (a list of 200 given up at once), like full_noted
                self.log("the messenger provider gave up a message it could not read (skipped)")
        elif event == "error" and found.get("kind") == "too-large":
            with self.inbox_cv:      # like a skip: not the state of the run, and the reason is never stored, logged or forwarded
                self.too_large += 1
                first, self.too_large_noted = not self.too_large_noted, True
            if first:
                self.log("the messenger provider set aside a message over its size limit (too-large)")
        elif event == "error":
            kind = found.get("kind") if found.get("kind") in ERROR_KINDS else "other"
            run.kind = kind
            if isinstance(found.get("reason"), str):
                run.reason = " ".join(found["reason"].split())[:STDERR_TAIL]
            self.log(f"the messenger provider reported an error ({kind})")
        elif event in ("undelivered", "delivered"):      # what became of a message the platform had accepted: not the state of the run
            if self.deliveries is None:
                if event == "undelivered" and not self.undelivered_noted:
                    self.undelivered_noted = True
                    self.log("the platform did not deliver a message it had accepted (undelivered)")
            else:
                try:
                    if not self.deliveries.take(found):
                        self.log(f"an event that is not valid was dropped ({event})")
                except Exception as e:  # noqa: BLE001  (this thread also reads the updates and the answers: it goes on)
                    self.log(f"what became of a message could not be recorded ({e.__class__.__name__})")
        elif event is not None:
            self.log("an event of a kind that is not known was dropped")
        elif type(found.get("id")) is int and type(found.get("ok")) is bool:
            with self.waiting_lock:
                asked = self.waiting.get(found["id"])
            fetching = asked is not None and len(asked) > 2 and asked[2] == "fetch"
            if found["ok"] and fetching:
                answer = {"ok": True, "bytes": found.get("bytes"), "sha256": found.get("sha256")}
                if type(answer["bytes"]) is not int or not isinstance(answer["sha256"], str):
                    answer = {"ok": False, "kind": "failed", "reason": "the answer to a fetch has no byte count and sha256"}
            elif found["ok"]:
                answer = {"ok": True, "message_id": found.get("message_id"), "document_failed": found.get("document_failed") is True}
                if not isinstance(answer["message_id"], str):
                    answer = {"ok": False, "kind": "failed", "reason": "the answer to a send has no message_id"}
            else:
                reason = found.get("reason") if isinstance(found.get("reason"), str) else "the send failed"
                answer = {"ok": False, "kind": found.get("kind") if found.get("kind") in ANSWER_KINDS else "failed",
                          "reason": " ".join(reason.split())[:STDERR_TAIL]}
            if not self.answer(found["id"], answer):
                self.log("an answer to a request that is not waiting was dropped")
        else:
            self.log("an object that is neither an event nor an answer was dropped")
