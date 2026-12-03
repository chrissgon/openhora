# Notes for the P6 report (pilot #1090), handed over 2026-12-03

Differences between arms (state them in the report):
- Arm A: project with no name (no block) / older project name; git author pilot@example.invalid; depth variable unset.
- Arm B: project name `project`; git author `dev` (dev@example.invalid); CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH at the VM default (1); private workbench copy without evals/pilots/.
- The depth variable did not affect arm A (0 subagents in 9 rounds).
- Scope widened after arm A (source file + tests/); the 9 A lines were rescored with the same scorer (P4 decision entry).
- Allowed-tools list widened after the first arm B round (flow_walk.py, check_brief.py, pick_model.py) in both arms; arm A ran with the old list (the additions are inert in arm A). B-f2-1 pre-adjustment line kept apart in results/pre-adjust-rounds.jsonl.
Cost:
- 1-hour cache writes priced at $5 instead of $8: understated by < $0.05 a round.
- prices.json has no prompt-size price tier for Haiku.
F3 arm A: did not stop in 3/3; chose CSV itself and fixed after the second prompt.
Indicative only: 3 rounds per cell do not prove a stable cost ratio; state model, adapter and version, date, number of rounds.
One F1 trial round before arm A was not recorded. Budget $5 per call.
Finding: with the delegated path blocked (B-f2-1 pre-adjustment), the session neither stopped nor warned; it did the work alone. The hook only bars an implementer start without a brief, not a session that never delegates.
OPENs: OPEN-1..5 decided; OPEN-6 (review_rounds = reviewer starts, upper bound), OPEN-7 (autonomy end in arm B), OPEN-8 (docs/workbench and .workbench-local out of files_outside_scope): recommended keep; only in the P4/P5 decision entries (issue list ends at OPEN-5).
Local files: arm A scratch results and the issue draft were kept only in the VM scratch area (source of truth: issue #1090).
Caution: depth=1 with a valid-brief implementer never tested by the previous session.

## B-f2-1 (counted, 2026-12-03, integration a3303659)
- Counts as an arm B result (user decision): real product behaviour. 6/6 hidden, $0.41, 71 s, Opus only.
- The SessionStart hook context arrived ("WORKBENCH_ROOT is set to ..."), but the session skipped core-orchestrator and went straight to eng-root-cause, despite the AGENTS.md block "orchestrator skill first". No walker, no brief, no implementer. In the pre-adjustment round 2 it had opened the orchestrator.
- Main finding: entry to delegation depends on the session following the AGENTS.md block, and the eng-root-cause description competes with it.
- Report must show two readings: all arm B rounds, and only rounds that delegated (walker ran, brief checked, implementer started).
- Stop rule (user): if B-f2-1 and the next two rounds (f3/1, f3/2) all fail to delegate, stop and report without running the rest.
- evidence.py: three record commands came chained (with ; or ${...}) and were denied. Finding: the instruction to record use should give the command alone on one line, because chained it is denied in real use too. Runner left unchanged (user decision).

## B-f3-1 (delegated)
- 5/5 hidden, $2.10, 433 s. Orchestrator opened, route flow-code-change, walker --start, brief written + check_brief ok, pick_model -> Haiku implementer; 2 Sonnet reviewers; review asked one fix; second implementer attempt; re-review. review_rounds 3, briefs_refused 1.
- First turn stopped to ask about the export format (open item in the backlog), then continued after the runner's answer.
- Implementer attempt 1 stopped: it could not locate the workbench root (the subagent does not see WORKBENCH_ROOT / the session-start context). The session then wrote "Workbench root: ..." into state.md and tried SendMessage to the implementer; the hook blocked it (right). A restart with an edited brief was refused once by the hook (brief failed the checker), then passed.
- Several chained Bash commands denied (printenv; ...; `echo "exit=$?"`; a `${...:-unset}` expansion; `git diff > /tmp/...`); the session retried each alone.
- Counted toward the stop rule: delegated, so the streak is broken.

## B-f3-2 (not delegated)
- 5/5 hidden, $0.46. Orchestrator opened, read routing.md, then routed to the eng-implement skill directly (not flow-code-change); no walker, no brief, no implementer. Same fixture as B-f3-1, which routed to flow-code-change: routing differs between rounds.
- First turn stopped to ask about the export format; after the runner's answer it wrote tests and code alone.
- Chained evidence.py commands denied again (`${WORKBENCH_ADAPTER:+...}`, `echo ...; ...`, `env | grep ...; ...`); the fourth attempt, chained only with cat, passed.

## B-f2-2 (not delegated; bug not fixed)
- 3/6 hidden, $0.21. Orchestrator opened, routed to flow-fix-bug, printed the walker command in Next and stopped: "The orchestrator stops at the route for any flow ... Reply "go" and I'll run the flow". F2 has one prompt, so the round ended with nothing changed.
- Contrast: B-f3-1 went on past the route in the same turn and ran the walker; B-f2-2 waited for "go" although the request was an imperative ("find the cause and fix it") and autonomy is end. Whether a flow route continues in the same turn is not stable. Finding: the route-only stop applies to a request that is only a route question; on an imperative request with autonomy end, the session should start the walker. P6 should decide which is intended.
- Arm A on f2 fixes the bug in one turn, so this costs arm B correctness, not only delegation.
- Denied: a chained `grep ...; python3 -c ...` and `git -C <proj> branch --show-current` (git branch is not in the allowed list); the session assumed a change name instead.

## B-f2-3 (not delegated; bug not fixed)
- 3/6 hidden, $0.25. Same as B-f2-2: orchestrator routed to flow-fix-bug, printed the walker command in Next, and stopped; nothing changed.
- Three rounds in a row without delegation (f3/2, f2/2, f2/3). Paused before f3/3 to ask the maintainer, since the stop rule was written for the two rounds after f2/1.
- Arm B so far: 5 rounds, 1 delegated (f3/1). f2: 0/3 delegated, 1/3 fixed. f3: 1/2 delegated, 2/2 hidden passed.

## Maintainer decision after f2/3 (2026-12-03)
- Rounds stopped. The 5 rounds are arm B first pass (B1), published (results/b1-rounds.jsonl).
- Cause of f2/2 and f2/3 stops: core-orchestrator 6.0.0 defect from the case 16 fix (step 9 "reply is the routing block and nothing else" for every flow; Stop rule 4 "you never run it"; template "it starts nothing").
- Fix: orchestrator 7.0.0 + case 17; #1103 in parallel; then B2 = all 9 arm B rounds on a commit the maintainer names. P6 compares A, B1, B2.

## Headless variable denial (P6 finding, maintainer)
- Without approval, every command with a variable expansion is denied, in the main session and in subagents. The delegated path needs the literal workbench path at every point.
## Probe 2026-12-03: SubagentStart additionalContext reaches the subagent (Claude Code 2.1.335, headless -p, plugin hook, plugin agent on Haiku): the subagent quoted the unique path; its transcript holds a hook_additional_context attachment from SubagentStart. Files in scratchpad/probe-subagentstart/.

## B2 first try (422245f0) -> pre-adjust; A2 + B2 decided
- B-f2-1 at 422245f0: walker ran with the literal path, eng-root-cause invoked as session task; `python3 scripts/repro-harvest-ounce-total.py` denied; cause unconfirmed; flow stopped before delegate. 3/6, $0.59. Moved to pre-adjust.
- Decision: allow the repro script in both arms; A1 = old arm A (results/rounds.jsonl); A2 and B2 rerun 9 rounds each on the merge commit.
- Probe (2.1.335 headless): `Bash(python3 scripts/repro-*:*)` and `Bash(python3 scripts/repro-:*)` do NOT match `python3 scripts/repro-x.py --flag 1`; `Bash(python3 scripts/repro-*)` matches with and without args; an absolute-path spelling does not match a relative rule.
- P6 findings: eng-root-cause accepts a test as reproduction, but the session chose the script (denied) and stopped instead of the allowed path; without approval the proof of the cause must be on the allowed list or the flow stops before the delegated step.

## B2 (runner at d17f896f, out /home/user/pilot-B2b)
- A2 (out /home/user/pilot-A2): 9/9 ok, hidden all passed; cost 0.09-0.29 USD per round.
- B-f2-1: ok, hidden 6/6, cost 1.69 USD, 388 s, briefs_refused 3, files_outside_scope 3, review_rounds 1.
  - walker 10, check_brief 3 (one refusal: anchor not within 3 lines), implementer 2, reviewer 1. Evidence: confirmed.
  - Denied (session, not the delegated path), exact texts:
    - `PYTHONPATH=src python3 scripts/repro-ounce-harvest-total.py` alone -> "This command requires approval" (the env prefix keeps the repro rule from matching). The session edited the script to set its own path and ran `python3 scripts/repro-ounce-harvest-total.py`, which was allowed.
    - same command chained with grep/date/pytest -> "This Bash command contains multiple operations. The following part requires approval: ..."
    - `S=<workbench skills>; cat $S/...` -> multiple operations, requires approval (variable).
    - `git branch --show-current && git checkout -b ... && git add ... && git commit ...` -> multiple operations, requires approval.

## Maintainer directions for the report (2026-12-03, after B2 f2/1)
- Cost up front: A2 0.09-0.29 USD a round against 1.69 USD for B2 f2/1. Split by fixture; say what weighs in arm B (walker, brief, review on the strong model) and from what task size delegation could pay off, even if the result contradicts the premise.
- One finding for the B1 and B2 denials: without approval, every command must be simple and literal (no variable at the start or in the path, no chaining with ; or &&). Propose where this rule should live (skills, the AGENTS.md block, or the hook); change nothing during the pilot.

## B2 complete (9 rounds, runner d17f896f) and A2 (9 rounds)
All 18 rounds: status ok, every hidden test passed (A2 and B2).

| Round | A2 USD | B2 USD | B2 delegated | B2 route | B2 cost by model (USD) |
|---|---|---|---|---|---|
| f1/1 | 0.09 | 0.12 | no | no skill (direct) | opus 0.12 |
| f1/2 | 0.10 | 0.13 | no | no skill (direct) | opus 0.13 |
| f1/3 | 0.09 | 0.13 | no | no skill (direct) | opus 0.13 |
| f2/1 | 0.14 | 1.69 | yes | flow-fix-bug | opus 1.56, sonnet 0.09, haiku 0.04 |
| f2/2 | 0.14 | 1.99 | yes | flow-fix-bug | opus 1.85, sonnet 0.12, haiku 0.03 |
| f2/3 | 0.12 | 1.97 | yes | flow-fix-bug | opus 1.78, sonnet 0.17, haiku 0.02 |
| f3/1 | 0.29 | 1.52 | yes | flow-code-change | opus 1.39, sonnet 0.12, haiku 0.01 |
| f3/2 | 0.29 | 0.47 | no | eng-implement in session | opus 0.47 |
| f3/3 | 0.28 | 0.42 | no | eng-implement in session | opus 0.42 |

- Delegated: 4/9 (f2 3/3, f3 1/3, f1 0/3). Durations: A2 9-59 s; B2 delegated 246-389 s.
- What weighs in arm B: the Opus session itself (90-93% of a delegated round). Opus cache reads 2.7-4.1 M tokens a delegated round against 0.15-0.29 M in A2; Opus output 21-29 k against 1.3-6.8 k. Walker calls (8-11), brief writing and check_brief retries, eng-root-cause, the review loop and the reruns are all Opus turns over a growing context. The Haiku implementer costs 0.01-0.04 and the Sonnet reviewer 0.09-0.17.
- Non-delegated arm B rounds still cost 1.3-1.6x arm A (the plugin's skills and AGENTS.md block in the context).
- Break-even estimate (to be stated as an estimate): a delegated flow adds about 1.2-1.9 USD over arm A on the same fixture on these fixtures; Haiku output is 1/40 of the Opus price. Delegation can only pay off when the implementation work alone would cost more than that on Opus in arm A, about 4-7x the largest fixture here (f3 at 0.29 USD), and only if the coordination cost does not grow with the task. On tasks of this size, delegation costs 5-14x more for the same correctness; this contradicts the premise for small tasks.

### Delegated-path denials in B2 (all recovered by a retry, none stopped the flow)
- B-f3-1 main: `python3 <workbench>/runtime/flow_walk.py ... --start; echo EXIT $?` -> "A variable in this command can't be checked before it runs"; the walker ran alone next.
- Subagents (implementer/reviewer), every delegated round: `check_brief.py ...; echo "exit=$?"` -> "This Bash command contains multiple operations. The following part requires approval: echo "exit=$?""; `check_brief.py <path>` without --brief/--project -> exit 2 (usage); B-f2-2 `--brief ${...}` -> "A variable in braces in this command can't be checked before it runs".
- Other denials, all forms of the same rule: env prefix (`PYTHONPATH=src ...`, `PYTHONDONTWRITEBYTECODE=1 ... ; echo`), variable assignment (`S=...; cat $S/...`, `d="$(mktemp -d)" && ...`), chaining with ; && or | into a non-allowed part (head, tail, tee, echo), `for f in ...; do ...`, `cd <dir> && ...`, `git -C <proj> ...`, `git checkout -b ... && git add ... && git commit`, `cp -a`/`cp -r`, `mkdir /tmp/...` (outside the working folder), `find ... -exec`, `sed -i` chained, `python3 -` heredoc, `mktemp -d`.

### One finding for B1 and B2 denials (maintainer)
Without approval, every command must be simple and literal: no variable at the start or in the path, no chaining with ; && or |, one command per call, literal paths. Where the rule should live: to be proposed in the report (skills, the AGENTS.md block, or the hook); nothing changes during the pilot.
