#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Resolve a requirement class to the provider script that satisfies it.

This is the one place that turns a class from contracts/environment.md (`scheduler:job`,
`publisher:<platform>`, `integration:vcs`) into a script under providers/. Skills, the agent
runtime and scripts/doctor.py all ask here; none of them names an implementation.

Usage:
  python3 providers/resolve.py --class <class> [--json] [--root <workbench root>]
  python3 providers/resolve.py --list [--root <workbench root>]
  python3 providers/resolve.py --help

  --class <class>  print the absolute path of the provider script chosen for the class
                   (with --json: class, implementation, path, source, variables)
  --list           print, as JSON, every class with its folder, its variables, the
                   implementations shipped and the one that resolves now
  --root <path>    the workbench checkout to look in, instead of WORKBENCH_ROOT

A class is <role>:<target> (providers/CONTRACT.md). How it maps to a folder and to its variables:
  <role>:<target>        -> providers/<role>/      generator:image -> providers/generator/
                            <ROLE>_<TARGET>_PROVIDER, then <ROLE>_PROVIDER
                         (the runtime-only roles, which no skill requires, are the same: messenger:<platform> ->
                         providers/messenger/, converter:document -> providers/converter/, exporter:document -> providers/exporter/, writer:calendar -> providers/writer/,
                         model:text -> providers/model/ with MODEL_TEXT_PROVIDER, then MODEL_PROVIDER)
  integration:<service>  -> providers/<service>/   integration:vcs -> providers/vcs/
                            INTEGRATION_<SERVICE>_PROVIDER only: one integration never serves another
  the four classes of the table FIXED keep the folder and the variable they had when their names
  were bare:
    reader:email   -> providers/mailbox/    MAILBOX_PROVIDER
    sender:email   -> providers/mailer/     MAILER_PROVIDER
    scheduler:job  -> providers/scheduler/  SCHEDULER_PROVIDER
    store:runtime  -> providers/store/      STORE_PROVIDER
  Their old names (mailbox, mailer, scheduler, store) are still read, as aliases: a job scheduled
  before the rename runs a copy of the runtime that asks for `store`.
An implementation is providers/<folder>/<name>.py; helpers next to it (auth.py) are not one.

A class with a parameter. In `publisher:<platform>` and `messenger:<platform>` the part after the colon is not a second name
of the class: it is handed to the implementation as --platform, and one implementation may serve
several platforms. Each implementation of such a class declares the platforms it serves in one
line at the top level of its file, `PLATFORMS = ("<platform>", ...)`, which is read here as text,
without importing the file. `publisher:<p>` is resolved among the implementations that serve <p>;
an implementation that declares nothing serves nothing. Written with the placeholder
(`publisher:<platform>`) the class means "any platform": every implementation is a candidate.

