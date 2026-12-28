<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/brand/readme-banner-dark.png">
    <img src=".github/brand/readme-banner-light.png" alt="openhora" width="100%">
  </picture>
</h1>

**Run your work processes with AI, on the model you choose, with nothing leaving without your approval.**

multi-AI · spending limits · self-hosted

Harness-agnostic skills, agents and flows that let an AI run your work processes: business, product, brand, design, engineering, delivery, marketing, and AI inside the product. A skill reads and writes artifacts in the target project's `docs/` folder, so later phases, other skills and other people find what earlier ones produced.

The skills, their areas and how each one stands under the reliability model are listed in [docs/inventory.md](docs/inventory.md); the areas and how they chain are in [docs/area-map.md](docs/area-map.md). The rules every file follows are in [AGENTS.md](AGENTS.md).

## Principles

The fourteen principles of [AGENTS.md](AGENTS.md), in one line each (when two pull apart, AGENTS.md gives the order that decides):

1. **Harness-agnostic core.** Skills, agents, shared files, contracts, templates and providers name no AI tool, its folders or its tool names.
2. **Open-closed adapters.** Everything specific to one AI tool lives in `adapters/<harness>/`; adding a harness never edits the core.
3. **Write for the weakest model you will run.** One default path, a template for every output, criteria for every judgment, scripts for anything deterministic, and every fact traced to a source.
4. **Artifacts over invocation.** A capability never invokes another skill; it reads and writes artifacts. Only flows invoke skills, and `core-orchestrator` routes a request without doing the routed skill's work.
5. **Never assume; ask.** A decision that belongs to the user and is not recorded is asked, with a recommended answer.
6. **English only.** Every file in this repository is written in English.
7. **Parallel by default.** Independent work (eval runs, checks, research, agents with separate scopes) runs at the same time; work runs in sequence only when one step needs another's result, a shared resource cannot be used concurrently, or a rate limit forces it.
8. **Shared core, projects outside.** The repository holds only the workbench: nothing that identifies a project that uses it, and none of its work data. Examples and fixtures use fictional names and `.example` hosts.
9. **Proof decides.** A skill's standing, the model it runs on and what it may do unattended are decided by recorded evidence, never ticked by hand; evidence holds for the pair of model and adapter it was measured on.
10. **A claim says what it rests on.** A published result names its model, adapter, measurement version, date and number of runs, is published whether it passed or not, and states a band, never a bare number the evidence cannot carry.
11. **Hard limits live in code.** What must never happen (a side effect without the approval of its exact content, a credential inside a run) is prevented by code or by structure, never by a prompt or a test.
12. **A change pays for what it can reach.** A change invalidates only the layer it touches and only the cases, skills, models and adapters it can affect.
13. **A saving must exceed its loss of safety.** A cheaper test or a lighter rule is accepted only when what it saves is clearly more than the safety it gives up, and both are stated.
14. **Adopt before building.** What exists, is solid and is open is adopted behind an adapter or a provider; the workbench builds what links the pieces: the proof, and what the proof decides.

## Layout

