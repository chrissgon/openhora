#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The person's own list of contacts, and who a name of a line can mean (issue 913, part 2; limits L60 and L63).

The person writes the list by hand in `<data_dir>/contacts.json`, outside every repository: {"contacts": {"Ana Paula": "ana.paula@clinic.example"}}. A name never chooses
an address: runtime/ops_natural_mail.py lists the names that can be meant, each with its full address, and the person's number chooses.

  load(data_dir)                  (pairs, None): [(name, address)] in the file's order, the address in its normal form; no file is ([], None). Else ([], word): ONE fault
                                  turns the whole list off, and the word is one of FAULTS. The file is read at each call, never cached.
  candidates(pairs, to, rest)     the pairs a recipient can mean. `rest` is the person's line without its subject and body. With `to` (the name the reading gave): it must
                                  stand in `rest` as a whole word, else nobody; then every contact with a word equal to it (folded), or one letter away when both have 4
                                  letters or more (a `to` of several words: the contact whose whole name it is); when somebody fits, also every contact whose whole name stands in `rest`. With no `to`: every contact whose whole name
                                  stands in `rest`. Two names with one address are one row; more than ROWS_MAX rows are nobody (a list is never cut in silence).
  python3 runtime/contacts.py --project <dir>
                                  prints the file's path, then the list or the fault word, and warns when others can read the file. Terminal only.

Privacy: nothing of a contact goes to a log, stderr, an exception text or the store, and none is sent to a model. A fault is its word alone.

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import argparse
import json
import os
import stat
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import mail_address  # noqa: E402
import mail_compose  # noqa: E402
import natural_writes_mail  # noqa: E402
import project_config  # noqa: E402

FILE = "contacts.json"
BYTES_MAX = 64 * 1024
CONTACTS_MAX = 200
NAME_MAX = 40             # characters of a name
ROWS_MAX = 5              # names a question lists
NEAR_MIN = 4              # letters both words must have to be one letter apart
FAULTS = ("link", "not-a-file", "owner", "writable", "unreadable", "too-big", "json", "repeated-key", "shape", "too-many", "name", "same-name", "address")


class _Fault(Exception):
    pass


def path(data_dir) -> str:
    return os.path.join(str(data_dir), FILE)


def _read(file: str):
    """The bytes of the list, or None when there is no file. The file is opened once, never through a link, and checked on the open descriptor."""
    try:
        fd = os.open(file, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    except OSError:
        raise _Fault("link" if os.path.islink(file) else "unreadable") from None
    try:
        found = os.fstat(fd)
        if not stat.S_ISREG(found.st_mode):
            raise _Fault("not-a-file")
        if found.st_uid != os.getuid():
            raise _Fault("owner")
        if found.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
            raise _Fault("writable")
        with os.fdopen(fd, "rb", closefd=False) as handle:
            data = handle.read(BYTES_MAX + 1)
    except OSError:
        raise _Fault("unreadable") from None
    finally:
        os.close(fd)
    if len(data) > BYTES_MAX:
        raise _Fault("too-big")
    return data


def _once(pairs) -> dict:
    out = {}
    for key, value in pairs:
        if key in out:
            raise _Fault("repeated-key")
        out[key] = value
    return out


def _name_ok(name: str) -> bool:
    """A name that can be shown on one line and told from a number and from an address."""
    if not name.strip() or len(name) > NAME_MAX or name.strip().isdigit() or "@" in name:
        return False
    return not any(unicodedata.category(char) in ("Cc", "Cf", "Cs", "Zl", "Zp") for char in name)


def _pairs(data: bytes) -> list:
    try:
        found = json.loads(data.decode("utf-8"), object_pairs_hook=_once)
    except (ValueError, RecursionError):
        raise _Fault("json") from None
    if not isinstance(found, dict) or set(found) != {"contacts"} or not isinstance(found["contacts"], dict) or not all(isinstance(v, str) for v in found["contacts"].values()):
        raise _Fault("shape")
    if len(found["contacts"]) > CONTACTS_MAX:
        raise _Fault("too-many")
    out, seen = [], set()
    for name, address in found["contacts"].items():
        if not _name_ok(name):
            raise _Fault("name")
        key = natural_writes_mail.fold(name)
        if key in seen:
            raise _Fault("same-name")
        seen.add(key)
        try:
            out.append((name, mail_address.normalize_address(address)))
        except mail_address.AddressError:
            raise _Fault("address") from None
    return out


def load(data_dir) -> tuple:
    """See the module's text. A configuration with no data_dir has no list."""
    if not data_dir:
        return [], None
    try:
        data = _read(path(data_dir))
        return ([] if data is None else _pairs(data)), None
    except _Fault as e:
        return [], str(e)


def _near(a: str, b: str) -> bool:
    return a == b or (len(a) >= NEAR_MIN and len(b) >= NEAR_MIN and mail_compose.distance(a, b) <= 1)


def candidates(pairs: list, to, rest: str) -> list:
    """See the module's text."""
    line = f" {natural_writes_mail.fold(rest)} "

    def stands(text: str) -> bool:
        folded = natural_writes_mail.fold(text)
        return bool(folded) and f" {folded} " in line

    whole = [pair for pair in pairs if stands(pair[0])]
    if to:
        if not stands(to):
            return []
        wanted = natural_writes_mail.fold(to)
        if " " in wanted:          # several words (the closed forms give a name whole): the contact whose whole name it is
            fits = [pair for pair in pairs if natural_writes_mail.fold(pair[0]) == wanted]
        else:
            fits = [pair for pair in pairs if any(_near(wanted, word) for word in natural_writes_mail.fold(pair[0]).split())]
        found = [pair for pair in pairs if pair in fits or pair in whole] if fits else []
    else:
        found = whole
    rows = {}
    for name, address in found:
        rows.setdefault(mail_address.address_key(address), (name, address))
    return list(rows.values()) if len(rows) <= ROWS_MAX else []


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Show the person's own list of contacts of a project.")
    parser.add_argument("--project", required=True)
    args = parser.parse_args(argv)
    try:
        file = path(project_config.load(args.project)["data_dir"])
    except project_config.ConfigError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(file)
    pairs, fault = load(os.path.dirname(file))
    if os.path.isfile(file) and os.stat(file).st_mode & (stat.S_IRGRP | stat.S_IROTH):
        print(f"warning: others on this computer can read the list: chmod 600 {file}", file=sys.stderr)
    if fault:
        print(f"fault: {fault}")
        return 1
    if not pairs:
        print("no contacts")
    for name, address in pairs:
        print(f"{name} <{address}>")
    return 0


if __name__ == "__main__":
    sys.exit(main())
