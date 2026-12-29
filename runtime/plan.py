#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The plan of a request: the tasks code builds from a route, which the person approves before any task exists.

The planning agent creates no task (limit L19): the router returns a route, or the person names a flow, and this
module turns it into the tasks of a plan, from the flow file (runtime/flow_files.py) or, for a route to one skill, a
plan of one task. The plan is shown to the person as a pending decision of kind `plan`; its tasks are created only
when the person approves it (runtime/ops.py, approve), and only the approved tasks, by their hash.

Functions:
  pack_skills(project_cfg, root)            the names of the skills in scope: the union of the packs of the enabled
                                            area agents of the project's configuration, else the pack `default`
  from_flow(flow, root, pack)               the tasks of a loaded flow file, as plan tasks
  from_skill(skill, title, root)            a plan of one task, with an empty text: its prompt is the plain request
  plan_hash(tasks)                          the sha256 of the tasks, the hash the person approves
  title_of(text, title=None)                the title of a request: the one given, else the first sentence of the
                                            text when it fits TITLE_CHARS, else the first line cut at a word
  request_title(row)                        the title shown for a request row of the store, whatever rule made its
                                            stored title (the plan's first line and the rows of `status` use it)
  scope_refusal(flow, outside, root)        the sentence of a flow whose skills no enabled area agent has
  build(request, tasks, route, source, limits, past, flow=None, deliveries=None, unrouted=None, project_language=None)
                                            the title, the body and the payload of the plan; its text has one line "Language:
                                            ..." (runtime/language.py) and its payload the project's `project_language`

Stage 6 (several deliveries, the brief, sub-tasks):
  split(text)                               {"preamble", "items"}: the lines of a request that start with "- " are its
                                            deliveries (fewer than two: one delivery, the whole text); at most
                                            MAX_DELIVERIES, each costs one run of the router
  resolve_pack(pack, root)                  the skills of one pack, by scripts/select_skills.py
  agent_skills(project_cfg, root)           {"<agent>": [skills of its pack]} for every enabled area agent
  agent_of(skill, agent_skills)             the one enabled agent other than planning whose pack holds the skill (the
                                            planning agent when only its pack does); none or several: ValueError
  owner_of(path, root)                      the skill whose declared outputs hold path, or None
  delivery_tasks(route, k, flows, root, pack, prefix)   the tasks of one routed delivery
  agent_for(task, agent_skills, *, imported) the agent that owns a task; an imported skill's: imported_owner (I2b: the person's `agent`,
                                            else the agent that covers the area of its name's prefix, else planning)
  combine(request, routed, flows, agent_skills, root, *, pack, limits, past, imported)   one plan from the routes of the
                                            deliveries, in the order listed: {"plan": build() or None, "tasks",
                                            "deliveries", "unrouted"}
  backlog_tasks(backlog_path, root=None)    the product backlog's `todo` tasks as proposed sub-tasks, each read by one
                                            run of the sub-task skill's script task.py (runtime/isolated.py: an
                                            isolated subprocess, never loaded into this process)
  subtasks(limits, existing_count, proposed, known=())   {"create", "ask"}: what the approved plan's limits cover

Derived waits (A-29: the runtime knows by itself which task waits for which, from the artifact contract):
  skill_facts(root)                         {skill: {"inputs", "outputs", "required"}} of every skill folder: the
                                            frontmatter lists, and the inputs whose row of the skill's inputs table says
                                            Required: yes (flow_files.required_inputs)
  owners_of(index, path)                    the skills whose declared outputs are path (placeholders read as wildcards)
  same_artifact(input, output)              the one matching owners_of and the order of the deliveries use
  derive(nodes, facts, exists, ...)         {"waits", "missing", "cycles"}: for each task not yet started, the open task of
                                            another request that writes an input the project does not have yet; the
                                            required inputs nothing writes; the waits left out because they would wait
                                            in a circle. Pure: the project is read through the exists function it is given
  wait_lines(waits, missing, cycles, titles)   the lines a plan's body adds for them

A plan task is {"key", "skill", "title", "text", "depends_on": [keys], "milestone", "mandatory_milestone", "web"}:
A task that runs a skill carries "language" when the person asked for one (the request's, or the router's proposal the
person sees on the plan card): absent when none was asked, so the plan hash covers what was asked and a plan with no request
for a language hashes as it did before. milestone is true when the flow file says so or the skill's runtime manifest makes it a mandatory milestone; web is
whether the skill requires the web (and the run has it): a task with "web_off" true, which a flow's "web": false makes, is a
skill that requires the web run without it. A task of a flow may carry "sources" (flow_files.sources_of), and "max_cost_usd" and "timeout_seconds" (R24: its own spend and time limits). No cost in money is written: the estimate counts runs.

Usage (a library; the shell is runtime/cli.py, verbs route, approve, reject): python3 runtime/plan.py --help

Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
import re
import subprocess
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import autonomy  # noqa: E402  (the same folder)
import flow_files  # noqa: E402  (the one reader of a skill's Required column: what scripts/validate.py reads)
import isolated  # noqa: E402
import language  # noqa: E402  (the same folder: the requested language of a task and the plan's language line)
import manifest  # noqa: E402
import phrases  # noqa: E402
import project_config  # noqa: E402  (its resolver: providers/resolve.py, which reads what a script that broke printed)
import roles  # noqa: E402
import skill_meta  # noqa: E402
import steps  # noqa: E402  (the step engine's registry: the kinds a plan task may name, and their footprints)

DEFAULT_PACK = "default"
CATCH_ALL_PACKS = ("default", "all")  # packs that hold nearly every skill: never the pack a refusal tells the person to add
PACKS_DIR = "packs"
TITLE_CHARS = 120                # the longest title a request gets from its text, the ellipsis included
SENTENCE_ENDS = (". ", "! ", "? ", "\n")
SELECT_TIMEOUT = 60
PLANNING = "planning"            # the planning agent: the entry of area_agents with this name (part 0, F.6)
HEADING = re.compile(r" {0,3}#{1,6}\s")      # a Markdown heading
FENCE = re.compile(r"\s*(`{3,}|~{3,})([^`]*)$")      # the line that opens or closes a block of code
MAX_DELIVERIES = 8               # each delivery costs one run of the router
BRIEF_SKILL = roles.load()["brief"]  # runtime/roles.json: a route to it plans one brief task, and the delivery is routed again after it
BRIEFS_DIR = "docs/workbench/briefs/"
BACKLOG = "docs/product/backlog.md"
# A required input whose absence stops no skill: every row that marks it `yes` says how to go on without it (what eng-implement
# detects from the manifest), so the refusal of its writer takes no delivery down and the plan says no missing input (#882).
DONE_WITHOUT = ("AGENTS.md",)
SUBTASK_SKILL = roles.load()["subtask"]  # runtime/roles.json: the one skill a sub-task runs in this stage (a product-backlog task)
SUBTASKS_PER_PLAN = 20
REPAIR_SKILL = roles.load()["repair"]      # it repairs what a review found (runtime/ops_send_back.py)
CODE_WRITERS = tuple(roles.load()["code_writers"])      # work a review can send back: a task of one of these before it
REPAIR_KEY = re.compile(r"(.+)-repair-([0-9]+)")      # the key of a repair: its review's key, then `-repair-<n>`
STEPS, ONE_GO = "steps", "one-go"      # the form of a large change the person may ask for (runtime/ops_plan_level.py)
# These two need to be told their work (a task, a plan, a finding), and a request in words tells it: a file that is not there stops neither.
# Nothing is said of any input of theirs: one that becomes required for another reason must be named here, or its absence is silent.
TOLD_BY_REQUEST = (SUBTASK_SKILL, roles.load()["review"])
DESIGN_SKILL = roles.load()["design"]  # runtime/roles.json: it designs from the code and the brief, which a run with the web never receives (L3)
DELIVERIES_FLOW = "deliveries"   # the flow label of a plan of several deliveries: no flow file has this name
RUNS_PER_TASK = 2
ESTIMATE_FORMULA = "2 runs per task"
BACKLOG_ID = re.compile(r"T-[a-z0-9]+-\d+")
BACKLOG_TASK_LINE = re.compile(r"^- (" + BACKLOG_ID.pattern + r"):", re.M)  # where the backlog defines a task
BACKLOG_TIMEOUT = 30   # seconds for one read of one task
BACKLOG_JOBS = 8       # the reads are independent: they run at the same time
CHECKOUT = os.path.dirname(HERE)
WAIT_INPUT = "input"             # a derived wait: a path another request's task writes
WAIT_AFTER = "after"             # the person's override: after request #n
PLACEHOLDER = re.compile(r"<[^<>/]*>")


class PlanError(Exception):
    """No plan can be built: a pack that does not resolve, a task whose skill is outside the pack."""


class PlanRefusal(ValueError):
    """A ValueError whose sentence this file wrote. A plain one (int(), a date) quotes the value it refused."""


class TooMany(PlanRefusal):
    """A request that lists more than MAX_DELIVERIES deliveries: each costs one run of the router. `listed` is how many."""

    def __init__(self, listed: int):
        super().__init__(phrases.en("REQUEST_LISTS_TOO_MANY").format(n=listed, limit=MAX_DELIVERIES))
        self.listed = listed


