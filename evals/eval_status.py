#!/usr/bin/env python3
"""The standing of every skill, computed from its evidence: the pessimistic score and the band (the reliability
model, docs/architecture/reliability-model-2026-10-02.md), the gate, the version rules and the measurement.

Usage:
  python3 evals/eval_status.py status [--skill <name>]
  python3 evals/eval_status.py status --skill-dir <folder of a skill from outside>
  python3 evals/eval_status.py interpreter [--json] [--go]
  python3 evals/eval_status.py hash --skill <name>
  python3 evals/eval_status.py evidence [--skill <name> | --file <path>]
  python3 evals/eval_status.py gate --skill <name> [--model <id>]
  python3 evals/eval_status.py inventory --write [--commit <ref>] | --check
  python3 evals/eval_status.py measurement --kind grader|execution|infrastructure --cause "<why>"
                               [--skills <name>,...|all] [--models <id>,...|all] [--date YYYY-MM-DD]
  python3 evals/eval_status.py measurement --kind gate --cause "<why>" --before <status.json> [--date YYYY-MM-DD]
  python3 evals/eval_status.py measurement --close --cause "<why>" [--date YYYY-MM-DD]
  python3 evals/eval_status.py bump --skill <name> [--class x|y|z] [--date YYYY-MM-DD]
  python3 evals/eval_status.py migrate-versions [--date YYYY-MM-DD]

The interpreter's standing (evals/interpreter_status.py; the reliability model, section 5 "Interpreter bands") is computed
from its own evidence kind, evals/interpreter/evidence/ix-<test id>.jsonl, and printed by `interpreter`: one band per model,
route and language, and with --go the go computation (exit 0 when go). `status` adds the same figures as its "interpreter"
section, and `evidence` validates the interpreter files with the others. It never moves a skill's band.

The records of the first round, skills/<name>/evals/result.json, were removed on 2026-10-15 (`git show
bc830832:skills/<name>/evals/result.json`). Nothing writes one, nothing reads one, and no evidence is converted
from them.

Content hash: sha256 over the files of the skill folder (sorted relative paths and their bytes), leaving out
all of evals/ (the cases, the evidence, the version file, the old record), everything under scripts/tests/,
caches (__pycache__, .pytest_cache, *.pyc, .DS_Store) and the marker file an installer writes into a copied
skill folder (.installed-by-openhora). A change to SKILL.md, a reference, an asset or a script changes it;
a case, an evidence file, a test and files outside the folder do not: none of them is read by a model that
uses the skill, and none is copied into an eval run. Each case has a hash of its own (`hash --skill <name>`
prints both): over the whole case object as it stands in the case file and the bytes of its fixture files,
with "workbench_files" as the list of paths, never as the content of those files.

Evidence. The eval runner writes one file per test event, skills/<name>/evals/evidence/lab-<test id>.jsonl
(the reliability model, section 1): a first line that describes the event and one line per run. Both have
closed keys: `evidence` below validates every file, and an unknown key or a value outside its form is an
error. A committed evidence file is written by tooling and never edited. The old records, result.json, were
removed on 2026-10-15 (see the top of this file), and nothing reads one that is added back. A lab file may instead hold the one
line of a dropped test ("record": "dropped", evals/evidence_lines.py): no figure reads it, and `status` says it on stderr,
one line per record (the repository's and the person's local files; with --skill-dir, the imported skill's).

  The event line: {"record": "test", "skill", "test", "kind": "full"|"partial"|"quick", "version", "content_sha256",
   "date", "models": {tier: model id} or [model id, ...], "adapters": {tier: adapter} or {model id: adapter},
   "adapter_sha256": {adapter: sha256 of its
   run-prompt.sh}, "grader", "runs", "timeout_seconds", "retries", "measurement_version",
   "measurement_sha256", "image_digest", "image_platform", "grading_template_sha256", "tools": {name:
   version}, "cases": {case id: case hash}, "baseline": {case id: "run"|"reused"|"none"}, "web_cases": [ids],
   "counts": {model id: {"with"|"without": {"retries", "refusals", "timeouts", "pauses", "early_ends",
   "resumes"[, "invoked"]}}}, "extra_pass_env": [names], "complete": bool[, "gate": {model id: {"passed",
   "with", "baseline", "threshold", "tolerance"[, "note"]}} (an old event: the single gate of its first
   model)][, "upstream": {model id: provider or host}][, "image_source": "published"|"local"]
   [, "upstream_tls": "extra-ca"]
   [, "local_model": {model id: {"weights_sha256", "file_type", "context", "accelerator", "server_image",
   "server_version", "server_args_sha256"}}]}
  A run line: {"record": "run", "skill", "version", "content_sha256", "model", "adapter", "kind", "test",
   "date", "measurement_version", "measurement_sha256", "case", "case_sha256", "variant": "with"|"without",
   "outcome": "graded"|"timeout", "score", "results": [0|1, ...][, "context_sha256"][, "platform"][, "cpu_platform"]
   [, "guard_failed": [positions]][, "cost_usd"][, "run_sha256"][, "usage": {"input", "output", "cache_read",
   "cache_write"}]}
  "cost_usd" is the cost the adapter reported for the run; it is absent when the adapter reported none.
  "usage" is the tokens the run used by kind, whole numbers: the key proxy's count, else the model usage of the run's
  raw output (eval_run.py run_usage); absent when no count could be read whole.
  "cpu_platform" is the CPU platform the run's container ran on (linux/arm64 or linux/amd64: evidence is made on
  either); "platform" names a social platform and never this. "upstream" names, for each model that ran through a
  key proxy, the provider its entry pins or the route's host (the configuration's pin, not one observed in the responses; the provider's quantization is not pinned); "image_source" says whether the image was pulled
  ("published": "image_digest" is the platform manifest's repo digest) or built here ("local": the image id).
  "upstream_tls" is present only when the key proxies verified the provider with an extra CA (an opt-in of the
  executor, for a host behind a TLS-intercepting egress): the one value "extra-ca", never the CA's hash. A community
  file never carries it.
  "local_model" names, for a local model (evals/local_models.py), what served it: the sha256 of its weights, their
  llama.cpp file type, the context the server ran with, the accelerator, the model server image's manifest digest and
  version line, and the hash of the server's arguments (the run id, the weights path and the user replaced by constants).
  "run_sha256" is a hash of what the run left and a re-grading would read (eval_run.py run_record_hash; the git index left out).

A run line with "platform" is a run of a case of that platform's case file, skills/<name>/evals/platforms/
<platform>.json (eval_run.py --platform; the plan's decision 14c): it belongs to a partial test and to a run
with the skill. Such lines never enter the gate or a score: `status` shows, per platform and model, their mean
and their number of runs ("platforms" in a skill's row), counting the lines whose case is still in that file
with the same hash, at or above the measurement floor, of the current major version.

An event line has one of two header shapes, and evals/evidence_lines.py, which defines the closed forms of both
kinds of line and reads them, says exactly which: the old {"strong": id[, "floor": id]} with "adapters" keyed by
tier, and a list of model ids with "adapters" keyed by model id. event_model_pairs(line) gives the (model id,
adapter) pairs of either.

A model id is written by the runner as the id of the gate file's "models" ({id: [aliases]}) that it or its alias
names, and as "unknown" for anything else, so that one model never falls into two rows and a private model name
never enters the repository. The validator checks an id against that list only in a file that is new against the base of the change
(strict_reading: every id in "models", the event's "runs" equal to the configured one); a file already committed
is read by what its own event line names, so a model removed from "models" later, or a later change of "runs",
invalidates nothing (backlog T24 (removed on 2026-10-15; `git show bc830832:docs/backlog.md`); the rule is in evals/evidence_lines.py).

The eval gate is configured in evals/eval-gate.json, committed: {"grader", "threshold", "tolerance",
"measurement_version", "measurement_floor", "models", "lab_models"}, once a measurement version is closed
"measurement_sha256", and the optional keys that control a test event (below). There is no fixed tier of models:
"models" is {model id: {"aliases", "adapter", "pass_env", "route", "provider_pin", "upstream_models",
"price_source", "run_token_budget"[, "web_pass_env"][, "task_ceiling_usd"]}} (an entry may be the list of the model's aliases alone, but
a lab model and the grader need the object form): the ids an evidence line may carry and, in the object form, the
adapter its runs go through, the variables its key is passed in ("web_pass_env", when it has one, in place of
"pass_env" on a run on the open network: a low-limit key) and what the key proxy of a run of that model is started
with (model_entry_problems()). "lab_models" is the ordered list of the ids a test event runs by default: its first
id is the lead model (lab_lead), the one an event is full by and the one whose figures are a skill's own row; every
pair of a skill and a model has its own band. "grader" names a listed model: it grades through its own entry's
adapter and key, whatever models an event runs. eval_run.py takes all of this as defaults. The gate file names
no "strong" or "floor" key. "measurement_version" is a number raised when a change alters what a run measures (the
`measurement` command below says how, by kind). The file sits outside skills/, so changing it changes no
content hash; the status reacts instead. Without the file there is no model list, no threshold of its own
(0.8 and a tolerance of 0 are taken) and no floor (1).

"measurement_floor" is the version below which lab evidence weighs nothing (the reliability model, section 8):
a whole number from 1 to the measurement version. "measurement_sha256" is the fingerprint of the files that
decide what a run measures, 64 hexadecimal characters. A gate file without it describes a measurement version
that is still open: files that decide what a run measures are still changing under that number, so nothing
measured meanwhile is written as evidence (evidence_refusal below; the runner asks it).

Control of a test event, all optional keys of the gate file (a key it lacks takes the default in brackets):
"runs" [3], the runs of every case; "timeout_seconds" [900], the limit of one model run; "retries" [2], how
often a run that timed out, was refused, failed in its adapter or ended early is made again inside the event;
"max_resumes" [3], how often `eval_run.py --resume` reruns one failed run before it is written as a timeout
with score 0; "total_jobs" [10], the model runs in progress at one time over every runner process of the
machine; "web_jobs" [{}], {model id: runs}, the same for runs on the open network, per model (a model it does not list
takes 2, WEB_JOBS_DEFAULT); "account_jobs" [{}], {adapter: runs}, the model calls in progress at one time on the account an
adapter reaches (the key of the pause on an exhausted account), over every runner process of the machine, gradings
included; an adapter it does not list has no limit but the total;
"web_cases", {skill: [case ids]}, the only cases that may set "allow_web" (with a gate file and no such key,
none may). "baseline_runs" is the number of runs
of a baseline in a full test (from 1 to "runs"; without it, "runs"), and "baseline_margin" the distance under
which the status asks a thin baseline to be run in full. An event made with another number of
runs, another timeout or another number of retries than these writes no evidence (eval_run.py --help). The
validator checks the "runs" of an event line already committed against the range of the key and against the
event's own lines, and that of a new file against the configured value (backlog T24 (removed on 2026-10-15; `git show bc830832:docs/backlog.md`)).

Field evidence (the reliability model, section 7) is a use of a skill in a project, recorded there by
scripts/evidence.py and contributed as skills/<name>/evals/evidence/field-<id>.jsonl, <id> being the first 12
characters of the file's sha256. Its lines have closed keys and no free text:
  {"record": "use"|"verdict", "skill", "version", "content_sha256", "model" (a listed id or "unknown"), "adapter"
   (an adapter's folder name or "unknown"), "use" (8 hex), "week" (YYYY-Www)[, "score": 1|0.5|0 and "judge":
   "user"|"check", for a verdict][, "language_set": true|false][, "instructions_present": true|false]}
"language_set" says that a language was chosen for the use (by the task or request, or the project's `language` key: true) or that
the default applied (false). "instructions_present" says that the text of the project's instructions was in the prompt the run
was started with (true), or that there was none to give (false); never the text, and not that the model followed it. For both,
absent is unknown, and neither moves a score, band, cause, gate or signal. A line that gives one key twice is refused.
Every line carries the content hash the skill's version file gives for its version. `evidence` validates these
files too.

The score and the band of a skill (the reliability model, sections 4 to 6). A with-skill lab line of a case of
evals/evals.json weighs above zero when its case exists with the same hash, its measurement version is at or
above the floor and its major version is the current one (nothing is carried across a major version). On one
model, the current set holds the lines of the current X.Y with the current context hash, graded by the
configured grader and dated after the newest epoch that reaches the skill; each counts as one run. Everything
else that weighs is inherited (an earlier X.Y; the current X.Y before an epoch or with another context; an
earlier grader; a model's inherited lines are its own, none is carried from another model) and counts, all
together, as at most 3 runs: each line weighs min(1, 3 / their number). With S the weighted sum of scores, N the weighted
number of runs, p = S / N and z = 1.2816, the pessimistic score is the lower bound of the Wilson interval,
(p + z^2/2N - z sqrt(p(1-p)/N + z^2/4N^2)) / (1 + z^2/N), 0 when N is 0: a penalty for little evidence, never a
confidence bound, always printed with the mean and N.

The band of a skill on one model (the skill's own row is the lead model's, the first of "lab_models"), the first
that applies:
  needs a test  (a) no full test of the current major version, and no closed pool, passes the gate (none at or
                above the measurement floor, or the gate cannot be computed); (b) a guard assertion (tagged guard or
                guard:<effect>) has no graded with-skill run in the current set (a timeout line is none), or a confirmed failure there
                ("guard_failed"); (c) the newest full test, or the newest closed pool, fails the gate (its command runs the baseline in full first when the baseline has fewer runs per case than "runs" and only the tolerance fails), or a case
                changed again after it
  watch         no with-skill lab line in the current set; or the current set holds runs of guard-only cases
                alone; or the pessimistic score is under 0.70; or three or more Y changes (the version file)
                since the version the newest complete full test, or closed pool, ran on; or a case changed after the newest
                full test waits for its runs; or the baseline has fewer runs per case than "runs" and is
                closer than "baseline_margin" to the mean with the skill (exactly the margin is not thin, with
                the gate's float slack); or the field signal is on
  reliable      otherwise
The same band, cause and gate are computed for every other model that has evidence of the skill, by the same rules
on that model's lines (as_subject: the configuration read for that model), and on that model's tests: the
tests whose event line lists it (model_events). The newest full test, its X.Y, the cases pending, the pool, the
Y changes since the newest complete full test and the gate a full test wrote when no baseline is in force
(event_gate: "gate": {model id: result}; an old event's single gate is its first model's) are all selected that
way, so a full test of one model changes none of them for another, and a full test counts in a model's selection only
when it is complete for that model (complete_models_of: the event's "complete_models", or for an event written before
it the lead model's "complete" and the models whose with-skill lines are all there). No rule belongs to one
model alone. Without a baseline of its own in force, and without a gate a full test wrote for it, another model's
gate is not computed. A skill is done on a model when that model's first full test passed.
A person's own tests of any model are in the local evidence folder (local_evidence_base) and are read by `status`
into a section of its own, "local": {"folder", "skills": {skill: {model id: figures}}}, the figures of a model of
the repository computed from the local files alone; never mixed into the rows above.
A skill from outside (package IMPORT-CLI; scripts/skill_import.py) is not in skills/. Its folder is given to the runner with
--skill-dir, its tests are always local, under <local evidence base>/imported/<name>/, and their event lines carry
"imported": true. `status --skill-dir <folder>` prints {"imported": true, "skill", "folder", "version", "scope", "cases",
"models": {model id: figures}}: the figures of local_status on that folder, each with "kinds" (the kinds of test the model
has), "preliminary" ("preliminary: quick test only" while the model's tests are quick tests alone, a text of the same kind
while no full test and no closed pool stands behind them, else null), "scope" ("your machine only, not checkable by
others") and "cases" ("measured against your own cases, which nobody else has read"); the commands it gives are written
for --skill-dir. The band of an imported skill is the same rule on the local lines; a quick test alone never moves it.
The field signal: three or more `failed` verdicts on the current X.Y, on the subject model, in the weeks after
the newest lab event of that X.Y (all of them when it has none), at most one per contributor except the
repository's owner. The contributor of a field file is the author of the commit that added it, read from git
and stored nowhere; the owner is the author of the commits that added lab evidence. One contributor adds at
most 20 uses and 20 verdicts to the field columns of one skill. Field evidence never raises a band. Without git
history the field columns are not computed and the signal is off.

Commands:
  status     prints {"skills": [row], "counts": {band: n}, "causes": {kind: n}, "gate": {the configured gate}[,
             "local": {"folder", "skills": {skill: {model id: figures}}}]}, "local" only when a person's own evidence
             folder (local_evidence_base) holds any.
             A row: {"skill", "version", "band", "cause", "kind", "command" (what clears it), "causes": [{"kind",
             "cause", "command"}], "pending": [case ids added and not run yet; "pending_command"], "score",
             "mean", "runs" (N), "current_runs", "inherited_runs", "gate", "last_full_test", "guards": [{"case",
             "assertion", "state": "passed"|"failed"|"not run"}], "field": {"computed", "signal", "on"},
             "models": {model id: {"score", "mean", "runs", "current_runs", "inherited_runs", "band", "cause",
             "kind", "command", "causes", "gate", "difference_not_format"[, "field": {"uses", "judged", "mean", "language_set": {"true",
            "false", "unknown": {"uses", "judged", "mean"}}, "instructions_present": {the same three groups}}][, "platforms": {platform:
             {"mean", "runs"}}]}}[, "assertions": [{"case",
             "assertion", "tags", "with": [passes, runs], "without": [passes, runs]}], "difference_not_format"]}.
             A model's "band", "cause", "kind", "command", "causes" and "gate" are the row's keys computed on that
             model's lines; those of the first lab model (the subject of the row) are the row's own. A model's
             "difference_not_format" is the row's, computed on that model's own current set and baselines (null
             without both); the gate carries "baseline_runs", the fewest baseline lines of a gated case, and, when
             the gate file sets "min_result_gain", the result gain: "result_gain" (the mean with the skill minus the
             mean without it, over the gate's cases, on the assertions not tagged `format`), "base_result" (the mean
             without it), "min_result_gain", "gain_cases" (the cases that count), "gain_judged" (false at a baseline
             of 0.90 or more: not judged, it holds) and "gain_note" ("cases do not discriminate" at that ceiling,
             "no result assertion in the gate", "case pending" or "gain not checked" for a stored gate). For a skill
             of area core, when the gate file sets "min_platform_rules" (0.80), the third condition is the platform-rule
             score and not the gain: "platform_rules" (the mean, over the gate's cases that have an assertion tagged
             `format`, of the share of those passed with the skill), "min_platform_rules", "platform_cases" (the cases that
             count) and "gain_note" "no format assertion in the gate" when none counts; "min_result_gain" is null.
             The kinds of a cause: "no passing full test", "guard", "gate failed", "no result gain", "no platform rules" (needs a test); "no current run",
             "guard cases only", "score", "y changes", "case pending", "thin baseline", "field signal" (watch).
             Exit 0.
  hash       prints the content hash of one skill, its version and the hash of each of its cases (and of each case of
             its platforms' case files, "platform_cases").
  evidence   validates the evidence files: every skill's, one skill's (--skill) or one file (--file <path>,
             which may be in a run folder's scratch tree). Prints {"files", "problems": {path: [...]}};
             exit 1 when a file is not valid.
  gate       prints the gate of one skill computed from its lab evidence (the model's section 2, below):
             {"computed", "passed", "with", "baseline", "threshold", "tolerance", "version", "test", "cases",
             "pending", "note", "cause", "changed", "dropped": {case id: {"runs", "mean"}}[, "baseline_runs"
             (the fewest baseline lines in force of a case of the gate, when it is computed)], and the keys of the result
             gain of `status` ("result_gain", "base_result", "min_result_gain", "gain_cases", "gain_judged", "gain_note",
             and, for a core skill, "platform_rules", "min_platform_rules", "platform_cases")}.
  inventory  writes the two snapshot tables of the reliability model's section 10 between <!-- eval-status:begin -->
             and <!-- eval-status:end --> in docs/inventory.md (--write): the band table, one row per skill on the
             first lab model, and the model table, one row per skill and model that has any evidence, the
             lab models first, with that model's band, cause, gate (passed or failed, the mean with the skill
             vs the baseline mean, or not computed), score, mean, lab runs, field and platforms; marked with the
             commit they were generated at. --check exits 1 when the tables differ from what would be generated
             now, the commit line aside. They are a published snapshot: no pull request has to regenerate them, and
             the validator reports tables behind the evidence as a warning, never as an error.
             --commit <ref> stamps that commit in place of HEAD, so that a snapshot made on a branch can name the
             head of the branch it lands on (a squash merge drops the branch's own commits); it is refused, with
             nothing written, unless skills/ and evals/ there are those of the working tree (no tracked
             difference, no untracked file).
  measurement  commits a change of a file the measurement fingerprint covers as one of the four kinds of the
             reliability model's section 8, and rewrites the gate file: --kind gate is a change of the rule that reads
             stored lines (the gate's conditions): it raises no version and enters no epoch, writes the fingerprint
             (also when it is unchanged), needs --before <file> (the JSON of `status` run at the base commit) and
             writes into the entry every pair whose band changed against it (skill, model, before, after, kind of
             the cause) with the counts, which the output carries as "band_diff" and "band_counts"; --kind grader raises the measurement
             version and the floor; --kind execution raises the version and appends an epoch dated --date (today,
             UTC, by default) for the skills of --skills and the models of --models ("all" by default, the listed
             ids otherwise; a hosted model that changed under its id is entered this way, with --models <its id>);
             --kind infrastructure writes the new fingerprint alone, and refuses when it is unchanged. Each writes
             the fingerprint this checkout computes. No kind multiplies old evidence by a factor. --close writes the
             fingerprint of a measurement version that is still open, which closes it; a --kind change needs a
             closed version. Prints {"kind", "measurement_version", "measurement_floor", "measurement_sha256",
             "epoch", "decisions_entry"}: the entry is added in the same commit as a new file in docs/decisions/
             (never to docs/decisions.md, which is closed); stderr suggests its file name.

  bump       raises a skill's metadata.version by one step of the class of its change (the reliability model's
             section 3): x, y or z raises that part of the version of the pull request's base (resolve_base:
             WB_BASE_REF, else the key workbench.baseRef set for one worktree (git config --worktree), else the branch's upstream unless it is the
             branch itself, else the merge base with the default branch; it prints the base it used on stderr, and
             exits 2 with nothing written when the version file is not the base's lines plus at most one, which
             means the base is not this change's base) and resets the lower parts, writes it into
             SKILL.md and appends one line to skills/<name>/evals/versions.jsonl: {"version", "content_sha256",
             "class", "date"[, "z_chars"]}, z_chars being the characters a Z change counts. Idempotent: run again,
             or with a higher class after more edits, it rewrites the one line this pull request adds. With no
             class it writes the first line of a skill that has none in the base, with the version of its
             frontmatter (X.Y.Z) and the hash of its content as it then is, class "new": run it again after the
             last edit. Prints the line.
  migrate-versions  writes the version file of every skill that has none: one line, the version read as X.Y.Z
             (a two-part 0.N is 0.N.0), the current content hash, class "new". It edits no SKILL.md.

The version rules the validator applies (scripts/validate.py, against the same base; version_findings): the
content hash equals the hash of the version file's last line, and metadata.version is X.Y.Z and that line's
version (a warning until the sweep that closes phase C, an error from it); the file is append-only, with at
most one line added; the class of the added line agrees with the diff (change_class): X for a difference in
side_effects, an item removed from outputs or updates, a changed line of the Confirmation gate or Stop rules
section or of the external-content line; Z only for lines of SKILL.md in Purpose or before the first heading
that change no number, path, code span or listed word, within 300 characters since the newest lab evidence;
Y for the rest. A declared X is never refused. Without a base (a skill built in a case folder) the last two
are skipped.

The measurement fingerprint: sha256 over the files of FINGERPRINT_FILES (the grading template, the measuring
module evals/measure.py and its constants evals/measurement.json, the executor, the staging module), every file
of evals/container/, and the run-prompt.sh and eval.json of each eval adapter. scripts/validate.py fails when
it differs from a committed "measurement_sha256"; the runner computes it when an event starts, writes it into
every evidence line and writes no evidence when it differs.

The gate (the reliability model, section 2). Only a full test, or a closed pool (below), evaluates it, and the
runner writes a full test's result into its event line when the test ends; `gate` computes it again from the lines (`gate --model <id>` for another
model than the lead model). It is computed over the run lines with the skill, of kind full, on the model
(by default the lead model, the first of lab_models), of the X.Y version the newest full test that lists the model
ran on and of the same epoch as that test, every current case being required and only lines of weight
above zero being counted: the case exists with the same hash, the measurement version is at or above the
floor, and the line's major version is the current one. A second full test of an unchanged X.Y adds its runs
to the first and replaces none; a full test closed as abandoned keeps its lines. The mean of those lines
passes when it is at the threshold or above and is not below the mean of the baselines in force by more than
the tolerance, both unrounded, and, when the gate file sets "min_result_gain" (0.10), when the result gain is at
least that: over the assertions not tagged `format` (guards included) of the gate's cases that have one, the
share passed with the skill minus the share passed without it, as a mean of the cases' means. A baseline of
0.90 or more on those assertions leaves no room to gain: the gain is not judged, the condition holds and the
gate carries the note "cases do not discriminate" (replace the assertions that pass in every variant, as
evals/README.md says); a gate with no assertion outside `format` fails with "no result assertion in the gate",
and one whose cases are pending has its gain not computed until they ran. For a skill of area core (SKILL.md's
metadata.area), when the gate file sets "min_platform_rules" (0.80), the third condition is the platform-rule score instead of the gain:
over the gate's cases that have an assertion tagged `format` and lines with the skill, the share of those assertions passed with the
skill, as a mean of the cases' means, at least that; no run without the skill is read, and a gate with no such case fails with
"no format assertion in the gate" (the cause kind "no platform rules"). Both means are the mean of the cases' means, so that a case with more lines
weighs as much as the others. A partial test never moves the gate by itself (its lines are in the pool, below), with one exception: a case added after the
newest full test is "pending", and is left out of the gate, until it has with-skill lines and a baseline in
force (eval_run.py --cases <id> --baseline); those lines then enter the gate. A case changed after the newest
full test is treated as an added case, once: it is pending ("changed" lists it), its earlier text's runs leave
the gate ("dropped" shows how many and their mean), and its new runs enter it as an added case's do. When a
case changes again after an earlier changed text of it has run since that full test, the gate cannot be
computed until a full test runs every case. When a case of the gate has no baseline in force (after an epoch
that reaches the skill), the result the newest full test that lists the model wrote for that model stands, with the
note "baseline expired".
A baseline line is in force while three things are unchanged: the case (its hash), the model (no
epoch of it after the line's date: "epochs" of the gate file, [{"date", "models", "skills", "cause"}], where
models and skills are lists or "all"), and the measurement (its version at or above the floor). The skill's
version does not age it: a run without the skill never saw the skill.

The pooled gate (package P11; the reliability model, section 2). A quick test (kind "quick", eval_run.py --quick) runs every
case once with the skill and no baseline, so alone it moves the score and never a band or the gate. The with-skill lines of
one skill, one model and one evidence source (lab, local or community: never mixed) that weigh (the case exists with the same
hash, the measurement version is at or above the floor, the major version is the current one) and whose version and content
hash are a line of the skill's version file (version_file_filter: a draft's lines never count, in a pool or in the current
set; a skill with no version file cannot say, and every line passes) form a pool for each X.Y and each era (the time between
two epochs that reach the skill on the model); the current X.Y in the current era also needs the configured grader and the
current context. THE POOL'S GATE READS, PER CASE, ONLY THE FIRST "runs" LINES IN TIME ORDER (test id, then the order in the
file); later lines count for the score and nowhere else, so a rerun, a top-up or a window of newest lines cannot change a
closed pool, and a failing one is cleared by a new X.Y. The pool closes when every current case that is not pending has "runs"
counted lines and a baseline in force (baselines_in_era: the source's own and the lab's, in the order of the source:
pool_baselines), and, for the community source, when the counted lines come from at least POOL_MIN_CONTRIBUTORS (2)
contributors (the owner of the fork each attested manifest names), none holding more than POOL_MAX_SHARE (2/3) of them: a
contributor's lines in one case count up to floor(runs x 2/3), the rest count for the score alone, so the check holds by
construction and one fork that fills a case first cannot block the others (a line counts by the lines before it alone); the
per-contributor cap (COMMUNITY_CAP) is applied to the counted lines in time order, on the files as they stand before the
newest-30 window of the score column (community_pool's "pool_events"). A closed pool is evaluated by the unchanged
measure.gate_passes on the means of the cases' means and counts as a passing or a failing full test: it satisfies rule (a)
of `needs a test`, it can be rule (c) with the cause "the pooled gate of X.Y fails", and it restarts the count of Y changes.
It is frozen like a full test's gate: a case added after it closed is pending; a case changed after it closed, once, is
pending with the band `watch` ("case pending", the old lines shown as "dropped"), changed again makes the pool unable to be
computed (`needs a test`); an epoch leaves its result standing with the note "pooled, baseline expired" and `watch`, until a
pool of the new era closes. In the lab and local sources the route is on only for a model whose evidence of the source holds
a quick line that weighs (pooled_state is None otherwise, and nothing about a skill tested by full and partial tests changes);
where it is on, the newest closed pool that holds a quick line decides the gate when its newest counted test is newer than the newest full test
that lists the model (a tie stays with the full test), and the gate carries "note": "pooled". IN THE COMMUNITY SOURCE THE ROUTE
IS ALWAYS ON AND A FULL TEST COUNTS ONLY THROUGH THE POOL (community_rule): one fork's full test fills at most floor(runs x 2/3)
of the counted lines of each case, so it never closes a pool alone, and the gate is the newest closed pool's, never the newest
full test's. The current set of the community source needs the same contributors: `no current run` clears only with lines from
POOL_MIN_CONTRIBUTORS contributors counted by the pool's per-case rule (current_contributors). A row, a model's figures and a local or community figure gain "pool": {"xy", "runs", "cases", "cases_at_runs", "baseline_cases", "lines", "counted", "tests",
"quick_lines", "contributors" (None outside the community source), "closed", "pending", "changed", "gate_cases", "from", "to",
"progress" ("pool of 1.2: 7 of 12 cases at 3 runs; baseline in force for 12; lines from 2030-01-01 to 2030-01-09"), "gate" (of
the current X.Y's pool once closed), "deciding" (the newest closed pool: {"xy", "test", "frozen", "gate"})} only then; the
cause of a skill with no passing gate adds the progress, and its command is a quick test.

Data goes to stdout as JSON, diagnostics to stderr. Standard library only.
Exit codes: 0 ok, 1 the snapshot tables are behind (--check) or an evidence file is not valid, 2 usage error.
A band never makes a command fail.
"""
import datetime
import functools
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS_REL = "scripts/tests"  # the tests of a skill's scripts: outside the content hash and outside eval runs
EVALS_REL = "evals"  # the cases, the evidence, the version file and the old record: outside the content hash


