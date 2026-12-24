#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Messenger provider for the platform `email` (class messenger:email): the messaging bridge talks to a person through a dedicated
mailbox. Standard library only (imaplib, smtplib, email); any mailbox with IMAP, SMTP and a password works (an app password where the host
requires one). It works only in the listen mode (providers/messenger/README.md, "The listen mode").

E-mail is hostile input: an address is trivial to forge, so the allowlist of the project never admits a message by itself. The provider
emits an update only when ALL of these hold (each one is code):
  1. The topmost Authentication-Results header whose authserv-id is the configured one (the receiving server's own; any other, lower down,
     is ignored, since anyone can add one) holds exactly one DMARC result and it is dmarc=pass with a header.from EQUAL to the From domain (a
     DKIM-only path was dropped on the second review). SPF alone never admits. No such header: dropped. A header with a double quote inside a
     comment is not read.
  2. One From address (no group, no encoded word in the address); Sender, when present, equal to it; no Resent-* header; never the
     mailbox's own address.
  3. Private: the mailbox's address is the only recipient in To and Cc.
  4. Not automatic: Auto-Submitted absent or no; no Precedence bulk, list or junk; no List-Id or List-Unsubscribe; not a delivery report.
  5. At most 30 updates for one sender in an hour. A message of at most 1 MiB is read whole. A larger one is never read whole: its header
     first, on which every check above runs; for a sender who passes, its BODYSTRUCTURE and then the text part alone, at most 1 MiB of replies in all,
     on a connection of its own. One that is dropped for good, for any reason, is told to the bridge as one `too-large` event that names nothing.
A message that fails is dropped with one log line by class and no reply (no backscatter); the log holds no address, subject or text.

What an update is: the text/plain part, else the text of the HTML part (made by a child process with a 3 s budget; the quoted blocks dropped,
hidden text and invisible characters removed; HTML is never rendered, a link never followed, an attachment is never opened on this machine outside the
budgeted child, and its bytes leave the provider only through the fetch request). Quoted history is cut at the first `>` line,
a `-- ` signature line, or an attribution or forward marker of a closed list (English, Portuguese, Spanish), so only the sender's own words
reach the bridge. When the first line is a command (`/approve 12`), that line alone is the text, so a signature a phone adds cannot turn it
into a typed hash. A text over 20,000 characters is never cut: the update has no text and its length in `text_length`. `reply_to` is the In-Reply-To of the message, only when it is a Message-ID this provider sent to
that chat. `action` and `action_ref` are null, `private` is true. A forward is never a request (FWD): a Subject that starts with a forward prefix (Fwd, Fw, Enc, Rv, Tr, Wg, I, Vs, after any reply prefixes), a forward marker line in the body (English, Portuguese, Spanish, French, German, Italian) or an attached message (message/rfc822, message/global) makes the update carry `forwarded: true`; for a subject no text is made (`text` null) and only the files are listed; in a body, what a marker line starts is not part of the text. The bridge answers it with one sentence. Hidden text is removed when the `hidden` attribute or an inline style hides it: `display:none`, `visibility:hidden`, `mso-hide:all`,
`opacity:0`, a zero `width`, `height`, `max-width` or `max-height` together with `overflow:hidden` (all of what is in the element), or a
`font-size` of zero (the text written in that element, unless an element inside it sets a size of its own: a size, the `font` shorthand,
`calc(...)` or a `font` tag's `size`; template e-mails do). The open elements are kept as a browser keeps them where it matters: a stray end
tag closes nothing, an end tag with a block open inside the element it names is ignored, a `p`, `li`, `td`/`th` or `tr` ends at the next of its
kind, no end tag closes past an open table, cell, caption, button, object, marquee, applet or select, and `visibility:visible` inside a
`visibility:hidden` element stays hidden. This is not a browser: the adoption agency algorithm, the end tags implied for option, rb, rt, rp and
tbody, foster parenting in tables and an empty paragraph made by a stray `</p>` are not modelled, and where the model differs it hides (some text
a browser shows can be dropped). The content of script, style, head, title, template, noscript, textarea, xmp, iframe, noembed, noframes and the
SVG desc and metadata is not text. Text hidden by colour (white on white), position, a class, a style sheet or a comment is read as text, which is why a command is honoured only as the first line of a
message and the bridge still needs the reply to the card for any act.

The mailbox is never changed: IMAP EXAMINE (read only), UID SEARCH, UID FETCH with RFC822.SIZE, BODYSTRUCTURE and BODY.PEEK (the
whole, the header, or one part in partial pieces: `BODY.PEEK[<section>]<origin.length>`), NOOP, LOGOUT; no flag, move,
copy or delete, ever. TLS is code: IMAP 993 from the first byte, SMTP 465 or 587 with a required STARTTLS, the certificate verified, no
password before TLS (providers/_email.py); plain only to a loopback host with the test variable set.

Files (AT2, AT4, AT5). A part of an admitted message is a file when it is not multipart, not an attached message (message/rfc822, message/global), not the part
taken as the text, and has the disposition attachment, or a name and no Content-ID. The files directly in an attached message are listed by the same rule,
after those of the outer message, one level only: a message attached to an attached one is not entered, and of an attached message only its parts' MIME
fields are read. At most 10 files are listed, from at most 200 parts, both levels together, each as {ref, name, size, type}, with the ref
<uidvalidity>:<uid>:<file number>. An attached message that cannot be read gives no file, and
when their files take too long to list none of them does; the message that carries them is then served without. (A message that the library cannot parse
within the budget at all, whichever part of it is the cause, is dropped as `slow` or `unparsable`.) The largest file is 25 MiB, counted decoded (max_attachment_bytes). A file is never read while listening. The listen
request `fetch` ({id, op, ref, out, max_bytes}) checks the ref against a closed pattern before any connection, reads the message again on a connection of
its own, admits it again with every check above (a message that no longer passes gives no file), and writes the one file only as <out>/content (new, never
through a link, mode 0600): from a message of at most 1 MiB, read by the budgeted child; from a larger one, streamed 1 MiB at a time and decoded as it comes,
within 110 s of its start (checked at each read once the size is known), so that memory holds a few pieces and never the file. Any failure leaves no file.

Cards. One text/plain message, no HTML, no attachment (the capabilities say `documents` false: the whole text of a decision travels in the
body, and a card that does not fit is cut; a decision whose approval needs its whole text then cannot be approved here). `Auto-Submitted: auto-generated`, a random Message-ID that is
returned to the bridge and remembered (sent.json, the last 1,000 for each chat). `actions_need_reply` is true: the bridge acts on a typed
approve, reject or release only in reply to the card of that decision, and that reply also proves the card reached the person's mailbox.

State: <state>/messenger-email/ (0700; files 0600), where <state> is $OPENHORA_STATE_DIR, else $XDG_STATE_HOME/openhora, else
~/.local/state/openhora: settings.json (no secret), cursor.json (uidvalidity and last uid), sent.json (Message-IDs, no text), listen.lock.
The password is the secret MESSENGER_EMAIL_PASSWORD (store username messenger-email), read by providers/secrets/resolver.py; it is never
printed, logged or put in an error.

Verbs: capabilities, listen, setup, whoami; --check (log in to both servers and look at the authentication of the newest messages).
receive, send and ack exit 2: e-mail works only in listen mode. Exit codes: 0 ok, 1 the service failed, 2 usage, 3 not configured (no
settings or password, a refused login, no authserv-id, another program reading this mailbox, a server that does not record sender
authentication).

The file name has a hyphen on purpose: a script's own folder is first on its sys.path, so a file named email.py in this folder would be imported
in place of the standard library's email package by every script run from it (http.client, urllib and smtplib import it).
"""
import argparse
import binascii
import codecs
import collections
import fcntl
import hashlib
import imaplib
import importlib.util
import json
import os
import queue
import re
import signal
import smtplib
import socket
import ssl
import stat
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.parse
from datetime import datetime, timezone
from email import message_from_bytes, policy
from email.header import decode_header
from email.parser import BytesParser

# The platforms this implementation serves. providers/resolve.py reads this one line as text, without importing the file.
PLATFORMS = ("email",)

SECRET = "MESSENGER_EMAIL_PASSWORD"
KEYRING_USERNAME = "messenger-email"
FOLDER = "messenger-email"
SETTINGS, CURSOR, SENT, LOCK = "settings.json", "cursor.json", "sent.json", "listen.lock"
STATE_ENV = "OPENHORA_STATE_DIR"
EXIT_OK, EXIT_SERVICE, EXIT_USAGE, EXIT_NOT_CONFIGURED = 0, 1, 2, 3
CAPABILITIES = {"max_text": 8000, "buttons": False, "max_buttons": 0, "max_button_label": 0, "lists": False,
                "max_list_rows": 0, "url_buttons": False, "reply_context": True, "documents": False, "listen": True,
                "actions_need_reply": True, "attachments": True, "max_attachment_bytes": 26214400}
TOO_LARGE_REASON = "a message over the channel's limit was not read"      # the whole reason of the `too-large` event: no size, uid, address or subject
MAX_SIZE = 1 << 20                 # a message over this is never fetched whole (the large path below); also the most read of one to make its update
# --- a message over MAX_SIZE (AT4): every bound is on what a server may make this process read, hold or wait for
STRUCTURE_MAX = 256 * 1024         # bytes of the reply to BODYSTRUCTURE
DEPTH_MAX = 100                    # nested parentheses of a FETCH answer
CHUNK = 1 << 20                    # bytes of a part asked for at a time by a fetch
LARGE_SECONDS = 60.0               # header, structure and text of one message
FETCH_TOTAL_SECONDS = 110.0        # a whole fetch from its start, checked at each read once the size of the message is known
READER_OPENS = 3                   # connections for large messages that leave one pending, in one pass of the mailbox loop
RETRY_LARGE = 300.0                # seconds before a large message that failed is tried again
RETRY_UID = re.compile(r"[1-9][0-9]{0,9}")     # a key of the stored list of messages to try again
RAW_NAME_MAX = 8192                # bytes of a file name parameter read ...
WORD_NAME_MAX = 2048               # ... and when its encoded words are decoded (that decoding is quadratic)
CONTINUATIONS_MAX = 100            # RFC 2231 pieces of one name
MAX_TEXT = 20000                   # characters of an update's text; a longer one is never cut: the update has no text and says its length (`text_length`)
PER_SENDER = 30                    # updates for one sender in PER_WINDOW
PER_WINDOW = 3600.0
SENT_KEEP = 1000                   # Message-IDs remembered for each chat
POLL_DEFAULT, POLL_MIN = 30, 15
SUBJECT_MAX = 78
HTML_MAX = 200_000                 # characters of an HTML part that are tried at all
CHILD_SLOW, CHILD_UNREADABLE, CHILD_NO_PART = 3, 4, 6  # exit codes of the child (6: the message has no file with that number); what the child writes is JSON lines (answer_in_child)
FILES_MAX = 10                     # files of a message that are listed (the bridge's ATTACHMENTS_MAX)
PARTS_MAX = 200                    # MIME parts visited at most when the files are looked for
FILE_NAME_MAX = 1024               # characters of a file name kept
FILE_TYPE_MAX = 127                # characters of a part's media type kept (a longer one is null: a part's headers are not bounded by HEADER_VALUE_MAX)
REF = re.compile(r"([1-9][0-9]{0,9}):([1-9][0-9]{0,9}):([1-9][0-9]?)")      # <uidvalidity>:<uid>:<file number>, full match
TEXT_SECONDS = 3.0                 # the budget of the child that makes the text of a message
TEXT_PART_MAX = 200_000            # characters of a text part that are read
ADDRESS_HEADER_MAX = 2000          # a From, Sender, To or Cc longer than this is dropped without being parsed
HEADER_VALUE_MAX = 16 * 1024       # any header longer than this, or a header block longer than HEADER_BLOCK_MAX, is dropped before a header is read
HEADER_BLOCK_MAX = 64 * 1024
PER_DOMAIN = 120                   # attempts for one From domain in an hour (counted before the text is made: a domain's staff is a few people)
ATTEMPTS = 3                       # failures specific to one uid before it may be skipped ...
RETRY_SPAN = 3600.0                # ... and the seconds they must be spread over (a busy server is not a bad message)
RETRY_MAX = 200                    # messages kept to be tried again; the oldest is dropped with a log line beyond it
SEARCH_WINDOW = 1000               # uids asked for at a time (a reply line over 1,000,000 bytes is an error of the IMAP library)
SEEN_KEYS = 1000                   # senders remembered before the ones outside the hour are forgotten
LINK_MAX = 512
MAX_REQUEST_LINE = 1 << 20
TIMEOUT = 30.0
AUTHSERV = re.compile(r"[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?")
CONTROLS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")      # every control character but a tab and a line end
EXTRA_INVISIBLE = re.compile("[\u180b-\u180d\u2800\ufe00-\ufe0f\U000e0000-\U000e007f\U000e0100-\U000e01ef]")      # tag characters, variation selectors, braille blank, Mongolian selectors
AUTO_PRECEDENCE = ("bulk", "list", "junk", "auto_reply")
COMMANDS_ALONE = ("/approve", "/reject", "/release", "/add", "/discard", "/pending", "/project", "/help", "/start")      # a command that is its first line alone; /answer takes the rest
# A forwarded message is never a request (FWD): the subject prefix alone counts, and so does a forward marker line of the body or an attached message.
# The reply prefixes that may come first: Re, Aw (German), Res (Portuguese), Sv (Scandinavian), R and Rif (Italian).
# The prefixes are the forward words of the clients in English (Fwd, Fw), Portuguese (Enc), Spanish (Rv), French (Tr), German (Wg), Italian (I) and
# Danish/Swedish (Vs), after any number of "Re:", with an optional "[n]" counter; "Info:" is not one (a word must be the whole prefix).
FORWARD_SUBJECT = re.compile(r"^\s*(?:(?:re|aw|res|sv|r|rif)\s*(?:\[\d+\])?\s*:\s*)*(?:fwd?|enc|rv|tr|wg|i|vs)\s*(?:\[\d+\])?\s*:", re.I)
FORWARD_MARKER = re.compile(
    r"^[-_=* \t]{0,40}(?:forwarded message|begin forwarded message|"                                            # English
    r"mensagem encaminhada|mensagem reenviada|in\u00edcio da mensagem (?:reenviada|encaminhada)|"                 # Portuguese  # validate: allow english-only -- forward markers of Portuguese mail clients
    r"mensaje reenviado|mensaje remitido|inicio del mensaje reenviado|"                                          # Spanish  # validate: allow english-only -- forward markers of Spanish mail clients
    r"message transf[e\u00e9]r[e\u00e9]|message transmis|d[e\u00e9]but du message r[e\u00e9]exp[e\u00e9]di[e\u00e9]|message r[e\u00e9]exp[e\u00e9]di[e\u00e9]|"      # French  # validate: allow english-only -- forward markers of French mail clients
    r"weitergeleitete nachricht|anfang der weitergeleiteten nachricht|"                                           # German
    r"messaggio inoltrato|inizio messaggio inoltrato)"                                                           # Italian
    r"[ \t]*:?[-_=* \t]{0,40}$", re.I | re.M)
ATTACHED = ("message/rfc822", "message/global")      # an attached message: it makes a forward, and its own files are listed (one level)
TYPED_LINE = re.compile(r"^Send (/(?:approve|reject|release) \d+)$", re.M)
ALLOWED_IMAP = ("CAPABILITY", "LOGIN", "EXAMINE", "UID", "NOOP", "LOGOUT")      # what this file may ever cause to be sent to a mailbox


class ProviderError(Exception):
    """`kind` is the answer's kind (usage, not-configured, failed, or gone: the mailbox no longer holds the message a ref names)."""

    def __init__(self, message: str, code: int = EXIT_SERVICE, kind: str = "failed"):
        super().__init__(message)
        self.code = code
        self.kind = kind


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def _load(name: str, candidates):
    path = next((c for c in candidates if os.path.isfile(c)), None)
    if path is None:
        raise ProviderError(f"{os.path.basename(candidates[0])} is not next to this script's folder", EXIT_NOT_CONFIGURED, "not-configured")
    cached = sys.modules.get(name)
    if cached is not None and getattr(cached, "__file__", None) == path:
        return cached
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def helpers():
    """providers/_email.py, by path: next to this folder's parent first (the workbench), then next to this file (a copy)."""
    here = os.path.abspath(__file__)
    return _load("providers_email", (os.path.join(os.path.dirname(os.path.dirname(here)), "_email.py"),
                                     os.path.join(os.path.dirname(here), "_email.py")))


def text_helpers():
    here = os.path.abspath(__file__)
    return _load("providers_email_text", (os.path.join(os.path.dirname(os.path.dirname(here)), "_email_text.py"),
                                          os.path.join(os.path.dirname(here), "_email_text.py")))


def secret_resolver():
    """The workbench's secret resolver, by path: next to this file first (a copy), then providers/secrets/resolver.py."""
    here = os.path.abspath(__file__)
    folder = os.path.dirname(here)
    path = next((c for c in (os.path.join(folder, "resolver.py"), os.path.join(os.path.dirname(folder), "secrets", "resolver.py"))
                 if os.path.isfile(c)), None)
    if path is None:
        raise ProviderError("providers/secrets/resolver.py is not next to this script nor in the workbench", EXIT_NOT_CONFIGURED,
                            "not-configured")
    spec = importlib.util.spec_from_file_location("workbench_secret_resolver", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


APP_PASSWORD_DISPLAY = re.compile(r"[A-Za-z]{4}( [A-Za-z]{4}){3}")      # how a host shows an app password: four groups of four letters


def load_password() -> str:
    """The mailbox password, or a not-configured ProviderError that names how to store it (never its value)."""
    hit = secret_resolver().resolve(SECRET)
    value = hit[0] if hit else ""
    if APP_PASSWORD_DISPLAY.fullmatch(value):
        value = value.replace(" ", "")
    if not value or not re.fullmatch(r"[\x21-\x7e]{1,512}", value):
        raise ProviderError(f"no usable {SECRET}: export it, or uv run --with keyring==25.7.0 keyring set openhora {KEYRING_USERNAME}",
                            EXIT_NOT_CONFIGURED, "not-configured")
    return value


def redact(text, password: str = "") -> str:
    out = str(text)
    return out.replace(password, "<password>") if password else out


# --- the state folder ---------------------------------------------------------------------------------------------------------------


def state_dir() -> str:
    chosen = os.environ.get(STATE_ENV)
    if chosen:
        return os.path.abspath(chosen)
    xdg = os.environ.get("XDG_STATE_HOME")
    if xdg and os.path.isabs(xdg):
        return os.path.join(xdg, "openhora")
    return os.path.join(os.path.expanduser("~"), ".local", "state", "openhora")


def private_dir(path: str, what: str) -> str:
    try:
        os.makedirs(path, mode=0o700, exist_ok=True)
        found = os.lstat(path)
    except OSError as e:
        raise ProviderError(f"the {what} {path} cannot be made ({e.strerror or e.__class__.__name__})", EXIT_NOT_CONFIGURED,
                            "not-configured") from None
    if not stat.S_ISDIR(found.st_mode):
        raise ProviderError(f"the {what} {path} is not a real directory (a link or a file); remove it", EXIT_NOT_CONFIGURED, "not-configured")
    if found.st_uid != os.getuid():
        raise ProviderError(f"the {what} {path} is not owned by this user", EXIT_NOT_CONFIGURED, "not-configured")
    if found.st_mode & 0o077:
        raise ProviderError(f"the {what} {path} is open to other users (mode {stat.S_IMODE(found.st_mode):04o}); run chmod 700 on it",
                            EXIT_NOT_CONFIGURED, "not-configured")
    return path


def folder(create: bool = True):
    base = state_dir()
    path = os.path.join(base, FOLDER)
    if not create and not os.path.isdir(path):
        return None
    private_dir(base, "state folder")
    return private_dir(path, "e-mail channel state folder")


def write_private_json(path: str, value) -> None:
    temporary = f"{path}.tmp-{os.getpid()}-{threading.get_ident()}"
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, sort_keys=True)
            f.write("\n")
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def read_json(path: str, default):
    try:
        with open(path, encoding="utf-8") as f:
            found = json.load(f)
    except (OSError, ValueError):
        return default
    return found if isinstance(found, type(default)) else default


def take_lock(base: str) -> int:
    """One program reads this mailbox at a time (the cursor is shared): an exclusive lock for the life of the process."""
    fd = os.open(os.path.join(base, LOCK), os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        raise ProviderError("another program is reading this mailbox (a second bridge on the same state folder)", EXIT_NOT_CONFIGURED,
                            "not-configured") from None
    return fd


# --- the settings -------------------------------------------------------------------------------------------------------------------


def load_settings() -> dict:
    found = folder(create=False)
    settings = read_json(os.path.join(found, SETTINGS), {}) if found else {}
    if not settings.get("address") or not settings.get("imap_host") or not settings.get("smtp_host"):
        raise ProviderError("no e-mail channel is set up on this machine: python3 providers/messenger/email-imap.py setup --platform email "
                            "--address <a> --imap-host <h> --smtp-host <h> [--authserv-id <id>]", EXIT_NOT_CONFIGURED, "not-configured")
    return settings


def authserv_of(settings: dict) -> str:
    value = settings.get("authserv_id")
    if not isinstance(value, str) or not AUTHSERV.fullmatch(value):
        raise ProviderError("no authserv-id is set: it is the id the receiving server writes at the head of its Authentication-Results "
                            "header, and without it no sender can be told from a forgery. Run setup without --authserv-id to see the ids "
                            "on the newest message, then setup --authserv-id <id>", EXIT_NOT_CONFIGURED, "not-configured")
    return value.lower()


def timeout_seconds() -> float:
    try:
        return float(os.environ.get("MESSENGER_EMAIL_TIMEOUT") or TIMEOUT)
    except ValueError:
        return TIMEOUT


# --- Authentication-Results (RFC 8601), read and not trusted beyond the topmost header of the receiving server --------------------


def strip_comments(text):
    """The text with its RFC 5322 comments (nested parentheses, backslash escapes) replaced by a space; None when a comment or a quoted
    string is not closed, or when a comment CONTAINS a double quote (the header cannot be read, and an unreadable result admits nothing).
    A quote inside a comment is plain text under RFC 5322, but it is what a server writes when it echoes a quoted MAIL FROM such as
    "x) ; dkim=pass header.d=office.example ; (y"@evil.example, and a reader that counts quotes would end the comment at the first `)`:
    the two readings differ exactly where a sender controls the text, so such a header is not read."""
    out, depth, quoted, i, n = [], 0, False, 0, len(text)
    while i < n:
        c = text[i]
        if depth:
            if c == "\\":
                i += 1
            elif c == '"':
                return None
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if not depth:
                    out.append(" ")
        elif quoted:
            out.append(c)
            if c == "\\" and i + 1 < n:
                i += 1
                out.append(text[i])
            elif c == '"':
                quoted = False
        elif c == "(":
            depth = 1
        elif c == ")":
            return None         # a closing parenthesis with no comment open: the header is not written as a server writes it
        else:
            if c == '"':
                quoted = True
            out.append(c)
        i += 1
    return None if depth or quoted else "".join(out)


def split_semicolons(text) -> list:
    """The parts of `text` between semicolons that are not inside a quoted string."""
    parts, current, quoted, i, n = [], [], False, 0, len(text)
    while i < n:
        c = text[i]
        if quoted:
            current.append(c)
            if c == "\\" and i + 1 < n:
                i += 1
                current.append(text[i])
            elif c == '"':
                quoted = False
        elif c == ";":
            parts.append("".join(current))
            current = []
        else:
            if c == '"':
                quoted = True
            current.append(c)
        i += 1
    parts.append("".join(current))
    return parts


PAIR = re.compile(r'([A-Za-z][A-Za-z0-9-]*(?:/\d+)?(?:\.[A-Za-z0-9_-]+)?)\s*=\s*("(?:[^"\\]|\\.)*"|[^\s;"]*)')


def parse_auth_results(raw: str):
    """(authserv-id lower case, [{"method", "result", "props": {"header.d": ...}}]) of one Authentication-Results value, or None when it
    cannot be read. A resinfo is `method=result` and then `ptype.property=value` pairs; a `none` (no results) gives no entry."""
    clean = strip_comments(" ".join(raw.split()))
    if clean is None:
        return None
    parts = split_semicolons(clean)
    head = parts[0].split()
    if not head or len(head) > 2 or (len(head) == 2 and not head[1].isdigit()):
        return None
    results = []
    for part in parts[1:]:
        part = part.strip()
        first = PAIR.match(part)
        if not first or "." in first.group(1):
            continue            # `none`, or anything that does not start with method=result: no entry (junk before a result admits nothing)
        method, result = first.group(1).split("/", 1)[0].lower(), first.group(2).strip('"').lower()
        props = {}
        for key, value in PAIR.findall(part[first.end():]):
            props.setdefault(key.lower(), value.strip('"').lower())
        results.append({"method": method, "result": result, "props": props})
    return head[0].lower(), results


def topmost_results(msg, authserv: str):
    """The results of the topmost Authentication-Results header whose authserv-id is `authserv`, as parse_auth_results gives them: None
    when there is no such header or it cannot be read. Headers of other ids, and every one below the first of this id, are ignored."""
    ours = None
    for name, value in msg.raw_items():
        if name.lower() != "authentication-results":
            continue
        found = parse_auth_results(str(value))
        if found is None:
            if authserv in str(value).lower():
                return None     # a header that names our id and cannot be read admits nothing (and hides nothing below it)
            continue
        if found[0] == authserv:
            if ours is not None:
                return None     # two headers of our id: a server writes one, so one of them is a sender's, and the topmost is not known to be the server's
            ours = found[1]
    return ours


def authenticated(results, domain: str):
    """(True, "") only when `results` hold exactly one dmarc result and it is `pass` with a header.from EQUAL to the From domain; else
    (False, the class). Nothing else admits: not dkim alone (a DKIM-only path was dropped on the second review: it needed the header's
    text to be read the way the server wrote it, with no DMARC record to confirm the alignment), not SPF, and the organisational domain
    is never guessed. A second dmarc result may be text a sender made the server echo."""
    if results is None:
        return False, "unauthenticated"
    dmarc = [r for r in results if r["method"] == "dmarc"]
    if len(dmarc) == 1 and dmarc[0]["result"] == "pass" and dmarc[0]["props"].get("header.from") == domain:
        return True, ""
    return False, "unauthenticated"


# --- the text of a message ----------------------------------------------------------------------------------------------------------

_text = text_helpers()


class QuoteFreeText(_text.HTMLText):
    """The text of an HTML body without the quoted blocks (blockquote): the history of a reply is never the sender's words."""

    SKIP = _text.HTMLText.SKIP | {"blockquote"}


class TooSlow(Exception):
    """The text of an HTML part could not be made within its budget (or the part is too large to try)."""


def html_text_here(html: str) -> str:
    parser = QuoteFreeText()
    parser.feed(html)
    parser.close()
    return parser.result()[0]


def text_in_child(raw: bytes) -> str:
    """The text of a message (see text_and_forward_in_child)."""
    return text_and_forward_in_child(raw)[0]


def answer_in_child(verb: str, raw: bytes) -> dict:
    """The JSON object the child verb writes for `raw`. Over its budget is TooSlow; a message it cannot read is a ValueError. A second line replaces `files`
    with the list that has those of the attached messages too: a child that did not finish it leaves the first line, so attached messages whose
    files take too long to list cost those files (all of them, so that no number shifts) and not the message that carries them."""
    try:
        done = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), verb], input=raw, capture_output=True, timeout=TEXT_SECONDS)
        wrote, code = done.stdout, done.returncode
    except subprocess.TimeoutExpired as e:
        wrote, code = e.output or b"", CHILD_SLOW
    lines = wrote.split(b"\n") if code == EXIT_OK else wrote.split(b"\n")[:-1]       # of a child that was stopped, only what ends in a line end is whole
    if code != EXIT_OK and not lines:
        if code == CHILD_UNREADABLE:
            raise ValueError("the message could not be read")        # inspect_message: unparsable
        raise TooSlow()
    try:
        answers = [json.loads(line.decode("utf-8")) for line in lines if line]
    except UnicodeDecodeError:
        raise ValueError("the child's answer is not the shape it writes") from None
    if not 1 <= len(answers) <= 2 or not all(isinstance(a, dict) for a in answers) or (len(answers) == 2 and set(answers[1]) != {"files"}):
        raise ValueError("the child's answer is not the shape it writes")
    return {**answers[0], **answers[-1]}


