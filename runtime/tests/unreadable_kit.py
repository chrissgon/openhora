"""A file that this process cannot open, for the tests (root opens every file, so a mode of 0 would prove nothing)."""
from __future__ import annotations

import builtins
import errno
import os


def unreadable(monkeypatch, path) -> None:
    """Every opening of `path` for reading with open() fails, as for a file without the read permission."""
    real, target = builtins.open, os.path.realpath(path)

    def refused(file, mode="r", *args, **kwargs):
        if isinstance(file, (str, os.PathLike)) and set(mode) <= set("rbt") and os.path.realpath(os.fspath(file)) == target:
            raise PermissionError(errno.EACCES, "Permission denied", os.fspath(file))
        return real(file, mode, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", refused)


def bytes_of(path) -> bytes:
    """What the file holds, read past unreadable()."""
    handle = os.open(path, os.O_RDONLY)
    try:
        return os.read(handle, 1 << 20)
    finally:
        os.close(handle)
