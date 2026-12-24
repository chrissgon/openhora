"""A fake IMAP inbox on loopback for the tests of providers/messenger/email-imap.py (the SMTP side is FakeSmtp of
providers/mailer/tests/fake_mail.py, loaded by path). Not a test file. No real mail service, no credential, `.example` addresses.

FakeInbox understands CAPABILITY, LOGIN, EXAMINE INBOX (with UIDVALIDITY and UIDNEXT), UID SEARCH UID a:b (the `n:*` rule included: a
range that ends in `*` always matches the highest message, even below n), UID FETCH n (RFC822.SIZE), UID FETCH n (BODY.PEEK[]) and
(BODY.PEEK[HEADER]), UID FETCH n (BODYSTRUCTURE), UID FETCH n (BODY.PEEK[HEADER]<o.n>) and (BODY.PEEK[<section>]<o.n>), NOOP and LOGOUT. The
structure and the sections are made from the stored message by the standard library's parser, so they are an oracle independent of the provider's
own reader (`structures[uid]` replaces the structure with raw bytes); `served[uid]` counts the bytes of a message sent (header, structure, part or
whole). Switches for a misbehaving server: `quote_short`, `ignore_partial`, `octets_off`, `cut_literal`, `bad_structure`, `garbage`, `answers` (the whole reply
to one FETCH item), `refuse_login_after`, `drip_examine_after`,
`fixed_view` (a connection fetches what was there at its EXAMINE, SEARCH or NOOP, as RFC 3501 allows), `examine_extra` (untagged bytes sent
with the answer to EXAMINE), `before` (called before the answer to a FETCH item), `mute_logout`; `closed` counts the connections that ended.
Any other command is answered BAD, and every command is kept in `commands`, so a test can assert that
the provider never sent a command that changes a mailbox (SELECT, STORE, COPY, EXPUNGE, CLOSE, APPEND...), and never fetched a body without PEEK.
"""
from __future__ import annotations

import email
import email.message
import email.policy
import re
import socketserver
import threading
import time

PARTIAL = re.compile(r"BODY\.PEEK\[(HEADER|[1-9][0-9]*(?:\.[1-9][0-9]*)*)\]<([0-9]+)\.([1-9][0-9]*)>")


def _bytes(text):
    return str(text).encode("utf-8", "surrogateescape")


def _quoted(data):
    if data is None:
        return b"NIL"
    if any(c in data for c in (b"\r", b"\n", b"\x00")):
        return b"{%d}\r\n%s" % (len(data), data)
    return b'"' + data.replace(b"\\", b"\\\\").replace(b'"', b'\\"') + b'"'


def _params(part, header):
    """(the first word of a header, its parameters as written): nothing of RFC 2231 or 2047 is decoded, as a server leaves them."""
    value = part.get(header)
    if value is None:
        return None, []
    items = email.message._parseparam(";" + str(value))
    if items and not items[0].strip():          # whether the helper adds the leading `;` itself differs between versions
        items = items[1:]
    found = []
    for item in items[1:]:
        key, sep, val = item.partition("=")
        if not sep:
            continue
        val = val.strip()
        if len(val) > 1 and val[0] == val[-1] == '"':
            val = val[1:-1].replace("\\\\", "\\").replace('\\"', '"')
        found.append((key.strip(), val))
    return items[0].strip(), found


def _pairs(found):
    return b"(" + b" ".join(_quoted(_bytes(k)) + b" " + _quoted(_bytes(v)) for k, v in found) + b")" if found else b"NIL"


def _disposition(part):
    word, found = _params(part, "content-disposition")
    return b"NIL" if word is None else b"(" + _quoted(_bytes(word)) + b" " + _pairs(found) + b")"