def text_and_forward_in_child(raw: bytes):
    """(text, forwarded, files): the text of a message, whether its body holds a forward marker line or an attached message (message/rfc822), and the files
    it carries (`file_lists`), all found by the child, which writes a JSON line, and a second one when messages are attached. The text is made by a short-lived child process with a time and CPU budget: the standard library takes time that grows
    with the square of the input on unclosed HTML tags (`<a <a <a ...`) and on a part whose Content-Type or Content-Disposition has tens of
    thousands of parameters, and the sender is a stranger who passed authentication for their own domain. The parent reads only the HEADERS
    of the message (headersonly); the structure of the body, each part's headers and the HTML are all parsed in the child. A child that
    runs over TEXT_SECONDS, or a part over HTML_MAX, is TooSlow (the message is dropped); nothing else waits."""
    found = answer_in_child("message-text", raw)
    try:
        text, forwarded, files = found["text"], found["forwarded"], found["files"]
        if not isinstance(text, str) or not isinstance(forwarded, bool):
            raise ValueError("not the shape of the child's answer")
    except KeyError:
        raise ValueError("the child's answer is not the shape it writes") from None
    return text, forwarded, checked_files(files)


def checked_files(files) -> list:
    """The `files` of a child's answer, when each is within the bounds of what the child writes; else a ValueError."""
    if not isinstance(files, list) or len(files) > FILES_MAX \
            or not all(isinstance(f, dict) and set(f) == {"part", "name", "type", "size"} and type(f["part"]) is int and 1 <= f["part"] <= FILES_MAX
                       and type(f["size"]) is int and f["size"] >= 0
                       and (f["name"] is None or (isinstance(f["name"], str) and len(f["name"]) <= FILE_NAME_MAX))
                       and (f["type"] is None or (isinstance(f["type"], str) and len(f["type"]) <= FILE_TYPE_MAX)) for f in files):
        raise ValueError("the child's answer is not the shape it writes")
    return files


def files_in_child(raw: bytes) -> list:
    """The files of a message with no text made and no marker looked for (a forward by subject), by the same child and budget."""
    found = answer_in_child("message-files", raw)
    if set(found) != {"files"}:
        raise ValueError("the child's answer is not the shape it writes")
    return checked_files(found["files"])


