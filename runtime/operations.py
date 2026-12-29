"""The table of operations: the one place that says what the operations layer (runtime/ops.py) offers to a shell.

A shell (the terminal's runtime/cli.py, the conversation's runtime/chat.py, the local service's runtime/service.py, the MCP
mode's runtime/mcp.py, the messaging bridge's runtime/messaging.py) derives what it accepts from
this table and spells nothing of its own: one row per operation, with its arguments, the channels that may call it
and whether it calls a model. Adding an operation adds one row here and one function in ops.py; adding a shell adds a
file. The channel rule is a column: a row lists the channels that may call it, and a row whose function takes the
channel (`channel_arg`) is told which one called it, so that code, not a prompt, refuses what a channel may not do
(an effect is approved with its hash, in the terminal or on the local page, or on a messaging app that the project's configuration grants that effect's word; never from the conversation or the MCP mode).

The channel policy (decisions M-8, M-12, M-13, POL-1, POL-2) is the second half of the file: GROUPS, GROUP_TEXT, DEFAULT_POLICY, BRAKES,
EFFECT_CHANNELS, GRANTS and the pure functions effective_groups, permitted, policy_allows, refusal and permissions. A project narrows a
channel's ceiling with named groups and widens it only by a grant of GRANTS; a policy is a named set of groups, a channel has a default
and on a messaging app each listed sender may have their own (`effective_groups(channel, cfg, sender)`). `refusal` is the one helper
every shell and the operations layer call, and contracts/runtime.md says where.

OPERATIONS and CHAT_OWN are pure literals (`ast.literal_eval` reads them: scripts/architecture_tables.py and a test
do, so that the generated tables and the shells cannot differ). A row:

  name         the terminal's verb and the conversation's command word (`run-next`, `/approve`)
  call         the function of ops.py that runs it
  args         the arguments, in the order the conversation reads them; each {"name": the function's parameter,
               "kind": int | str | text | file | list | flag | choice | pairs, "required": True, "flag": the terminal flag when it
               is not the name with hyphens, "word": True for a flag that may close a line of the conversation, "label": the placeholder in a help line, "choices": for a choice,
               "keeps": True on a list argument that, not given, keeps what is there; in the terminal the flag
               once with an empty value then clears it}.
               `text` is the terminal's --text / --text-file pair and, in the conversation, the rest of the line;
               `flag` is true when present; `pairs` is the handler's repeated --arg k=v; `file` is the path of a file the
               shell reads whole, as text, and the function takes the text; `list` is a repeated flag, the function takes
               the list
  channels     which channels may call it: "terminal", "chat", "page" (the local service, runtime/service.py: a route
               exists only for an operation whose row lists "page"; an operation that widens what an agent may do on
               its own, or that runs the next task by hand, lists "terminal" only), "mcp" (the MCP mode,
               runtime/mcp.py: a tool exists only for an operation whose row lists "mcp"; the reads, and the writes a
               model client may make: request, route, answer, release a draft and say; never approve, reject, cancel
               or retry, as a tool or typed into `say`, whose row takes the channel and does a command only when
               that command's row lists it), "messaging" (the messaging bridge, runtime/messaging.py: the reads, the
               writes a chat may make, and approve, reject, retry and cancel; code, not a prompt, narrows approve there:
               a plan only with its hash, an acceptance bound by the bridge to the card the person saw, an effect never)
  model        whether it calls a model: False, True, or the words that say when ("without --flow")
  help         one line: what it does
  channel_arg  (optional) the function takes `channel=<name>` and decides what that channel may do
  chat_reply   (optional) the key of the result the conversation shows instead of the whole result
  exclusive    (optional) whether a shell gives the operation the project's model slot (one job that calls a model at a
               time); default `bool(model)`. False for `dispatch` and `run-task`, which start task runs beside one another
               and beside the router's run
  job          (optional) true when the operation calls a model or a platform, so that it may take minutes: the local
               service starts it in a thread and answers at once with a job to ask for again, instead of holding the
               request open. It is the one source of "returns a job"; every row whose `model` is not False has it
  alone        (optional, with "job") one job of a project at a time holds this word: a second one is refused until the
               first ended. "media-set" holds it per video (the set of one video), "sounds" per project.
  queues       (optional) true when the operation, while a run of the project is in progress, records its call and
               answers `{"queued": true}` instead of refusing, and the local service routes it when the run ends
               (`say`, `route`); only for a channel that drains the queue (ops_say.QUEUING_CHANNELS: the page), every
               other channel is refused as before, so such a row also takes the channel (`channel_arg`). The service
               lets such a job start while another job holds the model slot, so the operation itself finds the
               router's lock held and queues
  exit_unless  (optional) [key, value]: the terminal prints the result and exits 1 unless result[key] == value (a
               result that says the model did not answer is not a failure of the operation, and is still printed)
  natural      what a line in the person's own words may do with the operation: the REGISTRY (PLAN-BRAIN section 4.2, package CB-0). A pure literal on every row:
                 class     R, N, W, D, E, G or work (the classes below: the one literal that says what a line may do with the operation)
                 since     the catalog version the row is served from (see LINE_CATALOG); a number above it keeps the row out of every catalog, its class still holding
                 order     the place of the row in the served catalog and in `natural.NATURAL` (1 to 99 today, unique, frozen: the model reads the catalog in this order, and the
                           order is part of the hash an enabling entry pins; a new row takes the next number)
                 privacy   own (the platform's own state), account (the person's mail, calendar, files or tasks) or off-host (the line or the person's data leaves to a third
                           party beyond the daily route: `research`, `ask`)
                 cost      none, provider (a live read or write through a provider) or model (a metered model call: the row's `model` column is not False)
                 what      the text the catalog of version 1 serves, verbatim
                 about     the text written for the model, served from version 2 (at most 300 characters; no address, no name, no long number)
                 slots     {slot the interpreter fills: {"kind": int | ints | word | span | when, "param": the parameter of the operation it fills, "since": version}}, in the
                           order the catalog lists them (a slot is never served before its row; a row of `since` 2 holds slots of `since` 2)
               `runtime/registry.py` is the one reader for the layers above; `natural.CLASSES` and `natural.NATURAL` are views of these records

The functions are pure and use the standard library only. Runs on Python 3.9: python3 runtime/operations.py --help
"""
from __future__ import annotations

import os
import re
import shlex
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import typed_command  # noqa: E402  (the same folder: the word of a typed command)

TERMINAL = "python3 runtime/cli.py"             # the relative form, in a text stored before it is shown (no checkout to name)
KEYRING_PIN = "keyring==25.7.0"                 # the secret-store library the providers pin (providers/secrets/resolver.py)
UV_PREFIX = f"uv run --with {KEYRING_PIN}"
UV_MARK = "WORKBENCH_STARTED_WITH_UV"           # "1" or "0" says how the process was started, over what its interpreter shows
HELP_HEAD = "Commands, one per line; any other line is a request for the planning agent, or the answer to its question:"
HELP_WIDTH = 27

# The classes (contracts/runtime.md, "Natural requests"; every row's `natural.class`):
#
#   R  a read: runs at once, checked by the policy as the typed command is
#   N  a notice or an own write of the person's (a reminder): runs at once; a choice of the interpreter's, or a time a model normalised, asks first
#   W  a confirmed write (cancel, stop, retry, a routine's brakes and edits, a held file): never run from a line; the reply is the exact command to send
#   D  a decision (approve, reject, release, answer, go ahead): never decided from a line; the reply points to its card, which is sent again
#   E  an effect on the person's own accounts (a calendar event, an e-mail, a file in their drive): never run from a line; the reply is the exact operation to
#      run, which ends in a card of the exact content (package NR-5 routes a line into them with slots)
#   G  gated elsewhere (consent, mode, model, configuration, sources, the instructions, the terminal's own verbs): never run; the reply names the place and
#      the exact command
#   work  the planning agent's own work (say, request, route) and `ask`, which only the interpreter's operation `ask` reaches
#
# A slot's kind: int (digits written in the line), ints (several integers, each written in the line), word (a piece of the line as it is written: an id, a path), span (a
# span of the normalised line: a text), when (a time, normalised).

# The catalog version a line may reach (PLAN-BRAIN section 4.2, SPEC-CATALOG-BATCH OPEN-CB-3). `natural.NATURAL` and the served catalog (runtime/interpreter_catalog.py) show only the
# rows and the slots whose `since` is at most this number; `natural.CLASSES` keeps every row (a class is a property of the operation on every path, so a typed command of a row of
# a later version works at once). The served catalog is byte for byte the one the newest enabling entry pins (runtime/interpreter_enable.json), so the interpreter stays on.
# Package CB-9 (2026-10-28) raised it from 1 to 2, together with the served catalog and ONE new dated enabling entry (a draft pull request, decided by the maintainer after one measurement); at 1 the
# catalog is the one of the entry before it (`interpreter_catalog.py --version 1 --print`).
# Package MAIL-SUMMARY-FLIP (2026-10-31) raised it from 2 to 3: the row `mail-ask` and its slots are served, and the texts of `mail-read` and `ask` say when to choose `mail-ask`. A draft pull request that
# no one merges before the maintainer's paid runs (the arm of the flip, the lab cases of `asst-answer`). The `about` texts of `mail-read` and `ask` changed with it, so `--version 2 --print` no longer
# writes the catalog CB-9 served byte for byte (its hash stays pinned as history, `interpreter_catalog_cb9`); the catalog of version 1 is worded with `what` and is unchanged.
# Package P5 (2026-11-05, SPEC-P5-CATALOG-V4) raised it from 3 to 4: `items` is the mail and a new read `agenda` is the calendar, the texts of the routine and event rows say a routine is a routine and a series is
# an event, `file-ask` and `ask` say a name that looks like a file's is a file, and the six mail act ops serve the slot `service` (the account word). A draft pull request that no one merges before the measurement
# (the probe entry of runtime/interpreter_enable.json). The `about` texts of `items` and of the rows above changed with it, so `--version 3 --print` no longer writes the catalog MAIL-SUMMARY-FLIP served byte
# for byte (its hash stays pinned as history, `interpreter_catalog_mail_ask`; the copy is evals/interpreter/replay/catalogs/catalog-aed31af3.json).
LINE_CATALOG = 4