def parts_of(raw):
    """(the BODYSTRUCTURE value, {section: the encoded bytes of that part}) of a message, by the standard library's parser."""
    sections = {}

    # RFC 3501 6.4.5: the parts of a message attached at section S are S.1, S.2 ..., and a body of one part is S.1. `level` counts the attached
    # messages around a part; only the outer message and the ones attached to it are served.
    def walk(part, section, level, within=""):
        kind, sub = part.get_content_type().split("/", 1)
        if kind == "multipart" and part.is_multipart():
            children = b"".join(walk(child, f"{section}.{n}" if section else str(n), level) for n, child in enumerate(part.get_payload(), 1))
            return b"(" + b" ".join([children, _quoted(_bytes(sub)), _pairs(_params(part, "content-type")[1]), _disposition(part), b"NIL", b"NIL"]) + b")"
        section = f"{within}.1" if within else section or "1"
        cid, encoding = part.get("content-id"), part.get("content-transfer-encoding")
        if part.is_multipart():             # message/rfc822: the attached message as bytes
            data = part.get_payload()[0].as_bytes(policy=email.policy.compat32.clone(linesep="\r\n"))
        else:
            payload = part._payload          # as stored: get_payload() would decode 8-bit bytes by the charset
            data = b"" if payload is None else _bytes(payload)
        if level < 2:
            sections[section] = data
        fields = [_quoted(_bytes(kind)), _quoted(_bytes(sub)), _pairs(_params(part, "content-type")[1]),
                  _quoted(None if cid is None else _bytes(cid)), b"NIL", _quoted(None if encoding is None else _bytes(encoding)), b"%d" % len(data)]
        if kind == "text":
            fields.append(b"%d" % data.count(b"\n"))
        elif part.is_multipart() and sub in ("rfc822", "global"):
            inner = part.get_payload()[0]
            body = walk(inner, section, level + 1, "" if inner.get_content_maintype() == "multipart" and inner.is_multipart() else section)
            fields += [b"(NIL NIL NIL NIL NIL NIL NIL NIL NIL NIL)", body, b"%d" % data.count(b"\n")]
        fields += [b"NIL", _disposition(part), b"NIL", b"NIL"]
        return b"(" + b" ".join(fields) + b")"

    value = walk(email.message_from_bytes(raw, policy=email.policy.compat32), "", 0)
    return value, sections