How the implementation is chosen, first match wins:
  0. An implementation the caller names explicitly (the function's `implementation` argument;
     the runtime passes what a project's runtime.json names). Not available on the command line.
  1. The environment, most specific variable first (PUBLISHER_<PLATFORM>_PROVIDER, then
     PUBLISHER_PROVIDER; a hyphen becomes "_"). For a class with a parameter the general variable
     is a preference: when the implementation it names does not serve the platform asked, it is
     passed over, so that a variable set for a first platform does not break a second.
  2. The platform default, where the class has one and that implementation is shipped:
     scheduler:job is launchd on macOS and systemd on Linux.
  3. The only candidate, when exactly one implementation is left.
Otherwise nothing resolves (exit 3): the message names the variable to set and the choices.
From code, `call(cls, verb, args, ...)` does the whole job (resolve, interpreter, start, parse) and is the one
function a caller of the runtime uses to run a provider's verb; see "Calling a provider from code" in
providers/CONTRACT.md.
`without_message(err)` is what a program printed on standard error, a traceback in it said by its class, files and lines (and the name of a module
that is missing).
A name from the environment or the caller is accepted only when it is an implementation shipped
in the class's folder (and, for a class with a parameter, one that serves the platform asked);
it is never used as a path.

environment variables:
  WORKBENCH_ROOT            the workbench checkout a project uses (an absolute path). Default:
                            the checkout this script is in.
  <ROLE>[_<TARGET>]_PROVIDER      the implementation of a class, as above.

output: the path on stdout (JSON with --json or --list); diagnostics on stderr.
exit codes: 0 resolved, 2 usage error or unknown class, 3 nothing resolves.
Standard library only. Runs on the system interpreter (Python 3.9): the scheduled runtime
imports it (providers/CONTRACT.md, "Python version").
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT_VARIABLE = "WORKBENCH_ROOT"
NAME = re.compile(r"[a-z0-9][a-z0-9-]*")
PLACEHOLDER = re.compile(r"<[^<>]*>")
NOT_IMPLEMENTATIONS = {"auth"}  # helpers that live next to providers (providers/CONTRACT.md)
# Every class of contracts/environment.md, as it is written there.
LISTED = ["generator:image", "generator:video", "integration:design-tool", "integration:issue-tracker",
          "integration:vcs", "publisher:<platform>", "reader:email", "scheduler:job", "search:web", "sender:email",
          "store:runtime"]
# Roles whose folder and variables are derived from the text of the class. `messenger`, `converter`, `exporter`, `script` and `writer` (writes to the person's
# own accounts: writer:calendar, writer:mailbox, writer:files, writer:tasks; folder providers/writer/, always named explicitly, never `auto`) are in ROLES and not in
# LISTED, on purpose: the runtime uses them (the messaging bridge, the sources module, the project-script step), and no skill may require them, so they are
# not in contracts/environment.md (providers/CONTRACT.md says so in their rows).
# `model` (model:text, providers/model/chat-http.py) is runtime-only the same way: one text prompt in, one reply out, called by runtime/interpreter_route.py alone.
# `transcriber` (transcriber:speech, providers/transcriber/whispercpp.py) is a class the runtime uses, not one a skill may require (decision VD2), so contracts/environment.md does not list it.
# `renderer` (renderer:video, providers/renderer/ffmpeg.py, the one engine since PF-b; `hyperframes` is a retired name read as `ffmpeg`) is runtime-only the same way (decision VD2).
# `fetcher` (fetcher:video, providers/fetcher/ytdlp.py) is runtime-only the same way: the reference fetcher, called by the terminal operations of the reference store alone.
# `stock` (stock:media, providers/stock/<name>.py, one file and one providers/stock/sources/<name>.json per library) is runtime-only the same way: licensed pictures and clips searched by words, called by the media operations of the runtime alone (V9b).
ROLES = {"integration", "search", "generator", "publisher", "messenger", "converter", "exporter", "script", "writer", "model", "transcriber", "renderer", "fetcher", "stock"}
# The four classes that were bare names: (folder, variable), both kept as they were, so that no provider file,
# no test folder, no scheduled job and no project's environment has to move.
FIXED = {"reader:email": ("mailbox", "MAILBOX_PROVIDER"), "sender:email": ("mailer", "MAILER_PROVIDER"),
         "scheduler:job": ("scheduler", "SCHEDULER_PROVIDER"), "store:runtime": ("store", "STORE_PROVIDER")}
# The old names, still read.
ALIASES = {"mailbox": "reader:email", "mailer": "sender:email", "scheduler": "scheduler:job", "store": "store:runtime"}
# The roles whose part after the colon is a parameter handed to the implementation (--platform).
PARAMETER_ROLES = {"publisher", "messenger"}
PLATFORMS_LINE = re.compile(r"^PLATFORMS\s*=\s*([(\[].*?[)\]])\s*(?:#.*)?$", re.M)
SERVES_LINE = re.compile(r'^SERVES\s*=\s*"([^"\n]*)"', re.M)
SERVES_READ = 32768      # characters of an implementation read for its SERVES line (a long module docstring comes first)
# Documented defaults per platform (sys.platform prefix -> implementation).
PLATFORM_DEFAULTS = {"scheduler:job": {"darwin": "launchd", "linux": "systemd"}}
# What "auto" means for a class that ships several implementations, when nothing chooses one (package W2): the SMTP outbox is the sender:email of a project that
# sets none; the mailers of the person's own account (gmail.py, outlook.py) are named explicitly by the runtime, from a document that says whose account it is,
# and are never what "auto" picks. A variable or a caller's implementation still wins.
# One engine serves renderer:video since PF-b: ffmpeg is the default. `hyperframes` is a retired name, read as `ffmpeg` (see RETIRED).
# Names of implementations that were retired, read as their successor wherever a class's implementation is named (a caller's configuration,
# a variable): never refused, never chosen as themselves. PF-b (docs/decisions/2026-11-26-pf-b-retire-hyperframes.md): the HyperFrames engine.
RETIRED = {"renderer:video": {"hyperframes": "ffmpeg"}}
CLASS_DEFAULTS = {"sender:email": "smtp", "renderer:video": "ffmpeg"}

EXIT_OK, EXIT_USAGE, EXIT_UNRESOLVED = 0, 2, 3


class UnknownClass(ValueError):
    """The text is not a requirement class of contracts/environment.md."""
    code = EXIT_USAGE


class Unresolved(LookupError):
    """The class is known and no implementation can be chosen for it."""
    code = EXIT_UNRESOLVED


def canonical(cls: str) -> str:
    """The class as contracts/environment.md writes it: an old bare name becomes its <role>:<target>."""
    return ALIASES.get(str(cls), str(cls))


def successor(cls: str, name: str) -> str:
    """The implementation a name stands for: the retired name's successor, or the name itself."""
    return RETIRED.get(canonical(cls), {}).get(name, name)


def split_class(cls: str) -> tuple[str, str | None]:
    """(role, target): ("publisher", "<p>") for publisher:<p>, ("reader", "email") for reader:email and for its
    old name. The target is None when it is absent or written as a placeholder."""
    cls = canonical(cls)
    parts = cls.split(":")
    if cls in FIXED:
        return parts[0], parts[1]
    head = parts[0]
    if len(parts) != 2 or head not in ROLES:
        # Every class is <role>:<target> (contracts/environment.md); a bare role is none (RS4). The four old bare
        # names are aliases, already read by canonical() above.
        raise UnknownClass(f"unknown class {cls!r}; known: {', '.join(LISTED)}")
    sub = parts[1] if len(parts) == 2 else None
    if sub is not None and PLACEHOLDER.fullmatch(sub):
        sub = None
    if sub is not None and not NAME.fullmatch(sub):
        raise UnknownClass(f"unknown class {cls!r}: the part after the colon must be lowercase letters, digits and hyphens")
    if head == "integration" and sub is None:
        raise UnknownClass(f"unknown class {cls!r}: an integration names its service, for example integration:vcs")
    return head, sub


def platform_of(cls: str) -> str | None:
    """The platform a class with a parameter asks for (publisher:<p> gives <p>); None for every other class
    and for the placeholder form, which means any platform."""
    head, sub = split_class(cls)
    return sub if head in PARAMETER_ROLES else None


def folder(cls: str) -> str:
    """The folder under providers/ for a class: the table FIXED, integration:<service> -> <service>, else the role."""
    head, sub = split_class(cls)
    if canonical(cls) in FIXED:
        return FIXED[canonical(cls)][0]
    return sub if head == "integration" else head


def variables(cls: str) -> list[str]:
    """The environment variables that select the implementation, most specific first."""
    head, sub = split_class(cls)
    if canonical(cls) in FIXED:
        return [FIXED[canonical(cls)][1]]

    def key(parts):
        return "_".join(parts).upper().replace("-", "_") + "_PROVIDER"

    names = [key([head, sub])] if sub else []
    if head != "integration":  # integration:<service> classes are unrelated services: no shared fallback
        names.append(key([head]))
    return names


# What a provider's process keeps of the environment besides the variables that select its class: what finds a program, a home, the
# user's secret store, the folder of the credentials directory, a docker daemon and the state folder. No key, no token and no choice of
# another class's provider is here. OPENHORA_CREDENTIALS_DIR and CREDENTIALS_DIRECTORY (what a systemd unit sets) carry a path and never
# a value: without them a provider's process, which reads its secret through the resolver, would not find a credentials directory that
# only these variables name (it looks in ~/.config/openhora/credentials alone), and the secret would read as missing (package S16).
# UV_PYTHON names the interpreter a scheduled job pins for `uv run` (a path, never a value): without it a provider that reads the keychain would
# run on whichever interpreter uv finds, and the keychain trusts a binary, not a version (providers/scheduler/README.md).
ENV_MINIMUM = ("PATH", "HOME", "USER", "TMPDIR", "LANG", "LC_ALL", "XDG_RUNTIME_DIR", "XDG_CONFIG_HOME", "XDG_STATE_HOME",
               "OPENHORA_STATE_DIR", "OPENHORA_CREDENTIALS_DIR", "CREDENTIALS_DIRECTORY",
               "DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG", "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH", "UV_PYTHON")


def provider_environment(cls: str, env=None, passes=()) -> dict:
    """The whole environment a provider's process gets for the class `cls`: ENV_MINIMUM plus the variables `variables(cls)` returns,
    plus the names in `passes` (the one secret a provider reads from its environment), each only if it is set and not empty. No
    other variable of `env` (default: this process's) passes: not a key, not a token, not the choice of another class's provider.
    An unknown class is refused (UnknownClass). `call(..., env=provider_environment(cls))` starts the provider with it."""
    env = os.environ if env is None else env
    names = ENV_MINIMUM + tuple(variables(cls)) + tuple(passes)
    return {k: env[k] for k in names if env.get(k)}


def workbench_root(root=None, env=None) -> Path:
    """The workbench checkout: the argument, else WORKBENCH_ROOT, else the checkout this file is in."""
    env = os.environ if env is None else env
    if root:
        return Path(root).expanduser().resolve()
    if env.get(ROOT_VARIABLE):
        path = Path(env[ROOT_VARIABLE]).expanduser()
        if not path.is_absolute():
            raise Unresolved(f"{ROOT_VARIABLE} must be an absolute path, not {env[ROOT_VARIABLE]!r}")
        return path.resolve()
    return Path(__file__).resolve().parent.parent


def implementations_in(folder_name: str, root=None, env=None) -> list[str]:
    """Implementation names in providers/<folder_name>/: <name>.py files, helpers excluded."""
    if not NAME.fullmatch(str(folder_name)):
        return []
    base = workbench_root(root, env) / "providers" / folder_name
    if not base.is_dir():
        return []
    return sorted(p.stem for p in base.glob("*.py")
                  if p.is_file() and NAME.fullmatch(p.stem) and p.stem not in NOT_IMPLEMENTATIONS)


def serves_class(cls: str, name: str, root=None, env=None, strict: bool = False) -> bool:
    """Whether providers/<folder>/<name>.py serves the class: true unless the file declares, in one line at the top level, `SERVES = "<class>"` (read as
    text, never imported) and the class it names is another. The writers share one folder, `providers/writer/`, and each declares the one class it
    serves, so a caller of `writer:calendar` can never start the writer of files. With `strict` a file that declares nothing serves nothing (the runtime asks it
    of a writer before it starts one)."""
    path = workbench_root(root, env) / "providers" / folder(cls) / f"{name}.py"
    try:
        found = SERVES_LINE.search(path.read_text(encoding="utf-8")[:SERVES_READ])
    except (OSError, ValueError):      # a missing file serves what its folder says; a file that is not text declares nothing (UnicodeDecodeError is a ValueError)
        return not strict
    return (found is None and not strict) or (found is not None and found.group(1) == canonical(cls))


def implementations(cls: str, root=None, env=None) -> list[str]:
    """Implementation names shipped for a class (a file that declares it serves another class is not one)."""
    retired = RETIRED.get(canonical(cls), {})
    return [name for name in implementations_in(folder(cls), root, env)
            if name not in retired and serves_class(cls, name, root, env)]


def served_platforms(cls: str, name: str, root=None, env=None) -> list[str]:
    """The platforms an implementation of a class with a parameter declares, read from the one line
    `PLATFORMS = (...)` at the top level of its file, as text: the file is never imported. [] when the file
    declares nothing, or something that is not a list of names."""
    path = workbench_root(root, env) / "providers" / folder(cls) / f"{name}.py"
    try:
        found = PLATFORMS_LINE.search(path.read_text(encoding="utf-8"))
        value = ast.literal_eval(found.group(1)) if found else ()
    except (OSError, ValueError, SyntaxError):
        return []
    return [v for v in value if isinstance(v, str) and NAME.fullmatch(v)] if isinstance(value, (tuple, list)) else []


def serving(cls: str, root=None, env=None) -> list[str]:
    """The implementations that can satisfy the class: for publisher:<p>, those that declare <p>; for every
    other class, and for the placeholder form, every implementation shipped."""
    shipped, asked = implementations(cls, root, env), platform_of(cls)
    if asked is None:
        return shipped
    return [name for name in shipped if asked in served_platforms(cls, name, root, env)]


def from_environment(cls: str, env=None) -> tuple[str | None, str | None]:
    """(variable, value) of the first selection variable that is set, or (None, None)."""
    env = os.environ if env is None else env
    for name in variables(cls):
        if env.get(name):
            return name, env[name]
    return None, None


def resolve(cls: str, root=None, env=None, platform=None, implementation=None) -> dict:
    """Choose the provider script for a class. Returns class (as contracts/environment.md writes it),
    implementation, path, source, variable, variables.

    source is one of: configuration (the caller's `implementation`), environment, platform-default, class-default,
    only-implementation. Raises UnknownClass (not a class) or Unresolved (nothing to choose).
    `platform` is the operating system (sys.platform), for the platform default; the platform of a class
    with a parameter is part of the class.
    """
    env = os.environ if env is None else env
    platform = sys.platform if platform is None else platform
    names = variables(cls)  # raises UnknownClass first
    cls = canonical(cls)
    base = workbench_root(root, env) / "providers" / folder(cls)
    shipped = implementations(cls, root, env)
    asked = platform_of(cls)
    candidates = serving(cls, root, env)

    def chosen(name: str, source: str, variable=None, given=None) -> dict:
        found = {"class": cls, "implementation": name, "path": str(base / f"{name}.py"), "source": source,
                 "variable": variable, "variables": names}
        if given is not None and given != name:
            found["retired"] = given
        return found

    def checked(name: str, origin: str) -> str:
        name = successor(cls, name)
        if name not in shipped:
            raise Unresolved(f"{name!r} (from {origin}) is not a provider of {cls} "
                             f"(providers/{folder(cls)}/); shipped: {shipped}")
        if name not in candidates:
            raise Unresolved(f"{name!r} (from {origin}) does not serve {asked}: providers/{folder(cls)}/{name}.py "
                             f"does not list it in PLATFORMS; providers that serve it: {candidates}")
        return name

    if implementation is not None:
        return chosen(checked(str(implementation), "the caller's configuration"), "configuration", given=str(implementation))
    for variable in names:
        value = env.get(variable)
        if not value:
            continue
        general = asked is not None and variable == names[-1]
        if general and successor(cls, value) in shipped and successor(cls, value) not in candidates:
            continue  # a preference set for another platform: passed over, never an error
        return chosen(checked(value, variable), "environment", variable, given=value)
    for prefix, name in PLATFORM_DEFAULTS.get(cls, {}).items():
        if platform.startswith(prefix) and name in candidates:
            return chosen(name, "platform-default")
    if CLASS_DEFAULTS.get(cls) in candidates:
        return chosen(CLASS_DEFAULTS[cls], "class-default")
    if len(candidates) == 1:
        return chosen(candidates[0], "only-implementation")
    if not shipped:
        raise Unresolved(f"no provider is shipped for {cls} (providers/{folder(cls)}/ has none); "
                         f"a provider added there is selected with {names[0]}")
    if not candidates:
        raise Unresolved(f"no provider in providers/{folder(cls)}/ serves {asked} (shipped: {shipped}; each lists "
                         "the platforms it serves in PLATFORMS)")
    raise Unresolved(f"{cls} has several providers and none is selected: set {names[0]} to one of {candidates}")


def provider_path(cls: str, **kw) -> Path:
    """The path of the provider script for a class (see resolve)."""
    return Path(resolve(cls, **kw)["path"])


def secret_resolver(root=None, env=None) -> Path:
    """The secret resolver every provider reads credentials through (contracts/secrets.md). Not a class."""
    return workbench_root(root, env) / "providers" / "secrets" / "resolver.py"


# --- calling a provider from code -----------------------------------------------------------------------------

NO_DEPENDENCIES = re.compile(r"^# dependencies = \[\]\s*$", re.M)
HEADER_BYTES = 4096
STDERR_TAIL = 300
# A traceback as Python prints it: one call, the line it begins with, the drawing before that line for a group, what joins two, a plain class name.
CALL = re.compile(r'^  File "(?:[^"\n]*/)?([\w.-]{1,56}\.py)", line (\d+)', re.M)      # one call of a traceback another program printed
HEADER = "Traceback (most recent call last):"
GROUP = "  + Exception Group "
CHAINED = re.compile(r"^(?:The above exception was the direct cause of the following exception:|During handling of the above exception, another exception occurred:)\n\n(?=(?:  \+ Exception Group )?Traceback \(most recent call last\):\n)", re.M)
CLASS = re.compile(r"(?:[A-Za-z_]\w{0,59}\.){0,8}[A-Za-z_]\w{0,59}")
# A call with no header before it (a syntax error prints none, and a cut can lose it): the line must be whole, so that words which only quote one stay
LONE_CALL = re.compile(r'^  File "[^"\n]*", line \d+(?:, in [^\n]*)?\r?$', re.M)
MODULE = re.compile(r" No module named '([\w.]{1,80})'(?:;.*)?\r?")      # the one message kept: whoever installs needs the name
COLOUR = re.compile(r"\x1b\[[0-9;]*m")                                  # Python 3.13 colours a traceback under FORCE_COLOR


class ProviderCallError(Exception):
    """A provider's verb did not give one JSON object. kind: "usage" (exit 2), "not-configured" (exit 3, or the
    class does not resolve), "failed" (any other exit, no JSON, a program that could not start) or "timeout"."""

    def __init__(self, kind: str, reason: str, exit_code=None, stderr_tail: str = "", stderr_last: str = ""):
        super().__init__(f"{kind}: {reason}")
        self.kind = kind
        self.reason = reason
        self.exit_code = exit_code
        self.stderr_tail = stderr_tail
        self.stderr_last = stderr_last     # the last non-empty line of stderr, trimmed, at most 200 characters (the tail has lost its line ends)


def _said_of(traced: str) -> str:
    """One traceback from the end of its header line: the class its exception line names, when that is a plain one, and the files and lines of its calls.
    Nothing is read past the first line that is not indented, which is that exception line: what follows is its message. Nothing is read either when the
    header does not end its line: a program that joined the lines of another's traceback printed it. Of the message, only the name of a missing module stays."""
    calls, kind, message = [], "", ""
    rest, *lines = traced.split("\n")
    for line in [] if rest.strip() else lines:
        if line and not line[0].isspace():
            kind, _, message = line.partition(":")
            break
        calls += CALL.findall(line)
    at = " > ".join(f"{name}:{number}" for name, number in calls[-8:])
    missing = MODULE.fullmatch(message) if kind == "ModuleNotFoundError" else None
    named = f"{kind}: No module named '{missing[1]}'" if missing else kind if CLASS.fullmatch(kind) else ""
    return " ".join(filter(None, (named, f"at {at}" if at else "")))


def without_message(err: str) -> str:
    """What a program printed on standard error (`err`), as whoever started it may repeat it. When it printed a traceback, the traceback becomes its class
    and the files and lines it names, never the messages (the name of a missing module excepted), and so does each one chained to it, in the order Python
    printed them. A traceback begins at its header, or at the first whole `File` line when none stands before it (a syntax error, a cut). What came before
    stays; everything else goes, what the program printed afterwards included, since nothing says where the message under a traceback ends. Call it on the
    whole text, before it is cut or its lines are joined."""
    plain = COLOUR.sub("", err)
    start, lone = plain.find(HEADER), LONE_CALL.search(plain)
    if lone and (start < 0 or lone.start() < start):
        before, traced = plain[:lone.start()], "\n" + plain[lone.start():]
    elif start >= 0:
        before, traced = plain[:start], plain[start + len(HEADER):]
    else:
        return err
    parts = CHAINED.split(traced)
    chain = [(before, parts[0])] + [part.partition(HEADER)[::2] for part in parts[1:]]      # (what leads to each header, what follows it)
    said = ", then ".join(filter(None, (_said_of(re.sub(r"^  \| ?", "", text, flags=re.M) if lead.endswith(GROUP) else text)      # a group is drawn behind a bar
                                        for lead, text in chain[-5:])))
    return before.removesuffix(GROUP) + "unexpected error" + (f" {said}" if said else "")


def interpreter_for(path) -> list:
    """The command that starts the provider script at `path`: this interpreter when its header declares
    `# dependencies = []` (nothing to install), else `uv run`, which installs what the header pins. When a lockfile
    `<script>.lock` sits next to the script (`uv lock --script`), `uv run --locked`: uv installs only the locked,
    hash-checked files, and refuses to start when the header and the lock disagree instead of resolving anew."""
    try:
        with open(path, encoding="utf-8") as f:
            header = f.read(HEADER_BYTES)
    except OSError as e:
        raise ProviderCallError("not-configured", f"{path}: {e.strerror}") from None
    if NO_DEPENDENCIES.search(header):
        return [sys.executable]
    return ["uv", "run", "--locked"] if os.path.isfile(f"{path}.lock") else ["uv", "run"]


def _run(argv, timeout, env, stdin=None):
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False, env=env, input=stdin)


