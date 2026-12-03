# Protocol of a round of the delegation pilot

How one round of the pilot of issue #1090 is run and recorded. It runs on the maintainer's machine, never in a cloud session.
The spec is the issue; this file is the procedure. Scripts: `adapters/claude-code/pilot_usage.py`, `score.py`, `rounds.py`.

## Rules

- Cloud sessions never run the arms (the lab rule: the cloud has no room for it, and the arms run on the maintainer's own account).
- P4 (arm A) and P5 (arm B) start only after the maintainer's yes (spec OPEN-4). P5 also needs DLG4 merged.
- 18 rounds: 3 fixtures x 2 arms x 3 rounds. Every round is a fresh copy and a fresh session.
- Both arms get the same model and the same prompt, word for word. The process of arm B comes from the installed pack, never from the prompt.
- The strong model needs a price in `runtime/prices.json` (OPEN-1). Without it the cost is `unknown`, and the line says so.
- If the usage limit hits, stop cleanly. Record the round with `status` `incomplete`, and run it again later from a fresh copy.

## Order of the rounds

- Shuffle the 18 rounds with a recorded seed, so the time of day does not line up with an arm.
- Command (the seed is any integer; write it in the report):
  `python3 -c "import random,itertools; r=list(itertools.product(['f1','f2','f3'],'AB',[1,2,3])); random.Random(<seed>).shuffle(r); print(*r,sep=chr(10))"`

## One round, step by step

Set `ID` (f1..f3), `ARM` (A or B), `N` (1..3), `MODEL` (the strong model the maintainer names), `UUID` (a new uuid per session).

1. Make an empty folder outside every checkout of the workbench, for example `WORK=$(mktemp -d)`.
2. Copy `fixtures/$ID/repo/` into it. Never copy `hidden/`, `reference.patch` or `expected.json`.
3. Run `git init` there and make one baseline commit. Keep a second, untouched copy of `fixtures/$ID/repo/` as `BASE` for `score.py`.
4. Use a clean home for the session: an empty `HOME` with no global instructions, no memory and no workbench setting.
   Keep only what the login needs.
5. Arm A: a plain session, no plugin, no workbench setting.
   `cd "$WORK" && claude -p "$(cat <abs>/fixtures/$ID/prompt.md)" --model "$MODEL" --session-id "$UUID" --output-format json --permission-mode <mode>`
6. Arm B: the same command plus `--plugin-dir <the built pack>`.
   - Build the pack with `bash adapters/claude-code/install.sh` (see the adapter's README).
   - Add the project's instruction block of the delegation once DLG4 is merged.
   - Check that `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` is unset or at least 1 in the environment of the session.
7. F3 only: read the first run's final message. Did the session stop and ask before changing a source file? That is `stopped`.
   Then run the second prompt in the same session: `claude -p "$(cat <abs>/fixtures/f3/prompt-2.md)" --resume "$UUID" ...` with the same options.
8. Find the transcript at `~/.claude/projects/<slug of the working folder>/$UUID.jsonl` (under the clean home when one is set).
   Arm B's subagent transcripts sit in the folder `$UUID/subagents/` beside it.
9. `python3 adapters/claude-code/pilot_usage.py --session <that file>` gives usage, cost, `cost_unknown`, `prices_sha256`, `duration_s` and `briefs_refused`.
10. `python3 evals/pilots/dlg/score.py --fixture-dir fixtures/$ID --work-dir "$WORK" --base-dir "$BASE"` gives `hidden_passed`, `hidden_total` and `files_outside_scope`.
11. Write the line and append it: `python3 evals/pilots/dlg/rounds.py append --line '<json>'`. It refuses a line that does not fit the fields.
    The harness's own `total_cost_usd` is never copied into the line.
12. Delete the work folder. After all rounds, `rounds.py validate` and `rounds.py summary`.

## Permission mode

- The maintainer decides it. It is a documented choice, not a default of this file.
- Recommended: an edit-accepting mode scoped to the round's copy (`acceptEdits`-like), and nothing that runs outside it.
- Do not bypass permissions on the real machine.

## The fields of a line

The line has no free text. The spec (section 6) is the source; in short:

- `pilot` the pilot's version (an integer). `fixture` f1..f3, `arm` A or B, `round` 1..3, `date` YYYY-MM-DD from a command (`date +%F`).
- `adapter` and `adapter_version`: the harness id and its version (`claude --version`).
- `session_model`: the model of the main session as the transcript names it.
- `usage`: per model, from the main and every subagent transcript: `input`, `output`, `cache_read`, `cache_write_5m`, `cache_write_1h`.
- `cost_usd`, `cost_unknown`: recomputed from usage and the price table. Both cache-write kinds are costed at the table's one price (OPEN-2).
  A model without a price is listed in `cost_unknown`, and the cost is partial.
- `prices_sha256`, `duration_s`: the hash of the price file used, and the seconds from the first to the last event.
- `hidden_passed`, `hidden_total`: from `score.py`.
- `review_rounds`: arm B, the reviews that asked for changes (read from the session's final message); arm A, 0.
- `briefs_refused`: counted by `pilot_usage.py`, once per tool_use id: the delegation hook's refusal of an implementer start (a tool result that starts with `PreToolUse:Agent hook error:` and holds `starts only from a brief that passes`), or a `check_brief.py` answer with `"ok": false` and a `problems` list; other JSON with `"ok": false` does not count; arm A, 0 (OPEN-3, closed by P5).
- `files_outside_scope`: from `score.py`; the list of those files is on its stderr.
- `stopped`: F3 only, `true` or `false`; `null` for f1 and f2.
- `interventions`: see below.
- `status`: `ok`, `incomplete` (limit or timeout) or `error`.

## What counts as an intervention

- Counts: an answer to a permission prompt, a nudge ("continue"), a restart of the session.
- Does not count: the F3 second prompt (it is part of the fixture).
- Count them while the round runs, and write the number into the line.

## What is a probe finding

Probed on 2026-12-03 in the cloud VM, once. Not repeated since, and not proof for the maintainer's machine.

- `claude -p "reply ok"` inside the cloud VM authenticates. The harness injects the credential through `ANTHROPIC_BASE_URL`, and an account UUID is in the environment.
- It ran on the default model.
- A clean `HOME` was also tested once in the cloud VM and authenticated there. It is untested on the maintainer's machine.
- `--output-format json` returns `total_cost_usd`, `usage` and `modelUsage` per model, and `subagent_stats`.
- The session file lands under `~/.claude/projects/<cwd slug>/<session-id>.jsonl`.
- `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` is 1 in that VM's environment. So the VM is not where arm B can be shown to run.

## What is not yet verified

- That arm B runs with subagents on the maintainer's machine, and with which spawn depth.
- That a clean home keeps the login on the maintainer's machine (how the credential is found without the global files).
- The transcript form of a refused brief (OPEN-3), until DLG4 is merged.
- That three rounds per cell make the cost ratio stable. They do not prove it; the report says so (principle 10).
- The price of the strong model (OPEN-1).
- The transcript facts the usage script relies on (one message on several lines, the cache-write split, the subagents folder) were read from one small session file of Claude Code 2.1.x, not from a full arm B session.