class _Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class FakeInbox:
    def __init__(self, password="app-password-x", uidvalidity=1000):  # security-scan: allow secret-assignment -- a made-up password for a fake server on loopback; no real account has it
        self.password, self.uidvalidity = password, uidvalidity
        self.messages = {}           # uid -> raw bytes
        self.sizes = {}              # uid -> a size to report instead of the real one
        self.refuse_login = False
        self.login_answer = None     # the whole tagged answer to LOGIN, instead of a refusal ("NO [UNAVAILABLE] busy")
        self.fail_fetch = False      # answer every body FETCH with NO (a transient failure between SIZE and FETCH)
        self.kill = False            # close every connection at its next command (a lost connection)
        self.structures = {}         # uid -> the raw bytes of the BODYSTRUCTURE value, instead of the one made from the message
        self.served = {}             # uid -> bytes of that message sent
        self.quote_short = 0         # a part answer of at most this many bytes, with no CR or LF, goes as a quoted string
        self.ignore_partial = False  # answer a partial FETCH with the whole item, with no origin
        self.octets_off = 0          # added to every size of a part that a structure made here states
        self.cut_literal = set()     # uids: close the connection in the middle of the literal of a part (not of the header)
        self.bad_structure = set()   # uids: BAD to BODYSTRUCTURE
        self.garbage = set()         # uids: a line that is not IMAP in place of the structure
        self.answers = {}            # (uid, the start of an item, upper case) -> the whole reply in raw bytes, `TAG` standing for the command's tag
        self.refuse_login_after = None       # refuse LOGIN on every connection after this many
        self.drip_examine_after = None       # on every connection after this many, answer EXAMINE a byte at a time and never finish
        self.fixed_view = False
        self.examine_extra = b""
        self.before = None           # before(uid, item), before the answer to a FETCH item: a test waits or changes the mailbox in it
        self.mute_logout = False
        self.closed = 0
        self.cache = {}              # raw message -> (structure, sections): made once, so that a server's work is not measured as the provider's
        self.commands, self.connections = [], 0
        self.lock = threading.Lock()
        self.server = _Server(("127.0.0.1", 0), self.handler())
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        self.thread.start()

    def add(self, raw, uid=None):
        with self.lock:
            uid = uid or (max(self.messages, default=0) + 1)
        data = raw if isinstance(raw, bytes) else raw.encode("utf-8")
        self.parts(data)            # before the message is visible
        with self.lock:
            self.messages[uid] = data
        return uid

    def parts(self, data):
        found = self.cache.get(data)
        if found is None:
            try:
                found = parts_of(data)
            except (RecursionError, ValueError, TypeError, LookupError, IndexError, AttributeError):
                found = (b"NIL", {})
            self.cache[data] = found
        return found

    def count(self, uid, n):
        with self.lock:
            self.served[uid] = self.served.get(uid, 0) + n

    def stop(self):
        self.server.shutdown()
        self.server.server_close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stop()

    def verbs(self):
        return [c.split(" ", 1)[0].upper() for c in self.commands]

    def handler(self):
        outer = self

        class Handler(socketserver.StreamRequestHandler):
            def line(self, text):
                self.wfile.write(text.encode("latin-1") + b"\r\n")
                self.wfile.flush()

            def literal(self, prefix, data, suffix=")"):
                self.wfile.write(prefix.encode("latin-1") + b" {" + str(len(data)).encode() + b"}\r\n" + data + suffix.encode() + b"\r\n")
                self.wfile.flush()

            def fetch_one(self, tag, uid, index, data, item):
                """The answer to one FETCH item of message `uid`; False when a switch closes the connection."""
                if outer.fail_fetch and item != "RFC822.SIZE":
                    self.line(f"{tag} NO [UNAVAILABLE] try again later")
                    return True
                end = data.find(b"\r\n\r\n")
                end = data.find(b"\n\n") if end < 0 else end
                head = data[:end if end >= 0 else len(data)] + b"\r\n\r\n"          # not split(): the server must not copy a whole message
                partial = PARTIAL.fullmatch(item)
                if item == "RFC822.SIZE":
                    self.line(f"* {index} FETCH (UID {uid} RFC822.SIZE {outer.sizes.get(uid, len(data))})")
                elif item == "BODY.PEEK[]":
                    outer.count(uid, len(data))
                    self.literal(f"* {index} FETCH (UID {uid} BODY[]", data)
                elif item == "BODY.PEEK[HEADER]":
                    outer.count(uid, len(head))
                    self.literal(f"* {index} FETCH (UID {uid} BODY[HEADER]", head)
                elif item == "BODYSTRUCTURE":
                    if uid in outer.bad_structure:
                        self.line(f"{tag} BAD that message has no structure")
                        return True
                    if uid in outer.garbage:
                        self.line("this is not IMAP at all")
                        return True
                    value = outer.structures.get(uid)
                    if value is None:
                        value = outer.parts(data)[0]
                        if outer.octets_off:
                            value = re.sub(rb'("(?:7bit|8bit|binary|base64|quoted-printable)" )(\d+)',
                                           lambda m: m.group(1) + str(max(0, int(m.group(2)) + outer.octets_off)).encode(), value, flags=re.I)
                    outer.count(uid, len(value))
                    self.wfile.write(f"* {index} FETCH (UID {uid} BODYSTRUCTURE ".encode() + value + b")\r\n")
                elif partial:
                    section, origin, length = partial.group(1), int(partial.group(2)), int(partial.group(3))
                    source = head if section == "HEADER" else outer.parts(data)[1].get(section, b"")
                    chunk = source if outer.ignore_partial else source[origin:origin + length]
                    name = f"BODY[{section}]" + ("" if outer.ignore_partial else f"<{origin}>")
                    outer.count(uid, len(chunk))
                    if uid in outer.cut_literal and section != "HEADER":
                        self.wfile.write(f"* {index} FETCH (UID {uid} {name} {{{len(chunk) + 10}}}\r\n".encode() + chunk[:len(chunk) // 2])
                        return False
                    if len(chunk) <= outer.quote_short and not any(c in chunk for c in (b"\r", b"\n", b"\x00")):
                        self.wfile.write(f"* {index} FETCH (UID {uid} {name} ".encode() + _quoted(chunk) + b")\r\n")
                    else:
                        self.literal(f"* {index} FETCH (UID {uid} {name}", chunk)
                else:
                    self.line(f"{tag} BAD that fetch item is not allowed here")
                    return True
                self.line(f"{tag} OK fetch done")
                return True

            def handle(self):
                try:
                    self.serve()
                except OSError:
                    pass            # the provider dropped the connection (over its budget, for one)
                finally:
                    with outer.lock:
                        outer.closed += 1

            def serve(self):
                with outer.lock:
                    outer.connections += 1
                    number = outer.connections
                self.line("* OK fake IMAP ready")
                view = {}
                while True:
                    raw = self.rfile.readline()
                    if not raw or outer.kill:
                        return
                    text = raw.decode("latin-1").rstrip("\r\n")
                    tag, _, rest = text.partition(" ")
                    verb, _, args = rest.partition(" ")
                    verb = verb.upper()
                    with outer.lock:
                        outer.commands.append(f"{verb} <redacted>" if verb == "LOGIN" else rest)
                        messages = dict(outer.messages)
                    if outer.fixed_view:
                        if verb == "UID" and args.upper().startswith("FETCH"):
                            messages = view
                        else:
                            view = messages
                    uids = sorted(messages)
                    if verb == "CAPABILITY":
                        self.line("* CAPABILITY IMAP4rev1")
                        self.line(f"{tag} OK done")
                    elif verb == "LOGIN":
                        found = re.findall(r'"((?:[^"\\]|\\.)*)"|(\S+)', args)
                        values = [a or b for a, b in found]
                        if outer.login_answer:
                            self.line(f"{tag} {outer.login_answer}")
                        elif outer.refuse_login_after is not None and number > outer.refuse_login_after:
                            self.line(f"{tag} NO [AUTHENTICATIONFAILED] too many logins")
                        elif outer.refuse_login or len(values) != 2 or values[1].replace("\\\\", "\\").replace('\\"', '"') != outer.password:
                            self.line(f"{tag} NO [AUTHENTICATIONFAILED] login refused")
                        else:
                            self.line(f"{tag} OK logged in")
                    elif verb == "EXAMINE" and outer.drip_examine_after is not None and number > outer.drip_examine_after:
                        for byte in b"* OK " + b"x" * 1000:
                            self.wfile.write(bytes([byte]))
                            time.sleep(0.1)
                        return
                    elif verb == "EXAMINE":
                        self.line(f"* {len(uids)} EXISTS")
                        self.line(f"* OK [UIDVALIDITY {outer.uidvalidity}] uids are valid")
                        self.line(f"* OK [UIDNEXT {(uids[-1] if uids else 0) + 1}] next uid")
                        self.wfile.write(outer.examine_extra)
                        self.line(f"{tag} OK [READ-ONLY] examined")
                    elif verb == "UID" and args.upper().startswith("SEARCH"):
                        found = re.search(r"UID (\d+):(\d+|\*)", args, re.I)
                        if re.search(r"UID \*$", args, re.I):
                            self.line("* SEARCH" + (f" {uids[-1]}" if uids else ""))
                        elif not found:
                            self.line("* SEARCH " + " ".join(str(u) for u in uids) if uids else "* SEARCH")
                        else:
                            low = int(found.group(1))
                            high = uids[-1] if found.group(2) == "*" and uids else (int(found.group(2)) if found.group(2) != "*" else 0)
                            hit = [u for u in uids if low <= u <= high]
                            if found.group(2) == "*" and uids and not hit:
                                hit = [uids[-1]]
                            self.line("* SEARCH" + "".join(f" {u}" for u in hit))
                        self.line(f"{tag} OK search done")
                    elif verb == "UID" and args.upper().startswith("FETCH"):
                        found = re.match(r"FETCH (\d+) \((.*)\)$", args, re.I)
                        uid = int(found.group(1)) if found else 0
                        item = found.group(2).upper() if found else ""
                        data = messages.get(uid)
                        if data is None:
                            self.line(f"{tag} OK fetch done")
                            continue
                        if outer.before:
                            outer.before(uid, item)
                        hooked = next((reply for (who, start), reply in outer.answers.items() if who == uid and item.startswith(start)), None)
                        if hooked is not None:
                            self.wfile.write(hooked.replace(b"TAG", tag.encode()))
                            continue
                        if not self.fetch_one(tag, uid, uids.index(uid) + 1, data, item):
                            return
                    elif verb == "NOOP":
                        self.line(f"{tag} OK nothing new")
                    elif verb == "LOGOUT":
                        if outer.mute_logout:
                            continue
                        self.line("* BYE")
                        self.line(f"{tag} OK bye")
                        return
                    else:
                        self.line(f"{tag} BAD command not allowed here")

        return Handler