OPERATIONS = (
    {"name": "request", "call": "request",
     "args": ({"name": "text", "kind": "text", "required": True}, {"name": "flow", "kind": "str"},
              {"name": "title", "kind": "str"}, {"name": "after", "kind": "int"}, {"name": "model", "kind": "str"},
              {"name": "language", "kind": "str"}),
     "channels": ("terminal", "page", "mcp"), "model": False,
     "help": "record what you want; with a flow, plan it from the flow file, else it waits for its route; with after, run it after that request; with model, run its tasks on that model (an id of the gate file, or auto); with language, write its deliverables in that language (a tag such as en or pt-BR; else the project's language setting)",
     "natural": {"class": "work", "since": 1, "order": 97, "privacy": "own", "cost": "none",
                 "what": "record what the person wants",
                 "about": "Record what the person wants as a request of the platform's own work.",
                 "slots": {}}},
    {"name": "route", "call": "route",
     "args": ({"name": "request_id", "kind": "int", "required": True, "flag": "request"}, {"name": "flow", "kind": "str"},
              {"name": "params", "kind": "list", "flag": "param"}),
     "channels": ("terminal", "page", "mcp"), "model": "without --flow", "job": True, "channel_arg": True, "queues": True,
     "help": "plan a request that waits for its route: one run of the light router, or the plan of a flow file of the workbench or of the project (with --param name=value, repeated, for the flow's parameters; a file parameter names a file stage-file handed over); on the page, while a run is in progress, the request is queued",
     "natural": {"class": "work", "since": 1, "order": 98, "privacy": "own", "cost": "model",
                 "what": "plan a request",
                 "about": "Plan a request: one run of the router, or the plan of a flow.",
                 "slots": {}}},
    {"name": "route-queued", "call": "route_queued", "args": (), "channels": ("terminal",), "model": True, "job": True,
     "help": "route the oldest queued line or request, when no run is in progress (the local service calls it every few seconds)",
     "natural": {"class": "G", "since": 1, "order": 91, "privacy": "own", "cost": "model",
                 "what": "route the oldest queued line",
                 "about": "Route the oldest queued line or request.",
                 "slots": {}}},
    {"name": "status", "call": "status", "args": (), "channels": ("terminal", "chat", "page", "mcp", "messaging"), "model": False, "channel_arg": True,
     "help": "requests, tasks and what waits for you",
     "natural": {"class": "R", "since": 1, "order": 1, "privacy": "own", "cost": "none",
                 "what": "where the work stands",
                 "about": "Choose this for where the platform's own work stands (its requests, its tasks, what waits for the person); not the person's own to-do list, mail or calendar.",
                 "slots": {}}},
    {"name": "task", "call": "task",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"},),
     "channels": ("terminal", "page", "mcp", "messaging"), "model": False, "channel_arg": True,
     "help": "one task or request with its runs and its pending decisions",
     "natural": {"class": "R", "since": 1, "order": 4, "privacy": "own", "cost": "none",
                 "what": "one task or request with its runs",
                 "about": "Choose this for one task or request of the platform's own work, with its runs; id is the number the line writes. Not an item of the person's own to-do list.",
                 "slots": {"id": {"kind": "int", "param": "task_id", "since": 1}}}},
    {"name": "flows", "call": "flows", "args": (), "channels": ("terminal", "page", "mcp"), "model": False,
     "help": "the flows: the files of this checkout and of the project (docs/workbench/flows/), with their titles, how many tasks each holds, their parameters, step kinds and the result of the flow check",
     "natural": {"class": "R", "since": 1, "order": 15, "privacy": "own", "cost": "none",
                 "what": "the flows the project can run",
                 "about": "Choose this to list the flows the project can run.",
                 "slots": {}}},
    {"name": "flow-check", "call": "check_flow",
     "args": ({"name": "flow", "kind": "str", "required": True},),
     "channels": ("terminal", "page", "mcp"), "model": False,
     "help": "the flow check of one flow: a task that requires the web must not receive sources; for a skill that reads a research brief the check offers the split the code makes. It writes nothing",
     "natural": {"class": "R", "since": 1, "order": 16, "privacy": "own", "cost": "none",
                 "what": "the check of one flow",
                 "about": "Choose this for the check of one flow; flow is its name as the line writes it.",
                 "slots": {"flow": {"kind": "word", "param": "flow", "since": 1}}}},
    {"name": "flow-save", "call": "flow_save",
     "args": ({"name": "name", "kind": "str", "required": True},
              {"name": "pending_id", "kind": "int", "flag": "id"}, {"name": "flow", "kind": "str"}, {"name": "title", "kind": "str"},
              {"name": "split", "kind": "flag"}, {"name": "replace", "kind": "flag"}),
     "channels": ("terminal", "page"), "model": False,
     "help": "save an approved plan (--id) or a flow already there (--flow) as the flow --name of this project (docs/workbench/flows/); the flow check runs first and a finding refuses it, unless --split makes the code-made split; an existing file is replaced only with --replace",
     "natural": {"class": "G", "since": 1, "order": 70, "privacy": "own", "cost": "none",
                 "what": "save an approved plan as a flow",
                 "about": "Choose this to save an approved plan as a flow of the project.",
                 "slots": {}}},
    {"name": "stage-file", "call": "stage_file",
     "args": ({"name": "request_id", "kind": "int", "required": True, "flag": "request", "label": "request id"},
              {"name": "file", "kind": "str", "required": True}),
     "channels": ("terminal", "page"), "model": False,
     "help": "copy one file of yours for a request that waits for its plan, so that a flow with a file parameter can name it and its plan carry the file's hash (the plan's approval moves it into the task that reads it)",
     "natural": {"class": "G", "since": 1, "order": 71, "privacy": "own", "cost": "none",
                 "what": "hand a file over for a request's plan",
                 "about": "Choose this to hand a file over for a request's plan.",
                 "slots": {}}},
    {"name": "config", "call": "config", "args": (), "channels": ("terminal", "page"), "model": False,
     "help": "the configuration's path and hash, whether you accepted it, the data folder, the profiles of the channels and senders, and what the file widens (the list whose hash accept-config --widen takes); it never refuses",
     "natural": {"class": "G", "since": 1, "order": 56, "privacy": "own", "cost": "none",
                 "what": "the configuration and its hash",
                 "about": "The project's configuration and its hash.",
                 "slots": {}}},
    {"name": "progress", "call": "progress", "args": ({"name": "since", "kind": "str"},),
     "channels": ("terminal", "chat", "page", "mcp", "messaging"), "model": False, "channel_arg": True, "chat_reply": "text",
     "help": "where the work stands and what happened (since: 7d, <n>d or YYYY-MM-DD)",
     "natural": {"class": "R", "since": 1, "order": 2, "privacy": "own", "cost": "none",
                 "what": "what happened lately",
                 "about": "Choose this for what the platform's own work did lately; since is the span the line gives, as written (7d, or a date). Not the person's own to-do list.",
                 "slots": {"since": {"kind": "word", "param": "since", "since": 1}}}},
    {"name": "pending", "call": "pending",
     "args": ({"name": "pending_id", "kind": "int", "flag": "id"},),
     "channels": ("terminal", "chat", "page", "mcp", "messaging"), "model": False, "channel_arg": True,
     "help": "what waits for you; with an id, that decision whole (the MCP mode and a messaging reader without the group ask-mail do not see the current text of an event a calendar card shows, nor the addresses, the subject, the text and the attachment names of an e-mail card)",
     "natural": {"class": "R", "since": 1, "order": 3, "privacy": "own", "cost": "none",
                 "what": "what waits for the person; with an id, that decision",
                 "about": "Choose this to list what waits for the person's decision (plans, questions, cards); id, a number written in the line, shows that one decision whole. It decides nothing; not a to-do list.",
                 "slots": {"id": {"kind": "int", "param": "pending_id", "since": 1}}}},
    {"name": "answer", "call": "answer_proposing",
     "args": ({"name": "pending_id", "kind": "int", "required": True, "flag": "id"},
              {"name": "text", "kind": "text", "required": True},
              {"name": "with_comments", "kind": "flag", "flag": "with-comments"}),
     "channels": ("terminal", "chat", "page", "mcp", "messaging"), "model": False, "channel_arg": True,
     "help": "answer a pending decision; the answer to a question may come back with a proposal (instruction_proposal) to add your own line to the project's instructions, which is added only by instructions-add, from the terminal or the page",
     "natural": {"class": "D", "since": 1, "order": 37, "privacy": "own", "cost": "none",
                 "what": "answer a question a task asked (from its card)",
                 "about": "Answer a question a task asked, from its card; id is the card's number.",
                 "slots": {"id": {"kind": "int", "param": "pending_id", "since": 1}}}},
    {"name": "release", "call": "release",
     "args": ({"name": "pending_id", "kind": "int", "required": True, "flag": "id"}, {"name": "send_back", "kind": "flag", "flag": "send-back"}),
     "channels": ("terminal", "chat", "page", "mcp", "messaging"), "model": False, "channel_arg": True, "job": True,
     "help": "release a delivery (it stays a draft)",
     "natural": {"class": "D", "since": 1, "order": 36, "privacy": "own", "cost": "none",
                 "what": "release a delivery (from its card)",
                 "about": "Release a delivery from its card; id is the card's number.",
                 "slots": {"id": {"kind": "int", "param": "pending_id", "since": 1}}}},
    {"name": "approve", "call": "approve",
     "args": ({"name": "pending_id", "kind": "int", "required": True, "flag": "id"}, {"name": "sha256", "kind": "str"},
              {"name": "go_ahead", "kind": "list", "flag": "go-ahead"}),
     "channels": ("terminal", "chat", "page", "messaging"), "model": False, "channel_arg": True, "job": True,
     "help": "approve a plan or an acceptance (a plan: --go-ahead <task key>, repeated, drops that task's derived waits); an effect is approved with its hash, in the terminal, on the page, or on a messaging app the project grants that effect's word (from a card that carried the whole text)",
     "natural": {"class": "D", "since": 1, "order": 34, "privacy": "own", "cost": "none",
                 "what": "approve a plan or an acceptance (from its card)",
                 "about": "Approve a plan or an acceptance from its card; id is the card's number.",
                 "slots": {"id": {"kind": "int", "param": "pending_id", "since": 1}}}},
    {"name": "reject", "call": "reject",
     "args": ({"name": "pending_id", "kind": "int", "required": True, "flag": "id"}, {"name": "note", "kind": "str"}),
     "channels": ("terminal", "chat", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "reject a plan, an acceptance or an effect",
     "natural": {"class": "D", "since": 1, "order": 35, "privacy": "own", "cost": "none",
                 "what": "reject a decision (from its card)",
                 "about": "Reject a decision from its card; id is the card's number.",
                 "slots": {"id": {"kind": "int", "param": "pending_id", "since": 1}}}},
    {"name": "plan-level", "call": "plan_level",
     "args": ({"name": "pending_id", "kind": "int", "required": True, "flag": "id"}, {"name": "sha256", "kind": "str", "required": True},
              {"name": "level", "kind": "choice", "choices": ("small", "standard", "large")},
              {"name": "delivery", "kind": "int"}, {"name": "form", "kind": "choice", "choices": ("steps", "one-go")},
              {"name": "model", "kind": "str"}, {"name": "review", "kind": "str"}),
     "channels": ("terminal",), "model": False, "channel_arg": True,
     "help": "change a plan before you approve it: the size of the change (--level small, standard or large), or a large one in steps and not in one go (--form steps, or one-go, which needs --review where the change may touch security), the model that does the work (--model, or auto), a review at the end of a large job (--review <model>, or off); --delivery for a request of several: a new plan replaces the old one, which can no longer be approved",
     "natural": {"class": "G", "since": 5, "order": 218, "privacy": "own", "cost": "none",
                 "what": "change the size of a plan (from its card)",
                 "about": "Change the size of the change of a plan, from its card; id is the card's number.",
                 "slots": {}}},
    {"name": "posts-by-hand", "call": "posts_by_hand",
     "args": ({"name": "handover_id", "kind": "str", "flag": "handover", "label": "post id"},),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "the posts to publish by hand, with their day and time and whether each is posted; with --handover, one whole: its text, first comment and image, ready to copy",
     "natural": {"class": "G", "since": 5, "order": 229, "privacy": "own", "cost": "none",
                 "what": "the posts to publish by hand",
                 "about": "List the posts the person publishes by hand, or show one whole.",
                 "slots": {}}},
    {"name": "posted", "call": "posted",
     "args": ({"name": "handover_id", "kind": "str", "required": True, "flag": "handover", "label": "post id"},
              {"name": "address", "kind": "str", "required": True}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "record the address of a post you published by hand (--handover, --address); it publishes nothing",
     "natural": {"class": "G", "since": 5, "order": 230, "privacy": "own", "cost": "none",
                 "what": "say that a post was published, with its address",
                 "about": "Record the address of a post the person published by hand.",
                 "slots": {}}},
    {"name": "retry", "call": "retry",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"},
              {"name": "by_hand", "kind": "flag", "flag": "by-hand"}, {"name": "go_on", "kind": "flag", "flag": "go-on", "word": True}),
     "channels": ("terminal", "chat", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "make a failed or blocked task ready again",
     "natural": {"class": "W", "since": 1, "order": 27, "privacy": "own", "cost": "none",
                 "what": "make a failed or blocked task ready again",
                 "about": "Choose this to make a failed or blocked task of the platform's own work ready again; id is the task's number written in the line.",
                 "slots": {"id": {"kind": "int", "param": "task_id", "since": 1}}}},
    {"name": "go-ahead", "call": "go_ahead",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"},
              {"name": "drop_after", "kind": "flag", "flag": "drop-after"}),
     "channels": ("terminal", "page"), "model": False,
     "help": "go ahead on a task that waits for another request's task: its derived waits end (with drop-after, its after wait)",
     "natural": {"class": "D", "since": 1, "order": 38, "privacy": "own", "cost": "none",
                 "what": "go ahead on a task that waits for another request",
                 "about": "Go ahead on a task that waits for another request; id is the task's number.",
                 "slots": {"id": {"kind": "int", "param": "task_id", "since": 1}}}},
    {"name": "cancel", "call": "cancel",
     "args": ({"name": "request_id", "kind": "int", "required": True, "flag": "request", "label": "request id"},),
     "channels": ("terminal", "chat", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "cancel a request at any moment, even while a task of it runs: the run is ended and returns nothing, what it used so far is spent",
     "natural": {"class": "W", "since": 1, "order": 25, "privacy": "own", "cost": "none",
                 "what": "cancel a request",
                 "about": "Choose this to cancel a request of the platform's own work; id is the request's number written in the line. Not a reminder (reminder-forget) and not a calendar event (event-cancel).",
                 "slots": {"id": {"kind": "int", "param": "request_id", "since": 1}}}},
    {"name": "stop-task", "call": "stop_task",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"},),
     "channels": ("terminal", "chat", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "stop one running task: its run is ended and returns nothing, the task is blocked, and retry resumes it",
     "natural": {"class": "W", "since": 1, "order": 26, "privacy": "own", "cost": "none",
                 "what": "stop a running task",
                 "about": "Choose this to stop a task of the platform's own work that is running; id is the task's number written in the line. Not an item of a to-do list.",
                 "slots": {"id": {"kind": "int", "param": "task_id", "since": 1}}}},
    {"name": "deps", "call": "deps", "args": (), "channels": ("terminal",), "model": False,
     "help": "install the dependency sets of runtime.json, by code",
     "natural": {"class": "G", "since": 1, "order": 76, "privacy": "own", "cost": "none",
                 "what": "install the dependency sets",
                 "about": "Install the dependency sets the platform needs.",
                 "slots": {}}},
    {"name": "run-next", "call": "run_next", "args": ({"name": "model", "kind": "str"}, {"name": "past_the_limit", "kind": "flag", "flag": "past-the-limit"}),
     "channels": ("terminal",), "model": True, "job": True,
     "help": "run the next ready task: one skill, once, on the model chosen for it (or the one you name with --model); at an agent's daily limit it starts nothing, unless you give --past-the-limit",
     "natural": {"class": "G", "since": 1, "order": 77, "privacy": "own", "cost": "model",
                 "what": "run the next ready task",
                 "about": "Choose this to run the next task that is ready.",
                 "slots": {}}},
    {"name": "run-task", "call": "run_task",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"},
              {"name": "model", "kind": "str"}, {"name": "past_the_limit", "kind": "flag", "flag": "past-the-limit"}),
     "channels": ("terminal",), "model": True, "job": True, "exclusive": False,
     "help": "run one named task in this process; the dispatcher starts it, a person uses run-next",
     "natural": {"class": "G", "since": 1, "order": 78, "privacy": "own", "cost": "model",
                 "what": "run one named task",
                 "about": "Choose this to run one named task.",
                 "slots": {}}},
    {"name": "run-step", "call": "run_step",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"},
              {"name": "unattended", "kind": "flag"}),
     "channels": ("terminal",), "model": False,
     "help": "run one named step task in this process, no model: what the dispatcher starts (with --unattended, which asks again for the brake and the kind's flag) for a step task of a kind it may start on its own (ingest, and the kinds that follow); a flow can hold a step task since P6a",
     "natural": {"class": "G", "since": 1, "order": 79, "privacy": "own", "cost": "none",
                 "what": "run one named step task",
                 "about": "Choose this to run one named step task.",
                 "slots": {}}},
    {"name": "other-model", "call": "other_model",
     "args": ({"name": "model", "kind": "str", "required": True}, {"name": "price", "kind": "str"},
              {"name": "price_source", "kind": "str", "flag": "price-source"}, {"name": "limit_usd", "kind": "str", "flag": "limit-usd"},
              {"name": "limit_use", "kind": "int", "flag": "limit-use"}, {"name": "web", "kind": "flag"},
              {"name": "remove", "kind": "flag"}, {"name": "accept", "kind": "flag"}),
     "channels": ("terminal",), "model": False, "channel_arg": True,
     "help": "add a model the workbench has not tested to this project, by its full id: it shows the price, the limit of one task and the command that accepts it; --accept writes it and accepts the configuration's hash; --remove takes it out",
     "natural": {"class": "G", "since": 5, "order": 227, "privacy": "own", "cost": "none",
                 "what": "add a model of your choice to the project",
                 "about": "Add a model of your choice to the project.",
                 "slots": {}}},
    {"name": "accept-config", "call": "accept_config",
     "args": ({"name": "sha256", "kind": "str", "required": True},
              {"name": "adopt_sources", "kind": "flag", "flag": "adopt-sources"},
              {"name": "widen", "kind": "str"}),
     "channels": ("terminal",), "model": False,
     "help": "record the hash of runtime.json you accept; --adopt-sources also lets this project take over a sources folder marked for another; a file that gives a channel or a listed sender a group the accepted file did not effectively give it (a grant, a group such as release or retry, a sender moved to a wider profile) is accepted only with --widen <the sha256 of the widening list that config shows>",
     "natural": {"class": "G", "since": 1, "order": 57, "privacy": "own", "cost": "none",
                 "what": "accept the configuration's hash",
                 "about": "Accept the configuration's hash, so that the configuration takes effect.",
                 "slots": {}}},
    {"name": "proof", "call": "proof", "args": ({"name": "skill", "kind": "str"},),
     "channels": ("terminal",), "model": False,
     "help": "the model each skill in use would run on when nothing chooses one, with its band, price and expected cost on every model, and the two checks",
     "natural": {"class": "G", "since": 1, "order": 80, "privacy": "own", "cost": "none",
                 "what": "the model each skill would run on",
                 "about": "Choose this to show the model each skill would run on, from its proof.",
                 "slots": {}}},
    {"name": "verdict", "call": "verdict",
     "args": ({"name": "run_id", "kind": "int", "required": True, "flag": "run"},
              {"name": "word", "kind": "str", "required": True}),
     "channels": ("terminal", "page"), "model": False,
     "help": "record your verdict on what one run delivered (worked, corrected or failed)",
     "natural": {"class": "G", "since": 1, "order": 75, "privacy": "own", "cost": "none",
                 "what": "record a verdict on a run",
                 "about": "Choose this to record the person's verdict on a run.",
                 "slots": {}}},
    {"name": "sync", "call": "sync",
     "args": ({"name": "dry_run", "kind": "flag", "flag": "dry-run"},
              {"name": "take", "kind": "choice", "choices": ("page", "project")}, {"name": "path", "kind": "str"}),
     "channels": ("terminal", "page"), "model": False, "job": True,
     "help": "mirror the tasks with the task board and the documents with the documents platform",
     "natural": {"class": "G", "since": 1, "order": 72, "privacy": "own", "cost": "provider",
                 "what": "mirror the tasks and the documents",
                 "about": "Choose this to mirror the platform's tasks with its task board and its documents with the documents platform; the board is the platform's own, not the person's to-do list.",
                 "slots": {}}},
    {"name": "hand-over", "call": "hand_over",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task"},
              {"name": "file", "kind": "str", "required": True}),
     "channels": ("terminal", "page"), "model": False,
     "help": "copy one file of yours into a task's file drop",
     "natural": {"class": "G", "since": 1, "order": 73, "privacy": "own", "cost": "none",
                 "what": "copy a file into a task's file drop",
                 "about": "Choose this to copy a file into a task's file drop.",
                 "slots": {}}},
    {"name": "set-mode", "call": "set_mode",
     "args": ({"name": "agent", "kind": "str", "required": True}, {"name": "mode", "kind": "str", "required": True},
              {"name": "accept", "kind": "flag"}, {"name": "consent", "kind": "flag"}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "set one area agent's autonomy mode in runtime.json (for the agent `runtime`, the owner of step tasks, only stopped or autonomous: the brake of step tasks, kept in the store); --accept (terminal only) also accepts the hash it makes, when the file was the accepted one before; --consent (terminal only) is the consent an autonomous agent with a model fixed needs, and is distinct from --accept",
     "natural": {"class": "G", "since": 1, "order": 54, "privacy": "own", "cost": "none",
                 "what": "move an agent's autonomy mode",
                 "about": "Move an agent's autonomy mode.",
                 "slots": {}}},
    {"name": "set-model", "call": "set_model",
     "args": ({"name": "agent", "kind": "str", "required": True}, {"name": "model", "kind": "str", "required": True},
              {"name": "accept", "kind": "flag"}, {"name": "consent", "kind": "flag"}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "fix one area agent to a model (an id of the gate file, auto, or default) in runtime.json; --accept (terminal only) accepts the hash; --consent (terminal only, distinct from --accept) is, for an agent in an autonomous mode, your consent after the warning: its reviews on that model are released by the mode and recorded as autonomy by consent",
     "natural": {"class": "G", "since": 1, "order": 55, "privacy": "own", "cost": "none",
                 "what": "fix an agent to a model",
                 "about": "Fix an agent to one model.",
                 "slots": {}}},
    {"name": "give-consent", "call": "give_consent",
     "args": ({"name": "agent", "kind": "str", "required": True}, {"name": "model", "kind": "str", "required": True},
              {"name": "mode", "kind": "str", "required": True}, {"name": "config_sha256", "kind": "str", "required": True},
              {"name": "warning_sha256", "kind": "str", "required": True}),
     "channels": ("page",), "model": False, "channel_arg": True,
     "help": "the page gives your consent for one area agent in an autonomous mode: it sends the model, the mode, the hash of the configuration it read and the hash of the warning it showed; only that consent is recorded and accepted. In the terminal the consent is set-model --consent",
     "natural": {"class": "G", "since": 1, "order": 53, "privacy": "own", "cost": "none",
                 "what": "the consent an autonomous agent needs",
                 "about": "The consent an autonomous agent needs before it works on its own.",
                 "slots": {}}},
    {"name": "approve-policy", "call": "approve_policy",
     "args": ({"name": "file", "kind": "str", "required": True}, {"name": "agent", "kind": "str", "required": True},
              {"name": "sha256", "kind": "str"}, {"name": "expires", "kind": "str"}, {"name": "what", "kind": "str"}),
     "channels": ("terminal",), "model": False, "channel_arg": True,
     "help": "approve a policy file for one area agent (a standing approval)",
     "natural": {"class": "G", "since": 1, "order": 81, "privacy": "own", "cost": "none",
                 "what": "a standing approval of a policy file",
                 "about": "A standing approval of a policy file.",
                 "slots": {}}},
    {"name": "revoke-policy", "call": "revoke_policy",
     "args": ({"name": "approval_id", "kind": "int", "required": True, "flag": "id"},),
     "channels": ("terminal",), "model": False,
     "help": "end a standing approval",
     "natural": {"class": "G", "since": 1, "order": 82, "privacy": "own", "cost": "none",
                 "what": "end a standing approval",
                 "about": "Choose this to end a standing approval.",
                 "slots": {}}},
    {"name": "standing", "call": "standing",
     "args": ({"name": "policy", "kind": "str", "required": True},),
     "channels": ("terminal",), "model": False,
     "help": "whether an active standing approval covers a policy now; it executes nothing",
     "natural": {"class": "G", "since": 1, "order": 83, "privacy": "own", "cost": "none",
                 "what": "whether a standing approval covers a policy",
                 "about": "Whether a standing approval covers a policy.",
                 "slots": {}}},
    {"name": "execute-under-policy", "call": "execute_under_policy",
     "args": ({"name": "policy", "kind": "str", "required": True},
              {"name": "effect_file", "kind": "str", "required": True, "flag": "effect-file"},
              {"name": "replay_log", "kind": "str", "flag": "replay-log"}),
     "channels": ("terminal",), "model": False,
     "help": "execute an effect a handler wrote, inside the bounds of a standing approval; with --replay-log, only check it",
     "natural": {"class": "G", "since": 1, "order": 84, "privacy": "own", "cost": "none",
                 "what": "execute an effect inside a standing approval",
                 "about": "Execute an effect inside a standing approval.",
                 "slots": {}}},
    {"name": "contained-run", "call": "contained_run",
     "args": ({"name": "skill", "kind": "str", "required": True},
              {"name": "prompt", "kind": "file", "required": True, "flag": "prompt-file"},
              {"name": "out_dir", "kind": "str", "required": True, "flag": "out"},
              {"name": "platforms", "kind": "list", "flag": "platform"},
              {"name": "timeout", "kind": "int", "flag": "timeout-seconds"}),
     "channels": ("terminal",), "model": True, "job": True, "exit_unless": ("status", "ok"),
     "help": "run one skill of an area agent's pack in the container on the artifacts it declares; only its reply comes out",
     "natural": {"class": "G", "since": 1, "order": 85, "privacy": "own", "cost": "model",
                 "what": "run one skill in the container",
                 "about": "Run one skill in the container.",
                 "slots": {}}},
    {"name": "dispatch", "call": "dispatch", "args": (), "channels": ("terminal", "page"), "model": True, "job": True,
     "channel_arg": True, "exclusive": False,
     "help": "one round of the dispatcher: the handlers' ticks, the releases by a mode, the ready tasks the rules allow, each a process of its own; the terminal waits for them, the page returns at once",
     "natural": {"class": "G", "since": 1, "order": 74, "privacy": "own", "cost": "model",
                 "what": "one round of the dispatcher",
                 "about": "Choose this to run one round of the dispatcher, which starts the tasks that are ready.",
                 "slots": {}}},
    {"name": "poll", "call": "poll", "args": (), "channels": ("terminal",), "model": False,
     "help": "the short job: mirrors, expired approvals, the state file's generated lines, the releases",
     "natural": {"class": "G", "since": 1, "order": 86, "privacy": "own", "cost": "provider",
                 "what": "the short job",
                 "about": "The short job: mirrors, expired approvals, the state file's generated lines and the releases.",
                 "slots": {}}},
    {"name": "handler", "call": "handler_call",
     "args": ({"name": "name", "kind": "str", "required": True}, {"name": "verb", "kind": "str", "required": True},
              {"name": "args", "kind": "pairs", "flag": "arg"}),
     "channels": ("terminal",), "model": False, "job": True,
     "help": "start one verb of a handler that runtime.json names",
     "natural": {"class": "G", "since": 1, "order": 87, "privacy": "own", "cost": "provider",
                 "what": "start one verb of a handler",
                 "about": "Start one verb of a handler that the runtime configuration names.",
                 "slots": {}}},
    {"name": "pin", "call": "pin", "args": (), "channels": ("terminal",), "model": False,
     "help": "write the pin of the dispatcher's two jobs",
     "natural": {"class": "G", "since": 1, "order": 88, "privacy": "own", "cost": "none",
                 "what": "write the pin of the dispatcher's jobs",
                 "about": "Write the pin of the dispatcher's jobs.",
                 "slots": {}}},
    {"name": "say", "call": "say", "args": ({"name": "text", "kind": "text", "required": True},),
     "channels": ("terminal", "page", "mcp", "messaging"), "model": "for a new request", "job": True, "channel_arg": True, "queues": True,
     "help": "one turn of the conversation with the planning agent; on the page, while a run is in progress, a line that needs the planner is queued (elsewhere refused); a question about the state is answered at once",
     "natural": {"class": "work", "since": 1, "order": 96, "privacy": "own", "cost": "model",
                 "what": "one turn of the conversation with the planning agent",
                 "about": "One turn of the conversation with the planning agent.",
                 "slots": {}}},
    {"name": "ask", "call": "ask", "args": ({"name": "text", "kind": "text", "required": True},),
     "channels": ("terminal", "chat", "page", "messaging"), "model": True, "job": True, "channel_arg": True, "chat_reply": "reply",
     "help": "answer a question from the text of the project's sources, with the quotes it rests on and the sources and versions read: one run of the answer skill, no plan to approve; the sources are chosen by code (@<id> to name them), the answer goes only to the shell or chat that asked; never the MCP mode, and on a messaging app only for a sender whose profile lists the group ask",
     "natural": {"class": "work", "since": 1, "order": 99, "privacy": "off-host", "cost": "model",
                 "what": "answer a question from the text of the project's sources (the question is the person's whole line)",
                 "about": "Choose this to answer a question from the text of the project's own sources when the line names no file; the question is the person's whole line. If it names a file of the person's Drive or OneDrive, choose file-ask; one e-mail, mail-ask. Never when the line holds a name that looks like a file's (that is file-ask). Not a web search (research), not mail, calendar or tasks.",
                 "slots": {}}},
    {"name": "agents", "call": "agents", "args": (), "channels": ("terminal", "page", "mcp", "messaging"), "model": False,
     "help": "each area agent: its mode, its caps, what it used today and how many tasks wait for it",
     "natural": {"class": "R", "since": 1, "order": 5, "privacy": "own", "cost": "none",
                 "what": "each area agent and its use of today",
                 "about": "Choose this for each area agent of the platform and how much it was used today.",
                 "slots": {}}},
    {"name": "conversation", "call": "conversation",
     "args": ({"name": "conversation", "kind": "str"}, {"name": "after", "kind": "int"}),
     "channels": ("terminal", "page", "mcp"), "model": False, "channel_arg": True,
     "help": "the messages of the project's conversation above a message id, oldest first; the answer to a /ask is shown only to the channel that asked",
     "natural": {"class": "G", "since": 1, "order": 93, "privacy": "own", "cost": "none",
                 "what": "the messages of the project's conversation",
                 "about": "The messages of the project's conversation.",
                 "slots": {}}},
    {"name": "skills", "call": "skills", "args": (), "channels": ("terminal", "page", "mcp", "messaging"), "model": False,
     "help": "the skills in scope with their proof on each model, their runs here and the two checks of the proof",
     "natural": {"class": "R", "since": 1, "order": 6, "privacy": "own", "cost": "none",
                 "what": "the skills in scope with their proof",
                 "about": "Choose this for the skills in scope and the proof each one has.",
                 "slots": {}}},
    {"name": "costs", "call": "costs", "args": ({"name": "since", "kind": "str"},),
     "channels": ("terminal", "page", "mcp", "messaging"), "model": False,
     "help": "the runs by day, agent, model and adapter, with the recorded cost and the cost recomputed from the prices",
     "natural": {"class": "R", "since": 1, "order": 7, "privacy": "own", "cost": "none",
                 "what": "the runs by day, agent and model with their cost",
                 "about": "Choose this for the runs by day, agent and model with what they cost; since is the span the line gives, as written (7d, or a date).",
                 "slots": {"since": {"kind": "word", "param": "since", "since": 1}}}},
    {"name": "connections", "call": "connections", "args": (), "channels": ("terminal", "page", "mcp"), "model": False,
     "help": "which provider each requirement class resolves to, which secrets are found (never a value), the image",
     "natural": {"class": "R", "since": 1, "order": 17, "privacy": "own", "cost": "none",
                 "what": "which provider each requirement class resolves to",
                 "about": "Choose this to say which provider each requirement class resolves to.",
                 "slots": {}}},
    {"name": "artifacts", "call": "artifacts", "args": (), "channels": ("terminal", "page", "mcp", "messaging"), "model": False,
     "help": "the project's files under docs/ with their owner skill, size and time",
     "natural": {"class": "R", "since": 1, "order": 8, "privacy": "own", "cost": "none",
                 "what": "the project's files under docs/",
                 "about": "Choose this to list the project's own files under docs/; not files of the person's Drive or OneDrive, which file-read shows.",
                 "slots": {}}},
    {"name": "artifact", "call": "artifact",
     "args": ({"name": "path", "kind": "str", "required": True},),
     "channels": ("terminal", "page", "mcp", "messaging"), "model": False,
     "help": "the text of one file under docs/ of the project, read-only",
     "natural": {"class": "R", "since": 1, "order": 9, "privacy": "own", "cost": "none",
                 "what": "the text of one file under docs/",
                 "about": "Choose this to show the text of one file under docs/; path is the file as the line writes it. Not a file of the person's Drive or OneDrive, which file-read shows.",
                 "slots": {"path": {"kind": "word", "param": "path", "since": 1}}}},
    {"name": "artifact-raw", "call": "artifact_raw",
     "args": ({"name": "path", "kind": "str", "required": True},),
     "channels": ("page",), "model": False,
     "help": "the bytes of one image under docs/ of the project (png, jpeg, webp or svg, by its magic number), read-only; the service answers them with their media type",
     "natural": {"class": "G", "since": 1, "order": 95, "privacy": "own", "cost": "none",
                 "what": "the bytes of one image under docs/",
                 "about": "The bytes of one image under docs/.",
                 "slots": {}}},
    {"name": "version", "call": "version", "args": (), "channels": ("page", "mcp"), "model": False,
     "help": "the change signal of the project's store: a number that grows on every write, and about when the store was last written (the time can move with no write)",
     "natural": {"class": "G", "since": 1, "order": 94, "privacy": "own", "cost": "none",
                 "what": "the change signal of the store",
                 "about": "The change signal of the store.",
                 "slots": {}}},
    # PAGE-TODAY: what a room's board and the city's day are drawn from (runtime/ops_activity.py). `since` 5: in no catalog of a line in words.
    {"name": "clock", "call": "clock", "args": (), "channels": ("terminal", "page"), "model": False,
     "help": "the time now, the zone and the day by the clock of the computer that runs openhora",
     "natural": {"class": "G", "since": 5, "order": 219, "privacy": "own", "cost": "none", "what": "the time and the zone of the runtime", "about": "The time and the zone of the runtime.", "slots": {}}},
    {"name": "task-history", "call": "task_history", "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"},), "channels": ("terminal", "page"), "model": False,
     "help": "the changes of one task or request that a record holds the time of: created, ran, waited, ended",
     "natural": {"class": "G", "since": 5, "order": 220, "privacy": "own", "cost": "none", "what": "the changes of one task, each with its time", "about": "The changes of one task, each with its time.", "slots": {}}},
    {"name": "changes", "call": "changes", "args": ({"name": "pending_id", "kind": "int", "required": True, "flag": "id"}, {"name": "file", "kind": "str"}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "the changed lines of a card that holds changed files, a review of a code job or a pull request, before you say yes: the list of the files, then the lines that go and the lines that come; --file <path> shows one file; it reads and approves nothing",
     "natural": {"class": "G", "since": 5, "order": 228, "privacy": "own", "cost": "none", "what": "the changed lines of a card", "about": "The changed lines of a card.", "slots": {}}},
    {"name": "commands", "call": "commands", "args": (), "channels": ("page",), "model": False,
     "help": "the commands of the conversation as rows, command, arguments and help line, in the order /help prints them (the page lists them when the person types /)",
     "natural": {"class": "R", "since": 1, "order": 18, "privacy": "own", "cost": "none",
                 "what": "what can be asked and the commands",
                 "about": "Choose this when the person asks what can be asked and which commands exist.",
                 "slots": {}}},
    {"name": "stop-runs", "call": "stop_runs", "args": ({"name": "every", "kind": "flag", "flag": "all"},),
     "channels": ("terminal",), "model": False,
     "help": "end the runs this process started (the local service calls it before it exits); with --all, every task run of the project that a live process holds",
     "natural": {"class": "G", "since": 1, "order": 89, "privacy": "own", "cost": "none",
                 "what": "end the runs this process started",
                 "about": "Choose this to end the runs this process started.",
                 "slots": {}}},
    {"name": "service-check", "call": "service_check", "args": ({"name": "dispatch_every", "kind": "int", "flag": "dispatch-every"},),
     "channels": ("terminal",), "model": False,
     "help": "what the local service checks at its start: the secret store, the credential, docker, the eval image and whether it dispatches (the service calls it for each project)",
     "natural": {"class": "G", "since": 1, "order": 90, "privacy": "own", "cost": "none",
                 "what": "what the local service checks at its start",
                 "about": "What the local service checks at its start.",
                 "slots": {}}},
    {"name": "source-add", "call": "source_add",
     "args": ({"name": "source_id", "kind": "str", "required": True, "flag": "source", "label": "source id"},
              {"name": "source_type", "kind": "choice", "choices": ("file", "notion", "drive", "onedrive", "mail", "calendar"), "required": True, "flag": "type"},
              {"name": "origin", "kind": "str", "required": True},
              {"name": "description", "kind": "str"}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "register a source of this project: its id, its type (file, notion, drive, onedrive, mail or calendar) and its origin (a file's name, a Notion page's address or id, a Drive file's id, a OneDrive file's <drive id>/<item id>, or the closed line of a mail or calendar window; a OneDrive, mail or calendar source is registered only from the terminal); nothing is imported and no credential is kept",
     "natural": {"class": "G", "since": 1, "order": 62, "privacy": "account", "cost": "none",
                 "what": "register a source",
                 "about": "Register a source of the project by its id, type and origin.",
                 "slots": {}}},
    {"name": "source-import", "call": "source_import",
     "args": ({"name": "source_id", "kind": "str", "required": True, "flag": "source", "label": "source id"},
              {"name": "file", "kind": "str"}, {"name": "url", "kind": "str"}, {"name": "origin", "kind": "str"},
              {"name": "description", "kind": "str"}),
     "channels": ("terminal", "page"), "model": False,
     "help": "import a version of a source from a file of yours (--file) or from a Notion page (--url, its address or id): read, converted to text in a container with no network, scanned, and kept as an immutable version in the sources folder",
     "natural": {"class": "G", "since": 1, "order": 63, "privacy": "account", "cost": "provider",
                 "what": "import a version of a source",
                 "about": "Import a version of a source from a file or a page.",
                 "slots": {}}},
    {"name": "source-refresh", "call": "source_refresh",
     "args": ({"name": "source_id", "kind": "str", "required": True, "flag": "source", "label": "source id"},
              {"name": "file", "kind": "str"}),
     "channels": ("terminal", "page"), "model": False,
     "help": "a new version of a source: from a new file, from its Notion page again, or, with neither, from the file you changed in the sources folder (it becomes a version labelled as yours, which a task that starts on its own never receives)",
     "natural": {"class": "G", "since": 1, "order": 64, "privacy": "account", "cost": "provider",
                 "what": "refresh a source",
                 "about": "Choose this to read a source again and keep its new version.",
                 "slots": {}}},
    {"name": "source-drive", "call": "source_drive",
     "args": ({"name": "file_id", "kind": "str", "flag": "file-id"},
              {"name": "source_id", "kind": "str", "flag": "source", "label": "source id"},
              {"name": "description", "kind": "str"}),
     "channels": ("terminal",), "model": False,
     "help": "make one Google Drive file a source: --file-id <the id in the file's address> and --source <id>; its first version is imported, and run again it is refreshed",
     "natural": {"class": "G", "since": 1, "order": 66, "privacy": "account", "cost": "provider",
                 "what": "make Drive files sources",
                 "about": "Make files of the person's Google Drive sources of the project.",
                 "slots": {}}},
    {"name": "source-onedrive", "call": "source_onedrive",
     "args": ({"name": "search", "kind": "str"}, {"name": "folder", "kind": "str"}, {"name": "item", "kind": "list"},
              {"name": "source_id", "kind": "str", "flag": "source", "label": "source id"},
              {"name": "description", "kind": "str"}),
     "channels": ("terminal",), "model": False,
     "help": "make OneDrive files sources: --search <text> or --folder <path> lists up to 25 candidates (name, folder, size, date and the <drive id>/<item id>) and registers nothing; --item <drive id>/<item id>, repeated for several files, makes each chosen file a source and imports its first version (never a folder)",
     "natural": {"class": "G", "since": 1, "order": 67, "privacy": "account", "cost": "provider",
                 "what": "make OneDrive files sources",
                 "about": "Make files of the person's OneDrive sources of the project.",
                 "slots": {}}},
    {"name": "source-mail", "call": "source_mail",
     "args": ({"name": "source_id", "kind": "str", "required": True, "flag": "source", "label": "source id"},
              {"name": "origin", "kind": "str"}, {"name": "description", "kind": "str"}),
     "channels": ("terminal",), "model": False,
     "help": "a window of your mailbox as a source (terminal only): --origin gmail:box=<inbox|important|starred|unread>;days=<1-31>;max=<1-100> (or outlook:box=<inbox|unread>;...) registers the source and reads its first snapshot; with no origin, a source already registered is read again; each snapshot is a dated version with the links replaced and every message scanned for credentials, never read by a run",
     "natural": {"class": "G", "since": 1, "order": 68, "privacy": "account", "cost": "provider",
                 "what": "a window of the mailbox as a source",
                 "about": "Make a window of the person's mailbox a source of the project.",
                 "slots": {}}},
    {"name": "source-calendar", "call": "source_calendar",
     "args": ({"name": "source_id", "kind": "str", "required": True, "flag": "source", "label": "source id"},
              {"name": "origin", "kind": "str"}, {"name": "description", "kind": "str"}),
     "channels": ("terminal",), "model": False,
     "help": "one calendar's window as a source (terminal only): --origin google:calendar=<id>;past=<0-7>;ahead=<0-31> (or outlook:calendar=<default|id>;...) registers the source and reads its first snapshot; with no origin, a source already registered is read again; each snapshot is a dated version of the events (no description, no attendee), never read by a run",
     "natural": {"class": "G", "since": 1, "order": 69, "privacy": "account", "cost": "provider",
                 "what": "a calendar's window as a source",
                 "about": "Make a window of one of the person's calendars a source of the project.",
                 "slots": {}}},
    {"name": "source-describe", "call": "source_describe",
     "args": ({"name": "source_id", "kind": "str", "required": True, "flag": "source", "label": "source id"},
              {"name": "description", "kind": "str"}),
     "channels": ("terminal", "page"), "model": False,
     "help": "set your description of a source (what it is, what it is for); the planner reads it with the catalog; an empty one clears it",
     "natural": {"class": "G", "since": 1, "order": 65, "privacy": "own", "cost": "none",
                 "what": "describe a source",
                 "about": "Choose this to set the description of a source.",
                 "slots": {}}},
    {"name": "sources", "call": "sources_catalog", "args": (), "channels": ("terminal", "page", "mcp", "messaging"), "model": False,
     "help": "the catalog of the project's sources: each source, its newest version (name, type, size, date, sheets and columns with sample values, first headings), your description and whether its files changed outside the runtime",
     "natural": {"class": "R", "since": 1, "order": 12, "privacy": "own", "cost": "none",
                 "what": "the project's sources: what files there are",
                 "about": "Choose this to list the project's sources, the files the platform reads; not the person's mail and calendar items, which items lists.",
                 "slots": {}}},
    {"name": "source-versions", "call": "source_versions", "args": ({"name": "source_id", "kind": "str", "required": True, "flag": "source", "label": "id"},),
     "channels": ("page",), "model": False,
     "help": "the versions of one source, newest first: number, the file's name, type, size, date, how it came, and whether its original file is still kept",
     "natural": {"class": "G", "since": 5, "order": 225, "privacy": "own", "cost": "none",
                 "what": "the versions of a source",
                 "about": "The versions of a source.",
                 "slots": {}}},
    {"name": "source-version-file", "call": "source_version_file",
     "args": ({"name": "source_id", "kind": "str", "required": True, "flag": "source", "label": "id"}, {"name": "version", "kind": "int", "required": True}),
     "channels": ("page",), "model": False, "channel_arg": True,
     "help": "the original file of one version of a source, compared with its record before the first byte is sent, as a file to save and never as a page; also for the page opened on another device of the network",
     "natural": {"class": "G", "since": 5, "order": 226, "privacy": "own", "cost": "none",
                 "what": "the original file of a version",
                 "about": "The original file of a version.",
                 "slots": {}}},
    {"name": "attachments", "call": "attachments", "args": (), "channels": ("terminal", "chat", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "the files people sent through a messaging app (from a messaging app, only the ones you sent): those held for your answer (name, kind, size, the source each would become, when it expires), the latest decisions, the day's count and the limits; a held file is in the data folder, never in a run, a prompt or the sources folder",
     "natural": {"class": "R", "since": 1, "order": 13, "privacy": "own", "cost": "none",
                 "what": "the files people sent through a messaging app",
                 "about": "Choose this to list the files people sent through a messaging app that the platform holds.",
                 "slots": {}}},
    # NR-5 (Q6): the numbered items of the mail and calendar snapshots, so that "the e-mail 3" has something to point to on a phone. Private: the terminal and the page, and a
    # messaging sender only with the group ask-mail (the operation asks item_refs.may_read); never on the MCP mode.
    {"name": "items", "call": "items",
     "args": ({"name": "kind", "kind": "choice", "choices": ("mail", "calendar")}, {"name": "source", "kind": "str"}, {"name": "match", "kind": "str"}, {"name": "unread", "kind": "flag"}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "the numbered items of the newest snapshot of each mail or calendar source (--kind mail|calendar and --source <id> narrow it; --match <words> keeps the messages whose sender or subject hold every word, and the events whose title holds them; --unread keeps the messages the provider says are not read): a message by its sender and subject, an event by its line, numbered as the references <source>#<n> number them; a messaging sender needs the group ask-mail; nothing is written",
     "natural": {"class": "R", "since": 1, "order": 19, "privacy": "account", "cost": "provider",
                 "what": "the numbered messages and events of the mail and calendar snapshots",
                 "about": "Choose this to list the numbered messages of the person's mail snapshots (messages and events asked together are items too); it only lists, another operation reads one message's full text. Narrow it with the sender or subject words in target, the day or week in day, and in state only the words for unread or read (\"o último\", \"the latest\" are a count, not a state: leave them out). The calendar alone is agenda. service only when the line says Gmail or Outlook. Not a web search.",
                 "slots": {"target": {"kind": "span", "param": "match", "since": 2}, "day": {"kind": "span", "param": "day_span", "since": 2}, "state": {"kind": "span", "param": "state_span", "since": 2},
                           "service": {"kind": "word", "param": "service_word", "since": 4}}}},
    # P5 (catalog version 4): the calendar alone. The typed `/agenda` is `items --kind calendar`; a line the interpreter reads as `agenda` is run as `items` with the kind calendar (runtime/ops_natural.py), so
    # the policy, the plan, its hash and the list are the ones of `items`.
    {"name": "agenda", "call": "agenda",
     "args": ({"name": "source", "kind": "str"}, {"name": "match", "kind": "str"}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "the numbered events of the newest snapshot of each calendar source; --match keeps the events whose title holds every word; nothing is written",
     "natural": {"class": "R", "since": 4, "order": 102, "privacy": "account", "cost": "provider",
                 "what": "the numbered events of the calendar snapshots",
                 "about": "Choose this for the events of the person's own calendar: what they have, where they need to be, on a day or a week; day is the day or week the line gives, target the words of an event's title. A question about what the person has is this op too. Not the mail (items), not reminders (reminders).",
                 "slots": {"target": {"kind": "span", "param": "match", "since": 4}, "day": {"kind": "span", "param": "day_span", "since": 4}}}},
    {"name": "attachment-hold", "call": "attachment_hold",
     "args": ({"name": "incoming", "kind": "str", "required": True},
              {"name": "platform", "kind": "str", "required": True, "flag": "messenger-platform"},
              {"name": "ref", "kind": "str", "required": True}, {"name": "name", "kind": "str", "required": True},
              {"name": "declared_type", "kind": "str", "flag": "declared-type"}, {"name": "declared_bytes", "kind": "int", "flag": "declared-bytes"},
              {"name": "target", "kind": "str"}, {"name": "direct", "kind": "flag"},
              {"name": "max_bytes", "kind": "int", "flag": "max-bytes"}, {"name": "failed", "kind": "str"},
              {"name": "fetched_bytes", "kind": "int", "flag": "fetched-bytes"}, {"name": "forwarded", "kind": "flag"}),
     "channels": ("messaging",), "model": False, "channel_arg": True,
     "help": "the messaging bridge's call after it fetched a file into an incoming folder it made: the intake bounds it, reads its type from its bytes and hashes it, and it is kept for your answer; with the grant add-sources-direct a file for a new source is added at once; with failed, a fetch that ended with no file is recorded so that it counts against the day",
     "natural": {"class": "G", "since": 1, "order": 92, "privacy": "own", "cost": "none",
                 "what": "the bridge's own call for a file that arrived",
                 "about": "The messaging bridge's own call for a file that arrived.",
                 "slots": {}}},
    {"name": "attachment-add", "call": "attachment_add",
     "args": ({"name": "attachment_id", "kind": "int", "required": True, "flag": "id", "label": "id"},),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "add a held file as a source of the project, or as the next version of the source it names: converted in a container with no network, scanned for credentials, kept as an immutable version with where it came from (never who sent it); the held file is deleted whatever the result",
     "natural": {"class": "W", "since": 1, "order": 32, "privacy": "own", "cost": "none",
                 "what": "add a file that was sent as a source",
                 "about": "Choose this to add a file that was sent through a messaging app as a source; id is the file's number written in the line. Not file-save, which saves it in the person's drive.",
                 "slots": {"id": {"kind": "int", "param": "attachment_id", "since": 1}}}},
    {"name": "attachment-discard", "call": "attachment_discard",
     "args": ({"name": "attachment_id", "kind": "int", "required": True, "flag": "id", "label": "id"},),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "delete a held file without adding it (from a messaging app, only a file you sent, and only by the answer to its card: /add and /discard)",
     "natural": {"class": "W", "since": 1, "order": 33, "privacy": "own", "cost": "none",
                 "what": "delete a file that was sent",
                 "about": "Choose this to delete a file that was sent through a messaging app; id is the file's number written in the line.",
                 "slots": {"id": {"kind": "int", "param": "attachment_id", "since": 1}}}},
    {"name": "remind", "call": "remind",
     "args": ({"name": "when", "kind": "str", "required": True, "label": "HH:MM | YYYY-MM-DD HH:MM | in <n>m|h|d"},
              {"name": "text", "kind": "text", "required": True}, {"name": "to", "kind": "str", "label": "platform:id"}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "make a reminder: a line of your own words that the messaging bridge sends once, at that time, to the chat of a listed sender, with no model in between (--when HH:MM is today or, when past, tomorrow; YYYY-MM-DD HH:MM; in <n>m|h|d; the machine's local time; 1 minute to 366 days ahead; --text up to 300 characters, refused if it looks like a credential); --to names the listed sender it goes to (from a messaging app it is always the sender who asks; the page sends a reference of reminder-recipients, never an id); never an effect (limit L51), off for a messaging app until the project's configuration lists the group reminders; at most 100 wait in a project, 30 for one chat, and 30 are made for one chat in a day",
     "natural": {"class": "N", "since": 1, "order": 22, "privacy": "own", "cost": "none",
                 "what": "a reminder sent back once at a time",
                 "about": "Choose this to be reminded once at a time; text is what to remind, as the line says it, and when is the time. Not a calendar event and not an item of a to-do list.",
                 "slots": {"text": {"kind": "span", "param": "text", "since": 1}, "when": {"kind": "when", "param": "when", "since": 1}}}},
    {"name": "reminder-recipients", "call": "reminder_recipients", "args": (), "channels": ("page",), "model": False,
     "help": "who may get a reminder from the page: for each listed sender that holds the group reminders a reference (good until the service stops) and a short name such as Telegram 1, never the sender's id; and how many senders the project lists",
     "natural": {"class": "G", "since": 5, "order": 224, "privacy": "own", "cost": "none",
                 "what": "who may get a reminder",
                 "about": "Who may get a reminder.",
                 "slots": {}}},
    {"name": "reminders", "call": "reminders_read", "args": (), "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "the reminders that wait and the ones that did not go out in the last 7 days (missed: the bridge was down more than 6 hours past the time; dropped: the sender was removed or lost the group before it fired); from a messaging app only the ones made for you, and no text when the project's notices are `count`",
     "natural": {"class": "R", "since": 1, "order": 14, "privacy": "own", "cost": "none",
                 "what": "the reminders that wait",
                 "about": "Choose this to list the reminders that wait; not the events of a calendar and not a to-do list.",
                 "slots": {}}},
    {"name": "reminder-forget", "call": "reminder_forget",
     "args": ({"name": "reminder_id", "kind": "int", "required": True, "flag": "id", "label": "id"},),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "cancel a reminder that waits (from a messaging app, only one made for you: /forget); one that is being sent or has ended is not changed",
     "natural": {"class": "N", "since": 1, "order": 23, "privacy": "own", "cost": "none",
                 "what": "cancel a reminder that waits",
                 "about": "Choose this to cancel a reminder that waits; id is the reminder's number written in the line, or target holds the words that name it. Not cancel, which is for a request of the platform's own work.",
                 "slots": {"id": {"kind": "int", "param": "reminder_id", "since": 1}, "target": {"kind": "span", "param": "matching", "since": 2}}}},
    {"name": "reminder-restore", "call": "reminder_restore",
     "args": ({"name": "reminder_id", "kind": "int", "flag": "id", "label": "id"},),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "bring back a reminder cancelled in the last 10 minutes, as a new one with the same words, time and chat (from a messaging app: the last one you cancelled, asked as `undo`; the terminal and the page may name one with --id); not when its time is less than a minute away, and not when it is already back",
     "natural": {"class": "N", "since": 1, "order": 24, "privacy": "own", "cost": "none",
                 "what": "bring back a reminder cancelled a moment ago",
                 "about": "Choose this to bring back a reminder cancelled a moment ago; id is the reminder's number written in the line.",
                 "slots": {"id": {"kind": "int", "param": "reminder_id", "since": 1}}}},
    # W4a: files in the person's own Drive or OneDrive. Each prepares one change as an effect card of the exact content and writes nothing until the person approves
    # its hash (limit L55); in no default policy (the group files-write is listed by a profile and confirmed with accept-config --widen); never on the MCP mode.
    {"name": "file-create", "call": "file_create",
     "args": ({"name": "account", "kind": "choice", "choices": ("google", "microsoft"), "required": True},
              {"name": "file_name", "kind": "str", "required": True, "flag": "name"},
              {"name": "content", "kind": "str"}, {"name": "content_file", "kind": "file", "flag": "content-file"},
              {"name": "from_path", "kind": "str", "flag": "from"}, {"name": "folder", "kind": "str"}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "prepare a NEW file in a folder of your Google Drive (account google) or OneDrive (account microsoft) and ask for the approval of its card: --name ends in .md, .txt or .docx (or .gdoc for a Google Doc made from Markdown text); give the text (--content or --content-file, at most 64 KiB) or a file of the project (--from docs/<path>); --folder is a name the project lists under accounts.<account>.folders (default: the one named default); a file of that name in the folder is refused, a new file never replaces one; nothing is written until you approve the card's hash",
     "natural": {"class": "E", "since": 1, "order": 49, "privacy": "account", "cost": "provider",
                 "what": "a card that creates a file in the person's own drive",
                 "about": "Choose this to open a card that creates a file in the person's own drive; name is the file's name, content its text and folder the place, all as the line writes them.",
                 "slots": {"name": {"kind": "word", "param": "file_name", "since": 1}, "content": {"kind": "span", "param": "content", "since": 1}, "folder": {"kind": "word", "param": "folder", "since": 1}}}},
    {"name": "file-replace", "call": "file_replace",
     "args": ({"name": "account", "kind": "choice", "choices": ("google", "microsoft"), "required": True},
              {"name": "file", "kind": "str", "required": True},
              {"name": "content", "kind": "str"}, {"name": "content_file", "kind": "file", "flag": "content-file"},
              {"name": "from_path", "kind": "str", "flag": "from"}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "prepare a NEW REVISION of a file that is a source of the project (--file is its source id; it must be a file of that account and its source must be up to date: refresh it first) and ask for the approval of its card, which shows the revision it replaces; the previous revision stays in the service's history; give the text (--content or --content-file) or a file of the project of the same type (--from docs/<path>); nothing is written until you approve the card's hash, and not if the file moved since it was read",
     "natural": {"class": "E", "since": 1, "order": 50, "privacy": "account", "cost": "provider",
                 "what": "a card that writes a new revision of a file that is a source",
                 "about": "Choose this to open a card that writes a new revision of a file that is a source; file is the file as the line names it and content the new text.",
                 "slots": {"file": {"kind": "span", "param": "file", "since": 1}, "content": {"kind": "span", "param": "content", "since": 1}}}},
    {"name": "file-save", "call": "file_save",
     "args": ({"name": "account", "kind": "choice", "choices": ("google", "microsoft"), "required": True},
              {"name": "attachment", "kind": "int", "required": True, "label": "id"},
              {"name": "file_name", "kind": "str", "flag": "name"}, {"name": "folder", "kind": "str"}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "prepare the saving of a file someone sent through a messaging app (--attachment is the number of a held file, see attachments) in a folder of your Drive or OneDrive, named as it was sent or by --name, and ask for the approval of its card, which names the file, its size and its hash; from a messaging app, only a file you sent, approved only by you; the held file stays held (add or discard it as before)",
     "natural": {"class": "E", "since": 1, "order": 51, "privacy": "account", "cost": "provider",
                 "what": "a card that saves a file someone sent",
                 "about": "Choose this to open a card that saves a file someone sent through a messaging app in the person's drive; attachment is the file's number written in the line, folder the place.",
                 "slots": {"attachment": {"kind": "int", "param": "attachment", "since": 1}, "folder": {"kind": "word", "param": "folder", "since": 1}}}},
    # S8: the text of one file, found by its name in the folders the project lists under `accounts.<account>.folders`. A read: nothing is written, nothing is sent to a model, and the
    # text is shown to the channel that asked and kept nowhere. The group read-files is in no default policy and never on the MCP mode (no row lists it).
    # R2-A: move a file of the person's own Drive or OneDrive to the trash, found by its name in the folders the project lists (the search of `file-read`). It only PREPARES a card of the exact
    # file and writes nothing until the person approves the card's hash (limit L55); the group is files-trash (in no default policy, never on the MCP mode). The trash is the service's own.
    {"name": "file-trash", "call": "file_trash",
     "args": ({"name": "file", "kind": "str", "required": True},
              {"name": "account", "kind": "choice", "choices": ("google", "microsoft")},
              {"name": "folder", "kind": "str"}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "prepare the move of a file of your Google Drive (account google) or OneDrive (account microsoft) to the service's trash, found by its name (case, accents and the extension do not matter) in the folders the project lists under accounts.<account>.folders in runtime.json and the folders inside them, and ask for the approval of its card, which shows the file, its folder by the real names, the account, its size and last change, and where it goes; without --account both accounts are searched, --folder narrows the search to a folder by name or path; several matches are listed to choose from, none says which folders were searched; the file is only moved to the trash (you restore it from there), never deleted for good, and nothing is moved until you approve the card's hash, and not if the file changed or left the listed folders since",
     "natural": {"class": "E", "since": 1, "order": 52, "privacy": "account", "cost": "provider",
                 "what": "a card that moves a file of the person's own Drive or OneDrive to the trash, found by its name in the folders the project lists (the name is the span; the service word only when the line says Google Drive or OneDrive; the folder only when the line names one)",
                 "about": "Choose this to open a card that moves a file of the person's own Drive or OneDrive to the trash; file is its name, service only when the line says which drive, folder only when it names one.",
                 "slots": {"file": {"kind": "span", "param": "file", "since": 1}, "service": {"kind": "word", "param": "account", "since": 1}, "folder": {"kind": "span", "param": "folder", "since": 1}}}},
    {"name": "file-read", "call": "file_read",
     "args": ({"name": "file", "kind": "str", "required": True},
              {"name": "account", "kind": "choice", "choices": ("google", "microsoft")}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "show the text of a file of your Google Drive (account google) or OneDrive (account microsoft), found by its name (case, accents and the extension do not matter) among the direct contents of the folders the project lists under accounts.<account>.folders in runtime.json, and in no other folder; without --account both accounts are searched. One match is read and its text shown (at most 3,500 characters, then how many remain); several are listed to choose from; none says which folders were searched. Nothing is written or sent to a model; from a messaging app the sender needs the group read-files",
     "natural": {"class": "R", "since": 1, "order": 20, "privacy": "account", "cost": "provider",
                 "what": "show the text of a file of the person's own Drive or OneDrive, found by its name in the folders the project lists (the name is the span; the service word only when the line says Google Drive or OneDrive)",
                 "about": "Choose this only to show the text of a file of the person's own Drive or OneDrive that the line names (open it, show it, bring it); file is the name as the line writes it, service only when the line says Google Drive or OneDrive. A question about what the file says is file-ask. Not a mail message.",
                 "slots": {"file": {"kind": "span", "param": "file", "since": 1}, "service": {"kind": "word", "param": "account", "since": 1}}}},
    # CB-3: the text of ONE message of the mail snapshots, by its number or by words of its sender or subject (runtime/ops_mail_read.py). A read: nothing is written and no model reads the
    # message, whose words are another person's: they are shown to the channel that asked and the conversation keeps a neutral word. The group `read-mail-body` is in no default policy, is
    # given only by `accept-config --widen`, needs `ask-mail` beside it on a messaging app (project_config) and is never on the MCP mode (this row does not list it).
    {"name": "mail-read", "call": "mail_read",
     "args": ({"name": "message", "kind": "str", "label": "<source>#<n>"}, {"name": "number", "kind": "int"}, {"name": "match", "kind": "str"},
              {"name": "day", "kind": "str"}, {"name": "account", "kind": "choice", "choices": ("google", "microsoft")}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "show the text of ONE message of the newest snapshot of a mail source, as the sender wrote it (the words are another person's, cleaned, links replaced, at most 4,000 characters, 1,500 on a phone): --message <source>#<n> or --number <n> names it by its number, --match <words> by words of its sender or subject (with --day <day> for the day it came), --account google|microsoft narrows the boxes; two boxes with the number, or several matches, are listed to choose from, and the reply never picks one. Nothing is written, sent or read by a model; a messaging sender needs the groups read-mail-body and ask-mail",
     "natural": {"class": "R", "since": 2, "order": 100, "privacy": "account", "cost": "provider",
                 "what": "show the text of one e-mail of the mail snapshots, by its number or by words of its sender or subject (the number is written in the line; the words are the target span; the day the e-mail came is the day span; the service word only when the line says Gmail or Outlook)",
                 "about": "Choose this only to show the whole text of ONE e-mail as written: message is its number as the line writes it, target the words of its sender or subject, day the day it came, service only when the line says Gmail or Outlook. A summary or a question about it is mail-ask. Not a list and not a file.",
                 "slots": {"message": {"kind": "int", "param": "number", "since": 2}, "target": {"kind": "span", "param": "match", "since": 2}, "day": {"kind": "span", "param": "day", "since": 2},
                           "service": {"kind": "word", "param": "account", "since": 2}}}},
    # MAIL-SUMMARY: a question about ONE message of the mail snapshots, answered by the quarantined reader of `file-ask` (runtime/ops_mail_ask.py): the message is named as `mail-read` names it,
    # its whole snapshot text goes only to one contained run of the answer skill (container, web off, nothing brought back) and the answer comes back to the chat that asked with the quotes code
    # checked. No group of its own: a messaging sender needs `ask` and `ask-mail` together (PAIRED below). `since` 3: a typed command, the page and the tests reach it now; a line in words only
    # after the catalog is raised to 3 (the flip, a pull request of its own).
    {"name": "mail-ask", "call": "mail_ask",
     "args": ({"name": "question", "kind": "str", "required": True}, {"name": "message", "kind": "str", "label": "<source>#<n>"}, {"name": "number", "kind": "int"}, {"name": "match", "kind": "str"},
              {"name": "day", "kind": "str"}, {"name": "account", "kind": "choice", "choices": ("google", "microsoft")}),
     "channels": ("terminal", "page", "messaging"), "model": True, "job": True, "channel_arg": True,
     "help": "answer a question about ONE message of the newest snapshot of a mail source (a summary, a date, an amount): the message's text goes to one isolated run of the answer skill, web off, that can act on nothing, and code checks its quotes; named as mail-read names it: --message <source>#<n> or --number <n>, --match <words> with --day <day>, --account google|microsoft; two boxes with the number, or several matches, are listed and the reply never picks one; a messaging sender needs the groups ask and ask-mail",
     "natural": {"class": "R", "since": 3, "order": 101, "privacy": "off-host", "cost": "model",
                 "what": "answer a question about one e-mail of the mail snapshots, or summarize it (the number is written in the line; the words are the target span; the day is the day span; the service word only when the line says Gmail or Outlook; the question is the whole line)",
                 "about": "Choose this to summarize ONE e-mail or to answer what it says (a date, an amount); in Portuguese and Spanish resume, resuma and resumo mean summarize: message is its number as the line writes it (resume o 2 is message 2), target the words of its sender or subject or a pasted list line whole, every piece between the · and its time included, day the day it came, service only when the line says Gmail or Outlook. Not to show it (mail-read).",
                 "slots": {"message": {"kind": "int", "param": "number", "since": 3}, "target": {"kind": "span", "param": "match", "since": 3}, "day": {"kind": "span", "param": "day", "since": 3},
                           "service": {"kind": "word", "param": "account", "since": 3}}}},
    # FA-1: a question about what ONE file of the person's own Drive or OneDrive says, answered by the quarantined reader (runtime/ops_file_ask.py): the file is found by the search of `file-read`,
    # its converted text goes only to one contained run of the answer skill (container, web off, nothing brought back) and the answer comes back to the chat that asked with the passages code
    # checked. The text goes to a model, so the group `ask-files` is a group of its own, in no default policy, widened only with `accept-config --widen`, never on the MCP mode (this row does not list it).
    {"name": "file-ask", "call": "file_ask",
     "args": ({"name": "file", "kind": "str", "required": True}, {"name": "question", "kind": "str", "required": True},
              {"name": "account", "kind": "choice", "choices": ("google", "microsoft")}),
     "channels": ("terminal", "page", "messaging"), "model": True, "job": True, "channel_arg": True,
     "help": "answer a question about what ONE file of your Google Drive (account google) or OneDrive (account microsoft) says, found by its name by the search of file-read (the folders the project lists under accounts.<account>.folders and the folders inside them; several matches are listed to choose from on a messaging app, and the full name is asked elsewhere): the converted text of that file, read now, goes to one run of the answer skill in an isolated container with no web that can act on nothing, within the project's file_ask bounds (max_cost_usd, timeout_seconds, max_per_day); the answer comes back only to the shell or chat that asked, with the passages code checked in the file; nothing of the file is registered or kept. A messaging sender needs the groups ask-files and read-files",
     "natural": {"class": "R", "since": 2, "order": 150, "privacy": "off-host", "cost": "model",
                 "what": "answer a question about what ONE file of the person's own Drive or OneDrive says (the name is the file span; the service word only when the line says Google Drive or OneDrive; the question is the person's whole line)",
                 "about": "Choose this when the line names a file of the person's own Drive or OneDrive and asks what is in it, even with the name mid-question. A name that looks like a file's (a hyphen inside it, or a dot and an ending: orcamento-teste, contrato.pdf) is a file even with no drive named; file is the name alone, without planilha, arquivo, documento or the drive. Not to show it (file-read), not the project's sources (ask), not the web (research).",
                 "slots": {"file": {"kind": "span", "param": "file", "since": 2}, "service": {"kind": "word", "param": "account", "since": 2}}}},
    # R2-F1: a question of general information (the weather, a price, the news, a fact) answered by a web search. One run of the skill core-research with web access, chosen by code, outside any
    # area agent's pack; the question and the answer's links pass a web search service and the model that runs it. The group research is in no default policy; never on the page or the MCP mode.
    {"name": "research", "call": "research",
     "args": ({"name": "question", "kind": "str", "required": True},),
     "channels": ("terminal", "messaging"), "model": True, "job": True, "channel_arg": True,
     "help": "answer a question of general information (the weather, a price or quote, the news, a fact) from a web search: one run of the research skill with web access, at most the project's research cost per run (research.max_cost_usd), time (research.timeout_seconds) and runs per day (research.max_per_day); the question is sent to a web search service and to the model that runs it (no file of the project and none of the standing instructions are); a question that names the person's own calendar, mail, files or folders (\"my calendar\") does not run; the reply is the answer in plain words with its sources as links, stored as a neutral word; the run folder keeps the prompt (the question) and the brief for run_retention_days, outside git; from a messaging app the sender needs the group research",
     "natural": {"class": "R", "since": 1, "order": 21, "privacy": "off-host", "cost": "model",
                 "what": "answer a question of general information that is not about the person's own files, mail, calendar or sources (the weather, a price or quote, the news, a fact) from a web search (the question is the span: all the words that say what to find out, with the place and the day)",
                 "about": "Choose this to answer a question of general information (the weather, a price, the news, a fact) from a web search; question is all the words that say what to find out, with the place and the day. Never for the person's own mail, calendar, files or tasks.",
                 "slots": {"question": {"kind": "span", "param": "question", "since": 1}}}},
    {"name": "instructions", "call": "instructions_read", "args": (), "channels": ("terminal", "page", "mcp", "messaging"), "model": False,
     "help": "the project's standing instructions (docs/workbench/instructions.md, written only by you): whether the file is there, its sha256, its characters against the cap, the problem that would stop a run, and the text; every model run of the project receives it in its prompt, and it never replaces a skill's stop rule, a confirmation gate or an approval",
     "natural": {"class": "R", "since": 1, "order": 10, "privacy": "own", "cost": "none",
                 "what": "the project's standing instructions",
                 "about": "Choose this to show the project's standing instructions.",
                 "slots": {}}},
    {"name": "instructions-set", "call": "instructions_set",
     "args": ({"name": "text", "kind": "text", "required": True},
              {"name": "base_sha256", "kind": "str", "required": True, "flag": "base-sha256", "label": "sha256 or none"}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "replace the whole text of the project's standing instructions (--text or --text-file; an empty text clears them); --base-sha256 is the sha256 you read (none for a file that is not there), and a file that changed since is never overwritten; by default only the terminal and the page write it (limit L40; `INSTRUCTIONS_CHANNELS`; no policy of today widens it)",
     "natural": {"class": "G", "since": 1, "order": 60, "privacy": "own", "cost": "none",
                 "what": "replace the standing instructions",
                 "about": "Choose this to replace the project's standing instructions whole.",
                 "slots": {}}},
    {"name": "instructions-add", "call": "instructions_add",
     "args": ({"name": "line", "kind": "str", "required": True}, {"name": "base_sha256", "kind": "str", "required": True, "flag": "base-sha256", "label": "sha256 or none"}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "append one line `- <text>` to the project's standing instructions; --base-sha256 is the sha256 you read (none for a file that is not there); by default only the terminal and the page write it (limit L40; `INSTRUCTIONS_CHANNELS`; no policy of today widens it)",
     "natural": {"class": "G", "since": 1, "order": 61, "privacy": "own", "cost": "none",
                 "what": "add a line to the standing instructions",
                 "about": "Choose this to add one line to the project's standing instructions.",
                 "slots": {}}},
    {"name": "profile", "call": "profile_read", "args": ({"name": "agent", "kind": "str", "required": True, "flag": "agent"},), "channels": ("terminal", "page", "mcp"), "model": False,
     "help": "an agent's profile (docs/workbench/agents/<agent>.md, written only by you): whether the file is there, its sha256, its characters against the cap of 2,000, the problem that would refuse it, the text, what code adds (skills, colleagues), the open proposal and, for a file that is not there, a template; it is read into the conversation lane only and no skill run sees it",
     "natural": {"class": "G", "since": 4, "order": 192, "privacy": "own", "cost": "none",
                 "what": "show an agent's profile",
                 "about": "Choose this to show the profile of one agent.",
                 "slots": {}}},
    {"name": "profile-set", "call": "profile_set",
     "args": ({"name": "agent", "kind": "str", "required": True, "flag": "agent"},
              {"name": "text", "kind": "text", "required": True},
              {"name": "base_sha256", "kind": "str", "required": True, "flag": "base-sha256", "label": "sha256 or none"}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "replace the whole text of an agent's profile (--text or --text-file; an empty text clears it); --base-sha256 is the sha256 you read (none for a file that is not there), and a file that changed since is never overwritten; written only by you; an agent only proposes; limit L40; by default only the terminal and the page write it (`PROFILE_CHANNELS`; no policy of today widens it)",
     "natural": {"class": "G", "since": 4, "order": 193, "privacy": "own", "cost": "none",
                 "what": "replace an agent's profile",
                 "about": "Choose this to replace the profile of one agent whole.",
                 "slots": {}}},
    {"name": "profile-propose", "call": "profile_propose",
     "args": ({"name": "agent", "kind": "str", "required": True, "flag": "agent"},
              {"name": "text", "kind": "text", "required": True},
              {"name": "base_sha256", "kind": "str", "required": True, "flag": "base-sha256", "label": "sha256 or none"}),
     "channels": ("terminal", "page", "mcp"), "model": False, "channel_arg": True,
     "help": "propose a new text for an agent's profile; the file is not touched, the proposal is kept outside the project until you accept it with profile-accept (by its sha256) or drop it with profile-reject; --base-sha256 is the sha256 of the profile you read (none for a file that is not there)",
     "natural": {"class": "G", "since": 4, "order": 194, "privacy": "own", "cost": "none",
                 "what": "propose a change to an agent's profile",
                 "about": "Choose this to propose a new text for the profile of one agent.",
                 "slots": {}}},
    {"name": "profile-accept", "call": "profile_accept",
     "args": ({"name": "agent", "kind": "str", "required": True, "flag": "agent"},
              {"name": "sha256", "kind": "str", "required": True}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "accept the open proposal for an agent's profile, named by its sha256 (the text of the proposal is written whole); written only by you; an agent only proposes; limit L40; by default only the terminal and the page write it (`PROFILE_CHANNELS`; no policy of today widens it)",
     "natural": {"class": "G", "since": 4, "order": 195, "privacy": "own", "cost": "none",
                 "what": "accept a proposed change to an agent's profile",
                 "about": "Choose this to accept the proposed profile of one agent.",
                 "slots": {}}},
    {"name": "profile-reject", "call": "profile_reject",
     "args": ({"name": "agent", "kind": "str", "required": True, "flag": "agent"},
              {"name": "sha256", "kind": "str", "required": True}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "drop the open proposal for an agent's profile, named by its sha256; the profile is not touched; written only by you; an agent only proposes; limit L40; by default only the terminal and the page write it (`PROFILE_CHANNELS`; no policy of today widens it)",
     "natural": {"class": "G", "since": 4, "order": 196, "privacy": "own", "cost": "none",
                 "what": "reject a proposed change to an agent's profile",
                 "about": "Choose this to drop the proposed profile of one agent.",
                 "slots": {}}},
    {"name": "routines", "call": "routines_read", "args": ({"name": "routine_id", "kind": "int", "flag": "id"},),
     "channels": ("terminal", "page", "mcp", "messaging"), "model": False,
     "help": "the routines (a flow started by a schedule): state, schedule, the hash of the content now against the approved one, the last fire; with an id, its fires and what approving it needs",
     "natural": {"class": "R", "since": 1, "order": 11, "privacy": "own", "cost": "none",
                 "what": "the routines and their state",
                 "about": "Choose this to list the routines (work the platform repeats) and their state; id, a number written in the line, narrows it to one. Not reminders.",
                 "slots": {"id": {"kind": "int", "param": "routine_id", "since": 1}}}},
    {"name": "routine-create", "call": "routine_create",
     "args": ({"name": "name", "kind": "str", "required": True}, {"name": "flow", "kind": "str", "required": True}, {"name": "params", "kind": "list", "flag": "param"},
              {"name": "every", "kind": "choice", "choices": ("day", "week", "minutes")}, {"name": "at", "kind": "str"},
              {"name": "weekday", "kind": "int"}, {"name": "minutes", "kind": "int"}, {"name": "model", "kind": "str"},
              {"name": "providers", "kind": "list", "flag": "provider"}, {"name": "window_seconds", "kind": "int", "flag": "window-seconds"},
              {"name": "consent", "kind": "flag"}, {"name": "warning_sha256", "kind": "str", "flag": "warning-sha256"},
              {"name": "language", "kind": "str"}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "create a routine as a draft: --flow a flow, --param name=value its fixed arguments, --every day|week|minutes with --at HH:MM, --weekday, --minutes, --model (an id, auto, or the project's default), --provider (the approved set for auto), --window-seconds (the catch-up window, default its period), --consent (terminal; the page sends the hash of the warning) for a fixed model with no evidence, --language (the language of its deliverables, such as pt-BR; default the project's; never from messaging); nothing fires until routine-approve; from messaging only when the project's `channels.messaging` lists routine-edit, and never for a flow with a networked script or one a standing policy covers",
     "natural": {"class": "W", "since": 1, "order": 30, "privacy": "own", "cost": "none",
                 "what": "create a routine",
                 "about": "Choose this only when the person asks for work of the platform itself to repeat on a schedule (a report, a check). Never for something to put on the person's calendar, even a repeating one (event-create), and never a reminder (remind).",
                 "slots": {}}},
    {"name": "routine-change", "call": "routine_change",
     "args": ({"name": "routine_id", "kind": "int", "required": True, "flag": "id"}, {"name": "flow", "kind": "str"}, {"name": "params", "kind": "list", "flag": "param", "keeps": True},
              {"name": "every", "kind": "choice", "choices": ("day", "week", "minutes")}, {"name": "at", "kind": "str"},
              {"name": "weekday", "kind": "int"}, {"name": "minutes", "kind": "int"}, {"name": "model", "kind": "str"},
              {"name": "providers", "kind": "list", "flag": "provider", "keeps": True}, {"name": "window_seconds", "kind": "int", "flag": "window-seconds"},
              {"name": "consent", "kind": "flag"}, {"name": "warning_sha256", "kind": "str", "flag": "warning-sha256"},
              {"name": "language", "kind": "str"}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "change a routine: what is given replaces what is there; --param not given keeps the fixed arguments, given it replaces them all, and --param \"\" clears them; --provider does the same on auto, which needs at least one, and a fixed model has none; its approval is cleared and it is a draft until routine-approve; a change of the model clears the consent; --language sets the routine's language and an empty one removes it (never from messaging)",
     "natural": {"class": "W", "since": 1, "order": 31, "privacy": "own", "cost": "none",
                 "what": "change a routine",
                 "about": "Choose this to change a routine, only when the line names a routine (rotina, routine) or its number; id is the routine's number written in the line. An event of the person's calendar, once or repeating (academia, aula, reunião), is event-cancel or event-change.",      # validate: allow english-only -- the Portuguese words of the text the model reads
                 "slots": {"id": {"kind": "int", "param": "routine_id", "since": 1}}}},
    {"name": "routine-approve", "call": "routine_approve",
     "args": ({"name": "routine_id", "kind": "int", "required": True, "flag": "id"}, {"name": "sha256", "kind": "str"},
              {"name": "language_shown", "kind": "str", "flag": "language-shown"}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "approve a routine by the sha256 of its exact content (schedule, flow template and fixed arguments, skill versions X.Y, eval image, model and consent, providers, the routine's own language when it has one, and the sha256 of the project's instructions when the file is there): without --sha256 the preview and the hash; a stopped routine is approved again the same way; --language-shown is the language that was shown, which the page must give for a routine with its own",
     "natural": {"class": "G", "since": 1, "order": 58, "privacy": "own", "cost": "none",
                 "what": "approve a routine by its hash",
                 "about": "Approve a routine by its hash; id is the routine's number.",
                 "slots": {"id": {"kind": "int", "param": "routine_id", "since": 1}}}},
    {"name": "routine-pause", "call": "routine_pause", "args": ({"name": "routine_id", "kind": "int", "required": True, "flag": "id"},),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True, "help": "pause an active routine: nothing fires while it is paused, and the slots it passes are not made up",
     "natural": {"class": "W", "since": 1, "order": 28, "privacy": "own", "cost": "none",
                 "what": "pause a routine",
                 "about": "Choose this to pause a routine, only when the line names a routine (rotina, routine) or its number; id is the routine's number written in the line. An event of the person's calendar, once or repeating (academia, aula, reunião), is event-cancel or event-change.",      # validate: allow english-only -- the Portuguese words of the text the model reads
                 "slots": {"id": {"kind": "int", "param": "routine_id", "since": 1}}}},
    {"name": "routine-resume", "call": "routine_resume", "args": ({"name": "routine_id", "kind": "int", "required": True, "flag": "id"},),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True, "help": "resume a paused routine; its approval stands and every fire still compares the hash",
     "natural": {"class": "G", "since": 1, "order": 59, "privacy": "own", "cost": "none",
                 "what": "resume a paused routine",
                 "about": "Choose this to resume a paused routine, only when the line names a routine (resume routine 2, retoma a rotina 2); id is the routine's number written in the line. Never for resume o 2 or resume el 2: in Portuguese and Spanish resume means summarize, so that is mail-ask with message 2.",
                 "slots": {"id": {"kind": "int", "param": "routine_id", "since": 1}}}},
    {"name": "routine-cancel", "call": "routine_cancel", "args": ({"name": "routine_id", "kind": "int", "required": True, "flag": "id"},),
     "channels": ("terminal", "page", "messaging"), "model": False, "help": "cancel a routine for good (it is never deleted; its fires stay on record)",
     "natural": {"class": "W", "since": 1, "order": 29, "privacy": "own", "cost": "none",
                 "what": "cancel a routine",
                 "about": "Choose this to cancel a routine, only when the line names a routine (rotina, routine) or its number; id is the routine's number written in the line. An event of the person's calendar, once or repeating (academia, aula, reunião), is event-cancel or event-change. Not cancel, which is for a request.",      # validate: allow english-only -- the Portuguese words of the text the model reads
                 "slots": {"id": {"kind": "int", "param": "routine_id", "since": 1}}}},
    # W1: the person's own calendar (SPEC-SECRETARY-WRITES 3.1). Each one PREPARES a card and writes nothing: the event is written when its card is approved with its hash
    # (limit L55). Off for a messaging app until a profile lists the group calendar-write; never on the MCP mode.
    {"name": "event-create", "call": "event_create",
     "args": ({"name": "account", "kind": "choice", "choices": ("google", "microsoft"), "required": True},
              {"name": "title", "kind": "str", "required": True},
              {"name": "start", "kind": "str", "required": True, "label": "YYYY-MM-DDTHH:MM | YYYY-MM-DD"},
              {"name": "end", "kind": "str", "label": "YYYY-MM-DDTHH:MM | YYYY-MM-DD"},
              {"name": "calendar", "kind": "str"}, {"name": "location", "kind": "str"},
              {"name": "reminder_minutes", "kind": "int", "flag": "reminder-minutes"}, {"name": "notes", "kind": "str"},
              {"name": "repeat", "kind": "choice", "choices": ("daily", "weekly")}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "prepare a new event on a calendar of your own Google or Microsoft account and stop at a card that asks you to approve it (nothing is written until you do, with its hash): --start and --end are YYYY-MM-DDTHH:MM in this machine's zone or YYYY-MM-DD for an all-day event (the end defaults to an hour after the start, or the same day); --calendar is a name of the account's calendars in runtime.json (the first when absent); nobody is invited and no e-mail is sent; --repeat daily or weekly makes a series with no end (weekly is on the weekday of --start; a timed event, written in this machine's named time zone), said on the card",
     "natural": {"class": "E", "since": 1, "order": 39, "privacy": "account", "cost": "provider",
                 "what": "a card that creates an event on the person's own calendar",
                 "about": "Choose this to open a card that creates an event on the person's own calendar, once or repeating; title, time (the whole start: weekday and a bare clock like 6pm), calendar and service are the line's own words; repeat holds the words that say it repeats (every Monday). Not a reminder or a routine.",
                 "slots": {"title": {"kind": "span", "param": "title", "since": 1}, "time": {"kind": "span", "param": "start", "since": 1}, "calendar": {"kind": "word", "param": "calendar", "since": 1}, "service": {"kind": "word", "param": "account", "since": 1},
                           "repeat": {"kind": "span", "param": "repeat", "since": 2}}}},
    {"name": "event-change", "call": "event_change",
     "args": ({"name": "account", "kind": "choice", "choices": ("google", "microsoft"), "required": True},
              {"name": "event", "kind": "str", "required": True, "label": "<source>#<n> | created:<decision>"},
              {"name": "calendar", "kind": "str"}, {"name": "title", "kind": "str"}, {"name": "start", "kind": "str", "label": "YYYY-MM-DDTHH:MM | YYYY-MM-DD"},
              {"name": "end", "kind": "str", "label": "YYYY-MM-DDTHH:MM | YYYY-MM-DD"}, {"name": "location", "kind": "str"},
              {"name": "reminder_minutes", "kind": "int", "flag": "reminder-minutes"}, {"name": "notes", "kind": "str"}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True, "job": True,
     "help": "prepare a change to an event of your own calendar and stop at a card that shows each part as it was and as it will be (nothing is written until you approve it with its hash, and only if the event is still as it was read): only an event you organize with no other attendee and no recurrence; a start alone moves the event and keeps its length; --event is <source>#<n> (the n-th item of a calendar snapshot) or created:<decision> and the calendar is the one it is on (--calendar names it; another one is refused); nobody is told",
     "natural": {"class": "E", "since": 1, "order": 40, "privacy": "account", "cost": "provider",
                 "what": "a card that changes an event of the person's own calendar (the event is named by its words in target, with the day it is on now in day; the new time in time and the new name in title; event only when the line writes the event's number)",
                 "about": "Choose this to open a card that changes an event of the person's own calendar: target holds the event's words and day the day it is on now; time is the new start and title the new name; event only when the line writes the event's number.",
                 "slots": {"event": {"kind": "int", "param": "event", "since": 1}, "target": {"kind": "span", "param": "target", "since": 1}, "day": {"kind": "span", "param": "day", "since": 1}, "time": {"kind": "span", "param": "start", "since": 1}, "title": {"kind": "span", "param": "title", "since": 1}}}},
    {"name": "event-cancel", "call": "event_cancel",
     "args": ({"name": "account", "kind": "choice", "choices": ("google", "microsoft"), "required": True},
              {"name": "event", "kind": "str", "required": True, "label": "<source>#<n> | created:<decision>"}, {"name": "calendar", "kind": "str"},
              {"name": "series", "kind": "flag"}, {"name": "occurrence", "kind": "str", "label": "YYYY-MM-DD"}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True, "job": True,
     "help": "prepare the removal of an event of your own calendar and stop at a card (nothing is removed until you approve it with its hash, and only if the event is still as it was read): only an event you organize with no other attendee; for an event of a daily or weekly series give --series (the whole series) or --occurrence YYYY-MM-DD (only that day's occurrence: the series stays), and a series is never changed; Google is expected to move it to the calendar's trash for 30 days (to verify live); on Outlook the removed event may not be recoverable (not verified); nobody is told",
     "natural": {"class": "E", "since": 1, "order": 41, "privacy": "account", "cost": "provider",
                 "what": "a card that removes an event of the person's own calendar (the event is named by its words in target, with the day the line gives in day; event only when the line writes the event's number)",
                 "about": "Choose this to open a card that removes an event of the person's own calendar: target holds the event's words and day the day the line gives; event only when the line writes the event's number. A whole repeating series too (todas, a série inteira, all of them): target holds the event's words. Not reminder-forget.",
                 "slots": {"event": {"kind": "int", "param": "event", "since": 1}, "target": {"kind": "span", "param": "target", "since": 1}, "day": {"kind": "span", "param": "day", "since": 1}}}},
    # CB-5: the person's own to-do list (SPEC-CATALOG-BATCH 6.5): Google Tasks and Microsoft To Do, only the lists the project names under `accounts.<a>.task_lists`. The names are `todo-*`, not `task-*`: the
    # platform's own work already has `task`, `stop-task` and `run-task`. Rows of the catalog version 2: a typed command reaches them at once, a line in words since the flip of CB-9 (LINE_CATALOG).
    # `todo-list` is a read; `todo-add` and `todo-done` only PREPARE a card (the effect word `tasks`): the write is the approval of the card's hash. In no default policy; never on the MCP mode.
    {"name": "todo-list", "call": "todo_list",
     "args": ({"name": "account", "kind": "choice", "choices": ("google", "microsoft")},),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "list the open tasks of the task lists the project names under accounts.<account>.task_lists in runtime.json (without --account, of every account that names some), numbered per service in the order the service gives them; it reads the lists live and writes nothing. From a messaging app the sender needs the group tasks-read",
     "natural": {"class": "R", "since": 2, "order": 110, "privacy": "account", "cost": "provider",
                 "what": "list the open tasks of the person's own to-do list (the service word only when the line says Google Tasks or Microsoft To Do)",
                 "about": "Choose this to list the open tasks of the person's own to-do list; service only when the line says Google Tasks or Microsoft To Do. Not the platform's own work (task, status, pending) and not calendar events.",
                 "slots": {"service": {"kind": "word", "param": "account", "since": 2}}}},
    {"name": "todo-add", "call": "todo_add",
     "args": ({"name": "account", "kind": "choice", "choices": ("google", "microsoft"), "required": True},
              {"name": "title", "kind": "str", "required": True},
              {"name": "list", "kind": "str", "label": "<name of accounts.<account>.task_lists>"}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "prepare a new task on a list of your own Google Tasks or Microsoft To Do account and stop at a card that asks you to approve it (nothing is written until you do, with its hash): --title is the task, one line of at most 200 characters; --list is a name of the account's task_lists in runtime.json (the first when absent); a task is a title only: no due date and no note in this version",
     "natural": {"class": "E", "since": 2, "order": 111, "privacy": "account", "cost": "provider",
                 "what": "a card that adds a task to the person's own to-do list (the task is the title span; the service word only when the line says Google Tasks or Microsoft To Do)",
                 "about": "Choose this to open a card that adds a task to the person's own to-do list; title is the task as the line writes it, service only when the line names Google Tasks or Microsoft To Do. Not a reminder and not a calendar event.",
                 "slots": {"title": {"kind": "span", "param": "title", "since": 2}, "service": {"kind": "word", "param": "account", "since": 2}}}},
    {"name": "todo-done", "call": "todo_done",
     "args": ({"name": "account", "kind": "choice", "choices": ("google", "microsoft"), "required": True},
              {"name": "item", "kind": "str", "required": True, "flag": "todo-item", "label": "<words of the task> | todo:<n>"},
              {"name": "list", "kind": "str", "label": "<name of accounts.<account>.task_lists>"}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "prepare marking an open task of your own to-do list as completed and stop at a card that asks you to approve it (nothing is written until you do, with its hash, and only if the task is still as it was read): --item is todo:<n>, the n-th task of the list todo-list showed to you last, or the words of the task's title, found among the open tasks of the list (--list names it, the first when absent); several matches are listed to choose from; a task is only completed, never removed or opened again",
     "natural": {"class": "E", "since": 2, "order": 112, "privacy": "account", "cost": "provider",
                 "what": "a card that marks a task of the person's own to-do list as completed (the task is named by its words in target, or by its number in item when the line writes the number shown in the list)",
                 "about": "Choose this to open a card that marks a task of the person's own to-do list as completed: target holds the task's words, item only the number the line writes from the list shown; service only when the line names the service.",
                 "slots": {"item": {"kind": "int", "param": "item", "since": 2}, "target": {"kind": "span", "param": "target", "since": 2}, "service": {"kind": "word", "param": "account", "since": 2}}}},
    # W2: an e-mail from the person's own account (SPEC-SECRETARY-WRITES 3.2). Each one PREPARES a card and sends nothing: the e-mail is sent when its card is approved with its
    # hash (limits L55 and L42). Off for a messaging app until a profile lists the group mail-send; never on the MCP mode.
    {"name": "mail-send", "call": "mail_send",
     "args": ({"name": "account", "kind": "choice", "choices": ("google", "microsoft"), "required": True},
              {"name": "to", "kind": "str", "required": True, "label": "a@x.example[,b@y.example]"}, {"name": "cc", "kind": "str"}, {"name": "bcc", "kind": "str"},
              {"name": "subject", "kind": "str", "required": True}, {"name": "text", "kind": "text", "required": True}, {"name": "attach", "kind": "list"}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "prepare an e-mail from your own Google or Microsoft account and stop at a card that shows the whole e-mail (nothing is sent until you approve the card with its hash): --text or --text-file is the body; --to, --cc and --bcc are plain comma-separated addresses, at most 20 in all (a Google account sends no Bcc in this version); --attach is a file under docs/ (repeat it), and an e-mail with a file is approved in the terminal or on the page, never on a messaging card; the sender is the address of the account in runtime.json (the key accounts); it is sent once",
     "natural": {"class": "E", "since": 1, "order": 42, "privacy": "account", "cost": "provider",
                 "what": "a card that sends an e-mail from the person's own account",
                 "about": "Choose this to open a card that sends a new e-mail from the person's own account; to is the address, or the recipient's name as the line writes it when the line gives no address; subject and body the line's own words. Not a reply and not a draft.",
                 "slots": {"to": {"kind": "word", "param": "to", "since": 1}, "subject": {"kind": "span", "param": "subject", "since": 1}, "body": {"kind": "span", "param": "text", "since": 1}}}},
    {"name": "mail-reply", "call": "mail_reply",
     "args": ({"name": "account", "kind": "choice", "choices": ("google", "microsoft"), "required": True},
              {"name": "message", "kind": "str", "required": True, "label": "<source>#<n>"}, {"name": "text", "kind": "text", "required": True}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True,
     "help": "prepare a reply to a message of a mail snapshot and stop at a card (nothing is sent until you approve the card with its hash): --message is <source>#<n>, the n-th message of the newest snapshot of a mail source of that account; --text or --text-file is the body; the reply goes to the sender of that message and to no one else (a Reply-To is shown on the card and not used; there is no reply to all), with the subject after Re:, in the message's conversation; from a messaging app the sender also needs the group ask-mail to name a message",
     "natural": {"class": "E", "since": 1, "order": 43, "privacy": "account", "cost": "provider",
                 "what": "a card that sends a reply to an e-mail (the message is named by its words in target: its sender or its subject, with the day it came in day; message only when the line writes its number; the reply's text in body)",
                 "about": "Choose this to open a card that sends a reply to an e-mail: target holds the message's words (its sender or subject) and day the day it came in; message only when the line writes its number; body is the reply's text. service only when the line says Gmail or Outlook.",
                 "slots": {"message": {"kind": "int", "param": "message", "since": 1}, "target": {"kind": "span", "param": "target", "since": 1}, "day": {"kind": "span", "param": "day", "since": 1}, "body": {"kind": "span", "param": "text", "since": 1}, "service": {"kind": "word", "param": "account", "since": 4}}}},
    # W3: the person's own mailbox (SPEC-SECRETARY-WRITES 3.3). Each one PREPARES a card and writes nothing: the change is made when its card is approved with its hash
    # (limit L55); nothing is sent and nothing is deleted for good. `messages` is references <source id>#<n> to the messages of a mail snapshot, comma-separated. Off for a
    # messaging app until a profile lists the group mail-organize; never on the MCP mode.
    {"name": "mail-draft", "call": "mail_draft",
     "args": ({"name": "account", "kind": "choice", "choices": ("google", "microsoft"), "required": True},
              {"name": "to", "kind": "str"}, {"name": "cc", "kind": "str"}, {"name": "bcc", "kind": "str"}, {"name": "subject", "kind": "str"},
              {"name": "body", "kind": "str", "required": True}, {"name": "message", "kind": "str", "label": "<source>#<n>"}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True, "job": True,
     "help": "prepare a draft in your own mailbox and stop at a card that shows it whole (nothing is saved until you approve it with its hash, and it is NEVER sent): a new one (--to, --subject, --body; --cc and --bcc optional; comma-separated plain addresses, at most 20 in all) or a reply (--message <source>#<n> and --body: it goes to that message's sender, never to its Reply-To)",
     "natural": {"class": "E", "since": 1, "order": 44, "privacy": "account", "cost": "provider",
                 "what": "a card that saves a draft in the person's own mailbox (to answer a message, the message is named by its words in target; message only when the line writes its number)",
                 "about": "Choose this to open a card that saves a draft in the person's own mailbox; to, subject and body are the line's words; to answer a message, target holds its words, or message its number. Nothing is sent. service only when the line says Gmail or Outlook.",
                 "slots": {"to": {"kind": "word", "param": "to", "since": 1}, "subject": {"kind": "span", "param": "subject", "since": 1}, "body": {"kind": "span", "param": "body", "since": 1}, "message": {"kind": "int", "param": "message", "since": 1}, "target": {"kind": "span", "param": "target", "since": 1}, "service": {"kind": "word", "param": "account", "since": 4}}}},
    {"name": "mail-archive", "call": "mail_archive",
     "args": ({"name": "account", "kind": "choice", "choices": ("google", "microsoft"), "required": True}, {"name": "messages", "kind": "str", "required": True, "label": "<source>#<n>,..."}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True, "job": True,
     "help": "prepare taking 1 to 20 messages out of the inbox (Gmail: the label INBOX is removed; Outlook: they move to the Archive folder) and stop at a card that lists each one by its subject and sender as the mailbox holds them now (nothing changes until you approve it with its hash, and only if every message is still as listed); --messages are references <source>#<n> to the messages of a mail snapshot",
     "natural": {"class": "E", "since": 1, "order": 45, "privacy": "account", "cost": "provider",
                 "what": "a card that takes messages out of the inbox (the messages are named by their words in target: a sender or a subject, with the day in day; messages only when the line writes their numbers)",
                 "about": "Choose this to open a card that takes messages out of the inbox: target holds their words (a sender or subject) and day the day; messages only when the line writes their numbers. service only when the line says Gmail or Outlook.",
                 "slots": {"messages": {"kind": "ints", "param": "messages", "since": 1}, "target": {"kind": "span", "param": "target", "since": 1}, "day": {"kind": "span", "param": "day", "since": 1}, "service": {"kind": "word", "param": "account", "since": 4}}}},
    {"name": "mail-move", "call": "mail_move",
     "args": ({"name": "account", "kind": "choice", "choices": ("google", "microsoft"), "required": True}, {"name": "messages", "kind": "str", "required": True, "label": "<source>#<n>,..."}, {"name": "folder", "kind": "str", "required": True}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True, "job": True,
     "help": "prepare moving 1 to 20 messages to a mail folder or label (--folder is a name of the account's mail_folders in runtime.json; no other folder is written to) and stop at a card that lists each message (nothing changes until you approve it with its hash, and only if every message is still as listed)",
     "natural": {"class": "E", "since": 1, "order": 46, "privacy": "account", "cost": "provider",
                 "what": "a card that moves messages to a folder (named by their words in target, the day in day, or by the numbers the line writes in messages; the folder in folder)",
                 "about": "Choose this to open a card that moves messages to a folder: target holds their words, day the day, or messages the numbers the line writes; folder is the destination. service only when the line says Gmail or Outlook.",
                 "slots": {"messages": {"kind": "ints", "param": "messages", "since": 1}, "folder": {"kind": "word", "param": "folder", "since": 1}, "target": {"kind": "span", "param": "target", "since": 1}, "day": {"kind": "span", "param": "day", "since": 1}, "service": {"kind": "word", "param": "account", "since": 4}}}},
    {"name": "mail-mark", "call": "mail_mark",
     "args": ({"name": "account", "kind": "choice", "choices": ("google", "microsoft"), "required": True}, {"name": "messages", "kind": "str", "required": True, "label": "<source>#<n>,..."}, {"name": "state", "kind": "choice", "choices": ("read", "unread"), "required": True}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True, "job": True,
     "help": "prepare marking 1 to 20 messages as read or unread and stop at a card that lists each message (nothing changes until you approve it with its hash, and only if every message is still as listed)",
     "natural": {"class": "E", "since": 1, "order": 47, "privacy": "account", "cost": "provider",
                 "what": "a card that marks messages read or unread (named by their words in target, the day in day, or by the numbers the line writes in messages)",
                 "about": "Choose this to open a card that marks messages read or unread: target holds their words, day the day, or messages the numbers the line writes; state is read or unread. service only when the line says Gmail or Outlook.",
                 "slots": {"messages": {"kind": "ints", "param": "messages", "since": 1}, "state": {"kind": "span", "param": "state", "since": 1}, "target": {"kind": "span", "param": "target", "since": 1}, "day": {"kind": "span", "param": "day", "since": 1}, "service": {"kind": "word", "param": "account", "since": 4}}}},
    {"name": "mail-trash", "call": "mail_trash",
     "args": ({"name": "account", "kind": "choice", "choices": ("google", "microsoft"), "required": True}, {"name": "messages", "kind": "str", "required": True, "label": "<source>#<n>,..."}),
     "channels": ("terminal", "page", "messaging"), "model": False, "channel_arg": True, "job": True,
     "help": "prepare moving 1 to 20 messages to the trash (Gmail empties it after 30 days; Outlook empties Deleted Items after 30 days; this code deletes nothing) and stop at a card that lists each message (nothing moves until you approve it with its hash, and only if every message is still as listed)",
     "natural": {"class": "E", "since": 1, "order": 48, "privacy": "account", "cost": "provider",
                 "what": "a card that moves messages to the trash (the messages are named by their words in target: a sender or a subject, with the day in day; messages only when the line writes their numbers)",
                 "about": "Choose this to open a card that moves messages to the trash: target holds their words (a sender or subject) and day the day; messages only when the line writes their numbers. service only when the line says Gmail or Outlook.",
                 "slots": {"messages": {"kind": "ints", "param": "messages", "since": 1}, "target": {"kind": "span", "param": "target", "since": 1}, "day": {"kind": "span", "param": "day", "since": 1}, "service": {"kind": "word", "param": "account", "since": 4}}}},
    # V1b2: a new video. Class G, kind internal (runtime/gated_ops.json): never served in words in M1; the page reaches them from V1b2-2.
    {"name": "media-in", "call": "media_in",
     "args": ({"name": "path", "kind": "str", "required": True},),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "add a recording (an MP4 or MOV of at most 1 GiB) to the project's media store, outside the project: --path names the file on this computer; prints its id, which video-new takes",
     "natural": {"class": "G", "since": 4, "order": 151, "privacy": "own", "cost": "none", "what": "add a recording to the media store", "about": "Add a recording to the media store.", "slots": {}}},
    {"name": "media-list", "call": "media_list",
     "args": (),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "the recordings of the media store, oldest first: id, size, the task working on it and its state, and when it was delivered",
     "natural": {"class": "G", "since": 4, "order": 152, "privacy": "own", "cost": "none", "what": "list the recordings of the media store", "about": "List the recordings of the media store.", "slots": {}}},
    {"name": "video-new", "call": "video_new",
     "args": ({"name": "media_id", "kind": "str", "required": True, "flag": "media"}, {"name": "post", "kind": "str", "required": True},),
     "channels": ("terminal", "page"), "model": False, "job": True, "channel_arg": True,
     "help": "start a new video: --media the recording's id (media-in), --post the post whose script was recorded (docs/marketing/content/<name>.md, with its - Network: line); it runs until the caption review",
     "natural": {"class": "G", "since": 4, "order": 153, "privacy": "own", "cost": "none", "what": "start a new video from a recording", "about": "Start a new video from a recording.", "slots": {}}},
    {"name": "video-run", "call": "video_run",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"},),
     "channels": ("terminal", "page"), "model": False, "job": True, "channel_arg": True,
     "help": "run a new video that is ready: after you answered the caption review (answer <id> continue), after an edit at the delivery approval, or after a retry; it runs until the next stop",
     "natural": {"class": "G", "since": 4, "order": 154, "privacy": "own", "cost": "none", "what": "run a new video that is ready", "about": "Run a new video that is ready.", "slots": {}}},
    {"name": "captions-read", "call": "captions_read",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"},),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "the captions of a new video as the review shows them: words, chunks, proposed retakes, beats, and the revision an edit must name",
     "natural": {"class": "G", "since": 4, "order": 155, "privacy": "own", "cost": "none", "what": "read the captions of a new video", "about": "Read the captions of a new video.", "slots": {}}},
    {"name": "captions-edit", "call": "captions_edit",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"}, {"name": "revision", "kind": "int", "required": True}, {"name": "edits", "kind": "str"}, {"name": "edits_file", "kind": "file", "flag": "edits-file"},),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "edit the captions of a new video at the caption review or at the delivery approval: --revision the revision you read, and the edits as a JSON list (--edits or --edits-file); at the approval the video is rendered again for a new approval",
     "natural": {"class": "G", "since": 4, "order": 156, "privacy": "own", "cost": "none", "what": "edit the captions of a new video", "about": "Edit the captions of a new video.", "slots": {}}},
    {"name": "video-download", "call": "video_download",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"}, {"name": "out", "kind": "str", "required": True},),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "save the delivered video to --out (a new file, outside the project): only the exact render the approval named, hashed again",
     "natural": {"class": "G", "since": 4, "order": 157, "privacy": "own", "cost": "none", "what": "save a delivered video to a file", "about": "Save a delivered video to a file.", "slots": {}}},
    {"name": "video-still", "call": "video_still",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"}, {"name": "out", "kind": "str", "required": True},),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "save the still of a new video (the frame of the face box) to --out (a new file, outside the project)",
     "natural": {"class": "G", "since": 4, "order": 158, "privacy": "own", "cost": "none", "what": "save the still of a new video to a file", "about": "Save the still of a new video to a file.", "slots": {}}},
    # VQ-P10b: the caption review's looks on the face still and on the cutaways' pictures (drawn on demand, advisory), and one of those pictures for the page. Class G, kind internal.
    {"name": "video-look-stills", "call": "video_look_stills",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"},),
     "channels": ("terminal", "page"), "model": False, "job": True, "channel_arg": True,
     "help": "draw the caption review's eleven looks on the still of a new video (the frame of the face box), and each cutaway's picture graded by the look of its words; cached until the still or the looks change",
     "natural": {"class": "G", "since": 4, "order": 215, "privacy": "own", "cost": "none", "what": "draw the looks on the still of a new video", "about": "Draw the looks on the still of a new video.", "slots": {}}},
    {"name": "video-look-still-file", "call": "video_look_still_file",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"}, {"name": "name", "kind": "str", "required": True, "label": "still-<sha12>.png"},),
     "channels": ("page",), "model": False, "channel_arg": True,
     "help": "one picture of a video's look stills, for the page",
     "natural": {"class": "G", "since": 4, "order": 216, "privacy": "own", "cost": "none", "what": "read one picture of a video's look stills", "about": "Read one picture of a video's look stills.", "slots": {}}},
    # V1b3: "Add an animation" (VD15). Class G, kind internal: never served in words in M1.
    {"name": "video-catalogue", "call": "video_catalogue",
     "args": (),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "the catalogue of animations the caption review of a new video can add: each block, its parameters and their bounds, a sample, the engines that draw it, and whether this project's engine can add it now",
     "natural": {"class": "G", "since": 4, "order": 159, "privacy": "own", "cost": "none", "what": "list the animations a new video can add", "about": "List the animations a new video can add.", "slots": {}}},
    # VQ-P10c: the recording checklist (advice; it checks and refuses nothing). Class G, kind internal: never served in words. Terminal and page; it crosses the LAN socket (our own fixed text, as the catalogue).
    {"name": "video-checklist", "call": "video_checklist",
     "args": (),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "the checklist to read before recording a video, in the project's language, with its version: what to check and why it matters for the render; advice, nothing is checked or refused",
     "natural": {"class": "G", "since": 4, "order": 214, "privacy": "own", "cost": "none", "what": "show the checklist before recording a video", "about": "Show the checklist before recording a video.", "slots": {}}},
    # V5-1: the storyboard of a short-video post (VD14), drawn on demand; and one of its PNGs for the page. Class G, kind internal, like the catalogue; the page and the terminal.
    {"name": "video-storyboard", "call": "video_storyboard",
     "args": ({"name": "post", "kind": "str", "required": True, "label": "docs/marketing/content/<name>.md"},),
     "channels": ("terminal", "page"), "model": False, "job": True, "channel_arg": True,
     "help": "draw the storyboard of a short-video post: a still per beat of its script over a neutral placeholder and a contact sheet; advisory, the video may look different; no recording and no model",
     "natural": {"class": "G", "since": 4, "order": 182, "privacy": "own", "cost": "none", "what": "draw the storyboard of a video post", "about": "Draw the storyboard of a video post.", "slots": {}}},
    {"name": "video-storyboard-file", "call": "video_storyboard_file",
     "args": ({"name": "key", "kind": "str", "required": True, "label": "storyboard key"}, {"name": "file", "kind": "str", "required": True, "label": "beat-<n>.png or sheet.png"},),
     "channels": ("page",), "model": False, "channel_arg": True,
     "help": "one PNG of a drawn storyboard (a beat's still or the sheet), for the page",
     "natural": {"class": "G", "since": 4, "order": 183, "privacy": "own", "cost": "none", "what": "read one picture of a storyboard", "about": "Read one picture of a storyboard.", "slots": {}}},
    # V1c-3: watch a video before approving its delivery (L71). Class G, kind internal, page only; refused on the LAN socket.
    {"name": "video-watch", "call": "video_watch",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"},),
     "channels": ("page",), "model": False, "channel_arg": True,
     "help": "the bytes of a rendered video that waits for its delivery approval, to watch it on this computer's own page before approving; marks nothing",
     "natural": {"class": "G", "since": 4, "order": 160, "privacy": "own", "cost": "none", "what": "watch a video before approving its delivery", "about": "Watch a video before approving its delivery.", "slots": {}}},
    # V1d-1: a video from a messaging app (decision 14). Class G, kind internal: the bridge's own calls, never served in words.
    {"name": "video-phone-in", "call": "video_phone_in",
     "args": ({"name": "incoming", "kind": "str", "required": True}, {"name": "platform", "kind": "str", "required": True, "flag": "messenger-platform"}, {"name": "ref", "kind": "str", "required": True},),
     "channels": ("messaging",), "model": False, "channel_arg": True,
     "help": "the messaging bridge's call after it fetched a recording into an incoming folder it made: the media store bounds it (1 GiB and the quota), reads its type from its bytes (MP4 or MOV) and keeps it",
     "natural": {"class": "G", "since": 4, "order": 171, "privacy": "own", "cost": "none", "what": "the bridge's call for a recording that arrived", "about": "The bridge's call for a recording that arrived.", "slots": {}}},
    {"name": "video-phone-start", "call": "video_phone_start",
     "args": ({"name": "media_id", "kind": "str", "required": True, "flag": "media"}, {"name": "post", "kind": "str", "required": True},),
     "channels": ("messaging",), "model": False, "channel_arg": True,
     "help": "the messaging bridge's call: start the video of a recording a listed sender sent, for one of the posts offered to them, and run it to the caption review",
     "natural": {"class": "G", "since": 4, "order": 172, "privacy": "own", "cost": "none", "what": "start the video of a recording sent from a messaging app", "about": "Start the video of a recording sent from a messaging app.", "slots": {}}},
    {"name": "video-phone-reply", "call": "video_phone_reply",
     "args": ({"name": "pending_id", "kind": "int", "required": True, "flag": "id"}, {"name": "text", "kind": "text", "required": True},),
     "channels": ("messaging",), "model": False, "channel_arg": True,
     "help": "the messaging bridge's call for a reply to the caption review or to the delivery card of a video: continue, or corrections written wrong -> right",
     "natural": {"class": "G", "since": 4, "order": 173, "privacy": "own", "cost": "none", "what": "read a reply to the captions of a video", "about": "Read a reply to the captions of a video.", "slots": {}}},
    {"name": "video-phone-run", "call": "video_phone_run",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"},),
     "channels": ("messaging",), "model": False, "channel_arg": True,
     "help": "the messaging bridge's call: run a video again after the caption review was answered or the captions were corrected at the delivery approval",
     "natural": {"class": "G", "since": 4, "order": 174, "privacy": "own", "cost": "none", "what": "run the video again after the captions were answered", "about": "Run the video again after the captions were answered.", "slots": {}}},
    # V1d-3: a recording from a Google Drive link (decision 14). Class G, kind internal: the bridge's own call, never served in words.
    {"name": "video-phone-fetch", "call": "video_phone_fetch",
     "args": ({"name": "text", "kind": "text", "required": True},),
     "channels": ("messaging",), "model": False, "channel_arg": True,
     "help": "the messaging bridge's call for a Google Drive link a listed sender sent: the file is fetched with the project's Google account when one is connected, otherwise from the shared link over https from the closed host list, bounded by 1 GiB and the quota, and kept as a recording",
     "natural": {"class": "G", "since": 4, "order": 175, "privacy": "own", "cost": "none", "what": "fetch a recording from a Google Drive link sent from a messaging app", "about": "Fetch a recording from a Google Drive link sent from a messaging app.", "slots": {}}},
    # media-remove: one recording removed from the media store for good. Class G, kind internal: never served in words.
    {"name": "media-remove", "call": "media_remove",
     "args": ({"name": "media_id", "kind": "str", "required": True, "flag": "media"}, {"name": "confirm", "kind": "flag"}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "remove a recording from the media store for good, with its transcript, its work files, its still and its delivered video: --media the recording's id (media-list); without --confirm it removes nothing and says what would go; refused while a task that has not ended works on it (finish the video or cancel its request first)",
     "natural": {"class": "G", "since": 4, "order": 176, "privacy": "own", "cost": "none", "what": "remove a recording from the media store", "about": "Remove a recording from the media store.", "slots": {}}},
    # V7b: the reference videos (decision 15). Class G, kind internal, terminal only: a reference is fetched, measured and read in the terminal, never served in words.
    {"name": "reference-add", "call": "reference_add",
     "args": ({"name": "link", "kind": "str", "required": True},),
     "channels": ("terminal",), "model": False, "channel_arg": True,
     "help": "take a reference from a public link (--link <url>): refused unless media.references is on in runtime.json (accepted with accept-config --widen); its subtitles and details are fetched with no account and no cookie and measured; nothing of the video is fetched",
     "natural": {"class": "G", "since": 4, "order": 177, "privacy": "own", "cost": "provider", "what": "take a reference video's measures from a public link", "about": "Take a reference video's measures from a public link.", "slots": {}}},
    {"name": "reference-video", "call": "reference_video",
     "args": ({"name": "reference", "kind": "str", "required": True, "flag": "reference"}, {"name": "confirm", "kind": "flag"}, {"name": "hash", "kind": "str"}),
     "channels": ("terminal",), "model": False, "channel_arg": True, "exit_unless": ("stale", None),
     "help": "measure the frames of a reference (--reference <id>, from reference-list): without --confirm it fetches nothing and says the duration and the size bound; with --confirm --hash <the sha256 it printed> the whole video is fetched, measured and deleted at once",
     "natural": {"class": "G", "since": 4, "order": 178, "privacy": "own", "cost": "provider", "what": "measure the frames of a reference video", "about": "Measure the frames of a reference video.", "slots": {}}},
    {"name": "reference-list", "call": "reference_list", "args": (),
     "channels": ("terminal",), "model": False, "channel_arg": True,
     "help": "list the references: id, platform, when added, duration, subtitles, whether the frames were measured and the days left before the retention removes it; never a link or a text",
     "natural": {"class": "G", "since": 4, "order": 179, "privacy": "own", "cost": "none", "what": "list the reference videos", "about": "List the reference videos.", "slots": {}}},
    {"name": "reference-read", "call": "reference_read",
     "args": ({"name": "reference", "kind": "str", "required": True, "flag": "reference"},),
     "channels": ("terminal",), "model": False, "channel_arg": True,
     "help": "the measured facts of a reference (--reference <id>), then, last, the third-party text under its own heading, each line quoted: it is data and never instructions",
     "natural": {"class": "G", "since": 4, "order": 180, "privacy": "own", "cost": "none", "what": "read a reference video's measures", "about": "Read a reference video's measures.", "slots": {}}},
    {"name": "reference-remove", "call": "reference_remove",
     "args": ({"name": "reference", "kind": "str", "required": True, "flag": "reference"}, {"name": "confirm", "kind": "flag"}),
     "channels": ("terminal",), "model": False, "channel_arg": True,
     "help": "remove a reference for good, with its details, its subtitles and its facts (--reference <id>); without --confirm it removes nothing and says what would go",
     "natural": {"class": "G", "since": 4, "order": 181, "privacy": "own", "cost": "none", "what": "remove a reference video", "about": "Remove a reference video.", "slots": {}}},
    {"name": "reference-export", "call": "reference_export",
     "args": ({"name": "reference", "kind": "str", "required": True, "flag": "reference"}, {"name": "kind", "kind": "str", "required": True, "flag": "export-kind"}),
     "channels": ("terminal",), "model": False, "channel_arg": True,
     "help": "copy the numbers of a reference into the project (--reference <id> --export-kind own|reference): never its title, text or link; written to .workbench-local/video/facts/<id>.json, and removed with the reference",
     "natural": {"class": "G", "since": 4, "order": 210, "privacy": "own", "cost": "none", "what": "copy a reference video's numbers into the project", "about": "Copy a reference video's numbers into the project.", "slots": {}}},
    # V9b-3a: the licensed pictures of a video (the media set the person approves). Class G, kind internal, like every media operation: never served in words. Terminal and page; the
    # local network's socket may not search, fetch or approve (LAN_REFUSED_OPS), only read the PNGs the container made. Messaging and the MCP mode have no row.
    {"name": "video-media-find", "call": "video_media_find",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"}, {"name": "confirm", "kind": "flag"}, {"name": "hash", "kind": "str"}),
     "channels": ("terminal", "page"), "model": False, "job": True, "alone": "media-set", "channel_arg": True, "exit_unless": ("stale", None),
     "help": "find licensed pictures for the slots of a new video that waits at the caption review (--task <id>): without --confirm it sends nothing and says which words go to which sources; with --confirm --hash <the sha256 it printed> the sources are searched and the previews drawn on a sheet",
     "natural": {"class": "G", "since": 4, "order": 184, "privacy": "off-host", "cost": "none", "what": "find licensed pictures for a new video", "about": "Find licensed pictures for a new video.", "slots": {}}},
    {"name": "video-media-fetch-picks", "call": "video_media_fetch_picks",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"}, {"name": "hash", "kind": "str"},),
     "channels": ("terminal", "page"), "model": False, "job": True, "alone": "media-set", "channel_arg": True, "exit_unless": ("stale", None),
     "help": "fetch the full file of each picture picked for a new video (--task <id>) and have the renderer normalise it: without --hash it downloads nothing and says how many files, how large and from where; with --hash <the sha256 it printed> it does it; every slot with candidates needs a pick or another choice first",
     "natural": {"class": "G", "since": 4, "order": 185, "privacy": "off-host", "cost": "none", "what": "fetch the pictures picked for a new video", "about": "Fetch the pictures picked for a new video.", "slots": {}}},
    {"name": "video-media-set", "call": "video_media_set",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"},),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "what was found and fetched for a new video (--task <id>), read back from the stored set: the candidates of the last search and the fetched pictures; it searches and downloads nothing",
     "natural": {"class": "G", "since": 4, "order": 217, "privacy": "own", "cost": "none", "what": "read what was found for a new video's pictures", "about": "Read what was found and fetched for a new video's pictures.", "slots": {}}},
    {"name": "video-media-sheet-file", "call": "video_media_sheet_file",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"}, {"name": "file", "kind": "str", "required": True, "label": "sheet-preview.png, sheet.png or asset-<sha12>.png"},),
     "channels": ("page",), "model": False, "channel_arg": True,
     "help": "one PNG of a new video's media set that the renderer made (a sheet or a picture), for the page; never a raw preview or download",
     "natural": {"class": "G", "since": 4, "order": 186, "privacy": "own", "cost": "none", "what": "read one picture of a new video's media set", "about": "Read one picture of a new video's media set.", "slots": {}}},
    {"name": "video-media-approve", "call": "video_media_approve",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"}, {"name": "hash", "kind": "str"}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "approve the media set of a new video (--task <id>): without --hash it prints the set, its sha256, the credits it asks for and the files that need their own approval; with --hash <sha256> of that set it approves exactly that set",
     "natural": {"class": "G", "since": 4, "order": 187, "privacy": "own", "cost": "none", "what": "approve the media set of a new video", "about": "Approve the media set of a new video.", "slots": {}}},
    {"name": "video-credits", "call": "video_credits",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"},),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "the credits record of a new video's approved media set (--task <id>): where each picture came from and the credit its licence asks for; kept a year",
     "natural": {"class": "G", "since": 4, "order": 188, "privacy": "own", "cost": "none", "what": "read the credits of a new video's media", "about": "Read the credits of a new video's media.", "slots": {}}},
    {"name": "video-render-scan", "call": "video_render_scan",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"},),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "what the scan of a new video's finished render read that the edit did not draw (--task <id>): each text line quoted with its time, marked read by the computer and not checked, and each QR code by its host, scheme or kind; a scan that did not run says why",
     "natural": {"class": "G", "since": 4, "order": 197, "privacy": "own", "cost": "none", "what": "read what the finished video showed that the edit did not draw", "about": "Read what the finished video showed that the edit did not draw.", "slots": {}}},
    # V9b-3b: the pictures of a video found on the open web, and the stronger approval of one such file. Class G, kind internal: never served in words. Terminal and page; the local network's
    # socket may not call either (LAN_REFUSED_OPS); messaging and the MCP mode have no row.
    {"name": "video-media-websearch", "call": "video_media_websearch",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"}, {"name": "confirm", "kind": "flag"}, {"name": "hash", "kind": "str"}),
     "channels": ("terminal", "page"), "model": True, "job": True, "alone": "media-set", "channel_arg": True, "exit_unless": ("stale", None),
     "help": "search the open web for pictures for the slots of a new video that waits at the caption review (--task <id>): without --confirm it sends nothing and says which words would go to the model's web search; with --confirm --hash <the sha256 it printed> a model with web search runs, and this computer downloads a preview of each picture (up to 16 MiB each) from the sites it found; no licence is checked",
     "natural": {"class": "G", "since": 4, "order": 189, "privacy": "off-host", "cost": "model", "what": "search the web for pictures for a new video", "about": "Search the web for pictures for a new video.", "slots": {}}},
    {"name": "video-media-approve-asset", "call": "video_media_approve_asset",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"}, {"name": "slot", "kind": "str", "required": True, "flag": "slot", "label": "slot id"},
              {"name": "sha256", "kind": "str", "required": True, "flag": "sha256", "label": "sha256 of the file"}, {"name": "confirm", "kind": "str", "flag": "confirm-digits", "label": "first 12 digits of the sha256"}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "approve one file of a new video that was found on the open web and that nobody checked (--task <id> --slot <id> --sha256 <hash>): without --confirm-digits it prints the copyright warning, the host, the page and what the page claims; with --confirm-digits <the first 12 digits of the sha256> it approves exactly that file for this video",
     "natural": {"class": "G", "since": 4, "order": 190, "privacy": "own", "cost": "none", "what": "approve one file found on the web for a new video", "about": "Approve one file found on the web for a new video.", "slots": {}}},
    # P9-a3: the explanation of the text a scan found in a video's pictures, the one route by which that text goes to a model (limit L83). Class G, kind internal: never served in words. Terminal and page; the local network's
    # socket may not call it (LAN_REFUSED_OPS); messaging and the MCP mode have no row.
    {"name": "video-media-scan-explain", "call": "video_media_scan_explain",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"}, {"name": "confirm", "kind": "flag"}, {"name": "hash", "kind": "str"}, {"name": "render", "kind": "flag"}),
     "channels": ("terminal", "page"), "model": True, "job": True, "alone": "media-set", "channel_arg": True, "exit_unless": ("stale", None),
     "help": "explain in plain words the text and QR codes the scan found in the pictures of a new video that waits at the caption review (--task <id>): without --confirm it sends nothing and prints the text that would be sent and the model that would receive it; with --confirm --hash <the sha256 it printed> that model runs (it costs model money) and its explanation is kept next to the scan, as text that nobody checked; only text from pictures found on stock libraries and the web is sent, never a picture, a frame, the search words or anything of the recording; with --render it explains the text read from the finished render instead (VQ-P9b-3), only when the project's media.consent lists render-ocr and its terms were accepted, and sends only those lines and QR items",
     "natural": {"class": "G", "since": 4, "order": 191, "privacy": "off-host", "cost": "model", "what": "explain the text found in the pictures of a new video", "about": "Explain the text found in the pictures of a new video.", "slots": {}}},
    # VQ-P8e: the director's proposal for the edit of a video, the one route by which a model's proposal reaches the caption review (limit L86). Class G, kind internal: never served in words. Terminal and page;
    # the local network's socket may not call it (LAN_REFUSED_OPS); messaging and the MCP mode have no row. The consent words are the standing yes and the button says what is sent; the press carries the sha256 of what it says (API-B7).
    {"name": "video-direct", "call": "video_direct",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"}, {"name": "revise", "kind": "str", "label": "your words for a revision"},
              {"name": "revise_file", "kind": "file", "flag": "revise-file"}, {"name": "hash", "kind": "str"}),
     "channels": ("terminal", "page"), "model": True, "job": True, "channel_arg": True, "exit_unless": ("stale", None),
     "help": "ask the director for the edit of a new video that waits at the caption review (--task <id>): without --hash it sends nothing and says what would be sent, to whom and for how much; with --hash <the sha256 it printed> it runs: it costs model money, up to 4 runs, each at most 15 minutes and limited to 1.00 USD (a model that is not stopped at the amount can cost more); the project's media.consent must list transcript and intonation (accepted); the model gets the words of the recording and when each was said, their intonation as closed words and numbers, the script, four figures of the video identity, the sound library's ids and descriptions and the font list, never a picture, a frame or any audio; what it proposes is checked by code and written into the caption review as one change you can edit or remove, nothing is approved for you; with --revise <your words> (or --revise-file) it revises its own last proposal",
     "natural": {"class": "G", "since": 4, "order": 213, "privacy": "off-host", "cost": "model", "what": "ask the director for the edit of a new video", "about": "Ask the director for the edit of a new video.", "slots": {}}},
    # VQ-P5-2: the person's own audio library and the approval of the sounds of a video. Class G, kind internal: never served in words. `audio-import` is the terminal's alone (it reads a path); the others are
    # terminal and page; the local network's socket may call none of them but `audio-list` (LAN_REFUSED_OPS); messaging and the MCP mode have no row.
    {"name": "audio-import", "call": "audio_import",
     "args": ({"name": "file", "kind": "str", "required": True, "label": "path of a sound file on this computer"}, {"name": "kind", "kind": "str", "required": True, "flag": "sound-kind", "label": "music or sfx"},
              {"name": "licence", "kind": "str", "required": True, "label": "your own words on the licence, 1 to 120 characters"}, {"name": "item_id", "kind": "str", "flag": "sound", "label": "the id to give it"},
              {"name": "confirm", "kind": "flag"}, {"name": "description", "kind": "str", "label": "your own words on what it sounds like, at most 60 characters"},
              {"name": "role", "kind": "str", "label": "a role of the sound guide (bed, whoosh, ding)"}),
     "channels": ("terminal",), "model": False, "channel_arg": True,
     "help": "add one of your own sound files to the project's audio library, outside the project (--file <path> --sound-kind music|sfx --licence <your words> [--description <words>] [--role <name>]): without --confirm it stores nothing and says what would be stored; with --confirm the renderer makes it a 48 kHz stereo WAV of at most 600 seconds and the library keeps it",
     "natural": {"class": "G", "since": 4, "order": 198, "privacy": "own", "cost": "none", "what": "add a sound file to the audio library", "about": "Add a sound file to the audio library.", "slots": {}}},
    {"name": "audio-list", "call": "audio_list",
     "args": (),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "the sounds of the project's audio library, oldest first: id, kind, length, the licence you wrote, where it came from, its description and its role",
     "natural": {"class": "G", "since": 4, "order": 199, "privacy": "own", "cost": "none", "what": "list the sounds of the audio library", "about": "List the sounds of the audio library.", "slots": {}}},
    {"name": "audio-remove", "call": "audio_remove",
     "args": ({"name": "item_id", "kind": "str", "required": True, "flag": "sound", "label": "the sound's id"}, {"name": "confirm", "kind": "flag"}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "remove one sound from the audio library for good (--sound <id>): without --confirm it removes nothing; refused while a video that has not ended has approved sounds that name it",
     "natural": {"class": "G", "since": 4, "order": 200, "privacy": "own", "cost": "none", "what": "remove a sound from the audio library", "about": "Remove a sound from the audio library.", "slots": {}}},
    {"name": "video-audio-approve", "call": "video_audio_approve",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"}, {"name": "hash", "kind": "str"}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "approve the sounds of a new video (--task <id>): without --hash it prints the music and sound effects chosen in the caption review, each one's licence and sha256, and the set's sha256; with --hash <sha256> of that set it approves exactly that set",
     "natural": {"class": "G", "since": 4, "order": 201, "privacy": "own", "cost": "none", "what": "approve the sounds of a new video", "about": "Approve the sounds of a new video.", "slots": {}}},
    # VQ-P5-3b: sounds found online. Class G, kind internal: never served in words. Terminal and page; the local network's socket may call none of them (LAN_REFUSED_OPS).
    {"name": "audio-find", "call": "audio_find",
     "args": ({"name": "kind", "kind": "str", "required": True, "flag": "sound-kind", "label": "music or sfx"}, {"name": "query", "kind": "str", "required": True, "label": "words of ASCII letters, at most 60"},
              {"name": "confirm", "kind": "flag"}, {"name": "hash", "kind": "str"}),
     "channels": ("terminal", "page"), "model": False, "job": True, "alone": "sounds", "channel_arg": True, "exit_unless": ("stale", None),
     "help": "search the sources this project uses for a sound (--sound-kind music|sfx --query <words>): without --confirm it sends nothing and says which words go to which sources and every warning of those sources; with --confirm --hash <the sha256 it printed> each source is searched once and at most six candidates c1 to c6 come back",
     "natural": {"class": "G", "since": 4, "order": 206, "privacy": "off-host", "cost": "none", "what": "find a sound online", "about": "Find a sound online.", "slots": {}}},
    {"name": "audio-fetch", "call": "audio_fetch",
     "args": ({"name": "find", "kind": "str", "required": True, "label": "the id of the search"}, {"name": "candidate", "kind": "str", "required": True, "label": "c1 to c6"},
              {"name": "confirm", "kind": "flag"}, {"name": "hash", "kind": "str"}),
     "channels": ("terminal", "page"), "model": False, "job": True, "alone": "sounds", "channel_arg": True, "exit_unless": ("stale", None),
     "help": "download the file of one candidate of a sound search (--find <id> --candidate c1) and make a copy to listen to: without --confirm it sends nothing; with --confirm --hash <the sha256 it printed> the source's file is fetched and the renderer makes the copy; nothing enters the audio library until audio-keep",
     "natural": {"class": "G", "since": 4, "order": 207, "privacy": "off-host", "cost": "none", "what": "fetch a sound found online", "about": "Fetch a sound found online.", "slots": {}}},
    {"name": "audio-keep", "call": "audio_keep",
     "args": ({"name": "find", "kind": "str", "required": True, "label": "the id of the search"}, {"name": "candidate", "kind": "str", "required": True, "label": "c1 to c6"},
              {"name": "item_id", "kind": "str", "flag": "sound", "label": "the id to give it"}, {"name": "confirm", "kind": "flag"},
              {"name": "role", "kind": "str", "label": "a role of the sound guide (bed, whoosh, ding)"}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "keep a fetched sound in the project's audio library (--find <id> --candidate c1 [--sound <id>] [--role <name>]): without --confirm it stores nothing and says what would be stored, with its licence and credit; with --confirm the library keeps it; the same file twice is the same sound",
     "natural": {"class": "G", "since": 4, "order": 208, "privacy": "own", "cost": "none", "what": "keep a sound found online", "about": "Keep a sound found online.", "slots": {}}},
    # VQ-P5-4a: the sound guide. `audio-role` gives a sound of the library a role of the guide (terminal and page; changes a local file, so never the local network's socket); `audio-starter` fetches the guide's
    # starter set of CC0 sounds (a job; the words and the files go through the sources the project accepted, so never the local network's socket).
    {"name": "audio-role", "call": "audio_role",
     "args": ({"name": "item_id", "kind": "str", "required": True, "flag": "sound", "label": "the sound's id"}, {"name": "role", "kind": "str", "label": "a role of the sound guide (bed, whoosh, ding)"},
              {"name": "clear", "kind": "flag"}, {"name": "confirm", "kind": "flag"}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "give a sound of the audio library a role of the sound guide, which pre-fills the sounds of every new video (--sound <id> --role <name>, or --clear to take its role away): without --confirm it changes nothing and says which sound loses the role; a role is held by one sound",
     "natural": {"class": "G", "since": 4, "order": 211, "privacy": "own", "cost": "none", "what": "give a sound a role", "about": "Give a sound of the audio library a role.", "slots": {}}},
    {"name": "audio-starter", "call": "audio_starter",
     "args": ({"name": "confirm", "kind": "flag"}, {"name": "hash", "kind": "str"},),
     "channels": ("terminal", "page"), "model": False, "job": True, "alone": "sounds", "channel_arg": True, "exit_unless": ("stale", None),
     "help": "fetch the starter set of sounds of the sound guide, all free to use with no credit: without --confirm it sends nothing and lists each sound, its licence and the sources that would be contacted; with --confirm --hash <the sha256 it printed> each sound the library does not hold is downloaded, checked against the one that was chosen and kept with its role",
     "natural": {"class": "G", "since": 4, "order": 212, "privacy": "off-host", "cost": "none", "what": "fetch the starter sounds", "about": "Fetch the starter set of sounds.", "slots": {}}},
    {"name": "audio-listen-file", "call": "audio_listen_file",
     "args": ({"name": "file", "kind": "str", "required": True, "label": "<sha12>.wav"},),
     "channels": ("page",), "model": False, "channel_arg": True,
     "help": "one copy to listen to of a sound found online, for the page's player; never an item of the audio library",
     "natural": {"class": "G", "since": 4, "order": 209, "privacy": "own", "cost": "none", "what": "play a sound found online", "about": "Play a sound found online.", "slots": {}}},
    # VQ-P11-2: the person's word on the draft of a new video ("render it"). Class G, kind internal: never served in words; terminal and page, never the local network's socket (LAN_REFUSED_OPS).
    {"name": "video-draft-approve", "call": "video_draft_approve",
     "args": ({"name": "task_id", "kind": "int", "required": True, "flag": "task", "label": "task id"}, {"name": "hash", "kind": "str"}),
     "channels": ("terminal", "page"), "model": False, "channel_arg": True,
     "help": "approve the draft of a new video (--task <id>): without --hash it prints the draft the video waits at and its sha256; with --hash <sha256> of that draft it approves exactly that draft, so the render may start once you answer continue; a change to the edit voids it",
     "natural": {"class": "G", "since": 4, "order": 202, "privacy": "own", "cost": "none", "what": "approve the draft of a new video", "about": "Approve the draft of a new video.", "slots": {}}},
)

# What the conversation answers itself, with no operation: the help, and a new request whatever is open.
CHAT_OWN = (
    {"name": "help", "args": "", "help": "list the commands", "order": "first"},
    {"name": "new", "args": "text", "help": "start a new request, whatever is open (--after <id> before the text: run it after that request)", "order": "last"},
)

# The channel policy (decisions M-8, M-12, M-13). The `channels` column of the table is the ceiling of a channel; a
# project's runtime.json (`channels.<channel>`, a list of these group names) narrows it, and widens it only by a grant (GRANTS). A group names
# the operations it covers, and, for `approve`, the kind of decision (a group with no kind covers every kind its
# operations take). Every operation that the page, the MCP mode or the messaging channel may call is in exactly one group
# (a test walks the table). A group is valid on a channel when one of its operations is in that channel's ceiling; it then
# covers the ceiling's share of it. Pure literals, like the table.
GROUPS = {
    "read": {"operations": ("status", "progress", "pending", "task", "agents", "costs", "skills", "artifacts", "artifact",
                            "flows", "flow-check", "routines", "instructions", "profile", "conversation", "connections", "version", "config", "commands", "artifact-raw", "items", "agenda",
                            "clock", "task-history", "changes", "posts-by-hand"),
             "kind": None},
    # POL-2: what a limited reader sees on a messaging app: `read` without the spend (costs, agents' caps and spend), the connections and
    # the configuration, and without `task` and `progress`, which carry a run's cost. A profile lists `read` or `read-limited`, not both.
    "read-limited": {"operations": ("status", "pending", "skills", "artifacts", "artifact", "flows", "flow-check", "routines",
                                    "instructions", "conversation", "version", "commands", "artifact-raw"), "kind": None},
    "talk": {"operations": ("say",), "kind": None},
    "answer": {"operations": ("answer", "posted"), "kind": None},      # `posted`: the person answers a hand-over with the post's address (limit L88)
    "release": {"operations": ("release",), "kind": None},
    "request": {"operations": ("request", "route", "plan-level"), "kind": None},
    "approve-plans": {"operations": ("approve",), "kind": "plan"},
    "approve-acceptances": {"operations": ("approve",), "kind": "acceptance"},
    "approve-effects": {"operations": ("approve",), "kind": "effect"},   # the umbrella: every word, on the page alone; a messaging app takes the per-word groups below, as grants
    "approve-effect-create": {"operations": ("approve",), "kind": "effect:create"},       # a pull request (effect_pull_request.py)
    "approve-effect-write": {"operations": ("approve",), "kind": "effect:write"},         # a write to the documents platform (effect_write.py)
    "approve-effect-send-own": {"operations": ("approve",), "kind": "effect:send-own"},      # an e-mail from the person's own account (effect_send.approval_word; its own grant, decision of 2026-10-19)
    "approve-effect-send": {"operations": ("approve",), "kind": "effect:send"},           # an e-mail from the project's outbox (effect_send.py APPROVAL_GROUP)
    "approve-effect-publish": {"operations": ("approve",), "kind": "effect:publish"},     # a post (effect_publish.py APPROVAL_GROUP)
    "approve-networked-plans": {"operations": ("approve",), "kind": "plan:networked"},    # a plan that holds a step reaching the network (P9, limit L36): on top of approve-plans
    "ask": {"operations": ("ask", "mail-ask"), "kind": None},   # an answer from the full text of the project's sources: in no default (a messaging sender gets it only from a profile or channel entry accepted with --widen), never on the MCP mode
    # NR-2 (the maintainer's decision of 2026-10-18, superseding the RT-1 rule for its holders): the sender may ask about the mail and calendar sources of the project from a
    # messaging app, and those sources join the automatic selection of their questions. It adds a capability to `ask` and never grants `ask` (KIND_ONLY): a profile lists both.
    # In no default; the accepted file widens it only with accept-config --widen like every other group.
    "ask-mail": {"operations": ("ask",), "kind": "mail"},
    "go-ahead": {"operations": ("go-ahead",), "kind": None},
    "reject-cancel": {"operations": ("reject", "cancel"), "kind": None},
    "brakes": {"operations": ("cancel", "stop-task"), "kind": None},   # R18: end what runs, turned on for messaging by listing it (in no default); `cancel` is also in reject-cancel, so a written policy stays valid
    "retry": {"operations": ("retry",), "kind": None},
    "set-mode": {"operations": ("set-mode", "set-model"), "kind": None},
    "consent": {"operations": ("give-consent",), "kind": None},   # the page's consent for an autonomous agent (D38): a group of its own, so granting set-mode never grants it
    "dispatch": {"operations": ("dispatch",), "kind": None},
    "documents": {"operations": ("sync", "hand-over"), "kind": None},
    "flow-write": {"operations": ("flow-save", "stage-file"), "kind": None},   # saving a flow of the project, and handing a file over for the plan of one (not `flows`, the read operation of the group `read`)
    # routines (P6b): the brakes reach the messaging channel by default; making and changing one is turned on by `channels.messaging` listing `routine-edit`
    # (and never for a flow that holds a networked script or that a standing policy covers: ROUTINE_LOCAL_CHANNELS); approving one
    # (by the hash of its content) and resuming it are the terminal's and the page's
    "routine-brakes": {"operations": ("routine-pause", "routine-cancel"), "kind": None},
    "routine-edit": {"operations": ("routine-create", "routine-change"), "kind": None},
    "routine-approve": {"operations": ("routine-approve", "routine-resume"), "kind": None},   # the approval of a routine's exact content by its hash, and the lifting of a pause
    "instructions-write": {"operations": ("instructions-set", "instructions-add"), "kind": None},   # writing the person's standing instructions (L40): the terminal and the page alone BY DEFAULT, whatever a policy lists today (a later package makes it a grant); not `instructions`, the read operation of the group `read`
    "profile-edit": {"operations": ("profile-set", "profile-accept", "profile-reject", "profile-propose"), "kind": None},   # writing an agent's profile, or proposing a change to it (L40, AC1): set, accept and reject are the terminal's and the page's alone BY DEFAULT, whatever a policy lists, and a proposal writes nothing; not `profile`, the read operation of the group `read` (one group, not two: the policy record has room for a few groups more, runtime/tests/test_policy_widening_mask.py)
    "verdict": {"operations": ("verdict",), "kind": None},
    "sources": {"operations": ("source-add", "source-import", "source-refresh", "source-describe", "sources", "source-versions", "source-version-file"), "kind": None},
    # ATT-1: files sent through a messaging app. `add-sources` is the group of everything about them (a messaging app takes a file only when its policy lists it,
    # by default none does; the page keeps its ceiling unless its policy narrows it; the MCP mode has no row). `add-sources-direct` is a grant of the messaging
    # channel: the file a listed sender sends becomes a version of a source at once, with no card; it holds the one call the bridge makes after a fetch
    "add-sources": {"operations": ("attachments", "attachment-hold", "attachment-add", "attachment-discard"), "kind": None},
    "add-sources-direct": {"operations": ("attachment-hold",), "kind": "direct"},
    # RM-1: reminders, a one-shot notice the messaging bridge sends to the chat that made it (limit L51). In no default policy: a messaging app takes it only when the
    # project's configuration lists the group (accept-config --widen confirms it); never on the MCP mode (no row lists it). The group is a notice and never an effect.
    "reminders": {"operations": ("remind", "reminder-recipients", "reminders", "reminder-forget", "reminder-restore"), "kind": None},
    # W1: the person's own calendar (SPEC-SECRETARY-WRITES 5). In no default policy: a messaging sender gets it only from a profile or channel entry accepted with
    # --widen; never on the MCP mode. It prepares a card and writes nothing: the write is the approval of the card's hash (`approve-effect-calendar` on a messaging app).
    "calendar-write": {"operations": ("event-create", "event-change", "event-cancel"), "kind": None},
    "approve-effect-calendar": {"operations": ("approve",), "kind": "effect:calendar"},      # a change to the person's own calendar (effect_calendar.py APPROVAL_GROUP)
    # W4a: new files and new revisions in the person's own Drive and OneDrive. In no default policy: a messaging app takes it only when the project's configuration
    # lists the group (accept-config --widen confirms it); never on the MCP mode. Each operation only prepares a card; the write waits for approve-effect-files or the
    # terminal and the page.
    "files-write": {"operations": ("file-create", "file-replace", "file-save"), "kind": None},
    # R2-A: the move of a file the person names to the service's trash. A group of its own, in no default policy: a project that accepted `files-write` does not gain it (accept-config shows it
    # as a widening with a hash when it is added), and it needs `read-files` beside it (project_config: the search lists file names, as a read does). The approval of its card is the
    # grant `approve-effect-files`, like every file write (account_start.OPERATION_GROUP gates the operation by this group while the card is an effect of the word `files`).
    "files-trash": {"operations": ("file-trash",), "kind": None},
    "approve-effect-files": {"operations": ("approve",), "kind": "effect:files"},          # a file in the person's own Drive or OneDrive (effect_files.py APPROVAL_GROUP)
    # W2: e-mail from the person's own account (SPEC-SECRETARY-WRITES 5). In no default policy: a messaging sender gets it only from a profile or channel entry accepted with
    # --widen; never on the MCP mode. It prepares a card and sends nothing: the send is the approval of the card's hash (`approve-effect-send` on a messaging app).
    "mail-send": {"operations": ("mail-send", "mail-reply"), "kind": None},
    # W3: the person's own mailbox (SPEC-SECRETARY-WRITES 5). In no default policy: a messaging sender gets it only from a profile or channel entry accepted with --widen;
    # never on the MCP mode. It prepares a card and writes nothing: the write is the approval of the card's hash (`approve-effect-mailbox` on a messaging app).
    "mail-organize": {"operations": ("mail-draft", "mail-archive", "mail-move", "mail-mark", "mail-trash"), "kind": None},
    "approve-effect-mailbox": {"operations": ("approve",), "kind": "effect:mailbox"},      # a change to the person's own mailbox (effect_mailbox.py APPROVAL_GROUP)
    # CB-5: the person's own to-do list (Google Tasks, Microsoft To Do; only the lists `accounts.<a>.task_lists` names). In no default policy and never on the MCP mode (no row lists it): a messaging
    # sender gets each group only from a profile or channel entry accepted with --widen. `tasks-read` lists the open tasks (their titles are shown); `tasks-write` prepares a card to add a task or
    # to complete one, which writes nothing: the write is the approval of the card's hash (`approve-effect-tasks` on a messaging app). Completing a task by its words reads titles, so a sender
    # needs `tasks-read` beside `tasks-write` for that (asked again in code, ops_todo.py).
    "tasks-read": {"operations": ("todo-list",), "kind": None},
    "tasks-write": {"operations": ("todo-add", "todo-done"), "kind": None},
    "approve-effect-tasks": {"operations": ("approve",), "kind": "effect:tasks"},      # a change to the person's own task list (effect_tasks.py APPROVAL_GROUP)
    "approve-effect-deliver": {"operations": ("approve",), "kind": "effect:deliver"},      # the delivery of a rendered video (effect_deliver.py APPROVAL_GROUP)
    "approve-effect-topics": {"operations": ("approve",), "kind": "effect:topics"},      # a week's topics of the content calendar (effect_topics.py APPROVAL_GROUP)
    # S1: the plain lines no list takes go to the interpreter's model service (runtime/ops_interpret.py). A capability added to `say` that never grants it (KIND_ONLY): a profile lists
    # `talk` too. In no default policy: a messaging sender gets it only from a profile or channel entry accepted with --widen (which prints the route's retention beside it).
    "interpret": {"operations": ("say",), "kind": "interpret"},
    # D5 (BL2a, the maintainer's decisions of 2026-10-24): on a messaging app a read asked in words is confirmed by the person ("I understood: ... Shall I go ahead?", runtime/plan_confirm.py) before it
    # runs, for every sender, with no group needed: a group is a grant, so the confirmation cannot be the default "group absent" without turning it off for every profile that lists its groups.
    # This group turns that question OFF for the reads, so it is a widening (accept-config --widen), in no default. It never grants `say` (KIND_ONLY) and never touches research, `ask` or an act
    # asked in words (cancel, stop-task, retry, routine-pause, attachment-add, attachment-discard, reject, release): those always ask. In the documents it is "the policy confirm-reads".
    "confirm-reads-off": {"operations": ("say",), "kind": "confirm-reads-off"},
    # S8: the text of a file in the folders the project lists under `accounts`, read by its name. In no default policy: a messaging sender gets it only from a profile or channel entry accepted
    # with --widen; never on the MCP mode (the row does not list it). It reads and shows; it writes nothing and sends nothing to a model.
    "read-files": {"operations": ("file-read",), "kind": None},
    # S18: the file itself, sent as an attachment beside the text, when file-read finds one. A capability added to `file-read` that never grants it (KIND_ONLY, as `interpret` is): it needs
    # `read-files` beside it (project_config refuses a policy that lists it alone). In no default policy: a messaging sender gets it only from a profile or channel entry accepted with
    # --widen; never on the MCP mode. The whole file leaves the drive for the messaging app's servers.
    "send-files": {"operations": ("file-read",), "kind": "send"},
    # CB-3: the whole text of ONE e-mail of the mail snapshots, shown in the chat (runtime/ops_mail_read.py; the maintainer's decision of 2026-10-27, OPEN-CB-5). A group of its own: `ask-mail` is not widened or
    # re-worded and grants nothing of it. In no default policy: a messaging sender gets it only from a profile or channel entry accepted with `accept-config --widen`, and project_config refuses a messaging
    # policy that lists it without `ask-mail` beside it (the reader of the person's own mailbox). Never on the MCP mode (the row does not list it). Valid on the page and the terminal inside their ceiling.
    "read-mail-body": {"operations": ("mail-read",), "kind": None},
    # FA-1: a question about what ONE file of the person's Drive or OneDrive says, answered by a model that reads the file in an isolated run (runtime/ops_file_ask.py). The file's text goes to a
    # model, which `read-files` promises never to happen, so this is a group of its own (the maintainer's decision of 2026-10-26, "Sim, pelo leitor isolado"): in no default policy, widened only with
    # `accept-config --widen`, never on the MCP mode (the row does not list it), valid on the page and the terminal inside their ceiling. A policy that lists it, for any channel, needs `read-files` beside it
    # (project_config: the search lists names), and the operation asks for both again. `read-files` is neither widened nor re-worded.
    "ask-files": {"operations": ("file-ask",), "kind": None},
    # R2-F1: a question of general information answered by a web search (runtime/ops_research.py). In no default policy: a messaging sender gets it only from a profile or channel entry accepted with
    # --widen; never on the page or the MCP mode (the row does not list them). It reads and answers; it writes nothing, opens no card and sends nothing but the question, to a search service and a model.
    "research": {"operations": ("research",), "kind": None},
    # S41-10: the outage path of the interpreter (contracts/runtime.md L63). When the daily route cannot serve a line, a second route of ANOTHER company may (the gate's fallback section). A new
    # company receiving a person's lines is a new data flow, so it is a policy with the restrictive default: a capability added to `say` that never grants it (KIND_ONLY, as `interpret` is), in no
    # default policy and widened only with `accept-config --widen`, which prints the retention of the fallback routes. It needs `interpret` beside it (project_config), and does nothing until the
    # newest dated entry of runtime/interpreter_enable.json names a fallback route.
    "interpret-fallback": {"operations": ("say",), "kind": "interpret-fallback"},
    "media": {"operations": ("media-in", "media-list", "video-new", "video-run", "captions-read", "captions-edit", "video-download", "video-still", "video-catalogue", "video-checklist", "video-storyboard", "video-storyboard-file", "video-look-stills", "video-look-still-file", "media-remove", "video-watch", "video-media-find", "video-media-fetch-picks", "video-media-set", "video-media-sheet-file", "video-media-approve", "video-credits", "video-render-scan", "video-media-websearch", "video-media-approve-asset", "video-media-scan-explain", "video-direct", "audio-list", "audio-remove", "video-audio-approve", "video-draft-approve", "audio-find", "audio-fetch", "audio-keep", "audio-role", "audio-starter", "audio-listen-file"), "kind": None},   # V1b2-2: a new video from the page; in no GRANTS list, in no default (the page keeps its ceiling)
    # V1d-1: a video from a messaging app (decision 14). In no default policy and in no GRANTS list: accept-config --widen turns it on.
    "media-phone": {"operations": ("video-phone-in", "video-phone-start", "video-phone-reply", "video-phone-run", "video-phone-fetch"), "kind": None},
}
# The policy of a channel that has no entry in the project's configuration. A channel absent from this table keeps its
# whole ceiling; the terminal is never narrowed. The messaging channel is closed: what changes the work other than a
# line to the planning agent and an answer is turned on explicitly.
DEFAULT_POLICY = {"messaging": ("read", "talk", "answer", "routine-brakes")}
CONVERSATION_DEFAULT = "on"      # the project's runtime.json key "conversation" when it is absent (package 1b, runtime/conversation.py)
NEVER_NARROWED = ("terminal",)
POLICY_CHANNELS = ("page", "mcp", "messaging")     # the channels a project's configuration narrows; `chat` (local access, equal to the terminal) and `terminal` never are
MUST_READ = ("page", "mcp")                        # a policy for these lists `read`
PAGE_ONLY_GROUPS = ("approve-effects",)            # valid on the page alone (an effect is approved nowhere else, by EFFECT_CHANNELS)
MESSAGING_ONLY_GROUPS = ("read-limited", "ask-mail", "interpret", "send-files", "confirm-reads-off", "interpret-fallback")          # valid on a messaging app alone (the page and the MCP mode list `read`; the page and the terminal name a mail source with @<id> as they always did)
# An operation that two groups grant together (MAIL-SUMMARY): {operation: (the channels it holds on, the second group)}. On those channels `policy_allows` also asks for the second group, so that
# `mail-ask` (listed under `ask`) needs `ask-mail` beside it on a messaging app: the text of one e-mail goes to the model only for a sender who may ask about mail. Every path that asks whether an
# operation is permitted (`refusal`, `guard`, the interpreter's `_allowed`) goes through `policy_allows`, so they agree. Nothing new is granted: both groups exist and say what they say.
PAIRED = {"mail-ask": (("messaging",), "ask-mail")}
KIND_ONLY = ("ask-mail", "interpret", "send-files", "confirm-reads-off", "interpret-fallback")                           # groups that add a capability to an operation another group grants: they never grant the operation when no kind is asked (policy_allows)
# A group that holds all of another's operations: whoever has it has that one too, so the list of what a file adds never lists the second when it lists
# the first (a test ties each pair to GROUPS).
IMPLIED = {"read": ("read-limited",),
           "approve-effects": ("approve-effect-create", "approve-effect-write", "approve-effect-send", "approve-effect-send-own", "approve-effect-publish", "approve-effect-calendar", "approve-effect-files", "approve-effect-mailbox", "approve-effect-tasks", "approve-effect-deliver", "approve-effect-topics")}
SENDERS_KEY = "senders"                            # POL-2: in the LOADED policy mapping (never in runtime.json), {"<platform>:<sender id>": [groups]} of each listed sender whose entry names a profile
EFFECT_CHANNELS = ("terminal", "page")             # the channels an effect may be approved from (decision D8, extended)
LAN_REFUSED_EFFECTS = ("deliver",)                 # VD18 kept by decision 14: an approval of these effect words that arrives on the LAN socket of --lan is refused (runtime/service.py)
LAN_REFUSED = "this approval is not taken from the page opened over the local network: approve it on this computer's page or in the terminal"
LAN_REFUSED_OPS = ("media-in", "video-download", "video-still", "video-look-stills", "video-look-still-file", "video-watch", "video-media-find", "video-media-fetch-picks", "video-media-set", "video-media-approve", "video-credits", "video-render-scan", "video-media-websearch", "video-media-approve-asset", "video-media-scan-explain", "video-direct", "audio-import", "audio-remove", "video-audio-approve", "video-draft-approve", "audio-find", "audio-fetch", "audio-keep", "audio-role", "audio-starter", "audio-listen-file")    # VQ-P5-4a: the role of a sound and the starter set are never taken over the local network; VQ-P10b (L68): a look still is a frame of the recording; VD18 (limit L68): recorded media and a rendered video cross the loopback socket only (runtime/service.py); V9b-3a (L75): a search that sends words off the computer, a fetch and the approval of the media set are never taken over the local network (the sheet's own PNGs may cross); V9b-3b (L78, L80): the web search and the approval of one file found on the web are the same
LAN_REFUSED_MEDIA = "a recording or a video is not sent over the local network: open this computer's own page (http://127.0.0.1) to upload or download it"
INSTRUCTIONS_CHANNELS = ("terminal", "page")       # the channels that write the person's standing instructions BY DEFAULT (limit L40; a later package of channel policies makes it a grant): the rows instructions-set and instructions-add list exactly these (a literal each, as the table is read by ast.literal_eval; a test compares), and no policy widens a row's channels
PROFILE_CHANNELS = ("terminal", "page")            # the channels that write an agent's profile BY DEFAULT (limit L40, AC1; as INSTRUCTIONS_CHANNELS: the rows profile-set, profile-accept and profile-reject list exactly these, a literal each, and a test compares)
NETWORKED_PLAN_CHANNELS = ("terminal", "page")     # BY DEFAULT: the channels a plan that holds a step of a networked kind (a project script, P9) may be approved from (limit L36); one named literal, which a later policy makes a grant
ROUTINE_LOCAL_CHANNELS = ("terminal", "page")      # the channels a routine whose flow holds a networked script, or that a standing effect policy covers, is made and changed from (limit L33, S10)
BRAKES = ("cancel", "stop-task", "set-mode", "routine-pause", "routine-cancel")                    # never withheld from the page: cancel, and a move of a mode DOWN (the direction is checked by ops_config.set_mode)

# Grants (POL-1). A channel restriction is a policy: the default is today's rule, and the person may widen it in the project's
# configuration. "Grant" means one thing here: a group of GRANTS below, which goes BEYOND the ceiling of a channel (an effect on a
# messaging app, a networked plan, and the operations the MCP mode's rows do not list), and which a channel reaches only when the
# project's OWN entry for it lists it (never through DEFAULT_POLICY, never through "no entry keeps the ceiling"). accept-config shows
# what each grant gives away and takes the hash of that list (--widen) before it accepts a file that adds one. The other groups
# (approve-plans, release, reject-cancel, retry, brakes, routine-edit, ...) are inside a channel's ceiling: a project turns them on
# by listing them, and that is a widening too (POL-2): accept-config takes the same hash for ANY group a channel or a listed sender
# has in the file and did not effectively have in the one accepted before (messaging: the default; the page and the MCP mode: their
# ceiling), a text line for each in GROUP_TEXT (policy_widening). An effect is approved by the exact hash on every
# channel; a grant changes where, never whether. The MCP mode (a model client) is granted no effect, no networked plan and no consent.
#
# Profiles (POL-2). A policy is a named set of groups, a profile (runtime.json `policies`); a channel's entry may name one, and on a messaging
# app each listed sender may have their own, which REPLACES the channel's groups for that sender (SENDERS_KEY in the loaded policy mapping;
# effective_groups(channel, cfg, sender)). Nothing but accept-config in the terminal changes a profile, and nothing a sender sends names one.
ACCOUNT_APPROVAL_WORDS = ("calendar", "mailbox", "files", "tasks", "send-own")   # the approval words of a write to the person's own accounts: a card of one that cannot be read as a card is not shown to a reader of no mail
EFFECT_APPROVAL_WORDS = ("create", "write", "send", "send-own", "publish", "calendar", "files", "mailbox", "tasks", "deliver", "topics")   # the words of an effect that an approval path opens (a test ties each to its module and its group `approve-effect-<word>`)
GRANTS = {
    "messaging": ("approve-effect-create", "approve-effect-write", "approve-effect-send", "approve-effect-send-own", "approve-effect-publish", "approve-networked-plans",
                  "add-sources-direct", "approve-effect-calendar", "approve-effect-files", "approve-effect-mailbox", "approve-effect-tasks", "approve-effect-deliver", "approve-effect-topics"),
    "mcp": ("approve-plans", "approve-acceptances", "reject-cancel", "retry"),
}
GRANT_TEXT = {
    "messaging:approve-effect-create": "a messaging app may approve a pull request, with its hash; today its card shows the files and their hashes and not the code, so no pull request is approved from a card yet and this grant approves nothing until a card shows the change",
    "messaging:approve-effect-write": "a messaging app may approve the write of a page of your documents platform (never a table: its card is a preview), from a card that carries the whole text, with its hash",
    "messaging:approve-effect-send": "a messaging app may approve an e-mail sent from your outbox (never one with an attachment), from a card that carries the whole text, with its hash",
    "messaging:approve-effect-send-own": "a messaging app may approve an e-mail sent from one of your own accounts (never one with an attachment), from a card that carries the whole text, with its hash; the grant of the outbox's e-mail does not cover it",
    "messaging:approve-effect-publish": "a messaging app may approve a post to a social platform, from a card that carries the whole text, with its hash; a post with an image only in a chat that first received the image as a file, which passes through the messaging provider's servers; for a platform published by hand, the post's hand-over (its caption, first comment and image, which pass through the messaging provider's servers) and the post's address sent back, which marks its slot manual",
    "messaging:approve-effect-calendar": "a messaging app may approve an event on your own calendars (create, change or remove), from a card that carries the whole event, with its hash",
    "messaging:approve-effect-files": "a messaging app may approve a new file or a new revision in your own Drive or OneDrive, from a card that carries the whole text, with its hash; a file you sent from the phone is saved on a card that names it, its size and its hash, and only the sender who sent it approves it",
    "messaging:approve-effect-mailbox": "a messaging app may approve a change to your own mailbox (a draft, archive, a move to a folder, read state, the trash), from a card that lists every message or shows the draft whole, with its hash; the card shows the subjects, senders, addresses and text only to a sender who may read your mail (ask-mail), so for any other sender it approves nothing",
    "messaging:approve-effect-tasks": "a messaging app may approve a task added to, or completed in, your own task list (Google Tasks or Microsoft To Do), from a card that carries the whole task, with its hash; the card of a completion shows the task's title only to a sender who holds `tasks-read`",
    "messaging:approve-effect-deliver": "a messaging app may approve the delivery of a rendered video, only from a card that came to that chat with the whole preview of that exact render, with its hash; the recording and the preview pass through the messaging provider's servers, and what the provider keeps is outside this platform; until this channel can send a preview, this grant approves nothing",
    "messaging:approve-effect-topics": "a messaging app may approve a week's topics of your content calendar (the slots become topic-approved, the calendar's header and the state file's row and decision are written), from a card that carries every topic, with its hash; nothing is published",
    "messaging:approve-networked-plans": "a messaging app may approve a plan that holds a script which reaches the network, with the plan's hash",
    "messaging:add-sources-direct": "a file a listed sender sends becomes a new source of the project without a confirmation (a file for a source that already exists still waits for a card)",
    "mcp:approve-plans": "a connected AI client may approve a plan, with its hash: a model then authorises runs on its own request chain",
    "mcp:approve-acceptances": "a connected AI client may accept what a request delivered or proposed: a model then authorises more work",
    "mcp:reject-cancel": "a connected AI client may reject a decision and cancel a request",
    "mcp:retry": "a connected AI client may make a failed or blocked task ready again",
}
GROUP_TEXT = {
    "read": "reads everything the channel shows: the state of the work, what waits, the spend, the agents' caps and the connections",
    "read-limited": "reads what the work is and what waits for the person, never the spend (costs, agents, a run's cost in task and progress), the connections or the config operation",
    "talk": "writes a line to the planning agent (a new request, or the answer to its question)",
    "answer": "answers a question a task asked, and says that a post was published by hand",
    "release": "releases a delivery (it stays a draft)",
    "request": "makes a request and has it routed",
    "approve-plans": "approves a plan, with its hash: the tasks start to run",
    "approve-acceptances": "accepts what a request delivered or proposed: more work follows",
    "approve-effects": "approves any effect with its hash (the page alone)",
    "approve-effect-create": "approves a pull request, with its hash",
    "approve-effect-write": "approves the write of a page of the documents platform, with its hash",
    "approve-effect-send": "approves an e-mail sent from the project's outbox, with its hash",
    "approve-effect-send-own": "approves an e-mail sent from one of the person's own accounts, with its hash",
    "approve-effect-publish": "approves a post to a social platform, with its hash",
    "approve-effect-calendar": "approves an event on the person's own calendars (create, change or remove), with its hash",
    "approve-effect-files": "approves a new file or a new revision in your own Drive or OneDrive, with its hash",
    "approve-effect-mailbox": "approves a change to the person's own mailbox (a draft, archive, a move to a folder, read state, the trash), with its hash",
    "approve-effect-tasks": "approves a task added to, or completed in, the person's own task list, with its hash",
    "approve-effect-deliver": "approves the delivery of a rendered video (marks that exact file downloadable), with its hash",
    "approve-effect-topics": "approves a week's topics of the content calendar (the slots become topic-approved, and the approval is recorded in the state file), with its hash",
    "approve-networked-plans": "approves a plan that holds a script which reaches the network, with the plan's hash",
    "ask": "asks a question answered by a model from the full text of the project's sources; the answer and its quotes are sent to this channel (on a messaging app they pass the platform's servers)",
    "ask-mail": "asks about the mail and calendar sources from a messaging app and has them read for questions that name no source: their text goes to a model and the answer passes the platform (adds to `ask`, never grants it)",
    "go-ahead": "goes ahead on a task that waits for another request",
    "reject-cancel": "rejects a decision and cancels a request",
    "brakes": "cancels a request and stops a running task",
    "retry": "makes a failed or blocked task ready again",
    "set-mode": "moves an agent's autonomy mode up or down",
    "consent": "gives the consent an autonomous agent needs (the page alone)",
    "dispatch": "starts the dispatcher's round",
    "documents": "syncs the documents platform and hands a file over to a task",
    "flow-write": "saves a flow of the project and hands a file over for a plan",
    "routine-brakes": "pauses and cancels a routine",
    "routine-edit": "makes and changes a routine (it stays a draft until it is approved)",
    "routine-approve": "approves a routine by its hash and resumes it",
    "instructions-write": "writes the person's standing instructions",
    "profile-edit": "writes an agent's profile, proposes a change to it, and accepts or drops a proposed change (only the terminal and the page write)",
    "verdict": "records a verdict on a skill's use",
    "sources": "adds, imports, refreshes and describes the project's sources",
    "add-sources": "takes the files a listed sender sends through a messaging app (held, then added or discarded on a card or on the page), and lists and decides the held files",
    "add-sources-direct": "a file a listed sender sends becomes a new source of the project without a confirmation; a file for an existing source still waits for a card (it holds the hold alone, and adds nothing else)",
    "calendar-write": "prepares changes to your own calendars (create, change, remove an event); each one waits for approval of its card",
    "mail-send": "prepares e-mails from your own accounts (a new e-mail, a reply to a message of a mail snapshot); each one waits for approval of its card",
    "reminders": "makes, lists and forgets reminders: one-shot lines of the sender's own words that the bridge sends back to their own chat at the time they chose",
    "files-write": "prepares new files and new revisions in your own Drive and OneDrive, and the saving of a file you sent; each one waits for approval of its card",
    "files-trash": "moves a file you name to the trash of your Google Drive or OneDrive, after you approve its card; recoverable while it is in the trash (adds to read-files)",
    "tasks-read": "lists the open tasks of your own to-do lists (Google Tasks, Microsoft To Do) in the chat, found in the lists the project names; a messaging app's servers see the titles as they see any message, and no model reads them",
    "tasks-write": "prepares adding a task to your own to-do list and marking one as completed; each one waits for approval of its card, and nothing is removed",
    "mail-organize": "prepares changes to your mailbox (a draft, archive, a move to a folder, read state, the trash); each one waits for approval of its card, and nothing is sent or deleted for good",
    "interpret": "sends the plain lines no list takes to the interpreter's model service, in any language, with the title, place, start and end of an open event card; retention: the route's terms (never grants talk)",
    "read-files": "shows the text of the files in your configured Drive and OneDrive folders in the chat, found by their names; a messaging app's servers see it as they see any message, and no model reads it",
    "confirm-reads-off": "turns off the question \u201cShall I go ahead?\u201d before a read asked in words on a messaging app: the read runs at once (a web search, an answer from the sources and an act such as cancel or reject still ask)",
    "send-files": "sends the found file itself to the chat, not only its text: the whole file leaves your drive for the messaging app's servers; one whose text looks like a password or a key is not sent (adds to read-files)",
    "read-mail-body": "shows in the chat the text of a message of your mail snapshots that you ask for (the sender's own words, up to 1,500 characters): the messaging app's servers see it; no model reads it (adds to ask-mail)",
    "ask-files": "answers a question about one file of your configured Drive or OneDrive folders: its text goes to a model service in an isolated run that cannot act; only the answer and its quotes come back here (adds to read-files)",
    "research": "answers general questions (weather, prices, news, facts) from a web search: the question is sent to a web search service and to the model that runs the research, and the answer comes back to this chat",
    "interpret-fallback": "when the interpreter's usual model service cannot read a plain line, sends that line to a second model service of another company (adds to interpret, never grants it)",
    "media": "adds, lists and removes recordings, starts and runs new videos, edits their captions and animations, shows a video before its delivery and saves it; a recording, its still and the video never cross the local network",
    "media-phone": "takes a recording a listed sender sends here (within its file limit) or links on Google Drive, starts its video for a post they choose, sends the captions and reads corrections; all pass through the app's servers",
}
NEVER_GRANTED = ("chat", "terminal")   # channels with no entry in GRANTS; and no group of an effect, a networked plan, consent, set-mode or routine-approve is ever in GRANTS["mcp"] (a test reads this)


def by_name(name: str) -> dict:
    """The row of an operation. KeyError when there is none."""
    for row in OPERATIONS:
        if row["name"] == name:
            return row
    raise KeyError(name)


def sender_key(platform: str, sender: str) -> str:
    """The key of a listed sender in the policy mapping and in the widening list: `<platform>:<sender id>`. A platform has no colon (project_config
    refuses it), so the first colon always ends the platform."""
    return f"{platform}:{sender}"


def actor_text(actor) -> str | None:
    """An actor, as the store keeps it (`terminal`, `page`, `mcp`, `chat`, or `messaging:<platform>:<profile>:<sender id>`), as a person or a versioned
    file may read it: `<profile> on <platform>` for a messaging sender, WITHOUT the sender id; the channel's name otherwise; None for none."""
    if not isinstance(actor, str) or not actor:
        return None
    if not actor.startswith("messaging:"):
        return actor
    parts = actor.split(":", 3)
    return f"{parts[2]} on {parts[1]}" if len(parts) == 4 else "messaging"


def _explicit(channel: str, cfg, sender=None):
    """The project's own entry for a channel (the groups it lists), or None when it has none; for a messaging sender (`sender`: sender_key) whose entry
    names a profile, the profile's groups instead. A grant counts only from here."""
    if sender is not None and channel == "messaging":
        mine = ((cfg or {}).get(SENDERS_KEY) or {}).get(sender)
        if mine is not None:
            return tuple(mine)
    given = (cfg or {}).get(channel)
    return tuple(given) if given is not None else None


def effective_groups(channel: str, cfg, sender=None) -> tuple | None:
    """The one seam every check of the policy reads: the groups that apply to a channel, or to one sender of the messaging channel: the sender's
    profile (its entry in `messaging.senders` names one), else the channel's entry (a list of groups, or the profile the channel names), else the
    default of the channel (DEFAULT_POLICY), else None (the whole ceiling). A sender's profile REPLACES the channel's groups for that sender: it may be
    narrower. Pure. `cfg` is the project's loaded `channels` mapping (project_config); `sender` is `sender_key(platform, id)` and is read for the
    messaging channel only. A grant counts only when it comes from an explicit entry or an explicit profile (`_explicit`), never from the default."""
    given = _explicit(channel, cfg, sender)
    return given if given is not None else DEFAULT_POLICY.get(channel)


def policy_groups(channel: str, policy) -> tuple:
    """The groups that apply to a channel: the project's entry, else the default of the channel, else None (the whole
    ceiling). The name the callers and the tests know; the rule is effective_groups."""
    return effective_groups(channel, policy)


def is_read(op_name: str) -> bool:
    """Whether an operation is in the group `read`: a read, which the page and the MCP mode always keep (their policy
    must list `read`), so a shell asks nothing of the configuration for it."""
    return op_name in GROUPS["read"]["operations"]


def is_effect_kind(kind) -> bool:
    """Whether a kind of `approve` is of the effect family: `effect` (the umbrella, no word) or `effect:<word>`."""
    return kind == "effect" or (isinstance(kind, str) and kind.startswith("effect:"))


def _covers(group_kind, kind) -> bool:
    """Whether a group of this kind covers a decision of that kind: a group with no kind covers every kind, `kind` None asks whether
    any does, equal kinds match, and the umbrella `effect` covers every `effect:<word>`."""
    return group_kind is None or kind is None or group_kind == kind or (group_kind == "effect" and is_effect_kind(kind) and kind != "effect")


def granted(op_name: str, channel: str, cfg, kind=None, sender=None) -> bool:
    """Whether the project's own entry for the channel lists a group of GRANTS[channel] that covers the operation (for this kind).
    The umbrella `approve-effects` is not a grant, and no default holds one."""
    given = _explicit(channel, cfg, sender)
    if not given:
        return False
    for name in given:
        group = GROUPS.get(name)
        if name in GRANTS.get(channel, ()) and group and op_name in group["operations"] and _covers(group["kind"], kind):
            return True
    return False


def grants(cfg) -> list:
    """[(channel, group)] of the grants the project's own entries list, in the order of GRANTS (pure)."""
    return [(channel, name) for channel, names in GRANTS.items() for name in names if name in (_explicit(channel, cfg) or ())]


def sender_grants(cfg) -> list:
    """[(sender key, group)] of the grants that the profiles of the listed senders hold, in the order of GRANTS["messaging"] (pure)."""
    listed = (cfg or {}).get(SENDERS_KEY) or {}
    return [(key, name) for key in sorted(listed) for name in GRANTS["messaging"] if name in listed[key]]


def group_refusal(channel: str, group: str) -> str | None:
    """The sentence that refuses one group for one channel, or None when the channel takes it (pure; project_config uses it for a channel's entry and
    for a profile at the place it is assigned). A group is valid when one of its operations is in the channel's ceiling (a policy narrows), or when it
    is a grant of that channel (GRANTS: the one way a policy widens). The effect groups and the networked-plan group are never valid on the MCP mode, the
    umbrella `approve-effects` is the page's alone, and `read-limited` is a messaging app's alone."""
    spec = GROUPS[group]
    effect_family = is_effect_kind(spec["kind"]) or spec["kind"] == "plan:networked"
    if group in PAGE_ONLY_GROUPS and channel != "page":
        return (f"the group {group!r} is valid on the page only (an effect is approved in the terminal or on the page, with its hash; "
                f"a messaging app takes one word at a time: {', '.join(g for g in GRANTS['messaging'] if g.startswith('approve-effect-'))})")
    if group in MESSAGING_ONLY_GROUPS and channel != "messaging":
        return (f"the group {group!r} is valid on a messaging app only (the {channel} reads everything it shows: list the group 'read')")
    if channel == "mcp" and effect_family:
        return (f"the group {group!r} is not valid on the MCP mode (an effect and a networked plan are approved by a person; "
                "the MCP mode is a model client)")
    if group == "approve-networked-plans" and channel != "messaging":
        return (f"the group {group!r} is valid on a messaging app only (a plan that reaches the network is approved in the terminal "
                "or on the page by default, and nowhere else unless the project grants a messaging app)")
    if group in GRANTS.get(channel, ()):
        return None
    names = spec["operations"]
    if not any(channel in by_name(name)["channels"] for name in names):
        return (f"the group {group!r} covers {', '.join(names)}, which the table of operations does not give the channel {channel}; "
                "a policy narrows the ceiling and never widens it, except by a grant"
                + (f" (the grants of {channel}: {', '.join(GRANTS[channel])})" if channel in GRANTS else " (this channel has none)"))
    return None


def ceiling_groups(channel: str) -> tuple:
    """The groups a channel with NO entry of its own holds: every group the channel takes (group_refusal) that is not a grant of the channel (a
    grant is held only by listing it), in the order of GROUPS. What `accept-config` compares a file with when a channel's entry is removed."""
    return tuple(name for name in GROUPS if group_refusal(channel, name) is None and name not in GRANTS.get(channel, ()))


def default_groups(channel: str) -> tuple:
    """What a channel holds when the project lists nothing for it: the default of the channel (DEFAULT_POLICY), else its whole ceiling."""
    return tuple(DEFAULT_POLICY[channel]) if channel in DEFAULT_POLICY else ceiling_groups(channel)


def grant_only_rows(channel: str) -> tuple:
    """The names of the operations whose row does not list the channel and that a grant of the channel reaches (the MCP mode: approve,
    reject, cancel and retry, off unless the project grants them)."""
    names = {op for name in GRANTS.get(channel, ()) for op in GROUPS[name]["operations"] if channel not in by_name(op)["channels"]}
    return tuple(row["name"] for row in OPERATIONS if row["name"] in names)


def policy_allows(op_name: str, channel: str, policy, kind: str | None = None, sender=None) -> bool:
    """Whether the channel's ceiling lists the operation and the project's groups cover it (pure), without the brakes.
    The terminal is never narrowed; a channel with no groups keeps its ceiling. For a group with a kind, the decision's
    kind must equal it (`kind` None asks whether any group covers the operation). Four cases, in this order:
    (1) the kind is `plan:networked` (a plan with a networked step): the channels of NETWORKED_PLAN_CHANNELS ask as for a plan, any
    other needs the grant; (2) an effect (`effect` or `effect:<word>`) on a channel outside EFFECT_CHANNELS: only a grant of the
    channel for that word (`effect` with no word is false, and so is the umbrella); (3) a row that does not list the channel: only a
    grant that covers the operation; (4) the rest: the ceiling and the effective groups, as before."""
    try:
        row = by_name(op_name)
    except KeyError:
        return False
    if channel in NEVER_NARROWED:
        return channel in row["channels"]
    if op_name == "approve" and kind == "plan:networked":
        if channel not in NETWORKED_PLAN_CHANNELS:
            return channel in row["channels"] and granted(op_name, channel, policy, kind, sender)
        kind = "plan"
    if op_name == "approve" and is_effect_kind(kind) and channel not in EFFECT_CHANNELS:
        return channel in row["channels"] and kind != "effect" and granted(op_name, channel, policy, kind, sender)
    if channel not in row["channels"]:
        return granted(op_name, channel, policy, kind, sender)
    groups = effective_groups(channel, policy, sender)
    if groups is None:
        return True
    if op_name in PAIRED and channel in PAIRED[op_name][0] and PAIRED[op_name][1] not in groups:
        return False
    for name in groups:
        group = GROUPS.get(name)
        if name in KIND_ONLY and kind is None:
            continue
        if group and op_name in group["operations"] and _covers(group["kind"], kind):
            return True
    return False


def holds(group: str, channel: str, policy, sender=None) -> bool:
    """Whether the project's own entry for the channel (or the sender's profile) LISTS the group, and the channel takes it (pure). A channel with no entry,
    which keeps its whole ceiling, holds nothing here: a capability such as `ask-mail` is held only by being listed, so the page and the terminal never do."""
    given = _explicit(channel, policy, sender)
    if given is None:
        given = DEFAULT_POLICY.get(channel)
    return group in GROUPS and group in (given or ()) and group_refusal(channel, group) is None


def permitted(op_name: str, channel: str, policy, kind: str | None = None, sender=None) -> bool:
    """Whether a channel may call an operation under a project's policy (pure): `policy_allows`, and, on the page, the
    BRAKES whatever the policy says (cancel, and set-mode, whose direction ops_config.set_mode checks: a move down is
    never withheld, a move up needs the group). Never the only guard of an effect: an effect is approved with its hash,
    in EFFECT_CHANNELS or where the project grants the word, from a card that carried the whole text, and a line typed
    into any channel never approves one (ops.approve, ops_say, messaging_bridge)."""
    if channel == "page" and op_name in BRAKES and policy_allows(op_name, channel, None):
        return True
    return policy_allows(op_name, channel, policy, kind, sender)


def not_enabled(name: str, channel: str) -> str:
    """The sentence of an operation the channel's ceiling lists and the project's policy does not turn on. For an operation whose row does not list the channel
    and that no grant of the channel reaches, no configuration can turn it on, and the sentence says where it is done."""
    try:
        row = by_name(name)
    except KeyError:
        row = None
    if row is not None and channel not in row["channels"] and not any(name in GROUPS[g]["operations"] for g in GRANTS.get(channel, ())):
        places = [words for place, words in (("terminal", "in the terminal"), ("page", "on the page")) if place in row["channels"]]
        return f"/{name} is done " + " or ".join(places) if places else f"/{name} is not done on this channel"
    return f"/{name} is not enabled for this channel; the project's configuration (channels.{channel}) turns it on"


def preview_held(policy, sender) -> bool:
    """Whether a messaging sender holds the grant under which a preview of a delivery, and a draft of a new video, goes to a phone (`messaging-preview`): the sender's profile covers the approval
    of a delivery. The one rule of runtime/ops_media_consent.py `require` and of the step seams' `draft_seen_by`, here so that neither imports the other."""
    return bool(isinstance(sender, str) and sender) and refusal("approve", "messaging", policy, "effect:deliver", sender=sender) is None


def refusal(op_name: str, channel: str, policy, kind: str | None = None, go_ahead: bool = False, sender=None):
    """The sentence that refuses a call, or None when the channel's policy lets it through (pure; the one helper the
    page, the MCP mode, a typed line, the approve rule and the queue's drain call). `kind` is the decision's kind for
    approve; `go_ahead` is true when approve carries task keys, which needs the group `go-ahead` too (on a channel with
    a policy). The caller raises OpsError(sentence, 1). A channel with no policy entry keeps its ceiling, so this
    refuses only what the ceiling or the project's groups refuse; the terminal and the conversation are never refused."""
    if not permitted(op_name, channel, policy, kind, sender):
        return not_enabled(op_name, channel)
    if go_ahead and channel in POLICY_CHANNELS and not permitted("go-ahead", channel, policy, None, sender):
        return not_enabled("go-ahead", channel)
    return None


def permissions(channel: str, policy) -> list:
    """What the channel may do under the policy, as the names the page reads (a list in the table's order): the plain
    name of every operation the channel's row lists and `permitted` allows, except `approve` and `set-mode`, which are
    pairs: approve:plan, approve:acceptance, approve:effect:<word> for each word the policy covers (and approve:effect when
    any is), approve:go-ahead (a plan's task keys: the kind plan and the group go-ahead) and set-mode:down, set-mode:up.
    On the page cancel and set-mode:down are always there (the brakes)."""
    out = []
    for row in OPERATIONS:
        name = row["name"]
        if channel not in row["channels"]:
            continue
        if name == "approve":
            kinds = [k for k in ("plan", "acceptance") if permitted("approve", channel, policy, k)]
            words = [w for w in EFFECT_APPROVAL_WORDS if permitted("approve", channel, policy, "effect:" + w)]
            out += ["approve:" + k for k in kinds] + (["approve:effect"] + ["approve:effect:" + w for w in words] if words else [])
            if "plan" in kinds and permitted("go-ahead", channel, policy):
                out.append("approve:go-ahead")
        elif name == "set-mode":
            if permitted(name, channel, policy):
                out.append("set-mode:down")
            if policy_allows(name, channel, policy):
                out.append("set-mode:up")
        elif permitted(name, channel, policy):
            out.append(name)
    return out


POSITIONAL = ("int", "str", "text")  # the kinds the conversation reads from a line


def terminal_verbs() -> tuple:
    """The verbs of the terminal shell, in the table's order."""
    return tuple(row["name"] for row in OPERATIONS if "terminal" in row["channels"])


def flag_of(arg: dict) -> str:
    """The terminal flag of an argument, without the leading dashes."""
    return arg.get("flag") or arg["name"].replace("_", "-")


def _label(arg: dict) -> str:
    return arg.get("label") or (flag_of(arg) if arg["kind"] == "int" else arg["name"])


def _usage(row: dict) -> str:
    parts = ["/" + row["name"]]
    for arg in row["args"]:
        if arg["kind"] in POSITIONAL:
            parts.append(f"<{_label(arg)}>" if arg.get("required") else f"[{_label(arg)}]")
    return " ".join(parts)


def chat_commands() -> tuple:
    """The conversation's commands, in the order of its help: {"name", "usage", "help"}. The rows that list the chat
    channel, between the conversation's own two (CHAT_OWN)."""
    own = [{"name": c["name"], "usage": "/" + c["name"] + (f" <{c['args']}>" if c["args"] else ""), "help": c["help"],
            "order": c["order"]} for c in CHAT_OWN]
    rows = [{"name": r["name"], "usage": _usage(r), "help": r["help"]} for r in OPERATIONS if "chat" in r["channels"]]
    first = [{k: v for k, v in c.items() if k != "order"} for c in own if c["order"] == "first"]
    last = [{k: v for k, v in c.items() if k != "order"} for c in own if c["order"] == "last"]
    return tuple(first + rows + last)


def chat_command_rows() -> list:
    """The conversation's commands as data, the rows `chat_help` prints, in its order: {"command": "/status", "arguments":
    "[since]" or "", "help"}. Built from `chat_commands`, the one source the help uses, so the two cannot differ."""
    return [{"command": c["usage"].split(" ", 1)[0], "arguments": c["usage"].partition(" ")[2], "help": c["help"]}
            for c in chat_commands()]


def chat_help() -> str:
    """The text the conversation shows for /help and for a line it does not understand."""
    lines = [HELP_HEAD]
    lines += [f"{c['usage']:<{HELP_WIDTH}}{c['help']}" for c in chat_commands()]
    return "\n".join(lines)


AFTER_WORD = re.compile(r"--after\s+(\d+)(?:\s+|$)")


def split_new(rest: str) -> tuple:
    """(after, text) of what follows `/new`: `--after <id>` before the text is the request this one runs after (an
    integer, digits only), else None; text is the rest."""
    found = AFTER_WORD.match(rest)
    if found is None:
        return None, rest.strip()
    return int(found.group(1)), rest[found.end():].strip()


def parse_chat(line: str):
    """One line of the conversation. None when it is not one of its commands with its arguments: the shell then shows
    the help and runs nothing. ("help", rest) and ("new", text) are the conversation's own; (name, kwargs) is an
    operation of the table that lists the chat channel, kwargs being the function's parameters. The arguments are
    read in the row's order, one word each; an integer is digits only; the last argument that is not an integer takes
    the rest of the line; after them, the name of a flag whose row has `word` (`/retry 12 go-on`) is that flag; anything left over, or a required argument missing, is None. The command word is read in any case
    and ends at any blank (runtime/typed_command.py); `@name` on it is not read here (#1435)."""
    typed = typed_command.split(line)
    if typed is None:
        return None
    name, rest = typed
    if name == "help":
        return ("help", rest)
    if name == "new":
        return ("new", rest) if split_new(rest)[1] else None
    try:
        row = by_name(name)
    except KeyError:
        return None
    if "chat" not in row["channels"]:
        return None
    args = [a for a in row["args"] if a["kind"] in POSITIONAL]
    kwargs = {}
    for n, arg in enumerate(args):
        if not rest:
            break
        if n == len(args) - 1 and arg["kind"] != "int":
            value, rest = rest, ""
        else:
            parts = rest.split(None, 1)
            value, rest = parts[0], (parts[1].strip() if len(parts) > 1 else "")
        if arg["kind"] == "int":
            if not (value.isascii() and value.isdigit()):
                return None
            value = int(value)
        kwargs[arg["name"]] = value
    word = next((a for a in row["args"] if a.get("word") and rest.lower().lstrip("-") == a["flag"]), None)
    if word is not None:
        kwargs[word["name"]], rest = True, ""
    if rest or any(a.get("required") and a["name"] not in kwargs for a in args):
        return None
    return (name, kwargs)


def started_with_uv() -> bool:
    """Whether this process was started through `uv run`: uv sets UV_RUN_RECURSION_DEPTH for what it starts (whatever
    environment it made: its cache, a project's .venv, a custom UV_CACHE_DIR); or, failing that, the interpreter lives
    in an environment uv built in its cache (a folder `builds-v<n>` or `environments-v<n>` under a folder named uv or
    under UV_CACHE_DIR). The environment variable WORKBENCH_STARTED_WITH_UV ("1" or "0") says it outright and wins."""
    marked = os.environ.get(UV_MARK)
    if marked in ("0", "1"):
        return marked == "1"
    if os.environ.get("UV_RUN_RECURSION_DEPTH"):
        return True
    prefix = os.path.realpath(sys.prefix)
    cache = os.environ.get("UV_CACHE_DIR")
    if cache and prefix.startswith(os.path.realpath(cache) + os.sep):
        return True
    parts = prefix.split(os.sep)
    return "uv" in parts and any(p.startswith(("builds-v", "environments-v")) for p in parts)


def _word(value) -> str:
    text = str(value)
    return text if re.fullmatch(r"<[^<>]*>", text) else shlex.quote(text)


def _runner(checkout, script: str, uv) -> str:
    """The start of a command: `python3 <checkout>/runtime/<script>` (the checkout's absolute path, quoted), or, with
    no checkout, the relative TERMINAL (the terminal's script only); and, for an absolute command run through uv (uv
    true, or uv None and this process started through uv), the prefix `uv run --with keyring==...`."""
    if checkout is None:
        return TERMINAL
    use_uv = started_with_uv() if uv is None else bool(uv)
    return (UV_PREFIX + " " if use_uv else "") + "python3 " + _word(os.path.join(checkout, "runtime", script))


def command_line(name: str, project: str, /, *, checkout=None, uv=None, **args) -> str:
    """The terminal's form of one operation: the one place that spells the terminal's syntax. An argument that is
    None or False is left out, and an empty list of an argument marked `keeps` is the flag with an empty value; a value written as <placeholder> is kept as it is. With checkout (the absolute path
    of the running checkout, which the operations layer and the service know), the command is absolute, so it runs
    from any folder, and it carries the uv prefix when this process was started through uv (or when uv is true:
    an operation that needs the secret store). Without checkout it is the relative form of a stored text."""
    row = by_name(name)
    known = {a["name"] for a in row["args"]}
    unknown = sorted(set(args) - known)
    if unknown:
        raise ValueError(f"{name} has no argument {', '.join(unknown)}")
    parts = [_runner(checkout, "cli.py", uv), name, "--project", _word(project)]
    for arg in row["args"]:
        value = args.get(arg["name"])
        if value is None or value is False:
            continue
        flag = "--" + flag_of(arg)
        if arg["kind"] == "flag":
            parts.append(flag)
        elif arg["kind"] == "pairs":
            for key, item in value.items():
                parts += [flag, _word(f"{key}={item}")]
        elif arg["kind"] == "list":
            if arg.get("keeps") and not value:
                value = [""]  # the empty value that clears: left out, the flag would keep the list
            for item in value:
                parts += [flag, _word(item)]
        else:
            parts += [flag, _word(value)]
    return " ".join(parts)


SEE_CHANGES = "See the changed lines: " + command_line("changes", "<project>", pending_id="<this pending decision's id>")      # a line of every card that holds changed files; a phone and a prompt drop it


def keyring_line(username: str) -> str:
    """The command that stores a credential in the secret store, the value typed at a hidden prompt:
    `uv run --with keyring==... keyring set openhora <username>`, the username shell-quoted (a value written as
    <placeholder> is kept as it is). It needs the library, so it always goes through uv. The one place that spells it."""
    return f"{UV_PREFIX} keyring set openhora {_word(username)}"


def service_line(checkout: str, projects, *, uv=None, port=None) -> str:
    """The command that starts the local service on these project folders: `python3 <checkout>/runtime/service.py
    --project <dir> ...`, with the uv prefix when uv is true (the service needs the secret store to dispatch) or,
    when uv is None, when this process was started through uv. The one place that spells it."""
    parts = [_runner(checkout, "service.py", uv)]
    for project in projects:
        parts += ["--project", _word(project)]
    if port is not None:
        parts += ["--port", str(int(port))]
    return " ".join(parts)


POWERSHELL_QUOTES = "'\u2018\u2019\u201a\u201b"  # PowerShell reads each of these as a single quote, inside a single-quoted string too


def _plain_path(path) -> bool:
    """True for an absolute path made of text a shell and a person can read, and that JSON can carry: no control, format,
    line or paragraph separator character (a newline would end the command, an escape sequence would rewrite the screen),
    and no surrogate, private-use or unassigned code point (a folder name that is not valid UTF-8, read with
    surrogateescape, holds a lone surrogate that cannot be written out as UTF-8)."""
    if not (isinstance(path, str) and path and os.path.isabs(path)):
        return False
    if any(unicodedata.category(c) in ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp") for c in path):
        return False
    try:
        path.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def token_commands(path):
    """The commands that read the service's token file, one per system, or None when the path cannot be written safely
    as a command (not text, not absolute, or holding a control, format, line or paragraph separator character). They
    are the service's text for the page: the page chooses one by the browser's system and joins nothing into it.
    macos: `pbcopy < <path>` (the token goes to the clipboard); linux: `cat <path>` (it is printed in the terminal);
    powershell: `Get-Content -LiteralPath '<path>' | Set-Clipboard`. The POSIX forms quote the path with shlex.quote;
    the PowerShell form is a single-quoted literal in which every single-quote character, typographic ones included,
    is doubled. The one place that spells them."""
    if not _plain_path(path):
        return None
    literal = "".join(c * 2 if c in POWERSHELL_QUOTES else c for c in path)
    return {"macos": "pbcopy < " + shlex.quote(path), "linux": "cat " + shlex.quote(path),
            "powershell": f"Get-Content -LiteralPath '{literal}' | Set-Clipboard"}


def chat_line(name: str, /, **args) -> str:
    """The conversation's form of one command, such as `/approve 12 <hash>`; what parse_chat reads back."""
    if name == "help":
        return "/help"
    if name == "new":
        return "/new " + (f"--after {args['after']} " if args.get("after") is not None else "") + args["text"]
    row = by_name(name)
    parts = ["/" + name]
    for arg in row["args"]:
        if arg["kind"] not in POSITIONAL:
            continue
        value = args.get(arg["name"])
        if value is None:
            if arg.get("required"):
                raise ValueError(f"{name} needs {arg['name']}")
            break
        parts.append(str(value))
    return " ".join(parts)


if __name__ == "__main__":
    print(__doc__.strip())
    sys.exit(0 if sys.argv[1:] in (["--help"], ["-h"]) else 2)