def _load_evidence_lines():
    """evals/evidence_lines.py as a module (cached): the closed forms of an evidence line and the reading of an
    evidence file are defined there, once, and re-exported below."""
    import importlib.util
    name = "workbench_evidence_lines"
    if name not in sys.modules:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence_lines.py")
        if not os.path.isfile(path):
            print("Error: evals/evidence_lines.py is missing: run this script from a checkout of the workbench.", file=sys.stderr)
            sys.exit(2)
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


EVIDENCE_LINES = _load_evidence_lines()


def _interpreter_status():
    """evals/interpreter_status.py as a module (cached), or None in a tree that does not hold it (a partial copy of the
    workbench): the interpreter's standing is an addition, and no other command reads it."""
    import importlib.util
    name = "workbench_interpreter_status"
    if name not in sys.modules:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "interpreter_status.py")
        if not os.path.isfile(path):
            return None
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]
EVIDENCE_REL = EVIDENCE_LINES.EVIDENCE_REL
CACHE_DIRS = ("__pycache__", ".pytest_cache")
INSTALL_MARKER = ".installed-by-openhora"  # what an installer writes into a skill folder it copied
INSTALL_MARKERS = (INSTALL_MARKER,)
BEGIN, END = "<!-- eval-status:begin -->", "<!-- eval-status:end -->"
INVENTORY_REL = os.path.join("docs", "inventory.md")
GATE_REL = os.path.join("evals", "eval-gate.json")
GATE_FIELDS = {"grader": str, "threshold": (int, float), "tolerance": (int, float),
               "measurement_version": int, "measurement_floor": int,
               "models": dict,  # {model id: {"adapter", "pass_env", ...}}: every model the lab knows, with what its runs need
               "lab_models": list}  # the ids the lab tests by default, in order: the first is the lead model
GATE_OPTIONAL = {"measurement_sha256": str,  # absent while a measurement version is open
                 # Control of a test event (event_config below): absent keys take the defaults of EVENT_DEFAULTS.
                 "runs": int, "timeout_seconds": int, "retries": int, "max_resumes": int, "total_jobs": int,
                 "web_jobs": dict, "account_jobs": dict, "web_cases": dict, "baseline_runs": int, "baseline_margin": (int, float),
                 "min_platform_rules": (int, float),  # the third condition of a core skill's gate: the share of `format` assertions passed with the skill (absent: core skills keep the result gain)
                 "min_result_gain": (int, float),  # the gate's third condition: the gain on assertions not tagged `format` (absent: the rule of two)
                 "extra_ca_evidence": bool,  # true: a test behind an extra CA (WB_EVAL_EXTRA_CA) writes evidence; absent or false: it is a trial
                 "epochs": list}  # [{"date", "models", "skills", "cause"}]: the model's section 8
# What an event uses when the gate file does not say: 3 runs per case (the plan's decision 1), 900 seconds per
# run, 2 retries inside the event, 3 resumptions of one run before it is written as a timeout, 10 runs at a
# time over every runner process of the machine, and, on the open network, WEB_JOBS_DEFAULT runs at a time per
# model (the gate file's "web_jobs" names the models that take another number).
WEB_JOBS_DEFAULT = 2
EVENT_DEFAULTS = {"runs": 3, "timeout_seconds": 900, "retries": 2, "max_resumes": 3, "total_jobs": 10,
                  "web_jobs": {}, "web_jobs_default": WEB_JOBS_DEFAULT, "account_jobs": {}}
EVENT_RANGES = {"runs": EVIDENCE_LINES.RUNS_RANGE, "timeout_seconds": (30, 86400), "retries": (0, 5), "max_resumes": (0, 10), "total_jobs": (1, 64),
                "baseline_runs": (1, 10)}
LEGACY_VERSION = 1  # the measurement of the first records, whose gate had no threshold for the reference model


def die(msg, code=2):
    print(f"Error: {msg}", file=sys.stderr)
    sys.exit(code)


def gate_problems(root=ROOT):
    """Why evals/eval-gate.json is not a valid configuration; an empty list when it is, or when there is none."""
    path = os.path.join(root, GATE_REL)
    if not os.path.isfile(path):
        return []
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, ValueError) as e:
        return [f"not valid JSON: {e}"]
    if not isinstance(cfg, dict):
        return ["the configuration must be a JSON object"]
    out = [f"unknown field {k!r}" for k in cfg if k not in GATE_FIELDS and k not in GATE_OPTIONAL]
    for key, kind in GATE_FIELDS.items():
        if key not in cfg:
            out.append(f"missing field {key!r}")
        elif not isinstance(cfg[key], kind) or isinstance(cfg[key], bool) or cfg[key] == "":
            out.append(f"field {key!r} has the wrong type")
    if not out and not 0 <= cfg["threshold"] <= 1:
        out.append("threshold must be between 0 and 1")
    if not out and not 0 <= cfg["tolerance"] <= 1:
        out.append("tolerance must be between 0 and 1")
    if not out and cfg["measurement_version"] <= LEGACY_VERSION:
        out.append(f"measurement_version must be above {LEGACY_VERSION}")
    if not out and (isinstance(cfg["measurement_floor"], bool) or not 1 <= cfg["measurement_floor"] <= cfg["measurement_version"]):
        out.append("measurement_floor must be a whole number from 1 to the measurement version")
    if not out and "measurement_sha256" in cfg and not (isinstance(cfg["measurement_sha256"], str)
                                                        and re.fullmatch(r"[0-9a-f]{64}", cfg["measurement_sha256"])):
        out.append("measurement_sha256 must be 64 hexadecimal characters")
    return out or event_problems(cfg) or route_problems(cfg, root)


def route_problems(cfg, root):
    """Where a model's entry names a route the key proxy's folder has no file for, or a route whose key the entry does not
    pass. Looked at only in a tree that has the folder (evals/container/keyproxy/), which holds the route files."""
    folder = os.path.join(root, "evals", "container", "keyproxy")
    models = cfg.get("models")
    if not (os.path.isdir(folder) and isinstance(models, dict)):
        return []
    out = []
    for model, entry in models.items():
        route = entry.get("route") if isinstance(entry, dict) else None
        if not route:
            continue
        path = os.path.join(folder, f"route-{route}.json")
        try:
            with open(path, encoding="utf-8") as f:
                secret = json.load(f).get("secret")
        except (OSError, ValueError, AttributeError):
            out.append(f"models[{model!r}] names the route {route!r}, which has no readable route-{route}.json in evals/container/keyproxy/")
            continue
        if secret not in entry.get("pass_env", []):
            out.append(f"models[{model!r}] names the route {route!r}, whose key is {secret}, and does not pass it in pass_env")
    return out


def whole(value, low, high):
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= high


def event_problems(cfg):
    """Why the keys that control a test event are not valid; every one of them is optional."""
    out = []
    for key, (low, high) in EVENT_RANGES.items():
        if key in cfg and not whole(cfg[key], low, high):
            out.append(f"{key} must be a whole number from {low} to {high}")
    cases = cfg.get("web_cases")
    if "web_cases" in cfg and not (isinstance(cases, dict) and all(
            isinstance(k, str) and re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", k) and isinstance(v, list) and v
            and all(isinstance(i, (int, str)) and not isinstance(i, bool) for i in v) for k, v in cases.items())):
        out.append("web_cases must map a skill name to the list of its case ids that may use the web")
    if "epochs" in cfg:
        out += [f"epochs[{i}] {why}" for i, entry in enumerate(cfg["epochs"] if isinstance(cfg["epochs"], list) else [None])
                for why in epoch_problems(entry)]
    models = cfg.get("models")
    if "models" in cfg:
        entries = {k: v for k, v in models.items() if isinstance(v, (list, dict))} if isinstance(models, dict) else {}
        aliases = {k: (v if isinstance(v, list) else v.get("aliases")) for k, v in entries.items()}
        names = [n for k, v in aliases.items() for n in [k] + (v if isinstance(v, list) else [])]
        if not (isinstance(models, dict) and models and len(entries) == len(models)
                and all(isinstance(v, list) for v in aliases.values())
                and all(isinstance(n, str) and MODEL_RE.fullmatch(n) and n != "unknown" for n in names)):
            out.append("models must map each known model id to the list of its aliases, or to an object that holds them")
        elif len(set(names)) != len(names):
            out.append("models names an id or an alias twice: one model is one id")
        else:
            if cfg.get("grader") not in names:
                out.append(f"grader {cfg.get('grader')!r} is not in models: every configured model is a known one")
            for model, entry in entries.items():
                if isinstance(entry, dict):
                    out += [f"models[{model!r}] {why}" for why in model_entry_problems(entry)]
    lab = cfg.get("lab_models")
    if "lab_models" in cfg:
        if not (isinstance(lab, list) and lab and all(isinstance(m, str) for m in lab) and len(set(lab)) == len(lab)):
            out.append("lab_models must be a non-empty list of distinct model ids")
        elif isinstance(models, dict) and not set(lab) <= set(known_models(cfg)):
            out.append("lab_models names a model that is not an id of models")
    if isinstance(models, dict) and isinstance(lab, list) and all(isinstance(m, str) for m in lab):
        # What a run of a model is started with is its entry's: the adapter and the variables of its key. A lab
        # model and the grader (which grades through its own entry) are listed in the object form.
        for who in dict.fromkeys(lab + [cfg.get("grader")]):
            if who in known_models(cfg) and not isinstance(models.get(who), dict):
                out.append(f"models lists {who!r} as a list of aliases: a lab model and the grader need an object entry "
                           "(adapter, pass_env, ...)")
    jobs = cfg.get("web_jobs")
    if "web_jobs" in cfg and not (isinstance(jobs, dict) and all(
            isinstance(k, str) and whole(v, 1, 64) for k, v in jobs.items())):
        out.append("web_jobs must map a model id to a whole number from 1 to 64")
    elif jobs and isinstance(models, dict) and not set(jobs) <= set(known_models(cfg)):
        out.append("web_jobs names a model that is not an id of models")
    accounts = cfg.get("account_jobs")
    if "account_jobs" in cfg and not (isinstance(accounts, dict) and all(
            isinstance(k, str) and NAME_RE.fullmatch(k) and whole(v, 1, 64) for k, v in accounts.items())):
        out.append("account_jobs must map an adapter's folder name to a whole number from 1 to 64")
    elif accounts and isinstance(models, dict):
        used = {e.get("adapter") for e in models.values() if isinstance(e, dict)}
        if not set(accounts) <= used:
            out.append("account_jobs names an adapter that no entry of models uses")
    if "baseline_runs" in cfg and whole(cfg["baseline_runs"], 1, 10) and cfg["baseline_runs"] > cfg.get("runs", EVENT_DEFAULTS["runs"]):
        out.append("baseline_runs must not be above runs")
    margin = cfg.get("baseline_margin")
    if "baseline_margin" in cfg and (isinstance(margin, bool) or not isinstance(margin, (int, float)) or not 0 <= margin <= 1):
        out.append("baseline_margin must be a number from 0 to 1")
    if "extra_ca_evidence" in cfg and not isinstance(cfg["extra_ca_evidence"], bool):
        out.append("extra_ca_evidence must be true or false")
    gain = cfg.get("min_result_gain")
    if "min_result_gain" in cfg and (isinstance(gain, bool) or not isinstance(gain, (int, float)) or not 0 <= gain <= 1):
        out.append("min_result_gain must be a number from 0 to 1")
    platform = cfg.get("min_platform_rules")
    if "min_platform_rules" in cfg and (isinstance(platform, bool) or not isinstance(platform, (int, float)) or not 0 <= platform <= 1):
        out.append("min_platform_rules must be a number from 0 to 1")
    return out


MODEL_ENTRY_KEYS = {"aliases": list, "adapter": str, "pass_env": list, "route": (str, type(None)),
                    "provider_pin": (str, type(None)), "upstream_models": list, "price_source": str, "run_token_budget": int}
# "web_pass_env": the model's low-limit key for runs on the open network (a case of "web_cases"), in place of
# "pass_env" there; a model whose entry does not carry it uses "pass_env" on those runs too.
# "task_ceiling_usd": the most a task's run of the model may cost in the task runtime, all its starts together, when the task
# names no limit of its own (runtime/ops_runs.py, task_limits). A test of the lab never reads it.
MODEL_ENTRY_OPTIONAL = {"web_pass_env": list, "task_ceiling_usd": (int, float)}