def part_text_in_child(raw: bytes):
    """(text, forwarded, blank) of a message of one text part, made from what the large path read; `blank`: its plain text is blank before the quoted
    history is cut, which is when the HTML part is read instead. The same child and budget as text_and_forward_in_child."""
    found = answer_in_child("part-text", raw)
    if set(found) != {"text", "forwarded", "blank"} or not isinstance(found["text"], str) \
            or not isinstance(found["forwarded"], bool) or not isinstance(found["blank"], bool):
        raise ValueError("the child's answer is not the shape it writes")
    return found["text"], found["forwarded"], found["blank"]


def part_in_child(raw: bytes, n: int) -> bytes:
    """The decoded bytes of file number `n` of a message (`file_lists` numbers them), read by a child with the same budget as the one that makes the text.
    Any failure, a timeout, or a number that is no file of this message is a `failed` ProviderError."""
    try:
        done = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "message-part", str(n)], input=raw, capture_output=True,
                              timeout=TEXT_SECONDS)
    except subprocess.TimeoutExpired:
        done = None
    if done is None or done.returncode != 0:
        raise ProviderError("the file could not be read from the message")
    return done.stdout


strip_quoted = _text.strip_quoted      # moved to providers/_email_text.py unchanged, to be shared with the Gmail reader (--own-words)


def command_only(text: str) -> str:
    """When the first non-blank line is one of the bridge's commands, that line alone is the text (/answer takes the rest, and a line that
    merely starts with `/`, such as a path, is ordinary text): a signature or a greeting after `/approve 12` must not become a typed hash
    (the bridge reads what follows the number as one)."""
    for line in text.split("\n"):
        if not line.strip():
            continue
        first = line.strip()
        if first.split(" ", 1)[0].lower().split("@", 1)[0] in COMMANDS_ALONE:
            return first
        break
    return text


def forwarded_subject(msg) -> bool:
    """Whether the Subject starts with a forward prefix of a mail client (FORWARD_SUBJECT). The prefix alone counts."""
    return bool(FORWARD_SUBJECT.match(str(msg.get("Subject") or "")))


def message_text(msg) -> str:
    return message_text_and_forward(msg)[0]


def plain_block(msg) -> str:
    """The cleaned text of the plain body, before the quoted history is cut; "" when there is none. Blank means the HTML part is read."""
    plain = msg.get_body(preferencelist=("plain",))
    return _text.clean_block(_text.part_text(plain).strip()[:TEXT_PART_MAX], keep_blank_lines=True) if plain is not None else ""


def message_text_and_forward(msg):
    """(text, forwarded): the text as `message_text` always made it, and whether the body is a forward: a line of the whole text (before the quoted history is cut) is a forward
    marker of the closed list in FORWARD_MARKER, or a part of the message is an attached message (ATTACHED).

    The sender's own words: text/plain, else the HTML part's text; quoted history cut, and what a forward marker starts (the history cut does not know every
    marker); controls removed; the first-line command alone;
    never cut (`build_update` says the length of one over MAX_TEXT). Runs in the child of text_in_child (a part of a hostile message can take minutes)."""
    text = plain_block(msg)
    plain = msg.get_body(preferencelist=("plain",))
    whole = _text.part_text(plain).strip() if plain is not None else ""
    unread = len(whole) > TEXT_PART_MAX      # only its start is looked at: enough when the quoted history begins there
    if not text.strip() and not unread:
        html = msg.get_body(preferencelist=("html",))
        page = _text.part_text(html) if html is not None else ""
        if len(page) > HTML_MAX:
            raise TooSlow()
        text = _text.clean_block(html_text_here(page), keep_blank_lines=True) if html is not None else ""
    text = EXTRA_INVISIBLE.sub("", CONTROLS.sub("", text))
    if unread:
        text = text.rpartition("\n")[0]      # the last line may be half of one, and half a line can look like a signature or a quote
    kept = strip_quoted(text)
    # a forward marker counts only where the quoted history is cut, or above the cut: a marker deep in the history of a reply (after an attribution, in an older message) is not this message's
    after = text[text.find(kept) + len(kept):].lstrip("\n") if kept and kept in text else text.lstrip("\n") if not kept else ""
    cut_line = after.split("\n", 1)[0] if after else ""
    forward = bool(FORWARD_MARKER.search(kept + "\n" + cut_line)) or any(part.get_content_type() in ATTACHED for part in msg.walk())
    marked = FORWARD_MARKER.search(kept)
    said = command_only(kept[:marked.start()] if marked else kept).strip()
    if unread and said == text.strip():      # no history and no command ended them: the person's own words go on past what was read: the text is over MAX_TEXT, and its length is what is said of it
        return whole, forward
    return said, forward


def message_parts(msg, visits: list):
    """(parts, attached): the non-multipart parts of a message and the messages attached to it (ATTACHED), each in order: a recursion over `iter_parts()`
    that never descends into an attached message or into any container that is not a `multipart/*`. Not `msg.walk()`, which descends into an attached
    message. `visits` is [the parts visited so far], the caller's, at most PARTS_MAX for a message and its attached ones together. Runs in the child."""
    found, attached = [], []

    def visit(part):
        if visits[0] >= PARTS_MAX:
            return
        visits[0] += 1
        if part.get_content_maintype() == "multipart":
            for sub in part.iter_parts():
                visit(sub)
        elif part.get_content_type() in ATTACHED:
            attached.append(part)
        elif not part.is_multipart():
            found.append(part)

    visit(msg)
    return found, attached


def clean_file_name(named):
    """A file name as the bridge keeps one (runtime/messaging_provider.py `clean_attachment_name`, copied here: a provider imports nothing of the runtime):
    control, format, separator, surrogate, private-use and unassigned characters become a space, so does any invisible mark of EXTRA_INVISIBLE, white space is
    collapsed, only the last path component is kept (`/` and `\\`), at most FILE_NAME_MAX characters; None for none or for a name that leaves nothing."""
    if not named:
        return None
    text = EXTRA_INVISIBLE.sub("", str(named)[:4 * FILE_NAME_MAX])
    text = "".join(" " if unicodedata.category(c) in ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp") else c for c in text)
    text = " ".join(text.replace("\\", "/").split("/")[-1].split())
    return text[:FILE_NAME_MAX] or None


def files_among(msg, parts: list, taken: int, upto: int) -> list:
    """[(file, part)] for those of `parts`, parts of the message `msg`, that are files, numbered after the `taken` already found, up to `upto` in all.
    A file is `{"part": <1-based number among the files>, "name", "type", "size"}`. A part is a file when it is not the part taken as the text of `msg` (the
    plain or the HTML body), and either has the disposition `attachment`, or has a name and no Content-ID (an inline PDF with a name is one; a signature
    image that the text points to with `cid:` is not). `size` is that of the decoded bytes; `name` is cleaned as the bridge cleans one (clean_file_name) and
    cut to FILE_NAME_MAX, null when empty or unreadable."""
    bodies = [msg.get_body(preferencelist=("plain",)), msg.get_body(preferencelist=("html",))]
    files = []
    for part in parts:
        if taken + len(files) >= upto:
            break
        if any(part is body for body in bodies if body is not None):
            continue
        disposition = part.get_content_disposition()
        try:
            named = part.get_filename()
        except Exception:
            named = None
        if not (disposition == "attachment" or (bool(named) and part.get("Content-ID") is None)):
            continue
        name = clean_file_name(named)
        kind = part.get_content_type()
        files.append(({"part": taken + len(files) + 1, "name": name, "type": kind if len(kind) <= FILE_TYPE_MAX else None,
                       "size": len(part.get_payload(decode=True) or b"")}, part))
    return files


def file_lists(msg, upto: int = FILES_MAX):
    """The files of a message as lists of (file, part), at most `upto`: first those of the message itself, then, when messages are attached and there is room,
    the whole list. The one function numbers the files for the update and for the fetch (files_among says what a file is). The files of the message itself come
    first, then those directly in each attached message, in the order of the attached messages, with what is left of FILES_MAX and PARTS_MAX; a message
    attached to an attached one is not entered. An attached message that cannot be read gives no file. Runs in the child, where a part of a hostile message can
    take minutes to read: what comes first is written before what may never come."""
    visits = [0]
    parts, attached = message_parts(msg, visits)
    files = files_among(msg, parts, 0, upto)
    yield files
    if not attached or len(files) >= upto:
        return
    files = list(files)
    for one in attached:
        if len(files) >= upto or visits[0] >= PARTS_MAX:
            break
        try:
            inner = one.get_payload()[0]
            files += files_among(inner, message_parts(inner, visits)[0], len(files), upto)
        except Exception:       # its own files alone are lost
            pass
    yield files


def message_file_parts(msg, upto: int = FILES_MAX) -> list:
    """[(file, part)]: the whole list of file_lists."""
    return list(file_lists(msg, upto))[-1]


# --- one message in: the update, or why not -----------------------------------------------------------------------------------------


def one_address(msg, name: str, mail):
    """The one plain address of a header, normalised, or None: one header, one address, no group, no defect, no encoded word."""
    headers = msg.get_all(name) or []
    if len(headers) != 1:
        return None
    header = headers[0]
    try:
        if getattr(header, "defects", ()) or len(header.addresses) != 1 or len(header.groups) != 1 \
                or header.groups[0].display_name is not None:
            return None
        found = header.addresses[0]
        return mail.normalize_address(f"{found.username}@{found.domain}")
    except (mail.EmailError, AttributeError, ValueError):
        return None


def recipient_set(msg, mail):
    """The addresses of every To and Cc header as a set of lower-case keys, or None when one cannot be read plainly."""
    found = set()
    for name in ("To", "Cc"):
        for header in msg.get_all(name) or []:
            try:
                if getattr(header, "defects", ()):
                    return None
                for item in header.addresses:
                    found.add(mail.address_key(mail.normalize_address(f"{item.username}@{item.domain}")))
            except (mail.EmailError, AttributeError, ValueError):
                return None
    return found


def automatic(msg, sender_key: str = "") -> bool:
    names = {name.lower() for name in msg.keys()}
    auto = str(msg.get("Auto-Submitted") or "").strip().lower().split(";", 1)[0].strip()
    precedence = str(msg.get("Precedence") or "").strip().lower()
    return bool(auto and auto != "no") or precedence in AUTO_PRECEDENCE \
        or bool(names & {"list-id", "list-unsubscribe", "list-post", "x-autoreply", "x-autorespond"}) \
        or msg.get_content_type() == "multipart/report" or "".join(str(msg.get("Return-Path") or "").split()) == "<>" \
        or sender_key.split("@", 1)[0] in ("mailer-daemon", "postmaster")


def inspect_message(raw: bytes, own: str, authserv: str, sent_ids, mail, allow=None, ref_base=None):
    """(update, None) for a message that is admitted, else (None, the class of the refusal): size, unparsable, sender, self, not-private,
    automatic, unauthenticated, empty, slow. `ref_base` (`<uidvalidity>:<uid>`) is what the refs of the message's files are made of, and without it no file is
    listed (a message of files and no words is then empty). `sent_ids(chat)` is the set of Message-IDs this provider sent to that chat. `allow(sender, domain)`, when given, is asked just before the
    text is made (the expensive part) and says whether the rate allows another attempt. The cheap checks
    come first and the text last: a stranger who passed authentication for their own domain reaches nothing expensive before the sender is
    known to be the one the server vouched for."""
    if len(raw) > MAX_SIZE:
        return None, "size"
    msg, key, why = admit_headers(raw, own, authserv, mail, allow)
    if why is not None:
        return None, why
    try:
        if forwarded_subject(msg):          # the subject says it: no text is made of the body (a forward is never a request), its files are listed
            found = []
            if ref_base:
                try:
                    found = with_refs(ref_base, files_in_child(raw))
                except Exception as e:      # the forward is told all the same
                    log(f"the files of a forward were not listed ({e.__class__.__name__})")
            return forward_update(key, found), None
        text, forward, files = text_and_forward_in_child(raw)
        found = with_refs(ref_base, files) if ref_base else []
        return build_update(msg, key, text, forward, found, sent_ids)
    except TooSlow:
        return None, "slow"
    except Exception:       # a message the parser cannot read admits nothing, and never ends the process
        return None, "unparsable"


def admit_headers(raw: bytes, own: str, authserv: str, mail, allow=None):
    """(msg, sender key, None) when every check on the headers passes, else (None, None, the class): the header half of inspect_message, which the
    large path runs on the header block alone. `allow` is asked last, just before the expensive part."""
    block = re.search(rb"\r?\n\r?\n", raw)
    if (block.start() if block else len(raw)) > HEADER_BLOCK_MAX:
        return None, None, "size"       # a header block this long is not a message a person wrote, and the library takes time on it
    try:
        msg = BytesParser(policy=policy.default).parsebytes(raw, headersonly=True)      # the headers only: the body is parsed in the budgeted child
        if any(len(str(value)) > HEADER_VALUE_MAX for _, value in msg.raw_items()):
            return None, None, "size"
        if any("Header" in type(defect).__name__ or "Envelope" in type(defect).__name__ for defect in msg.defects):
            return None, None, "unparsable"       # a line of the header block that is not a header ends the block: what follows it is not read as headers
        long = {name.lower() for name, value in msg.raw_items() if len(str(value)) > ADDRESS_HEADER_MAX}
        if long & {"from", "sender", "to", "cc"}:
            return None, None, "size"
        sender = one_address(msg, "From", mail)
        if sender is None:
            return None, None, "sender"
        key = mail.address_key(sender)
        if key == mail.address_key(own):
            return None, None, "self"
        ok, why = authenticated(topmost_results(msg, authserv), mail.domain_of(key))
        if not ok:
            return None, None, why
        if any(name.lower().startswith("resent-") for name in msg.keys()):
            return None, None, "sender"
        if msg.get_all("Sender"):
            other = one_address(msg, "Sender", mail)
            if other is None or mail.address_key(other) != key:
                return None, None, "sender"
        if recipient_set(msg, mail) != {mail.address_key(own)}:
            return None, None, "not-private"
        if automatic(msg, key):
            return None, None, "automatic"
        if allow is not None and not allow(key, mail.domain_of(key)):
            return None, None, "rate"
        return msg, key, None
    except Exception:       # a header the parser cannot read admits nothing, and never ends the process
        return None, None, "unparsable"


def with_refs(ref_base: str, files: list) -> list:
    """The `attachments` of an update: each file with its ref `<ref_base>:<file number>`."""
    return [{"ref": f"{ref_base}:{f['part']}", "name": f["name"], "size": f["size"], "type": f["type"]} for f in files]


def forward_update(key: str, found=()) -> dict:
    """The update of a forward told by its subject: its files, and no word of the body."""
    update = {"sender": key, "chat": key, "private": True, "text": None, "action": None, "action_ref": None, "reply_to": None, "forwarded": True}
    if found:
        update["attachments"] = list(found)
    return update


def build_update(msg, key: str, text: str, forward: bool, found: list, sent_ids):
    """(update, None) from the text and the files of an admitted message, or (None, "empty") when there is neither. A text over MAX_TEXT does not travel, not even in part (a
    shortened sentence can say the opposite of the whole one): its length does, in `text_length`; a forward's text is read by nobody, so nothing is said of its length."""
    long = len(text) if len(text) > MAX_TEXT else None
    said = text if text and long is None else None
    if forward:
        update = {"sender": key, "chat": key, "private": True, "text": said, "action": None, "action_ref": None, "reply_to": None,
                  "forwarded": True}
        if found:
            update["attachments"] = found
        return update, None
    if not text and not found:
        return None, "empty"
    reply_to = None
    found_id = re.search(r"<[^<>\s]+>", str(msg.get("In-Reply-To") or ""))
    if found_id and found_id.group(0) in sent_ids(key):
        reply_to = found_id.group(0)
    update = {"sender": key, "chat": key, "private": True, "text": said, "action": None, "action_ref": None, "reply_to": reply_to}
    if long is not None:
        update["text_length"] = long
    if found:
        update["attachments"] = found
    return update, None


# --- a FETCH answer: a closed grammar over what a server says -----------------------------------------------------------------------


class Odd(ValueError):
    """A server's answer is not one of the forms read here. Never a guess."""


class Atom(bytes):
    """A word of an answer written without quotes (NIL and numbers are atoms): a quoted "NIL" is a string and stays plain bytes."""


ATOM = re.compile(rb"[A-Za-z0-9.\[\]<>+\-_/\\$:@=&;,!?#'^`|~]+")
QUOTED_RUN = re.compile(rb'[^"\\\r\n\x00]*')       # one class and no alternation: nothing to backtrack
SPACES = re.compile(rb" +")


def quoted(text: bytes, pos: int):
    """(the string, the position after it) of a quoted string that starts at `pos`."""
    pieces, pos = [], pos + 1
    while True:
        run = QUOTED_RUN.match(text, pos)
        pieces.append(run.group())
        pos = run.end()
        if text[pos:pos + 1] == b'"':
            return b"".join(pieces), pos + 1
        if text[pos:pos + 2] not in (b'\\"', b"\\\\"):
            raise Odd("a quoted string")
        pieces.append(text[pos + 1:pos + 2])
        pos += 2


def responses(data) -> list:
    """The responses of what imaplib gives for a UID FETCH (bytes, and a tuple of a prefix ending in `{n}` and its literal), each as the list
    inside its parentheses. Iterative, at most DEPTH_MAX deep, one token at a time: linear in what the server sent."""
    if not data or data == [None]:
        return []
    found, stack, numbered, glued = [], [], False, False     # glued: a word or string was just read, so a space or `)` comes next
    for item in data:
        literal = None
        if isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], bytes) and isinstance(item[1], bytes):
            text, literal = item
            brace = text.rfind(b"{")
            size = text[brace + 1:-1] if brace >= 0 and text.endswith(b"}") else b""
            if not size.isdigit() or len(size) > 12 or int(size) != len(literal):
                raise Odd("a literal")
            text = text[:brace]
        elif isinstance(item, bytes):
            text = item
        else:
            raise Odd("an item")
        pos, end, closed = 0, len(text), False
        while pos < end:
            byte = text[pos:pos + 1]
            if byte == b" ":
                pos, glued = SPACES.match(text, pos).end(), False
                continue
            if closed or (glued and byte != b")"):
                raise Odd("two tokens with nothing between them")
            if byte == b"(":
                if not stack and not numbered:
                    raise Odd("a list with no response number")
                if len(stack) >= DEPTH_MAX:
                    raise Odd("lists nested too deep")
                stack.append([])
                pos += 1
            elif byte == b")":
                if not stack:
                    raise Odd("a parenthesis that opens nothing")
                done = stack.pop()
                if stack:
                    stack[-1].append(done)
                else:
                    found.append(done)
                    numbered, closed = False, True
                pos, glued = pos + 1, False
            else:
                if byte == b'"':
                    value, pos = quoted(text, pos)
                else:
                    word = ATOM.match(text, pos)
                    if not word:
                        raise Odd("a byte outside the grammar")
                    value, pos = Atom(word.group()), word.end()
                if stack:
                    stack[-1].append(value)
                elif not numbered and type(value) is Atom and value.isdigit():
                    numbered = True
                else:
                    raise Odd("a response starts with its number")
                glued = True
        if literal is not None:
            if not stack or glued:
                raise Odd("a literal out of place")
            stack[-1].append(literal)
            glued = True
        elif stack or (numbered and not closed):
            raise Odd("a line ends inside a response")
        else:
            glued = False
    if stack or numbered:
        raise Odd("a response is not closed")
    return found