```
skills/<name>/      one folder per skill, flat; the prefix is the area (biz, product, brand, design, eng, ops, mkt, ai, core, asst, flow)
agents/             five harness-neutral agents for delegated work: explorer, implementer, researcher, reviewer, social-manager
shared/references/  security.md, the one cross-cutting reference, and platforms/: one reference and one data file per social platform
shared/scripts/     the one source of every script more than one skill carries; scripts/sync_copies.py writes the copies
contracts/          what skills read and write in a target project: project-layout.md, state.md, environment.md, runtime.md, secrets.md, vote-data.md
providers/          native implementations of requirement classes, resolved by providers/resolve.py: reader:email, publisher:<platform>,
                    messenger:<platform>, sender:email, scheduler:job, store:runtime, integration:vcs, integration:issue-tracker, integration:documents
                    (Notion and Google Drive files as sources), integration:calendar, integration:tasks, converter:document (the container that turns a source into text), exporter:document (the container that renders a CSV, workbook, Word or PDF file),
                    script:project (the container a project's own script runs in), model:text, writer:calendar|mailbox|files|tasks (the writes to the person's own accounts) and providers/accounts/ (their authorization);
                    the full list and the interface are providers/CONTRACT.md
templates/          capability.SKILL.md, flow.SKILL.md and agent.md, used by scripts/new-skill.sh
packs/              installation subsets: default (every area but the optional ones), all, assistant, business, brand, design, planning, code, marketing, content
adapters/           one folder per AI tool: claude-code and agents-dir install the skills; api implements the run-agent.sh contract (one model call, no tools), which no runtime of the core calls today;
                    openclaw is documentation only (the runtime's MCP mode from an OpenClaw gateway), not an adapter
evals/              the eval harness: eval_run.py (the runner), executor.py and container/ (every run executes in a container),
                    eval_status.py (status, hashes, the inventory table), eval-gate.json (models, grader, gate, measurement version),
                    run_attempts.py, evidence_lines.py, local_models.py, interpreter_status.py and interpreter/ (the interpreter's corpora and evidence),
                    image-lock.json (the published eval image), community.json (community evidence), tests/
scripts/            repository tooling: validate.py, security_scan.py, sync_copies.py, owner_table.py, architecture_tables.py, new-skill.sh,
                    install-hooks.sh, select_skills.py, stage_skills.py, test_dirs.py, doctor.py (with doctor_ops.py: `--unattended`), evidence.py,
                    verify_community.py and community_pack.py (community evidence), image_lock.py (the eval image's lock file),
                    update_prices.py (the price table), skill_import.py (a skill from outside: fetch, check, vet, test), redact.py,
                    build_demo.py and demo_fixtures.py (the interface's demo mode), select_tests.py, shard_tests.py and test_slots.py (which tests run, in which
                    shards, how many at once), skill_catalog.py, interpreter_corpus*.py and pytest_plugins/ (AGENTS.md, "Layout", lists them all)
runtime/            the task runtime: a request becomes tasks, each task runs one skill in the eval container (or, for a step task, code
                    with no model), a person decides through pending decisions; lab.py is the one file that imports the eval runner,
                    ops.py the operations, cli.py the shell (runtime/README.md lists the modules)
interface/          the local interface the runtime's service serves: a city of the projects and each project's building, with its agents,
                    their drawers, the decision cards, the place panels and the control room, the world with a twin list for the keyboard; vendored
                    libraries only, no build step, and a demo mode with fictional data and no service (interface/README.md)
site/               the public website: static pages, its own styles and fonts, its tests and tools (site/README.md); its Interface page embeds
                    the demo, which is built into site/demo/ at deploy time by scripts/build_demo.py and is not committed
netlify.toml        how Netlify publishes site/ (the build command and the response headers, the content security policy among them)
flows/              one data file per flow: the tasks, their written dependencies and parameters, read by the task runtime (a project's own are docs/workbench/flows/ in the project)
.github/            CI workflows, the code owners file, the dependency-update configuration and brand/ (the banner and social images, the mark)
.githooks/          the versioned pre-commit hook
docs/               area map, decisions/ (one file per entry; decisions.md is the closed record), inventory, backlog, and architecture notes (plans, reviews, findings, the platform pages)
```

## The task runtime

The runtime (`runtime/`, [layer page](docs/architecture/platform/runtime.md), contract in [contracts/runtime.md](contracts/runtime.md)) turns a request into a plan the person approves by its hash, then runs each task in the container its skill was proven in. What a project gives it and how it runs:

