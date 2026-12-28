# agents-dir adapter

Installs the selected pack of skills into `~/.agents/skills/`, the directory that Codex, Cursor, Cline, OpenCode, OpenClaw and most tools following the Agent Skills standard scan. Nothing is generated; each skill folder is symlinked (or copied with `--copy`).

```bash
bash adapters/agents-dir/install.sh                # pack "default", user-level
bash adapters/agents-dir/install.sh --pack all     # optional areas too
bash adapters/agents-dir/install.sh --project .    # project-level: ./.agents/skills
```

## The list of skills

A tool shows its model the name of each installed skill and, within a room of its own, the description that says when to use it. Measured on 2026-12-28, with no model call: a local stand-in for the provider received the tool's request, which holds the list. The home was empty, the key a placeholder and every other address closed.

| Tool | Setting | Pack | Descriptions that arrive whole |
|---|---|---|---|
| OpenCode 1.19.4 | its own | each of the 10 packs | all (`default` 56 of 56) |
| Codex 0.180.0 | its own | `default`, `code` | none: names only |
| Codex 0.180.0 | `omit_skill_descriptions = false` | `default` | none: all 56 arrive cut |
| Codex 0.180.0 | the same | `code` | 11 of 11 |
| Codex 0.180.0 | the same, and `max_context_tokens = 10000` | `default` | 56 of 56 |

To give Codex the descriptions, add these two keys to its settings (`~/.codex/config.toml`), each inside its table when the table is already there, and restart Codex. Pasting the block beside an existing `[features]` or `[skills]` table makes the file invalid. The installer does not write it:

```toml
[features]
omit_skill_descriptions = false
[skills]
max_context_tokens = 10000
```

- Codex was run with a model name it does not know, where its limit for the list is 8,000 characters. With a model it knows, the limit is 2% of the context.
- Codex's own page says the same of its default: from 0.176.0 the list has only names and places (<https://learn.chatgpt.com/docs/build-skills>, read 2026-12-28).
- Not measured: Cursor, Cline and OpenClaw, which the workbench runs none of.

## Limitations

