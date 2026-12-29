## 2026-12-29: a run started by hand stops at the daily limit (run-next-daily-limit; approved by the maintainer)

**Decision.** At an agent's daily limit (runs or dollars) `run-next`, and `run-task` typed by a person, start nothing and say which limit was reached. `--past-the-limit` starts that one run. A round of the service, the router and a question are unchanged.

**Why.** A start by hand asked for no cap. With the day's dollars gone, each one could still spend up to the limit of one run, with no end in the day. `run-next` is also often typed by an assistant, not by the person, so going past a limit has to be said.

**What it changes for a project with no limit written.** An agent's limit that is not written is 0, never unlimited. A round already held such an agent's tasks; `run-next` ran them. From this version it does not: the answer says `0 runs of today` (or dollars) and names, after the sentence, the key to write (`max_runs_per_day` or `max_usd_per_day` in `docs/workbench/runtime.json`) and the flag. To go on, write the limit and accept the file, or start one run with `--past-the-limit`.

**Choices of the package.**

- `run-next` passes over a task held at a limit and takes the oldest one that may start, as a round does and as `run-next` already does with a full slot. It says the limit when nothing else may start.
- A start by hand asks for the two limits alone. `run-next` still runs a stopped agent's task, and a task on a route no manifest bills.
- With no area agents nothing changes. A step task calls no model and is not held.

**Rejected.** Saying the limit and starting all the same. Leaving it and writing one sentence in the settings guide.
