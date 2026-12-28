#!/usr/bin/env python3
"""Report which environment requirement classes are satisfied.

Usage: python3 scripts/doctor.py [--harness <name>] [--project <dir>] [--root <path>] [--json] [--strict]
       python3 scripts/doctor.py --unattended [--project <dir>] [--min-free-gib <n>] [--ack-lease] [--json] [--strict]
       python3 scripts/doctor.py --remove-old-images (--dry-run | --confirmed)

Collects `metadata.requires` from every skill, then checks each class against:
  1. connectors declared by the chosen adapter in adapters/<harness>/connectors.json
     ({"classes": {"integration:issue-tracker": "mcp: atlassian"}})
  2. the native provider that providers/resolve.py chooses for the class (the same function the
     runtime and the skills use: the class's variable, then the platform default, then the only
     implementation left), when its script passes `--check`. For a class with a parameter the
     platform is passed too (`--check --platform <p>` for publisher:<p>), and the provider is chosen
     among the implementations that declare that platform, so a platform nobody serves is missing.
     `python3 providers/resolve.py --list` shows the folders, the variables and the choices.

Status of a class: `connector`, `provider`, `missing` (nothing satisfies it), or `unknown` (the name
is not a class of contracts/environment.md: a typo, or a name the resolution function does not have
yet). An unknown class counts as missing. A class written with one of the four old bare names
(mailbox, mailer, scheduler, store) is checked as the class it became, and the detail says so.

Options:
  --harness <name>  include connectors declared by that adapter
  --json            machine-readable report on stdout
  --strict          exit 1 when any required class is missing (with --unattended: or when an unattended check warns)
  --unattended      also run the checks for a machine that runs the task runtime for weeks with nobody logged in (package P-OPS,
                    scripts/doctor_ops.py): the user manager's linger on Linux, whether a macOS scheduler job can read the sources
                    folder, free disk on data_dir and sources_dir, the log limits of the harness's proxy containers, whether the
                    OS secret store answers, whether the password manager answers (`password_manager`: na without a
                    mapping file, otherwise `op whoami`, S16), whether a messaging app says that it is not delivering
                    messages (`delivery`), and the eval image with the command that sets it up. Each
                    check says what it can and cannot verify (see the text of scripts/doctor_ops.py); in --json they are the "unattended" key. It asks docker
                    to list and inspect the harness's containers, which no other mode does.
  --root <path>     check an installed workbench root (the folder an installer printed as WORKBENCH_ROOT) instead of this
                    checkout: its skills/ give the requirements and its providers/ the providers. It wins over the
                    variable WORKBENCH_ROOT; with neither, this checkout is checked. A root that is not a folder, or that
                    holds no providers/, is an error (exit 2). The report says which root it checked: the "workbench_root" key.
  --project <dir>   the project whose skills and settings the skill list check looks at too; with --unattended, also
                    the project whose runtime.json names data_dir and sources_dir
  --min-free-gib <n>  with --unattended: the free space under which a disk warns (default 5)
  --ack-lease       with --unattended and --project: acknowledge a takeover of another host's lease (removes the record
                    <data_dir>/lease-takeover.json, which the `lease` check warns about), then run the checks
  --remove-old-images  remove the images of earlier definitions of the providers that build one (the converter, the exporter), and
                    print one JSON object: {"removed" (each with "freed": true only when the image id is gone, not when only a tag was), "would_remove", "kept" (each with its reason), "freed_bytes" (the freed ones only), "dry_run"}. An image
                    is a candidate only when ALL of these hold: it carries the label org.openhora.definition, its repository is that
                    provider's exactly, and the label value and the tag differ from the provider's current definition. An image without
                    the label, an untagged image, a reference that starts with wb-eval and the current image are never selected. It
                    removes by tag (`docker image rm <repository:tag>`), never with --force and never with prune, looks at each image
                    again just before, and keeps one that is in use or that docker refuses. It needs one of --dry-run (sends no
                    removal) or --confirmed (removes). Nothing else removes an image: no run, no upkeep pass, no other doctor mode.
  --help            show this text

It also reports the eval image (evals/image-lock.json, evals/executor.py), in one of four states, and never pulls or
builds it:
  published and present     the lock file names a published image for this checkout's definition and this platform,
                            and it is on this machine with that repo digest
  published, not pulled     the lock names one and it is not here: run `python3 scripts/image_lock.py pull`
                            (it verifies the provenance, then pulls)
  no published image        the lock names none for this definition; an image built locally is here, so evidence
                            measured in it is local-only (it holds on this machine only)
  missing                   nothing is here (run `python3 evals/executor.py ensure`), docker cannot be reached,
                            or the lock file is not well formed ("lock unreadable": a lock that cannot be read is
                            never taken for an empty one)
The image does not change the exit code. In --json it is the "image" key: {"state", "detail"}, and, when it is not present, "setup": the
command to run (the first pull of the published image is an explicit step, never automatic: decision D39).

It also says, for each adapter with an installer (only the one of --harness when given), whether the list of installed
skills has room for their descriptions, so that the model can tell when to use each: `fits`, `tight` (they fit, with little
room to spare), `short` (some are listed by name only), `not-set` (no room is set), `none` (no skill installed) or
`not-known` (the doctor cannot say: the adapter has no rule, or a file cannot be read). The adapter's own check
(listing_budget.py `check`) gives the answer; it only reads. It never changes the exit code, --strict included: like the
image, it is a report on the person's own tool, partly a guess about what the tool adds, and --strict stays the test of
requirement classes. In --json it is the "listing" key: {<adapter>: {"state", "detail", ...}}.

It also lists every secret registered in providers/secrets/resolver.py or by an adapter (the
"secrets" list of its adapter.json): found, missing, locked or unsafe, where
it was found (environment, the credentials directory, the OS secret store or the password manager), which classes read it and how to
set it. A name found earlier that the person also mapped in the password manager is marked "mapped in the password manager, not asked:
found earlier" (the manager is not called to say it). "locked" means the OS
secret store raised instead of answering (a locked keychain or collection, or no backend on a machine with no desktop session): the secret
may be stored, and unlocking the store clears it (the line says which: the OS secret store, or the password manager that is locked or
not installed); "unsafe" means the credentials directory or its file, or the password-manager mapping file, is readable by others or is a link.
It never prints a value. Missing secrets do not change the exit code; see contracts/secrets.md.

Exit codes: 0 ok, 1 missing classes with --strict, 2 usage error.
"""
import glob
import importlib.util
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from validate import load_yaml, split_frontmatter  # noqa: E402