def answer(data, uid: int, item: str):
    """The value of `item` in the response that has `UID <uid>`; None when no response of that uid brings a part of the message (it is gone). A
    second such value, or a body item other than the one asked for (another section or origin, a partial ignored), is Odd."""
    wanted, hits, other = item.upper().encode("ascii"), [], False
    for response in responses(data):
        names, values = response[0::2], response[1::2]
        if len(response) % 2 or any(type(name) is not Atom for name in names):
            raise Odd("a response is pairs of a name and a value")
        pairs = [(name.upper(), value) for name, value in zip(names, values)]
        if not any(name == b"UID" and type(value) is Atom and value.isdigit() and len(value) <= 12 and int(value) == uid for name, value in pairs):
            continue
        for name, value in pairs:
            if name == wanted:
                hits.append(value)
            elif name.startswith(b"BODY"):
                other = True
    if len(hits) > 1 or (other and not hits):
        raise Odd("not the one answer asked for")
    return hits[0] if hits else None


def is_nil(value) -> bool:
    return type(value) is Atom and value.upper() == b"NIL"


def string_of(value):
    """The bytes of a string value (b"" for NIL, None for no value); anything else is Odd."""
    if value is None or type(value) is bytes:
        return value
    if is_nil(value):
        return b""
    raise Odd("not a string")


# --- the structure of a large message (RFC 3501, BODYSTRUCTURE) ---------------------------------------------------------------------


MIME_TOKEN = re.compile(rb"[!#$%&'*+\-.0-9A-Z^_`a-z{|}~]+")
TEXT_CHARSET = re.compile(rb"[A-Za-z0-9._:+-]{1,40}")
TEXT_ENCODINGS = ("7bit", "8bit", "binary", "quoted-printable", "base64")
IDENTITY_ENCODINGS = ("7bit", "8bit", "binary")


def structure_token(value) -> str:
    if type(value) is not bytes or not MIME_TOKEN.fullmatch(value):
        raise Odd("a media type")
    return value.decode("ascii").lower()


def structure_params(value) -> dict:
    """{lower-case key: the bytes}, the first of a key wins."""
    if is_nil(value):
        return {}
    if not isinstance(value, list) or len(value) % 2 or any(type(x) is not bytes for x in value):
        raise Odd("parameters are pairs of strings")
    found = {}
    for key, item in zip(value[0::2], value[1::2]):
        found.setdefault(key.decode("latin-1").lower(), item)
    return found


def structure_disposition(value):
    """(the disposition, lower case, or None; its parameters)."""
    if value is None or is_nil(value):
        return None, {}
    if not isinstance(value, list) or len(value) != 2 or type(value[0]) is not bytes:
        raise Odd("a disposition")
    return value[0].decode("latin-1").lower(), structure_params(value[1])


def optional_string(value):
    if is_nil(value):
        return None
    if type(value) is not bytes:
        raise Odd("a string or NIL")
    return value


def structure(value, within: str = "") -> dict:
    """The tree of a BODYSTRUCTURE value, built with no recursion. A node: section, type, subtype, params, cid, encoding, octets, disposition,
    dparams, children, inner. An attached message (message/*) has no children; `inner` is the body value of an attached message (rfc822, global), kept as
    the server gave it and read by structure_files. `within` is the section of the attached message that `value` is the body of: its multipart root has
    that section, a root of one part `<within>.1` (RFC 3501 6.4.5)."""
    root = {}
    pending = [(value, within, root)]
    while pending:
        body, section, node = pending.pop()
        if not isinstance(body, list) or not body:
            raise Odd("a body is a list")
        node.update(section=section, params={}, cid=None, encoding="7bit", octets=0, disposition=None, dparams={}, children=[], inner=None)
        if isinstance(body[0], list):
            count = 1
            while count < len(body) and isinstance(body[count], list):
                count += 1
            if count == len(body):
                raise Odd("a multipart has a subtype")
            node.update(type="multipart", subtype=structure_token(body[count]))
            extension = body[count + 1:]
            if extension:
                node["params"] = structure_params(extension[0])
            if len(extension) > 1:
                node["disposition"], node["dparams"] = structure_disposition(extension[1])
            node["children"] = [{} for _ in range(count)]
            pending.extend((child, f"{section}.{n}" if section else str(n), node["children"][n - 1]) for n, child in enumerate(body[:count], 1))
            continue
        if len(body) < 7:
            raise Odd("a part has seven fields")
        kind, subtype = structure_token(body[0]), structure_token(body[1])
        if len(kind) > FILE_TYPE_MAX or kind == "multipart":       # a multipart is a list of bodies: a leaf that says it is one has no parts to read
            raise Odd("a media type")
        optional_string(body[4])
        octets = body[6]
        if type(octets) is not Atom or not octets.isdigit() or len(octets) > 12:
            raise Odd("a size is a number")
        encoding = optional_string(body[5])
        node.update(section=f"{within}.1" if within and node is root else section or "1", type=kind, subtype=subtype, params=structure_params(body[2]), cid=optional_string(body[3]),
                    encoding=encoding.decode("latin-1").lower() if encoding else "7bit", octets=int(octets))
        if kind == "text":
            at = 9          # lines, md5, then the disposition
        elif kind == "message" and subtype in ("rfc822", "global") and len(body) > 7 and isinstance(body[7], list):
            at = 11         # envelope, body, lines, md5
            if len(body) > 8:
                node["inner"] = body[8]
        else:
            at = 8          # md5
        if len(body) > at:
            node["disposition"], node["dparams"] = structure_disposition(body[at])
    return root


def visited(root: dict, limit: int = PARTS_MAX) -> list:
    """The nodes in the order message_parts visits them: at most `limit`, containers counted."""
    found, pending = [], [root]
    while pending and len(found) < limit:
        node = pending.pop()
        found.append(node)
        pending.extend(reversed(node["children"]))
    return found


def attached(root: dict) -> bool:
    return any(node["type"] == "message" and node["subtype"] in ("rfc822", "global") for node in visited(root))


def body_part(root: dict, subtype: str):
    """The node EmailMessage.get_body((subtype,)) would take (its _find_body), or None: attachments skipped; of a multipart/related only the part
    its `start` names, else the first; of any other multipart the parts in order."""
    pending = [root]
    while pending:
        node = pending.pop()
        if node["disposition"] == "attachment":
            continue
        if node["type"] == "text":
            if node["subtype"] == subtype:
                return node
        elif node["type"] == "multipart":
            children = node["children"]
            if node["subtype"] == "related":
                start = node["params"].get("start")
                children = [next((c for c in children if start and c["cid"] == start), children[0])]
            pending.extend(reversed(children))
    return None


def decode_named(raw: bytes, charset: str) -> str:
    codec = "utf-8"
    try:
        found = codecs.lookup(charset or "utf-8").name
        if found not in ("punycode", "idna"):      # quadratic on a long value, and no mail client writes a name with them
            codec = found
    except (LookupError, ValueError):
        pass
    try:
        return raw.decode(codec, "replace")
    except Exception:       # a codec that is not of text, or takes no `replace`
        return raw.decode("utf-8", "replace")


def parameter(params: dict, key: str):
    """(whether the parameter is there, its text or None when it cannot be read): the RFC 2231 forms first (`key*`, or `key*0`, `key*0*` ...
    consecutive from 0), else the plain value, with its encoded words when it holds `=?`."""
    try:
        if f"{key}*" in params:
            pieces = [(params[f"{key}*"], True)]
        else:
            pieces = []
            for n in range(CONTINUATIONS_MAX):
                if f"{key}*{n}*" in params:
                    pieces.append((params[f"{key}*{n}*"], True))
                elif f"{key}*{n}" in params:
                    pieces.append((params[f"{key}*{n}"], False))
                else:
                    break
        if pieces:
            charset, raw, left = "", [], RAW_NAME_MAX
            for n, (value, encoded) in enumerate(pieces):
                value, left = value[:left], left - len(value[:left])
                if encoded:
                    if n == 0 and value.count(b"'") >= 2:
                        first, _, value = value.split(b"'", 2)
                        charset = first.decode("latin-1")
                    value = urllib.parse.unquote_to_bytes(value)
                raw.append(value)
            whole = b"".join(raw)
            if whole:           # an extended value of nothing is no parameter at all, as the library reads it: the next name is looked at
                return True, decode_named(whole, charset)
        if key not in params:
            return False, None
        value = params[key][:RAW_NAME_MAX]
        if b"=?" not in value:
            return True, value.decode("utf-8", "replace")
        words = decode_header(value[:WORD_NAME_MAX].decode("utf-8", "replace"))
        return True, "".join(word if isinstance(word, str) else decode_named(word, charset or "raw-unicode-escape") for word, charset in words)
    except Exception:       # a name that cannot be read is no name
        return True, None


def structure_name(node: dict):
    """The file name of a part as get_filename finds it: the disposition's `filename`, else the type's `name`; stripped, or None."""
    there, named = parameter(node["dparams"], "filename")
    if not there:
        there, named = parameter(node["params"], "name")
    return named.strip() if named else None


def structure_files_among(root: dict, nodes: list, taken: int) -> list:
    """[(file, node)]: the files among `nodes` of the body `root` by the rule of files_among, numbered after `taken`. `size` is exact for an identity
    encoding; for base64 it is null unless what the octets must decode to (at least 45 of every 62) is over the cap, so that the bridge refuses it by name
    before any fetch."""
    bodies = [body_part(root, "plain"), body_part(root, "html")]
    cap, files = CAPABILITIES["max_attachment_bytes"], []
    for node in nodes:
        if taken + len(files) >= FILES_MAX:
            break
        if node["type"] in ("multipart", "message") or any(node is body for body in bodies):
            continue
        attachment = node["disposition"] == "attachment"
        if not attachment and node["cid"] is not None:
            continue
        named = structure_name(node)
        if not (attachment or named):
            continue
        size = None
        if node["encoding"] in IDENTITY_ENCODINGS:
            size = node["octets"]
        elif node["encoding"] == "base64" and node["octets"] * 45 // 62 > cap:
            size = node["octets"] * 45 // 62
        kind = f"{node['type']}/{node['subtype']}"
        files.append(({"part": taken + len(files) + 1, "name": clean_file_name(named), "type": kind if len(kind) <= FILE_TYPE_MAX else None,
                       "size": size}, node))
    return files


def structure_files(root: dict) -> list:
    """[(file, node)]: the files of a large message by the rule of message_file_parts, numbered the same way; the one function numbers them for the
    update and for the fetch. An attached message whose body is Odd gives no file."""
    nodes = visited(root)
    files, spent = structure_files_among(root, nodes, 0), len(nodes)
    for node in nodes:
        if len(files) >= FILES_MAX or spent >= PARTS_MAX:
            break
        if node["inner"] is None:
            continue
        try:
            inner = structure(node["inner"], node["section"])
        except Odd:         # its own files alone are lost
            continue
        within = visited(inner, PARTS_MAX - spent)
        spent += len(within)
        files += structure_files_among(inner, within, len(files))
    return files


def text_message(node: dict, data: bytes) -> bytes:
    """A message of one text part for the child, from the bytes the server gave: the type, a charset of a closed shape, an encoding of a closed set."""
    encoding = node["encoding"]
    if encoding not in TEXT_ENCODINGS:
        raise ValueError("an encoding of no text")
    charset = node["params"].get("charset", b"")
    charset = charset.decode("ascii") if TEXT_CHARSET.fullmatch(charset) else "utf-8"
    head = f'Content-Type: text/{node["subtype"]}; charset="{charset}"\r\nContent-Transfer-Encoding: {encoding}\r\n\r\n'
    return head.encode("ascii") + data


# --- the mailbox: read only ---------------------------------------------------------------------------------------------------------


LOGIN_REFUSED = ("authenticationfailed", "authentication failed", "invalid credentials", "login failed", "invalid login", "bad credentials",
                 "authorizationfailed", "username and password not accepted")


