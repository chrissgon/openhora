"""What the service passes to the runner: the arguments of the job's unit, read from the plist or the service file."""
import os
import plistlib
import shlex
from pathlib import Path

PREFIX = "dev.openhora.scheduler."


def unit_file(env, job_id) -> Path:
    if "SCHEDULER_AGENTS_DIR" in env:
        return Path(env["SCHEDULER_AGENTS_DIR"]) / f"{PREFIX}{job_id}.plist"
    return Path(env["SCHEDULER_UNITS_DIR"]) / f"{PREFIX}{job_id}.service"


def launch_arguments(env, job_id) -> list:
    """The whole argument list of the job's unit: interpreter, -I, -S, -c, the launch check, the runner's hash, the
    service manager, the runner copy, run, --id, <id>, --approved, <digest>."""
    path = unit_file(env, job_id)
    if path.suffix == ".plist":
        return plistlib.loads(path.read_bytes())["ProgramArguments"]
    (line,) = [x for x in path.read_text().splitlines() if x.startswith("ExecStart=")]
    items = [x.replace("$$", "$").replace("%%", "%") for x in shlex.split(line[len("ExecStart="):])]
    if "-c" in items:  # the program's newlines are written as the C escape \n; it holds no backslash of its own
        program = items.index("-c") + 1
        items[program] = items[program].replace("\\n", "\n")
    return items


def runner_arguments(args) -> list:
    """What the runner itself is given: from "run" on."""
    return args[args.index("run"):]


def runner_copy(args) -> str:
    """The runner copy the unit names: the argument before "run"."""
    return args[args.index("run") - 1]


def with_runner_copy(args, path) -> list:
    """args with another path where the runner copy is."""
    at = args.index("run") - 1
    return args[:at] + [str(path)] + args[at + 1:]


def as_launched(args, env=None) -> list:
    """`run --id <id>` as the service calls it: with the --approved of the unit file while that file exists.
    Any other command line, and one that gives --approved itself, is returned as it is."""
    env, args = os.environ if env is None else env, list(args)
    if args[:2] != ["run", "--id"] or "--approved" in args or not unit_file(env, args[2]).exists():
        return args
    launched = launch_arguments(env, args[2])
    return args + launched[launched.index("--approved"):] if "--approved" in launched else args
