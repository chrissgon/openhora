"""A stand-in provider of the class script:project, and the project files the tests of the step kind `project-script` use (not a test file).

`answer` is the stand-in's one behaviour, behind two doors. `install(tree)` writes it as `providers/script/container.py` into the
stand-in workbench tree of standin_tree.py, which the runtime reaches as it reaches the real one: providers/resolve.py starts it as a
process, with the minimum environment, and reads the one JSON object it prints. `replace(monkeypatch, seams, tree)` puts it, in
process, in the place of the two services of a step kind that call the provider. It runs no container and no script: it answers by the
first line of the staged script, which says what the stand-in does.

  # fake: md=<text>         write result.md with that text           # fake: csv=a,b|1,2   write result.csv ("|" is a newline)
  # fake: exit=<n>          end with that exit code (no result)      # fake: signal=9       end by that signal
  # fake: env               write the names of its own environment into result.md
  # fake: two               write two result files                   # fake: extra          leave a file that is no output's name
  # fake: big               write a result over the cap              # fake: none           write no result at all
  # fake: stdin             write what the provider was started with (its arguments) into result.md

Every call is appended to `calls.jsonl` beside it, with its verb and its arguments.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import os
from pathlib import Path


def answer(folder, verb, args, environ):
    """What the stand-in provider does with one call: appends it to `calls.jsonl` in `folder`, writes the outputs of a run and returns the
    JSON object the provider prints. The one behaviour behind both doors: the process (PROVIDER) and the in-process services. It uses
    only `json` and `os`, since its source is the process's too."""
    flags, destinations, i = {}, [], 0
    while i < len(args):
        if args[i] == "--destination":
            destinations.append(args[i + 1])
        else:
            flags[args[i]] = args[i + 1]
        i += 2
    with open(os.path.join(folder, "calls.jsonl"), "a") as log:
        log.write(json.dumps({"verb": verb, "flags": flags, "destinations": destinations}) + "\n")
    if verb == "deps":
        with open(flags["--lock"], "rb") as f:
            assert f.read(), "an empty lock"
        return {"image": "sha256:" + "d" * 64, "tag": "openhora-script-deps:fake", "cached": False}
    assert verb == "run", verb
    with open(flags["--script"], "rb") as f:
        first = f.read().decode("utf-8", "replace").split("\n", 1)[0]
    mode = first.split("fake:", 1)[1].strip() if "fake:" in first else "md=ok"
    out = flags["--out-dir"]
    info = {"exit": 0, "signal": None, "duration_ms": 7, "results": [], "refused": []}

    def put(name, text):
        with open(os.path.join(out, name), "wb") as f:
            f.write(text if isinstance(text, bytes) else text.encode())
        info["results"].append(name)

    if mode.startswith("md="):
        put("result.md", mode[3:] + "\n")
    elif mode.startswith("csv="):
        put("result.csv", mode[4:].replace("|", "\n") + "\n")
    elif mode.startswith("exit="):
        info["exit"] = int(mode[5:])
    elif mode.startswith("signal="):
        info["exit"], info["signal"] = None, int(mode[7:])
    elif mode == "env":
        put("result.md", "environment: " + ",".join(sorted(environ)) + "\n")
    elif mode == "args":
        put("result.md", json.dumps({"flags": sorted(flags), "destinations": destinations}) + "\n")
    elif mode == "two":
        put("result.md", "one\n")
        put("result.txt", "two\n")
    elif mode == "extra":
        put("result.md", "one\n")
        with open(os.path.join(out, "other.bin"), "wb") as f:
            f.write(b"x")
    elif mode == "big":
        put("result.md", b"a" * (1024 * 1024 + 1))
    elif mode == "none":
        pass
    with open(os.path.join(out, "info.json"), "w") as f:
        json.dump(info, f)
    return {"exit": info["exit"], "signal": info["signal"], "duration_ms": 7, "results": info["results"], "refused": [],
            "outputs": sorted(os.listdir(out)), "image": flags.get("--image") or "sha256:" + "b" * 64}


PROVIDER = '''#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
import json, os, sys


''' + inspect.getsource(answer) + '''

print(json.dumps(answer(os.path.dirname(os.path.abspath(__file__)), sys.argv[1], sys.argv[2:], os.environ)))
'''


IMAGE_FILES = ("Dockerfile", ".dockerignore", "_inner.py", "egress_proxy.py")      # what defines the script image (providers/script/container.py)


def install(tree: Path) -> Path:
    """The stand-in provider in the tree, beside the real files that define the image (so that the definition hash a plan carries is the
    real one); returns the folder it sits in."""
    folder = tree / "providers" / "script"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "container.py").write_text(PROVIDER, encoding="utf-8")
    real = Path(__file__).resolve().parents[2] / "providers" / "script"
    for name in IMAGE_FILES:
        (folder / name).write_bytes((real / name).read_bytes())
    return folder


def image(tree: Path) -> str:
    """The definition hash of the script image of the tree (what a plan's `image` argument holds)."""
    import hashlib
    digest = hashlib.sha256()
    for name in sorted(IMAGE_FILES):
        digest.update(name.encode() + b"\0" + (tree / "providers" / "script" / name).read_bytes() + b"\0")
    return digest.hexdigest()


def calls(tree: Path) -> list:
    path = tree / "providers" / "script" / "calls.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def write(project: Path, rel: str, text: str) -> str:
    """A file of the project; returns the sha256 of its bytes."""
    target = project / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def services(tree: Path) -> dict:
    """`script_call` and `deps` of the step engine's services, answered in this process by `answer`."""
    folder = str(tree / "providers" / "script")

    def service(verb):
        def call(args, timeout):
            with open(os.path.join(folder, "timeouts.jsonl"), "a", encoding="utf-8") as log:
                log.write(json.dumps([verb, timeout]) + "\n")
            return answer(folder, verb, args, os.environ)
        return call

    return {"script_call": service("run"), "deps": service("deps")}


def timeouts(tree: Path) -> list:
    """[verb, the timeout the kind passed] of each call of the two services, in order."""
    return [json.loads(line) for line in (tree / "providers" / "script" / "timeouts.jsonl").read_text().splitlines()]


def replace(monkeypatch, seams, tree: Path) -> None:
    """The services the engine builds (`seams` is runtime/ops_step_seams.py) with these two in place of the real ones."""
    real = seams.services
    monkeypatch.setattr(seams, "services", lambda ctx: {**real(ctx), **services(tree)})