def login_refused(text: str) -> bool:
    """Whether an IMAP login error says the credentials are wrong (exit 3), and not that the server is busy or limited (a restart tries
    again): `NO [UNAVAILABLE]` and `NO [LIMIT]` must not stop the bridge for good."""
    lowered = text.lower()
    return any(word in lowered for word in LOGIN_REFUSED)


def connect_imap(settings: dict, mail, password: str):
    """A logged-in IMAP connection, TLS before the password, capped from the server's first word (Capped). A refused login is not-configured (exit 3)."""
    try:
        port = int(settings.get("imap_port") or 993)
        security = mail.security_for("imap", settings["imap_host"], port, settings.get("imap_security"))
    except (mail.EmailError, ValueError) as e:
        raise ProviderError(str(getattr(e, "reason", e)), EXIT_USAGE, "usage") from None
    try:
        imap = mail.imap_connect(settings["imap_host"], port, security, timeout_seconds(), opened=Capped)
        imap.capped.arm()
        imap.login(settings.get("username") or settings["address"], password)
    except mail.TlsError as e:
        raise ProviderError(e.reason, EXIT_NOT_CONFIGURED, "not-configured") from None
    except imaplib.IMAP4.error as e:
        if login_refused(" ".join(a.decode("latin-1") if isinstance(a, bytes) else str(a) for a in e.args)):
            raise ProviderError("the IMAP server refused the login: check the address and the app password", EXIT_NOT_CONFIGURED,
                                "not-configured") from None
        raise ProviderError("the IMAP server did not take the login now (not a refusal of the password); the bridge tries again",
                            EXIT_SERVICE) from None
    except (OSError, ssl.SSLError) as e:
        raise ProviderError(f"cannot reach the IMAP server ({e.__class__.__name__})", EXIT_SERVICE) from None
    return imap


class FetchRefused(ProviderError):
    """The server answered a FETCH with NO: the message could not be read now. Whether that is the message or the server is told by what
    the same connection does next (a NOOP)."""


class NotNow(FetchRefused):
    """No connection is left for a large message in this pass: it is tried again, and that is not a try."""


class OverBudget(ProviderError):
    """A server sent more than what was armed for. The connection is not used again."""


class Gone(ProviderError):
    """The mailbox no longer has the message."""

    def __init__(self):
        super().__init__("the mailbox no longer has this message", kind="gone")


class Stopping(Exception):
    """Nobody reads what this process says any more: the message stays as it was, and the next start handles it."""


class NotThere(Exception):
    """A header, a structure or a text that the side connection has no response for."""


class TooLarge(Exception):
    """A large message is not served: the class of the refusal, and nothing of the message."""

    def __init__(self, why: str):
        super().__init__(why)
        self.why = why


class Bounded:
    """What a connection reads, under a byte budget and a deadline: it replaces the `read` and `readline` of one imaplib instance (imaplib calls
    them on itself), so that a server can make this process neither hold nor wait for more than was armed. A literal over the budget is refused on
    its `{n}`, before a byte of it is stored."""

    PIECE = 65536
    LITERAL_DIGITS = 13         # a literal size this long is refused before imaplib makes a number of it (quadratic on some interpreters)

    def __init__(self, imap, clock=time.monotonic):
        self.clock, self.buffer = clock, bytearray()
        self.left, self.deadline = 0, 0.0
        pending = getattr(imap, "_readbuf", None)       # Python 3.14: imaplib buffers for itself over the socket, and its `file` is not to be read
        if pending is None:
            self.piece = imap.file.read1
        else:
            self.buffer += b"".join(pending)
            self.piece = imap.sock.recv
        imap.sock.settimeout(min(timeout_seconds(), 10.0))
        imap.read, imap.readline = self.read, self.readline

    def arm(self, budget: int, deadline: float) -> None:
        self.left, self.deadline = budget, deadline

    def check(self) -> None:
        if self.clock() >= self.deadline:
            raise TimeoutError("the server took too long")

    def over(self):
        return OverBudget("the mailbox server sent more than the channel reads")

    def more(self) -> bytes:
        self.check()
        return self.piece(self.PIECE)

    def take(self, n: int) -> bytes:
        found = bytes(self.buffer[:n])
        del self.buffer[:n]
        self.left -= len(found)
        return found

    def readline(self) -> bytes:
        self.check()
        searched = 0
        while True:
            end = self.buffer.find(b"\n", searched)
            if end >= 0:
                break
            searched = len(self.buffer)
            if searched > self.left:
                raise self.over()
            piece = self.more()
            if not piece:
                return self.take(searched) if searched <= self.left else b""
            self.buffer += piece
        if end + 1 > self.left:
            raise self.over()
        line = self.take(end + 1)
        stripped = line.rstrip(b"\r\n")
        if stripped.endswith(b"}") and len(stripped) > self.LITERAL_DIGITS and stripped[-self.LITERAL_DIGITS - 1:-1].isdigit():
            raise self.over()
        return line

    def read(self, size: int) -> bytes:
        self.check()
        if size > self.left:
            raise self.over()
        while len(self.buffer) < size:
            piece = self.more()
            if not piece:
                break
            self.buffer += piece
        return self.take(size)


class Capped:
    """What the greeting, the login or one command may make a connection hold: imaplib reads as it always did, and an answer over the limit is
    refused, a literal on its `{n}`, before a byte of it is stored. The size a server states for a message is only its word."""

    LIMIT = 2 * MAX_SIZE + 65536        # some servers state a size a little under the true one: a message of at most MAX_SIZE is still read

    def __init__(self, imap):
        self.imap, self.left = imap, self.LIMIT
        self.inner_read, self.inner_readline = imap.read, imap.readline
        imap.read, imap.readline = self.read, self.readline
        imap.capped = self

    def arm(self) -> None:
        self.left = self.LIMIT
        self.imap.untagged_responses.clear()        # what an earlier command left is held no longer

    def take(self, n: int) -> None:
        self.left -= n
        if self.left < 0:
            raise OverBudget("the mailbox server sent more than the channel reads")

    def read(self, size: int) -> bytes:
        self.take(size)
        return self.inner_read(size)

    def readline(self) -> bytes:
        line = self.inner_readline()
        self.take(len(line))
        return line


class Mailbox:
    """The INBOX, opened with EXAMINE. Nothing here changes it; the only commands are those of ALLOWED_IMAP."""

    def __init__(self, imap):
        self.imap, self.cap = imap, getattr(imap, "capped", None) or Capped(imap)

    def examine(self):
        """(uidvalidity, highest uid now) of the INBOX."""
        self.cap.arm()
        typ, _ = self.imap.select("INBOX", readonly=True)       # EXAMINE
        if typ != "OK":
            raise ProviderError("the IMAP server would not open the INBOX")
        validity = self._number("UIDVALIDITY")
        if validity is None:
            raise ProviderError("the IMAP server did not say its UIDVALIDITY")
        following = self._number("UIDNEXT")
        return validity, (following - 1 if following else self.highest())

    def _number(self, name: str):
        try:
            found = self.imap.response(name)[1]
            return int(found[0]) if found and found[0] is not None else None
        except (ValueError, TypeError, IndexError):
            return None

    def noop(self) -> None:
        self.cap.arm()
        self.imap.noop()

    def search(self, spec: str) -> list:
        self.cap.arm()
        typ, data = self.imap.uid("SEARCH", "UID", spec)
        if typ != "OK":
            raise ProviderError("the IMAP search failed")
        return sorted(int(n) for n in (data[0] or b"").split() if n.isdigit())

    def highest(self) -> int:
        """The highest uid of the INBOX (0 when it is empty): `UID SEARCH UID *`."""
        return max(self.search("*") or [0])

    def new_uids(self, after: int, window: int = SEARCH_WINDOW) -> list:
        """The uids above `after`, at most one window of them at a time: an unbounded `n:*` over a backlog is a reply line longer than the IMAP
        library reads (and a range ending in `*` always matches the highest message, even below n)."""
        top, low = self.highest(), after + 1
        while low <= top:
            found = [uid for uid in self.search(f"{low}:{min(low + window - 1, top)}") if uid > after]
            if found:
                return found
            low += window
        return []

    def size(self, uid: int):
        """The size of a message, or None when the server has no such message any more; a failed command is an error, not a bad message."""
        self.cap.arm()
        typ, data = self.imap.uid("FETCH", str(uid), "(RFC822.SIZE)")
        if typ != "OK":
            raise FetchRefused("the IMAP fetch was refused")
        found = re.search(rb"RFC822\.SIZE (\d+)", b" ".join(x if isinstance(x, bytes) else x[0] for x in data if x))
        return int(found.group(1)) if found else None

    def fetch(self, uid: int, part: str = "BODY.PEEK[]"):
        self.cap.arm()
        typ, data = self.imap.uid("FETCH", str(uid), f"({part})")
        if typ != "OK":
            raise FetchRefused("the IMAP fetch was refused")
        for item in data:
            if isinstance(item, tuple) and len(item) == 2 and isinstance(item[1], bytes):
                return item[1]
        return None

    def item(self, uid: int, spec: str, name: str):
        """One item of one message on a bounded connection, by the closed grammar (`answer`): None when the message is gone, NO is FetchRefused."""
        self.imap.untagged_responses.clear()      # what an earlier command left is not this one's answer
        typ, data = self.imap.uid("FETCH", str(uid), f"({spec})")
        if typ != "OK":
            raise FetchRefused("the IMAP fetch was refused")
        return answer(data, uid, name)

    def header(self, uid: int):
        return string_of(self.item(uid, f"BODY.PEEK[HEADER]<0.{HEADER_BLOCK_MAX + 5}>", "BODY[HEADER]<0>"))

    def structure_of(self, uid: int, bounded: Bounded):
        """The tree of the message, its reply at most STRUCTURE_MAX of what is left; None when the message is gone."""
        before = bounded.left
        allowed = bounded.left = min(before, STRUCTURE_MAX)
        found = self.item(uid, "BODYSTRUCTURE", "BODYSTRUCTURE")
        bounded.left = before - (allowed - bounded.left)
        return None if found is None else structure(found)

    def logout(self) -> None:
        try:
            self.imap.logout()
        except Exception:
            pass

    def drop(self) -> None:
        """Close with no LOGOUT: a connection whose state is not known."""
        try:
            self.imap.shutdown()
        except Exception:
            pass


def topmost_header(msg):
    """(authserv-id, [dmarc results]) of the topmost Authentication-Results header of a message, or (None, []) when there is none or it does
    not start with an id (some hosts write `spf=pass ...` first) or cannot be read. Only the topmost counts: a header further down may be one
    the sender wrote. Each dmarc result is its word (pass, fail, none...)."""
    for name, value in msg.raw_items():
        if name.lower() == "authentication-results":
            found = parse_auth_results(str(value))
            if not found or not AUTHSERV.fullmatch(found[0]):
                return None, []
            return found[0], [r["result"] for r in found[1] if r["method"] == "dmarc"]
    return None, []


def authserv_ids_seen(box: Mailbox, count: int = 5):
    """([the id of the topmost header of each of the newest `count` messages, in the order first seen], [(that id or None, its dmarc results)
    for each message looked at])."""
    per_message = []
    top = box.highest()
    for uid in box.search(f"{max(1, top - 200)}:{max(1, top)}")[-count:]:
        head = box.fetch(uid, "BODY.PEEK[HEADER]")
        if head is not None:
            per_message.append(topmost_header(BytesParser(policy=policy.default).parsebytes(head, headersonly=True)))
    ids = []
    for found, _ in per_message:
        if found and found not in ids:
            ids.append(found)
    return ids, per_message


NO_DMARC = ("the channel admits a message only when the server's own header holds exactly one dmarc=pass aligned to the From domain; a host "
            "that writes no DMARC result (or a message that fails it) is refused, whoever sent it")


# --- the mailbox: sending a card ----------------------------------------------------------------------------------------------------


def connect_smtp(settings: dict, mail, password: str):
    """A logged-in SMTP connection. The password is sent only after TLS. A refused login is not-configured (exit 3)."""
    try:
        port = int(settings.get("smtp_port") or 587)
        security = mail.security_for("smtp", settings["smtp_host"], port, settings.get("smtp_security"))
    except (mail.EmailError, ValueError) as e:
        raise ProviderError(str(getattr(e, "reason", e)), EXIT_USAGE, "usage") from None
    try:
        server = mail.smtp_connect(settings["smtp_host"], port, security, timeout_seconds())
    except mail.TlsError as e:
        raise ProviderError(e.reason, EXIT_SERVICE) from None
    except (OSError, smtplib.SMTPException) as e:
        raise ProviderError(f"cannot reach the SMTP server ({e.__class__.__name__})", EXIT_SERVICE) from None
    try:
        server.login(settings.get("username") or settings["address"], password)
    except smtplib.SMTPAuthenticationError as e:
        close_smtp(server)
        if e.smtp_code in (530, 534, 535, 538):
            raise ProviderError("the SMTP server refused the login: check the address and the app password", EXIT_NOT_CONFIGURED,
                                "not-configured") from None
        raise ProviderError(f"the SMTP server did not take the login now ({e.smtp_code}); not a refusal of the password", EXIT_SERVICE) from None
    except (OSError, smtplib.SMTPException) as e:
        close_smtp(server)
        raise ProviderError(f"the SMTP login failed ({e.__class__.__name__})", EXIT_SERVICE) from None
    return server


def close_smtp(server) -> None:
    try:
        server.quit()
    except Exception:
        try:
            server.close()
        except Exception:
            pass


def subject_of(text: str, mail) -> str:
    """The Subject: the first non-blank line of the card, controls removed, `=?` broken (a mail library would decode it), at most 78
    characters. Never refused: the card is text from a project, and a subject is only a label."""
    line = next((l for l in text.split("\n") if l.strip()), "")
    line = CONTROLS.sub(" ", line).replace("\u2028", " ").replace("\u2029", " ").replace("=?", "= ?").strip()
    line = " ".join(line.split())[:SUBJECT_MAX].rstrip() or "openhora"
    return mail.header_text(line, "the subject")


APPROVES_LINE = re.compile(r"^Approving applies exactly the text above \((sha256 [0-9a-f]{64})\)\.$")


def render_body(message: dict) -> str:
    """The body: the card's text, with the lines that say how to act (the typed commands, turned into what an e-mail reply says, and the
    hash the approval is of) moved up under its first line, where a mail client's preview and a clipped message still show them, and the
    link as a line. The footer is NAMED by the bridge (`message["footer"]`, the lines it appended, which `text` still ends with); it is never
    inferred from the text. A message without that field, or whose text does not end with exactly those lines, moves nothing: the decision's own
    text, an e-mail body for one, stays byte for byte, however much its last paragraph looks like a footer."""
    text = message["text"]
    footer = message.get("footer")
    tail = "\n\n" + "\n".join(footer) if isinstance(footer, list) and footer and all(isinstance(x, str) for x in footer) else None
    body = text
    if tail and text.endswith(tail) and "\n" not in "".join(footer):
        head = text[:len(text) - len(tail)]
        typed = [TYPED_LINE.match(line) for line in footer]
        moved = [("Reply to this e-mail with: " + t.group(1)) if t else f"Approving applies exactly the text below ({APPROVES_LINE.match(line).group(1)})."
                 for line, t in zip(footer, typed) if t or APPROVES_LINE.match(line)]
        rest = [line for line, t in zip(footer, typed) if not t and not APPROVES_LINE.match(line)]
        if moved:
            first, _, after = head.partition("\n")
            body = "\n".join([first, "", *moved]) + (("\n" + after) if after else "") + (("\n\n" + "\n".join(rest)) if rest else "")
    link = message.get("link")
    if link:
        label, url = str(link.get("label") or "Link"), str(link.get("url") or "")
        if not re.fullmatch(r"https?://[^\s\x00-\x1f\x7f]{1,%d}" % LINK_MAX, url) or CONTROLS.search(label):
            raise ProviderError("the link of a message is an http(s) address with no space", EXIT_USAGE, "usage")
        body += f"\n\n{label}: {url}"
    return body