def why(error: Exception, place, *also) -> str:
    """Why no plan can be built, as it is recorded (RUN-OUT-2, #1416): the words of an error the platform wrote (the plan's, a flow's, a skill's, and the
    classes of `also`); any other error by `place(error)` (ops_core.place), never its message."""
    worded = (PlanError, PlanRefusal, flow_files.FlowError, flow_files.ClockError, skill_meta.SkillError, *also)
    return str(error) if isinstance(error, worded) else place(error)


def _last_line(done) -> str:
    """The last line a script of the checkout printed on standard error, else its exit code. A traceback's last line is its message, which can
    quote what the person wrote: it is read first, by its class and place (providers/resolve.py without_message, RUN-OUT-3)."""
    said = project_config.resolver(CHECKOUT).without_message(done.stderr)
    return (said.strip().splitlines() or [f"exit {done.returncode}"])[-1]


def pack_skills(project_cfg: dict, root: str) -> list:
    """The sorted names of the skills in scope. project_cfg is project_config.load() of the project (or its raw
    object). With `area_agents`, the union of the packs of the enabled entries, as runtime/autonomy.py reads them (an
    entry without `enabled` is enabled); without it, the pack `default`. A pack is resolved by
    scripts/select_skills.py of the workbench checkout."""
    raw = project_cfg.get("raw", project_cfg) if isinstance(project_cfg, dict) else {}
    if raw.get("area_agents") is None:
        return sorted(resolve_pack(DEFAULT_PACK, root))
    return sorted({name for names in agent_skills(project_cfg, root).values() for name in names})


_PACKS_LOCK = threading.Lock()
_PACKS = {}  # (root, pack) -> (the files' signature, the names): the last answer of each pack, kept while its files are unchanged


def _pack_signature(root: str) -> tuple:
    """What a pack's answer depends on, read again on every call: every file of the checkout's scripts/ folder (the
    resolver and the modules it imports from there), of packs/, and every skills/<name>/SKILL.md, each path with its inode,
    size, mtime and ctime in nanoseconds. A write to any of them changes its ctime (which no tool sets back), so a changed
    file never keeps the old answer; a file added or removed changes the list."""
    found = []
    paths = []
    for folder, leaf in ((os.path.join(root, "scripts"), None), (os.path.join(root, "packs"), None),
                         (os.path.join(root, "skills"), "SKILL.md")):
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            names = []
        paths += [os.path.join(folder, n, leaf) if leaf else os.path.join(folder, n) for n in names]
    for path in paths:
        try:
            st = os.stat(path)
        except OSError:
            found.append((path, None))
            continue
        found.append((path, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns))
    return tuple(found)


def resolve_pack(pack: str, root: str) -> list:
    """The names of the skills of one pack, by scripts/select_skills.py of the workbench checkout. The answer is kept per
    process while the files it is read from are unchanged (_pack_signature): one read of the page resolves the same packs
    several times, and each resolution is a new interpreter. A refusal is never kept."""
    key = (os.path.realpath(root), pack)
    signature = _pack_signature(key[0])
    with _PACKS_LOCK:
        kept = _PACKS.get(key)
    if kept is not None and kept[0] == signature:
        return list(kept[1])
    found = _resolve_pack_run(pack, root)
    with _PACKS_LOCK:
        _PACKS[key] = (signature, tuple(found))
    return list(found)


def _resolve_pack_run(pack: str, root: str) -> list:
    """The resolution itself: scripts/select_skills.py run in a new interpreter."""
    try:
        done = subprocess.run([sys.executable, os.path.join(root, "scripts", "select_skills.py"), "--pack", pack],
                              capture_output=True, text=True, timeout=SELECT_TIMEOUT, check=False)
    except (OSError, subprocess.SubprocessError) as e:
        raise PlanError(f"the pack {pack} could not be resolved: {type(e).__name__}") from None
    try:
        found = json.loads(done.stdout) if done.returncode == 0 else None
    except ValueError:
        found = None
    if not isinstance(found, list):
        raise PlanError(f"the pack {pack} could not be resolved: {_last_line(done)}")
    return list(found)


def agent_skills(project_cfg: dict, root: str) -> dict:
    """{"<agent>": [sorted skills of its pack]} for every enabled entry of area_agents (an entry without `enabled` is
    enabled, as runtime/autonomy.py reads them); {} without the key. Each pack is resolved as pack_skills resolves
    one."""
    raw = project_cfg.get("raw", project_cfg) if isinstance(project_cfg, dict) else {}
    if raw.get("area_agents") is None:
        return {}
    try:
        agents = autonomy.agents(raw.get("area_agents"))
    except ValueError as e:
        raise PlanError(str(e)) from None
    resolved, out = {}, {}
    for name in sorted(agents):
        if agents[name]["enabled"]:
            pack = agents[name]["pack"]
            if pack not in resolved:
                resolved[pack] = sorted(resolve_pack(pack, root))
            out[name] = resolved[pack]
    return out


def agent_of(skill: str, agents: dict) -> str:
    """The area agent that owns a task of this skill: the one enabled agent, other than planning, whose pack holds it;
    the planning agent when only its pack holds it (the brief). None or several: ValueError naming the skill and the
    agents."""
    owners = [name for name, skills in sorted(agents.items()) if name != PLANNING and skill in skills]
    if not owners and skill in agents.get(PLANNING, ()):
        owners = [PLANNING]
    if len(owners) != 1:
        raise PlanRefusal(f"the skill {skill} is in the pack of {len(owners)} enabled area agents "
                         f"({', '.join(owners) or 'none'}): exactly one must own its task")
    return owners[0]


def imported_owner(task: dict, agents: dict, imported=None) -> tuple:
    """(agent, why) for a task of an imported skill when area agents are configured (decision I2b; with no agents the caller
    returns None). The person's choice first: the key `agent` of the skill's entry in `imported` ({name: entry}, the `skills` of
    the project's imported_skills), which must be an enabled agent of `agents`. Else the area of the name: its prefix (an area has
    one prefix, so the prefix of a workbench skill in a pack is its area; scripts/skill_import.py checks the name of a skill from
    outside against the same prefixes). The candidates are the enabled agents other than planning whose pack holds a workbench
    skill with that prefix: one owns the task; several are refused, never picked by order; none gives the task to the planning
    agent, and `why` says so. ValueError names the skill, the agents and the key to set."""
    name = task["skill"]
    key = f"imported_skills.skills.{name}.agent"
    chosen = ((imported or {}).get(name) or {}).get("agent")
    if chosen:
        if chosen not in agents:
            raise PlanRefusal(f"the imported skill {name} is set to the agent {chosen}, which is not an enabled agent of area_agents "
                             f"(enabled: {', '.join(sorted(agents))}): enable it, or change {key} and accept the configuration again")
        return chosen, f"the agent {chosen} was chosen for {name} in runtime.json"
    prefix = name.split("-")[0]
    covering = sorted(a for a, skills in agents.items() if a != PLANNING and any(s.split("-")[0] == prefix for s in skills))
    if len(covering) > 1:
        raise PlanRefusal(f"the imported skill {name} is in the area {prefix}, which {len(covering)} enabled agents cover "
                         f"({', '.join(covering)}): name the one that owns it with {key} and accept the configuration again")
    if covering:
        return covering[0], f"the agent {covering[0]} covers the area {prefix} of {name}"
    if PLANNING not in agents:
        raise PlanRefusal(f"the imported skill {name} runs under the planning agent (no agent covers the area {prefix}), and "
                         "runtime.json has no enabled planning agent")
    return PLANNING, f"no agent covers the area {prefix}: the planning agent owns it"


def agent_for(task: dict, agents: dict, *, imported):
    """The agent that owns a plan task. A step task (a key `step`: the name of a kind of runtime/steps.py) belongs to the runtime's own
    pseudo-agent, steps.OWNER, whatever the project's area agents are: it runs no skill and no model, so no pack holds it and none
    needs to. A task of an imported skill (key `imported`): imported_owner (the person's choice, else the agent of the area of its
    name, else the planning agent), or None without area agents; `imported` (required, keyword-only, so that no caller can ignore the person's
    `agent` choice) is the `skills` map of the project's imported_skills ({} when it lists none). `assign` also records why.
    Any other task: agent_of its skill when area agents are configured, else None (stages 1 to 4). Who owns a task never widens
    what it may do: the limits of an imported task are those of runtime/imported.py."""
    if task.get("step"):
        return steps.OWNER
    if task.get("imported"):
        return imported_owner(task, agents, imported)[0] if agents else None
    return agent_of(task["skill"], agents) if agents else None


def assign(task: dict, agents: dict, *, imported) -> None:
    """Set task["agent"] as agent_for gives it and, for a task of an imported skill with area agents, task["agent_why"]: the sentence
    that says why that agent owns it (imported_owner's), which the plan's text shows and its hash covers."""
    if task.get("imported") and agents and not task.get("step"):
        task["agent"], task["agent_why"] = imported_owner(task, agents, imported)
    else:
        task["agent"] = agent_for(task, agents, imported=imported)


