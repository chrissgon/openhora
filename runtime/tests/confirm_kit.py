"""The two presses of an operation that is bound to what was shown (package API-B7): `sure` asks for the preview and confirms it with the sha256 the preview gave. Not a test file.

A test that used to confirm in one call uses this: the preview it makes first sends, spends and writes nothing (runtime/tests/test_confirm_bound.py proves it for every such operation).
There is no way to skip the hash in the product.
"""
from __future__ import annotations


def sure(call, *args, **kw):
    """`call(*args)` as a preview, then `call(*args)` with the sha256 it answered (and `confirm=True` when `kw` holds it). A refusal of either press is raised as it is. A preview with no
    sha256 announces nothing that would be sent (the starter set with nothing to fetch): the call is then made as written."""
    shown = call(*args, **{k: v for k, v in kw.items() if k not in ("confirm", "hash")})
    if "sha256" not in shown:
        return call(*args, **kw)
    return call(*args, **dict(kw, hash=shown["sha256"]))