def check_message(message, mail) -> dict:
    """The neutral message, or a usage ProviderError: text within the capabilities, no action, no document."""
    if not isinstance(message, dict) or not isinstance(message.get("text"), str) or not message["text"].strip():
        raise ProviderError("a message has text", EXIT_USAGE, "usage")
    if len(message["text"]) > CAPABILITIES["max_text"]:
        raise ProviderError(f"the text is {len(message['text'])} characters; this provider takes {CAPABILITIES['max_text']}", EXIT_USAGE,
                            "usage")
    if message.get("actions"):
        raise ProviderError("e-mail has no buttons: the bridge folds actions into typed lines", EXIT_USAGE, "usage")
    if message.get("document"):
        raise ProviderError("e-mail takes no document: the whole text of a decision is in the body", EXIT_USAGE, "usage")
    return message


class SentLedger:
    """The Message-IDs sent to each chat (the last SENT_KEEP): what a reply may name. No text, no subject."""

    def __init__(self, base: str):
        self.path = os.path.join(base, SENT)
        self.lock = threading.Lock()
        self.data = {k: [x for x in v if isinstance(x, str)] for k, v in (read_json(self.path, {"chats": {}}).get("chats") or {}).items()
                     if isinstance(v, list)}

    def ids(self, chat: str) -> set:
        with self.lock:
            return set(self.data.get(chat, ()))

    def knows(self, chat: str) -> bool:
        """Whether this provider has ever sent to this address (a person it writes to, not a stranger)."""
        with self.lock:
            return bool(self.data.get(chat))

    def add(self, chat: str, message_id: str) -> None:
        with self.lock:
            kept = (self.data.get(chat, []) + [message_id])[-SENT_KEEP:]
            self.data[chat] = kept
            write_private_json(self.path, {"chats": self.data})


def send_card(settings: dict, password: str, mail, chat: str, message: dict, ledger: SentLedger, when=None) -> str:
    """Send one card: a plain-text message to `chat`. The Message-ID is random, remembered, and returned. SMTP acceptance is all this can
    know: the delivery of a card is proved later, by a reply that names its Message-ID."""
    try:
        recipient = mail.normalize_address(chat)
    except mail.EmailError as e:
        raise ProviderError(f"chat: {e.reason}", EXIT_USAGE, "usage") from None
    own = mail.normalize_address(settings["address"])
    if mail.address_key(recipient) == mail.address_key(own):
        raise ProviderError("a card is never sent to the mailbox's own address", EXIT_USAGE, "usage")
    check_message(message, mail)
    subject = subject_of(message["text"], mail)
    body = render_body(message)
    message_id = mail.message_id(mail.domain_of(own))
    built = mail.build_message(from_addr=own, to=[recipient], cc=[], subject=subject, body=body, attachments=[],
                               message_id_value=message_id, date=when or datetime.now(timezone.utc))
    built["Auto-Submitted"] = "auto-generated"
    data = built.as_bytes()
    server = connect_smtp(settings, mail, password)
    try:
        server.sendmail(own, [recipient], data)
    except smtplib.SMTPAuthenticationError:
        raise ProviderError("the SMTP server refused the login", EXIT_NOT_CONFIGURED, "not-configured") from None
    except smtplib.SMTPRecipientsRefused:
        raise ProviderError("the server refused the recipient: the card was not sent", EXIT_SERVICE) from None
    except (smtplib.SMTPException, OSError) as e:
        raise ProviderError(f"the SMTP exchange failed ({e.__class__.__name__}): the card may not have been sent", EXIT_SERVICE) from None
    finally:
        close_smtp(server)
    try:
        ledger.add(mail.address_key(recipient), message_id)
    except OSError:
        log("the sent record could not be written")
    return message_id


# --- one file into the folder the bridge made ---------------------------------------------------------------------------------------------


def open_content(out_dir: str) -> tuple:
    """(directory descriptor, file descriptor) of `<out_dir>/content`, new: created with O_EXCL and O_NOFOLLOW, mode 0600. The folder is opened
    without following a link, and the file is made inside it by descriptor, so a name in the folder can never lead the write elsewhere."""
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    try:
        dfd = os.open(out_dir, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | nofollow | getattr(os, "O_CLOEXEC", 0))
    except OSError:
        raise ProviderError("out is not a folder this provider can write to", EXIT_USAGE, "usage") from None
    try:
        fd = os.open("content", os.O_WRONLY | os.O_CREAT | os.O_EXCL | nofollow | getattr(os, "O_CLOEXEC", 0), 0o600, dir_fd=dfd)
    except FileExistsError:
        os.close(dfd)
        raise ProviderError("the output file exists already; the folder must be new") from None
    except OSError:
        os.close(dfd)
        raise ProviderError("the output file could not be created") from None
    try:
        os.fchmod(fd, 0o600)
    except OSError:
        pass
    return dfd, fd


def write_content(out_dir: str, data) -> dict:
    """Write `data` (bytes, or an iterable of pieces) as `<out_dir>/content` and say what was written: {"bytes", "sha256"}. A write that does not
    finish, a piece that cannot be had included, removes the file it made."""
    dfd, fd = open_content(out_dir)
    done = False
    try:
        digest, total = hashlib.sha256(), 0
        for piece in (data,) if isinstance(data, bytes) else data:
            view = memoryview(piece)
            while view:
                written = os.write(fd, view)
                digest.update(view[:written])
                total += written
                view = view[written:]
        done = True
    finally:
        os.close(fd)
        if not done:
            try:
                os.unlink("content", dir_fd=dfd)
            except OSError:
                pass
        os.close(dfd)
    return {"bytes": total, "sha256": digest.hexdigest()}


# --- the decoders of a part read in pieces -------------------------------------------------------------------------------------------


BASE64_ALPHABET = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="


def broken_part():
    return ProviderError("the file in the message is not encoded as it says")


def decode_base64(chunks):
    """Strict: white space dropped, no other byte outside the alphabet, nothing after the padding, a multiple of four in all."""
    held, padded = b"", False
    for chunk in chunks:
        clean = chunk.translate(None, b"\r\n\t ")
        if not clean:
            continue
        if padded or clean.translate(None, BASE64_ALPHABET):
            raise broken_part()
        block = held + clean
        whole = len(block) // 4 * 4
        block, held = block[:whole], block[whole:]
        at = block.find(b"=")
        if at >= 0:
            if block[at:] not in (b"=", b"==") or held:
                raise broken_part()
            padded = True
        if block:
            yield binascii.a2b_base64(block)
    if held:
        raise broken_part()


def decode_quoted_printable(chunks):
    """Whole lines at a time; a line over CHUNK is refused, so that what is held stays small."""
    held = b""
    for chunk in chunks:
        block = held + chunk
        first, last = block.find(b"\n"), block.rfind(b"\n")
        if (first if first >= 0 else len(block)) > CHUNK or len(block) - last - 1 > CHUNK:
            raise broken_part()
        held = block[last + 1:]
        if last >= 0:
            yield binascii.a2b_qp(block[:last + 1])
    if held:
        yield binascii.a2b_qp(held)


def decoded(chunks, encoding: str, max_bytes: int):
    """The pieces of the file, at most `max_bytes` in all: refused as soon as they pass it, before the piece that does is written."""
    if encoding == "base64":
        pieces = decode_base64(chunks)
    elif encoding == "quoted-printable":
        pieces = decode_quoted_printable(chunks)
    elif encoding in IDENTITY_ENCODINGS:
        pieces = chunks
    else:
        raise broken_part()
    total = 0
    for piece in pieces:
        total += len(piece)
        if total > max_bytes:
            raise ProviderError(f"the file is more than {max_bytes} bytes; at most {max_bytes} are taken", EXIT_USAGE, "usage")
        yield piece


def part_chunks(box: Mailbox, bounded: Bounded, uid: int, node: dict, deadline: float, stop: threading.Event):
    """The encoded bytes of one part, CHUNK at a time. Each answer is exactly the bytes asked for, or the fetch stops: a server whose count is
    wrong gives no file rather than a cut one (one byte more than stated is asked for at the end, so that a longer part is seen)."""
    section, octets, offset = node["section"], node["octets"], 0
    while True:
        if stop.is_set():
            raise ProviderError("the provider is stopping")
        want = min(CHUNK, octets - offset + 1)
        bounded.arm(want + 65536, deadline)
        chunk = string_of(box.item(uid, f"BODY.PEEK[{section}]<{offset}.{want}>", f"BODY[{section}]<{offset}>"))
        if chunk is None:
            raise Gone()
        if len(chunk) != min(want, octets - offset):
            raise ProviderError("the mailbox server did not give the part it described")
        offset += len(chunk)
        if chunk:
            yield chunk
        if len(chunk) < want:
            return


# --- the listen process -------------------------------------------------------------------------------------------------------------


class Out:
    """The bridge's protocol descriptor: one JSON line, ASCII, flushed, under one lock."""

    def __init__(self, stream):
        self.stream, self.lock = stream, threading.Lock()
        self.written = 0            # lines so far: whether something left this process since a given moment

    def write(self, line: dict) -> bool:
        """Whether the line went out: False when the pipe is closed."""
        data = json.dumps(line, ensure_ascii=True).encode("ascii") + b"\n"
        with self.lock:
            self.written += 1
            try:
                self.stream.write(data)
                self.stream.flush()
            except (OSError, ValueError):
                return False
        return True


def stored_entry(key: str, value) -> bool:
    """Whether one entry of the stored list of messages to try again is one this provider could have written. The time is bounded, which leaves out
    what is not finite and a whole number no subtraction from a clock can take."""
    return bool(RETRY_UID.fullmatch(key) and isinstance(value, dict) and type(value.get("n")) is int and value["n"] >= 0
                and type(value.get("first")) in (int, float) and -1e18 < value["first"] < 1e18)