SKILLS = os.path.join(ROOT, "skills")
PROVIDERS = os.path.join(ROOT, "providers")
ADAPTERS = os.path.join(ROOT, "adapters")


def collect_requires(root=ROOT):
    req = {}
    skills = os.path.join(root, "skills")
    if not os.path.isdir(skills):
        return req
    for d in sorted(os.listdir(skills)):
        p = os.path.join(skills, d, "SKILL.md")
        if not os.path.isfile(p):
            continue
        fm_text, _ = split_frontmatter(p)
        if fm_text is None:
            continue
        try:
            meta = (load_yaml(fm_text) or {}).get("metadata") or {}
        except Exception:  # noqa: BLE001
            continue
        for cls in meta.get("requires") or []:
            req.setdefault(cls, []).append(d)
    return req


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up here
    spec.loader.exec_module(module)
    return module


# The one resolution function (class -> provider script); this script builds no provider path itself.
resolution = _load("workbench_provider_resolve", os.path.join(PROVIDERS, "resolve.py"))
NAME_RE = re.compile(r"[a-z0-9-]+")


def provider_folder(cls):
    """providers/<folder>/ for a class, as providers/resolve.py maps it; None for a name that is not a class."""
    try:
        return resolution.folder(cls)
    except resolution.UnknownClass:
        return None