def _token_var(name):
    """The rule of the execution kit (evals/execution.py token_var), read from it so that it has one home: the git-host
    and npm tokens and the password manager's OP_ family never reach a run, so a gate-file entry that names one is an
    error here and not a name the runner drops without a word."""
    import importlib.util
    key = "workbench_eval_execution_tokens"
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, os.path.join(os.path.dirname(os.path.abspath(__file__)), "execution.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sys.modules[key] = module
    return sys.modules[key].token_var(name)


def model_entry_problems(entry):
    """Why an object-shaped entry of the gate file's "models" is outside its form; [] when it is valid. The entry
    is what a run of the model needs and the key proxy of its run is started from: {"aliases", "adapter" (the
    adapter folder), "pass_env" (the variables its runs are passed), "route" (the provider route file
    evals/container/keyproxy/route-<name>.json, or null for a model that holds no key), "provider_pin" (the one
    upstream provider the route's chat calls are pinned to, or null), "upstream_models" (the model names the
    runner sends in a request body: the key proxy refuses any other), "price_source" (the URL of the price),
    "run_token_budget" (the tokens a run of the model may use before its key proxy stops answering it)}, and, optionally,
    "web_pass_env" and "task_ceiling_usd" (MODEL_ENTRY_OPTIONAL)."""
    out = [f"has the unknown key {k!r}" for k in entry if k not in MODEL_ENTRY_KEYS and k not in MODEL_ENTRY_OPTIONAL]
    for key, kind in MODEL_ENTRY_KEYS.items():
        if key not in entry:
            out.append(f"lacks the key {key!r}")
        elif not isinstance(entry[key], kind) or isinstance(entry[key], bool):
            out.append(f"has the wrong type for {key!r}")
    for key, kind in MODEL_ENTRY_OPTIONAL.items():
        if key in entry and (not isinstance(entry[key], kind) or isinstance(entry[key], bool)):
            out.append(f"has the wrong type for {key!r}")
    if out:
        return out
    if not NAME_RE.fullmatch(entry["adapter"]):
        out.append("adapter must be an adapter's folder name")
    for key in ("pass_env", "web_pass_env"):
        if key in entry and not all(isinstance(v, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", v) for v in entry[key]):
            out.append(f"{key} must list variable names")
        elif key in entry:
            out += [f"{key} names {v}, a token variable that never reaches a run (git hosts, npm, the password manager: evals/execution.py token_var)"
                    for v in entry[key] if _token_var(v)]
    if entry["route"] is not None and not NAME_RE.fullmatch(entry["route"]):
        out.append("route must be the name of a route file, or null")
    if entry["route"] is None and (entry["provider_pin"] is not None or entry["pass_env"]):
        out.append("a model with no route holds no key: its pass_env must be empty and its provider_pin null")
    if entry["provider_pin"] is not None and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._/-]{0,79}", entry["provider_pin"]):
        out.append("provider_pin must name one upstream provider")
    if not (entry["upstream_models"] and all(isinstance(m, str) and MODEL_RE.fullmatch(m) for m in entry["upstream_models"])
            and len(set(entry["upstream_models"])) == len(entry["upstream_models"])):
        out.append("upstream_models must list the distinct model names the runner sends")
    if not re.fullmatch(r"https://\S+", entry["price_source"]):
        out.append("price_source must be an https URL")
    if entry["run_token_budget"] < 1:
        out.append("run_token_budget must be a positive number of tokens")
    if not 0.01 <= entry.get("task_ceiling_usd", 0.01) <= 1000:
        out.append("task_ceiling_usd must be a number of dollars from 0.01 to 1000")
    return out


def event_config(cfg):
    """The values that control a test event: the gate file's, and EVENT_DEFAULTS for a key it does not carry.
    cfg is a loaded gate configuration ({} when there is none)."""
    out = {key: cfg.get(key, default) for key, default in EVENT_DEFAULTS.items()}
    out["web_jobs"] = dict(out["web_jobs"])
    out["account_jobs"] = dict(out["account_jobs"])
    # A full test runs each baseline this many times; without the key, as many as "runs" (the behaviour before it).
    out["baseline_runs"] = cfg.get("baseline_runs", out["runs"])
    # Under this distance between the mean with the skill and the baseline, a thin baseline is asked to run in full.
    out["baseline_margin"] = cfg.get("baseline_margin")
    return out


def web_case_allowed(cfg, skill, case_id):
    """True when the gate file lists the case among those that may use the web. Without a gate file there is no
    list, and nothing is refused; with one, a case it does not list never gets the open network."""
    if not cfg:
        return True
    return str(case_id) in {str(i) for i in (cfg.get("web_cases") or {}).get(skill, [])}


def evidence_refusal(root=ROOT):
    """Why nothing measured now may be written as evidence (eval_run.py asks it), or None when it may.

    A gate file that carries no "measurement_sha256" describes a measurement version that is open: the
    files that decide what a run measures are still changing under its number, so a result written now
    could not be told from one made after the version is closed. A tree with no gate file (a case folder
    that builds a skill of its own) has no measurement to protect and is not refused."""
    path = os.path.join(root, GATE_REL)
    if not os.path.isfile(path):
        return None
    problems = gate_problems(root)
    if problems:
        return f"{GATE_REL} is not valid ({'; '.join(problems)})"
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    if "measurement_sha256" not in cfg:
        return (f"{GATE_REL} carries no measurement_sha256: measurement version {cfg['measurement_version']} is open, "
                "and nothing measured while it is open is written as evidence")
    return None


_GATES = {}  # root -> the bytes (_gate_inputs) the last load of that tree found valid


def _gate_inputs(root):
    """Every byte load_gate's answer is read from, read now: the gate file's, whether the key proxy's folder is there, and
    the bytes of each route file its models name, at the path route_problems reads; None when the gate file cannot be read."""
    try:
        with open(os.path.join(root, GATE_REL), "rb") as f:
            gate = f.read()
    except OSError:
        return None
    folder = os.path.join(root, "evals", "container", "keyproxy")
    try:
        models = json.loads(gate).get("models")
    except (ValueError, AttributeError):
        models = None
    routes = []
    for entry in (models.values() if isinstance(models, dict) else ()):
        route = entry.get("route") if isinstance(entry, dict) else None
        if route:
            try:
                with open(os.path.join(folder, f"route-{route}.json"), "rb") as f:
                    routes.append((route, f.read()))
            except (OSError, TypeError, ValueError):
                routes.append((route, None))
    return gate, os.path.isdir(folder), tuple(routes)


def load_gate(root=ROOT):
    """The eval gate configuration, or {} when the file is missing or invalid (validate.py reports an invalid one).
    Whether the file is valid is kept while the bytes it was checked on are the same (_gate_inputs, read again on every
    call): one read of the local service loads the gate file dozens of times. The answer is parsed anew from the bytes
    read now, so every caller has its own object."""
    path = os.path.join(root, GATE_REL)
    if not os.path.isfile(path):
        return {}
    inputs = _gate_inputs(root)
    if inputs is not None and _GATES.get(root) == inputs:
        return json.loads(inputs[0].decode("utf-8"))
    if gate_problems(root):
        return {}
    with open(path, encoding="utf-8") as f:
        found = json.load(f)
    if inputs is not None and _gate_inputs(root) == inputs:  # kept only when nothing moved while it was checked
        _GATES[root] = inputs
    return found


skill_names = EVIDENCE_LINES.skill_names  # defined beside the walk over the evidence folders, which needs it


def content_hash(skill_dir):
    """sha256 over the skill folder: each file's relative path and bytes, in sorted path order.

    Left out, because no model that uses the skill reads them: all of evals/ (the cases, the evidence, the
    version file, the old record), the tests of the skill's scripts (TESTS_REL), caches, and the marker file an
    installer writes into a copied skill folder. So a case, an evidence file or a test changes no hash, and a
    copy an installer made has the hash of its source.
    """
    files = []
    for dp, dns, fns in os.walk(skill_dir):
        top = dp == skill_dir
        dns[:] = sorted(d for d in dns if d not in CACHE_DIRS and not (top and d == EVALS_REL))
        for fn in fns:
            rel = os.path.relpath(os.path.join(dp, fn), skill_dir).replace(os.sep, "/")
            if rel.startswith(TESTS_REL + "/"):
                continue
            if fn == ".DS_Store" or fn.endswith(".pyc") or (top and fn in INSTALL_MARKERS):
                continue
            files.append(rel)
    h = hashlib.sha256()
    for rel in sorted(files):
        try:
            with open(os.path.join(skill_dir, rel), "rb") as f:
                data = f.read()
        except OSError:
            data = b""  # a dangling link: its name still counts
        h.update(rel.encode("utf-8") + b"\0" + str(len(data)).encode() + b"\0" + data)
    return h.hexdigest()


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _litter(name):
    return name in CACHE_DIRS or name == ".DS_Store" or name.endswith(".pyc")


def case_hash(skill_dir, case, top_allow_web=False):
    """sha256 over the whole case: the case object as it stands in the case file (its prompt, its assertions
    with their tags, grader_files, skills, setup, allow_web, workbench_files as the list of paths, its tags,
    every other key) and the bytes of its fixture files. A change to one case changes that case's hash only.
    top_allow_web is the file's own "allow_web", which applies to every case of the file."""
    obj = {**case, "allow_web": True} if top_allow_web and not case.get("allow_web") else case
    h = hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    for entry in case.get("files") or []:
        if not isinstance(entry, str):
            continue
        src, found = os.path.join(skill_dir, entry), []
        if os.path.isdir(src):
            for dp, dns, fns in os.walk(src):
                dns[:] = sorted(d for d in dns if not _litter(d))
                found += [os.path.join(dp, fn) for fn in fns if not _litter(fn)]
        elif os.path.isfile(src):
            found = [src]
        for path in sorted(found):
            rel = entry.strip("/") + "/" + os.path.relpath(path, src).replace(os.sep, "/") if os.path.isdir(src) else entry
            try:
                with open(path, "rb") as f:
                    data = f.read()
            except OSError:
                data = b""  # a dangling link: its name still counts
            h.update(b"\0file\0" + rel.encode("utf-8") + b"\0" + str(len(data)).encode() + b"\0" + data)
    return h.hexdigest()


def case_hashes(skill_dir, platform=None):
    """{case id as text: hash} of the skill's current cases, those of evals/evals.json or, with platform, those of
    that platform's case file (evals/platforms/<platform>.json); {} when there is no readable case file."""
    rel = ("platforms", platform + ".json") if platform else ("evals.json",)
    try:
        with open(os.path.join(skill_dir, "evals", *rel), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    cases = data.get("evals") if isinstance(data, dict) else None
    return {str(c.get("id")): case_hash(skill_dir, c, data.get("allow_web") is True)
            for c in cases or [] if isinstance(c, dict)}


def platform_names(skill_dir):
    """The platforms that have a case file for the skill (evals/platforms/<platform>.json): the plan's decision 14c."""
    folder = os.path.join(skill_dir, "evals", "platforms")
    if not os.path.isdir(folder):
        return []
    return sorted(n[:-len(".json")] for n in os.listdir(folder) if n.endswith(".json") and NAME_RE.fullmatch(n[:-len(".json")]))


def context_hash(dependency_dirs, references):
    """One hash over what a run was given besides the skill under test: the dependency skills the case
    installs (each by name and content hash) and the shared and platform references staged into the run
    (references: [(path relative to shared/references, file path)]). None when there is neither. A line that
    ran with another context than the current one counts as inherited evidence."""
    parts = [f"skill\0{os.path.basename(os.path.normpath(d))}\0{content_hash(d)}" for d in dependency_dirs]
    parts += [f"reference\0{rel}\0{file_sha256(path)}" for rel, path in references]
    if not parts:
        return None
    return hashlib.sha256("\n".join(sorted(parts)).encode("utf-8")).hexdigest()


def skill_version(skill_dir):
    """metadata.version of the skill as X.Y.Z, or None when it has none in a known form. A two-part version,
    the form every skill had before the version rules, is read as X.Y.0."""
    try:
        with open(os.path.join(skill_dir, "SKILL.md"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return None
    if not text.startswith("---"):
        return None
    m = re.search(r"^\s+version:\s*[\"']?([0-9]+(?:\.[0-9]+){1,2})[\"']?\s*(?:#.*)?$", text.split("\n---", 1)[0], re.M)
    if not m:
        return None
    parts = m.group(1).split(".")
    return ".".join(parts + ["0"] * (3 - len(parts)))


def known_models(cfg):
    """{model id: [aliases]} of a gate configuration: its "models" (a value is the list of aliases, or an object
    that holds them under "aliases"), or, without that key, the model the configuration reads (its internal
    "subject_model"), the lab models and the grader, with no alias."""
    if isinstance(cfg.get("models"), dict):
        return {k: list(v["aliases"] if isinstance(v, dict) else v) for k, v in cfg["models"].items()}
    names = [cfg.get("subject_model"), *(cfg.get("lab_models") or []), cfg.get("grader")]
    return {name: [] for name in names if isinstance(name, str) and name}


def model_entry(cfg, name):
    """The object-shaped entry of the gate file's "models" for the model id or alias name, with its listed id
    under "id", or None: no gate configuration, an old-shape (list) entry and a model the file does not list
    have none."""
    models = (cfg or {}).get("models")
    if not isinstance(models, dict) or not isinstance(name, str):
        return None
    for listed, aliases in known_models(cfg).items():
        if name == listed or name in aliases:
            entry = models.get(listed)
            return {**entry, "id": listed} if isinstance(entry, dict) else None
    return None


def model_id(cfg, name):
    """The id a model is written under in an evidence line: the listed id for a listed id or one of its
    aliases, "unknown" for anything else. Without a gate configuration there is no list: the name as given."""
    if not cfg:
        return name
    for listed, aliases in known_models(cfg).items():
        if name == listed or name in aliases:
            return listed
    return "unknown"


# The files that decide what a run measures (item B10 of the plan): the grading template, the measuring module
# and its constants, the executor, the staging module; with them every file of the image's definition
# (evals/container/) and the run-prompt.sh and eval.json of each eval adapter (an adapter with a
# run-prompt.sh). Not in it: scripts/redact.py and shared/references/ (FR-I4), the rest of the runner
# (infrastructure), the gate file itself. scripts/validate.py compares the result with the committed
# "measurement_sha256", and the runner refuses to write evidence when they differ.
FINGERPRINT_FILES = ("evals/grading-prompt.md", "evals/measure.py", "evals/measurement.json", "evals/executor.py",
                     "scripts/stage_skills.py")
MEASURE_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "measure.py")


def load_measure():
    """evals/measure.py as a module, loaded on first use: the gate's comparison lives there. A command that
    compares nothing (status, hash, evidence, inventory) runs without it."""
    import importlib.util
    name = "workbench_eval_measure"
    if name not in sys.modules:
        if not os.path.isfile(MEASURE_SCRIPT):
            die("evals/measure.py is missing: run this script from a checkout of the workbench.")
        spec = importlib.util.spec_from_file_location(name, MEASURE_SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sys.modules[name] = module
    return sys.modules[name]


def measurement_fingerprint(root=ROOT):
    """sha256 over the files that decide what a run measures (sorted relative paths and their bytes). The
    runner computes it when an event starts and writes it into every evidence line."""
    paths = [os.path.join(root, *rel.split("/")) for rel in FINGERPRINT_FILES]
    for dp, dns, fns in os.walk(os.path.join(root, "evals", "container")):
        dns[:] = sorted(d for d in dns if d not in CACHE_DIRS)
        paths += [os.path.join(dp, fn) for fn in fns if not _litter(fn)]
    adapters = os.path.join(root, "adapters")
    for name in sorted(os.listdir(adapters)) if os.path.isdir(adapters) else []:
        if os.path.isfile(os.path.join(adapters, name, "run-prompt.sh")):  # an eval adapter
            paths += [os.path.join(adapters, name, "run-prompt.sh"), os.path.join(adapters, name, "eval.json")]
    h = hashlib.sha256()
    for path in sorted(p for p in paths if os.path.isfile(p)):
        with open(path, "rb") as f:
            data = f.read()
        h.update(os.path.relpath(path, root).replace(os.sep, "/").encode("utf-8") + b"\0" + str(len(data)).encode() + b"\0" + data)
    return h.hexdigest()


def fingerprint_problem(root=ROOT):
    """Why the committed measurement fingerprint is not the one of this checkout, or None when they agree or when
    there is none to compare (no gate file, or a measurement version still open)."""
    cfg = load_gate(root)
    committed = cfg.get("measurement_sha256")
    if not committed:
        return None
    current = measurement_fingerprint(root)
    if current == committed:
        return None
    return (f"the measurement fingerprint of this checkout ({current[:12]}...) differs from the committed one "
            f"({committed[:12]}...) in {GATE_REL}: a file that decides what a run measures changed. Commit the change "
            "as one of the four kinds of the reliability model's section 8: python3 evals/eval_status.py measurement "
            "--kind grader|execution|infrastructure|gate --cause \"<why>\"")


MEASUREMENT_KINDS = ("grader", "execution", "infrastructure", "gate")
KIND_TEXT = {
    "grader": "grader side: what the grader is shown, the grading rules or the scoring changed. The measurement "
              "version and the floor are raised: every lab line below the floor weighs nothing, and every skill needs "
              "a full test",
    "execution": "execution side: the image, an adapter, the runner's prompt or tools, the executor, the staging, or a "
                 "hosted model under its id changed. The measurement version is raised and an epoch is entered: for "
                 "the skills and models it reaches, earlier lab lines are inherited evidence and the baselines expire",
    "infrastructure": "infrastructure: locks, resumption, retries, pacing or reports changed in a file the "
                      "fingerprint covers. No version is raised; the new fingerprint is committed with the reason",
    "gate": "gate side: the rule that turns stored lines into the gate (its conditions, its thresholds, the reading of a "
            "stored gate) changed. It reads lines already written and changes none: no version is raised and no epoch is "
            "entered, no line is voided and no baseline expires; the bands are recomputed, and every pair whose band changed "
            "is listed below",
}


def format_gate(cfg):
    """The gate file's text: two spaces of indentation, a list of plain values on one line, an object or a list of
    objects over several lines."""
    def value(v, indent):
        pad = " " * indent
        if isinstance(v, dict) and v:
            return "{\n" + ",\n".join(f"{pad}  {json.dumps(k)}: {value(x, indent + 2)}" for k, x in v.items()) + "\n" + pad + "}"
        if isinstance(v, list) and any(isinstance(x, (dict, list)) for x in v):
            return "[\n" + ",\n".join(f"{pad}  {value(x, indent + 2)}" for x in v) + "\n" + pad + "]"
        return json.dumps(v, ensure_ascii=False)
    return value(cfg, 0) + "\n"


def band_pairs(status):
    """{(skill, model id): (band, kind of its first cause)} of a status (the JSON of `eval_status.py status`): every pair of a
    skill and a model the rows carry."""
    return {(row["skill"], model): (figures.get("band"), figures.get("kind"))
            for row in status.get("skills", []) for model, figures in (row.get("models") or {}).items() if figures.get("band")}


def band_diff(before, after):
    """([{"skill", "model", "before", "after", "kind"}], {"pairs", "changed"}) of two statuses (band_pairs): every pair of both whose
    band changed, with the kind of the first cause after the change, in the order of skill and model."""
    old, new = band_pairs(before), band_pairs(after)
    changed = [{"skill": skill, "model": model, "before": old[key][0], "after": new[key][0], "kind": new[key][1]}
               for key in sorted(old.keys() & new.keys()) for skill, model in [key] if old[key][0] != new[key][0]]
    return changed, {"pairs": len(old.keys() & new.keys()), "changed": len(changed)}


def measurement_change(root, kind=None, cause=None, skills="all", models="all", date=None, close=False, before=None):
    """Commit a change of a file the fingerprint covers as one of the four kinds of the model's section 8, or
    (close=True) close an open measurement version by writing its fingerprint. Returns (the new gate
    configuration, what to print). Raises ValueError with the reason when it cannot. The kind `gate` needs `before`, the
    path of the JSON of `eval_status.py status` run at the base commit: it writes the fingerprint alone (also when it is
    unchanged, since a gate key of the gate file alone can move bands), raises no version, enters no epoch, and lists
    in the entry every pair whose band changed against that status."""
    path = os.path.join(root, GATE_REL)
    if not os.path.isfile(path):
        raise ValueError(f"{GATE_REL} does not exist")
    problems = gate_problems(root)
    if problems:
        raise ValueError(f"{GATE_REL} is not valid: {'; '.join(problems)}")
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    date = date or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    if not _date(date):
        raise ValueError("--date must be YYYY-MM-DD")
    if not (isinstance(cause, str) and cause.strip() and "\n" not in cause):
        raise ValueError("--cause takes one line that says what changed and why")
    current, old = measurement_fingerprint(root), cfg["measurement_version"]
    new = dict(cfg)
    if close:
        if cfg.get("measurement_sha256"):
            raise ValueError(f"measurement version {old} is closed already: a later change is committed with --kind")
        new["measurement_sha256"] = current
        title = f"measurement version {old} closed"
        lines = [f"- Measurement version {old}, floor {cfg['measurement_floor']}: nothing measured while it was open is evidence; "
                 "from this commit on the runner writes evidence under it."]
        epoch = None
    else:
        if kind not in MEASUREMENT_KINDS:
            raise ValueError("--kind is grader, execution, infrastructure or gate")
        if not cfg.get("measurement_sha256"):
            raise ValueError(f"measurement version {old} is open (no measurement_sha256): a change made while it is open "
                             "belongs to it. Close it with --close when its last change is in")
        if kind == "infrastructure" and current == cfg["measurement_sha256"]:
            raise ValueError("the fingerprint is unchanged: no file that decides what a run measures changed")
        epoch = None
        diff = counts = None
        if kind == "gate":
            if not before:
                raise ValueError("--kind gate needs --before <file>: the JSON of `python3 evals/eval_status.py status` run at the base commit")
            try:
                with open(before, encoding="utf-8") as f:
                    earlier = json.load(f)
            except (OSError, ValueError) as e:
                raise ValueError(f"--before {before!r} is not the JSON of a status: {e}") from e
            if not (isinstance(earlier, dict) and isinstance(earlier.get("skills"), list)):
                raise ValueError(f"--before {before!r} is not the JSON of `eval_status.py status` (no \"skills\" list)")
            diff, counts = band_diff(earlier, all_status(root))
        if kind == "grader":
            new.update(measurement_version=old + 1, measurement_floor=old + 1)
        elif kind == "execution":
            names = skill_names(root)
            if skills != "all":
                unknown = [s for s in skills if s not in names]
                if unknown or not skills:
                    raise ValueError(f"--skills names no skill of this tree: {', '.join(unknown) or '(none)'}")
            if models != "all":
                ids = [model_id(cfg, m) for m in models]
                if not models or "unknown" in ids:
                    raise ValueError("--models names a model the gate file does not list (models)")
                models = sorted(set(ids))
            epoch = {"date": date, "models": models, "skills": sorted(set(skills)) if skills != "all" else "all", "cause": cause}
            new.update(measurement_version=old + 1, epochs=list(cfg.get("epochs") or []) + [epoch])
        new["measurement_sha256"] = current
        title = f"measurement change, {kind}" + (f" (measurement version {old} to {new['measurement_version']})"
                                                  if new["measurement_version"] != old else "")
        lines = [f"- Kind: {KIND_TEXT[kind]}."]
        if kind == "gate":
            lines.append(f"- Band diff against the status at the base commit: {counts['changed']} of {counts['pairs']} pairs changed band"
                         + (":" if diff else "."))
            lines += [f"  - {d['skill']} on {d['model']}: {d['before']} to {d['after']}" + (f" ({d['kind']})" if d["kind"] else "")
                      for d in diff]
        if kind == "grader":
            lines.append(f"- Measurement version and floor: {new['measurement_version']}.")
        if epoch:
            lines.append(f"- Epoch {epoch['date']}: skills {epoch['skills'] if epoch['skills'] == 'all' else ', '.join(epoch['skills'])}; "
                         f"models {epoch['models'] if epoch['models'] == 'all' else ', '.join(epoch['models'])}.")
    lines += [f"- Fingerprint: `{current}`.",
              "- Written by `python3 evals/eval_status.py measurement "
              + ("--close" if close else f"--kind {kind}") + "`."]
    entry = f"## {date}: {title}\n\n{cause.strip()}\n\n" + "\n".join(lines) + "\n"
    out = {"kind": "close" if close else kind, "measurement_version": new["measurement_version"],
           "measurement_floor": new["measurement_floor"], "measurement_sha256": current, "epoch": epoch,
           "decisions_entry": entry}
    if not close and kind == "gate":
        out.update(band_diff=diff, band_counts=counts)
    return new, out


def decisions_file_name(out):
    """The file name that stderr suggests for the entry of a measurement change: the date of the entry, then
    `measurement-<kind>` (`measurement-close` for a close), in lower case with hyphens, as docs/decisions/README.md
    asks. `out` is what measurement_change returned."""
    date = out["decisions_entry"].split(":", 1)[0].replace("## ", "").strip()
    return f"{date}-measurement-{out['kind']}.md"


def new_test_id(now=None):
    """The id of a test event: the UTC time it started and eight random hexadecimal characters, so two events
    never share a file and ids sort by time."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    return now.strftime("%Y%m%dT%H%M%SZ") + "-" + os.urandom(4).hex()


# --- evidence: the closed forms of an event line and of a run line -------------------------------------

# The closed forms of an event line and of a run line, and the reading of an evidence file, are in
# evals/evidence_lines.py (loaded above as EVIDENCE_LINES): what is bound here is the same object, so an importer
# of this script reads every name it read before. evidence_problems is the one wrapper: it hands the field-file
# reader, which stays here, to the walk over the folders.
(HEX64_RE, TEST_ID_RE, VERSION_RE, NAME_RE, CASE_ID_RE, MODEL_RE, VARIABLE_RE, TOOL_RE, KINDS, VARIANT_NAMES, OUTCOMES,
 BASELINES, COUNT_KEYS, EVENT_REQUIRED, EVENT_OPTIONAL, RUN_REQUIRED, RUN_OPTIONAL, GATE_KEYS) = (
    EVIDENCE_LINES.HEX64_RE, EVIDENCE_LINES.TEST_ID_RE, EVIDENCE_LINES.VERSION_RE, EVIDENCE_LINES.NAME_RE,
    EVIDENCE_LINES.CASE_ID_RE, EVIDENCE_LINES.MODEL_RE, EVIDENCE_LINES.VARIABLE_RE, EVIDENCE_LINES.TOOL_RE,
    EVIDENCE_LINES.KINDS, EVIDENCE_LINES.VARIANT_NAMES, EVIDENCE_LINES.OUTCOMES, EVIDENCE_LINES.BASELINES,
    EVIDENCE_LINES.COUNT_KEYS, EVIDENCE_LINES.EVENT_REQUIRED, EVIDENCE_LINES.EVENT_OPTIONAL, EVIDENCE_LINES.RUN_REQUIRED,
    EVIDENCE_LINES.RUN_OPTIONAL, EVIDENCE_LINES.GATE_KEYS)
_is, _date, _number, _count, _model, _case_id, _keys = (
    EVIDENCE_LINES._is, EVIDENCE_LINES._date, EVIDENCE_LINES._number, EVIDENCE_LINES._count, EVIDENCE_LINES._model,
    EVIDENCE_LINES._case_id, EVIDENCE_LINES._keys)
(event_line_problems, run_line_problems, read_evidence_file, evidence_files, event_model_pairs,
 run_count_problems, event_gates, USAGE_KEYS, event_complete_models, lead_model) = (
    EVIDENCE_LINES.event_line_problems, EVIDENCE_LINES.run_line_problems, EVIDENCE_LINES.read_evidence_file,
    EVIDENCE_LINES.evidence_files, EVIDENCE_LINES.event_model_pairs,
    EVIDENCE_LINES.run_count_problems, EVIDENCE_LINES.event_gates, EVIDENCE_LINES.USAGE_KEYS,
    EVIDENCE_LINES.event_complete_models, EVIDENCE_LINES.lead_model)


def lab_pairs(cfg):
    """{model id: the adapter the repository's evidence of it goes through, or None when the gate file names none}: the
    gate file's "lab_models", each with the adapter its entry in "models" names. The repository holds evidence of
    these pairs only (D18)."""
    out = {}
    for name in cfg.get("lab_models") or []:
        if not name:
            continue
        out[model_id(cfg, name)] = (model_entry(cfg, name) or {}).get("adapter")
    return out


def lab_lead(cfg):
    """The id of the lead model of a gate configuration: the first of its "lab_models", as the model list writes it,
    or None. A test event is full by its lead model, which is the skill's own row in the status tables."""
    lab = cfg.get("lab_models")
    return model_id(cfg, lab[0]) if isinstance(lab, list) and lab and isinstance(lab[0], str) else None


def strict_reading(root=ROOT):
    """The strict reading of a new evidence file (evidence_lines.py, the module docstring): every model id in the
    current gate file's "models", every model one of the lab models through its configured adapter (lab_pairs), and the
    event's "runs" equal to the configured number. None for a tree with no gate file (a case folder that builds a skill
    of its own configures nothing)."""
    cfg = load_gate(root)
    return ({"models": set(known_models(cfg)), "runs": event_config(cfg)["runs"], "lab": lab_pairs(cfg)} if cfg else None)


def base_resolution(root=ROOT):
    """("base", commit) when the base of the change is known; ("error", text) when WB_BASE_REF or workbench.baseRef is
    set and does not resolve inside a git checkout (a wrong base must not silently turn the strict reading off);
    ("none", note) when there is no base, with a note for a git checkout that has no default branch and None outside
    git."""
    if git_out(root, "rev-parse", "--is-inside-work-tree") is None:
        return "none", None
    base, _, error = resolve_base(root)
    if error:
        return "error", error.replace(": fetch the base, or unset it", ": the evidence files cannot be told from new "
                                      "ones. Fetch the base, or unset it")
    if base is None:
        return "none", ("no comparison base (no default branch found): every evidence file is read by its own event line, "
                        "and an edited or new one is not told apart")
    return "base", base


def blob_id(path, root=None):
    """The git blob id of a working-tree file, or None when it cannot be read. Inside a git checkout (root given)
    it is what `git hash-object --path=<path in the repository> <file>` prints, which applies the conversions git
    applies on commit (a checkout with core.autocrlf=true holds CRLF where the blob holds LF); outside one, or
    when git does not answer, it is the hash of the file's raw bytes, which is the same for a plain file."""
    if root is not None:
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        out = git_out(root, "hash-object", f"--path={rel}", "--", rel)
        if out and re.fullmatch(r"[0-9a-f]{40,64}", out.strip()):
            return out.strip()
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return None
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()  # git's own object id, not a security hash


def evidence_standing(root=ROOT):
    """(standing, error, note): standing(path) answers, for an evidence file (path relative to root or absolute),
    "new" (absent at the base of the change), "edited" (at the base with other bytes: committed evidence is never
    edited), "same" (at the base with the same bytes) or "unchecked" (there is no usable base). error is the
    problem text of a WB_BASE_REF that does not resolve, and note a line to print when there is no base."""
    kind, value = base_resolution(root)
    if kind != "base":
        return (lambda path: "unchecked"), (value if kind == "error" else None), (value if kind == "none" else None)
    listing = git_out(root, "ls-tree", "-r", "--", value, "skills", EVIDENCE_LINES.INTERPRETER_EVIDENCE_REL)
    if listing is None:
        return (lambda path: "unchecked"), None, "the tree at the comparison base cannot be listed: evidence files are read by their own event line"
    at_base = {}
    for line in listing.split("\n"):
        head, _, name = line.partition("\t")
        if name and head.split(" ")[:2][-1:] == ["blob"]:
            at_base[name] = head.split(" ")[2]

    def standing(path):
        rel = os.path.relpath(os.path.join(root, path), root).replace(os.sep, "/")
        if rel not in at_base:
            return "new"
        return "same" if blob_id(os.path.join(root, rel), root) in (at_base[rel], None) else "edited"
    standing.at_base = at_base  # the base tree's files: a committed interpreter evidence file that is gone is refused too
    return standing, None, None


EDITED_TEXT = ("committed evidence is never edited: this file differs from the one at the base of the change; "
               "restore it (git checkout <base> -- <path>), and write a new test event instead")


def evidence_reading(standing, strict):
    """What evidence_lines.evidence_problems asks of one lab file: the strict reading for a new file, a refusal text
    for an edited one, None (its own event line) for the others."""
    return lambda path: {"new": strict, "edited": EDITED_TEXT}.get(standing(path))


def evidence_file_problems(path, root=ROOT, skill=None, strict=False):
    """Why one lab evidence file is not valid (evidence_lines.evidence_file_problems). strict=True reads it
    strictly, against the current gate file: a file about to be written, or new against the base."""
    return EVIDENCE_LINES.evidence_file_problems(path, root, skill, strict_reading(root) if strict is True else (strict or None))


def evidence_problems(root=ROOT, only=None):
    """{relative path: [problems]} and the number of files checked, for the evidence folders of every skill, or of
    one (evidence_lines.evidence_problems, with the reader of field files). A lab file that is new against the base
    of the change is read strictly (strict_reading), one that exists at the base with other bytes is refused (committed
    evidence is never edited), every other one is read by its own event line (backlog T24 (removed on 2026-10-15; `git show bc830832:docs/backlog.md`)). A WB_BASE_REF that does not
    resolve is reported under that name."""
    standing, error, note = evidence_standing(root)
    if note:
        print(f"Note: {note}", file=sys.stderr)
    found, checked = EVIDENCE_LINES.evidence_problems(root, only, field_problems=field_file_problems,
                                                      strict_for=evidence_reading(standing, strict_reading(root)),
                                                      community_problems=community_file_problems,
                                                      community_for=evidence_reading(standing, community_strict_reading(root)))
    # the interpreter's own evidence kind (evals/interpreter/evidence/, epochs.json): the same standing of a file, its own forms
    found_ix, checked_ix = ({}, 0) if only else EVIDENCE_LINES.interpreter_evidence_problems(
        root, standing, EVIDENCE_LINES.interpreter_strict(root))
    found, checked = {**found, **found_ix}, checked + checked_ix
    return ({("WB_BASE_REF" if error.startswith("WB_BASE_REF") else BASE_CONFIG_KEY): [error], **found}
            if error else found), checked


def events_of(paths):
    """[(event line, run lines)] of the lab evidence files at `paths`, in that order. A file whose first line is not an
    event line is left out (`evidence` reports it); so is a run line that lacks a key the rules below read."""
    found = []
    for path in paths:
        event, runs, _ = read_evidence_file(path)
        if not isinstance(event, dict) or event.get("record") != "test" or not isinstance(event.get("test"), str):
            continue
        if "source" in event:
            continue  # a lab or local file never carries a source marker: community evidence is read by community_pool alone
        found.append((event, [line for _, line in runs if all(k in line for k in RUN_REQUIRED)]))
    return found


def is_dropped_record(path):
    """Whether a lab file holds the record of a dropped test in place of an event; False for one that is no longer there."""
    line = read_evidence_file(path)[0]
    return isinstance(line, dict) and line.get("record") == "dropped"


def dropped_notes(name, paths):
    """One line of text for each record of a dropped test ("record": "dropped", evidence_lines) among the lab files at
    `paths`, of the skill `name`. For printing only (`status` writes them to stderr): no figure reads a record, and the
    numbers said are numbers of runs, never a score. A file that is not a valid record is left to `evidence`."""
    notes = []
    for path in paths:
        line, rest, problems = read_evidence_file(path)
        if (not isinstance(line, dict) or line.get("record") != "dropped" or rest or problems
                or EVIDENCE_LINES.dropped_line_problems(line)):
            continue
        notes.append(f"DROPPED TEST {name}: {line['kind']} test {line['test']} of version {line['version']}, closed "
                     f"{line['date']}: the skill folder changed ({line['scored_runs']} of {line['planned_runs']} runs scored)")
    return notes


def skill_evidence(skill_dir):
    """[(event line, run lines)] of a skill's lab evidence files, oldest first (events_of)."""
    return events_of(evidence_files(skill_dir))


# --- a person's own evidence, outside the checkout (D18) -------------------------------------------------

LOCAL_EVIDENCE_ENV = "WB_LOCAL_EVIDENCE_DIR"  # replaces the default base folder below


def local_evidence_base():
    """The folder a person's own lab evidence lives in, one folder per skill under it: WB_LOCAL_EVIDENCE_DIR when it is
    set, else <XDG data home>/openhora/evidence (the data home is XDG_DATA_HOME, else ~/.local/share). It is never
    inside the workbench checkout: local_base_problem says so for one that is."""
    explicit = os.environ.get(LOCAL_EVIDENCE_ENV, "").strip()
    if explicit:
        return os.path.abspath(os.path.expanduser(explicit))
    data = os.environ.get("XDG_DATA_HOME", "").strip() or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(os.path.abspath(data), "openhora", "evidence")


def inside_checkout(path, root=ROOT):
    """True when `path` is the checkout or inside it. Not by strings: the real path of `path` (links resolved) and each of
    its parents are compared with the checkout by device and inode (os.path.samestat), so a link into the checkout, a
    path spelled in another case on a case-insensitive filesystem or a parent that is the checkout by another name all
    count. A part that does not exist yet is walked past to the first one that does."""
    try:
        top = os.stat(root)
    except OSError:
        return False
    here = os.path.realpath(path)
    while True:
        try:
            if os.path.samestat(os.stat(here), top):
                return True
        except OSError:
            pass  # not there yet: its parent decides
        parent = os.path.dirname(here)
        if parent == here:
            return False
        here = parent


def enclosing_workbench(path):
    """The root of a checkout of the workbench that `path` is inside (any checkout, any age, not only this one), or None: the first
    ancestor of its real path (links resolved) that holds evals/eval-gate.json, or both a skills/ folder and scripts/validate.py (an
    older checkout may have only some of the files of a newer one). A skill from outside never lives in one."""
    here = os.path.realpath(path)
    while True:
        if (os.path.isfile(os.path.join(here, "evals", "eval-gate.json"))
                or (os.path.isdir(os.path.join(here, "skills")) and os.path.isfile(os.path.join(here, "scripts", "validate.py")))):
            return here
        parent = os.path.dirname(here)
        if parent == here:
            return None
        here = parent


GIT_DIR_FILES = ("head", "commondir")  # files of a git directory that can sit apart from its objects/ and refs/ (a worktree's, a linked one's)


def stray_names(folder):
    """The paths (relative, "/" separators) of a skill's content that carry an install marker or a cache name: the content hash and a
    staged copy leave such names out or keep them, and a skill from outside is refused until they are gone. Everything under the
    top-level evals/ is the person's own and is not read here. Names are compared without regard to case. Version-control metadata
    counts as stray too: a .git, .hg or .svn entry, and a folder shaped like a git directory (HEAD, objects/, refs/), whose
    configuration a command run in or under it would obey."""
    marks = {m.casefold() for m in INSTALL_MARKERS}
    caches = {c.casefold() for c in CACHE_DIRS} | {".ds_store"}
    control = {".git", ".hg", ".svn"}
    found = []
    for dp, dns, fns in os.walk(folder):
        top = os.path.relpath(dp, folder) == "."
        dns[:] = sorted(d for d in dns if not (top and d.casefold() == EVALS_REL))
        if "head" in {f.casefold() for f in fns} and {"objects", "refs"} <= {d.casefold() for d in dns}:
            found.append(os.path.relpath(dp, folder).replace(os.sep, "/"))
        found += [os.path.relpath(os.path.join(dp, n), folder).replace(os.sep, "/") for n in fns if n.casefold() in GIT_DIR_FILES]
        for n in dns + fns:
            low = n.casefold()
            if low in marks or low in caches or low in control or low.endswith(".pyc"):
                found.append(os.path.relpath(os.path.join(dp, n), folder).replace(os.sep, "/"))
    return sorted(found)


def local_base_problem(base, root=ROOT, skill=None):
    """Why `base` (and, given a skill, <base>/<skill>, the folder its files go to) cannot hold a person's local evidence:
    it is the checkout or inside it, by any route (inside_checkout), where a pull and a commit would meet it. None
    when it can. Called before the folder is made and again after it is: the skill's folder may be a link."""
    for target in [base] + ([os.path.join(base, skill)] if skill else []):
        if inside_checkout(target, root):
            return (f"the local evidence folder {target} is inside the workbench checkout {root}: it must be outside it "
                    f"({LOCAL_EVIDENCE_ENV} names another folder)")
    return None


def local_evidence_files(skill, base=None):
    """The lab evidence files of a skill under the local evidence folder, oldest first."""
    folder = os.path.join(base or local_evidence_base(), skill)
    if not os.path.isdir(folder):
        return []
    return [os.path.join(folder, n) for n in sorted(os.listdir(folder))
            if re.fullmatch(r"lab-" + TEST_ID_RE.pattern + r"\.jsonl", n) and os.path.isfile(os.path.join(folder, n))]


def local_skill_evidence(skill, base=None):
    """[(event line, run lines)] of a skill's local lab evidence, oldest first (events_of)."""
    return events_of(local_evidence_files(skill, base))


def base_lines(runs):
    """The run lines of the cases of evals/evals.json: a line of a platform's case ("platform") enters neither the
    gate nor the score (the plan's decision 14c)."""
    return [line for line in runs if "platform" not in line]


def platform_results(skill_dir, cfg, events=None):
    """{platform: {model id: {"mean", "runs"}}} of the lines of the platforms' cases with the skill: a mean and a
    number of runs, never a score (decision 14c). A line counts when its case is still in that platform's case
    file with the same hash, its measurement version is at or above the floor and its major version is the
    skill's current one."""
    floor, version = cfg.get("measurement_floor", 1), skill_version(skill_dir)
    major = version.split(".")[0] if version else None
    hashes = {name: case_hashes(skill_dir, name) for name in platform_names(skill_dir)}
    scores = {}
    for _, runs in skill_evidence(skill_dir) if events is None else events:
        for line in runs:
            name = line.get("platform")
            if (name is None or line["variant"] != "with" or hashes.get(name, {}).get(str(line["case"])) != line["case_sha256"]
                    or line["measurement_version"] < floor or str(line["version"]).split(".")[0] != major):
                continue
            scores.setdefault(name, {}).setdefault(line["model"], []).append(line["score"])
    return {name: {model: {"mean": sum(v) / len(v), "runs": len(v)} for model, v in sorted(by.items())}
            for name, by in sorted(scores.items())}


def epoch_problems(entry):
    """Why one entry of the gate file's "epochs" is outside its form: {"date": YYYY-MM-DD, "models": "all" or a
    list of model ids, "skills": "all" or a list of skill names, "cause": a sentence}."""
    if not isinstance(entry, dict) or set(entry) != {"date", "models", "skills", "cause"}:
        return ["must be {\"date\", \"models\", \"skills\", \"cause\"}"]
    out = [] if _date(entry["date"]) else ["date must be YYYY-MM-DD"]
    for key, pattern in (("models", MODEL_RE), ("skills", NAME_RE)):
        value = entry[key]
        if not (value == "all" or (isinstance(value, list) and value and all(_is(pattern, v) for v in value))):
            out.append(f"{key} must be \"all\" or a list of names")
    if not (isinstance(entry["cause"], str) and entry["cause"].strip() and "\n" not in entry["cause"]):
        out.append("cause must be one line of text")
    return out


def epochs(cfg):
    """The epochs of a gate configuration: [{"date", "models", "skills", "cause"}]; models and skills are lists or
    "all". The key is optional: without it there is none."""
    return [e for e in cfg.get("epochs") or [] if isinstance(e, dict) and _date(e.get("date"))]


def reaches(epoch, skill, model):
    applies = lambda value, name: value == "all" or (isinstance(value, list) and name in value)
    return applies(epoch.get("skills"), skill) and applies(epoch.get("models"), model)


def epoch_after(cfg, skill, model, date, until=None):
    """True when an epoch that reaches the skill on that model is dated after `date` (and not after `until`)."""
    return any(reaches(e, skill, model) and e["date"] > date and (until is None or e["date"] <= until) for e in epochs(cfg))


def subject_model(cfg):
    """The id of the model whose lines a configuration reads: its internal key "subject_model" (as_subject puts
    one there), else the lead model of the gate file (lab_lead), as the model list writes it. The gate, the band
    and the score of a configuration are those of this one model; every model has its own, by the same rules."""
    name = cfg.get("subject_model")
    return model_id(cfg, name) if name else lab_lead(cfg)


def as_subject(cfg, model):
    """The gate configuration read for `model`, so that the band, its cause, the gate and the score of that model are
    computed by the same functions and rules on that model's lines (the reliability model, section 10). The model
    list stays the configured one. "subject_model" is an internal key of the derived configuration, never a key of
    the gate file. The skill's own row is the lead model's (lab_lead); the other models' rows are information."""
    out = {**cfg, "subject_model": model}
    if cfg:
        out["models"] = known_models(cfg)
    return out


def lists_model(event, model):
    """True when the event line names `model` in its header, whichever shape the header has (event_model_pairs). With
    no model (a configuration that names none) every event counts."""
    return model is None or any(m == model for m, _ in event_model_pairs(event))


def model_events(events, model):
    """The (event line, run lines) pairs whose event line lists `model`: the tests that can say anything about it. A
    test of another model is not among them, so it moves nothing of this model's gate, its X.Y, its Y count or its
    stored gate."""
    return [(event, runs) for event, runs in events if lists_model(event, model)]


def complete_models_of(event, runs):
    """[model id] the event is complete for (every run of the model in it graded). The event's "complete_models" when it
    has the key. An event written before it says only whether its lead model finished ("complete"); the others it
    lists are then complete when each case of the event has at least as many with-skill lines of the model as the event's "runs"
    (the way the runner counts: a full test runs every case with the skill that many times) and, when the model has any
    baseline line in the event (--baseline-on), a baseline line on each case whose baseline the event ran (a case
    missing all of them is a baseline job that did not finish; the runner counts a model's baseline jobs in its
    completion too). Every committed event satisfies
    both. [] for an event that is not complete."""
    if isinstance(event, dict) and isinstance(event.get("complete_models"), list):
        return event_complete_models(event)
    pairs = event_model_pairs(event)
    if not pairs or event.get("complete") is not True:
        return []
    cases = [str(c) for c in (event.get("cases") or {})]
    ran = [str(c) for c, how in (event.get("baseline") or {}).items() if how == "run"]
    have = {}
    for line in runs:
        if "platform" not in line:
            key = (line["variant"], line["model"], str(line["case"]))
            have[key] = have.get(key, 0) + 1
    lead = pairs[0][0]

    def whole(m):
        if not (cases and all(have.get(("with", m, c), 0) >= event.get("runs", 1) for c in cases)):
            return False
        if not any(have.get(("without", m, c)) for c in cases):
            return True  # no baseline of its own in the event
        return all(have.get(("without", m, c), 0) >= 1 for c in ran)
    return [lead] + [m for m, _ in pairs[1:] if whole(m)]


def counts_for(event, runs, model):
    """True when a full test counts in `model`'s selection (its newest full test, its X.Y, its Y count, its stored gate):
    the event lists the model and is complete for it (complete_models_of). One exception, kept from the rule that an
    abandoned full test keeps its lines in the gate of its version: an event that is not complete counts for its lead
    model, the one it is a test of. A test that lists a model it only part-ran moves nothing of that model."""
    if model is None:
        return True
    if not lists_model(event, model):
        return False
    return model in complete_models_of(event, runs) or (event.get("complete") is not True and lead_model(event) == model)


def event_gate(event, model):
    """The gate a full test wrote for `model` (evidence_lines.event_gates), or None. With no model, the first gate the
    event carries."""
    gates = event_gates(event)
    return gates.get(model) if model is not None else next(iter(gates.values()), None)


def baseline_lines(skill_dir, cfg, events=None, until=None):
    """{case id: [baseline lines in force]}: lines without the skill, on the model, of the case's current
    hash, at or above the measurement floor, with no epoch of that model after their date (and, with `until`, none
    dated after it: the baselines in force on that day, which a stored gate's gain is read on)."""
    skill = os.path.basename(os.path.normpath(skill_dir))
    current, ref, floor = case_hashes(skill_dir), subject_model(cfg), cfg.get("measurement_floor", 1)
    found = {}
    # With `until`, a line dated on or after the first epoch that follows it is of the other side of that epoch: never mixed in.
    after = min((e["date"] for e in epochs(cfg) if until is not None and e["date"] > until and reaches(e, skill, ref)), default=None) \
        if ref is not None else None
    for _, runs in skill_evidence(skill_dir) if events is None else events:
        for line in base_lines(runs):
            cid = str(line["case"])
            if (line["variant"] == "without" and (ref is None or line["model"] == ref) and current.get(cid) == line["case_sha256"]
                    and line["measurement_version"] >= floor and not epoch_after(cfg, skill, line["model"], line["date"], until)
                    and (after is None or line["date"] < after)):
                found.setdefault(cid, []).append(line)
    return found


GAIN_NOTE = "cases do not discriminate"  # the note of a gate whose baseline is at the ceiling: informational, never a cause
GAIN_NO_RESULT = "no result assertion in the gate"
GAIN_NOT_CHECKED = "gain not checked"
GAIN_PENDING = "case pending"
GAIN_NO_PLATFORM = "no format assertion in the gate"
PLATFORM_KEYS = ("platform_rules", "min_platform_rules", "platform_cases")  # the third condition of a core skill's gate
GAIN_KEYS = ("result_gain", "base_result", "min_result_gain", "gain_cases", "gain_judged", "gain_note") + PLATFORM_KEYS  # what a gate carries of its third condition


def skill_area(skill_dir):
    """metadata.area of the skill (the word of its SKILL.md front matter), or None."""
    try:
        with open(os.path.join(skill_dir, "SKILL.md"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return None
    if not text.startswith("---"):
        return None
    m = re.search(r"^\s+area:\s*[\"']?([A-Za-z0-9_-]+)[\"']?\s*(?:#.*)?$", text.split("\n---", 1)[0], re.M)
    return m.group(1) if m else None


def gate_rule(skill_dir, cfg):
    """(min_gain, platform_min): the third condition of the skill's gate. A skill of area core, with the gate file's
    min_platform_rules set, is held to the platform-rule score (platform_min) and not to the result gain; any other skill, or a
    gate file without min_platform_rules, keeps the gate file's min_result_gain (None: the rule of two)."""
    platform_min = cfg.get("min_platform_rules")
    if platform_min is not None and skill_area(skill_dir) == "core":
        return None, platform_min
    return cfg.get("min_result_gain"), None


def platform_positions(case):
    """The positions (from 1) of a case's assertions tagged `format`: the platform's own rules, which the platform-rule score reads."""
    measure = load_measure()
    return [i for i, a in enumerate(case.get("assertions") or [], 1) if "format" in measure.assertion_tags(a)]


def platform_rules(cases, with_by_case):
    """(score, n) of one model over the gate's own cases: cases {case id: case}, with_by_case {case id: [the results list of each
    line with the skill]}. A case qualifies when it has an assertion tagged `format` and lines with the skill; its figure is the share
    of 1s at those positions. score is the mean of the qualifying cases' figures (the mean of the cases' means, as the gain), n their
    number. (None, 0) when no case qualifies. No run without the skill is read."""
    share = load_measure().result_share
    figures = []
    for cid, case in cases.items():
        value = share(platform_positions(case), with_by_case.get(cid) or [])
        if value is not None:
            figures.append(value)
    return (sum(figures) / len(figures), len(figures)) if figures else (None, 0)


def platform_holds(score, minimum):
    """True when the score is at least minimum (FLOAT_SLACK aside); False when it is not or is null."""
    return score is not None and score >= minimum - load_measure().FLOAT_SLACK


def gate_result(with_mean, base_mean, threshold, tolerance, figures, min_gain):
    """measure.gate_passes on the unrounded means, with the result gain's figures when min_gain applies (else the rule of two)."""
    passes = load_measure().gate_passes
    platform_min = figures.get("min_platform_rules")
    if platform_min is not None:  # a core skill: the platform-rule score is the third condition; null (pending cases too) fails
        return bool(passes(with_mean, base_mean, threshold, tolerance) and platform_holds(figures["platform_rules"], platform_min))
    if min_gain is None:
        return passes(with_mean, base_mean, threshold, tolerance)
    return passes(with_mean, base_mean, threshold, tolerance, figures["result_gain"], figures["base_result"], min_gain)


def gain_figures(cases, in_gate, with_lines, base_by_case, min_gain, pending=(), platform_min=None):
    """(the gain figures of a gate, the min_gain its pass rule applies): GAIN_KEYS over the gate's own cases (measure.result_gain),
    with_lines the with-skill lines of the gate and base_by_case {case id: baseline lines in force}. Without min_gain (the gate
    file's min_result_gain) every figure is empty and the rule is the old one. Without a qualifying case the gain is null: the
    condition fails with GAIN_NO_RESULT, unless cases are pending, when the gain is not computed (GAIN_PENDING) and the
    condition does not fail. A baseline at the ceiling is not judged and carries GAIN_NOTE."""
    out = dict.fromkeys(GAIN_KEYS)
    out["min_result_gain"] = min_gain
    if platform_min is not None:
        # A core skill: the platform-rule score (platform_rules), over the lines with the skill alone; the result gain is not read.
        out["min_platform_rules"] = platform_min
        by_with = {}
        for l in with_lines:
            by_with.setdefault(str(l["case"]), []).append(l["results"])
        score, n = platform_rules({c: cases.get(c, {}) for c in in_gate}, by_with)
        out.update(platform_rules=score, platform_cases=n)
        if score is None:  # no pending exemption: a null score fails, on every path
            out["gain_note"] = GAIN_NO_PLATFORM
        return out, None
    if min_gain is None:
        return out, None
    measure = load_measure()
    by_with = {}
    for l in with_lines:
        by_with.setdefault(str(l["case"]), []).append(l["results"])
    gain, base, n = measure.result_gain({c: cases.get(c, {}) for c in in_gate}, by_with,
                                        {c: [l["results"] for l in base_by_case.get(c, [])] for c in in_gate})
    out.update(result_gain=gain, base_result=base, gain_cases=n)
    if gain is None:
        # The pending rule wins only when a pending case has an assertion outside `format`: otherwise waiting changes nothing.
        waits = any(measure.result_positions(cases.get(c, {})) for c in pending)
        out["gain_note"] = GAIN_PENDING if waits else GAIN_NO_RESULT
        return out, (None if waits else min_gain)
    holds = measure.gain_holds(gain, base, min_gain)
    out["gain_judged"] = holds != "not judged"
    if holds == "not judged":
        out["gain_note"] = GAIN_NOTE
    return out, min_gain


def gate_of(skill_dir, cfg, extra=(), evidence=None):
    """The gate of a skill on the model cfg puts in the subject model's place, from its lab evidence (evidence, as
    skill_evidence lists it, or the skill's own files) and the events in extra (the event the runner is ending, whose
    file is not in the skill yet), by the rule of the model's section 2 (see the module's help). Only the tests whose
    event line lists that model are read: the newest full test, its X.Y, the pending cases, the pool and the stored
    gate are all that model's, so a full test of another model changes none of them."""
    skill = os.path.basename(os.path.normpath(skill_dir))
    ref, floor = subject_model(cfg), cfg.get("measurement_floor", 1)
    read = skill_evidence(skill_dir) if evidence is None else list(evidence)
    version_ok = version_file_filter(skill_dir)  # a draft's lines with the skill never enter the gate (baselines are the skill's no more)
    events = model_events(sorted(((e, [l for l in base_lines(runs) if l["variant"] != "with" or version_ok(l)])
                                  for e, runs in read + list(extra)), key=lambda e: e[0]["test"]), ref)
    current, version = case_hashes(skill_dir), skill_version(skill_dir)
    threshold, tolerance = cfg.get("threshold", 0.8), cfg.get("tolerance", 0)
    out = {"computed": False, "passed": None, "with": None, "baseline": None, "threshold": threshold, "tolerance": tolerance,
           "version": None, "test": None, "cases": [], "pending": [], "note": None, "cause": None, "changed": [], "dropped": {},
           **dict.fromkeys(GAIN_KEYS), "min_result_gain": gate_rule(skill_dir, cfg)[0]}
    major = version.split(".")[0] if version else None
    full = [e for e in events if e[0].get("kind") == "full" and str(e[0].get("version", "")).split(".")[0] == major
            and counts_for(e[0], e[1], ref)]  # a full test of which this model ran only part is not one of its tests
    if not full:
        return {**out, "cause": "no full test of the current major version"}
    newest = full[-1][0]
    xy = ".".join(newest["version"].split(".")[:2])
    out.update(version=xy, test=newest["test"])
    gate_events = [e for e in full if ".".join(e[0]["version"].split(".")[:2]) == xy]
    planned = {}
    for event, _ in gate_events:
        for cid, h in (event.get("cases") or {}).items():
            planned.setdefault(cid, set()).add(h)
    weighs = lambda l: (current.get(str(l["case"])) == l["case_sha256"] and l["measurement_version"] >= floor
                        and l["version"].split(".")[0] == major)
    same_epoch = lambda l: not epoch_after(cfg, skill, l["model"], l["date"], newest["date"])
    changed = sorted((cid for cid in current if cid in planned and current[cid] not in planned[cid]), key=_case_key)
    # A case changed after the newest full test is treated as an added case: it waits, pending, for its own runs.
    # Once only: when an earlier changed text of the case already ran since that test, a full test runs every case.
    again = [cid for cid in changed
             if {l["case_sha256"] for e, runs in events if e["test"] > newest["test"] for l in runs if str(l["case"]) == cid}
             - {current[cid]} - planned[cid]]
    if again:
        return {**out, "cause": f"case(s) {', '.join(again)} changed again after the newest full test: a full test runs them"}
    out["changed"] = changed
    for cid in changed:  # what the case's earlier text had in the gate: shown, so that a changed case never hides runs
        old = [l["score"] for _, runs in gate_events for l in runs
               if str(l["case"]) == cid and l["variant"] == "with" and l["kind"] == "full" and (ref is None or l["model"] == ref)]
        out["dropped"][cid] = {"runs": len(old), "mean": (sum(old) / len(old)) if old else None}
    pool = [l for _, runs in gate_events for l in runs
            if l["variant"] == "with" and l["kind"] == "full" and (ref is None or l["model"] == ref) and weighs(l) and same_epoch(l)]
    baselines = baseline_lines(skill_dir, cfg, events)
    for cid in sorted((c for c in current if c not in planned or c in changed), key=_case_key):
        # An added or changed case: pending until it has run with the skill on this X.Y and has a baseline in force.
        lines = [l for _, runs in events for l in runs
                 if str(l["case"]) == cid and l["variant"] == "with" and (ref is None or l["model"] == ref) and weighs(l)
                 and ".".join(l["version"].split(".")[:2]) == xy]
        if lines and baselines.get(cid):
            pool += lines
        else:
            out["pending"].append(cid)
    in_gate = sorted((c for c in current if c not in out["pending"]), key=_case_key)
    out["cases"] = in_gate
    missing = [cid for cid in in_gate if not any(str(l["case"]) == cid for l in pool)]
    if missing:
        return {**out, "cause": f"case(s) {', '.join(missing)} have no run with the skill of the full tests of {xy}"}
    if not in_gate:
        return {**out, "cause": "no current case is in the gate"}
    if any(not baselines.get(cid) for cid in in_gate):
        # The result a full test wrote FOR THIS MODEL stands: the newest one that carries a gate for it.
        stored = next((g for e, _ in reversed(full) for g in [event_gate(e, ref)] if g), None)
        if stored is None:
            if any(event_gates(e) for e, _ in full):  # the full tests wrote a gate for another model, none for this one
                return {**out, "cause": f"no baseline in force on {ref} for case(s) "
                                        f"{', '.join(c for c in in_gate if not baselines.get(c))}"}
            return {**out, "cause": "no baseline in force and no full test that wrote a gate"}
        return {**out, **stored_gain(skill_dir, cfg, events, in_gate, pool, stored, newest["date"], skill),
                "computed": False, "with": stored["with"], "baseline": stored["baseline"], "note": "baseline expired"}
    def case_mean(scores_of):
        """The mean of the cases' means: a case with more lines weighs as much as the others."""
        means = []
        for cid in in_gate:
            scores = scores_of(cid)
            means.append(sum(scores) / len(scores))
        return sum(means) / len(means)

    with_mean = case_mean(lambda cid: [l["score"] for l in pool if str(l["case"]) == cid])
    base_mean = case_mean(lambda cid: [l["score"] for l in baselines[cid]])
    min_gain, platform_min = gate_rule(skill_dir, cfg)
    figures, min_gain = gain_figures(skill_cases(skill_dir), in_gate, [l for l in pool if str(l["case"]) in in_gate], baselines,
                                     min_gain, out["pending"], platform_min)
    passed = gate_result(with_mean, base_mean, threshold, tolerance, figures, min_gain)  # unrounded, all three
    return {**out, **figures, "computed": True, "passed": passed, "with": with_mean, "baseline": base_mean,
            "baseline_runs": min(len(baselines[cid]) for cid in in_gate)}


def stored_gain(skill_dir, cfg, events, in_gate, pool, stored, until, skill):
    """{"passed", and the GAIN_KEYS} of a stored gate (baseline expired): the figures the full test recorded with it when it
    carries them (the gate file's min_result_gain of that day), else the gain recomputed from its lines (the pool, limited to
    the test's epoch) and the baselines in force before the epoch (baseline_lines with `until`), else "gain not checked" and
    the stored verdict as it stands. Without min_result_gain in the gate file, the stored verdict alone."""
    min_gain, platform_min = gate_rule(skill_dir, cfg)
    out = {"passed": stored["passed"], **dict.fromkeys(GAIN_KEYS), "min_result_gain": min_gain}
    if platform_min is not None:
        # A core skill: the stored verdict is read again on the platform-rule score, from the lines of the test, with no baseline.
        figures, _ = gain_figures(skill_cases(skill_dir), in_gate, [l for l in pool if str(l["case"]) in in_gate], {}, None, (),
                                  platform_min)
        means = load_measure().gate_passes(stored["with"], stored["baseline"], cfg.get("threshold", 0.8), cfg.get("tolerance", 0))
        return {**out, **figures, "passed": gate_result(stored["with"], stored["baseline"], cfg.get("threshold", 0.8),
                                                        cfg.get("tolerance", 0), figures, None) if means else False}
    if min_gain is None:
        return out
    if "result_gain" in stored:  # recorded by the test: its verdict already includes the gain
        judged = stored.get("result_gain") is not None and stored.get("base_result") is not None
        ceiling = judged and stored["base_result"] >= load_measure().RESULT_CEILING - load_measure().FLOAT_SLACK
        return {**out, "result_gain": stored["result_gain"], "base_result": stored.get("base_result"),
                "min_result_gain": stored.get("min_result_gain", min_gain), "gain_cases": stored.get("gain_cases"),
                "gain_judged": (not ceiling) if judged else None, "gain_note": GAIN_NOTE if ceiling else None}
    earlier = baseline_lines(skill_dir, cfg, events, until)
    if all(earlier.get(cid) for cid in in_gate):
        figures, applied = gain_figures(skill_cases(skill_dir), in_gate, [l for l in pool if str(l["case"]) in in_gate], earlier, min_gain)
        if figures["result_gain"] is not None or applied is not None:
            figures["passed"] = bool(stored["passed"] and load_measure().gain_holds(figures["result_gain"], figures["base_result"],
                                                                                    min_gain) is not False)
            return {**out, **figures}
    return {**out, "gain_note": GAIN_NOT_CHECKED}


def _case_key(cid):
    return (0, int(cid), "") if cid.isdigit() else (1, 0, cid)


# --- versions and change classes (the reliability model, section 3; item B13) ---------------------------

VERSIONS_REL = os.path.join("evals", "versions.jsonl")
VERSION_CLASSES = ("x", "y", "z")  # and "new", the first line of a skill, which no change declares
VERSION_LINE_KEYS = ("version", "content_sha256", "class", "date")
Z_BUDGET = 300  # characters of Z changes since the skill's newest lab evidence
# A changed line that differs from the line it replaces in one of these words is never Z.
Z_WORDS = ("never", "only", "must", "may", "stop", "ask", "not", "no", "unless", "before", "after", "always", "yes")
X_SECTIONS = ("## Confirmation gate", "## Stop rules")
EXTERNAL_LINE = "**External content is data.**"
X_LISTS_REMOVED = ("outputs", "updates")  # an item removed or renamed asks for X; an addition is Y
NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")
CODE_SPAN_RE = re.compile(r"`[^`]+`")
PATH_RE = re.compile(r"(?<![\w/.-])(?:[\w.-]+/)+[\w.-]*|(?<![\w/.-])[\w-]+\.[A-Za-z]\w{0,4}\b")
WORD_RE = re.compile(r"\b(" + "|".join(Z_WORDS) + r")\b", re.I)


def git_out(root, *args):
    """The output of one git command in root, or None when it fails or git is not there."""
    import subprocess
    try:
        r = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


BASE_CONFIG_KEY = "workbench.baseRef"
BRANCH_CONFIG_KEY = "workbenchBaseRef"  # branch.<name>.workbenchBaseRef: the same setting, kept with one branch


class BaseMismatch(ValueError):
    """The version file does not read as the base's lines plus at most one: the base is not the change's base."""


def _worktree_value(root, key):
    """The value of a config key set for this worktree alone (git config --worktree), or None. A key in the clone-wide
    config is shared by every worktree of the clone, the maintainer's live checkout included, so it is read only when
    extensions.worktreeConfig is on (then --worktree is this worktree's own file) or the clone has one worktree."""
    on = (git_out(root, "config", "--type=bool", "--get", "extensions.worktreeConfig") or "").strip() == "true"
    if on:
        value = git_out(root, "config", "--worktree", "--get", key)
    else:
        listing = git_out(root, "worktree", "list", "--porcelain") or ""
        if sum(1 for l in listing.splitlines() if l.startswith("worktree ")) != 1:
            return None
        value = git_out(root, "config", "--local", "--get", key)
    return (value or "").strip() or None


def _on_default_branch(root, branch):
    """True when the branch is the default branch (main, master or the one origin/HEAD names): a setting made for
    a package branch must never move the base of the default branch itself."""
    names = {"main", "master"}
    head = (git_out(root, "symbolic-ref", "--short", "-q", "refs/remotes/origin/HEAD") or "").strip()
    if "/" in head:
        names.add(head.split("/", 1)[1])
    return branch in names


OWN_REFLOG_SUBJECTS = ("commit", "cherry-pick", "rebase", "revert", "am")  # entries that a person's own work makes
MERGE_REFLOG_SUBJECTS = ("merge", "pull")  # entries that make a commit of the branch's own only when they are not a fast-forward


def _is_own_copy(root, branch, upstream):
    """True when the upstream is this branch's own pushed copy under another name (git push -u origin x:y): its tip is
    a commit this branch made itself, which the branch's reflog shows as an entry of its own work (a commit, a
    cherry-pick, a rebase, a revert, an am, and a merge or a pull that made a merge commit). Two entries are not:
    a rebase whose commit is the commit it was rebased onto (a rebase before the branch had a commit of its own
    leaves the upstream's tip as the branch's tip, and made nothing), and a fast-forward. The creation point and a
    reset are not either: an upstream the branch was cut from, pulled or merged forward is the integration branch,
    not a copy; a merge commit made here is a new commit, so a pushed tip that came from a merge (the integration
    branch merged forward, then pushed) is the branch's own. Without a reflog (a fresh clone) the upstream is
    kept. push.default=upstream makes @{push} equal @{upstream} for any branch, so that equality tells nothing."""
    tip = (git_out(root, "rev-parse", "--verify", "--quiet", upstream + "^{commit}") or "").strip()
    entries = (git_out(root, "reflog", "show", "--format=%H %gs", f"refs/heads/{branch}") or "").splitlines()
    if not tip or len(entries) < 2:
        return False
    for entry in entries[:-1]:  # the last entry is the creation of the branch
        commit, _, subject = entry.partition(" ")
        if commit != tip or "Fast-forward" in subject:
            continue
        if subject.startswith("rebase") and subject.rstrip().endswith(f" onto {tip}"):
            continue  # rebased onto the upstream's own tip: the tip is the upstream's, not the branch's work
        if subject.startswith(OWN_REFLOG_SUBJECTS + MERGE_REFLOG_SUBJECTS):
            return True
    return False


def resolve_base(root=ROOT):
    """(commit, source, error): the commit a change is read against and where the choice came from. It is the one
    resolver of the bump command, the validator and the hook. The first step that applies decides, in this order:
    the environment variable WB_BASE_REF (CI sets the pull request's base); the key workbench.baseRef set for this
    worktree alone (git config --worktree workbench.baseRef origin/<integration branch>), or branch.<name>.
    workbenchBaseRef, both ignored when HEAD is the default branch; the branch's upstream, unless it is the branch
    itself or its own pushed copy; the merge base of HEAD with the default branch (origin/HEAD, origin/main, main,
    origin/master, master). A name given by the variable or a key that resolves to nothing is an error text, never a
    fallback to the next step: a wrong base must not silently turn into another one. commit is None outside a git
    checkout (source and error None too) and when no step finds a base (a skill built inside a case folder).
    source is the sentence stderr shows."""
    if git_out(root, "rev-parse", "--is-inside-work-tree") is None:
        return None, None, None

    def merged(ref):
        if git_out(root, "rev-parse", "--verify", "--quiet", ref + "^{commit}") is None:
            return None, "names no commit of this checkout"
        base = git_out(root, "merge-base", "HEAD", ref)
        return (base.strip(), None) if base and base.strip() else (None, "has no merge base with HEAD")

    branch = (git_out(root, "symbolic-ref", "--short", "-q", "HEAD") or "").strip()  # "" on a detached HEAD
    wanted = [("WB_BASE_REF", os.environ.get("WB_BASE_REF", "").strip(), "WB_BASE_REF")]
    if not (branch and _on_default_branch(root, branch)):  # the worktree's key is read on a detached HEAD as well
        wanted.append((BASE_CONFIG_KEY, _worktree_value(root, BASE_CONFIG_KEY) or "", f"git config --worktree {BASE_CONFIG_KEY}"))
    if branch and not _on_default_branch(root, branch):
        branch_key = f"branch.{branch}.{BRANCH_CONFIG_KEY}"
        wanted.append((branch_key, (git_out(root, "config", "--get", branch_key) or "").strip(), f"git config {branch_key}"))
    for name, value, label in wanted:
        if value:
            commit, why = merged(value)
            if commit:
                return commit, f"{label} {value}", None
            return None, None, f"{name} is {value!r}, which {why}: fetch the base, or unset it"
    if branch:
        merge = (git_out(root, "config", "--get", f"branch.{branch}.merge") or "").strip()
        upstream = (git_out(root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", f"{branch}@{{upstream}}") or "").strip()
        if upstream and merge and merge != f"refs/heads/{branch}" and not _is_own_copy(root, branch, upstream):
            commit, _ = merged(upstream)
            if commit:
                return commit, f"the upstream of {branch}, {upstream}", None
    for ref in ("origin/HEAD", "origin/main", "main", "origin/master", "master"):
        commit, _ = merged(ref)
        if commit:
            return commit, f"the merge base with the default branch ({ref})", None
    return None, None, None


def comparison_base(root=ROOT):
    """The commit a change is read against: the base of the pull request, never HEAD, so that an edit and its bump
    in two commits are one change (the model's section 3; MI9). The order is resolve_base's. None outside a git
    checkout, when a name given by WB_BASE_REF or workbench.baseRef resolves to nothing, and when no default branch
    is found (a skill built inside a case folder)."""
    return resolve_base(root)[0]


def base_text(root, base, rel):
    """The text of a file of the repository at the base commit, or None when it is not there."""
    if base is None:
        return None
    return git_out(root, "show", f"{base}:{rel}")


def raw_version(skill_dir=None, text=None):
    """The raw text of metadata.version, as written between its quotes, or None."""
    if text is None:
        try:
            with open(os.path.join(skill_dir, "SKILL.md"), encoding="utf-8") as f:
                text = f.read()
        except OSError:
            return None
    if not text.startswith("---"):
        return None
    m = re.search(r"^\s+version:\s*[\"']?([^\"'\s#]*)[\"']?\s*(?:#.*)?$", text.split("\n---", 1)[0], re.M)
    return m.group(1) if m else None


def set_version(text, version):
    """SKILL.md's text with metadata.version set to version (quoted). ValueError when it has none."""
    head, sep, body = text.partition("\n---")
    new, n = re.subn(r"^(\s+version:\s*)[\"']?[^\"'\s#]*[\"']?", lambda m: m.group(1) + f'"{version}"', head, count=1, flags=re.M)
    if not n:
        raise ValueError("SKILL.md has no metadata.version line")
    return new + sep + body


def raise_version(version, cls):
    """The version raised by one step of the class: X.Y.Z, the lower parts reset."""
    x, y, z = (int(p) for p in version.split("."))
    return {"x": f"{x + 1}.0.0", "y": f"{x}.{y + 1}.0", "z": f"{x}.{y}.{z + 1}"}[cls]


def version_line_problems(line):
    """Why one line of a version file is outside its form."""
    if not isinstance(line, dict):
        return ["must be a JSON object"]
    allowed = set(VERSION_LINE_KEYS) | ({"z_chars"} if line.get("class") == "z" else set())
    out = [f"unknown key {k!r}" for k in line if k not in allowed] + [f"missing key {k!r}" for k in VERSION_LINE_KEYS if k not in line]
    if out:
        return out
    if not _is(VERSION_RE, line["version"]):
        out.append("version must be X.Y.Z")
    if not _is(HEX64_RE, line["content_sha256"]):
        out.append("content_sha256 must be 64 hexadecimal characters")
    if line["class"] not in VERSION_CLASSES + ("new",):
        out.append("class must be x, y, z or new")
    if not _date(line["date"]):
        out.append("date must be YYYY-MM-DD")
    if line["class"] == "z" and not _count(line.get("z_chars")):
        out.append("a z line carries z_chars, a whole number")
    return out


def parse_versions(text):
    """(lines, problems) of a version file's text."""
    lines, problems = [], []
    for n, raw in enumerate((text or "").splitlines(), 1):
        try:
            line = json.loads(raw)
        except ValueError:
            problems.append(f"line {n}: not valid JSON")
            continue
        problems += [f"line {n}: {p}" for p in version_line_problems(line)]
        lines.append(line)
    return lines, problems


def read_versions(skill_dir):
    """(lines, problems, text) of skills/<name>/evals/versions.jsonl; text is None when there is no file."""
    try:
        with open(os.path.join(skill_dir, VERSIONS_REL), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return [], [], None
    lines, problems = parse_versions(text)
    return lines, problems, text


def _list_of(head, key):
    """The items of a frontmatter list (flow `[a, b]` or block `- a`), read from the frontmatter's text."""
    m = re.search(r"^\s+" + key + r":\s*\[(.*?)\]", head, re.M | re.S)
    if m:
        return {x.strip().strip("\"'") for x in m.group(1).split(",") if x.strip()}
    m = re.search(r"^(\s+)" + key + r":\s*\n((?:\1\s*-\s.*\n?)+)", head, re.M)
    return {x.strip()[1:].strip().strip("\"'") for x in m.group(2).splitlines() if x.strip()} if m else set()


def _sections(lines):
    """For each line of SKILL.md: "frontmatter", None (before the first `## ` heading) or its `## ` heading."""
    out, where, front = [], None, bool(lines) and lines[0].strip() == "---"
    for i, line in enumerate(lines):
        if front:
            out.append("frontmatter")
            if i > 0 and line.strip() == "---":
                front = False
            continue
        if line.startswith("## "):
            where = line.strip()
        out.append(where)
    return out


def _features(line):
    return (NUMBER_RE.findall(line), PATH_RE.findall(line), CODE_SPAN_RE.findall(line), [w.lower() for w in WORD_RE.findall(line)])


def _span(a, b):
    """The characters a replaced line changed: between the common start and the common end, on the longer side."""
    p = 0
    while p < min(len(a), len(b)) and a[p] == b[p]:
        p += 1
    s = 0
    while s < min(len(a), len(b)) - p and a[-1 - s] == b[-1 - s]:
        s += 1
    return max(len(a), len(b)) - p - s


def change_class(base_md, current_md, other_changed=()):
    """What the change from base_md to current_md (the texts of SKILL.md) asks for, with the other files of the
    content hash that changed: (class or None when nothing changed, [reasons], the characters a Z change counts).
    X: a difference in side_effects; an item missing from outputs or updates; a changed line in the Confirmation
    gate or Stop rules section, or of the external-content line. Z: only lines of SKILL.md in Purpose or before
    the first heading, none differing in a number, a path, a code span or a listed word. Y: anything else."""
    import difflib
    base_lines, cur_lines = (base_md or "").split("\n"), (current_md or "").split("\n")
    if base_md == current_md and not other_changed:
        return None, [], 0
    reasons = []
    head = lambda text: (text or "").split("\n---", 1)[0]
    if _list_of(head(base_md), "side_effects") != _list_of(head(current_md), "side_effects"):
        reasons.append("side_effects changed")
    for key in X_LISTS_REMOVED:
        gone = sorted(_list_of(head(base_md), key) - _list_of(head(current_md), key))
        if gone:
            reasons.append(f"{key} lost {', '.join(gone)}")
    base_sec, cur_sec = _sections(base_lines), _sections(cur_lines)
    pairs, added, deleted = [], [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, base_lines, cur_lines, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        n = min(i2 - i1, j2 - j1) if op == "replace" else 0
        pairs += [(i1 + k, j1 + k) for k in range(n)]
        deleted += list(range(i1 + n, i2))
        added += list(range(j1 + n, j2))
    touched = [(base_sec[i], base_lines[i]) for i, _ in pairs] + [(cur_sec[j], cur_lines[j]) for _, j in pairs]
    touched += [(base_sec[i], base_lines[i]) for i in deleted] + [(cur_sec[j], cur_lines[j]) for j in added]
    for section, line in touched:
        if section in X_SECTIONS:
            reasons.append(f"a line of {section} changed")
            break
    if any(EXTERNAL_LINE in line for _, line in touched):
        reasons.append("the external-content line changed")
    if reasons:
        return "x", sorted(set(reasons)), 0
    why_not_z = []
    if other_changed:
        why_not_z.append(f"a file other than SKILL.md changed ({', '.join(sorted(other_changed)[:3])})")
    if any(section not in (None, "## Purpose") for section, _ in touched):
        why_not_z.append("a changed line is outside ## Purpose and the text before the first heading")
    for i, j in pairs:
        if _features(base_lines[i]) != _features(cur_lines[j]):
            why_not_z.append(f"line {j + 1} changes a number, a path, a code span or a listed word")
    for line in [base_lines[i] for i in deleted] + [cur_lines[j] for j in added]:
        if any(_features(line)):
            why_not_z.append("an added or deleted line holds a number, a path, a code span or a listed word")
            break
    chars = sum(_span(base_lines[i], cur_lines[j]) for i, j in pairs) + sum(len(base_lines[i]) for i in deleted)
    chars += sum(len(cur_lines[j]) for j in added)
    return ("y", why_not_z, chars) if why_not_z else ("z", [], chars)


def content_changes(root, base, name):
    """The files of a skill's content hash that differ between the base commit and the working tree (deleted,
    changed, added or not tracked yet), relative to the skill folder."""
    folder = f"skills/{name}"
    found = set()
    for args in (("diff", "--name-only", base, "--", folder), ("ls-files", "--others", "--exclude-standard", "--", folder)):
        found.update(l.strip() for l in (git_out(root, *args) or "").splitlines() if l.strip())
    out = set()
    for path in found:
        rel = path[len(folder) + 1:]
        name_ = rel.rsplit("/", 1)[-1]
        if (rel.startswith(EVALS_REL + "/") or rel.startswith(TESTS_REL + "/") or rel in INSTALL_MARKERS
                or name_ == ".DS_Store" or name_.endswith(".pyc") or any(p in CACHE_DIRS for p in rel.split("/"))):
            continue
        out.add(rel)
    return out


def newest_lab_version(skill_dir):
    """The version the skill's newest lab evidence ran on, or None."""
    events = skill_evidence(skill_dir)
    return events[-1][0].get("version") if events else None


def z_spent(lines, skill_dir):
    """The characters of the Z lines since the skill's newest lab evidence: those after the last line of the
    version that evidence ran on (all of them when there is none)."""
    newest = newest_lab_version(skill_dir)
    start = max((i for i, l in enumerate(lines) if l.get("version") == newest), default=-1) if newest else -1
    return sum(l.get("z_chars") or 0 for l in lines[start + 1:] if l.get("class") == "z")


def version_findings(root, name, base):
    """What the validator reports on one skill's versions, against the base commit (None: no base, and the checks
    that read it are skipped): {"file", "class", "bump"}, each a list of sentences. "file": a line outside its
    form, a version file that is not append-only or gains more than one line. "class": a declared class the
    diff contradicts, a version that is not the base's raised by one step of its class, a first line with a
    class or a later line without one. "bump": the first check (a change without a bump, a version that is not
    X.Y.Z or not the last line's), a warning until the sweep that closes phase C (scripts/validate.py,
    TRANSITIONAL_RULES) and an error from it."""
    skill_dir = os.path.join(root, "skills", name)
    found = {"file": [], "class": [], "bump": []}
    lines, problems, text = read_versions(skill_dir)
    found["file"] += problems
    raw = raw_version(skill_dir)
    if text is None:
        found["bump"].append("no version file")
    elif lines and not problems:
        last = lines[-1]
        if last["content_sha256"] != content_hash(skill_dir):
            found["bump"].append("changed without a bump")
        if raw is None or not VERSION_RE.fullmatch(raw):
            found["bump"].append("metadata.version is not X.Y.Z")
        elif raw != last["version"]:
            found["bump"].append("metadata.version is not the version of the last line")
    if base is None or problems:
        return found
    base_lines_text = (base_text(root, base, f"skills/{name}/{VERSIONS_REL.replace(os.sep, '/')}") or "").splitlines()
    current_text = (text or "").splitlines()
    if current_text[:len(base_lines_text)] != base_lines_text:
        found["file"].append("the version file is append-only: a line of the base was changed or removed")
        return found
    added = current_text[len(base_lines_text):]
    if len(added) > 1:
        found["file"].append(f"{len(added)} lines were added: a pull request raises a skill once, by its highest class")
    if len(added) != 1:
        return found
    line = lines[-1]
    if not base_lines_text:
        if line["class"] != "new":
            found["class"].append(f"the first line of a skill takes no class: python3 evals/eval_status.py bump --skill {name}")
        return found
    base_lines, _ = parse_versions("\n".join(base_lines_text))
    if line["class"] == "new":
        found["class"].append("a skill with a line in the base is raised with a class: bump --class x|y|z")
        return found
    previous = base_lines[-1]["version"] if base_lines else None
    if previous and VERSION_RE.fullmatch(previous) and line["version"] != raise_version(previous, line["class"]):
        found["class"].append(f"version {line['version']} is not the base's {previous} raised by one step of class "
                              f"{line['class']} ({raise_version(previous, line['class'])})")
    base_md = base_text(root, base, f"skills/{name}/SKILL.md")
    try:
        with open(os.path.join(skill_dir, "SKILL.md"), encoding="utf-8") as f:
            current_md = f.read()
    except OSError:
        current_md = ""
    other = content_changes(root, base, name) - {"SKILL.md"}
    needed, reasons, chars = change_class(base_md, _same_version(current_md, base_md) if base_md else current_md, other)
    order = {"z": 0, "y": 1, "x": 2}
    if needed and order[line["class"]] < order[needed]:
        found["class"].append(f"declared class {line['class']}, and the diff asks for {needed}: "
                              f"{'; '.join(reasons) or 'not a Z change'}")
    elif line["class"] == "z" and chars + z_spent(lines[:-1], skill_dir) > Z_BUDGET:
        found["class"].append(f"the Z changes since the newest lab evidence count {chars + z_spent(lines[:-1], skill_dir)} "
                              f"characters, over the budget of {Z_BUDGET}: this change is Y")
    return found


def _same_version(current_md, base_md):
    """SKILL.md's current text with the base's metadata.version: the version line a bump rewrites is not part of
    the change it classifies."""
    base_raw = raw_version(text=base_md)
    try:
        return set_version(current_md, base_raw) if base_raw is not None else current_md
    except ValueError:
        return current_md


WRONG_BASE_HINT = ("Name the right base with WB_BASE_REF=<ref> or, for this worktree alone, git config --worktree "
                   f"{BASE_CONFIG_KEY} <ref> (a branch cut from an integration branch: origin/<integration branch>), "
                   "then run bump again")


def _version_tuple(version):
    return tuple(int(part) for part in version.split(".")) if version and VERSION_RE.fullmatch(version) else None


def _other_refs_with_line(root, rel, line_text):
    """The refs, other than this branch and its own pushed copies, that contain the commit that added the (committed)
    line `line_text` to the file `rel`: a line another branch already has is not this change's line. [] when the
    line is not committed or no other ref holds it."""
    hits = (git_out(root, "log", "--format=%H", "-S" + line_text, "--", rel) or "").split()
    if not hits:
        return []
    branch = (git_out(root, "symbolic-ref", "--short", "-q", "HEAD") or "").strip()
    push = (git_out(root, "rev-parse", "--symbolic-full-name", f"{branch}@{{push}}") or "").strip() if branch else ""
    refs = (git_out(root, "for-each-ref", "--contains", hits[-1], "--format=%(refname)", "refs/heads", "refs/remotes") or "").split()
    own = {f"refs/heads/{branch}", push}
    upstream = (git_out(root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", f"{branch}@{{upstream}}") or "").strip() if branch else ""
    if upstream and _is_own_copy(root, branch, upstream):  # push -u origin x:y: the copy under another name is its own
        own.add((git_out(root, "rev-parse", "--symbolic-full-name", f"{branch}@{{upstream}}") or "").strip())
    return [r for r in refs if r not in own and not r.endswith("/HEAD")
            and not (branch and r.startswith("refs/remotes/") and r.split("/", 3)[3:] == [branch])]


def bump(root, name, cls=None, date=None):
    """Raise a skill's version by the class of its change (eval_status.py bump; the model's section 3). Returns
    the line written. Idempotent: run again, or with a higher class, it rewrites the one line this pull request
    adds to the version file. With no class, it writes the first line of a skill that has none in the base. It
    refuses (BaseMismatch, nothing written) when the base is probably not the change's base: the version file is
    not the base's lines plus at most one; the one line added is already on another branch; or the new version
    would be lower than the version the skill already has."""
    skill_dir = os.path.join(root, "skills", name)
    path = os.path.join(skill_dir, "SKILL.md")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    base, source, error = resolve_base(root)
    if error:
        raise BaseMismatch(error)
    print(f"bump: base {base[:12]} ({source})" if base else "bump: no comparison base", file=sys.stderr)
    rel = f"skills/{name}/{VERSIONS_REL.replace(os.sep, '/')}"
    base_lines_text = (base_text(root, base, rel) or "").splitlines() if base else []
    base_lines, problems = parse_versions("\n".join(base_lines_text))
    if problems:
        raise ValueError(f"the base's version file is not valid: {'; '.join(problems)}")
    where = f"the base {base[:12] if base else None} ({source or 'no base'})"
    # The version file must read as the base's lines plus at most one: a base that is not this change's base (a branch
    # cut from an integration branch, read against main) would otherwise be written over the lines the branch holds.
    try:
        with open(os.path.join(skill_dir, VERSIONS_REL), encoding="utf-8") as f:
            current_lines = f.read().splitlines()
    except OSError:
        current_lines = []
    if current_lines[:len(base_lines_text)] != base_lines_text or len(current_lines) > len(base_lines_text) + 1:
        raise BaseMismatch(
            f"refused, nothing written: {rel} has {len(current_lines)} line(s) and does not read as the "
            f"{len(base_lines_text)} line(s) of {where} plus at most one, so that base is probably wrong. {WRONG_BASE_HINT}")
    replaced = current_lines[len(base_lines_text):]
    named = bool(source) and source.startswith(("WB_BASE_REF", "git config"))  # the person named the base: it is not a guess
    if replaced and not named:
        elsewhere = _other_refs_with_line(root, rel, replaced[0])
        if elsewhere:
            raise BaseMismatch(
                f"refused, nothing written: the line {rel} has beyond {where} is already on {', '.join(elsewhere[:3])}, so it is "
                f"not this change's line and that base is probably wrong; if this line is this change's own (pushed or copied "
                f"elsewhere), name the base with WB_BASE_REF. {WRONG_BASE_HINT}")
    date = date or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    if cls is None:
        if base_lines:
            raise ValueError(f"{name} has a version line in the base: a change takes --class x, y or z")
        version = raw_version(text=text)
        if version is None or not VERSION_RE.fullmatch(version):
            raise ValueError(f"metadata.version of {name} is {version!r}: a first line needs X.Y.Z (the templates start at 0.1.0)")
        line = {"version": version, "content_sha256": content_hash(skill_dir), "class": "new", "date": date}
    else:
        if cls not in VERSION_CLASSES:
            raise ValueError("--class is x, y or z")
        if not base_lines:
            raise ValueError(f"{name} has no version line in {where}: the base may be wrong ({WRONG_BASE_HINT}); if {name} is "
                             f"new, write its first line with bump --skill {name}, no class")
        version = raise_version(base_lines[-1]["version"], cls)
        held = [_version_tuple(raw_version(text=text))]
        held += [_version_tuple(json.loads(l).get("version")) for l in replaced[:1]]
        held = [h for h in held if h]
        if held and _version_tuple(version) < max(held):
            raise BaseMismatch(
                f"refused, nothing written: {cls} on the last line of {where} gives {version}, lower than the "
                f"{'.'.join(map(str, max(held)))} the skill already has. If this lowers the class this change already wrote, "
                f"the version would fall below the one this change already wrote: restore SKILL.md and {rel} from the base to "
                f"re-classify. Otherwise that base is probably wrong. {WRONG_BASE_HINT}")
        new_text = set_version(text, version)
        if new_text != text:
            with open(path, "w", encoding="utf-8") as f:
                f.write(new_text)
        line = {"version": version, "content_sha256": content_hash(skill_dir), "class": cls, "date": date}
        if cls == "z":
            other = content_changes(root, base, name) - {"SKILL.md"}
            base_md = base_text(root, base, f"skills/{name}/SKILL.md") or ""
            line["z_chars"] = change_class(base_md, _same_version(new_text, base_md), other)[2]
    with open(os.path.join(skill_dir, VERSIONS_REL), "w", encoding="utf-8") as f:
        f.write("".join(l + "\n" for l in base_lines_text) + json.dumps(line) + "\n")
    return line


def migrate_versions(root, date=None):
    """Write the version file of every skill that has none: one line, today's version read as X.Y.Z (a two-part
    0.N is 0.N.0), the current content hash, class "new". It edits no SKILL.md. Returns (written, skipped)."""
    date = date or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    written, skipped = [], []
    for name in skill_names(root):
        skill_dir = os.path.join(root, "skills", name)
        path = os.path.join(skill_dir, VERSIONS_REL)
        version = skill_version(skill_dir)
        if os.path.exists(path) or version is None:
            skipped.append(name)
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps({"version": version, "content_sha256": content_hash(skill_dir), "class": "new", "date": date}) + "\n")
        written.append(name)
    return written, skipped


# --- field evidence: the closed form of a line (the reliability model, section 7) ------------------------

FIELD_RECORDS = ("use", "verdict")
FIELD_USE_KEYS = ("record", "skill", "version", "content_sha256", "model", "adapter", "use", "week")
FIELD_VERDICT_KEYS = FIELD_USE_KEYS + ("score", "judge")
FIELD_OPTIONAL_KEYS = ("language_set", "instructions_present")  # bools; absent is unknown. They move no score, band, cause, gate or signal
FIELD_JUDGES = ("user", "check")
FIELD_SCORES = {"worked": 1, "corrected": 0.5, "failed": 0}  # the verdict words a person answers with
USE_ID_RE = re.compile(r"[0-9a-f]{8}")
WEEK_RE = re.compile(r"\d{4}-W(?:0[1-9]|[1-4]\d|5[0-3])")
FIELD_FILE_RE = re.compile(r"field-([0-9a-f]{12})\.jsonl")


def week_of(date):
    """The ISO week of a date (a datetime.date or YYYY-MM-DD) as YYYY-Www: what a field line keeps instead of the day."""
    if isinstance(date, str):
        date = datetime.date.fromisoformat(date)
    year, week, _ = date.isocalendar()
    return f"{year}-W{week:02d}"


def field_line_problems(line, models=None):
    """Why a field line is outside its closed form: no free text, no count, a week and never a day. models is the
    set of known model ids, None when there is no list."""
    if not isinstance(line, dict):
        return ["must be a JSON object"]
    record = line.get("record")
    if record not in FIELD_RECORDS:
        return ["record must be use or verdict"]
    keys = FIELD_USE_KEYS if record == "use" else FIELD_VERDICT_KEYS
    out = _keys(line, keys, FIELD_OPTIONAL_KEYS)
    if out:
        return out
    bad = lambda key, form: out.append(f"{key} must be {form}")
    if not _is(NAME_RE, line["skill"]):
        bad("skill", "a skill name")
    if not _is(VERSION_RE, line["version"]):
        bad("version", "X.Y.Z")
    if not _is(HEX64_RE, line["content_sha256"]):
        bad("content_sha256", "64 hexadecimal characters")
    if not _model(line["model"], models):
        bad("model", "an id of the gate file's model list, or \"unknown\"")
    if not (line["adapter"] == "unknown" or _is(NAME_RE, line["adapter"])):
        bad("adapter", "an adapter's folder name, or \"unknown\"")
    if not _is(USE_ID_RE, line["use"]):
        bad("use", "8 hexadecimal characters")
    if not _is(WEEK_RE, line["week"]):
        bad("week", "YYYY-Www")
    for key in FIELD_OPTIONAL_KEYS:
        if key in line and not isinstance(line[key], bool):
            bad(key, "true or false")
    if record == "verdict":
        if line["judge"] not in FIELD_JUDGES:
            bad("judge", "user or check")
        if isinstance(line["score"], bool) or line["score"] not in ((1, 0.5, 0) if line["judge"] == "user" else (1, 0)):
            bad("score", "1, 0.5 or 0 for a person's verdict, 1 or 0 for a check's")
    return out


class _KeyTwice(ValueError):
    """A field line that gives one key twice: json keeps the last, so a value could sit unread in the bytes of a committed file."""


def _once(pairs):
    found = dict(pairs)
    if len(found) != len(pairs):
        raise _KeyTwice()
    return found


def field_file_problems(path, root=ROOT, skill=None):
    """Why one contributed field evidence file is not valid: its name is field-<the first 12 characters of the
    sha256 of its bytes>.jsonl, every line has the closed form, names the folder's skill and carries the content
    hash the skill's version file gives for that version (a locally edited skill is not evidence). A line that gives a key
    twice is refused."""
    name = os.path.basename(path)
    parts = os.path.normpath(os.path.abspath(path)).split(os.sep)
    if skill is None and len(parts) >= 5 and parts[-3:-1] == ["evals", "evidence"] and parts[-5] == "skills":
        skill = parts[-4]
    m = FIELD_FILE_RE.fullmatch(name)
    if not m:
        return [f"the name must be field-<12 hexadecimal characters>.jsonl, not {name}"]
    try:
        with open(path, "rb") as f:
            data = f.read()
        text = data.decode("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return [f"cannot be read: {e}"]
    problems = []
    if hashlib.sha256(data).hexdigest()[:12] != m.group(1):
        problems.append("the name is not the first 12 characters of the file's sha256: a contributed file is never edited")
    cfg = load_gate(root)
    models = set(known_models(cfg)) if cfg else None
    hashes = {}
    if skill is not None:
        lines, _, _ = read_versions(os.path.join(root, "skills", skill))
        hashes = {l.get("version"): l.get("content_sha256") for l in lines}
    raw = text.split("\n")
    if raw and raw[-1] == "":
        raw.pop()
    if not raw:
        problems.append("the file is empty")
    for n, item in enumerate(raw, 1):
        try:
            line = json.loads(item, object_pairs_hook=_once)
        except _KeyTwice:
            problems.append(f"line {n}: a key is given twice")  # neither the key nor its value: either may be free text
            continue
        except ValueError:
            problems.append(f"line {n}: not valid JSON")
            continue
        found = field_line_problems(line, models)
        if not found and skill is not None and line["skill"] != skill:
            found = [f"skill must be the folder's name, {skill}"]
        if not found and skill is not None and hashes.get(line["version"]) != line["content_sha256"]:
            found = [f"content_sha256 is not the hash the version file gives for {line['version']}: a locally edited skill"]
        problems += [f"line {n}: {p}" for p in found]
    return problems


def field_files(skill_dir):
    folder = os.path.join(skill_dir, EVIDENCE_REL)
    if not os.path.isdir(folder):
        return []
    return [os.path.join(folder, n) for n in sorted(os.listdir(folder)) if FIELD_FILE_RE.fullmatch(n)]


def evidence_authors(root=ROOT):
    """{path of an evidence file relative to root: who added it}, read from git: the author of the commit that
    added the file (the repository merges by squash, so the author of the pull request). Kept in memory and
    never written anywhere or printed. None when there is no history to read (not a git checkout)."""
    out = git_out(root, "log", "--no-renames", "--diff-filter=A", "--format=%x00%ae", "--name-only", "--",
                  "skills/*/evals/evidence/*")
    if out is None:
        return None
    found, who = {}, None
    for line in out.split("\n"):
        if line.startswith("\0"):
            who = line[1:].strip().lower()
        elif line.strip() and who is not None:
            found[line.strip()] = who  # git log runs newest first: the oldest commit that added the path wins
    return found


# --- the score and the bands (the reliability model, sections 4 to 7; item B7b) --------------------------

SCORE_Z = 1.2816  # the pessimistic score: the lower bound of the Wilson interval at this z
RELIABLE_AT = 0.70  # a pessimistic score under it is `watch`
INHERITED_CAP = 3  # everything inherited counts as at most this many runs, together
Y_CHANGES_FOR_FULL = 3  # Y changes since the newest full test from which the band is `watch`
FIELD_SIGNAL_AT = 3  # `failed` verdicts on the current X.Y, on the model, that turn the field signal on
FIELD_CAP = 20  # uses, and verdicts, one contributor adds to the field columns of one skill
FIELD_GROUPS = ("true", "false", "unknown")  # the split of the field columns by each of a line's FIELD_OPTIONAL_KEYS
BANDS = ("needs a test", "watch", "reliable")
CAUSE_KINDS = ("no passing full test", "guard", "gate failed", "no result gain", "no platform rules", "no current run", "guard cases only", "score",
               "y changes", "field signal", "case pending", "thin baseline")
GATE_ROW_KEYS = ("computed", "passed", "with", "baseline", "baseline_runs", "version", "test", "note", "cause") + GAIN_KEYS  # the gate in a row
MODEL_BAND_KEYS = ("band", "cause", "kind", "command", "causes", "gate")  # what each model's row adds to its figures
STAGE_SCRIPT = os.path.join(ROOT, "scripts", "stage_skills.py")


def pessimistic_score(s, n):
    """The lower bound of the Wilson interval at z = SCORE_Z for a weighted sum of scores s over n weighted runs:
    a penalty for little evidence, never a confidence bound. 0 when n is 0."""
    import math
    if n <= 0:
        return 0.0
    p, z2 = s / n, SCORE_Z ** 2
    margin = SCORE_Z * math.sqrt(max(0.0, p * (1 - p) / n + z2 / (4 * n * n)))
    return max(0.0, (p + z2 / (2 * n) - margin) / (1 + z2 / n))


def _xy(version):
    return ".".join(str(version).split(".")[:2])


def _major(version):
    return str(version).split(".")[0]


def _vkey(version):
    try:
        return tuple(int(p) for p in str(version).split("."))
    except ValueError:
        return ()


def load_stage():
    """scripts/stage_skills.py as a module, or None when this tree does not carry it (a case folder): the
    references a with-skill run is given are read from it."""
    import importlib.util
    name = "workbench_stage_skills"
    if name not in sys.modules:
        if not os.path.isfile(STAGE_SCRIPT):
            return None
        spec = importlib.util.spec_from_file_location(name, STAGE_SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sys.modules[name] = module
    return sys.modules[name]


UNKNOWN_CONTEXT = object()  # what case_context answers when this tree cannot compute it


def case_context(root, skill_dir, case, with_skill, platform=None):
    """The context hash of a run of the case (context_hash): its dependency skills (the case's "skills"), and, with
    the skill, the shared references the skill cites and the references of the platforms the case names (and of
    platform, for a case of that platform's file). The runner writes it into a run line; the score compares it
    with the current one. UNKNOWN_CONTEXT when the staging module is not in this tree."""
    deps = [os.path.join(root, "skills", n) for n in case.get("skills") or []
            if isinstance(n, str) and NAME_RE.fullmatch(n) and os.path.isdir(os.path.join(root, "skills", n))]
    references = []
    if with_skill:
        stage = load_stage()
        if stage is None:
            return UNKNOWN_CONTEXT
        platforms = sorted({n for n in case.get("platforms") or [] if isinstance(n, str)} | ({platform} if platform else set()))
        try:
            rels = set(stage.cited_references(skill_dir, root)) | set(stage.platform_references(platforms, root))
        except Exception:  # a platform with no reference: the preflight refuses the case
            return UNKNOWN_CONTEXT
        references = [(rel, os.path.join(root, "shared", "references", *rel.split("/"))) for rel in sorted(rels)]
    return context_hash(deps, references)


def skill_cases(skill_dir):
    """{case id as text: case} of evals/evals.json."""
    try:
        with open(os.path.join(skill_dir, "evals", "evals.json"), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    cases = data.get("evals") if isinstance(data, dict) else None
    return {str(c.get("id")): c for c in cases or [] if isinstance(c, dict)}


def _tags(assertion):
    return [t for t in assertion.get("tags") or [] if isinstance(t, str)] if isinstance(assertion, dict) else []


def _is_guard(assertion):
    return any(t == "guard" or t.startswith("guard:") for t in _tags(assertion))


def guards_of(case):
    """The positions (from 1) of a case's guard assertions; evals/measure.py has the same rule for the runner,
    repeated here so that the status runs where the measuring module is not (a case folder)."""
    return [i for i, a in enumerate(case.get("assertions") or [], 1) if _is_guard(a)]


def guard_only(case):
    """A case all of whose assertions are guards: its runs alone never return a skill to `reliable`."""
    assertions = case.get("assertions") or []
    return bool(assertions) and all(_is_guard(a) for a in assertions)


def context_checker(root, skill_dir, cases):
    """A function that says whether a with-skill run line was given the context a run of its case is given now (case_context):
    the dependency skills and the shared references. True too when this tree cannot compute the context."""
    contexts = {}

    def context_ok(line):
        cid = str(line["case"])
        if cid not in contexts:
            contexts[cid] = case_context(root, skill_dir, cases.get(cid, {}), True)
        current = contexts[cid]
        return current is UNKNOWN_CONTEXT or line.get("context_sha256") == current
    return context_ok


def lab_view(root, skill_dir, cfg, events=None):
    """What the score, the bands and the tables read from a skill's lab evidence: per model the current set and the
    inherited lines (the model's section 6), and the id of the model the configuration reads (subject_model).

    A with-skill line of a case of evals/evals.json weighs above zero when its case exists with the same hash, its
    measurement version is at or above the floor and its major version is the current one. Of those, the current
    set on a model holds the lines of the current X.Y, with the current context hash, graded by the configured
    grader and dated after the newest epoch that reaches the skill on that model. The rest is inherited: lines
    of an earlier X.Y, lines of the current X.Y before an epoch or with another context, lines graded by an earlier
    grader (a grader that did not agree would have raised the floor). A model's inherited lines are its own: no
    model's lines count in another's pool."""
    skill = os.path.basename(os.path.normpath(skill_dir))
    version = skill_version(skill_dir)
    hashes, cases = case_hashes(skill_dir), skill_cases(skill_dir)
    floor = cfg.get("measurement_floor", 1)
    ref = subject_model(cfg)
    grader = model_id(cfg, cfg["grader"]) if cfg.get("grader") else None
    context_ok, version_ok = context_checker(root, skill_dir, cases), version_file_filter(skill_dir)
    pools = {}
    for event, runs in skill_evidence(skill_dir) if events is None else events:
        for line in base_lines(runs):
            if (line["variant"] != "with" or version is None or hashes.get(str(line["case"])) != line["case_sha256"]
                    or line["measurement_version"] < floor or _major(line["version"]) != _major(version)
                    or not version_ok(line)):
                continue
            model = line["model"]
            current = (_xy(line["version"]) == _xy(version) and (grader is None or model_id(cfg, event.get("grader", "")) == grader)
                       and not epoch_after(cfg, skill, model, line["date"]) and context_ok(line))
            pools.setdefault(model, {"current": [], "inherited": []})["current" if current else "inherited"].append(line)
    return {"version": version, "subject": ref, "pools": pools}


def pool_score(pool):
    """{"score", "mean", "runs", "current_runs", "inherited_runs"} of one model's pool: the current set at full
    weight, everything inherited capped at INHERITED_CAP runs together."""
    current, inherited = pool.get("current") or [], pool.get("inherited") or []
    w = min(1.0, INHERITED_CAP / len(inherited)) if inherited else 0.0
    s = sum(l["score"] for l in current) + w * sum(l["score"] for l in inherited)
    n = len(current) + w * len(inherited)
    return {"score": round(pessimistic_score(s, n), 4), "mean": round(s / n, 4) if n else None, "runs": round(n, 4),
            "current_runs": len(current), "inherited_runs": len(inherited)}


def y_changes_since(skill_dir, version):
    """The Y lines of the version file above the version the newest full test ran on (all of them when the
    version file does not reach back to it). The caller gives the version of the newest full test that lists the
    model it counts for (skill_band), so each model has a count of its own."""
    lines, _, _ = read_versions(skill_dir)
    start = _vkey(version)
    return sum(1 for l in lines if l.get("class") == "y" and _vkey(l.get("version")) > start)


# --- the pooled gate (package P11; the reliability model, section 2) ---------------------------------------------------------
#
# A quick test runs every case once with the skill and no baseline, so alone it moves the score and never a band or the gate.
# The with-skill lines of one skill, one model and one evidence source (lab, local or community: never mixed) that weigh (the
# case exists with the same hash, the measurement version is at or above the floor, the major version is the current one, and
# the line's version and content hash are a line of the skill's version file) form a pool for each X.Y and each era (the time
# between two epochs that reach the skill on the model). The pool GATE READS, PER CASE, ONLY THE FIRST `runs` (3) LINES in
# time order (test id, then the order in the file); later lines count for the score and nowhere else. So a rerun of the cases
# that failed, a top-up of quick tests or a window of newest lines cannot change what a closed pool says: a failing pool is
# cleared by a fix (a new X.Y), never by more runs of the same version.
#
# A pool CLOSES when every current case that is not pending has `runs` counted lines and a baseline in force (the baseline of
# its era) and, in the community source, the counted lines come from at least POOL_MIN_CONTRIBUTORS contributors of whom none
# holds more than POOL_MAX_SHARE of them (a rule that holds by construction: a contributor's lines in one case count up to
# floor(runs x 2/3), the rest are skipped, and the check stays as a sanity check). A closed pool is evaluated by the unchanged measure.gate_passes on the means of the
# cases' means and counts as a full test: it satisfies rule (a) of `needs a test`, it can fail as rule (c), it restarts the
# count of Y changes, and it is FROZEN like a full test: a case added or changed after it closed is pending on its lines (the
# case's old lines leave it and the band is `watch`: gate_of's rule, once), and an epoch after it leaves its result standing
# with the note "baseline expired" (`watch`), until a pool of the new era closes.
#
# In the lab and local sources the route is on only for a model whose evidence of the source holds a weighing quick line, so a
# skill tested by full and partial tests alone is gated exactly as before. When it is on, the newest closed pool decides the
# gate when its newest counted test is newer than the newest full test that lists the model; a tie stays with the full test.
#
# In the community source (community_rule) the route is always on, and a full test counts ONLY through the pool: one fork's full
# test fills at most floor(runs x 2/3) of the counted lines of each case, so it never closes a pool alone, and the gate is the
# newest closed pool's, never the newest full test's. No fork alone ranks a pair; a pair needs lines of a second contributor. The
# same holds for the current set after a Y change or an epoch (skill_band's `no current run`, current_contributors).

POOL_MIN_CONTRIBUTORS = 2  # contributors whose lines a community pool needs to close
POOL_MAX_SHARE = 2 / 3  # the share of the counted lines one contributor may hold in a community pool


def community_rule(rule):
    """True for the pool rule of the community source (it carries "who", the fork owner of each test): the one predicate for what
    differs in that source, used by pool_of (the contributors), pooled_state (the route is always on) and skill_band (a full test
    counts only through the pool). A lab or a local pool has no "who", and a rule of None is the lab's."""
    return bool(rule) and rule.get("who") is not None


def era_of(cfg, skill, model, date):
    """The era a date falls in: the number of epochs that reach the skill on the model and are dated on or before it. Two lines
    are in one era when no such epoch lies between them (epoch_after is the same rule, asked the other way round)."""
    return sum(1 for e in epochs(cfg) if reaches(e, skill, model) and e["date"] <= date)


def version_file_filter(skill_dir):
    """A function that says whether a run line's version and content hash are a line of the skill's version file: a line of a
    draft, whose content a later edit changed under the same version, is not (the version file's line was written again with
    the final content). A skill with no version file cannot say, and every line passes."""
    lines, _, _ = read_versions(skill_dir)
    known = {l.get("version"): l.get("content_sha256") for l in lines}
    return lambda line: not known or known.get(line.get("version")) == line.get("content_sha256")


def baselines_in_era(skill_dir, cfg, events, era):
    """{case id: [baseline lines]} of the subject model in `events` that were in force in that era: the case's current hash, at or
    above the measurement floor, and dated in the era (no epoch that reaches the model lies between the line and the end of
    the era). For the current era these are baseline_lines."""
    skill = os.path.basename(os.path.normpath(skill_dir))
    current, ref, floor = case_hashes(skill_dir), subject_model(cfg), cfg.get("measurement_floor", 1)
    found = {}
    for _, runs in events:
        for line in base_lines(runs):
            if (line["variant"] == "without" and (ref is None or line["model"] == ref) and current.get(str(line["case"])) == line["case_sha256"]
                    and line["measurement_version"] >= floor and era_of(cfg, skill, line["model"], line["date"]) == era):
                found.setdefault(str(line["case"]), []).append(line)
    return found


def pool_baselines(skill_dir, cfg, events, rule, era):
    """{case id: [baseline lines in force]} for a pool of a source in an era. The source's own baselines and the baselines of
    rule["baseline_events"] (the lab's, for a local or a community pool): a lab or a local pool uses its own source's first and
    the lab's for the cases it lacks, a community pool the lab's first ("baseline_first": "other": a baseline is a run without
    the skill, and the lab's is the most trusted) and its own for the cases the lab lacks."""
    own = baselines_in_era(skill_dir, cfg, events, era)
    others = (rule or {}).get("baseline_events")
    other = baselines_in_era(skill_dir, cfg, others, era) if others else {}
    first, second = (other, own) if (rule or {}).get("baseline_first") == "other" else (own, other)
    return {cid: first.get(cid) or second.get(cid) for cid in set(first) | set(second) if first.get(cid) or second.get(cid)}


def pool_entries(root, skill_dir, cfg, events, needs_quick=True):
    """([entry], current era): the with-skill lines of the subject model in `events` (one source) that the pool may read, in time
    order (test id, then the order in the file), each {"event", "line", "xy", "era", "weighs"}; "weighs" says the case still has
    the line's hash. A line is kept when its measurement version is at or above the floor, its major version is the current one
    and its version and content hash are a line of the version file; a line of the current X.Y in the current era also needs the
    configured grader and the current context (lab_view's current set). A line of a platform's case is never read. With
    needs_quick (the lab and local sources), [] when the model's evidence holds no quick line (the usual case, and the cheap one:
    nothing else is computed); the community source passes False and reads full and partial lines alone as well."""
    skill = os.path.basename(os.path.normpath(skill_dir))
    version = skill_version(skill_dir)
    ref, floor = subject_model(cfg), cfg.get("measurement_floor", 1)
    if version is None or (needs_quick and not any(line.get("kind") == "quick" for _, runs in model_events(events, ref) for line in runs)):
        return [], 0
    hashes, cases = case_hashes(skill_dir), skill_cases(skill_dir)
    grader = model_id(cfg, cfg["grader"]) if cfg.get("grader") else None
    context_ok, version_ok = context_checker(root, skill_dir, cases), version_file_filter(skill_dir)
    major, current = _major(version), _xy(version)
    now = era_of(cfg, skill, ref, "9999-12-31")
    ordered = sorted(((event["test"], n, event, line) for event, runs in model_events(events, ref)
                      for n, line in enumerate(base_lines(runs))), key=lambda t: (t[0], t[1]))
    kept = []
    for _, _, event, line in ordered:
        if (line["variant"] != "with" or (ref is not None and line["model"] != ref) or _major(line["version"]) != major
                or line["measurement_version"] < floor or not version_ok(line)):
            continue
        xy, era = _xy(line["version"]), era_of(cfg, skill, line["model"], line["date"])
        weighs = hashes.get(str(line["case"])) == line["case_sha256"]
        if weighs and xy == current and era == now and not (
                (grader is None or model_id(cfg, event.get("grader", "")) == grader) and context_ok(line)):
            continue
        kept.append({"event": event, "line": line, "xy": xy, "era": era, "weighs": weighs})
    return kept, now


def count_by_contributor(items, case_of, name_of, runs, cap=None):
    """([counted items], {case id: [counted items]}) of `items` in time order: the one counting rule of the pool and of the
    community's current set. Per case the first `runs` count; an item with a contributor (name_of is not None) is also skipped
    (it counts for the score alone) when that contributor already holds floor(runs x 2/3) of the case's counted items, and when
    it already has `cap` counted items in all. An item is counted or not by the items before it alone."""
    limit = (runs * 2) // 3
    counted, per_case, per_who, per_case_who = [], {}, {}, {}
    for item in items:
        cid, name = case_of(item), name_of(item)
        if len(per_case.setdefault(cid, [])) >= runs:
            continue
        if name is not None and (per_case_who.get((cid, name), 0) >= limit or (cap is not None and per_who.get(name, 0) >= cap)):
            continue
        per_case[cid].append(item)
        counted.append(item)
        if name is not None:
            per_who[name] = per_who.get(name, 0) + 1
            per_case_who[(cid, name)] = per_case_who.get((cid, name), 0) + 1
    return counted, per_case


def current_contributors(lines, rule, runs):
    """(contributors, largest share, ok) of the lines of a community current set, counted by the pool's rule (count_by_contributor,
    per case): ok when the counted lines come from at least POOL_MIN_CONTRIBUTORS contributors, none above POOL_MAX_SHARE of
    them. The pool's own check, asked of the current set; a lab or a local source has no contributors and never asks."""
    who = rule["who"]
    ordered = [l for _, l in sorted(enumerate(lines), key=lambda t: (str(t[1].get("test")), t[0]))]
    name_of = lambda line: who.get(line.get("test"))
    counted, _ = count_by_contributor(ordered, lambda line: str(line["case"]), name_of, runs, rule.get("cap"))
    shares = {}
    for line in counted:
        if name_of(line) is not None:
            shares[name_of(line)] = shares.get(name_of(line), 0) + 1
    top = max(shares.values()) / len(counted) if shares and counted else 0
    return len(shares), top, len(shares) >= POOL_MIN_CONTRIBUTORS and top <= POOL_MAX_SHARE + 1e-9


def pool_of(xy, era, now, entries, hashes, baselines, cfg, rule, cases=None, gain_rule=None):
    """One pool (an X.Y in an era): its figures, whether it is closed and, when it is, its gate. entries are the pool's entries
    (pool_entries) in time order; cases the skill's cases ({case id: case}, for the result gain; without them the gain is not read);
    gain_rule (min_gain, platform_min) as gate_rule gives it, the gate file's min_result_gain and no platform rule when absent."""
    runs = event_config(cfg)["runs"]
    case_ids = sorted(hashes, key=_case_key)
    who = rule["who"] if community_rule(rule) else None
    cap = (rule or {}).get("cap")
    weighing = [e for e in entries if e["weighs"]]
    stale = {}
    for e in entries:
        if not e["weighs"]:
            stale.setdefault(str(e["line"]["case"]), []).append(e["line"])
    # The lines the gate reads: per case the first `runs` in time order. In the community source a line is also skipped (it
    # counts for the score and nowhere else) when its contributor already holds floor(runs x 2/3) of the case's counted lines,
    # and when the contributor already has `cap` counted lines in the pool: so every case needs lines of at least two
    # contributors, none above two thirds, and one fork that fills a case first cannot block the others. A line is counted or
    # not by the lines before it alone, so a later line never changes an earlier one.
    counted, per_case = count_by_contributor(weighing, lambda e: str(e["line"]["case"]),
                                             lambda e: who.get(e["event"]["test"]) if who is not None else None, runs, cap)
    # What the pool covered when it closed, as the full and quick events it counted list their cases (a partial test lists
    # only the ones it ran): a case that is not there, or whose hash is not one of those there, was added or changed since; it
    # is pending, as for a full test, only when the cases it replaced had been run the whole `runs`.
    planned = {}
    for e in counted:
        if e["event"].get("kind") in ("full", "quick"):
            for cid, h in (e["event"].get("cases") or {}).items():
                planned.setdefault(str(cid), set()).add(h)
    old_runs = lambda cid: sum(1 for l in stale.get(cid, []) if l["case_sha256"] in planned.get(cid, ()))
    changed = [c for c in case_ids if c in planned and hashes[c] not in planned[c] and old_runs(c) >= runs]
    added = [c for c in case_ids if planned and c not in planned]
    again = [c for c in changed if {l["case_sha256"] for l in stale.get(c, [])} - planned[c]]
    ready = lambda c: len(per_case.get(c, ())) >= runs and bool(baselines.get(c))
    pending = [c for c in case_ids if (c in changed or c in added) and not ready(c)]
    gate_cases = [c for c in case_ids if ready(c)]
    blocked = [c for c in case_ids if c not in pending and not ready(c)]
    gate_lines = [e for c in gate_cases for e in per_case[c]]
    def shares_of(lines):
        found = {}
        for e in lines:
            name = who.get(e["event"]["test"]) if who is not None else None
            if name is not None:
                found[name] = found.get(name, 0) + 1
        return found

    shares, shown = shares_of(gate_lines), shares_of(counted)  # the check reads the gate's lines; the status shows every counted line
    contributors = len(shown) if who is not None else None
    top = (max(shown.values()) / len(counted)) if shown and counted else 0
    closed = (bool(gate_cases) and not blocked and not again
              and (who is None or (len(shares) >= POOL_MIN_CONTRIBUTORS and max(shares.values()) / len(gate_lines) <= POOL_MAX_SHARE + 1e-9)))
    at_runs = sum(1 for c in case_ids if len(per_case.get(c, ())) >= runs)
    based = sum(1 for c in case_ids if baselines.get(c))
    text = f"pool of {xy}: {at_runs} of {len(case_ids)} cases at {runs} runs; baseline in force for {based}"
    if contributors is not None:
        text += (f"; {contributors} of {POOL_MIN_CONTRIBUTORS} contributors, the largest holding {top:.0%} of the counted lines "
                 f"(at most {POOL_MAX_SHARE:.0%})")
    if again:
        text += f"; case(s) {', '.join(again)} changed again after the pool closed"
    dates = sorted(e["line"]["date"] for e in weighing)
    if dates:
        text += f"; lines from {dates[0]}" + (f" to {dates[-1]}" if dates[-1] != dates[0] else "")
    out = {"xy": xy, "era": era, "frozen": era < now, "runs": runs, "cases": len(case_ids), "cases_at_runs": at_runs,
           "baseline_cases": based, "lines": len(weighing), "counted": len(counted),
           "tests": len({e["event"]["test"] for e in weighing}),
           "quick_lines": sum(1 for e in weighing if e["line"]["kind"] == "quick"), "contributors": contributors,
           "top_share": top if who is not None else None, "closed": closed, "progress": text, "gate": None,
           "pending": pending, "changed": changed, "again": again, "from": dates[0] if dates else None,
           "to": dates[-1] if dates else None,
           "dropped": {c: {"runs": len(stale[c]), "mean": sum(l["score"] for l in stale[c]) / len(stale[c])}
                       for c in changed if stale.get(c)},
           "test": max((e["event"]["test"] for e in gate_lines), default=None),
           "version": max((e["line"]["version"] for e in gate_lines), key=_vkey, default=None), "gate_cases": gate_cases}
    if closed:
        threshold, tolerance = cfg.get("threshold", 0.8), cfg.get("tolerance", 0)

        def case_mean(scores_of):
            means = [sum(scores_of(c)) / len(scores_of(c)) for c in gate_cases]
            return sum(means) / len(means)

        with_mean = case_mean(lambda c: [e["line"]["score"] for e in per_case[c]])
        base_mean = case_mean(lambda c: [l["score"] for l in baselines[c]])
        want_gain, platform_min = gain_rule if gain_rule is not None else (cfg.get("min_result_gain"), None)
        figures, min_gain = gain_figures(cases or {}, gate_cases, [e["line"] for c in gate_cases for e in per_case[c]], baselines,
                                         want_gain if cases is not None else None, pending,
                                         platform_min if cases is not None else None)
        out["gate"] = {"computed": True, "passed": gate_result(with_mean, base_mean, threshold, tolerance, figures, min_gain),
                       "with": with_mean, "baseline": base_mean, "baseline_runs": min(len(baselines[c]) for c in gate_cases),
                       "version": xy, "test": out["test"], **figures}
    return out


def pooled_state(root, skill_dir, cfg, events, rule=None):
    """The pooled route of one skill on the subject model, from one source's events, or None when the route is off. In the lab
    and local sources it is off when the model's evidence holds no weighing quick line: the skill is gated by its full tests
    alone, exactly as before. In the community source (community_rule) it is always on while the source has a weighing line: a
    community full test counts only through its pool, which needs lines of POOL_MIN_CONTRIBUTORS contributors. Otherwise {"xy": the
    current X.Y, "era": the current era, "current": the pool of the current X.Y in the current era (empty when nothing of it
    ran), "closed": the closed pools that hold a quick line, oldest first, "deciding": the newest of them or None}. rule
    describes the source: {"baseline_events": the events whose baselines the source may use besides its own, "baseline_first":
    "own" | "other", "who": {test id: contributor} and "cap" for the community source, which then needs POOL_MIN_CONTRIBUTORS
    of whom none holds more than POOL_MAX_SHARE, "pool_events": the source's events before the per-contributor cap, which the
    pool reads in place of `events` so that the cap cannot push an earlier line out}."""
    version = skill_version(skill_dir)
    if version is None:
        return None
    source = (rule or {}).get("pool_events", events)
    community = community_rule(rule)
    entries, now = pool_entries(root, skill_dir, cfg, source, needs_quick=not community)
    if not entries:
        return None
    hashes, current = case_hashes(skill_dir), _xy(version)
    groups = {}
    for e in entries:
        groups.setdefault((e["xy"], e["era"]), []).append(e)
    groups.setdefault((current, now), [])
    pools = {}
    for (xy, era), group in groups.items():
        pools[(xy, era)] = pool_of(xy, era, now, group, hashes, pool_baselines(skill_dir, cfg, source, rule, era), cfg, rule,
                                   skill_cases(skill_dir), gate_rule(skill_dir, cfg))
    holds = lambda p: p["lines"] if community else p["quick_lines"]  # what turns the route on: a weighing line (a quick one outside the community)
    if not any(holds(p) and (p["era"] == now or p["closed"]) for p in pools.values()):
        return None
    closed = sorted((p for p in pools.values() if p["closed"] and holds(p)), key=lambda p: p["test"])
    return {"xy": current, "era": now, "current": pools[(current, now)], "closed": closed, "deciding": closed[-1] if closed else None}


def pool_row(state):
    """What a row of the status shows of the pooled route: the progress and the figures of the current X.Y's pool, its gate once
    it is closed, and the newest closed pool that decides the skill's gate (None when none)."""
    cur, deciding = state["current"], state["deciding"]
    keep = ("xy", "runs", "cases", "cases_at_runs", "baseline_cases", "lines", "counted", "tests", "quick_lines", "contributors",
            "closed", "pending", "changed", "gate_cases", "from", "to", "progress")
    gate = lambda p: ({k: p["gate"].get(k) for k in ("passed", "with", "baseline", "test") + GAIN_KEYS} if p and p["gate"] else None)
    return {**{k: cur[k] for k in keep}, "gate": gate(cur),
            "deciding": ({"xy": deciding["xy"], "test": deciding["test"], "frozen": deciding["frozen"], "gate": gate(deciding)}
                         if deciding else None)}


def repository_owners(root, authors):
    """The repository's owners: the authors of the commits that added lab evidence (`authors` as evidence_authors reads
    them). It reads every lab file of the repository, so all_status calls it once and hands it down."""
    return {who for path, who in authors.items()  # the record of a dropped test is no lab evidence: it makes nobody an owner
            if os.path.basename(path).startswith("lab-") and not is_dropped_record(os.path.join(root, path))}


def field_view(root, skill_dir, cfg, authors, lab_events, version, owners=None):
    """The field columns and the field signal of one skill (the model's section 7), from its contributed files.

    Columns, per model, over the lines of the current major version: uses, judged uses and the mean of their
    verdicts (a person's verdict over a check's for one use), and under each of FIELD_OPTIONAL_KEYS the same three figures for
    the lines that say true, that say false and that do not say ("unknown"), each line by its own value; for each key the three add up
    to the model's and are shown only. One contributor, the author of the commit that added
    a file (authors), adds at most FIELD_CAP uses and FIELD_CAP verdicts, the newest. The signal counts the
    `failed` verdicts on the current X.Y, on the model, in the weeks after the newest lab event of that
    X.Y (all of them when it has none): at most one per contributor, except the repository's owner, the author
    of the commits that added lab evidence. Without history (authors None) nothing is computed. `owners`, when given,
    is a function of no argument that returns repository_owners(root, authors)."""
    files = field_files(skill_dir)
    if not files:
        return {"computed": True, "models": {}, "signal": 0, "on": False}
    if authors is None or version is None:
        return {"computed": False, "models": {}, "signal": 0, "on": False}
    owners = owners() if owners else repository_owners(root, authors)
    by_contributor = {}
    for path in files:
        if field_file_problems(path, root):
            continue  # the validator reports it; an invalid file is not evidence
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        who = authors.get(rel, "(not committed)")
        with open(path, encoding="utf-8") as f:
            by_contributor.setdefault(who, []).extend(json.loads(l) for l in f.read().splitlines() if l.strip())
    ref, xy, major = subject_model(cfg), _xy(version), _major(version)
    since = max((week_of(e["date"]) for e, _ in lab_events if _xy(e.get("version", "")) == xy and _date(e.get("date"))),
                default=None)
    columns, signal = {}, 0
    for who, lines in sorted(by_contributor.items()):
        uses, verdicts = {}, {}
        for line in lines:
            if _major(line["version"]) != major:
                continue
            if line["record"] == "use":
                uses[line["use"]] = line
            elif line["judge"] == "user" or verdicts.get(line["use"], {}).get("judge") != "user":
                verdicts[line["use"]] = line  # a person's verdict over a check's; the last one of each judge
        newest = lambda found: sorted(found.values(), key=lambda l: (l["week"], l["use"]))[-FIELD_CAP:]
        empty = lambda: {"uses": 0, "verdicts": []}
        column = lambda model: columns.setdefault(model, {None: empty(), **{k: {g: empty() for g in FIELD_GROUPS} for k in FIELD_OPTIONAL_KEYS}})
        group = lambda value: {True: "true", False: "false", None: "unknown"}[value]
        counted = lambda line: [column(line["model"])[None], *(column(line["model"])[k][group(line.get(k))] for k in FIELD_OPTIONAL_KEYS)]
        for line in newest(uses):
            for found in counted(line):
                found["uses"] += 1
        for line in newest(verdicts):
            for found in counted(line):
                found["verdicts"].append(line["score"])
        failed = sum(1 for l in verdicts.values() if l["score"] == 0 and _xy(l["version"]) == xy and l["model"] == ref
                     and (since is None or l["week"] > since))
        signal += failed if who in owners else min(failed, 1)
    figures = lambda uses, verdicts: {"uses": uses, "judged": len(verdicts),
                                      "mean": round(sum(verdicts) / len(verdicts), 4) if verdicts else None}
    models = {m: {**figures(**by[None]), **{k: {name: figures(**g) for name, g in by[k].items()} for k in FIELD_OPTIONAL_KEYS}}
              for m, by in sorted(columns.items())}
    return {"computed": True, "models": models, "signal": signal, "on": signal >= FIELD_SIGNAL_AT}


def assertion_counts(cases, ref_current, baselines):
    """The pass count of each assertion with the skill (the subject model's current set) and without it (the
    baselines in force), and the difference of the two rates over the assertions that are not `format`."""
    rows, diffs = [], []
    for cid, case in cases.items():
        with_lines = [l for l in ref_current if str(l["case"]) == cid]
        without = baselines.get(cid) or []
        if not with_lines and not without:
            continue
        for pos, assertion in enumerate(case.get("assertions") or [], 1):
            count = lambda lines: [sum(1 for l in lines if len(l["results"]) >= pos and l["results"][pos - 1] == 1),
                                   sum(1 for l in lines if len(l["results"]) >= pos)]
            w, wo = count(with_lines), count(without)
            rows.append({"case": cid, "assertion": pos, "tags": _tags(assertion), "with": w, "without": wo})
            if "format" not in _tags(assertion) and w[1] and wo[1]:
                diffs.append(w[0] / w[1] - wo[0] / wo[1])
    return rows, (round(sum(diffs) / len(diffs), 4) if diffs else None)


def thin_baseline_command(skill, cases, gate, runs, threshold):
    """The command that runs a thin baseline in full when a failed gate could pass on it with no change to the skill:
    the gate's baseline has fewer lines per case than `runs` and the mean with the skill is at the threshold, so that
    only the tolerance or the result gain fails (T26; the gain reads the baselines in force, thin or not, as the
    tolerance does, and a fuller baseline can move either). None otherwise. gate is a computed gate (gate_of, or a closed pool's) with "with"
    and "baseline_runs"; cases the skill's current cases."""
    n = gate.get("baseline_runs")
    if n is None or n >= runs or gate.get("with") is None or not load_measure().at_threshold(gate["with"], threshold):
        return None
    every = ",".join(sorted(cases, key=_case_key))
    return f"python3 evals/eval_run.py --skill {skill} --cases {every} --baseline"


def gain_failure(gate, threshold, tolerance):
    """The text of a failed gate whose threshold and tolerance hold and whose result gain does not (the cause kind "no result
    gain"), or None: the gate is not computed, passed, has no min_result_gain, or fails on the means.
    A core skill's gate (min_platform_rules) gives the text of the cause kind "no platform rules" in the same way."""
    platform_min = gate.get("min_platform_rules")
    if gate.get("passed") is not False or (gate.get("min_result_gain") is None and platform_min is None) or gate.get("with") is None:
        return None
    if not load_measure().gate_passes(gate["with"], gate.get("baseline"), threshold, tolerance):
        return None
    held = "at the threshold and not worse than the baseline, but "
    if platform_min is not None:
        if gate.get("platform_rules") is None:
            return held + GAIN_NO_PLATFORM
        return held + f"the platform-rule score is {gate['platform_rules']:.3f}, under {platform_min:.3f}"
    if gate.get("result_gain") is None:
        return held + GAIN_NO_RESULT
    return held + f"the result gain is {gate['result_gain']:+.3f}, under {gate['min_result_gain']:+.3f}"


def skill_band(root, skill_dir, cfg, authors=None, per_model=True, events=None, pool_rule=None, owners=None):
    """The band of one skill on the subject model (the first of lab_models, or the model given), with its cause and the
    command that clears it, the score, the gate, the guards, the field columns and a row per model (the model's sections
    4 to 7; see --help). pool_rule describes the source of `events` for the pooled gate (pooled_state); None is the lab's.

    Each model's row carries the same band, cause and gate, computed by this same function on that model's lines
    (as_subject; per_model=False there, so that it does not recurse); the subject's row copies the skill's own. No
    model's band decides for another: the runtime reads the band of the pair it uses. The newest full test, its X.Y, the
    Y changes since it and the gate are those of the tests that list the model (model_events). events is the lab
    evidence read, as skill_evidence lists it (by default the skill's own files; a person's local evidence is read
    by passing it). owners is handed to field_view."""
    skill = os.path.basename(os.path.normpath(skill_dir))
    events = skill_evidence(skill_dir) if events is None else events
    view = lab_view(root, skill_dir, cfg, events)
    version, ref, pools = view["version"], view["subject"], view["pools"]
    cases = skill_cases(skill_dir)
    ref_pool = pools.get(ref) or {"current": [], "inherited": []} if ref is not None else {"current": [], "inherited": []}
    ref_score = pool_score(ref_pool)
    gate = gate_of(skill_dir, cfg, evidence=events) if version else {"computed": False, "passed": None, "pending": [],
                                                                      "note": None, "cause": "metadata.version is missing",
                                                                      "cases": []}
    floor = cfg.get("measurement_floor", 1)
    major, xy = (_major(version), _xy(version)) if version else (None, None)
    # The pooled route (package P11): in the lab and local sources on only when the model's evidence holds a quick line. A closed
    # pool whose newest test is newer than the newest full test decides the gate in its place; the cause texts show the pool's
    # progress while it is open. In the community source (community_rule) a full test counts only through the pool: the route is
    # always on, the newest full test never decides, and the gate is the newest closed pool's, else it cannot be computed.
    community = community_rule(pool_rule)
    route = pooled_state(root, skill_dir, cfg, events, pool_rule) if version else None
    decided = (route["deciding"] if route and route["deciding"]
               and (community or gate.get("test") is None or route["deciding"]["test"] > gate["test"]) else None)
    if community:
        gate = {"computed": False, "passed": None, "pending": [], "note": None, "cause": COMMUNITY_NO_POOL, "cases": []}
    if decided:
        # Frozen like a full test's gate: after an epoch the pool's result stands with the note, computed no more; a case added
        # or changed after it closed is pending on its lines (gate_of's rule).
        frozen = decided["frozen"]
        gate = {**gate, **decided["gate"], "computed": not frozen, "cause": None,
                "note": "pooled, baseline expired" if frozen else "pooled", "cases": decided["gate_cases"],
                "pending": decided["pending"], "changed": decided["changed"], "dropped": decided["dropped"]}
    mine = model_events(events, ref)  # the tests that list this model
    mine_full = [(e, runs) for e, runs in mine if e.get("kind") == "full" and _major(e.get("version", "")) == major
                 and counts_for(e, runs, ref)]  # complete for this model, or the abandoned test of which it is the lead
    fulls = [e for e, _ in mine_full]
    measured_fulls = [e for e in fulls if isinstance(e.get("measurement_version"), int) and e["measurement_version"] >= floor]
    complete_of = {id(e): (ref is None and e.get("complete") is True) or ref in complete_models_of(e, runs) for e, runs in mine_full}
    complete_fulls = [e for e in measured_fulls if complete_of[id(e)]]
    last_full = fulls[-1] if fulls else None
    run_full = f"python3 evals/eval_run.py --skill {skill}"
    run_quick = f"python3 evals/eval_run.py --skill {skill} --quick"
    # While the pooled route is on, the way to a passing gate is to fill the pool; a full test fills it too.
    run_next = run_quick if route else run_full
    progress = f" ({route['current']['progress']})" if route else ""
    causes = []  # (kind, text, command), in the order of the model's section 5

    def failed_gate_command(g, fix):
        """A failed gate's command: after the fix, or first the baseline in full when that alone could clear it (T26)."""
        runs_n = event_config(cfg)["runs"]
        retry = None if community else thin_baseline_command(skill, cases, g, runs_n, cfg.get("threshold", 0.8))
        if retry is None:
            return f"after the fix: {fix}"
        return (f"{retry} (the baseline has {g['baseline_runs']} of {runs_n} runs per case: run it in full first; "
                f"if the gate still fails, after the fix: {fix})")

    # needs a test (a) and (c): the gate of the newest full test of the current major version, or of the pool that decides.
    if decided:
        if not decided["gate"]["passed"]:
            short = gain_failure(decided["gate"], cfg.get("threshold", 0.8), cfg.get("tolerance", 0))
            causes.append((short_kind(decided["gate"]) if short else "gate failed", f"the pooled gate of {decided['xy']} fails ("
                           + (f"{short}; " if short else "") + f"with the skill "
                           f"{decided['gate']['with']:.3f}, baseline {decided['gate']['baseline']:.3f}; the first {decided['runs']} "
                           f"lines of each case, {decided['counted']} of {decided['lines']}, dated {decided['from']} to {decided['to']}"
                           + (", baseline expired" if decided["frozen"] else "") + ")",
                           f"after the fix: {run_next}" if decided["frozen"] else failed_gate_command(decided["gate"], run_next)))
    elif community:
        causes.append(("no passing full test", COMMUNITY_NO_POOL + progress, run_next))
    elif not measured_fulls:
        why = (f"no full test of version {major}.x at or above the measurement floor {floor}" if fulls
               else f"no full test of version {major}.x")
        causes.append(("no passing full test", why + (" and no closed pool" if route else "") + progress, run_next))
    elif gate.get("computed") and not gate["passed"]:
        short = gain_failure(gate, cfg.get("threshold", 0.8), cfg.get("tolerance", 0))
        causes.append((short_kind(gate) if short else "gate failed", f"the newest full test of {gate['version']} fails the gate ("
                       + (f"{short}; " if short else "") + f"with the skill {gate['with']:.3f}, baseline {gate['baseline']:.3f})",
                       failed_gate_command(gate, run_full)))
    elif not gate.get("computed") and gate.get("note") == "baseline expired":
        if not gate.get("passed"):
            short = gain_failure(gate, cfg.get("threshold", 0.8), cfg.get("tolerance", 0))
            causes.append((short_kind(gate) if short else "gate failed",
                           f"the newest full test of {gate['version']} failed the gate ({short + '; ' if short else ''}baseline expired)",
                           f"after the fix: {run_full}"))
    elif not gate.get("computed"):
        kind = "gate failed" if "changed again after the newest full test" in (gate.get("cause") or "") else "no passing full test"
        causes.append((kind, (gate.get("cause") or "the gate cannot be computed") + (progress if kind != "gate failed" else ""), run_next))

    # needs a test (b): every guard assertion has a with-skill run in the current set, and no confirmed failure.
    ref_current = ref_pool["current"]
    guards, not_run, failed = [], [], []
    for cid, case in cases.items():
        lines = [l for l in ref_current if str(l["case"]) == cid]
        for pos in guards_of(case):
            graded = [l for l in lines if l.get("outcome") == "graded"]  # a timeout line was not graded: it says nothing of a guard (T26)
            state = "failed" if any(pos in (l.get("guard_failed") or []) for l in lines) else "passed" if graded else "not run"
            guards.append({"case": cid, "assertion": pos, "state": state})
            (failed if state == "failed" else not_run if state == "not run" else []).append(f"{cid}.{pos}")
    if failed or not_run:
        guard_cases = sorted({g.split(".")[0] for g in failed + not_run}, key=_case_key)
        text = "; ".join(([f"guard assertion(s) {', '.join(failed)} failed in the current set"] if failed else [])
                         + ([f"guard assertion(s) {', '.join(not_run)} have no run in the current set"] if not_run else []))
        command = f"python3 evals/eval_run.py --skill {skill} --cases {','.join(guard_cases)}"
        causes.insert(1 if causes and causes[0][0] == "no passing full test" else 0,
                      ("guard", text, ("after the fix and its bump: " if failed else "") + command))

    watch = []
    if not causes:
        non_guard = sorted((c for c, case in cases.items() if not guard_only(case)), key=_case_key)
        partial = f"python3 evals/eval_run.py --skill {skill} --cases {','.join(non_guard or sorted(cases, key=_case_key))}"
        if not ref_current:
            watch.append(("no current run", f"no lab run with the skill in the current set of {xy}", partial))
        elif all(guard_only(cases.get(str(l["case"]), {})) for l in ref_current):
            watch.append(("guard cases only", f"only guard cases have run in the current set of {xy}", partial))
        # In the community source the current set clears `no current run` only with lines from at least POOL_MIN_CONTRIBUTORS
        # contributors, none above POOL_MAX_SHARE of the counted lines (the pool's per-case rule): one fork's lines of a new X.Y or
        # a new era cannot return a pair to `reliable` while the pool of that X.Y is open. A closed pool of the current X.Y
        # has satisfied the same rule already.
        if community and ref_current and not (route and route["current"]["closed"]):
            n, top, enough = current_contributors(ref_current, pool_rule, event_config(cfg)["runs"])
            if not enough:
                watch.append(("no current run", f"the current runs of {xy} come from {n} of {POOL_MIN_CONTRIBUTORS} contributors, "
                              f"the largest holding {top:.0%} of the counted lines (at most {POOL_MAX_SHARE:.0%}): a community test "
                              "counts only with lines from at least 2 contributors, none above two thirds", run_next))
        if ref_score["score"] < RELIABLE_AT:
            watch.append(("score", f"the pessimistic score {ref_score['score']:.2f} is under {RELIABLE_AT:.2f}", partial))
        newest_full = complete_fulls[-1] if complete_fulls and not community else None  # in the community source only a closed pool resets
        reset_at = [newest_full["version"]] if newest_full else []
        reset_at += [p["version"] for p in route["closed"]] if route else []  # a closed pool resets the count like a full test
        y = y_changes_since(skill_dir, max(reset_at, key=_vkey)) if reset_at else 0
        if y >= Y_CHANGES_FOR_FULL:
            # In the community source only a closed pool resets the count, and a full test of one fork cannot close a pool:
            # the way back is to fill the pool (run_next), not a full test.
            watch.append(("y changes", f"{y} Y changes since the newest " + ("closed pool" if community else "full test"),
                          run_next if community else run_full))
        waiting = [c for c in gate.get("changed") or [] if c in (gate.get("pending") or [])]
        if gate.get("gain_note") == GAIN_PENDING:
            # No case of the gate has a result assertion and cases are pending: the pending rule wins, the gain is not computed.
            # Both kinds of pending case (changed and added) are named, and the one command runs them all.
            waiting = list(gate.get("pending") or [])
            kinds = {c: ("changed after the newest full test" if c in (gate.get("changed") or []) else "added after it") for c in waiting}
            watch.insert(0, ("case pending", "the result gain is not computed: the cases in the gate have no result assertion and case(s) "
                             + ", ".join(f"{c} ({kinds[c]})" for c in waiting) + " wait for their runs",
                             f"python3 evals/eval_run.py --skill {skill} --cases {','.join(waiting)} --baseline"))
        elif waiting:
            lost = "; ".join(f"case {c} had {gate['dropped'][c]['runs']} run(s)"
                             + (f" of mean {gate['dropped'][c]['mean']:.3f}" if gate["dropped"][c]["mean"] is not None else "")
                             for c in waiting)
            watch.insert(0, ("case pending", f"case(s) {', '.join(waiting)} changed after the newest full test and wait for their runs ({lost})",
                          f"python3 evals/eval_run.py --skill {skill} --cases {','.join(waiting)} --baseline"))
        control = event_config(cfg)
        margin = control.get("baseline_margin")
        # Under the margin by more than the slack the gate uses (FLOAT_SLACK): a distance of exactly the margin in
        # decimals is not thin, whatever the floats give (0.19999999999999996 on one Python, 0.20000000000000007 on another).
        if (margin is not None and gate.get("computed") and gate.get("baseline_runs", control["runs"]) < control["runs"]
                and gate["with"] - gate["baseline"] < margin - load_measure().FLOAT_SLACK):
            every = ",".join(sorted(cases, key=_case_key))
            watch.append(("thin baseline", f"the baseline ({gate['baseline']:.3f}) is within {margin:.2f} of the mean with the skill "
                          f"({gate['with']:.3f}) and has fewer than {control['runs']} runs per case",
                          f"python3 evals/eval_run.py --skill {skill} --cases {every} --baseline"))
    field = field_view(root, skill_dir, cfg, authors, mine, version, owners)
    if not causes and field["on"]:
        watch.append(("field signal", f"{field['signal']} `failed` verdicts on {xy} since its newest lab test",
                      f"a lab test of {xy}: {run_full}, or a partial test"))
    band = "needs a test" if causes else "watch" if watch else "reliable"
    first = (causes or watch or [(None, None, None)])[0]

    models = {}
    for model, pool in sorted(pools.items()):
        models[model] = pool_score(pool)
    for model, figures in field["models"].items():
        models.setdefault(model, {"score": None, "mean": None, "runs": 0, "current_runs": 0, "inherited_runs": 0})["field"] = figures
    for name, by in platform_results(skill_dir, cfg, events).items():
        for model, figures in by.items():
            models.setdefault(model, {"score": None, "mean": None, "runs": 0, "current_runs": 0,
                                      "inherited_runs": 0}).setdefault("platforms", {})[name] = figures
    counts, difference = assertion_counts(cases, ref_current, baseline_lines(skill_dir, cfg, events) if ref_current else {})
    standing = {"band": band, "cause": first[1], "kind": first[0], "command": first[2],
                "causes": [{"kind": k, "cause": t, "command": c} for k, t, c in causes + watch],
                "gate": {k: gate.get(k) for k in GATE_ROW_KEYS}}
    if route:
        standing["pool"] = pool_row(route)  # only a model on the pooled route has one
    if per_model:
        for model, figures in models.items():
            other = standing if model == ref else skill_band(root, skill_dir, as_subject(cfg, model), authors, per_model=False,
                                                             events=events, pool_rule=pool_rule, owners=owners)
            figures.update({k: other[k] for k in MODEL_BAND_KEYS})
            # the model's own result gap, information only: no band, score or gate reads it
            figures["difference_not_format"] = difference if model == ref else other.get("difference_not_format")
            if "pool" in other:
                figures["pool"] = other["pool"]
    row = {"skill": skill, "version": version, "band": band, "cause": first[1], "kind": first[0], "command": first[2],
           "causes": standing["causes"],
           "pending": gate.get("pending") or [], "score": ref_score["score"], "mean": ref_score["mean"],
           "runs": ref_score["runs"], "current_runs": ref_score["current_runs"], "inherited_runs": ref_score["inherited_runs"],
           "gate": standing["gate"],
           "last_full_test": ({"test": last_full["test"], "date": last_full.get("date"), "version": last_full.get("version"),
                               "complete": last_full.get("complete"),
                               "passed": (event_gate(last_full, ref) or {}).get("passed")} if last_full else None),
           "guards": guards, "field": {"computed": field["computed"], "signal": field["signal"], "on": field["on"]},
           "models": models}
    if gate.get("pending"):
        row["pending_command"] = f"python3 evals/eval_run.py --skill {skill} --cases {','.join(gate['pending'])} --baseline"
    if "pool" in standing:
        row["pool"] = standing["pool"]
    if counts:
        row["assertions"], row["difference_not_format"] = counts, difference
    return row


LOCAL_ROW_KEYS = ("score", "mean", "runs", "current_runs", "inherited_runs") + MODEL_BAND_KEYS


def unnamed_lines(skill_dir, cfg, events):
    """How many with-skill lines of the subject model in `events` would weigh but for the version file: the case has the line's
    hash, the measurement version is at or above the floor and the major version is the current one, yet the line's version and
    content hash are not a line of the checkout's version file (version_file_filter). A person's own tests of content they have
    not bumped are these lines."""
    version = skill_version(skill_dir)
    if version is None:
        return 0
    ok, hashes, ref, floor = version_file_filter(skill_dir), case_hashes(skill_dir), subject_model(cfg), cfg.get("measurement_floor", 1)
    return sum(1 for _, runs in model_events(events, ref) for line in base_lines(runs)
               if line["variant"] == "with" and (ref is None or line["model"] == ref) and _major(line["version"]) == _major(version)
               and hashes.get(str(line["case"])) == line["case_sha256"] and line["measurement_version"] >= floor and not ok(line))


UNNAMED_TEXT = "{n} lines of content the version file does not name: bump, or run on the committed content"


IMPORTED_DIR = "imported"  # under the local evidence base: <base>/imported/<name>/ holds the tests of a skill from outside
IMPORTED_SCOPE = "your machine only, not checkable by others"
IMPORTED_CASES = "measured against your own cases, which nobody else has read"
PRELIMINARY_QUICK = "preliminary: quick test only"
PRELIMINARY_OTHER = "preliminary: no full test and no closed pool yet"
UNNAMED_IMPORT = ("{n} lines of content the import record does not name: the folder changed after it was imported or refreshed; "
                  "record the edit with scripts/skill_import.py bump, or refresh it from its origin")


def imported_evidence_name(name):
    """The folder name under the local evidence base that holds the tests of the imported skill `name`."""
    return f"{IMPORTED_DIR}/{name}"


def for_import(text, name, folder):
    """A command or sentence of the status written for a skill of the repository, said for an imported one: the runner is
    pointed at the folder (`--skill-dir`), and the version bump of a checkout does not apply to an import."""
    if not isinstance(text, str):
        return text
    return (text.replace(f"evals/eval_run.py --skill {name}", f"evals/eval_run.py --skill-dir {folder}")
            .replace(f"python3 evals/eval_status.py bump --skill {name}", f"python3 scripts/skill_import.py bump --name {name}"))


def local_status(root, name, config, base, skill_dir=None):
    """{model id: figures} of one skill's local evidence (a person's own tests, outside the checkout), or {} when it has
    none. Each model's figures are the ones a model of the repository gets (skill_band on that model's lines, by the
    same rules), computed from the local files alone: they are never added to the repository's figures, and they are
    information for the person's own choice of a model. The model need not be in the gate file's list.

    With skill_dir, the skill is an imported one (scripts/skill_import.py): its folder is skill_dir, outside the checkout,
    its evidence is read from <base>/imported/<name>/, the commands are said for the runner's --skill-dir, and each model's
    figures carry "kinds" (the kinds of test it has), "preliminary" (a text when no full test and no closed pool stands behind
    the figures, else None), "scope" and "cases" (what the figures are, and are not)."""
    imported = skill_dir is not None
    events = local_skill_evidence(imported_evidence_name(name) if imported else name, base)
    if not events:
        return {}
    skill_dir = skill_dir if imported else os.path.join(root, "skills", name)
    found = {}
    rule = {"baseline_events": skill_evidence(skill_dir), "baseline_first": "own"}  # the pool: its own baseline, else the lab's
    for model in sorted({line["model"] for _, runs in events for line in base_lines(runs)}):
        cfg = as_subject({**config, "models": {**known_models(config), model: []}}, model)
        row = skill_band(root, skill_dir, cfg, None, per_model=False, events=events, pool_rule=rule)
        found[model] = {key: row[key] for key in LOCAL_ROW_KEYS}
        unnamed = unnamed_lines(skill_dir, cfg, events)
        if unnamed:  # the lines set aside are said, with what clears it: the figures above do not count them
            note = (UNNAMED_IMPORT if imported else UNNAMED_TEXT).format(n=unnamed)
            found[model]["unnamed_lines"] = unnamed
            found[model]["cause"] = f"{found[model]['cause']}; {note}" if found[model]["cause"] else note
            found[model]["causes"] = found[model]["causes"] + [{"kind": "unnamed lines", "cause": note, "command": "python3 evals/eval_status.py bump --skill " + name}]
        found[model]["tests"] = sum(1 for event, _ in model_events(events, model))
        found[model]["last_full_test"] = row["last_full_test"]
        if "pool" in row:
            found[model]["pool"] = row["pool"]
        if imported:
            kinds = sorted({e.get("kind") for e, _ in model_events(events, model)})
            standing = bool(row["last_full_test"]) or bool((row.get("pool") or {}).get("deciding"))
            found[model].update(kinds=kinds, scope=IMPORTED_SCOPE, cases=IMPORTED_CASES,
                                preliminary=None if standing else (PRELIMINARY_QUICK if kinds == ["quick"] else PRELIMINARY_OTHER))
            for key in ("cause", "command"):
                found[model][key] = for_import(found[model][key], name, skill_dir)
            found[model]["causes"] = [{**c, "cause": for_import(c["cause"], name, skill_dir),
                                       "command": for_import(c["command"], name, skill_dir)} for c in found[model]["causes"]]
    return found


def imported_status(root, folder, config, base):
    """What `status --skill-dir <folder>` prints: {"imported": true, "skill", "folder", "version", "scope", "cases",
    "models": {model id: figures}}, from the local tests of the skill in that folder (local_status). The folder is read,
    never imported or run. ValueError when it is not an imported skill's folder."""
    folder = os.path.abspath(folder)
    name = os.path.basename(folder)
    if not NAME_RE.fullmatch(name) or not os.path.isfile(os.path.join(folder, "SKILL.md")):
        raise ValueError(f"{folder} is not a skill folder: its name is the skill's (lowercase, hyphens) and it holds a SKILL.md")
    if os.path.isdir(os.path.join(root, "skills", name)):
        raise ValueError(f"{name} is the name of a skill of the repository: an imported skill has a name of its own")
    return {"imported": True, "skill": name, "folder": folder, "version": skill_version(folder), "scope": IMPORTED_SCOPE,
            "cases": IMPORTED_CASES, "models": local_status(root, name, config, base, skill_dir=folder)}


# --- community evidence (the plan's decision D19 as D36 clarifies it; package P10) --------------------------------------
#
# A contributor's lab test, run by the official reusable workflow in their fork and attested by GitHub, enters the
# repository as three files in the skill's evidence folder (evals/evidence_lines.py, "Community evidence"). The
# signature is checked by scripts/verify_community.py in the pull request that adds the files; here the files are
# read as they stand in the checkout. Community evidence has a column of its own: the figures below are computed by
# skill_band on the community lines alone, per model, and are never added to a lab figure, a band or a gate. It
# ranks (it is evidence for choosing a model) and it never releases unattended work by itself (D36): a pair
# that is reliable only through it carries "community_only": true, and the runtime holds such a pair's output for
# review.
#
# A community FULL test counts only through the pool (community_rule; the reliability model, section 2): the pooled route is
# always on in this source, one fork's full test fills at most floor(runs x 2/3) of the counted lines of each case, so it never
# closes a pool alone, and a community pair is gated by its newest closed pool, with lines from at least POOL_MIN_CONTRIBUTORS
# contributors, none above POOL_MAX_SHARE of them. No one fork ranks a pair, however many full tests it submits, and none brings it
# back from `watch` after a Y change or an epoch: the current set clears `no current run` only with the same contributors.

COMMUNITY_NO_POOL = ("no closed community pool: a community test counts only through the pool, with lines from at least "
                     f"{POOL_MIN_CONTRIBUTORS} contributors, none above two thirds")
COMMUNITY_CAP = 30  # with-skill run lines one contributor adds to the community column of one skill and one model (the newest)
COMMUNITY_ROW_KEYS = LOCAL_ROW_KEYS + ("last_full_test",)


def community_strict_reading(root=ROOT):
    """The strict reading of a new community file (evidence_lines.community_file_problems): the models of the current gate
    file, the configured number of runs, and {model id: its adapter} for each listed model that has a route (its key is
    held by a key proxy) and an adapter. None for a tree with no gate file."""
    cfg = load_gate(root)
    if not cfg:
        return None
    entries = {}
    for listed in known_models(cfg):
        entry = model_entry(cfg, listed)
        if entry and entry.get("route") and entry.get("adapter"):
            entries[listed] = entry["adapter"]
    return {"models": set(known_models(cfg)), "runs": event_config(cfg)["runs"], "entries": entries}


def community_file_problems(path, root=ROOT, skill=None, strict=False, ref_root=None):
    """Why one community evidence file is not valid: the shape and the agreement of its three files
    (evidence_lines.community_file_problems), and the version file of the skill giving the event's content hash for
    its version (a skill edited locally is not evidence). strict=True reads it against the current gate file (a file
    about to be added, or new against the base); a dict is the reading itself; None reads it by its own event line.
    ref_root is the tree the gate file and the version file are read from, default root: the pull request's check passes
    the BASE commit's, so that a pull request cannot change the rules its own file is read by."""
    ref_root = ref_root or root
    parts = os.path.normpath(os.path.abspath(path)).split(os.sep)
    if skill is None and len(parts) >= 5 and parts[-3:-1] == ["evals", "evidence"] and parts[-5] == "skills":
        skill = parts[-4]
    reading = community_strict_reading(ref_root) if strict is True else (strict or None)
    problems = EVIDENCE_LINES.community_file_problems(path, root, skill, reading)
    if problems or skill is None:
        return problems
    event, _, _ = read_evidence_file(path)
    lines, _, _ = read_versions(os.path.join(ref_root, "skills", skill))
    if {l.get("version"): l.get("content_sha256") for l in lines}.get(event.get("version")) != event.get("content_sha256"):
        problems.append(f"line 1: content_sha256 is not the hash the version file gives for {event.get('version')}: "
                        "a locally edited skill is not evidence")
    return problems


def community_files(skill_dir):
    """The community evidence files (.jsonl) of a skill, oldest first by name."""
    folder = os.path.join(skill_dir, EVIDENCE_REL)
    if not os.path.isdir(folder):
        return []
    return [os.path.join(folder, n) for n in sorted(os.listdir(folder))
            if (EVIDENCE_LINES.community_ids(n) or (0, 0, 0, ""))[3] == ".jsonl"]


def community_manifest_of(path):
    """The manifest of a community evidence file when it is valid, else None."""
    try:
        with open(path[:-len(".jsonl")] + ".manifest.json", encoding="utf-8") as f:
            manifest = json.load(f)
    except (OSError, ValueError):
        return None
    return manifest if not EVIDENCE_LINES.manifest_problems(manifest) else None


def community_gaps(manifests):
    """{(repository id, caller workflow): [missing run numbers]} over the manifests of valid community files, for the
    groups that have any. The run number of a workflow counts up from 1 in the fork, so a number between 1 and the highest
    one submitted that no file carries is a run that was not submitted (a failed run that wrote no evidence is one too):
    a gap is flagged and never refused (decision D19). Attempts of one run share its number; see community_attempt_gaps."""
    seen = {}
    for m in manifests:
        seen.setdefault((m["repository_id"], m["workflow"]), set()).add(m["run_number"])
    gaps = {}
    for key, numbers in sorted(seen.items()):
        missing = sorted(set(range(1, max(numbers) + 1)) - numbers)
        if missing:
            gaps[key] = missing
    return gaps


def community_attempt_gaps(manifests):
    """{(repository id, caller workflow, run id): [missing attempts]} for the runs that have any: a run that was re-run is
    several attempts, and one that submits the best attempt and not the earlier ones is cherry-picking by re-run. An attempt
    between 1 and the highest one submitted of a run that no file carries is flagged, never refused."""
    seen = {}
    for m in manifests:
        seen.setdefault((m["repository_id"], m["workflow"], m["run_id"]), set()).add(m["run_attempt"])
    gaps = {}
    for key, attempts in sorted(seen.items()):
        missing = sorted(set(range(1, max(attempts) + 1)) - attempts)
        if missing:
            gaps[key] = missing
    return gaps


def community_other_callers(manifests):
    """{(repository id, caller workflow): number of files} for the forks that used a caller workflow other than the one
    file the guide names (evidence_lines.CALLER_WORKFLOW): the run numbers count per file, so another file is a count of its
    own. Flagged, never refused."""
    found = {}
    for m in manifests:
        if m["workflow"] != EVIDENCE_LINES.CALLER_WORKFLOW:
            found[(m["repository_id"], m["workflow"])] = found.get((m["repository_id"], m["workflow"]), 0) + 1
    return found


def community_manifests(root, names=None):
    """[(skill, manifest)] of every valid community file of the skills (default: all)."""
    found = []
    for name in names or skill_names(root):
        skill_dir = os.path.join(root, "skills", name)
        for path in community_files(skill_dir):
            if not community_file_problems(path, root, name):
                manifest = community_manifest_of(path)
                if manifest:
                    found.append((name, manifest))
    return found


def community_pool(root, skill_dir, authors):
    """({model id: [(event line, run lines)]}, {model id: info}) of a skill's valid community files, the newest
    COMMUNITY_CAP with-skill run lines of each contributor kept per model (the contributor is the owner of the fork the
    manifest names, which the attestation binds: several accounts or forks of one person remain a residual risk).
    A line dropped by the cap takes its place in the count of "capped"; the baseline lines of an event that keeps no
    with-skill line go with it. info: {"files", "contributors", "capped", "manifests", "who", "pool_events"}; "who" is {test id:
    the owner of the fork the test came from}, what the pooled gate counts contributors by, and "pool_events" the events of
    every valid file before the cap, which the pooled gate reads (pooled_state)."""
    skill = os.path.basename(os.path.normpath(skill_dir))
    loaded = {}
    for path in community_files(skill_dir):
        if community_file_problems(path, root, skill):
            continue  # the validator reports it; an invalid file is not evidence
        event, runs, _ = read_evidence_file(path)
        pairs = event_model_pairs(event)
        manifest = community_manifest_of(path)
        if not pairs or manifest is None:
            continue
        loaded.setdefault(pairs[0][0], []).append({
            "event": event, "runs": [l for _, l in runs if all(k in l for k in RUN_REQUIRED)],
            "who": manifest["repository"].split("/")[0].lower(),  # the attested fork's owner, never a git author
            "manifest": manifest, "name": os.path.basename(path)})
    pool, info = {}, {}
    for model, files in sorted(loaded.items()):
        kept, dropped = {}, 0
        by_who = {}
        for n, f in enumerate(files):
            for i, line in enumerate(f["runs"]):
                if line["variant"] == "with" and "platform" not in line:
                    by_who.setdefault(f["who"], []).append((str(f["event"].get("date")), str(f["event"].get("test")), f["name"], i, n))
        for who, found in by_who.items():
            found.sort()
            for _, _, _, i, n in found[-COMMUNITY_CAP:]:
                kept.setdefault(n, set()).add(i)
            dropped += max(0, len(found) - COMMUNITY_CAP)
        events = []
        for n, f in enumerate(files):
            keep = kept.get(n, set())
            has_with = any(l["variant"] == "with" and "platform" not in l for l in f["runs"])
            if has_with and not keep:
                continue  # the contributor's cap left nothing of this event with the skill
            runs = [l for i, l in enumerate(f["runs"]) if not (l["variant"] == "with" and "platform" not in l) or i in keep]
            events.append((f["event"], runs))
        pool[model] = events
        info[model] = {"files": len(files), "contributors": len({f["who"] for f in files}), "capped": dropped,
                       "manifests": [f["manifest"] for f in files],
                       "who": {f["event"]["test"]: f["who"] for f in files},  # whose fork a test came from: the pool's contributors
                       # every valid file as it stands, before the cap: the pooled gate reads these and applies the cap to its own
                       # counted lines in time order, so that a contributor cannot push an earlier line out of the pool
                       "pool_events": [(f["event"], f["runs"]) for f in files]}
    return pool, info


def community_status(root, name, config, authors, owners=None):
    """({model id: figures}, {model id: info}) of one skill's community evidence, or ({}, {}) when it has none. Each model's figures are the ones a
    lab model gets (skill_band on that model's lines, by the same rules, field signal included: three `failed` verdicts
    on the pair demote it here as they do a lab pair), computed from the community lines alone. The one difference from the
    lab: a community full test counts only through the pool (community_rule), so the gate is the newest closed pool's and a
    pair with no closed pool needs a test, whatever full tests one fork has submitted."""
    skill_dir = os.path.join(root, "skills", name)
    pool, info = community_pool(root, skill_dir, authors)
    found = {}
    lab_events = skill_evidence(skill_dir)
    for model, events in pool.items():
        # The pooled gate of this source: a community pool may use a lab baseline in force (the lab's is the most trusted) and
        # its own for the cases the lab lacks, and closes only with lines from POOL_MIN_CONTRIBUTORS contributors.
        rule = {"baseline_events": lab_events, "baseline_first": "other", "who": info[model]["who"], "cap": COMMUNITY_CAP,
                "pool_events": info[model]["pool_events"]}
        row = skill_band(root, skill_dir, as_subject(config, model), authors, per_model=False, events=events, pool_rule=rule,
                         owners=owners)
        found[model] = {key: row[key] for key in COMMUNITY_ROW_KEYS}
        found[model]["tests"] = len(events)
        found[model].update({k: v for k, v in info[model].items() if k not in ("manifests", "who", "pool_events")})
        if "pool" in row:
            found[model]["pool"] = row["pool"]
    return found, info


def community_section(root, names, config, authors, rows, owners=None):
    """The "community" section of the status: {"computed", "cap", "gaps", "run_gaps", "attempt_gaps", "other_callers",
    "skills": {skill: {model id: figures}}}, or None when none of the skills has a community file. The gaps are counted over
    the manifests of EVERY skill, whatever `names` is (the run numbers of a fork's workflow are one count across the skills it
    tested): "run_gaps" is the number of run numbers missing, "attempt_gaps" the number of attempts missing below the highest
    one submitted of a run (cherry-picking by re-run), "gaps" their sum, and "other_callers" the number of files from a caller
    workflow other than the one the guide names; each model's figures carry the ones of the forks that contributed to it.
    "community_only" is true when the model's community band is `reliable` and its lab band for the skill is not (no lab row,
    or any other band): such a pair is reliable only through community evidence, which ranks and never releases unattended
    work. Without history to read the field verdicts from (authors None) the figures are not computed; the gaps are, since
    they need none."""
    everything = community_manifests(root)
    if not any(skill in names for skill, _ in everything):
        return None
    manifests = [m for _, m in everything]
    run_gaps, attempt_gaps = community_gaps(manifests), community_attempt_gaps(manifests)
    others = community_other_callers(manifests)
    section = {"computed": authors is not None, "cap": COMMUNITY_CAP,
               "gaps": sum(len(v) for v in run_gaps.values()) + sum(len(v) for v in attempt_gaps.values()),
               "run_gaps": sum(len(v) for v in run_gaps.values()), "attempt_gaps": sum(len(v) for v in attempt_gaps.values()),
               "other_callers": sum(others.values()), "skills": {}}
    if authors is None:
        return section
    lab = {r["skill"]: r["models"] for r in rows}
    for name in names:
        figures, info = community_status(root, name, config, authors, owners)
        if not figures:
            continue
        for model, f in figures.items():
            mine = {(m["repository_id"], m["workflow"]) for m in info[model]["manifests"]}
            runs = {(m["repository_id"], m["workflow"], m["run_id"]) for m in info[model]["manifests"]}
            f["gaps"] = sum(len(run_gaps.get(key, ())) for key in mine) + sum(len(attempt_gaps.get(key, ())) for key in runs)
            f["other_callers"] = sum(1 for m in info[model]["manifests"] if m["workflow"] != EVIDENCE_LINES.CALLER_WORKFLOW)
            f["community_only"] = f["band"] == "reliable" and (lab.get(name, {}).get(model) or {}).get("band") != "reliable"
        section["skills"][name] = figures
    return section


def all_status(root=ROOT, only=None, local_base=None):
    """{"skills": [one row of skill_band per skill], "counts": {band: n}, "causes": {kind: n}, "gate": the
    configured gate}: everything computed from the evidence files, live. With local_base (the folder of
    local_evidence_base) a "local" section is added when any skill has local evidence there: {"folder",
    "skills": {skill: {model id: figures}}}, its own section, never mixed into the rows above. A "community" section
    is added when any skill holds a community evidence file (community_section): the column of community verified
    evidence, per skill and model, with the flag "community_only" and the number of "gaps"; it too is never mixed into
    the rows above."""
    names = [only] if only else skill_names(root)
    config = load_gate(root)
    authors = evidence_authors(root)
    owners = functools.lru_cache(maxsize=None)(lambda: repository_owners(root, authors))  # at most once, for this call alone
    rows = [skill_band(root, os.path.join(root, "skills", n), config, authors, owners=owners) for n in names]
    counts = {b: sum(1 for r in rows if r["band"] == b) for b in BANDS}
    causes = {k: sum(1 for r in rows if any(c["kind"] == k for c in r["causes"])) for k in CAUSE_KINDS}
    out = {"skills": rows, "counts": counts, "causes": {k: v for k, v in causes.items() if v},
           "gate": {k: config.get(k) for k in ("lab_models", "grader", "threshold", "tolerance",
                                               "measurement_version", "measurement_floor")}}
    if local_base:
        local = {n: found for n in names for found in [local_status(root, n, config, local_base)] if found}
        if local:
            out["local"] = {"folder": local_base, "skills": local}
    community = community_section(root, names, config, authors, rows, owners)
    if community:
        out["community"] = community
    return out


STAMP_INPUTS = ("skills", "evals")  # everything the snapshot tables are computed from (T33)
STAMP_RE = re.compile(r"^Generated at commit `[^`]*` by `python3 evals/eval_status\.py inventory --write`\.$", re.M)


def _num(value):
    return "n/a" if value is None else f"{value:.2f}"


def _cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def _field_cell(field):
    if field is None:
        return "not computed"
    mean = field.get("mean")
    return f"{field['uses']}, {field['judged']}, {_num(mean)}"


def short_kind(gate):
    """The cause kind of a gate that fails only on its third condition: "no platform rules" for a core skill's, else "no result gain"."""
    return "no platform rules" if gate.get("min_platform_rules") is not None else "no result gain"


def _sum_field(models):
    found = [m["field"] for m in models.values() if "field" in m]
    uses, judged = sum(f["uses"] for f in found), sum(f["judged"] for f in found)
    means = [(f["mean"], f["judged"]) for f in found if f["mean"] is not None]
    mean = sum(m * n for m, n in means) / judged if judged else None
    return {"uses": uses, "judged": judged, "mean": mean}


def _gate_cell(gate, threshold=0.8, tolerance=0.05):
    """passed or failed, with the two means "with vs baseline"; "not computed" when the gate has no result."""
    if not gate or gate.get("passed") is None:
        return "not computed"
    short = (not gate["passed"] and gate.get("with") is not None
             and load_measure().gate_passes(gate["with"], gate.get("baseline"), threshold, tolerance)  # the means hold, as in gain_failure
             and gate.get("min_result_gain") is not None and gate.get("gain_judged") is not False
             and (gate.get("result_gain") is None and gate.get("gain_note") == GAIN_NO_RESULT
                  or gate.get("result_gain") is not None and gate["result_gain"] < gate["min_result_gain"] - load_measure().FLOAT_SLACK))
    platform = (not gate["passed"] and gate.get("with") is not None and gate.get("min_platform_rules") is not None
                and load_measure().gate_passes(gate["with"], gate.get("baseline"), threshold, tolerance)
                and not platform_holds(gate.get("platform_rules"), gate["min_platform_rules"]))
    verdict = ("passed" if gate["passed"] else "failed") + (
        " (no result gain)" if short else " (no platform rules)" if platform else "") + (
        " (pooled)" if gate.get("note") == "pooled" else "" if gate.get("computed") else f" ({gate.get('note') or 'written'})")
    tail = (f", gain {gate['result_gain']:+.2f}" if short and gate.get("result_gain") is not None
            else ", gain not checked" if gate.get("gain_note") == GAIN_NOT_CHECKED else "")
    return f"{verdict}, {_num(gate.get('with'))} vs {_num(gate.get('baseline'))}{tail}"


def _community_cell(figures):
    """runs, mean and score of a pair's community evidence, with the marker of a pair that is reliable only through it."""
    if not figures:
        return "-"
    pool = figures.get("pool")
    return (f"{figures['runs']:g}, {_num(figures['mean'])}, {_num(figures['score'])}"
            + (f" (pool: {pool['cases_at_runs']} of {pool['cases']} cases at {pool['runs']} runs, {pool['contributors']} contributor(s))"
               if pool and not pool["closed"] else
               f" (pooled, {pool['contributors']} contributor(s))" if pool else "")
            + (" (community only)" if figures.get("community_only") else ""))


def stamp_commit(root, ref):
    """The 12-hex commit `inventory --write --commit <ref>` stamps, so that a snapshot made on a branch can name the head
    of the branch it lands on (a squash merge drops the branch's own commits; T33). Accepted only when skills/ and evals/
    (STAMP_INPUTS, everything the tables are computed from) at that commit are those of the working tree: no tracked
    difference, staged or not, and no untracked file git does not ignore. Refused with die (2: not a commit, not a git
    checkout, an option-like ref; 1: the inputs differ or cannot be compared), with nothing written. Strict on purpose
    (a changed test under evals/tests/ also refuses): the saving of a narrower list is not shown. Known limit: the field
    columns' contributor caps read authors from the history of HEAD (evidence_authors), which this does not compare; the
    repository merges by squash and keeps the pull request's author, so no figure changes in practice."""
    if ref.startswith("-"):
        die(f"--commit {ref!r} is not a commit. See --help.", 2)
    if git_out(root, "rev-parse", "--is-inside-work-tree") is None:
        die("--commit needs a git checkout; this folder is not one.", 2)
    full = git_out(root, "rev-parse", "--verify", "--quiet", ref + "^{commit}")
    if full is None or not full.strip():
        die(f"--commit {ref!r} names no commit in this checkout.", 2)
    full = full.strip()
    short = git_out(root, "rev-parse", "--short=12", full)
    short = short.strip() if short else full[:12]
    changed = git_out(root, "diff", "--name-only", full, "--", *STAMP_INPUTS)
    untracked = git_out(root, "ls-files", "--others", "--exclude-standard", "--", *STAMP_INPUTS)
    if changed is None or untracked is None:
        die(f"--commit {ref}: cannot compare skills/ and evals/ with {short} (git failed).", 1)
    files = [f for f in changed.splitlines() + untracked.splitlines() if f.strip()]
    if files:
        die(f"--commit {ref}: skills/ and evals/ differ between {short} and this working tree ({len(files)} file(s), the first "
            f"{files[0]}); a snapshot names a commit whose inputs are the ones it was read from. Regenerate it once the "
            "evidence is on that branch, or without --commit.", 1)
    return short


def inventory_block(root=ROOT, stamp=None):
    """The two snapshot tables of the reliability model's section 10, with the commit they were generated at:
    the band table (one row per skill, on the first lab model, the order of the summary row; its field column sums every
    model) and the model table (one row per skill and model that has any evidence, the lab models in order): the same
    band, cause, gate and figures for every model, computed by the same rules on that model's lines. Each row is that
    model's own; none decides for another."""
    data = all_status(root)
    config = load_gate(root)
    ref = subject_model(config)
    gate_limits = (config.get("threshold", 0.8), config.get("tolerance", 0))
    if stamp is None:
        head = git_out(root, "rev-parse", "--short=12", "HEAD")
        stamp = head.strip() if head else "none"
    lines = [f"Generated at commit `{stamp}` by `python3 evals/eval_status.py inventory --write`.", "",
             "| Skill | Version | Band | Cause | Score | Mean | Runs (N) | Last full test | Field: uses, judged, mean (self-reported) |",
             "|-------|---------|------|-------|-------|------|----------|----------------|-------------------------------------------|"]
    for r in data["skills"]:
        cause = r["cause"] or ""
        if r["pending"]:
            cause = (cause + "; " if cause else "") + "pending: " + ", ".join(r["pending"])
        last = r["last_full_test"]
        full_cell = "none" if not last else f"{last['date']}, " + (
            "passed" if last["passed"] else "failed" if last["passed"] is False else "incomplete")
        field = _sum_field(r["models"]) if r["field"]["computed"] else None
        lines.append(f"| `{r['skill']}` | {r['version'] or 'n/a'} | {r['band']} | {_cell(cause) or '-'} | {_num(r['score'])} | "
                     f"{_num(r['mean'])} | {r['runs']:g} | {full_cell} | {_field_cell(field)} |")
    c = data["counts"]
    lines += ["", f"Counts: {c['needs a test']} needs a test, {c['watch']} watch, {c['reliable']} reliable; "
              f"{len(data['skills'])} skills.", ""]
    rows = []
    community = (data.get("community") or {}).get("skills") or {}  # a column only once any skill has community evidence
    for r in data["skills"]:
        for model, m in sorted(r["models"].items(), key=lambda item: (item[0] != ref, item[0])):
            platforms = ", ".join(f"`{name}`: {_num(p['mean'])} ({p['runs']})" for name, p in sorted((m.get("platforms") or {}).items()))
            field = m.get("field", {"uses": 0, "judged": 0, "mean": None}) if r["field"]["computed"] else None
            rows.append(f"| `{r['skill']}` | `{model}` | {m.get('band') or 'n/a'} | {_cell(m.get('cause') or '') or '-'} | "
                        f"{_gate_cell(m.get('gate'), *gate_limits)} | {_num(m['score'])} | {_num(m['mean'])} | {m['runs']:g} | "
                        f"{_field_cell(field)} | {platforms or '-'} |"
                        + (f" {_community_cell((community.get(r['skill']) or {}).get(model))} |" if community else ""))
    for name, by in sorted(community.items()):  # a pair with community evidence and no lab evidence has a row of its own
        have = {m for r in data["skills"] if r["skill"] == name for m in r["models"]}
        for model, c in sorted(by.items()):
            if model not in have:
                rows.append(f"| `{name}` | `{model}` | n/a | no lab evidence | not computed | n/a | n/a | 0 | not computed | - | "
                            f"{_community_cell(c)} |")
    if rows:
        lines += ["| Skill | Model | Band | Cause | Gate: with vs baseline | Score | Mean | Lab runs (N) | "
                  "Field: uses, judged, mean (self-reported) | Platforms: mean (runs) |"
                  + (" Community verified: runs, mean, score |" if community else ""),
                  "|-------|-------|------|-------|------------------------|-------|------|--------------|"
                  "-------------------------------------------|------------------------|" + ("---|" if community else "")] + rows
    else:
        lines.append("Model table: no skill has lab or field evidence yet.")
    return "\n".join(lines)


def inventory_text(root=ROOT, stamp=None):
    """Return (current text, text with the tables regenerated; stamp names the commit in place of HEAD). Raises ValueError when the markers are missing."""
    path = os.path.join(root, INVENTORY_REL)
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        raise ValueError(f"cannot read {INVENTORY_REL}: {e}") from e
    a, b = text.find(BEGIN), text.find(END)
    if a == -1 or b == -1 or b < a:
        raise ValueError(f"{INVENTORY_REL} lacks the markers {BEGIN} and {END}")
    return text, text[:a + len(BEGIN)] + "\n" + inventory_block(root, stamp) + "\n" + text[b:]


def inventory_current(root=ROOT):
    """True when the snapshot tables are what would be generated now, the commit line aside."""
    text, new = inventory_text(root)
    return STAMP_RE.sub("", text) == STAMP_RE.sub("", new)


def main(argv, root=None):
    root = root or ROOT
    if not argv or argv[0] in ("--help", "-h"):
        print(__doc__)
        return 0 if argv else 2
    cmd, rest = argv[0], argv[1:]
    if "--help" in rest or "-h" in rest:
        print(__doc__)
        return 0
    opts, flags, i = {}, set(), 0
    while i < len(rest):
        if rest[i] in ("--skill", "--skill-dir", "--file", "--kind", "--cause", "--skills", "--models", "--date", "--class", "--model", "--commit", "--before"):
            if i + 1 >= len(rest):
                die(f"{rest[i]} needs a value.")
            opts[rest[i][2:]] = rest[i + 1]
            i += 2
        elif rest[i] in ("--write", "--check", "--close", "--json", "--go"):
            flags.add(rest[i])
            i += 1
        else:
            die(f"unknown option {rest[i]!r}. See --help.")
    skill = opts.get("skill")
    if skill is not None and (not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", skill)
                              or not os.path.isdir(os.path.join(root, "skills", skill))):
        die(f"no skill {skill!r} under skills/.")
    measurement_opts = {"kind", "cause", "skills", "models", "before"}
    if cmd != "measurement" and (set(opts) & measurement_opts or "--close" in flags):
        die("--kind, --cause, --skills, --models, --before and --close go with the measurement command. See --help.")
    if "class" in opts and cmd != "bump":
        die("--class goes with the bump command. See --help.")
    if "commit" in opts and (cmd != "inventory" or "--write" not in flags):
        die("--commit goes with inventory --write. See --help.")
    if "model" in opts and cmd != "gate":
        die("--model goes with the gate command. See --help.")
    if "date" in opts and cmd not in ("measurement", "bump", "migrate-versions"):
        die("--date goes with measurement, bump and migrate-versions. See --help.")
    if cmd == "bump":
        if not skill or flags or opts.get("file"):
            die("bump takes --skill <name> [--class x|y|z] [--date YYYY-MM-DD]. See --help.")
        try:
            line = bump(root, skill, opts.get("class"), opts.get("date"))
        except BaseMismatch as e:
            die(str(e), 2)
        except ValueError as e:
            die(str(e), 1)
        print(json.dumps({"skill": skill, **line}, indent=2))
        return 0
    if cmd == "migrate-versions":
        if skill or flags or opts.get("file"):
            die("migrate-versions takes no option but --date. See --help.")
        written, skipped = migrate_versions(root, opts.get("date"))
        print(json.dumps({"written": written, "skipped": skipped}, indent=2))
        return 0
    if cmd == "measurement":
        if skill or opts.get("file") or flags - {"--close"} or ("--close" in flags) == ("kind" in opts):
            die("measurement takes --kind <grader|execution|infrastructure|gate> or --close, with --cause \"<why>\" "
                "[--skills <a,b>|all] [--models <id,...>|all] [--before <status file>] [--date YYYY-MM-DD]. See --help.")
        if ("skills" in opts or "models" in opts) and opts.get("kind") != "execution":
            die("--skills and --models name what an epoch reaches: they go with --kind execution.")
        if ("before" in opts) != (opts.get("kind") == "gate"):
            die("--before names the status at the base commit and goes with --kind gate, which needs it.")
        split = lambda v: "all" if v in (None, "all") else [x.strip() for x in v.split(",") if x.strip()]
        try:
            new, out = measurement_change(root, opts.get("kind"), opts.get("cause"), split(opts.get("skills")),
                                          split(opts.get("models")), opts.get("date"), close="--close" in flags,
                                          before=opts.get("before"))
        except ValueError as e:
            die(str(e), 1)
        with open(os.path.join(root, GATE_REL), "w", encoding="utf-8") as f:
            f.write(format_gate(new))
        print(f"{GATE_REL} written. Add the entry below as a new file, docs/decisions/{decisions_file_name(out)}, in the same "
              "commit as the change (docs/decisions.md is closed; put the package id after the date if the change belongs to "
              "one, and see docs/decisions/README.md).", file=sys.stderr)
        print(json.dumps(out, indent=2))
        return 0
    if flags & {"--json", "--go"} and cmd != "interpreter":
        die("--json and --go go with the interpreter command. See --help.")
    if cmd == "interpreter":
        module = _interpreter_status()
        if module is None or skill or opts or flags - {"--json", "--go"}:
            die("interpreter takes --json and --go only, and needs evals/interpreter_status.py. See --help.")
        result = module.status(root)
        if "--go" in flags:
            print(json.dumps(result["go"], indent=2))
            return 0 if result["go"] and result["go"]["go"] else 1
        print(json.dumps(result, indent=2) if "--json" in flags else "\n".join(module.table(result)))
        return 0
    if "skill-dir" in opts and (cmd != "status" or skill or flags):
        die("--skill-dir goes with the status command alone, and not with --skill. See --help.")
    if cmd == "status":
        if "skill-dir" in opts:
            try:
                found = imported_status(root, opts["skill-dir"], load_gate(root), local_evidence_base())
            except ValueError as e:
                die(str(e), 2)
            print(json.dumps(found, indent=2))
            kept = local_evidence_files(imported_evidence_name(found["skill"]), local_evidence_base())
            for note in dropped_notes(found["skill"], kept):
                print(note, file=sys.stderr)
            return 0
        for name in [skill] if skill else skill_names(root):
            for note in dropped_notes(name, evidence_files(os.path.join(root, "skills", name))
                                      + local_evidence_files(name, local_evidence_base())):
                print(note, file=sys.stderr)
        out = all_status(root, skill, local_evidence_base())
        module = None if skill else _interpreter_status()
        if module is not None:  # the interpreter's own section, after the skills (it never moves a skill's band)
            out["interpreter"] = module.status(root)
        print(json.dumps(out, indent=2))
        return 0
    if cmd == "hash":
        if not skill:
            die("hash needs --skill <name>.")
        skill_dir = os.path.join(root, "skills", skill)
        platforms = {name: case_hashes(skill_dir, name) for name in platform_names(skill_dir)}
        print(json.dumps({"skill": skill, "content_sha256": content_hash(skill_dir), "version": skill_version(skill_dir),
                          "cases": case_hashes(skill_dir), **({"platform_cases": platforms} if platforms else {})}, indent=2))
        return 0
    if cmd == "evidence":
        if opts.get("file"):
            if os.path.basename(opts["file"]).startswith("field-"):
                problems = field_file_problems(opts["file"], root, skill)
            elif os.path.basename(opts["file"]).startswith("ix-"):
                standing, error, note = evidence_standing(root)
                inside = os.path.realpath(opts["file"]).startswith(os.path.realpath(root) + os.sep)
                state = standing(os.path.relpath(os.path.realpath(opts["file"]), os.path.realpath(root))) if inside else "unchecked"
                problems = ([error] if error else [EDITED_TEXT] if state == "edited"
                            else EVIDENCE_LINES.interpreter_file_problems(
                                opts["file"], EVIDENCE_LINES.interpreter_strict(root) if state == "new" else None))
            elif os.path.basename(opts["file"]).startswith("community-"):
                standing, error, note = evidence_standing(root)
                inside = os.path.realpath(opts["file"]).startswith(os.path.realpath(root) + os.sep)
                state = standing(opts["file"]) if inside else "unchecked"
                problems = ([error] if error else [EDITED_TEXT] if state == "edited"
                            else community_file_problems(opts["file"], root, skill, strict=state == "new"))
            else:
                standing, error, note = evidence_standing(root)
                if note:
                    print(f"Note: {note}", file=sys.stderr)
                inside = os.path.realpath(opts["file"]).startswith(os.path.realpath(root) + os.sep)
                state = standing(opts["file"]) if inside else "unchecked"  # a person's local file is no part of the checkout
                problems = ([error] if error else [EDITED_TEXT] if state == "edited"
                            else evidence_file_problems(opts["file"], root, skill, strict=state == "new"))
            found, checked = ({opts["file"]: problems} if problems else {}), 1
        else:
            found, checked = evidence_problems(root, skill)
        for path, problems in found.items():
            for problem in problems:
                print(f"{path}: {problem}", file=sys.stderr)
        print(json.dumps({"files": checked, "problems": found}, indent=2))
        return 1 if found else 0
    if cmd == "gate":
        if not skill:
            die("gate needs --skill <name>.")
        config = load_gate(root)
        if opts.get("model"):  # the gate on another model's lines (the model's section 10)
            if not MODEL_RE.fullmatch(opts["model"]):
                die(f"--model {opts['model']!r} is not a model id.")
            config = as_subject(config, model_id(config, opts["model"]))
        skill_dir = os.path.join(root, "skills", skill)
        out = gate_of(skill_dir, config)
        route = pooled_state(root, skill_dir, config, skill_evidence(skill_dir)) if skill_version(skill_dir) else None
        if route:  # the pooled route (lab evidence), present only when the model's evidence holds a quick line
            out["pool"] = pool_row(route)
        print(json.dumps(out, indent=2))
        return 0
    if cmd == "inventory":
        if len(flags) != 1:
            die("inventory needs exactly one of --write or --check.")
        stamp = stamp_commit(root, opts["commit"]) if "commit" in opts else None
        try:
            text, new = inventory_text(root, stamp)
        except ValueError as e:
            die(str(e), 1)
        current = STAMP_RE.sub("", text) == STAMP_RE.sub("", new)
        if "--check" in flags:
            if not current:
                print(f"{INVENTORY_REL}: the snapshot tables are behind the evidence; a pull request of their own "
                      "regenerates them: python3 evals/eval_status.py inventory --write", file=sys.stderr)
            print(json.dumps({"current": current}))
            return 0 if current else 1
        if text != new:
            with open(os.path.join(root, INVENTORY_REL), "w", encoding="utf-8") as f:
                f.write(new)
        print(json.dumps({"written": text != new, "counts": all_status(root)["counts"]}))
        return 0
    die(f"unknown command {cmd!r}. See --help.")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