class Listener:
    """One listen process: the mailbox reader, the sender and the stdin reader share this object."""

    def __init__(self, settings: dict, password: str, *, out, stdin, mail=None, poll_seconds=None, clock=time.monotonic, wall=time.time):
        self.settings, self.password, self.out, self.stdin = settings, password, out, stdin
        self.mail = mail or helpers()
        self.own = self.mail.normalize_address(settings["address"])
        self.authserv = authserv_of(settings)
        self.poll = float(poll_seconds if poll_seconds is not None else max(POLL_MIN, int(settings.get("poll_seconds") or POLL_DEFAULT)))
        self.clock, self.wall = clock, wall
        self.retry = {}                 # uid (as text) -> {"n", "first"}: messages the server would not give, tried again at each poll
        self.stop = threading.Event()
        self.code = None
        self.lock = threading.Lock()
        self.requests = queue.Queue()
        self.fetches = queue.Queue()        # the fetch requests wait here, apart from the sends: a file is read on a connection of its own and may take a while
        self.validity = None            # the UIDVALIDITY of the mailbox as the mailbox thread examined it: the first number of a file's ref
        self.base = folder()
        self.sent = SentLedger(self.base)
        self.cursor_path = os.path.join(self.base, CURSOR)
        self.seen = {}                  # sender -> deque of the times of its updates
        self.threads = []
        self.fetching = None            # the connection of a large fetch under way, so that a stop can end its wait
        self.reader = None              # (box, bounded): the connection for large messages, open for one pass at most
        self.reader_opens = 0           # in this pass: the opens that did not end in a permanent outcome
        self.opens_limit = READER_OPENS
        self.large = False              # whether the message handle_uid last looked at is over MAX_SIZE
        self.passed = set()             # uids the rate already let through: counted once over their retries

    def finish(self, code: int) -> None:
        with self.lock:
            if self.code is None:
                self.code = code
        self.stop.set()

    def error_line(self, kind: str, reason: str) -> dict:
        return {"event": "error", "kind": kind, "reason": redact(reason, self.password)}

    def error_event(self, kind: str, reason: str) -> None:
        """The end of one message, told (tell)."""
        self.tell(self.error_line(kind, reason))

    def tell(self, line: dict) -> None:
        """What became of one message. Once a stop is under way, or when the pipe is closed, nobody reads it: the caller must then leave the message
        as it was (Stopping), so that the next start serves it and nothing is saved as done that was not."""
        if self.stop.is_set() or not self.out.write(line):
            raise Stopping()

    def fatal(self, code: int, kind: str, reason: str) -> None:
        self.out.write(self.error_line(kind, reason))
        self.finish(code)

    # stdin: the bridge's requests
    def read_stdin(self) -> None:
        try:
            while not self.stop.is_set():
                line = self.stdin.readline(MAX_REQUEST_LINE + 1)
                if not line:
                    break
                if len(line) > MAX_REQUEST_LINE:
                    while line and not line.endswith(b"\n"):
                        line = self.stdin.readline(MAX_REQUEST_LINE)
                    log("dropped a request line over 1 MiB")
                    continue
                try:
                    request = json.loads(line.decode("utf-8"))
                    (self.fetches if isinstance(request, dict) and request.get("op") == "fetch" else self.requests).put(request)
                except ValueError:
                    log("dropped a request line that is not JSON")
        except (OSError, ValueError):
            pass
        self.finish(EXIT_OK)

    def answer(self, rid, ok: bool, **fields) -> None:
        self.out.write({"id": rid, "ok": ok, **fields})

    def work(self) -> None:
        while not self.stop.is_set():
            try:
                request = self.requests.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                self.handle_request(request)
            except Exception as e:
                log(f"a send failed unexpectedly ({e.__class__.__name__})")
                if isinstance(request, dict) and isinstance(request.get("id"), int):
                    self.answer(request["id"], False, kind="failed", reason="the send failed unexpectedly")

    def work_fetch(self) -> None:
        while not self.stop.is_set():
            try:
                request = self.fetches.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                self.handle_fetch(request)
            except Exception as e:
                log(f"a fetch failed unexpectedly ({e.__class__.__name__})")
                if isinstance(request, dict) and isinstance(request.get("id"), int) and not isinstance(request.get("id"), bool):
                    self.answer(request["id"], False, kind="failed", reason="the fetch failed unexpectedly")

    def handle_fetch(self, request) -> None:
        """The listen request `fetch` ({"id", "op": "fetch", "ref", "out", "max_bytes"}): the one file the ref names, written as `<out>/content`. The
        arguments are checked before any connection; the message is read again on a connection of its own, admitted again, and only then is the file read."""
        rid = request.get("id") if isinstance(request, dict) else None
        if not isinstance(rid, int) or isinstance(rid, bool):
            log("dropped a request with no integer id")
            return
        try:
            ref, out, max_bytes = request.get("ref"), request.get("out"), request.get("max_bytes")
            found = REF.fullmatch(ref) if isinstance(ref, str) else None
            if not found or int(found.group(3)) > FILES_MAX:
                raise ProviderError("ref is <uidvalidity>:<uid>:<part>, whole numbers", EXIT_USAGE, "usage")
            if not isinstance(out, str) or not out:
                raise ProviderError("out is the folder to write into", EXIT_USAGE, "usage")
            if not isinstance(max_bytes, int) or isinstance(max_bytes, bool) or max_bytes < 1:
                raise ProviderError("max_bytes is a positive whole number", EXIT_USAGE, "usage")
            written = self.fetch_file(int(found.group(1)), int(found.group(2)), int(found.group(3)), out, max_bytes)
        except ProviderError as e:
            self.answer(rid, False, kind=e.kind, reason=redact(e, self.password))
            if e.kind == "not-configured":
                self.fatal(EXIT_NOT_CONFIGURED, "not-configured", str(e))
        except (imaplib.IMAP4.error, OSError, ssl.SSLError, EOFError) as e:
            self.answer(rid, False, kind="failed", reason=f"the mailbox could not be read now ({e.__class__.__name__}); try again")
        else:
            self.answer(rid, True, bytes=written["bytes"], sha256=written["sha256"])

    def fetch_file(self, validity: int, uid: int, part: int, out: str, max_bytes: int) -> dict:
        """Read message `uid` again on a NEW connection (the mailbox thread's belongs to that thread), admit it again as if it had just arrived (a
        message that no longer passes gives no file; the rate is not counted), take file `part` of it by the same function that numbered the files in the
        update, and write it as `<out>/content`. Only LOGIN, EXAMINE, UID FETCH (RFC822.SIZE, BODYSTRUCTURE and BODY.PEEK forms) and LOGOUT are sent.
        For a message over MAX_SIZE, FETCH_TOTAL_SECONDS runs from here and is checked at each read after the size is known; login, EXAMINE and the
        size have the socket timeout alone."""
        deadline = time.monotonic() + FETCH_TOTAL_SECONDS
        box = Mailbox(connect_imap(self.settings, self.mail, self.password))
        bounded = None
        try:
            now, _ = box.examine()
            if now != validity:
                raise Gone()
            size = box.size(uid)
            if size is None:
                raise Gone()
            if size > MAX_SIZE:
                bounded = Bounded(box.imap)
                self.fetching = box
                return self.fetch_large(box, bounded, uid, part, out, max_bytes, deadline)
            raw = box.fetch(uid)
            if raw is None:
                raise Gone()
        finally:
            self.fetching = None
            if bounded is not None:
                bounded.arm(65536, time.monotonic() + 5.0)
            box.logout()
            box.drop()              # the LOGOUT may not have gone: the socket is closed whatever it said
        ref = f"{validity}:{uid}:{part}"
        update, _ = inspect_message(raw, self.own, self.authserv, self.sent.ids, self.mail, ref_base=f"{validity}:{uid}")
        if update is None or ref not in [item["ref"] for item in update.get("attachments", ())]:
            raise self.no_longer_passes()
        data = part_in_child(raw, part)
        if len(data) > max_bytes:
            raise ProviderError(f"the file is {len(data)} bytes; at most {max_bytes} are taken", EXIT_USAGE, "usage")
        return write_content(out, data)

    @staticmethod
    def no_longer_passes() -> ProviderError:
        return ProviderError("the message no longer passes the channel's checks, so its file is not taken")

    def fetch_large(self, box: Mailbox, bounded: Bounded, uid: int, part: int, out: str, max_bytes: int, deadline: float) -> dict:
        """fetch_file for a message over MAX_SIZE: the header and its checks again, the structure, and the one part streamed into the file. The text is
        not read. The file is made only after the checks."""
        bounded.arm(MAX_SIZE, deadline)
        try:
            header = box.header(uid)
            if header is None:
                raise Gone()
            msg, _, why = admit_headers(header, self.own, self.authserv, self.mail)
            if why is not None:
                raise self.no_longer_passes()
            root = box.structure_of(uid, bounded)
            if root is None:
                raise Gone()
            files = structure_files(root)
        except Odd:
            raise self.no_longer_passes() from None
        if part > len(files):
            raise self.no_longer_passes()
        node = files[part - 1][1]
        if node["octets"] > max_bytes * 3 // 2 + 65536:
            raise ProviderError(f"the file is too large; at most {max_bytes} are taken", EXIT_USAGE, "usage")
        try:
            return write_content(out, decoded(part_chunks(box, bounded, uid, node, deadline, self.stop), node["encoding"], max_bytes))
        except Odd:
            raise ProviderError("the mailbox server did not give the part it described") from None

    def handle_request(self, request) -> None:
        rid = request.get("id") if isinstance(request, dict) else None
        if not isinstance(rid, int) or isinstance(rid, bool):
            log("dropped a request with no integer id")
            return
        try:
            if request.get("op") != "send":
                raise ProviderError("the only request is send", EXIT_USAGE, "usage")
            chat = request.get("chat")
            if not isinstance(chat, str):
                raise ProviderError("chat is an e-mail address", EXIT_USAGE, "usage")
            message_id = send_card(self.settings, self.password, self.mail, chat, request.get("message"), self.sent)
        except ProviderError as e:
            self.answer(rid, False, kind=e.kind, reason=redact(e, self.password))
            if e.kind == "not-configured":
                self.fatal(EXIT_NOT_CONFIGURED, "not-configured", str(e))
        else:
            self.answer(rid, True, message_id=message_id)

    # the mailbox
    def cursor(self, validity: int, highest: int) -> int:
        """The last uid already handled. No cursor, or another UIDVALIDITY (the uids mean something else now): from now on, never the whole
        mailbox. The messages still to be tried again are read with it, only in the shape this provider writes; with another UIDVALIDITY they
        cannot be found any more, and each large one is told. The new place is kept with what a stop left untold (`untold`), so that what arrives
        while this provider is down is read by the next start."""
        saved = read_json(self.cursor_path, {})
        found = saved.get("retry")
        pending = {k: v for k, v in found.items() if stored_entry(k, v)} if isinstance(found, dict) else {}
        if saved.get("uidvalidity") == validity and isinstance(saved.get("last_uid"), int):
            self.retry, last, lost = pending, saved["last_uid"], 0
            if "untold" not in saved:
                return last
        else:
            self.retry, last, lost = {}, highest, sum(1 for entry in pending.values() if entry.get("large"))
        untold = saved.get("untold")
        lost += untold if type(untold) is int and 0 < untold <= RETRY_MAX else 0
        try:
            while lost:
                self.set_aside("unreadable")
                lost -= 1
        except Stopping:
            write_private_json(self.cursor_path, {"uidvalidity": validity, "last_uid": last, "retry": self.retry, "untold": min(lost, RETRY_MAX)})
            raise
        self.save(validity, last)
        return last

    def save(self, validity: int, last: int) -> None:
        found = {"uidvalidity": validity, "last_uid": last}
        if self.retry:
            found["retry"] = self.retry
        write_private_json(self.cursor_path, found)

    def keep(self, validity: int, last: int) -> None:
        """Save the cursor and the list; a disk that does not take it ends nothing."""
        try:
            self.save(validity, last)
        except OSError:
            log("the cursor could not be written")

    def retry_pending(self, box: Mailbox, validity: int, last: int) -> None:
        """Try again the messages the server would not give. One that has failed ATTEMPTS times over RETRY_SPAN seconds is given up (give_up). A
        NOOP after each refusal raises when the connection is gone: that failure is the server's, is never counted against a message, and the bridge
        starts this again. An entry that told something or counted a try is saved at once, so that nothing is told or counted twice; the rest is saved
        once, when the pass ends, however it ends (a stop, a lost connection). The small messages go first, by uid; then the large ones, the least
        tried first, and one connection for them is left for what is new."""
        def turn(uid: int):
            entry = self.retry[str(uid)]
            return (True, entry["n"], uid) if entry.get("large") else (False, 0, uid)

        self.opens_limit = READER_OPENS - 1
        try:
            for uid in sorted((int(k) for k in self.retry), key=turn):
                if self.stop.is_set():
                    return
                entry = self.retry[str(uid)]
                if entry.get("large") and entry["first"] > self.wall():
                    entry["first"] = self.wall()        # a clock set back: the span counts from now, or it would never end
                if not self.due(entry):
                    continue        # not a try
                written, tries = self.out.written, entry["n"]
                try:
                    self.handle_uid(box, uid)
                    del self.retry[str(uid)]
                except NotNow:
                    continue        # no connection was left for it in this pass: not a try
                except FetchRefused:
                    box.noop()
                    entry["n"] += 1
                    if self.large:
                        entry["large"] = True
                    self.tried(entry)
                    if entry["n"] >= ATTEMPTS and self.wall() - entry["first"] >= RETRY_SPAN:
                        self.give_up(entry, "refused by the server on every try",
                                     f"a message in the mailbox could not be read after {entry['n']} tries over "
                                     f"{int((self.wall() - entry['first']) // 60)} minutes and was skipped; look at it in the mailbox")
                        del self.retry[str(uid)]
                except Stopping:
                    raise       # the entry stays
                except (ProviderError, imaplib.IMAP4.error, OSError, EOFError):
                    raise       # the connection, not the message
                except Exception as e:      # one message never ends the mailbox thread
                    self.drop_unreadable(e)
                    del self.retry[str(uid)]
                if self.out.written != written or entry["n"] != tries:
                    self.keep(validity, last)
        finally:
            self.opens_limit = READER_OPENS
            self.keep(validity, last)

    def due(self, entry: dict) -> bool:
        """Whether an entry is tried in this pass: a large message that failed waits RETRY_LARGE. A stored time that is no number, or further
        ahead than that (a clock set back, a state file not written here), means now."""
        if not entry.get("large") or entry["n"] < 1:
            return True
        at, now = entry.get("next"), self.wall()
        if isinstance(at, bool) or not isinstance(at, (int, float)) or at > now + RETRY_LARGE:
            return True
        return not now < at         # so that NaN means now

    def tried(self, entry: dict) -> None:
        if entry.get("large"):
            entry["next"] = self.wall() + RETRY_LARGE

    def give_up(self, entry: dict, why: str, skipped: str) -> None:
        """The end of a message that was to be tried again. A large one is told as every large one that is dropped (`too-large`, set_aside); any other
        is an error event of kind `skipped` (not only a line on stderr): the bridge counts it and tells the listed senders, with a sentence of its own."""
        if entry.get("large"):
            self.set_aside("unreadable")
            return
        log(f"dropped a message: unreadable ({why})")
        self.error_event("skipped", skipped)

    def evict(self) -> None:
        """Keep the list to RETRY_MAX: those tried at least once go first, the oldest first; one never tried is the last to go."""
        while len(self.retry) > RETRY_MAX:
            key = min(self.retry, key=lambda k: (self.retry[k]["n"] < 1, self.retry[k]["first"], int(k)))
            self.give_up(self.retry[key], "the list of messages to try again was full; the oldest is given up",
                         "a message in the mailbox could not be read and was given up because the list of messages to try again was full; "
                         "look at it in the mailbox")
            del self.retry[key]

    def drop_unreadable(self, e: Exception) -> None:
        """A message that raised what nothing expects is dropped for good."""
        if self.large:
            self.set_aside("unreadable")
        else:
            log(f"dropped a message: unreadable ({e.__class__.__name__})")

    def permit(self, sender: str, domain: str) -> bool:
        """Whether the rate allows another attempt: the address's own count for everyone, and the From domain's count only for an address
        this provider has never sent to (a stranger at a shared webmail domain cannot fill the owner's share). Counted before the text of the
        message is made."""
        if self.throttled(sender):
            return False
        return self.sent.knows(sender) or not self.throttled("@" + domain, PER_DOMAIN)       # a person written to is not locked out by strangers

    def throttled(self, sender: str, limit: int = PER_SENDER) -> bool:
        now = self.clock()
        if len(self.seen) > SEEN_KEYS:      # senders are unlimited in number: forget those with nothing in the last hour
            self.seen = {k: v for k, v in self.seen.items() if v and now - v[-1] <= PER_WINDOW}
        times = self.seen.setdefault(sender, collections.deque())
        while times and now - times[0] > PER_WINDOW:
            times.popleft()
        if len(times) >= limit:
            return True
        times.append(now)
        return False

    # large messages: a connection of their own, so that nothing a server answers for one can break or loop the mailbox's
    def side_reader(self):
        """(box, bounded) for large messages, opened when first needed in a pass and reused in it: at most `opens_limit` opens that leave a message
        pending. Every failure to make it is FetchRefused, a refused login too: only the mailbox's own connection says whether the password is right."""
        if self.reader is not None:
            return self.reader
        if self.reader_opens >= self.opens_limit:
            raise NotNow("no connection is left for a large message in this pass")
        self.reader_opens += 1
        box = None
        try:
            box = Mailbox(connect_imap(self.settings, self.mail, self.password))
            bounded = Bounded(box.imap)             # from the login on: a server cannot drip the EXAMINE past the time limit
            bounded.arm(65536, time.monotonic() + LARGE_SECONDS)
            if box.examine()[0] != self.validity:
                raise FetchRefused("the mailbox changed")
            self.reader = box, bounded
        except Exception:
            if box is not None:
                box.drop()
            raise FetchRefused("the connection for a large message could not be made") from None
        return self.reader

    def give_back_reader(self) -> None:
        """Drop the connection after a permanent outcome: the message is not pending, so the open does not count."""
        if self.reader is not None:
            self.drop_reader()
            self.reader_opens -= 1

    def drop_reader(self) -> None:
        if self.reader is not None:
            self.reader[0].drop()
            self.reader = None

    def close_reader(self) -> None:
        """The end of a pass."""
        if self.reader is not None:
            box, bounded = self.reader
            bounded.arm(65536, time.monotonic() + 5.0)
            box.logout()
            self.drop_reader()

    def permit_once(self, uid: int):
        def allow(sender: str, domain: str) -> bool:
            if uid in self.passed:
                return True
            if not self.permit(sender, domain):
                return False
            self.passed.add(uid)
            return True
        return allow

    def set_aside(self, why: str) -> None:
        """A message over MAX_SIZE that is dropped for good: one log line by class, and the person hears of it once (AT2b); the reason names
        nothing of the message."""
        log(f"dropped a message: {why}")
        self.error_event("too-large", TOO_LARGE_REASON)

    def handle_large(self, box: Mailbox, uid: int) -> None:
        """A message over MAX_SIZE: the header alone and its checks; only for a sender who passes, the structure and then the text (none for a
        forward by subject). The files are listed and not read. Every permanent drop is told (set_aside). A header, structure or text the side connection has nothing for is no drop:
        that connection may not know the uid yet, so while the mailbox's own (`box`) gives its size it is tried again; with no size it is gone."""
        side, bounded = self.side_reader()
        bounded.arm(MAX_SIZE, time.monotonic() + LARGE_SECONDS)
        missing = False
        try:
            header = side.header(uid)
            if header is None:
                raise NotThere()
            update, why = self.read_large(side, bounded, uid, header)
        except FetchRefused:
            raise
        except NotThere:
            missing = True
        except (imaplib.IMAP4.abort, OSError, EOFError):
            self.drop_reader()
            raise FetchRefused("the connection for a large message was lost") from None
        except TooLarge as e:
            update, why = None, e.why
        except TooSlow:
            update, why = None, "slow"
        except OverBudget:
            self.give_back_reader()
            update, why = None, "size"
        except Odd:
            update, why = None, "unparsable"
        except Exception as e:      # BAD to the command, or anything a hostile message can raise
            if isinstance(e, imaplib.IMAP4.error):
                self.give_back_reader()
            update, why = None, "unreadable"
        if missing:
            if box.size(uid) is None:
                log("dropped a message: unreadable")
                return
            self.drop_reader()
            raise FetchRefused("the connection for a large message does not have it")
        if update is not None:
            self.tell({"event": "update", "update": update})
        else:
            self.set_aside(why)

    def read_large(self, box: Mailbox, bounded: Bounded, uid: int, header: bytes):
        """(update, None) or (None, the class) from the header the server gave. A forward by subject: the structure for its files, and no
        text; a structure that cannot be used costs the files, and the forward is told all the same (a lost connection is tried again, as for any message)."""
        msg, key, why = admit_headers(header, self.own, self.authserv, self.mail, self.permit_once(uid))
        if why is not None:
            return None, why
        subject = forwarded_subject(msg)
        try:
            root = box.structure_of(uid, bounded)
            if root is None:
                raise NotThere()
            found = with_refs(f"{self.validity}:{uid}", [f for f, _ in structure_files(root)])
        except (Odd, OverBudget, imaplib.IMAP4.error) as e:
            if not subject or isinstance(e, imaplib.IMAP4.abort):
                raise
            if not isinstance(e, Odd):
                self.give_back_reader()         # the connection is not used again
            log(f"the files of a forward were not listed ({e.__class__.__name__})")
            return forward_update(key), None
        if subject:
            return forward_update(key, found), None
        text, forward = self.large_text(box, bounded, uid, root)
        return build_update(msg, key, text, forward or attached(root), found, self.sent.ids)

    def large_text(self, box: Mailbox, bounded: Bounded, uid: int, root: dict):
        """(text, forwarded): the plain part, and the HTML part only when there is none or it is blank."""
        for subtype in ("plain", "html"):
            node = body_part(root, subtype)
            if node is None:
                continue
            want = bounded.left - 4096          # what is left, less the lines around the part
            if want < 1 or node["octets"] > want:
                raise TooLarge("size")
            section = node["section"]
            data = string_of(box.item(uid, f"BODY.PEEK[{section}]<0.{want}>", f"BODY[{section}]<0>"))
            if data is None:
                raise NotThere()
            if len(data) >= want:
                raise TooLarge("size")
            if len(data) < node["octets"]:          # cut: a shortened sentence can say the opposite of the whole one
                raise TooLarge("unreadable")
            text, forward, blank = part_text_in_child(text_message(node, data))
            if not blank:
                return text, forward
        return "", False

    def handle_uid(self, box: Mailbox, uid: int) -> None:
        self.large = False
        size = box.size(uid)
        if size is None:
            log("dropped a message: unreadable")
            return
        if size > MAX_SIZE:
            self.large = True
            self.handle_large(box, uid)
            return
        try:
            raw = box.fetch(uid)
        except OverBudget:          # larger than the server said: it is over, or the next start would meet it again; the connection is too
            self.large = True
            self.set_aside("size")
            box.drop()
            return
        if raw is None:
            log("dropped a message: unreadable")
            return
        update, why = inspect_message(raw, self.own, self.authserv, self.sent.ids, self.mail, allow=self.permit, ref_base=f"{self.validity}:{uid}")
        if update is None and len(raw) > MAX_SIZE:          # over the limit after all: told, as every large one that is dropped
            self.large = True
            self.set_aside(why)
        elif update is None:
            log(f"dropped a message: {why}")
        else:
            self.tell({"event": "update", "update": update})

    def run_mailbox(self) -> None:
        box = None
        try:
            box = Mailbox(connect_imap(self.settings, self.mail, self.password))
            close_smtp(connect_smtp(self.settings, self.mail, self.password))      # a refused SMTP login stops here, not at the first card
            validity, highest = box.examine()
            self.validity = validity
            last = self.cursor(validity, highest)
            self.out.write({"event": "ready"})
            while not self.stop.is_set():
                self.close_reader()         # a pass has its own connection for large messages
                self.reader_opens = 0
                self.passed &= {int(k) for k in self.retry}
                self.retry_pending(box, validity, last)
                batch = box.new_uids(last)
                if self.reader is not None:         # opened for the retries: it may not see what arrived since (RFC 3501)
                    self.close_reader()
                    self.reader_opens -= 1          # it broke nothing
                full = False        # a large message has no connection and no room on the list: it waits, with the cursor before it
                for uid in batch:
                    if self.stop.is_set():
                        break
                    try:
                        self.handle_uid(box, uid)
                    except FetchRefused as e:
                        box.noop()      # raises if the connection is lost: then the cursor stays and nothing is counted
                        later = isinstance(e, NotNow)
                        if later and len(self.retry) >= RETRY_MAX:
                            full = True
                            break
                        entry = {"n": 0 if later else 1, "first": self.wall()}
                        if self.large:
                            entry["large"] = True
                            if not later:
                                self.tried(entry)
                        self.retry[str(uid)] = entry
                        log("a message could not be read now; it is tried again")
                        self.evict()
                    except (ProviderError, imaplib.IMAP4.error, OSError, EOFError):
                        raise       # the connection, not the message: the cursor stays, and the bridge starts this again
                    except Stopping:
                        raise       # the cursor stays before it
                    except Exception as e:      # one message never ends the process
                        self.drop_unreadable(e)
                    last = uid
                    self.keep(validity, last)
                self.close_reader()
                if batch and not full:
                    continue        # more may wait beyond this window of uids
                if self.stop.wait(self.poll):
                    break
                box.noop()
        except Stopping:
            self.finish(EXIT_SERVICE)       # with no stop asked for, the pipe is closed: this process is of no use to anyone
        except ProviderError as e:
            self.fatal(e.code, e.kind, str(e))
        except (imaplib.IMAP4.error, OSError, ssl.SSLError, EOFError) as e:
            self.fatal(EXIT_SERVICE, "failed", f"the mailbox connection was lost ({e.__class__.__name__}); the bridge starts this again")
        finally:
            self.close_reader()
            if box is not None:
                box.logout()

    def interrupt_fetch(self) -> None:
        """End the wait of a large fetch on a server that says nothing: the piece loop sees a stop only between answers."""
        box = self.fetching
        if box is not None:
            try:
                socket.socket.shutdown(box.imap.sock, socket.SHUT_RDWR)        # the plain socket's: the TLS one's own drops its TLS state first
            except (OSError, AttributeError):
                pass

    def run(self) -> int:
        lock_fd = take_lock(self.base)
        try:
            self.threads = threads = [threading.Thread(target=self.run_mailbox, daemon=True),
                                      threading.Thread(target=self.work, daemon=True),
                                      threading.Thread(target=self.read_stdin, daemon=True),
                                      threading.Thread(target=self.work_fetch, daemon=True)]
            for thread in threads:
                thread.start()
            self.stop.wait()
            threads[0].join(3.0)
            self.interrupt_fetch()
            threads[3].join(1.0)        # a fetch under way removes its partial file
            return self.code or EXIT_OK
        finally:
            os.close(lock_fd)