def run_check(script, platform=None, root=ROOT):
    """Run the provider's --check through its declared runner, uv (providers/CONTRACT.md: never with the
    caller's interpreter); for a class with a parameter, --check --platform <p>."""
    if not _which("uv"):
        return "missing", "uv is not on PATH: a provider runs only through `uv run` (providers/CONTRACT.md)"
    runner = ["uv", "run", script]
    check = ["--check"] + (["--platform", platform] if platform else [])
    try:
        r = subprocess.run(runner + check, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return "missing", f"--check failed to run: {e}"
    if r.returncode == 0:
        return "provider", os.path.relpath(script, os.path.realpath(root))
    return "missing", f"--check exit {r.returncode}: {(r.stderr or r.stdout).strip()[:200]}"


def check_class(cls, root=ROOT):
    """Resolve the class as the runtime and the skills do, then run the chosen provider's --check."""
    try:
        got = resolution.resolve(cls, root=root)
    except resolution.Unresolved as e:
        return "missing", f"no connector declared and no provider resolves: {e}"
    except resolution.UnknownClass as e:
        return "unknown", str(e)
    status, detail = run_check(got["path"], resolution.platform_of(cls), root)
    how = f"{got['variable']}={got['implementation']}" if got["source"] == "environment" else \
        f"{got['implementation']} ({got['source']})"
    renamed = f" (declared as {cls}, the old name of {got['class']})" if got["class"] != cls else ""
    return status, f"{how}: {detail}{renamed}"


def _which(name):
    for p in os.environ.get("PATH", "").split(os.pathsep):
        if os.path.isfile(os.path.join(p, name)):
            return True
    return False


IMAGE_STATES = {
    "published-present": "published and present",
    "published-not-pulled": "published, not pulled: run `python3 scripts/image_lock.py pull`",
    "local-only": "no published image for this definition: built locally, evidence is local-only",
    "missing": "missing",
}


class DockerUnavailable(Exception):
    pass


def docker_inspect(args):
    """`docker image inspect <args>` as (returncode, stdout). Raises DockerUnavailable when there is no docker client or
    no daemon to ask: an image that cannot be asked about is not reported as absent."""
    try:
        r = subprocess.run(["docker", "image", "inspect", *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise DockerUnavailable(f"docker cannot be run: {e}") from None
    if r.returncode != 0 and "daemon" in r.stderr.lower():
        raise DockerUnavailable("the docker daemon cannot be reached")
    return r.returncode, r.stdout


def image_state(inspect=docker_inspect, root=ROOT):
    """The eval image of this checkout: {"state": one of IMAGE_STATES' keys, "detail": a sentence}. It reads the lock
    file and inspects the image; it never pulls or builds one. `inspect` is what a test replaces."""
    try:
        executor = _load("workbench_doctor_executor", os.path.join(root, "evals", "executor.py"))
        lock_module = _load("workbench_doctor_image_lock", os.path.join(root, "scripts", "image_lock.py"))
    except Exception as e:  # noqa: BLE001  (an executor that cannot be loaded is reported, not raised)
        return {"state": "missing", "detail": f"the image cannot be looked up: {e}"}
    try:
        definition, platform = executor.definition_hash(), executor.image_platform()
        wanted = lock_module.published(lock_module.read_lock(os.path.join(root, "evals", "image-lock.json")),
                                       definition, platform)
        if wanted:
            if lock_module.present(wanted, inspect):
                return {"state": "published-present", "detail": wanted["ref"]}
            return {"state": "published-not-pulled", "detail": wanted["ref"]}
        local = executor.names()["image"]
        code, _ = inspect(["--format", "{{.Id}}", local])
    except lock_module.Refused as e:
        return {"state": "missing", "detail": f"lock unreadable: {e}"}
    except DockerUnavailable as e:
        return {"state": "missing", "detail": str(e)}
    except Exception as e:  # noqa: BLE001
        return {"state": "missing", "detail": f"the image cannot be looked up: {e}"}
    if code == 0:
        return {"state": "local-only", "detail": f"{local}; no entry for the definition {definition[:12]} in evals/image-lock.json"}
    return {"state": "missing", "detail": f"{local} is not built: run `python3 evals/executor.py ensure`"}


def image_setup(image):
    """The command that sets the eval image up when it is not present, or None (decision D39: an explicit step, never automatic and never
    in the middle of a dispatch). A published image is pulled by digest with the provenance check; a local build is the other way."""
    state, detail = image["state"], image.get("detail") or ""
    if state in ("published-present", "local-only"):
        return None
    if state == "published-not-pulled":
        return "python3 scripts/image_lock.py pull"
    if "daemon" in detail or "docker cannot be run" in detail:
        return "start docker (its client or daemon cannot be reached), then run the doctor again"
    if detail.startswith("lock unreadable"):
        return "repair evals/image-lock.json (git checkout -- evals/image-lock.json), then python3 scripts/image_lock.py pull"
    return "python3 scripts/image_lock.py pull (a published image), or python3 evals/executor.py ensure (build it here)"


def manager_probe():
    """The state of the password manager, by the resolver's probe_manager (`op whoami`, no secret read): {"state", "detail"}; "na" when
    the person has no mapping file."""
    path = str(resolution.secret_resolver(root=ROOT))
    return _load("workbench_secret_resolver_manager_probe", path).probe_manager()


IMAGE_FAMILIES = (("converter", "converter/container.py"), ("exporter", "exporter/container.py"), ("script", "script/container.py"),
                  ("transcriber", "transcriber/whispercpp.py"), ("renderer", "renderer/_image.py"),
                  ("fetcher", "fetcher/_fetcher_image.py"))   # (family, module under providers/): a provider that builds an image adds itself here, with its own test
# Images of a provider that no longer builds one (PF-b: the HyperFrames engine's image): every labelled, tagged image of the repository is an earlier definition. Read
# only by `remove_old_images`: a family with no module would be reported as missing by the unattended checks (doctor_ops reads IMAGE_FAMILIES, not this table).
RETIRED_IMAGE_REPOSITORIES = {"hyperframes": "openhora-hyperframes"}


def container_box():
    """providers/_container.py, the home of the selection and the removal of the images of earlier definitions."""
    return _load("workbench_doctor_container", os.path.join(PROVIDERS, "_container.py"))


def image_families(providers=PROVIDERS):
    """[{"family", "repository", "hash", "tag"}] of the providers that build an image and are in this checkout: the repository and the
    current definition's hash and tag, read from the provider's module named in IMAGE_FAMILIES (IMAGE_REPOSITORY, definition_hash(), image_tag())."""
    out = []
    for name, module_path in IMAGE_FAMILIES:
        path = os.path.join(providers, module_path)
        if not os.path.isfile(path):
            continue
        module = _load(f"workbench_doctor_family_{name}", path)
        out.append({"family": name, "repository": module.IMAGE_REPOSITORY, "hash": module.definition_hash(), "tag": module.image_tag()})
    return out


def remove_old_images(argv, tool=None, families=None, box=None):
    """`--remove-old-images (--dry-run | --confirmed)`: the exit code. One JSON object on stdout; usage errors on stderr (2)."""
    flags = set(argv)
    if not flags <= {"--remove-old-images", "--dry-run", "--confirmed"} or len(argv) != len(flags) or len(flags & {"--dry-run", "--confirmed"}) != 1:
        print("Error: --remove-old-images takes exactly one of --dry-run (sends no removal) or --confirmed (removes), and nothing else.",
              file=sys.stderr)
        return 2
    dry_run = "--dry-run" in flags
    import doctor_ops
    tool = tool or doctor_ops.docker_tool
    box = box or container_box()
    families = image_families() if families is None else families
    code, _out = tool("version", "--format", "{{.Server.Version}}")
    if code != 0:
        print(json.dumps({"error": "docker cannot be asked (not installed, or the daemon is not running): nothing was looked at or removed",
                          "dry_run": dry_run}))
        return 1
    retired = [{"family": name, "repository": repository, "hash": "0" * 64} for name, repository in RETIRED_IMAGE_REPOSITORIES.items()]      # no current definition: every image of it is old
    result = {"removed": [], "would_remove": [], "kept": [], "dry_run": dry_run, "families": [f["family"] for f in families + retired]}
    for family in families + retired:
        done = box.remove_old_definition_images(tool, family["repository"], family["hash"], dry_run=dry_run)
        for key in ("removed", "would_remove", "kept"):
            result[key] += [{"family": family["family"], **item} for item in done[key]]
    result["freed_bytes"] = sum(item["size"] for item in result["removed"] if item.get("freed"))
    print(json.dumps(result, indent=2))
    return 0


def store_probe():
    """The state of the OS secret store, by the resolver's probe_store (it asks for a name nothing stores): {"state", "detail"}."""
    path = str(resolution.secret_resolver(root=ROOT))
    resolver = _load("workbench_secret_resolver_probe", path)
    folder = resolver.credentials_status()
    if folder["state"] == "unsafe":   # a refused directory hides every secret: said before the store is asked
        return {"state": "credentials-unsafe", "detail": folder["detail"]}
    return resolver.probe_store()


def load_project_config(project):
    """The two folders the unattended checks look at, from the project's docs/workbench/runtime.json: {"data_dir", "sources_dir"}, each an
    absolute path. Only these two keys are read (the file is checked as a whole by the task runtime, not here); raises when the file or a
    key is missing."""
    path = os.path.join(os.path.abspath(project), "docs", "workbench", "runtime.json")
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    out = {}
    for key in ("data_dir", "sources_dir"):
        value = raw.get(key) if isinstance(raw, dict) else None
        if not isinstance(value, str) or not os.path.isabs(value):
            raise ValueError(f"{path} needs {key}: an absolute path")
        out[key] = value
    return out


def load_connectors(harness):
    if not harness:
        return {}
    p = os.path.join(ADAPTERS, harness, "connectors.json")
    if not os.path.isfile(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return (json.load(f) or {}).get("classes") or {}


def listing_report(harness, project):
    """{adapter: what its check says about the room of its skill list}, for the adapters that have an installer."""
    out = {}
    for name in [harness] if harness else sorted(os.listdir(ADAPTERS)):
        folder = os.path.join(ADAPTERS, name)
        if not os.path.isfile(os.path.join(folder, "install.sh")):
            continue
        rule, result = os.path.join(folder, "listing_budget.py"), None
        kept, sys.dont_write_bytecode = sys.dont_write_bytecode, True  # the check leaves nothing behind
        try:
            if os.path.isfile(rule):
                check = getattr(_load(f"workbench_doctor_listing_{name}", rule), "check", None)
                result = check(project=project) if check else None
        except Exception as e:  # noqa: BLE001  (never the message: it may hold a file's content)
            result = {"state": "not-known", "detail": f"the check of the skill list failed ({type(e).__name__})"}
        finally:
            sys.dont_write_bytecode = kept
        if result is None:
            try:
                with open(os.path.join(folder, "adapter.json"), encoding="utf-8") as f:
                    tools = f" ({', '.join(json.load(f)['covers'])})"
            except (OSError, ValueError, KeyError, TypeError):
                tools = ""
            result = {"state": "not-known", "detail": f"the workbench does not know how much room the tools it serves{tools} "
                      "give the list, so it cannot say whether the descriptions fit; to see, ask the tool in a session to "
                      f"list its skills with their descriptions; see adapters/{name}/README.md"}
        out[name] = result
    return out


def secrets_report(classes):
    """Every registered secret (providers/secrets/resolver.py): found or not, where, and which of the
    installed skills' classes read it. Never the value."""
    path = str(resolution.secret_resolver(root=ROOT))
    if not os.path.isfile(path):
        return []
    resolver = _load("workbench_secret_resolver", path)
    # The core's registry holds the providers' credentials; each adapter registers its own.
    for manifest in sorted(glob.glob(os.path.join(ADAPTERS, "*", "adapter.json"))):
        try:
            resolver.register_file(manifest)
        except ValueError as e:
            print(f"warning: {e}", file=sys.stderr)
    rows = []
    for row in resolver.report():
        folders = {r.split("/")[1] for r in row["readers"] if r.startswith("providers/")}
        row["classes"] = sorted(c for c in classes if provider_folder(c) in folders)
        rows.append({k: row[k] for k in ("name", "found", "state", "source", "service", "backend", "also_mapped", "store", "detail", "classes",
                                         "readers", "set")})
    return rows


def installed_root(value):
    """The absolute root to check, or (None, the error): a folder that holds providers/."""
    if not value:
        return None, "--root is empty."
    root = os.path.abspath(os.path.expanduser(value))
    if not os.path.isdir(root):
        return None, f"the workbench root {root} is not a folder."
    if not os.path.isdir(os.path.join(root, "providers")):
        return None, f"the workbench root {root} holds no providers/ folder: the installer did not carry it, or the root is the wrong folder."
    return root, None


def main(argv):
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    if "--remove-old-images" in argv:
        return remove_old_images(argv)
    harness, as_json, strict = None, "--json" in argv, "--strict" in argv
    unattended, project, min_free, ack_lease = "--unattended" in argv, None, None, "--ack-lease" in argv
    root_arg = None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--root":
            if i + 1 >= len(argv):
                print("Error: --root needs a value.", file=sys.stderr)
                return 2
            root_arg = argv[i + 1]
            i += 2
            continue
        if a in ("--project", "--min-free-gib"):
            if i + 1 >= len(argv):
                print(f"Error: {a} needs a value.", file=sys.stderr)
                return 2
            if a == "--project":
                project = argv[i + 1]
            else:
                try:
                    min_free = float(argv[i + 1])
                except ValueError:
                    min_free = -1.0
                if min_free <= 0:
                    print("Error: --min-free-gib needs a number above 0.", file=sys.stderr)
                    return 2
            i += 2
            continue
        if a == "--harness":
            if i + 1 >= len(argv):
                print("Error: --harness needs a value, e.g. --harness claude-code", file=sys.stderr)
                return 2
            harness = argv[i + 1]
            i += 2
            continue
        if a not in ("--json", "--strict", "--unattended", "--ack-lease"):
            print(f"Error: unknown option {a!r}. See --help.", file=sys.stderr)
            return 2
        i += 1
    if harness and (not NAME_RE.fullmatch(harness) or not os.path.isdir(os.path.join(ADAPTERS, harness))):
        print(f"Error: adapter {harness!r} not found under adapters/.", file=sys.stderr)
        return 2

    root = ROOT
    variable = os.environ.get("WORKBENCH_ROOT")
    if root_arg is None and variable and not os.path.isabs(os.path.expanduser(variable)):
        # providers/resolve.py refuses it, so a skill would find no provider.
        print(f"Error: WORKBENCH_ROOT must be an absolute path, not {variable!r}.", file=sys.stderr)
        return 2
    wanted = root_arg if root_arg is not None else variable or None
    if wanted is not None:
        root, error = installed_root(wanted)
        if error:
            print(f"Error: {error}", file=sys.stderr)
            return 2
    if ack_lease and not (unattended and project):
        print("Error: --ack-lease goes with --unattended and --project <dir>.", file=sys.stderr)
        return 2
    connectors = load_connectors(harness)
    report, missing = {}, 0
    for cls, skills in sorted((collect_requires() if root == ROOT else collect_requires(root)).items()):
        if cls in connectors:
            status, detail = "connector", connectors[cls]
        else:
            status, detail = check_class(cls, root)
        if status in ("missing", "unknown"):
            missing += 1
        report[cls] = {"status": status, "detail": detail, "skills": skills}

    image = image_state()
    setup = image_setup(image)
    if setup:
        image = {**image, "setup": setup}
    listing = listing_report(harness, project)
    secrets = secrets_report(report)
    secrets_missing = [s["name"] for s in secrets if not s["found"] and s["state"] == "missing"]
    secrets_locked = [s["name"] for s in secrets if s["state"] in ("locked", "unsafe")]
    checks = None
    if unattended:
        import doctor_ops
        if ack_lease:
            try:
                acknowledged = doctor_ops.ack_lease(load_project_config(project)["data_dir"])
            except (OSError, ValueError) as e:
                print(f"Error: --ack-lease could not read the project: {e}", file=sys.stderr)
                return 2
            print("lease takeover acknowledged" if acknowledged else "no lease takeover was recorded", file=sys.stderr)
        checks = doctor_ops.run_all(project=project, min_free_gib=min_free or doctor_ops.MIN_FREE_GIB, image=image,
                                    probe=store_probe, load_config=load_project_config, manager_probe=manager_probe, families=image_families(), box=container_box())
    if as_json:
        out = {"harness": harness, "workbench_root": root, "classes": report, "missing": missing, "image": image, "listing": listing, "secrets": secrets}
        if checks is not None:
            out["unattended"] = checks
        print(json.dumps(out, indent=2))
    else:
        for cls, r in report.items():
            print(f"{r['status']:<9} {cls:<28} {r['detail']}  <- {', '.join(r['skills'])}", file=sys.stderr)
        shown = IMAGE_STATES[image["state"]] + ("" if image["state"] == "published-not-pulled" else f" ({image['detail']})")
        print(f"{'image':<9} {'eval image':<28} {shown}", file=sys.stderr)
        if setup:
            print(f"{'':<9} {'':<28} setup: {setup}", file=sys.stderr)
        for name, found in listing.items():
            print(f"{found['state']:<9} {'skill list: ' + name:<28} {found['detail']}", file=sys.stderr)
            more = ([("fix", found["fix"])] if found.get("fix") else []) + [("note", n) for n in found.get("notes", [])]
            for label, text in more:
                print(f"{'':<9} {'':<28} {label}: {text}", file=sys.stderr)
        for sec in secrets:
            if sec["found"]:
                state = f"found     {sec['name']:<28} {sec['source']}{' (' + sec['service'] + ')' if sec['service'] else ''}"
                if sec.get("also_mapped"):
                    state += "; mapped in the password manager, not asked: found earlier"
            elif sec["state"] == "locked":
                # the sentence of the backend that failed (the OS secret store or the password manager), from the resolver's own Lookup
                state = f"locked    {sec['name']:<28} {sec['detail'] or 'the secret store is locked or unavailable: unlock it (it may hold this secret)'}"
            elif sec["state"] == "unsafe":
                state = f"unsafe    {sec['name']:<28} {sec['detail']}"
            else:
                state = f"missing   {sec['name']:<28} set it: {sec['set']}"
            print(f"{state}  <- {', '.join(sec['classes'] or sec['readers'])}", file=sys.stderr)
        if checks is not None:
            for name in ("linger", "sources_access", "disk", "proxy_logs", "lease", "delivery", "secret_store", "password_manager", "images", "project"):
                c = checks[name]
                print(f"{c['status']:<10} {name:<28} {c['detail']}", file=sys.stderr)
                if c.get("fix") and (c["status"] in ("warn", "unverified") or name == "images"):
                    print(f"{'':<10} {'':<28} fix: {c['fix']}", file=sys.stderr)
        summary = {"harness": harness, "workbench_root": root, "classes": len(report), "missing": missing, "image": image["state"],
                   "listing": {name: found["state"] for name, found in listing.items()},
                   "secrets_missing": secrets_missing, "secrets_locked": secrets_locked}
        if checks is not None:
            summary["unattended_warnings"] = sorted(n for n, c in checks.items() if c["status"] == "warn")
        print(json.dumps(summary))
    warned = bool(checks) and any(c["status"] == "warn" for c in checks.values())
    return 1 if (strict and (missing or warned)) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