- **Sources.** A project reads uploaded files (PDF, Word, spreadsheet, presentation, CSV, HTML, text), Notion pages and Google Drive files (chosen in Google's Picker, `drive.file` scope, files only) that sit, as immutable versions, in a sources folder (`sources_dir` of `runtime.json`) a run never sees whole. The planner reads a catalog built from the converted text and names, for each task, the sources it needs; the plan shows them. [sources.md](docs/architecture/platform/sources.md).
- **Model choice.** A request, a task or an area agent names a model of `evals/eval-gate.json`, or `auto`, which picks the cheapest model on which the skill is `reliable`; a model the person names runs, supervised unless it is proven. Fixing a model on an agent that works in an autonomous mode needs the person's consent for that agent. [contracts/runtime.md](contracts/runtime.md), "The choice of the model".
- **Step tasks.** A task can be a step that code runs with no skill and no model: `ingest` (import or refresh a source), the exports below, `write-back`, `project-script`, `publish-post`, `send-email` and the writes to the person's own calendar, mail, files and tasks. [runtime.md](docs/architecture/platform/runtime.md).
- **Outputs.** A task's result becomes a CSV file, a workbook, a Word document or a PDF in `docs/outputs/`, made in a container with no network (a cell that starts like a formula is written as text); a project document can replace a Notion page only after the person approves the hash of the exact content, in the terminal, on the page, or on a messaging app the project allows. The converter flags text a person cannot see in a source. [outputs.md](docs/architecture/platform/outputs.md).
- **Flows.** A flow file holds tasks (skills or steps), their dependencies, parameters the request fills in and the dates `{today}` and `{week}`; a project keeps its own in `docs/workbench/flows/`, and an approved plan can be saved as one. A flow can run on a schedule as a **routine**, which fires nothing until the person approves the hash of its exact content and stops to ask when anything it hashed changes. [contracts/runtime.md](contracts/runtime.md), "Flows" and "Routines".
- **Project scripts.** A project's own script runs as a step, in a container with nothing of the machine in it. The plan's hash covers the script's sha256, its lock file and the destinations it may reach; a changed file never runs, and the step is never started unattended. [scripts.md](docs/architecture/platform/scripts.md).
- **Messaging and accounts.** The messaging bridge (`runtime/messaging.py`) lets a listed sender on Telegram, Discord, WhatsApp or e-mail read and ask; its channel policy is closed by default and every widening is accepted by hash. Conversation is on by default, and starts once you accept the project's configuration, which names the company: a message written in words is sent, as written, to an AI service of another company (today DeepSeek, served by DeepInfra through OpenRouter), which may keep it. The text of a card that waits for a decision may go with it, and a message that asks for work also goes to the AI that does the project's work. Buttons and slash commands do not use the conversation's AI service, and `/conversation off` turns it off. Each sender is told this before their first message in words is sent. Web research needs a group. A change to the person's own calendar, mail, files or tasks is made only after the person approves the card of its exact content. [messaging.md](docs/architecture/platform/messaging.md), [contracts/runtime.md](contracts/runtime.md), "The messaging bridge".
- **Project settings.** Where a person accepts the settings, chooses people, limits and folders, and connects an account today. [docs/project-settings.md](docs/project-settings.md).
- **Running unattended.** Secrets for a machine with no desktop session (a credentials directory), retention of old runs and source versions, the sweep of orphan containers, one writer at a time for a synced sources folder, and `python3 scripts/doctor.py --unattended`. [unattended.md](docs/architecture/platform/unattended.md).
- **Community evidence.** Anyone can test a skill on a model the maintainer has not tested, with their own keys, in a fork; the attested result ranks the model and never releases work on its own. [docs/community-evidence.md](docs/community-evidence.md).

## Install

Each adapter documents its own install in its `README.md`. Without `--pack`, the `default` pack installs every area except the optional ones (`packs/README.md`).

- **Claude Code**: `bash adapters/claude-code/install.sh [--pack <name>]` builds a plugin and links it where Claude Code loads it.
- **Codex, Cursor, Cline, OpenCode, OpenClaw and any tool that reads `~/.agents/skills/`**: `bash adapters/agents-dir/install.sh [--pack <name>] [--project <dir>]`.

Both installers put `shared/references/` and `providers/` beside the skills, print `WORKBENCH_ROOT=<path>` on stderr (the folder to set as `WORKBENCH_ROOT`; they set it nowhere) and take `--uninstall`. That installed root serves the providers only, with no `scripts/`: recording a use needs the checkout's path in the `Workbench root:` line of the project's state file. The `api` adapter installs nothing: it implements the tool-free `run-agent.sh` contract (`contracts/runtime.md`), which no runtime of the core calls today.

Which requirement classes the environment satisfies: `python3 scripts/doctor.py`.

## Checks

```bash
python3 scripts/validate.py                 # conventions: names, frontmatter, the artifact contract, eval cases, harness names in the core
python3 scripts/security_scan.py --strict   # secrets, hidden text, unsafe script patterns, undeclared side effects
bash scripts/install-hooks.sh               # once per clone: enables .githooks/ (--check, --uninstall)
```

The pre-commit hook runs `validate.py`, then `security_scan.py --strict`, then a fast set of tests: the guards and the tests named for each file the commit touches (`select_tests.py --direct`); `WB_HOOK_FULL=1 git commit` runs the full selection instead. The tests need [uv](https://docs.astral.sh/uv/). CI runs the same checks in its `validate` and `tests` jobs, and `tests` runs the selection of the tests that the pull request can reach, in six shards (the whole suite once a day and on demand), beside the `python39` shards and the live jobs (`container`, `converter`, `renderer` and `go`, the reusable workflow `.github/workflows/live-jobs.yml`, which run by path on a pull request and every night); a draft pull request runs only `validate` and `changes`, and its `tests` is red until it is marked ready. A nightly run (`.github/workflows/nightly.yml`, every day at 06:17 UTC, on the branch the repository variable `NIGHTLY_REF` names, else the default branch) runs the whole suite with the full fuzz in three shards, and the `python39` list in full in six shards.

A new skill starts from `bash scripts/new-skill.sh --name <prefix-name> --kind capability|flow --area <area>`; `AGENTS.md`, "Adding a skill", has the rest.

## How a skill is judged

Every skill is tested in the lab: its eval cases (`skills/<name>/evals/evals.json`) run in a container, with the skill and without it, and a grader judges each assertion. Under the reliability model ([docs/architecture/reliability-model-2026-10-02.md](docs/architecture/reliability-model-2026-10-02.md)), a skill is ranked by the evidence of the tests it has passed rather than by a single pass: a full test (`python3 evals/eval_run.py --skill <name>`) runs every case and evaluates the gate on each model of `lab_models` in `evals/eval-gate.json` (the mean with the skill at the threshold or above, and not below the baseline without the skill by more than the tolerance); a partial test (`--cases <ids>`) carries a small change; each run leaves an evidence line, and the skill's band (`reliable`, `watch` or `needs a test`) is computed from that evidence, never ticked. `python3 evals/eval_status.py status` prints each skill's band with its cause and the command that clears it. Check a skill's cases without calling a model with `python3 evals/eval_run.py --skill <name> --check-cases`.

## Status

What is built and how each skill stands: [docs/inventory.md](docs/inventory.md). What remains: the issues labelled `backlog`, indexed in [docs/backlog.md](docs/backlog.md), and the plan in `docs/architecture/final-plan-2026-10-02.md` (removed on 2026-10-14; `git show d3e60770:docs/architecture/final-plan-2026-10-02.md`).
