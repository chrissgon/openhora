#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""A file loaded by its path as a module, once, by one thread while the others wait for it (issue #1393).

The runtime loads some files by path (providers/resolve.py, scripts/redact.py). A module has to be in `sys.modules` while its code runs
(its dataclasses look it up there), and the service answers requests in threads: a thread that takes the module from `sys.modules` by
itself can find it half made. `load` gives a module only when its code has ended, or raises what the load raised and leaves nothing
behind, so the next call tries again.

One lock serves every name, and it is re-entrant, so a file that loads another one through this module while it loads does not hang (no
file does today). With a lock for each name, two files that load each other from two threads would each hold its own and wait for the
other's for ever. Two such files are the one exception to the promise above: the one that ends first is given while the other still runs.
Only a first load takes long under the lock. A thread that holds it must never wait for a thread that wants it, so no module calls
`load` while it is being imported, and no file loaded here starts a thread or a process while it loads
(runtime/tests/test_load_once.py keeps both).

Standard library only. Runs on Python 3.9. It is a module, not a command.
"""
from __future__ import annotations

import importlib.util
import sys
import threading

_LOCK = threading.RLock()
_READY = {}   # {name: the module this file loaded under it, set when its code has ended}


def load(name: str, path: str, *, same_file: bool = False):
    """The module of the file `path`, registered in sys.modules as `name`. With `same_file`, a module registered from another file is
    replaced; without it, whatever is registered under the name is the answer. Raises what the load raises (an OSError when there is no
    file)."""
    def fits(module) -> bool:
        return module is not None and (not same_file or getattr(module, "__file__", None) == path)

    module = sys.modules.get(name)
    if fits(module) and module is _READY.get(name):
        return module
    with _LOCK:
        # Under the lock nobody else is loading: what is registered here is ready, was put there by other code (a test's stand-in), or is
        # being loaded by this very thread, two files that load each other, and is given as Python's own import gives it.
        module = sys.modules.get(name)
        if fits(module):
            return module
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            forget(name, module)
            raise
        _READY[name] = module
        return module


def forget(name: str, module) -> None:
    """Take `module` away from sys.modules, so that the next `load` of the name starts anew. Nothing happens when the name holds another
    module by now (another thread has loaded a good one) or when `module` is None."""
    with _LOCK:
        if module is not None and sys.modules.get(name) is module:
            del sys.modules[name]
            _READY.pop(name, None)