def owner_of(path: str, root: str):
    """The skill whose metadata.outputs holds path (the artifact contract: one owner), read with skill_meta; None when
    no skill of the checkout declares it."""
    folder = os.path.join(root, "skills")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if not os.path.isfile(os.path.join(folder, name, "SKILL.md")):
            continue
        try:
            outputs = skill_meta.declared(os.path.join(folder, name))["outputs"]
        except skill_meta.SkillError:
            continue
        if path in outputs:
            return name
    return None


class NotRunnable(PlanError):
    """A skill of the checkout with no whole runtime manifest: a run would refuse it at its start, so no plan holds it
    (#1439). `skill` is its name and `reason` the manifest's own message, which is kept in records and never shown."""

    def __init__(self, skill: str, reason: str):
        super().__init__(f"the skill {skill} cannot be run yet")      # what a person reads: no path of this machine
        self.skill, self.reason = skill, reason

    def record(self) -> dict:
        """The refusal as its own value of a decision's record."""
        return {"skill": self.skill, "reason": self.reason}


def mandatory(skill: str, root: str) -> bool:
    """Whether a task of this skill is a milestone in every mode: mandatory_milestone of its runtime manifest, the
    one source; False for a skill with no manifest."""
    if not os.path.isfile(manifest.path(root, skill)):
        return False
    return bool(manifest.load(root, skill).get("mandatory_milestone"))


def runnable(skill: str, root: str) -> dict:
    """The runtime manifest of a skill, as a run loads it at its start; NotRunnable when the run would refuse it."""
    try:
        return manifest.load(root, skill)
    except manifest.ManifestError as e:
        raise NotRunnable(skill, str(e)) from None


def _task_facts(skill: str, root: str, refuse: bool = True) -> dict:
    meta = skill_meta.declared(os.path.join(root, "skills", skill))
    milestone = bool(runnable(skill, root).get("mandatory_milestone")) if refuse else mandatory(skill, root)
    return {"mandatory_milestone": milestone, "web": bool(meta["web"])}


def _packs_holding(skills: list, root: str) -> dict:
    """{skill: the narrowest pack of <root>/packs/*.txt that holds it, or None}: the pack with the fewest skills
    (then the first by name), the catch-all packs `default` and `all` left out. A pack that does not resolve is
    skipped: the refusal is worded with the packs that do."""
    folder = os.path.join(root, PACKS_DIR)
    names = sorted(f[:-4] for f in os.listdir(folder) if f.endswith(".txt")) if os.path.isdir(folder) else []
    sized = []
    for name in names:
        if name in CATCH_ALL_PACKS:
            continue
        try:
            sized.append((name, set(resolve_pack(name, root))))
        except PlanError:
            continue
    out = {}
    for skill in skills:
        holding = [(len(held), name) for name, held in sized if skill in held]
        out[skill] = min(holding)[1] if holding else None
    return out


def scope_refusal(flow_name: str, outside: list, root: str) -> str:
    """The sentence of a flow whose skills (outside, in the flow's order) no enabled area agent has: the pack each
    one belongs to, the skills of each pack, and the line to add to runtime.json. A skill in no pack of packs/ is
    said to be in none. The pack is read from <root>/packs/*.txt through resolve_pack, the resolver the plan uses."""
    found = _packs_holding(outside, root)
    by_pack = {}
    for skill in outside:
        if found[skill] is not None:
            by_pack.setdefault(found[skill], []).append(skill)
    orphans = [skill for skill in outside if found[skill] is None]
    parts = []
    if by_pack:
        named = [f"{pack} (skills {', '.join(skills)})" for pack, skills in by_pack.items()]
        needs = (f"needs the pack {named[0]}" if len(named) == 1
                 else f"needs the packs {', '.join(named[:-1])} and {named[-1]}")
        quoted = [f'"pack": "{pack}"' for pack in by_pack]
        add = (f"add an area agent with {quoted[0]}" if len(quoted) == 1
               else f"add area agents with {', '.join(quoted[:-1])} and {quoted[-1]}")
        parts.append(f"the flow {flow_name} {needs}, and no enabled area agent of runtime.json has "
                     f"{'it' if len(named) == 1 else 'them'}; {add} to area_agents and accept the configuration")
    if orphans:
        one = len(orphans) == 1
        parts.append(f"in the flow {flow_name}, {', '.join(orphans)} {'is' if one else 'are'} in no pack of packs/: add "
                     f"{'it' if one else 'them'} to a pack, give an area agent that pack and accept the configuration")
    return "; and ".join(parts)


def _is_core(skill: str, root: str) -> bool:
    """Whether the skill is a folder of <root>/skills/."""
    return os.path.isfile(os.path.join(root, "skills", skill, "SKILL.md"))


def from_flow(flow: dict, root: str, pack, refuse: bool = True) -> list:
    """The tasks of a flow file (flow_files.load()) as plan tasks, in its order. A task whose skill is not in pack
    raises PlanError saying which pack of packs/ holds the skills and what to add to runtime.json (scope_refusal). A flow that still
    holds a placeholder (a parameter or a date variable nobody filled: flow_files.bind) raises PlanError too; a skill task also gets
    "sources" (the ids it lists and those of the ingest steps before it) and, when the flow says "web": false for a skill that
    requires the web, "web": false and "web_off": true (the run is routed without the web, migration 13 of the store); a task's `max_cost_usd` and
    `timeout_seconds` are carried as they are (the store's migration 22). With refuse False (an already active routine that
    fires) a skill that cannot run is planned all the same: its run fails at its start and the other tasks still run."""
    unfilled = flow_files.placeholders(flow)
    if unfilled:
        raise PlanError(f"the flow {flow['flow']} has parameters or dates to fill ({', '.join(sorted(unfilled))}): name it, with its "
                        f"parameters, to plan it (route --request <id> --flow {flow['flow']} --param name=value)")
    foreign = {t["skill"] for t in flow["tasks"] if not t.get("step") and not _is_core(t["skill"], root)}   # a skill from outside: flow_files let it through
    outside = [t["skill"] for t in flow["tasks"] if not t.get("step") and t["skill"] not in foreign and t["skill"] not in list(pack)]
    if outside:
        raise PlanError(scope_refusal(flow["flow"], outside, root))
    tasks = []
    received = flow_files.sources_of(flow, steps.sourcing_kinds())   # a skill task receives the sources it lists and those of the ingest steps before it
    for t in flow["tasks"]:
        if t.get("step"):    # a step of the engine (runtime/steps.py): its kind checks the arguments and derives the footprint
            try:
                tasks.append(steps.plan_task(t["step"], t.get("args"), key=t["key"], title=t["title"], text=t["text"],
                                             depends_on=t["depends_on"], milestone=bool(t["milestone"])))
            except steps.StepFailure as e:
                raise PlanError(f"the step {t['key']} of the flow {flow['flow']}: {e}") from None
            continue
        if t["skill"] in foreign:   # an imported task: its manifest is read, whole, when it runs; no web, no milestone of its own
            facts = {"mandatory_milestone": False, "web": False}
        else:
            try:
                facts = _task_facts(t["skill"], root, refuse)
            except (skill_meta.SkillError, manifest.ManifestError) as e:
                raise PlanError(str(e)) from None
        one = {"key": t["key"], "skill": t["skill"], "title": t["title"], "text": t["text"],
               "depends_on": list(t["depends_on"]), "milestone": bool(t["milestone"]) or facts["mandatory_milestone"], **facts}
        if received.get(t["key"]):
            one["sources"] = list(received[t["key"]])
        if t["skill"] in foreign:
            one["imported"] = True
        if t.get("web") is False and facts["web"]:   # the flow runs this skill without the web it requires: the run is routed so (store: web_off)
            one["web"], one["web_off"] = False, True
        for limit in ("max_cost_usd", "timeout_seconds"):   # the task's own limits (R24): the plan shows them, the hash covers them, the store keeps them
            if limit in t:
                one[limit] = t[limit]
        if t.get("draft_passes") is True:   # PB23: the plan shows it, the hash covers it, the store keeps it
            one["draft_passes"] = True
        tasks.append(one)
    return tasks


def code_before(task: dict, by_key: dict):
    """The nearest earlier task of `task` whose skill is one of CODE_WRITERS, through `depends_on` (keys of by_key), or None."""
    seen, queue = set(), list(task.get("depends_on") or [])
    while queue:
        key = queue.pop(0)
        if key in seen or key not in by_key:
            continue
        if by_key[key].get("skill") in CODE_WRITERS:
            return by_key[key]
        seen.add(key)
        queue += by_key[key].get("depends_on") or []
    return None


def repairable(tasks: list) -> bool:
    """Whether a plan holds a review with code work before it: its work may be sent back (issue #1449), which the plan says. Not
    the review a person added to a job done in one go: it always waits for them."""
    by = {t["key"]: t for t in tasks}
    return any(t.get("skill") == autonomy.REVIEW_SKILL and not autonomy.last_review(t) and code_before(t, by) is not None for t in tasks)