def listen(settings: dict, password: str, *, out, stdin, install_signals: bool = False, **options) -> int:
    listener = Listener(settings, password, out=out, stdin=stdin, **options)
    if install_signals:
        signal.signal(signal.SIGTERM, lambda *_: listener.finish(EXIT_OK))
        signal.signal(signal.SIGINT, lambda *_: listener.finish(EXIT_OK))
    return listener.run()


def run_listen(settings: dict, password: str) -> int:
    """The process wiring: the protocol on a copy of fd 1, fd 1 pointed at stderr so that no print reaches the bridge."""
    protocol = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    hook = threading.excepthook
    threading.excepthook = lambda args: print(f"error: a thread failed ({args.exc_type.__name__})", file=sys.stderr, flush=True)
    try:
        return listen(settings, password, out=Out(protocol), stdin=sys.stdin.buffer, install_signals=True)
    finally:
        threading.excepthook = hook


# --- setup, whoami, check -----------------------------------------------------------------------------------------------------------


def cmd_setup(args) -> int:
    mail = helpers()
    try:
        address = mail.normalize_address(args.address)
        username = args.username or None
        if username is not None:
            mail.header_text(username, "the username")
        imap = mail.security_for("imap", args.imap_host, args.imap_port, args.imap_security)
        smtp = mail.security_for("smtp", args.smtp_host, args.smtp_port, args.smtp_security)
    except mail.EmailError as e:
        raise ProviderError(e.reason, EXIT_USAGE, "usage") from None
    if args.poll_seconds < POLL_MIN:
        raise ProviderError(f"--poll-seconds is at least {POLL_MIN}", EXIT_USAGE, "usage")
    authserv = args.authserv_id
    if authserv is not None:
        authserv = authserv.lower()
        if not AUTHSERV.fullmatch(authserv):
            raise ProviderError("--authserv-id is the host name the receiving server writes first in its Authentication-Results header", EXIT_USAGE,
                                "usage")
    settings = {"address": address, "username": username, "imap_host": args.imap_host, "imap_port": args.imap_port, "imap_security": imap,
                "smtp_host": args.smtp_host, "smtp_port": args.smtp_port, "smtp_security": smtp, "authserv_id": authserv,
                "poll_seconds": args.poll_seconds}
    write_private_json(os.path.join(folder(), SETTINGS), settings)
    out = {"saved": True, "address": address, "authserv_id": authserv}
    if authserv is None:
        out["authserv_ids_seen"], out["next"] = None, ("run setup again with --authserv-id <one of the ids seen>; the provider never picks it for you")
        try:
            box = Mailbox(connect_imap(settings, mail, load_password()))
            try:
                box.examine()
                ids, per_message = authserv_ids_seen(box)
            finally:
                box.logout()
            out["authserv_ids_seen"] = ids
            out["dmarc_results_seen"] = sorted({r for _, results in per_message for r in results})
            if not per_message:
                out["note"] = "the INBOX is empty: send a message from a listed address to this mailbox, then run setup again"
            elif not ids:
                out["note"] = "none of the newest messages carries an Authentication-Results header: this server cannot tell a forged sender"
            elif not out["dmarc_results_seen"]:
                out["note"] = "none of the newest messages carries a DMARC result: " + NO_DMARC
        except ProviderError as e:
            out["note"] = f"the newest message could not be read: {e}"
    print(json.dumps(out))
    return EXIT_OK


def cmd_whoami(args) -> int:
    settings = load_settings()
    print(json.dumps({"address": settings["address"], "authserv_id": settings.get("authserv_id"), "imap_host": settings["imap_host"],
                      "smtp_host": settings["smtp_host"]}))
    return EXIT_OK


def cmd_check(args) -> int:
    mail = helpers()
    settings = load_settings()
    authserv = authserv_of(settings)
    password = load_password()
    close_smtp(connect_smtp(settings, mail, password))
    box = Mailbox(connect_imap(settings, mail, password))
    try:
        box.examine()
        ids, per_message = authserv_ids_seen(box)
    finally:
        box.logout()
    looked, with_header = len(per_message), sum(1 for found, _ in per_message if found == authserv)
    passes = sum(1 for found, results in per_message if found == authserv and results == ["pass"])
    if looked and with_header < looked:
        raise ProviderError(f"this mailbox's server does not record sender authentication under the authserv-id {authserv} at the top of each "
                            f"of the newest messages ({with_header} of {looked} do"
                            + ("; ids seen: " + ", ".join(ids) if ids else "; no Authentication-Results header leads them")
                            + "): the e-mail channel cannot tell a forged sender", EXIT_NOT_CONFIGURED, "not-configured")
    if looked and not any(results for _, results in per_message):
        raise ProviderError(f"none of the newest {looked} messages carries a DMARC result under {authserv}: {NO_DMARC}", EXIT_NOT_CONFIGURED,
                            "not-configured")
    out = {"ok": True, "address": settings["address"], "authserv_id": authserv, "messages_checked": looked, "with_authentication": with_header,
           "with_dmarc_pass": passes}
    if looked and passes < looked:
        out["note"] = f"{looked - passes} of the newest {looked} messages carry no single dmarc=pass; the channel refuses such a message: {NO_DMARC}"
    print(json.dumps(out))
    return EXIT_OK


# --- the command line ---------------------------------------------------------------------------------------------------------------


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--check", action="store_true", help="log in to both servers and look at the authentication of the newest messages")
    p.add_argument("--platform")
    sub = p.add_subparsers(dest="verb")
    for name in ("capabilities", "listen", "receive", "send", "ack", "whoami"):
        s = sub.add_parser(name)
        s.add_argument("--platform", default=argparse.SUPPRESS)
    s = sub.add_parser("setup", help="write settings.json (no secret)")
    s.add_argument("--platform", default=argparse.SUPPRESS)
    s.add_argument("--address", required=True)
    s.add_argument("--imap-host", required=True)
    s.add_argument("--smtp-host", required=True)
    s.add_argument("--imap-port", type=int, default=993)
    s.add_argument("--smtp-port", type=int, default=587)
    s.add_argument("--imap-security", default=None)
    s.add_argument("--smtp-security", default=None)
    s.add_argument("--username", default=None)
    s.add_argument("--authserv-id", default=None)
    s.add_argument("--poll-seconds", type=int, default=POLL_DEFAULT)
    return p


def run(argv) -> int:
    args, _ = parser().parse_known_args(argv)       # receive, send and ack take arguments this provider refuses anyway
    if args.platform != "email":
        raise ProviderError("this implementation serves --platform email", EXIT_USAGE, "usage")
    if not args.check and not args.verb:
        raise ProviderError("give a verb: capabilities, listen, setup or whoami (see --help)", EXIT_USAGE, "usage")
    if args.verb == "capabilities":
        print(json.dumps(CAPABILITIES))
        return EXIT_OK
    if args.verb in ("receive", "send", "ack"):
        raise ProviderError("email works only in listen mode", EXIT_USAGE, "usage")
    if args.verb == "setup":
        return cmd_setup(args)
    if args.verb == "whoami":
        return cmd_whoami(args)
    if args.check:
        return cmd_check(args)
    settings = load_settings()
    authserv_of(settings)
    return run_listen(settings, load_password())


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv in (["message-text"], ["message-files"], ["part-text"]) or (len(argv) == 2 and argv[0] == "message-part" and re.fullmatch(r"[0-9]{1,2}", argv[1])
                                    and 1 <= int(argv[1]) <= FILES_MAX):
        # the child that reads a message (text_and_forward_in_child, part_in_child): the message on stdin, the answer on stdout
        try:
            import resource
            resource.setrlimit(resource.RLIMIT_CPU, (int(TEXT_SECONDS) + 2, int(TEXT_SECONDS) + 2))      # the parent's timeout is the first bound
        except (ImportError, ValueError, OSError):
            pass
        try:
            msg = message_from_bytes(sys.stdin.buffer.read(MAX_SIZE + 1), policy=policy.default)
            if argv[0] == "message-part":
                # the same function numbers the files here and in the update
                chosen = message_file_parts(msg, int(argv[1]))         # up to that file: one of the message itself never waits for an attached message
                if len(chosen) < int(argv[1]):
                    return CHILD_NO_PART
                sys.stdout.buffer.write(chosen[-1][1].get_payload(decode=True) or b"")
                return EXIT_OK
            first = {}
            if argv[0] != "message-files":
                found, forward = message_text_and_forward(msg)
                first = {"text": found, "forwarded": forward}
            if argv[0] == "part-text":
                blank = msg.get_content_type() == "text/plain" and not plain_block(msg).strip()
                sys.stdout.buffer.write(json.dumps({**first, "blank": blank}).encode("ascii"))
                return EXIT_OK
            for files in file_lists(msg):
                sys.stdout.buffer.write(json.dumps({**first, "files": [found for found, _ in files]}).encode("ascii") + b"\n")
                sys.stdout.buffer.flush()
                first = {}
        except TooSlow:
            return CHILD_SLOW
        except Exception:
            return CHILD_UNREADABLE
        return EXIT_OK
    try:
        return run(argv)
    except ProviderError as e:
        print(f"error: {redact(e)}", file=sys.stderr)
        return e.code
    except SystemExit:
        raise
    except BaseException as e:      # nothing else may print a traceback: a message could be in it
        print(f"error: unexpected failure ({e.__class__.__name__})", file=sys.stderr)
        return EXIT_SERVICE


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)      # daemon threads may still be in a network call; the process ends now, within the 5 seconds
