#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""What the two network-free shells of the operations layer share: the local service (runtime/service.py) and the MCP
mode (runtime/mcp.py). One source for the pieces both used to carry as copies, and nothing else:

  - project_id, projects_of: the id a project has in a URL or a tool argument, and the project list read at start;
  - STATUS_OF_CODE, status_of: the one mapping of an OpsError code to the status and the word a shell answers with;
  - EXPOSED_KINDS: the argument kinds of a row of the table that a shell can carry in JSON;
  - Jobs: the job registry (start, poll, keep, end the runs) and the project list of the `projects` answer;
  - Readers: each project read in a thread of its own, so that a store that does not answer holds nobody else;
  - Busy, Stopping: what a start of a job raises, for a shell to turn into its own answer.

It holds no rule about the work (which words a decision takes, what a state leads to, which channel may approve an
effect are the operations layer's and the store's), no request rule of a shell (the service's Host, Origin and token
checks, the MCP mode's channel) and reads no project file. It imports nothing of the runtime but two modules,
error_place.py, a leaf whose two names the shells that write a log read from here (`trail`, `quiet`), and known_projects.py (the ids of the projects read well):
the operations object a shell works with (the module ops, or a stand-in) is given to it, and the layer map lets a shell
import ops.py and this module only. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import datetime
import functools
import hashlib
import os
import sys
import threading
import time

import known_projects  # (a leaf: which folders were read well before)
from error_place import quiet, trail  # noqa: F401  (a leaf; the shells read both from here)

JOBS_KEPT = 200                                           # finished jobs kept in memory
STOP_WAIT = 120.0                                         # seconds the shutdown waits for the threads of the jobs
EXPOSED_KINDS = ("int", "str", "text", "flag", "choice", "list")  # the argument kinds a route or a tool can carry in JSON
INTERNAL = "internal error"                               # what a job's failure shows when it is not the operation's own
STATUS_OF_CODE = {1: (409, "refused"), 2: (400, "usage"), 3: (412, "not_configured")}
JOB_FIELDS = ("job", "op", "project", "state", "result", "error", "started_at", "ended_at")


class Busy(Exception):
    """A job that calls a model is already running for the project."""


ALONE_BUSY = "A search or a download is already running here. Wait for it to end, then try again."


class Stopping(Exception):
    """The shell is stopping: no job starts."""


def project_id(path: str) -> str:
    """The id a project has in a URL or a tool argument: the first 12 hexadecimal characters of the sha256 of its real
    path. A path never appears in either."""
    return hashlib.sha256(os.path.realpath(path).encode("utf-8")).hexdigest()[:12]


def status_of(error) -> tuple:
    """(status, word) of an exception of the operations layer: its code, as the shells map it; any other is
    (500, "internal")."""
    return STATUS_OF_CODE.get(getattr(error, "code", None), (500, "internal"))


def projects_of(paths, ops_module, log=None, state_dir=None) -> list:
    """[{"id", "name", "path", "data_dir"}] for the project folders, each read once with the `config` operation (an unaccepted configuration is not a refusal).
    A project that cannot be read is damaged, and is in the list with `unread` (the error) and no data_dir, when a fact says that it is a project: its folder holds a
    settings file (whatever is wrong with it), or a shell read it well before (known_projects). Any other path is no project, such as a mistyped one: the operations
    layer's OpsError is raised, and so is a store no provider serves (no project's own fault). The error's words decide nothing. `state_dir` is the state folder the shell was given (None: the common one)."""
    log = log or default_log
    out, seen, known = [], set(), None
    for given in paths:
        path = os.path.abspath(given)
        ident = project_id(path)
        if ident in seen:
            continue
        seen.add(ident)
        entry = {"id": ident, "name": os.path.basename(os.path.realpath(path)) or path, "path": path, "data_dir": None}
        try:
            entry["data_dir"] = ops_module.config(path).get("data_dir")
        except Exception as e:
            if known is None:
                known = known_projects.read(log, state_dir)
            if getattr(e, "of_platform", False) or not (_has_settings(path, ops_module) or ident in known):
                raise
            entry["unread"] = e
        out.append(entry)
    known_projects.add([p["id"] for p in out if "unread" not in p], log, state_dir)
    return out


def _has_settings(path: str, ops_module) -> bool:
    """Whether the folder has something at the place of the settings file: a file, a folder or a link that leads nowhere."""
    place = getattr(getattr(ops_module, "project_config", None), "path", None)
    return bool(place) and os.path.lexists(place(path))


def problem_of(error: Exception, folder: str, ops_error) -> str:
    """Why a project cannot be read, a word of UNREAD, by the error's class and marks and by whether the folder is there. `ops_error` is the operations layer's OpsError."""
    refusal = isinstance(error, ops_error)
    of_store, code = getattr(error, "of_store", False), getattr(error, "code", None)
    of_database = any(kind.__module__ == "sqlite3" for kind in type(error).__mro__)      # the kit opens no database and imports none
    if not os.path.isdir(folder):
        return "folder"
    if of_database and type(error).__name__ == "OperationalError" and "is locked" in str(error):
        return "busy"
    if (getattr(error, "of_platform", False) or (of_store and code == 1)      # code 1 of a store that opens: a newer version made it
            or not (refusal or of_database or isinstance(error, OSError) or type(error).__name__ in DAMAGED_ROW)):
        return "fault"
    return "settings" if refusal and code == 3 and not of_store else "store"


CHECKOUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # for the absolute command a damaged project's hint gives
# What a hint says of a project whose damage no command would explain (the terminal would end in a traceback), by its `problem`.
BROKEN = {"store": "its saved work cannot be read", "busy": "it is busy and did not answer", "fault": "something went wrong while reading it"}
# What the list of projects says of one that cannot be read, by its `problem`.
UNREAD = {
    "folder": "The folder of this project was not found. It may have been moved, renamed or deleted.",
    "settings": "The settings of this project cannot be read. Nothing new starts in it until they are corrected.",
    "store": "The saved work of this project cannot be read. Work in it may not start until this is fixed.",
    "busy": "This project is busy and did not answer. Try again in a moment.",
    "fault": "Something went wrong while reading this project. Try again in a moment. If it stays, openhora needs to be restarted.",
}
# What the store's code raises for a row it cannot read (the JSON of a column): damaged saved work, though no class of SQLite's. A plain ValueError is not one.
DAMAGED_ROW = ("JSONDecodeError", "UnicodeDecodeError", "RecursionError")


def default_log(line: str) -> None:
    print(line, file=sys.stderr, flush=True)


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


LIST_WAIT = 2.0        # seconds the list of projects waits for a project that does not answer (a locked store holds its own reader for the store's 10 s)
NEXT_READ = 0.05       # seconds a read is waited for before the next project's begins beside it
SIGNAL_WAIT = 0.5      # the same for the change signal, which is asked again a second later
OLD_AFTER = 30.0       # seconds a read may run before the answer of the read before it is no longer given, whatever holds it


class Readers:
    """One read at a time of each project, in a thread of its own: a store that does not answer keeps its own reader waiting and nobody else. The store's wait is not
    shortened, so a store that is only slow is never called busy: it is late, and until its read ends the last answer stands."""

    def __init__(self, log):
        self.log = log
        self.moved = threading.Condition()
        self.of = {}      # key -> {"begun", "ended", "wanted" (numbers of reads), "since" (when the last one began), "running", "answer" (of the last read that ended)}

    def ask(self, reads: dict, wait: float, late: set | None = None) -> dict:
        """{key: answer} of `reads` {key: a function that returns the answer and never raises}. Each answer is of a read that BEGAN after this call, so it holds what was
        written before it; a read that does not end in `wait` seconds leaves the last answer, whose key is put in `late`, or None when there is none yet or the read has run
        over OLD_AFTER seconds."""
        until, mine = time.monotonic() + wait, {}
        pace = min(NEXT_READ, wait / (2 * max(1, len(reads))))      # the paces together take at most half of the wait
        with self.moved:
            for key, read in reads.items():
                one = self.of.setdefault(key, {"begun": 0, "ended": 0, "wanted": 0, "since": 0.0, "running": False, "answer": None})
                mine[key] = one["wanted"] = one["begun"] + 1
                if not one["running"]:
                    threading.Thread(target=self._read, args=(one, read), daemon=True).start()
                    one["running"] = True
                self.moved.wait_for(lambda: one["ended"] >= mine[key], pace)      # one after the other while they are quick: side by side, threads that work slow each other
            self.moved.wait_for(lambda: all(self.of[key]["ended"] >= number for key, number in mine.items()), max(0.0, until - time.monotonic()))
            out, now_ = {}, time.monotonic()
            for key in reads:
                one = self.of[key]
                out[key] = one["answer"]
                if one["ended"] < mine[key]:
                    if one["begun"] > one["ended"] and now_ - one["since"] > OLD_AFTER:
                        out[key] = None
                    elif out[key] is not None and late is not None:
                        late.add(key)
            return out

    def _read(self, one: dict, read) -> None:
        while True:
            with self.moved:
                if one["begun"] >= one["wanted"]:
                    one["running"] = False
                    return
                one["begun"] += 1
                one["since"] = time.monotonic()
            try:
                answer = read()
            except BaseException as e:      # `read` answers its own failures: this is a fault. Whatever it is, the read ends: else the project is never read again
                answer = None
                try:
                    self.log(f"a read failed: {trail(e)}")
                except Exception:      # a log that fails (a full disk) ends no reader
                    pass
            with self.moved:
                one.update(ended=one["begun"], answer=answer)
                self.moved.notify_all()


class PressRefused(Exception):
    """A press id that was used for something else, or that the asker was told had started nothing."""


PRESS_USED = "that press was already used for something else: press the button again"
ONCE_KEPT = 256      # press ids of the calls that are no job, the oldest forgotten first
PRESS_ASKED = "the page was told that this press started nothing, so it does not start now: press the button again"


class Jobs:
    """What a shell is served from, in the part both shells share: the operations object (the module ops, or a
    stand-in), the projects, the log, and the jobs. A shell subclasses it and adds its own state."""

    def __init__(self, ops_module, projects, log=None):
        self.ops = ops_module
        self.projects = [dict(p) for p in projects]
        self.by_id = {p["id"]: p for p in self.projects}
        self.log = log or default_log
        self.lock = threading.Lock()
        self.jobs = {}
        self.holds = {}      # (project, *hold) of the running job that holds it
        self.presses = {}    # (project, press id) -> (job number, op, fingerprint of the arguments); (None, None, None) once asked and not known
        self.said = {}       # (project, press id) -> {"words", "lock", "answer"} of a call that is no job (`once`)
        self.counter = 0
        self.exclusive = {}      # project id -> what holds the project's model slot
        self.threads = []
        self.stopping = threading.Event()
        self.readers = Readers(self.log)
        self.unread = {}         # a project id, or ("version", id) -> what the log last said of a read of it that failed

    def running(self, project: str, ignoring=()) -> bool:
        """True when a job of the project is running; the jobs of the operations named in `ignoring` do not count."""
        with self.lock:
            return any(j["state"] == "running" and j["project"] == project and j["op"] not in ignoring
                       for j in self.jobs.values())

    def public(self, job: dict) -> dict:
        """A job as a shell shows it. The caller holds the lock when the job may still change."""
        return {key: job[key] for key in JOB_FIELDS}

    def start_job(self, project: str, op: str, call, queues: bool = False, slot=None, hold=None, press=None) -> tuple:
        """Start an operation that calls a model or a platform in a thread and return (the job, its thread, its public
        form as it was before the thread started). `project` is the project's id, `op` the verb of its row, `call` a
        function with no argument that makes the one call. An operation whose row says it calls a model (`model` not
        false) takes the project's model slot: Busy when another job or the dispatch loop holds it. With `queues` (the
        row's key: the operation queues its call while the router answers another request) a held slot is not a refusal:
        the job starts without the slot, and the operation itself finds the route lock held and queues the call. A row
        with `exclusive` false (dispatch, run-task) takes no slot. `slot=False` (S41-11, the decide leg of a line) takes no slot whatever the row says: the job is still listed and still a job,
        but it is not the planning agent's turn; `None` keeps the row's rule. `hold` (the row's `alone` key and what it is about, such as ("media-set", 7)): one job of the
        project at a time holds it, and a second one is Busy until the first ended. `press` (the id the page made for one press, and a fingerprint of the arguments): the
        same press with the same operation and arguments starts nothing and answers the job it started (the thread is None); any other use of the id is PressRefused.
        Stopping when the shell is shutting down."""
        row = self.ops.operations.by_name(op)
        exclusive = bool(row.get("exclusive", bool(row["model"]))) and slot is not False
        with self.lock:
            if self.stopping.is_set():
                raise Stopping()
            if press is not None:
                seen = self.presses.get((project, press[0]))
                if seen is not None:
                    if seen[0] is None:
                        raise PressRefused(PRESS_ASKED)
                    if seen[1:] != (op, press[1]):
                        raise PressRefused(PRESS_USED)
                    job = self.jobs[seen[0]]
                    return job, None, self.public(job)
            key = None if hold is None else (project,) + tuple(hold)
            if key in self.holds:
                raise Busy(ALONE_BUSY)
            if exclusive and project in self.exclusive:
                if not queues:
                    raise Busy(f"{self.exclusive[project]} is running for this project: a second one starts when it ends")
                exclusive = False
            self.counter += 1
            job = {"job": self.counter, "op": op, "project": project, "state": "running", "result": None,
                   "error": None, "started_at": now(), "ended_at": None}
            self.jobs[job["job"]] = job
            if exclusive:
                self.exclusive[project] = f"job {job['job']}"
            if key is not None:
                self.holds[key] = job["job"]
            if press is not None:
                self.presses[(project, press[0])] = (job["job"], op, press[1])
            thread = threading.Thread(target=self._run_job, args=(job, call, exclusive, key), daemon=True)
            self.threads = [t for t in self.threads if t.is_alive()] + [thread]
            shown = self.public(job)
        try:
            thread.start()
        except BaseException:      # a thread that cannot start (no resources) leaves no job and no held slot behind
            with self.lock:
                self.jobs.pop(job["job"], None)
                if exclusive and self.exclusive.get(project) == f"job {job['job']}":
                    del self.exclusive[project]
                self.holds.pop(key, None)
                if press is not None:
                    self.presses.pop((project, press[0]), None)
                self.threads = [t for t in self.threads if t is not thread]
            raise
        return job, thread, shown

    def pressed(self, project: str, press: str):
        """The public form of the job that the press id started in this project, or None. A None is remembered, so that a request still on its way when the page asked
        starts nothing afterwards: what the page was told stays true."""
        with self.lock:
            seen = self.presses.setdefault((project, press), (None, None, None))
            if seen[0] is not None:
                return self.public(self.jobs[seen[0]])
            unknown = [k for k, v in self.presses.items() if v[0] is None]
            for k in unknown[:-JOBS_KEPT]:
                del self.presses[k]
            return None

    def once(self, project: str, press: str, words: str, call, still):
        """The answer of a call that is no job, made once for one press id: the same press with the same words waits for the first call and gets its answer while
        `still(answer)` says that what it made stands; then the press is a new one and its answer is kept in the place of the old. The same press with other words
        is PressRefused; a call or a `still` that raised keeps nothing new. The check and the call are one step. Kept while the service runs."""
        with self.lock:
            seen = self.said.setdefault((project, press), {"words": words, "lock": threading.Lock()})
            while len(self.said) > ONCE_KEPT:
                del self.said[next(iter(self.said))]
        if seen["words"] != words:
            raise PressRefused(PRESS_USED)
        with seen["lock"]:
            if "answer" not in seen or not still(seen["answer"]):
                seen["answer"] = call()
            return seen["answer"]

    def job_shown(self, number: int):
        """The public form of the job with this number, or None."""
        with self.lock:
            job = self.jobs.get(number)
            return self.public(job) if job else None

    def _run_job(self, job: dict, call, exclusive: bool, key=None) -> None:
        result, error, state = None, None, "done"
        try:
            result = call()
        except BaseException as e:  # a job never takes the shell down and never ends holding its slot: however it ends, the failure is the job's
            state = "failed"
            error = {"error": "internal", "message": INTERNAL, "status": 500}
            try:
                if isinstance(e, self.ops.OpsError):
                    status, word = status_of(e)
                    if type(e).__name__ == "RunBusy":      # the router is answering another request (a line refused inside its job, as one from the LAN page is): the page's busy notice, as for the 409 of the post
                        word = "busy"
                    error = {"error": word, "message": str(e) if word != "internal" else INTERNAL, "status": status}
                    if word != "internal" and getattr(e, "next", None):
                        error["next"] = e.next
                else:
                    self.log(f"job {job['job']} ({job['op']}) failed: {trail(e)}")
            except BaseException:  # whatever saying it or the log do, the job ends below
                pass
        with self.lock:
            job.update(state=state, result=result, error=error, ended_at=now())
            if exclusive and self.exclusive.get(job["project"]) == f"job {job['job']}":
                del self.exclusive[job["project"]]
            self.holds.pop(key, None)
            finished = [n for n, j in self.jobs.items() if j["state"] != "running"]
            for n in finished[:-JOBS_KEPT]:
                del self.jobs[n]
            self.presses = {k: v for k, v in self.presses.items() if v[0] is None or v[0] in self.jobs}      # a press is kept as long as its job
        self.job_ended(job)

    def job_ended(self, job: dict) -> None:
        """Called by the job's thread when the job ended and its slot is free, outside the lock. A shell overrides it (the messaging bridge starts the
        next waiting line there); an exception it raises ends the thread, so an override handles its own."""

    def end_runs(self, threads=(), wait: float = STOP_WAIT) -> int:
        """End the runs this process started and wait for the threads that held them (the jobs' and the `threads`
        given); the number still alive after `wait` seconds. ops.stop_runs is called at least once and is waited for;
        it is called again while a thread lives, because a job that was starting its run when the first call ended may
        have begun one."""
        deadline = time.monotonic() + wait
        while True:
            try:
                self.ops.stop_runs()
            except Exception as e:
                self.log(f"stop_runs failed: {trail(e)}")
            with self.lock:
                alive = [t for t in list(threads) + self.threads
                         if t.is_alive() and t is not threading.current_thread()]
            if not alive or time.monotonic() > deadline:
                return len(alive)
            for thread in alive:
                thread.join(0.5)

    def _settings(self, path: str) -> dict:
        """The settings of one project as they are now: the light read of the operations layer (ops_reads.settings), or `config` where a stand-in has none."""
        light = getattr(getattr(self.ops, "ops_reads", None), "settings", None)
        return light(path) if light else self.ops.config(path)

    def _unread(self, entry: dict, error: Exception) -> None:
        """Mark a project of the list that could not be read: `problem`, a word of UNREAD, and that word's sentence, never the error's own message, which can
        quote a path, a value of the settings or a row. It is listed as not accepted, so nothing else of it is asked. The log gets the error's place, once while it repeats."""
        word = problem_of(error, entry["folder"], self.ops.OpsError)
        entry.update(config={"accepted": False}, problem=word, message=UNREAD[word])
        self.say_broken(entry["id"], word, error)

    def say_broken(self, project: str, word: str, error: Exception) -> None:
        self.say_once(project, f"project {project} cannot be read ({word}): {trail(error)}", (word, type(error).__name__))

    def say_damaged(self, found: list, bridge: bool = False) -> None:
        """At the start: for each project of `projects_of` that is damaged, the line of its error and a hint. The hint is the terminal's command that says why, when
        that command answers with a sentence; else one sentence of what is broken. `bridge`: the messaging bridge, which lists nothing and which a store can still end."""
        damaged = sum("unread" in p for p in found)
        others = "" if damaged == len(found) else ", and the other projects work" if damaged == 1 else ", and the projects that can be read work"
        for project in found:
            if "unread" not in project:
                continue
            error = project["unread"]
            word = problem_of(error, project["path"], self.ops.OpsError)
            self.say_broken(project["id"], word, error)
            name, marked = project["name"], "is left aside until it can be read" if bridge else "is listed and marked"
            if word in ("folder", "settings") or (word == "fault" and isinstance(error, self.ops.OpsError)):
                why = self.ops.operations.command_line("config", project["path"], checkout=CHECKOUT, uv=False)      # config reads no secret
                self.log(f"{name} {marked}{others}; to see why: {why}")
            elif bridge:
                self.log(f"{name} cannot be used: {BROKEN[word]}. While this lasts the bridge may stop: correct it, then start the bridge again.")
            else:
                self.log(f"{name} {marked}{others}: {BROKEN[word]}; it comes back by itself when it can be read again.")

    def say_once(self, key, line: str, what=None) -> None:
        """Log `line` unless `what` (by default the line) is the last thing said of `key`. Whoever reads `key` well again takes it out of `unread`."""
        what = what or line
        if self.unread.get(key) != what:
            self.unread[key] = what
            self.log(line)

    def projects_list(self, more=None) -> dict:
        """{"projects": [...]}: each project with its `folder` (the absolute path the shell was given, which is the word
        a `--project` takes: the page writes the restart line with it), its configuration's hash and whether it was
        accepted, and, when it was, the number of pending decisions, the tasks that run (`running_tasks`, their ids;
        `running_task` is the oldest, kept for a page that reads one) and the request a router run holds (`routing_request`, from `routing` of each request of `status`; null when none). A project whose
        configuration is not accepted (or cannot be read) is listed with accepted false, the operation's refusal as
        `message` and no counts: never refused. A project that cannot be read at all is listed too, marked (_unread), and the others are whole.
        `more(found)`, when given, adds keys to a project whose settings were read, from the same read. The projects are read side by side; one that does not answer
        within LIST_WAIT is listed as it was last read, with `late` true, while its read goes on (Readers); no other entry has that key."""
        older = set()
        found = self.readers.ask({("list", p["id"]): functools.partial(self._listed, p, more) for p in self.projects}, LIST_WAIT, older)
        out = []
        for project in self.projects:
            key = ("list", project["id"])
            if found[key] is None:      # nothing can be said of it: it is busy, never whole
                out.append({**self._entry(project), "problem": "busy", "message": UNREAD["busy"]})
            else:
                out.append({**found[key], "late": True} if key in older else found[key])
        return {"projects": out}

    @staticmethod
    def _entry(project: dict) -> dict:
        return {"id": project["id"], "name": project["name"], "folder": project["path"], "config": {"accepted": False}}

    def _listed(self, project: dict, more) -> dict:
        """The entry of one project (projects_list), read now. It never raises: an error past the reads marks this project too, so that no reader is left with no answer,
        which would say busy."""
        try:
            return self._read_entry(project, more)
        except Exception as e:
            entry = self._entry(project)
            self._unread(entry, e)
            return entry

    def _read_entry(self, project: dict, more) -> dict:
        entry = self._entry(project)
        try:
            found = self._settings(project["path"])
        except Exception as e:
            self._unread(entry, e)
            return entry
        entry["config"] = {"sha256": found["sha256"], "accepted": bool(found["accepted"])}
        try:
            state = self.ops.status(project["path"])
        except Exception as e:
            if type(e).__name__ != "NotAccepted":
                self._unread(entry, e)
                return entry
            entry["message"] = str(e)
        else:
            entry["open_pending"] = len(state["pending"])
            entry["running_tasks"] = sorted(t["id"] for r in state["requests"] for t in r["tasks"] if t["state"] == "running")
            entry["running_task"] = entry["running_tasks"][0] if entry["running_tasks"] else None
            entry["routing_request"] = next((r["id"] for r in state["requests"] if r.get("routing")), None)
        if more:
            entry.update(more(found))
        self.unread.pop(project["id"], None)
        return entry