def invoke(path, verb, args, *, config=None, timeout=600, env=None, run=None, stdin=None) -> dict:
    """Start the provider script at `path` with one verb and return the one JSON object it printed. `verb` may be
    None (the verb is then the first of `args`). `config`, when given, is written as JSON to a temporary file of
    mode 0600, passed after the verb as `--config-file`, and removed afterwards. `env`, when given, is the whole
    environment of the child; else it inherits the caller's. `stdin`, a str, is what the child reads on its standard
    input (a prompt, a request body: nothing written to a file, nothing on the command line); it is refused with
    `config` (kind "usage"). `run(argv)` replaces the process start (a stand-in in tests; `run(argv, stdin)` when
    `stdin` is given) and returns an object with returncode, stdout and stderr. No credential is read or passed here: a
    provider reads its own. Raises ProviderCallError."""
    if stdin is not None and (config is not None or not isinstance(stdin, str)):
        raise ProviderCallError("usage", "stdin is a str and is not given with config")
    argv = interpreter_for(path) + [str(path)] + ([verb] if verb else [])
    config_file = None
    try:
        if config is not None:
            fd, config_file = tempfile.mkstemp(prefix="provider-config-", suffix=".json")
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(config, f)
            argv += ["--config-file", config_file]
        argv += [str(a) for a in args]
        try:
            if run is None:
                done = _run(argv, timeout, env, stdin)
            else:
                done = run(argv) if stdin is None else run(argv, stdin)
        except subprocess.TimeoutExpired:
            raise ProviderCallError("timeout", f"the provider ran over {timeout} s") from None
        except (OSError, subprocess.SubprocessError) as e:
            raise ProviderCallError("failed", f"the provider could not be run: {type(e).__name__}") from None
    finally:
        if config_file:
            try:
                os.unlink(config_file)
            except OSError:
                pass
    stderr = without_message(done.stderr or "")
    tail = " ".join(stderr.split())[-STDERR_TAIL:]
    last = next((line.strip()[:200] for line in reversed(stderr.splitlines()) if line.strip()), "")
    if done.returncode != 0:
        kind = {2: "usage", 3: "not-configured"}.get(done.returncode, "failed")
        said, stopped = f"exit {done.returncode}", done.returncode < 0 or done.returncode > 128      # by a signal: `uv run` says it as 128 and its number
        reason = f"{said}: {tail}" if stopped and tail else tail or said                              # it may have acted first (runtime/messaging_failure.py)
        raise ProviderCallError(kind, reason, done.returncode, tail, last)
    try:
        out = json.loads(done.stdout)
    except ValueError:
        out = None
    if not isinstance(out, dict):
        raise ProviderCallError("failed", "the provider did not print one JSON object", done.returncode, tail)
    return out