def from_skill(skill: str, title: str, root: str) -> list:
    """A plan of one task: the key is the skill's name, the text is empty (the run's prompt is the plain request),
    no dependency."""
    try:
        facts = _task_facts(skill, root)
    except skill_meta.SkillError as e:
        raise PlanError(str(e)) from None
    task = {"key": skill, "skill": skill, "title": title, "text": "", "depends_on": [],
            "milestone": facts["mandatory_milestone"], **facts}
    if skill == DESIGN_SKILL and facts["web"]:
        task["web"], task["web_off"] = False, True
    return [task]


def title_of(text: str, title=None) -> str:
    """The title of a request. The one given, when there is one; else the first sentence of the text (up to the first
    ". ", "! ", "? " or line end, its closing mark kept) when it is at most TITLE_CHARS characters; else the first
    line cut at the last word that fits, with "…" (TITLE_CHARS in all). A word longer than the limit is cut inside."""
    if isinstance(title, str) and title.strip():
        return " ".join(title.split())
    text = (text or "").strip()
    ends = [(text.find(mark), len(mark.strip())) for mark in SENTENCE_ENDS if text.find(mark) >= 0]
    sentence = text
    if ends:
        at, mark = min(ends)
        sentence = text[:at + mark]
    sentence = " ".join(sentence.split())
    if len(sentence) <= TITLE_CHARS:
        return sentence
    line = " ".join(text.split("\n", 1)[0].split())
    room = TITLE_CHARS - 1
    cut = line[:room]
    if line[room:room + 1] != " ":
        boundary = cut.rfind(" ")
        cut = cut[:boundary] if boundary > 0 else cut
    return cut.rstrip(" ,;:-") + "…"


def request_title(row: dict) -> str:
    """The title shown for a request row of the store ({"title", "text"}). A row whose stored title is the first line
    of its text cut at TITLE_CHARS is one that no person titled (the rule before title_of): it is titled again by
    title_of. Any other stored title was given, or is a flow's, and is kept."""
    stored, text = row.get("title") or "", row.get("text") or ""
    if text and stored == text.split("\n", 1)[0][:TITLE_CHARS].strip():
        return title_of(text)
    return stored


