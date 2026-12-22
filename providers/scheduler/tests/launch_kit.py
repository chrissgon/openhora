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
    """The whole argument list of the job's unit: interpreter, runner copy, run, --id, <id>, --approved, <digest>."""
    path = unit_file(env, job_id)
    if path.suffix == ".plist":
        return plistlib.loads(path.read_bytes())["ProgramArguments"]
    (line,) = [x for x in path.read_text().splitlines() if x.startswith("ExecStart=")]
    return [x.replace("$$", "$").replace("%%", "%") for x in shlex.split(line[len("ExecStart="):])]


def as_launched(args, env=None) -> list:
    """`run --id <id>` as the service calls it: with the --approved of the unit file while that file exists.
    Any other command line, and one that gives --approved itself, is returned as it is."""
    env, args = os.environ if env is None else env, list(args)
    if args[:2] != ["run", "--id"] or "--approved" in args or not unit_file(env, args[2]).exists():
        return args
    launched = launch_arguments(env, args[2])
    return args + launched[launched.index("--approved"):] if "--approved" in launched else args