def starts(path, *, env=None, timeout=600, run=None) -> bool:
    """Whether the provider script at `path` can be started at all: it is started with `--help` alone, which every provider answers with exit 0
    and which asks no service and reads no credential. False for any other end: its packages could not be fetched, its folder cannot be read,
    it gave no answer in `timeout` seconds. Nothing it prints is read."""
    try:
        argv = interpreter_for(path) + [str(path), "--help"]
        done = _run(argv, timeout, env) if run is None else run(argv)
    except (ProviderCallError, OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0


def call(cls: str, verb, args, *, root=None, implementation=None, platform=None, config=None, timeout=600,
         env=None, run=None, stdin=None) -> dict:
    """Resolve the class (see resolve: `implementation` names one, `platform` is the operating system), start the
    provider's verb with `invoke`, and return the one JSON object it printed. A class that does not resolve is a
    ProviderCallError of kind "not-configured"."""
    try:
        path = resolve(cls, root=root, env=env, platform=platform, implementation=implementation)["path"]
    except (UnknownClass, Unresolved) as e:
        raise ProviderCallError("not-configured", str(e)) from None
    return invoke(path, verb, args, config=config, timeout=timeout, env=env, run=run, stdin=stdin)


def start(cls: str, verb: str, args, *, root=None, implementation=None, platform=None, env=None):
    """Start a provider's long-lived verb and return the running `subprocess.Popen` (a messenger's `listen`,
    providers/messenger/README.md). The class is resolved and the interpreter chosen exactly as `call` does. The child
    has binary standard input, output and error pipes (the caller owns all three), its own session (so a signal to its
    process group reaches what it started and nothing else), and no file descriptor of this process. `env`, when given,
    is the whole environment of the child. Nothing is read or written here and no credential is passed: a provider reads
    its own. Raises ProviderCallError: "not-configured" when the class does not resolve, "failed" when it cannot start.
    `platform` is the operating system (see resolve), not the messenger's platform: that one goes in `args`."""
    try:
        path = resolve(cls, root=root, env=env, platform=platform, implementation=implementation)["path"]
    except (UnknownClass, Unresolved) as e:
        raise ProviderCallError("not-configured", str(e)) from None
    argv = interpreter_for(path) + [str(path), verb] + [str(a) for a in args]
    try:
        return subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=False,
                                start_new_session=True, close_fds=True, env=env)
    except (OSError, subprocess.SubprocessError) as e:
        raise ProviderCallError("failed", f"the provider could not be run: {type(e).__name__}") from None