def plan_hash(tasks: list) -> str:
    """The sha256 of the tasks as JSON with sorted keys and no spaces: what the person approves."""
    return hashlib.sha256(json.dumps(tasks, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


_QUOTES = dict.fromkeys(map(ord, '"\u00ab\u00bb\u201c\u201d\u201e\u201f\u2033\u301d\u301e\u301f\uff02'), "'")


def level_line(entry: dict, say=phrases.en) -> str:
    """The sentence of one entry of a plan's `levels`: the size, when there is a choice of it, and why. A size nobody read
    is said once, by its reason alone, or by the size alone when the person asked for steps. A size read from the request may have no reason and ends with `why`, the model's own
    words, between quotation marks and with none inside, so that nobody takes them for the platform's. `say` gives a phrase in the reader's language (the stored body is English)."""
    size = [say("LEVEL_ONE_JOB_REVIEW").replace("{model}", entry["review"]) if entry.get("review")
            else say("LEVEL_ONE_JOB" if entry.get("one_job") else "LEVEL_" + entry["level"].upper())] \
        if entry.get("one_job") or entry.get("steps") or (entry.get("offers") and entry["reason"] != "LEVEL_NOT_READ") else []
    if size and entry.get("review") and entry.get("review_note"):      # what is known of the model of the review (ops_large.review_note)
        size.append(say(entry["review_note"]).replace("{model}", entry["review"]))
    model = [say(entry["model_note"]).replace("{model}", entry["model"])] if entry.get("model_note") else []
    reason = [say(entry["reason"])] if entry["reason"] and not (entry.get("steps") and entry["reason"] == "LEVEL_NOT_READ") else []
    if entry.get("model_note") == "MODEL_SIZE_UNKNOWN":      # it says that the size is not known: nothing beside it says so again
        if entry["reason"] == "LEVEL_ONE_GO_NOT_READ":
            model, reason = [], [say("LEVEL_ONE_GO_NOT_READ_MODEL").replace("{model}", entry["model"])]
        elif entry["reason"] == "LEVEL_NOT_READ":
            reason = []
    why = ['"' + entry["why"].translate(_QUOTES) + '"'] if entry.get("why") else []
    return " ".join(size + model + reason + why)


def no_limit_line(tasks: list, say=phrases.en) -> str:
    """The sentence of the tasks that run with no limit in money (`no_money_limit`, ops_models.mark_no_limit), or "". `say`: as in level_line."""
    models = list(dict.fromkeys(t["no_money_limit"] for t in tasks if t.get("no_money_limit")))
    return say("PLAN_NO_LIMIT").replace("{model}", ", ".join(models)) if models else ""


def joined_line(payload: dict, say=phrases.en) -> str:
    """The sentence of a plan whose request was read as one job though it lists several things (joined()), or "". `say`: as in level_line."""
    return say("PLAN_READ_AS_ONE") if payload.get("joined") else ""


def level_lines(payload: dict, say=phrases.en) -> list:
    """level_line of each entry of a plan's `levels`, each named by its delivery when the request lists several."""
    levels = payload.get("levels") or []
    several = len(payload.get("deliveries") or []) + len(payload.get("unrouted") or []) > 1
    return [(f"{v['delivery']}. " if several else "") + level_line(v, say) for v in levels]


def task_limits(tasks: list, limits: dict, most=None) -> list:
    """What a run of each task that runs a skill may use at most, equal ones together: [{"tasks": [keys], "usd", "seconds"}]. usd is
    most(task), else the task's own number, else None (not known); seconds the task's own number, else the gate file's. [] when no
    task has a time of its own and no amount is known: every run then has the one time that the plan's next line says."""
    mine = [t for t in tasks if t.get("skill")]
    found = [(t["key"], most(t) if most else t.get("max_cost_usd"), t.get("timeout_seconds") or limits.get("timeout_seconds")) for t in mine]
    if not any(t.get("timeout_seconds") for t in mine) and not any(usd for _key, usd, _seconds in found):
        return []
    out = {}
    for key, usd, seconds in found:
        out.setdefault((usd, seconds), {"tasks": [], "usd": usd, "seconds": seconds})["tasks"].append(key)
    return list(out.values())


def most_lines(payload: dict, cfg) -> list:
    """The line of a conversation that says the most one run of a task of this plan can use, in the language of who reads; [] when one task's amount is not known."""
    most = [held["usd"] for held in payload.get("most") or []]
    return [phrases.text("PLAN_MOST", cfg, limit=phrases.decimal(f"{max(most):.2f}", cfg))] if most and all(most) else []


POSTS_FOLDER = "docs/marketing/content/"      # an output under it: the task writes posts, each in its calendar row's language


def writes_posts(tasks: list) -> bool:
    """Whether a task's skill declares an output under POSTS_FOLDER. A skill whose folder cannot be read declares none."""
    for skill in dict.fromkeys(t["skill"] for t in tasks if t.get("skill")):
        try:
            if any(path.startswith(POSTS_FOLDER) for path in skill_meta.declared(os.path.join(CHECKOUT, "skills", skill))["outputs"]):
                return True
        except (skill_meta.SkillError, OSError):
            continue
    return False


def models_line(payload: dict) -> str:
    """The sentence of the model each task would take now (the payload's `models`, ops_large.models_now), or "". The tasks are
    said by their number in the plan's table. A None model: no key was found for any model. It is what holds now, never a promise: `auto`
    chooses when the task runs."""
    held = payload.get("models") or []
    if not held:
        return ""
    own = [k for one in held if one.get("own") for k in one["tasks"]]
    held = [one for one in held if not one.get("own")]
    if any(one["model"] is None for one in held):
        return "No key for a model was found. Add one before the first task runs."
    numbers = {t["key"]: n for n, t in enumerate(payload["tasks"], 1)}
    said = lambda keys: ", ".join(map(str, sorted(numbers[k] for k in keys)))      # noqa: E731
    missing = f"No key was found for the model of tasks {said(own)}." if own else ""
    if not held:
        return missing
    out = "Model now: " + "; ".join(f"{one['model']} for tasks {said(one['tasks'])}" for one in held) + "."
    unproven = [k for one in held for k in one["unproven"]]
    out += f" Not yet proven on this machine: tasks {said(unproven)}." if unproven else ""
    out += "".join(f" Now: {one['model']}, at most ${one['usd']:g} a run for tasks {said(one['usd_tasks'])}." for one in held if one.get("usd"))
    return f"{out} {missing}" if missing else out


def build(request: dict, tasks: list, route, source: str, limits: dict, past: list, flow=None, deliveries=None,
          unrouted=None, bound=None, project_language=None, levels=None, most=None, models=None) -> dict:
    """{"title", "body", "payload"} of the pending decision of kind `plan`. request is the request's row; route the
    route read from the router's reply (None for a flow the person named); source `router` or `named`; limits from
    the gate file; past the rows of task_runs of the plan's skills in this store. deliveries and unrouted (stage 6,
    combine) add the plan's deliveries, what was not routed, and the estimate's runs and formula. bound (a flow with parameters or
    dates, flow_files.bind()'s "bound") adds the values the request gave and the dates, with their time zone, to the payload and
    to the plan's text: the tasks the hash covers already hold them. project_language is the key `language` of the project's
    configuration (None: not set, so `en`), which the plan's language line states for the tasks that asked for none. most(task) is
    the most dollars a run of the task may use, or None when that is not known (runtime/ops_large.py). models(tasks) is the payload's
    `models`, what models_line says (ops_large.models_now); it is outside the hash."""
    if source not in ("router", "named"):
        raise PlanError("a plan's source is router or named")
    skills = list(dict.fromkeys(t["skill"] for t in tasks if t.get("skill")))
    estimate_past = []
    for skill in skills:
        runs = [r for r in past if r.get("skill") == skill]
        durations = [r["duration_ms"] for r in runs if isinstance(r.get("duration_ms"), int)]
        estimate_past.append({"skill": skill, "runs": len(runs),
                              "mean_duration_ms": round(sum(durations) / len(durations)) if durations else None})
    digest = plan_hash(tasks)
    runs = len([t for t in tasks if t.get("skill")])   # a step task is code, not a run of a skill
    payload = {"source": source, "route": route, "flow": flow, "tasks": tasks, "limits": limits,
               "estimate": {"tasks": len(tasks), "runs_at_least": runs, "past": estimate_past},
               "plan_sha256": digest, "project_language": project_language or language.DEFAULT}
    if writes_posts(tasks):
        payload["posts"] = True
    several = deliveries is not None and len(deliveries) + len(unrouted or []) > 1
    if levels:   # per delivery of a flow with levels: {"delivery", "item", "level", "reason", "by", "security", "offers"}
        payload["levels"] = levels
    if bound:
        payload["bound"] = bound
    if deliveries is not None:
        payload.update(deliveries=deliveries, unrouted=list(unrouted or []))
        payload["estimate"].update(runs=RUNS_PER_TASK * runs, formula=ESTIMATE_FORMULA)
    keys = {t["key"]: n for n, t in enumerate(tasks, 1)}
    if several:
        said = f"the router, once per delivery ({len(deliveries) + len(unrouted or [])} listed)"
    else:
        said = ('the router, ' + route['line'] if source == 'router' and route else 'the flow you named') + \
               (f"; flow file flows/{flow}.json" if flow and flow != DELIVERIES_FLOW else "")
    lines = [f"Plan for request {request['id']}: {request_title(request)}", f"Source: {said}", language.payload_line(payload), ""]
    lines[2:2] = [f"Level: {line}" for line in level_lines(payload)]   # after `Source:`
    if deliveries is not None and joined(request["text"]):
        payload["joined"] = True
        lines[2:2] = [joined_line(payload)]
    if several:
        lines += ["Deliveries (a delivery starts after an earlier one only when it reads what that one writes):"]
        lines += [f"- {d['item']}: {d['route']} -> {', '.join(d['tasks'])}"
                  + (f" (routed again after {d['reroute_after']})" if d.get("reroute_after") else "") for d in deliveries]
        lines += [""]
    with_source_ids = any(t.get("sources") for t in tasks)
    lines += ["| # | Task | Skill | After | Milestone | Web |" + (" Sources |" if with_source_ids else ""),
              "|---|---|---|---|---|---|" + ("---|" if with_source_ids else "")]
    for n, t in enumerate(tasks, 1):
        after = ", ".join(str(keys[d]) for d in t["depends_on"]) or "-"
        milestone = "yes, mandatory" if t.get("mandatory_milestone") else "yes" if t["milestone"] else "no"
        lines.append(f"| {n} | {t['title']} | {t.get('skill') or 'step ' + t['step']} | {after} | {milestone} | "
                     f"{'yes' if t['web'] else 'no'} |" + (f" {', '.join(t.get('sources') or []) or '-'} |" if with_source_ids else ""))
    if with_source_ids and any(t.get("sources") and t["web"] for t in tasks):
        lines += ["", "A task that uses the web receives sources: what it reads of them is visible to a run with the open network. "
                      "Approving this plan is your choice about that."]
    ran = [t for t in tasks if t.get("step")]
    if ran:   # what a step task does is its kind and its arguments: the plan shows them, and the hash covers them
        lines += ["", "Steps (run by code, no model):"]
        lines += [f"- {t['title']}: {t['step']} {json.dumps(t.get('args') or {}, sort_keys=True)}"
                  + (f"; may write {', '.join(t['footprint'])}" if t.get("footprint") else "") for t in ran]
    if bound:   # what the request filled in and the clock gave: the tasks above already hold these values, and the hash covers the tasks
        lines += [""] + [f"Parameter {k}: {v}" if "\n" not in v and len(v) <= 200 else f"Parameter {k}: {len(v)} characters (see the tasks)"
                         for k, v in (bound.get("params") or {}).items()]
        lines += [f"File {k}: {v['name']} (sha256 {v['sha256']})" for k, v in (bound.get("files") or {}).items()]
        if bound.get("dates"):
            lines += [f"Dates: today {bound['dates']['today']}, week {bound['dates']['week']}, in the time zone {bound['dates']['zone']}."
                      f" Next week {bound['dates']['next_week']}, from {bound['dates']['next_monday']}."]
    owned = [t for t in tasks if t.get("agent_why")]
    if owned:   # who owns the task of a skill from outside, and why: the person's key, the area of its name, or the planning agent
        lines += ["", "Owner of a skill from outside: " + "; ".join(f"{t['title']}: {t['agent']} ({t['agent_why']})" for t in owned) + "."]
    if any(t.get("web_off") for t in tasks):
        lines += ["", "Runs without the web although its skill requires it: " + ", ".join(t["title"] for t in tasks if t.get("web_off")) + "."]
    held = task_limits(tasks, limits, most)
    if held:   # a run that reaches a limit stops, with the limit named (R24, #1590)
        payload["most"] = held
        titles = {t["key"]: t["title"] for t in tasks}
        lines += ["", "Limits of a task: " + "; ".join(
            f"{', '.join(titles[k] for k in h['tasks'])}: " + (f"at most ${h['usd']:g} a run, new tries included, " if h["usd"] else "")
            + f"at most {h['seconds']} s a run" for h in held) + "."]
    now = models([t for t in tasks if t.get("skill")]) if models else None
    if now:
        payload["models"] = now
        lines += ["", models_line(payload)]
    if no_limit_line(tasks):
        lines += ["", no_limit_line(tasks)]
    if passes_line(tasks):
        lines += ["", passes_line(tasks)]
    if repairable(tasks):      # the plan says the round, and only a plan that said it starts one by itself
        payload["repair_rounds"] = 1
        lines += ["", phrases.en("PLAN_REPAIR_ROUND")]
    pace = f"Up to {limits['max_running']} tasks at a time; each" if limits.get("max_running") else "Each"
    lines += ["", f"{pace} run " + ("" if held else f"at most {limits.get('timeout_seconds')} s, ") + "retried at most "
                  f"{limits.get('retries')} times. At least {runs} runs.",
              "Past runs of these skills here: " + "; ".join(
                  f"{p['skill']} {p['runs']}" + (f" (mean {p['mean_duration_ms']} ms)" if p["mean_duration_ms"] is not None else "")
                  for p in estimate_past) + ".",
              f"Plan hash: {digest}"]
    if deliveries is not None:
        lines.insert(-1, f"Estimate: {RUNS_PER_TASK * runs} runs ({ESTIMATE_FORMULA}).")
    for n, u in enumerate(unrouted or [], 1):
        # a delivery refused as not runnable is one line: neither its skill nor its reply, which may say that the work starts
        lines += ["", f"Not planned {n}: {u['item']}. {phrases.en('TITLE_CANNOT_YET')}."] if u.get("not_runnable") else \
                 ["", f"Not planned {n}: {u['item']} ({u['why']}). The router's reply, whole:", "", u["reply"].rstrip("\n")]
    count = f"{len(tasks)} task{'s' if len(tasks) != 1 else ''}"
    title = f"Plan: {len(deliveries) + len(unrouted or [])} deliveries ({count})" if several else f"Plan: {flow or tasks[0]['skill']} ({count})"
    return {"title": title, "body": "\n".join(lines), "payload": payload}


# --- derived waits between requests (A-29) -------------------------------------------------------------------------


def skill_facts(root: str) -> dict:
    """{skill: {"inputs", "outputs", "required"}} for every skill folder of the checkout: the declared lists
    (runtime/skill_meta.py) and, as `required`, flow_files.required_inputs: the rows of the `## Inputs` table whose Required
    cell is exactly `yes`, the same reading scripts/validate.py makes. A folder that does not parse is left out."""
    folder = os.path.join(root, "skills")
    out = {}
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        path = os.path.join(folder, name)
        if not os.path.isfile(os.path.join(path, "SKILL.md")):
            continue
        try:
            meta = skill_meta.declared(path)
        except skill_meta.SkillError:
            continue
        try:
            with open(os.path.join(path, "SKILL.md"), encoding="utf-8") as f:
                text = f.read()
        except OSError:
            continue
        out[name] = {"inputs": meta["inputs"], "outputs": meta["outputs"],
                     "required": set(flow_files.required_inputs(text, meta["inputs"]))}
    return out


def normal(path: str) -> str:
    """A declared path with each placeholder read as a wildcard: two paths are the same artifact when these are equal."""
    return PLACEHOLDER.sub("*", path)


def same_artifact(declared_input: str, declared_output: str) -> bool:
    """The one matching of the artifact contract: the input and the output are equal once placeholders are read as
    wildcards, or the input is a folder (ends in "/") that the output is under."""
    wanted = normal(declared_input)
    found = normal(declared_output)
    return found == wanted or (wanted.endswith("/") and found.startswith(wanted))


def owners_of(facts: dict, path: str) -> list:
    """The skills whose declared outputs are path, sorted: the artifact contract has one owner, so one name in
    practice. A path that ends in "/" is a folder: the skills with an output under it."""
    return sorted(name for name, f in facts.items() if any(same_artifact(path, o) for o in f["outputs"]))


def _contract_deps(deliveries: list, declared: dict) -> None:
    """Add to each task of delivery k (k >= 2) the key of every task of an earlier delivery whose skill writes one of
    its skill's inputs (same_artifact, the matching of owners_of), once, keeping order. deliveries is the task lists of
    the plan's deliveries in order; declared is {skill: {"inputs", "outputs"}}; a skill missing from it contributes
    nothing."""
    for k, mine in enumerate(deliveries):
        for t in mine:
            reads = declared.get(t.get("skill"), {}).get("inputs", [])
            for earlier in deliveries[:k]:
                for u in earlier:
                    writes = declared.get(u.get("skill"), {}).get("outputs", [])
                    if u["key"] not in t["depends_on"] and any(same_artifact(i, o) for i in reads for o in writes):
                        t["depends_on"] = list(t["depends_on"]) + [u["key"]]


def _order(ref):
    return (0, ref, "") if isinstance(ref, int) else (1, 0, str(ref))


def derive(nodes: list, facts: dict, exists, *, after_of=None, open_requests=(), only=None, fixed=None) -> dict:
    """The waits of the tasks not yet started. Pure: the project is read only through exists(path).

    nodes     every task that is not final, as {"ref", "request", "skill", "candidate", "depends_on": [refs]}: ref is
              the task's id (or any other hashable name for a task of a plan not created yet), request the id of its
              request (or a name for a plan's), candidate whether it can still wait (it is planned or ready); an optional "stuck"
    facts     skill_facts()
    exists    exists(path) -> whether the project has the file
    after_of  {request: the request it is to run after} (the person's override)
    open_requests   the requests that are not done or cancelled
    only      refs to derive for (default: every candidate)
    fixed     {ref: {refs}}: edges that already hold (waits the store has), for the circle check

    A candidate waits, for each declared input the project does not have, for the oldest task of another request whose
    skill owns that input (the artifact contract); an input a task of its own request writes is that flow's business;
    an input nothing writes makes no wait, and when its skill requires it, a `missing` entry; an input the skill does not
    require makes no wait for a writer that is stuck (a node with `stuck` true: planned behind a task that failed or was
    cancelled, PB23); a skill that reads its
    own output (a plan it keeps up, a log it appends to) waits for no one and misses nothing for that path: it starts it. A wait that would close a
    circle with the dependencies and the waits already made (candidates are taken oldest first) is not made and is
    listed in `cycles`.
    Returns {"waits": [{"ref", "kind", "awaited", "path", "reason"}], "missing": [{"ref", "skill", "path", "owner",
    "sentence"}], "cycles": [{"ref", "kind", "awaited", "path", "sentence"}]}; for an `after` wait awaited is the request."""
    edges = {n["ref"]: set(n.get("depends_on") or []) for n in nodes}
    for ref, awaited in (fixed or {}).items():
        edges.setdefault(ref, set()).update(awaited)

    def reaches(start, goal) -> bool:
        seen, todo = set(), [start]
        while todo:
            at = todo.pop()
            if at == goal:
                return True
            if at not in seen:
                seen.add(at)
                todo.extend(edges.get(at, ()))
        return False

    waits, missing, cycles = [], [], []
    chosen = sorted((n for n in nodes if n.get("candidate") and (only is None or n["ref"] in only)),
                    key=lambda n: _order(n["ref"]))
    for n in chosen:
        ref, skill = n["ref"], n.get("skill")
        target = (after_of or {}).get(n["request"])
        if target is not None and target in open_requests and target != n["request"]:
            theirs = [m["ref"] for m in nodes if m["request"] == target]
            if any(reaches(t, ref) for t in theirs):
                cycles.append({"ref": ref, "kind": WAIT_AFTER, "awaited": target, "path": None,
                               "sentence": f"{skill} would wait for request #{target}, which waits for it: no wait was made"})
            else:
                edges.setdefault(ref, set()).update(theirs)
                waits.append({"ref": ref, "kind": WAIT_AFTER, "awaited": target, "path": None,
                              "reason": f"after request #{target}"})
        meta = facts.get(skill)
        if not meta:
            continue
        for path in meta["inputs"]:
            if exists(path):
                continue
            owners = owners_of(facts, path)
            if skill in owners:
                continue  # the skill reads what it writes itself: no task waits for another of its own skill
            if any(m["skill"] in owners and m["request"] == n["request"] and m["ref"] != ref for m in nodes):
                continue
            writers = sorted((m for m in nodes if m["skill"] in owners and m["request"] != n["request"]
                              and (path in meta["required"] or not m.get("stuck"))),
                             key=lambda m: _order(m["ref"]))
            if writers:
                free = [m for m in writers if not reaches(m["ref"], ref)]
                if not free:
                    cycles.append({"ref": ref, "kind": WAIT_INPUT, "awaited": writers[0]["ref"], "path": path,
                                   "sentence": f"{skill} would wait for task #{writers[0]['ref']} ({path}), which waits "
                                               "for it: no wait was made"})
                    continue
                edges.setdefault(ref, set()).add(free[0]["ref"])
                waits.append({"ref": ref, "kind": WAIT_INPUT, "awaited": free[0]["ref"], "path": path,
                              "reason": f"{path}, written by task #{free[0]['ref']}"})
            elif path in meta["required"] and path not in DONE_WITHOUT and skill not in TOLD_BY_REQUEST:      # else its absence stops no skill: nothing to say (#882)
                owner = owners[0] if owners else None
                how = f"run {owner} first" if owner else "add the file"
                missing.append({"ref": ref, "skill": skill, "path": path, "owner": owner,
                                "sentence": f"{skill} needs {path}; nothing writes it: {how} or go ahead and it may stop"})
    return {"waits": waits, "missing": missing, "cycles": cycles}


def wait_lines(waits: list, missing: list, cycles: list, titles: dict) -> list:
    """The lines a plan's body adds for its waits, its required inputs nothing writes and its waits left out as a
    circle (empty when there are none). titles maps a ref to the task's title."""
    lines = []
    if waits:
        lines += ["", "Waits (derived from what each skill reads; approve with go ahead on a task to drop its wait):"]
        lines += [f"- {titles.get(w['ref'], w['ref'])} waits: {w['reason']}" for w in waits]
    if missing:
        lines += ["", "Inputs nothing writes:"]
        lines += [f"- {titles.get(m['ref'], m['ref'])}: {m['sentence']}" for m in missing]
    if cycles:
        lines += ["", "Waits left out, because they would wait in a circle:"]
        lines += [f"- {titles.get(c['ref'], c['ref'])}: {c['sentence']}" for c in cycles]
    return lines


# --- stage 6: several deliveries, the brief, sub-tasks -------------------------------------------------------------


def _fenced(lines: list) -> set:
    """The numbers of the lines of each block of code (``` or ~~~, its two marks included). A mark that nothing closes opens no block."""
    out, start, mark = set(), None, ""
    for n, line in enumerate(lines):
        found = FENCE.match(line)
        if found and start is None:
            start, mark = n, found[1]
        elif found and found[1].startswith(mark) and not found[2].strip():
            out.update(range(start, n + 1))
            start = None
    return out


def _one_document(lines: list) -> bool:
    """Whether a text is the description of one job, and its "- " lines are parts of it: it has a Markdown heading, and more than one list. A list
    ends at a heading, or at a text line, not indented, after a blank line. One list under a heading is a list of deliveries. `lines`: with no block of code."""
    lists, inside, blank = 0, False, False
    for line in lines:
        if line.lstrip().startswith("- "):
            lists, inside = lists + (not inside), True
        elif HEADING.match(line) or (blank and line.strip() and not line[0].isspace()):
            inside = False
        blank = not line.strip()
    return lists > 1 and any(HEADING.match(line) for line in lines)


def _items(text: str) -> tuple:
    """(the text's lines, the numbers of its "- " lines, whether they are parts of one job). A "- " line in a block of code is one too, so that no
    delivery is lost in silence; only the question whether the text is one document leaves the blocks out."""
    lines = (text or "").splitlines()
    listed = [n for n, line in enumerate(lines) if line.lstrip().startswith("- ")]
    fenced = _fenced(lines)
    return lines, listed, len(listed) > 1 and _one_document([line for n, line in enumerate(lines) if n not in fenced])


def joined(text: str) -> bool:
    """Whether split() took two or more "- " lines of a request as parts of one job: its plan says so, since they may be separate jobs."""
    return _items(text)[2]


def split(text: str) -> dict:
    """The deliveries of a request: {"preamble", "items"}. A line is an item when, after leading spaces, it starts
    with "- ". Fewer than two such lines, or the description of one job (_one_document): one item, the whole text, and no preamble. Otherwise
    the preamble is every other line joined, and each item is its line without the "- ". More than MAX_DELIVERIES items: TooMany."""
    lines, listed, one = _items(text)
    items = [lines[n].lstrip()[2:].strip() for n in listed]
    if len(items) < 2 or one:
        return {"preamble": "", "items": [text]}
    if len(items) > MAX_DELIVERIES:
        raise TooMany(len(items))
    preamble = "\n".join(line for n, line in enumerate(lines) if n not in listed).strip()
    return {"preamble": preamble, "items": items}


def passes_line(tasks: list) -> str:
    """The line of a plan card that names the tasks whose draft with questions passes to the next task (`draft_passes`, PB23), or "" when none does.
    The plan card and the acceptance card of a delivery routed again after its brief both show it."""
    passing = [t["title"] for t in tasks if t.get("draft_passes")]
    return "A draft with questions passes to the next task: " + ", ".join(passing) + "." if passing else ""


def delivery_tasks(route: dict, k: int, flows: dict, root: str, pack, prefix: bool, level=None) -> list:
    """The plan tasks of one routed delivery k (route: router.read_route() with "checked": router.check_route()).
    A flow route: its tasks as from_flow gives them; a capability: the one task from_skill gives, keyed by the skill;
    the brief skill: one task keyed "brief", a milestone. With prefix, every key and dependency gets "d<k>-". With level, a
    flow that has levels is planned at that one (flow_files.at_level); None is the whole flow."""
    checked = route["checked"]
    if "flow" in checked:
        flow = flows[checked["flow"]]
        if level and flow_files.levels_of(checked["flow"], root):
            flow = flow_files.at_level(checked["flow"], level, flow_files.gated_skills(flow["tasks"], root), root,
                                       one_job=_one_go(route), steps=route.get("form") == STEPS, review=bool(route.get("review_model")))
        tasks = from_flow(flow, root, pack)
    elif checked["skill"] == BRIEF_SKILL:
        tasks = [dict(from_skill(BRIEF_SKILL, "Brief", root)[0], key="brief", milestone=True)]
    else:
        tasks = from_skill(checked["skill"], route.get("title") or checked["skill"], root)
    for t in tasks:      # what the person chose on the plan (runtime/ops_plan_level.py)
        model = route.get("review_model" if autonomy.last_review(t) else "work_model")
        if model and t.get("skill"):
            t["model"] = model
    if prefix:
        tasks = [dict(t, key=f"d{k}-{t['key']}", depends_on=[f"d{k}-{d}" for d in t["depends_on"]]) for t in tasks]
    return tasks


def _one_go(route: dict) -> bool:
    """Whether a large change of this route may be done in one go: when `security` was read as exactly False, else only when the
    person asked for one go on the plan and named the model of the review at its end. Not read counts as touched."""
    return route.get("security") is False or (route.get("form") == ONE_GO and bool(route.get("review_model")))


def _form(route: dict, name: str, level: str, root: str) -> dict:
    """What an entry of `levels` holds of the form of a large change: {} for a flow or a size with no choice of it, else "one_job"
    (true) when it is done in one go, "steps" (true) when the person asked for steps, and "forms": what they may ask for now.
    Both are offered whatever `security` says. Where it is not exactly False, one go needs a review ("needs_review", true),
    and "asked" (true) says that the person chose it there."""
    if level != flow_files.LEVELS[-1] or not flow_files.one_job_of(name, root):
        return {}
    needs = {} if route.get("security") is False else {"needs_review": True}
    if route.get("form") == STEPS:
        return {"steps": True, "forms": [ONE_GO], **needs}
    if _one_go(route):
        return {"one_job": True, "forms": [STEPS], **({"review": route["review_model"]} if route.get("review_model") else {}),
                **({"asked": True, **needs} if needs else {})}
    own = flow_files.one_job_of(name, root)[0] == name      # else the plan has those steps already
    return {"forms": [STEPS, ONE_GO] if own else [ONE_GO], **needs}


def level_of(route: dict, flow: dict, root: str) -> dict:
    """The level of one routed delivery of a flow with `by_level`: {"level", "reason", "by", "security", "offers"}. The level
    is the route's (the person's, or the one read from the request, runtime/change_level.py), else every step (`large`),
    and the reason says which. A size read with `security` true is every step.
    Hard limit: `small` is offered and taken only when the route's `security` is exactly False. offers lists the levels the
    person may choose, one per different set of tasks (empty when there is only one), and where `security` is not exactly False
    none whose tasks are those the plan has by itself. The form of a large change is in
    _form's keys."""
    security = route.get("security")
    level = route.get("level") if route.get("level") in flow_files.LEVELS else flow_files.LEVELS[-1]
    person, read = route.get("level_by") == "person", route.get("level_by") == "read"
    gated = flow_files.gated_skills(flow["tasks"], root)
    allowed = [v for v in flow_files.LEVELS if v != "small" or security is False]
    if security is not False:      # a size with the steps the plan has by itself is no choice of size: only a way out of the review or the steps asked for
        default = flow_files.at_level(flow["flow"], flow_files.LEVELS[-1], gated, root, one_job=False)["tasks"]
        allowed = [v for v in allowed if v == flow_files.LEVELS[-1]
                   or flow_files.at_level(flow["flow"], v, gated, root, one_job=False)["tasks"] != default]
    person = person and level in allowed      # a stored choice that is none any more is not the person's
    if level not in allowed or (security is True and not person):
        level = flow_files.LEVELS[-1]
    seen, offers = [], []
    for name in sorted(allowed, key=lambda v: v != level):   # the level in force stands for the ones with the same tasks
        tasks = flow_files.at_level(flow["flow"], name, gated, root, one_job=_one_go(route),
                                    steps=route.get("form") == STEPS)["tasks"]
        if tasks not in seen:
            seen.append(tasks)
            offers.append(name)
    reason = ("LEVEL_YOURS_SECURITY" if security is True else "LEVEL_YOURS") if person else "LEVEL_SECURITY" if security is True else "" if read else "LEVEL_NOT_READ"
    form = _form(route, flow["flow"], level, root)
    if form.get("asked"):
        reason = "LEVEL_ONE_GO_ASKED" if security is True or person else "LEVEL_ONE_GO_NOT_READ"      # the person knows it and went on: said in the place of why it was in steps
    return {"level": level, "reason": reason, "by": "person" if person else "read" if read else "default",
            "security": security,
            "offers": [v for v in flow_files.LEVELS if v in offers] if len(offers) > 1 else [],
            **form,
            **({"model": route["work_model"], "model_note": "MODEL_YOURS"} if route.get("work_model") else {}),
            **({"why": route["level_why"]} if read and route.get("level_why") else {})}


def with_sources(tasks: list, chosen: dict, forced) -> str | None:
    """Put the source ids a delivery's tasks receive in the tasks (key "sources", absent when none, so a plan with no source
    hashes as it did before): the ids the router chose for the skill of the task and for every task ("*"), then the ids an
    @mention forced. Returns the reason when the router named a skill that is not in the delivery, else None. The order is the
    order they were named; the plan hash covers the ids, and a new version of a source changes none of this."""
    skills = {t["skill"] for t in tasks if t.get("skill")}
    strange = sorted(k for k in chosen if k != "*" and k not in skills)
    if strange:
        return f"the router chose sources for a skill that is not in the plan: {', '.join(strange)}"
    for t in tasks:
        if t.get("step"):    # a step task receives no source: it names the ones it reads in its own arguments
            continue
        ids = []
        for i in list(chosen.get("*", [])) + list(chosen.get(t["skill"], [])) + list(forced or []):
            if i not in ids:
                ids.append(i)
        if ids:
            t["sources"] = ids
    return None


def _declared(skills, root: str) -> dict:
    """{skill: {"inputs", "outputs"}} of the skills of this checkout among these."""
    declared = {}
    for skill in sorted(set(skills)):
        try:
            meta = skill_meta.declared(os.path.join(root, "skills", skill))
        except skill_meta.SkillError:
            continue
        declared[skill] = {"inputs": meta["inputs"], "outputs": meta["outputs"]}
    return declared


def _required_rows(skill: str, root: str) -> list:
    """The inputs the skill requires (the rows of its `## Inputs` table, each a list of alternatives), as derive() reads them."""
    try:
        meta = skill_meta.declared(os.path.join(root, "skills", skill))
        with open(os.path.join(root, "skills", skill, "SKILL.md"), encoding="utf-8") as f:
            return flow_files.required_rows(f.read(), meta["inputs"])
    except (skill_meta.SkillError, OSError):
        return []


def _needed_refusal(skills: list, planned: list, refused: list, root: str, exists):
    """The first refused delivery (of refused: (record, the skills it asked for)) that writes a required input of one of these
    skills which the project does not have (exists) and no planned skill writes, as the record of the delivery that needs it,
    or None. An input a skill only may read takes nothing down, and neither does one of DONE_WITHOUT."""
    written = [o for d in _declared(planned, root).values() for o in d["outputs"]]
    for skill in skills:
        for row in _required_rows(skill, root):
            if any(path in DONE_WITHOUT or exists(path) or any(same_artifact(path, o) for o in written) for path in row):
                continue
            for record, theirs in refused:
                writes = [o for d in _declared(theirs, root).values() for o in d["outputs"]]
                if any(same_artifact(path, o) for path in row for o in writes):
                    return record
    return None


def combine(request: dict, routed: list, flows: dict, agent_skills: dict, root: str, *, pack, limits: dict,
            past: list, forced=(), project_language=None, imported, exists=lambda path: False, large=None, mark=None, most=None,
            models=None) -> dict:
    """One plan from the routes of the deliveries, in the order listed (decision P3). routed is [{"item", "route",
    "reply"}], route None when the router asked or gave no route line, else read_route() with "checked". A delivery
    whose route is not valid, or names a skill that cannot be run (NotRunnable, also kept as "not_runnable"), goes to "unrouted" with the whole reply and gets no task.
    So does a delivery that requires what such a delivery writes and the project does not have (exists(path), as derive() takes
    it): its "not_runnable" also holds "needs", the other delivery's words. A task depends on a task of an
    earlier delivery whose skill writes one of its inputs (the artifact contract); other deliveries do not wait for
    each other. Each task gets its agent (assign: agent_of, or imported_owner for an imported skill's task, whose reason is kept in
    `agent_why`; imported is the project's imported entries; None for every task when no area agent is configured). The language of a delivery's tasks is the request's own (the person's choice), else the one the
    router proposed for it (`language` of its route), else none; project_language is the project's setting, for the plan's line.
    large(tasks): what runtime/ops_large.py writes into the tasks of a delivery at the largest level, and says of their model.
    mark(tasks): what the caller writes into the tasks before the hash (ops_models.mark_no_limit). most, models: as in build().
    Returns {"plan": build(...) or None when no task, "tasks", "deliveries", "unrouted"}."""
    several = len(routed) > 1
    forced = list(forced or [])
    tasks, deliveries, unrouted, routes, lists, refusals, levels = [], [], [], [], [], [], []
    for k, entry in enumerate(routed, 1):
        route = entry.get("route")
        checked = (route or {}).get("checked") or {}
        if route is None or route.get("kind") != "route" or not checked.get("ok"):
            why = checked.get("why") or (route or {}).get("why") or "the router asked or named no route"
            unrouted.append({"item": entry["item"], "why": why, "reply": entry.get("reply") or ""})
            continue
        route = dict(route, title=request_title(request) if not several else title_of(entry["item"]))
        asked = [t["skill"] for t in flows[checked["flow"]]["tasks"] if t.get("skill")] if "flow" in checked else [checked["skill"]]
        try:
            level = None
            if "flow" in checked and flow_files.levels_of(checked["flow"], root):
                level = level_of(route, flows[checked["flow"]], root)
            mine = delivery_tasks(route, k, flows, root, pack, prefix=several, level=level and level["level"])
            if level:   # a step left out asks for nothing
                asked = [t["skill"] for t in mine if t.get("skill")]
            record = _needed_refusal(asked, [t["skill"] for t in tasks if t.get("skill")], refusals, root, exists)
        except NotRunnable as e:    # this delivery alone is left out, with those that read what it writes: the others still get their plan
            mine, record = None, e.record()
        if record is not None:
            refusals.append((dict(record, needs=entry["item"]), asked))
            unrouted.append({"item": entry["item"], "why": f"the skill {record['skill']} cannot be run yet",
                             "reply": entry.get("reply") or "", "not_runnable": record})
            continue
        refused = with_sources(mine, route.get("sources") or {}, forced)
        if refused:
            unrouted.append({"item": entry["item"], "why": refused, "reply": entry.get("reply") or ""})
            continue
        for t in mine:
            assign(t, agent_skills, imported=imported)
        if level and large and level["level"] == flow_files.LEVELS[-1]:
            told = large(mine)      # after the agents (one may have a model) and before the hash: the person approves the model
            # the warnings speak of large work: the size read, not the level `security` gives a small change, or the person's word
            if told.get("model_note") == "LARGE_CHOSEN" or level["by"] == "person" or route.get("size_read") == level["level"]:
                level.update(told)
            elif told.get("model_note") and route.get("size_read") is None:      # nobody read the size: it may be large
                level.update(told, model_note="MODEL_SIZE_UNKNOWN")
        language.with_language(mine, request.get("language") or route.get("language"))
        brief = mine[0]["key"] if "skill" in checked and checked["skill"] == BRIEF_SKILL else None
        deliveries.append({"item": entry["item"], "route": route["line"], "tasks": [t["key"] for t in mine],
                           "reroute_after": brief})
        tasks += mine
        if level:
            levels.append({"delivery": k, "item": entry["item"], **level})
        routes.append(route)
        lists.append(mine)
    _contract_deps(lists, _declared([t["skill"] for t in tasks if t.get("skill")], root))
    owner = owner_of(BACKLOG, root)
    full = dict(limits, max_subtasks=SUBTASKS_PER_PLAN,
                subtask_skills=[SUBTASK_SKILL] if owner and any(t.get("skill") == owner for t in tasks) else [])
    flow = routes[0]["checked"].get("flow") if len(routes) == 1 else DELIVERIES_FLOW if routes else None
    shown = None if several or not routes else {k: v for k, v in routes[0].items() if k not in ("checked", "title")}
    built = None
    if mark:
        mark(tasks)
    if tasks:
        built = build(request, tasks, shown, "router", full, past, flow=flow, deliveries=deliveries, unrouted=unrouted,
                      project_language=project_language, levels=levels, most=most, models=models)
    return {"plan": built, "tasks": tasks, "deliveries": deliveries, "unrouted": unrouted, "limits": full}


def _read_task(script: str, backlog_path: str, ident: str):
    """The JSON task.py prints for one task, or None when the backlog has no such task (exit 1). Any other failure:
    ValueError."""
    try:
        done = isolated.run_script(script, ["--backlog", backlog_path, "--id", ident], cwd=os.path.dirname(backlog_path),
                                   timeout=BACKLOG_TIMEOUT)
    except (OSError, subprocess.SubprocessError) as e:
        raise PlanRefusal(f"task {ident} of the backlog could not be read: {type(e).__name__}") from None
    if done.returncode == 1:
        return None
    try:
        found = json.loads(done.stdout) if done.returncode == 0 else None
    except ValueError:
        found = None
    if not isinstance(found, dict):
        raise PlanRefusal(f"task {ident} of the backlog could not be read: {_last_line(done)}")
    return found


def backlog_tasks(backlog_path: str, root=None) -> list:
    """The product backlog's tasks as proposed sub-tasks, in file order: each id whose status is `todo`, as a
    sub-task of the role `subtask` (runtime/roles.json). The ids are the lines of the backlog's text that define a
    task (BACKLOG_ID); each is read by one run of <root>/skills/<subtask skill>/scripts/task.py, which prints its title,
    status and dependencies as JSON, through runtime/isolated.py, so that no code of the skill runs in this process.
    A dependency is kept when it is an id of the file whose task is not done. The Milestone field is not read: it is
    not a review milestone. An unreadable file or a script that fails: ValueError."""
    try:
        with open(backlog_path, encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError) as e:
        raise PlanRefusal(f"the backlog {backlog_path} cannot be read: {type(e).__name__}") from None
    script = isolated.skill_script(CHECKOUT if root is None else root, SUBTASK_SKILL, "task.py")
    ids = list(dict.fromkeys(BACKLOG_TASK_LINE.findall(text)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=BACKLOG_JOBS) as pool:
        read = list(pool.map(lambda ident: _read_task(script, backlog_path, ident), ids))
    found = {ident: t for ident, t in zip(ids, read) if t is not None}
    out = []
    for ident, t in found.items():
        if t.get("status") != "todo":
            continue
        needs = [d for d, status in (t.get("dependencies") or {}).items() if d in found and status != "done"]
        out.append({"key": ident.lower(), "skill": SUBTASK_SKILL, "title": f"{ident}: {t['title']}",
                    "text": f"implement task {ident} of {BACKLOG}.", "depends_on": [d.lower() for d in needs],
                    "milestone": False})
    return out


def subtasks(limits: dict, existing_count: int, proposed: list, known=()) -> dict:
    """{"create": [...], "ask": [...]}. A proposed sub-task is created when its skill is in limits["subtask_skills"],
    the sub-tasks already added plus those put in create stay below limits["max_subtasks"], and every dependency is a
    task the request has (known) or one put in create; every other one goes to ask, and so does each of its
    dependents. limits come from the approved plan: absent keys allow nothing."""
    allowed, cap = list(limits.get("subtask_skills") or []), limits.get("max_subtasks") or 0
    create, ask = [], []
    for t in proposed:
        made = {c["key"] for c in create}
        deps_ok = all(d in made or d in set(known) for d in t["depends_on"])
        if t["skill"] in allowed and deps_ok and existing_count + len(create) < cap:
            create.append(t)
        else:
            ask.append(t)
    return {"create": create, "ask": ask}


if __name__ == "__main__":
    print(__doc__.strip(), file=sys.stdout if sys.argv[1:] in (["--help"], ["-h"]) else sys.stderr)
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