- Agents (`agents/`) are not installed by this adapter: agent formats differ per tool. Add a dedicated adapter when a tool's subagent format is needed.
- The shared references are installed beside the skills, in `<skills folder>/../shared/references` (a link, or a copy with `--copy`), so a skill's `../../shared/references/<file>` resolves by the installed path. The `shared` folder holds the installer's marker file (`.installed-by-openhora`); a `shared` folder the installer did not make, one that holds only the marker it wrote before the rename (`.installed-by-ai-workbench`) included, is left alone and reported, and the run exits 1.
- The providers are installed beside the skills too, in `<skills folder>/../providers`, so that `python3 <workbench root>/providers/resolve.py --class <class>` finds them. The folder holds the marker file and, by default, one link per entry of the checkout's `providers/`; with `--copy` it holds the files git tracks there, without the folders named `tests`. A `providers` folder the installer did not make is left alone and reported, the skills and the shared references are still installed, and the run exits 1. A checkout with no `providers/resolve.py`, or missing a file git tracks there, installs no providers, leaves an earlier `providers` folder as it was, and exits 1. `--uninstall` removes it.
- `--copy` takes only the files git tracks, of the skills and the shared references as well as of the providers (a file git does not track is never copied: it can hold a secret). So it needs a git clone of the workbench. Where git lists no file (a downloaded ZIP, or a copy placed inside another repository), the run says so in one line, installs and changes nothing, and exits 1: run it again without `--copy` (links, which work from a ZIP), or install from a git clone. A new skill is copied once git tracks it.
- A folder is built under a temporary name (`.openhora-tmp.*`) and renamed into place, so that a run that stops midway leaves nothing the next run would not recognise; the next run removes it. A folder of such a name that is neither empty nor marked (two installs run at once can leave one) is named in one line and left for you to remove.
- The install prints `WORKBENCH_ROOT=<path>` on stderr, the parent of the skills folder (it holds `skills/`, `shared/` and `providers/`), and gives it as `workbench_root` in the JSON on stdout and in `--dry-run`. Where the `providers` folder there is not one the installer made, nothing is printed and `workbench_root` is `null`. Set that variable yourself; the installer sets it nowhere and writes it to no file. Check it with `python3 scripts/doctor.py --root <path>`.
- The installed root serves the providers. It holds no `scripts/`, so recording a use (`scripts/evidence.py`, in the block of a project's instruction file) needs the checkout: write the checkout's path in the `Workbench root:` line of the project's state file.
- One pack is installed at a time: installing a pack removes what an earlier pack installed and this one does not select (a dangling link to a renamed skill included), and `--uninstall` removes everything the installer made, whatever pack installed it.

## Evals

`eval_run.py` creates the case folder (`--cwd`) in a temporary folder outside the repository and moves it into `evals-workspace/` afterwards, so a model that walks up from it finds no workbench; the adapter only needs to locate itself by its own path, which it does. `run-prompt.sh` implements the eval contract with OpenCode (`opencode run --format json`) by default, or any CLI through `RUN_PROMPT_CMD` (`{prompt_file}`, `{model}`, `{cwd}` placeholders, filled with shell-quoted values; such a command's text is the reply and its tokens are unknown). It installs nothing: the eval runner has copied the skill under test (in a run with the skill only) and a case's dependency skills into `.agents/skills/` of the case folder before it starts, through `scripts/stage_skills.py`, never linked, so a run that approves every tool cannot edit the workbench. The runner, not this script, refuses a case folder that carries a name of `settings` in `eval.json`: `.agents/`, `.opencode/`, `opencode.json[c]`, and what the default runner also reads at project level, another tool's skills folder and instruction file and its own older instruction file. A run leaves `response.md`, the assistant's last message, which is the reply the grader is given; `stream.jsonl`, the runner's event stream, never shown to the grader; and `timing.json`, with the tokens and the cost the step events report and two lists of skills: `skills_loaded` (the skill tool, or a `read`, `grep` or `bash` input that names the `.agents/skills/<name>/SKILL.md` of a single skill: a command or a grep over several skills' `SKILL.md` loads none of them: an under-report, both are used), which the runner records as whether the skill under test was invoked, and `skills_used` (R12), every skill whose folder a command, a path or a pattern input names (a script run by its path, a reference read, a listing; a write's content, an edit's text and a subagent's prompt are not read), a superset of the first, which the runner records as `used` in the run's `timing.json` only; a follow-up run that ran a script without reading the skill's text is used and not loaded. Without `--allow-web` the page-fetch tool is denied, so every model has the same tools on a case without the web. `run-prompt.sh` and `eval.json` are in the measurement fingerprint, and `adapter.json` is not: a change to either of the two is committed as one of the three kinds of measurement change (`AGENTS.md`, "Writing standard"). With `--no-tools` the default runner makes one call with no tool at all, for the light router: every permission is denied, the agent `plain` replaces the runner's coding prompt and the session has a title, so no second request makes one; it takes neither `--allow-web` nor `RUN_PROMPT_CMD`, and it enforces no cost cap. It runs only inside the eval container that `evals/eval_run.py` starts (the image sets `WB_EVAL_CONTAINER=1`; the script refuses to start without it), since the default runner approves every tool: the container is the boundary. The runner's provider key is named in the model's entry in `evals/eval-gate.json` (`models[<id>].pass_env`) or with `eval_run.py --pass-env`. The adapter replaces `HOME` (and the XDG configuration and data folders) with a temporary folder that it removes when the run ends, so the commands of a model run through it see an empty home; the other lab model's adapter does not, and its commands see the container's own home (`/home/eval`). The two homes differ and both are inside the container: neither is the home of the person who runs the evals, and a case must not depend on what a home holds. No connectors or MCP servers load while the throwaway home is used (the default; `RUN_PROMPT_KEEP_HOME=1` keeps the container's home and loses that guarantee). The default runner also loads skills from the user-level skill folders of other tools: in the container the throwaway home holds none, and the runner checks that a run without the skill names no path that holds it.

A model run through this adapter has its own band, gate and score like any other (the reliability model, section 5); its runs are made with the skill only by default, and a full test runs the baseline on the first model of the test (the reliability model, section 2): `--baseline-on <model>` adds one for this one. A run made with a stand-in runner, such as this adapter's tests and the container job, is not evidence: its files go to a scratch tree inside the run folder, never into a skill's evidence folder.

## A model through OpenRouter

The floor model of the eval gate is `openrouter/deepseek/deepseek-v4.1-flash` since 2026-10-01 (and, since 2026-11-05, `openrouter/openai/gpt-6-luna` is a lab model through this adapter too, pinned to `azure`; opencode 1.19.4 carries it, 1.18.32 did not) (it was `openrouter/deepseek/deepseek-v3.2`), set in `evals/eval-gate.json` (`models`, `lab_models`) with this adapter and the key variable `OPENROUTER_API_KEY`, so `eval_run.py --skill <name>` needs no model flag. It is served by one pinned provider (`provider_pin` of its entry), not by whichever provider OpenRouter picks. The runs recorded on this model's tier before 2026-09-28 used `claude-haiku-4-5-20251001` (35 runs, through the claude-code adapter) and `openrouter/deepseek/deepseek-v3.2` (6 runs, through this adapter), read from `evals-workspace/*/iteration-*/benchmark.json` on the maintainer's machine. OpenCode had no stored credentials (`opencode auth list`: 0), so the OpenRouter key came from the shell environment. Since the containment of 2026-09-27, `eval_run.py` passes only an allowlisted environment and this adapter uses a throwaway home, so the key must be named explicitly:

```bash
# OPENROUTER_API_KEY from the environment settings, or stored once in the OS secret store:
#   uv run --with keyring==25.7.0 keyring set openhora openrouter
# --pass-env reads it from there when it is not exported (contracts/secrets.md): this adapter registers
# the key in the "secrets" list of its adapter.json; the name to pass stays in evals/eval-gate.json.
python3 evals/eval_run.py --skill <name>
# the same, spelled out (what evals/eval-gate.json supplies: a model's adapter and key come from its entry in "models"):
python3 evals/eval_run.py --skill <name> --model <first-lab-model-id> --model openrouter/deepseek/deepseek-v4.1-flash
```

The key named in a model's entry (`pass_env`) is for that model's runs only; another model's runs and the grader never see it. The other lab model and the grader run through the claude-code adapter on the user's own account (decided 2026-09-28).

Both keys this adapter registers, `OPENROUTER_API_KEY` and `DEEPSEEK_API_KEY`, are declared `"billing": "metered"` in `adapter.json`: a runtime run on a model through either is counted against the project's dollars per day, and the cost `timing.json` carries is kept as the run's cost (`contracts/secrets.md`, "How a credential is billed"). A model on the person's own machine (below) needs no key; an adapter for it declares `"login_billing": "free"`, which this one does not yet, so the runtime has no billing to count such a run by and its dispatcher does not start it (it never guesses a cap).

**Where the key lives during a run: in the key proxy, never in the run (since 2026-10-03).** Twice in phase D a model run through this adapter ran `env` inside the container and printed its own key into its transcript; the runner redacted it from everything stored, but the value had reached the model's context. Now the eval executor starts the key proxy (`evals/container/keyproxy/`), a container of its own on the eval network beside the egress proxy, with the key in its environment, and a floor run container gets `OPENROUTER_API_KEY=held-by-the-eval-key-proxy` (a placeholder) and `OPENROUTER_BASE_URL=http://wb-eval-keys-<definition hash>:8890/api/v1`. When the model id is `openrouter/<vendor>/<model>` and `OPENROUTER_BASE_URL` is set, `run-prompt.sh` writes `provider.openrouter.options.baseURL` into the throwaway home's `opencode.json`; OpenCode 1.18.32 passes it to its OpenRouter SDK, which then calls `<baseURL>/chat/completions` with the placeholder as its bearer token (both read in the binary the image ships). The key proxy drops that header, adds the real one, pins the provider of each chat completion to the one the route names (`deepinfra`, chosen because the account's data policy excludes DeepSeek's own endpoint), with fallbacks off, so that every floor run is served by one provider, and forwards the call over HTTPS, through the egress proxy, to `openrouter.ai` and its `/api/v1/` path only; it streams the answer back as it arrives and logs no header. A model can still spend the key through the proxy, so the credit limit on the key stays the cap; it can no longer read it. A custom runner (`RUN_PROMPT_CMD`) gets the same two variables and must use the base URL itself. `DEEPSEEK_API_KEY` (a model id `deepseek/<model>`) is not held by the proxy and still travels into the run.

**Web search and the Exa key (since 2026-11-12).** With `--allow-web` the adapter sets `OPENCODE_ENABLE_EXA=1`. opencode 1.19.4 then calls Exa's search service, and reads `EXA_API_KEY` from its environment: with it, the call carries the key; without it, the call goes to Exa's free endpoint, which answered HTTP 429 to every search of the last tests. This adapter registers `EXA_API_KEY` in its `adapter.json` (a metered key with a low spend limit, stored as `uv run --with keyring==25.7.0 keyring set openhora EXA_API_KEY`), and the two OpenRouter lab models list `"web_pass_env": ["OPENROUTER_API_KEY", "EXA_API_KEY"]` in `evals/eval-gate.json`, so the key reaches a run only on a web case (`web_cases`), in place of `pass_env`, which is why that list repeats `OPENROUTER_API_KEY` (the key proxy still holds the model's key). Unlike the model's key, the Exa key is in the run's own environment, and its search call puts it in the query of its URL; a leak costs at most the key's limit.

Requires `opencode` on `PATH`.

Learned in a cloud session on 2026-09-28 (`opencode-ai@1.18.32`):
- Behind an outbound proxy, also name it: `--pass-env HTTPS_PROXY --pass-env NO_PROXY`, since the allowlisted environment drops it.
- Decided by the user on 2026-09-28: the OpenRouter key is for the OpenRouter models only. Claude models (the grader among them) run through the claude-code adapter with the maintainer's own login (their entries in `models` name the adapter); in a cloud session the CLI is already signed in, and `claude -p` works with only `PATH` and `HOME` from the allowlisted environment.
- The runner's web search (`--allow-web`) goes through a search service that limits concurrent use: with many runs searching at once it answers 429 and the model waits until the run times out (seen 2026-10-01 on a skill whose cases research the web). Measure such a skill alone, with `--jobs 2`.
- Three `eval_run.py` in parallel made `opencode run` fail within seconds with `UnknownError`, and those runs and their gradings were lost. The cause, found later, was a provider key that did not reach the runner, not the parallelism: runs share nothing, and several skills are evaluated at the same time within the provider's rate limits (`eval_run.py --help`, `--jobs`).

## Stopping a run

`run-prompt.sh` starts the runner in a session of its own, so the runner and everything it starts (model sessions, browsers, servers) form one process group. The group is ended, with TERM and then KILL after two seconds, when the runner returns and when the script itself gets TERM, INT or HUP (it then exits with 143). `eval_run.py` does the same one level up for every adapter call and setup command, on a timeout, on a signal and on any way out, so stopping an evaluation leaves no model session working. Before this, killing `eval_run.py` or passing a timeout left the sessions alive for many minutes. A process that moves itself into yet another session escapes this.

## A model on your own machine, in the eval container

A model id `local/<name>@<12 hex>` runs a model served on this machine, from a model server container that the eval executor starts beside the run (backlog N14). The runner resolves `local/<name>` to the full id by hashing the weights file named in the person's local models file; `evals/README.md`, "Testing a local model", is the procedure, and `docs/architecture/platform/lab.md` the design.

What `run-prompt.sh` does for it: it requires `LOCAL_MODEL_BASE_URL` (a plain `http://<host>:<port>/v1` URL: the model server on the run's internal network) and `LOCAL_MODEL_CONTEXT` (the server's context in tokens), both set by the executor, and writes a provider `local` into the throwaway home's `opencode.json`: `@ai-sdk/openai-compatible` with that base URL, and the model `<name>@<12 hex>` with `limit.context` from `LOCAL_MODEL_CONTEXT` (and an output limit of a quarter of it, at most 8192). No key is written or passed. OpenCode 1.18.32 ships that SDK in its binary: a run on an internal network with no route to the internet (and a throwaway home with no package cache) started, called the server and answered, so nothing is downloaded at run time and `evals/container/` is unchanged. The model's calls go to the server and to nothing else; the run's network has no other host.

The model server is the llama.cpp server, started with the chat template engine (`--jinja`, which tool calls need), one slot and an explicit context. A local model serves one request at a time, so a run's calls queue behind one another, and the weights are loaded for every run. `--max-cost-usd` does not apply (nothing is billed); the bound on a run is the event's timeout and the context.

## A model on your own machine, outside the container (Ollama, host only)

A model id `ollama/<name>` runs a model served by Ollama on this machine (`http://127.0.0.1:11434`, or `RUN_PROMPT_OLLAMA_URL`). It is the host-only way and it is **not reachable from the eval container**: the container's network has no route to the host, by design. It stays described because the adapter's side is unchanged and a person can use it outside the lab with their own runner; a skill test of a local model goes through the `local/` route above. The adapter writes the provider entry into the run's throwaway home; nothing is added to the case folder and no key is needed.

Ollama's default context is too small for the runner's own prompt plus a skill, and the OpenAI-compatible endpoint the runner uses cannot set it per request. Create a variant with a larger context once, and use that name:

```bash
ollama pull <model>:<tag>
printf 'FROM <model>:<tag>\nPARAMETER num_ctx 32768\n' > Modelfile
ollama create <model>-32k -f Modelfile
```

A local model serves one request at a time; more jobs only queue and hit the timeout. Memory: the model's file size plus the context must fit in the machine's memory with room to spare; a variant that swaps is slower than the timeout allows. The llama.cpp server of the container route makes both explicit (`-c`, one slot, a memory limit); Ollama does neither, which is why the container route does not use it.