def listing(root=None, env=None, platform=None) -> dict:
    rows = []
    for cls in LISTED:
        row = {"class": cls, "folder": f"providers/{folder(cls)}/", "variables": variables(cls),
               "implementations": implementations(cls, root, env), "resolves": None, "source": None, "note": None}
        if split_class(cls)[0] in PARAMETER_ROLES:  # which platforms each implementation serves
            row["platforms"] = {name: served_platforms(cls, name, root, env) for name in row["implementations"]}
        if cls in ALIASES.values():
            row["old_name"] = next(old for old, new in ALIASES.items() if new == cls)
        try:
            got = resolve(cls, root=root, env=env, platform=platform)
            row.update(resolves=got["implementation"], source=got["source"], path=got["path"])
        except Unresolved as e:
            row["note"] = str(e)
        rows.append(row)
    return {"root": str(workbench_root(root, env)), "root_variable": ROOT_VARIABLE, "classes": rows}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--class", dest="cls", metavar="<class>")
    p.add_argument("--list", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--root", metavar="<path>")
    a = p.parse_args(argv)
    if bool(a.cls) == bool(a.list):
        print("error: give exactly one of --class <class> and --list. See --help.", file=sys.stderr)
        return EXIT_USAGE
    try:
        if a.list:
            print(json.dumps(listing(root=a.root), indent=1))
            return EXIT_OK
        got = resolve(a.cls, root=a.root)
        if a.cls in ALIASES:
            print(f"note: {a.cls} is the old name of the class {ALIASES[a.cls]}", file=sys.stderr)
    except (UnknownClass, Unresolved) as e:
        print(f"error: {e}", file=sys.stderr)
        return e.code
    print(json.dumps(got, indent=1) if a.json else got["path"])
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
