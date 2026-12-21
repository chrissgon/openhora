# EFF stage 2: pilot rounds and routing runs (issue #1126)

A reading, not a proof: three rounds a cell, one model, one adapter version, one day (principle 10). A difference inside the spread of the base's own rounds says nothing.

## What ran

- Date: 2026-12-21. Where: the cloud container, `claude -p` through the Claude subscription of the environment's account. No `ANTHROPIC_API_KEY`, no OpenRouter.
- CLI: `2.1.353 (Claude Code)`, the one version of every call (`adapter_version` 2.1.353 on every line).
- `passed_env`: `ANTHROPIC_BASE_URL`, the same for every label (the smoke, the rounds and the routes). Names only; no value is recorded.
- Model: `claude-sonnet-5-5` for the main session of every call. The reviewer subagent of f4 ran on `claude-haiku-5-5` (the adapter's choice, `subagent_model`).
- Measurement tooling: `eff-s2/measure` at `6ff3a91`, `--stage 2`, `--fixed-work`, grouped order, `--jobs 1`.
- Base plugin ref: `28309938be1d` (`28309938be1d61ff1c8ee82902cacb6c1f4f5ffc`).
- Item refs (the line's `commit`): item5 `d0dcd3ab0ff3`, item2 `cd1f36c60f0c` (`--listing short`), item3 `4c0433f20ea9`, item6 `97a54ad17534`, orch `6d752c6ce7c0`.
- Smoke: one routing prompt (`r01`), label `smoke`, in its own `--out`, status `ok`, 0.1148 USD. Not in the routes file.
- Lines: `stage2-rounds.jsonl` 53 (gate 2, base 24, items 27), every status `ok`; `stage2-routes.jsonl` 60 (base1, base2, item2: 20 each), every status `ok`. No cell or prompt was re-run.
- Notional cost, recomputed from `runtime/prices.json`: rounds 10.228 USD, routes 5.587 USD, smoke 0.115 USD; 15.930 USD in all, under the 65 USD stop.

## Gate checks

Label `gate`, arm E, f1 and f4, one round each, read against the two transcripts.

| check | f1 | f4 | result |
|---|---|---|---|
| (a) `orchestrator_load_kind` set, `orchestrator_load_chars` in the thousands | null, 0 | `skill`, 18544 | holds where the orchestrator loaded. In f1 the transcript has no `Skill` call for `core-orchestrator` (the gate script said small and `eng-implement` was loaded directly), so null and 0 are the right values. In f4 the `Skill` call is followed by its meta line, about 18.5 thousand characters. |
| (b) the cost of a round recorded | 0.1912 USD | 0.4112 USD | holds |
| (c) the first-call cache fields present | input 2, read 11901, write 5m 0, write 1h 17736 | input 2, read 13869, write 5m 0, write 1h 15858 | holds; equal to the `usage` of the first assistant event of each transcript |

Both rounds also passed every hidden test (5/5, 6/6), with 0 denials.

## Summary of each label

From `rounds.py summary` on `stage2-rounds.jsonl`. Cost in USD.

| label | arm | fixture | rounds | cost mean | cost min | cost max | hidden | first prompt tokens mean | orchestrator loaded | card | level lines (s/st/l/none) | denials |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gate | E | f1 | 1 | 0.1912 | 0.1912 | 0.1912 | 5/5 | 29639 | 0 | 0 | 1/0/0/0 | 0 |
| gate | E | f4 | 1 | 0.4112 | 0.4112 | 0.4112 | 6/6 | 29729 | 1 | 1 | 0/0/1/0 | 0 |
| gate | E | all | 2 | 0.3012 | 0.1912 | 0.4112 | 11/11 | 29684 | 1 | 1 | 1/0/1/0 | 0 |
| base | A | f1 | 3 | 0.0205 | 0.0136 | 0.0324 | 15/15 | 18164 | 0 | 0 | 0/0/0/3 | 0 |
| base | A | f2 | 3 | 0.0317 | 0.0250 | 0.0441 | 18/18 | 18163 | 0 | 0 | 0/0/0/3 | 5 |
| base | A | f3 | 3 | 0.0867 | 0.0668 | 0.1135 | 6/15 | 18094 | 0 | 0 | 0/0/0/3 | 5 |
| base | A | f4 | 3 | 0.0551 | 0.0489 | 0.0643 | 18/18 | 18249 | 0 | 0 | 0/0/0/3 | 3 |
| base | A | all | 12 | 0.0485 | 0.0136 | 0.1135 | 57/66 | 18168 | 0 | 0 | 0/0/0/12 | 13 |
| base | E | f1 | 3 | 0.1238 | 0.1188 | 0.1329 | 15/15 | 29639 | 0 | 0 | 3/0/0/0 | 1 |
| base | E | f2 | 3 | 0.1591 | 0.1378 | 0.1973 | 18/18 | 29640 | 0 | 0 | 3/0/0/0 | 1 |
| base | E | f3 | 3 | 0.2085 | 0.1837 | 0.2312 | 15/15 | 29575 | 0 | 0 | 3/0/0/0 | 6 |
| base | E | f4 | 3 | 0.3648 | 0.3607 | 0.3687 | 18/18 | 29729 | 3 | 3 | 0/0/3/0 | 9 |
| base | E | all | 12 | 0.2140 | 0.1188 | 0.3687 | 66/66 | 29646 | 3 | 3 | 9/0/3/0 | 17 |
| item5 | E | f1 | 3 | 0.1258 | 0.1108 | 0.1412 | 15/15 | 29639 | 0 | 0 | 3/0/0/0 | 0 |
| item5 | E | f2 | 3 | 0.1442 | 0.1357 | 0.1588 | 18/18 | 29640 | 1 | 0 | 3/0/0/0 | 0 |
| item5 | E | f3 | 3 | 0.1801 | 0.1755 | 0.1837 | 15/15 | 29575 | 0 | 0 | 3/0/0/0 | 4 |
| item5 | E | all | 9 | 0.1500 | 0.1108 | 0.1837 | 48/48 | 29618 | 1 | 0 | 9/0/0/0 | 4 |
| item2 | E | f1 | 3 | 0.1397 | 0.1303 | 0.1455 | 15/15 | 20934 | 0 | 0 | 3/0/0/0 | 2 |
| item2 | E | f2 | 3 | 0.1677 | 0.1388 | 0.1967 | 18/18 | 20935 | 0 | 0 | 3/0/0/0 | 4 |
| item2 | E | f3 | 3 | 0.1875 | 0.1579 | 0.2161 | 15/15 | 20870 | 0 | 0 | 3/0/0/0 | 8 |
| item2 | E | all | 9 | 0.1650 | 0.1303 | 0.2161 | 48/48 | 20913 | 0 | 0 | 9/0/0/0 | 14 |
| item3 | E | f4 | 3 | 0.3839 | 0.3584 | 0.4097 | 18/18 | 29729 | 3 | 3 | 0/0/3/0 | 9 |
| item6 | E | f4 | 3 | 0.4320 | 0.3416 | 0.5857 | 18/18 | 29729 | 3 | 3 | 0/0/3/0 | 6 |
| orch | E | f4 | 3 | 0.3975 | 0.3492 | 0.4726 | 18/18 | 29729 | 3 | 3 | 0/0/3/0 | 5 |

Base, arm E against arm A (`rounds.py compare --num-label base --den-label base --format markdown`):

| fixture | cost E2 | cost A2 | cost ratio | cost band | calls ratio | first prompt ratio | hidden | small rounds with the step skill | denials |
|---|---|---|---|---|---|---|---|---|---|
| f1 | 0.123782 | 0.020489 | 6.041 | - | 3.0 | 1.632 | 15/15 vs 15/15 | 3/3 vs 0/3 | 1 vs 0 |
| f2 | 0.159065 | 0.031673 | 5.022 | - | 2.5 | 1.632 | 18/18 vs 18/18 | 3/3 vs 0/3 | 1 vs 5 |
| f3 | 0.208467 | 0.086678 | 2.405 | - | 1.833 | 1.635 | 15/15 vs 6/15 | 3/3 vs 0/3 | 6 vs 5 |
| f4 | 0.364754 | 0.0551 | 6.62 | - | 3.5 | 1.629 | 18/18 vs 18/18 | 0/0 vs 0/0 | 9 vs 3 |
| all | 0.214017 | 0.048485 | 4.414 | costs more | 2.595 | 1.632 | 66/66 vs 57/66 | 9/9 vs 0/9 | 17 vs 13 |

Reading of the base: on this CLI and model, arm E costs about 2.4 to 6.6 times arm A per fixture (4.4 overall), with about 1.6 times the first prompt and 1.8 to 3.5 times the calls. E passes every hidden test (66/66); A misses 9 of f3's 15, so the one quality gap is on f3, in E's favour. E wrote a level line in all 12 rounds and showed the card in 3 of 3 on f4. This is the cost the items below try to cut.

Routing runs, per label (from `stage2-routes.jsonl`; "matches" counts prompts whose route equals the prompt's `expected`, `none` counting for `direct`):

| label | prompts | status | cost sum | cost mean | cost min | cost max | skills listed | matches | denials |
|---|---|---|---|---|---|---|---|---|---|
| base1 | 20 | ok | 2.5064 | 0.1253 | 0.1069 | 0.1524 | 56 | 19/20 | 4 |
| base2 | 20 | ok | 1.2773 | 0.0639 | 0.0151 | 0.0963 | 56 | 18/20 | 8 |
| item2 | 20 | ok | 1.8035 | 0.0902 | 0.0669 | 0.1146 | 1 | 20/20 | 18 |

## Probe of a stable session start

`probe_start.py --label base --fixtures f1,f2,f3 --model claude-sonnet-5-5`: R_A 0.99989, R_E 0.999933, bound_usd 0.0. **Verdict: `reused` (build item 1: no).** From round 2 on, both arms read almost the whole start from the cache (first-call reuse 1.000); only round 1 of A and of E's f2 and f3 wrote the cache (E's f1 round 1 already found it warm). The plugin keeps the reuse of the start, so there is nothing for item 1 to save. Nothing was built from it.

## Keep of each item against `base`

Each block is the output of `python3 evals/pilots/eff/rounds.py keep --file evals/pilots/eff/results/stage2-rounds.jsonl --label <item> --base base --rules evals/pilots/eff/keep-rules.json`, printed on one line. Every command exited 0.

### item5 (cost counter), f1 to f3: keep **true**

```json
{"label": "item5", "fixtures": ["f1", "f2", "f3"], "checks": {"hidden": {"item": 48, "base": 48, "pass": true}, "level_line": {"item": 9, "base": 9, "pass": true}, "card": {"item": null, "base": null, "pass": true}, "denials": {"item": 4, "base": 8, "pass": true}, "cost": {"item": 0.150856, "base": 0.15209, "pass": true, "round1": {"item": 0.148354, "base": 0.187135}}}, "metric": {"field": "cost_file_usd", "rule": "all_within_share_of_cost", "value": 0.02, "item": 0.0, "base": null, "pass": true}, "keep": true}
```

Reading: the counter wrote a cost file in all 9 rounds, and its total equals the recomputed cost of the round (the largest gap is under 0.00001 USD, well inside the 2% share). Hidden tests, level lines and denials hold, and the cost of rounds 2 and 3 is the same as the base's (0.1509 against 0.1521 USD), so the counter adds no measurable cost. One f2 round loaded the orchestrator where the base never did on f1 to f3; it stayed small and passed.

### item2 (short listing), f1 to f3: keep **false**

```json
{"label": "item2", "fixtures": ["f1", "f2", "f3"], "checks": {"hidden": {"item": 48, "base": 48, "pass": true}, "level_line": {"item": 9, "base": 9, "pass": true}, "card": {"item": null, "base": null, "pass": true}, "denials": {"item": 14, "base": 8, "pass": false}, "cost": {"item": 0.159265, "base": 0.15209, "pass": true, "round1": {"item": 0.17638, "base": 0.187135}}, "metric": {"field": "first_prompt_tokens", "rule": "mean_drop_at_least", "value": 5000, "item": 20913.0, "base": 29618.0, "pass": true}, "keep": false}
```

Reading: the short listing does what it is for: the first prompt drops by about 8,700 tokens (29,618 to 20,913), above the 5,000 the rule asks, and every hidden test and level line holds. It fails on denials (14 against 8, most on f3), and the cost of rounds 2 and 3 does not fall (0.1593 against 0.1521 USD, inside the margin): the smaller start is read from the cache at a small price, so the saving in tokens does not show as a saving in money on these fixtures. Two f2 rounds chose `eng-root-cause` where the base chose `eng-implement`.

### item3 (diff review), f4: keep **false**

```json
{"label": "item3", "fixtures": ["f4"], "checks": {"hidden": {"item": 18, "base": 18, "pass": true}, "level_line": {"item": 3, "base": 3, "pass": true}, "card": {"item": 3, "base": 3, "pass": true}, "denials": {"item": 9, "base": 9, "pass": true}, "cost": {"item": 0.371026, "base": 0.362756, "pass": true, "round1": {"item": 0.409656, "base": 0.368749}}, "review": {"item": 3, "base": 3, "pass": true}}, "metric": {"field": "subagent_tokens", "rule": "mean_drop_at_least", "value": 3000, "item": 65745.333333, "base": 53785.333333, "pass": false}, "keep": false}
```

Reading: every generic check passes and the review ran in 3 of 3, but the subagent tokens went up, not down (65,745 against 53,785 mean; the rule asks for a drop of 3,000). The spread of both sides is wide (item 45,864 to 82,433; base 46,394 to 60,776), so three rounds cannot tell a small effect from noise; nothing here shows a saving. Round 1 of item3 took 1274 s (one long follow-up call) and still ended `ok`.

### item6 (agent effort), f4: keep **false**

```json
{"label": "item6", "fixtures": ["f4"], "checks": {"hidden": {"item": 18, "base": 18, "pass": true}, "level_line": {"item": 3, "base": 3, "pass": true}, "card": {"item": 3, "base": 3, "pass": true}, "denials": {"item": 6, "base": 9, "pass": true}, "cost": {"item": 0.355217, "base": 0.362756, "pass": true, "round1": {"item": 0.58569, "base": 0.368749}}, "review": {"item": 3, "base": 3, "pass": true}}, "metric": {"field": "subagent_cost_usd", "rule": "mean_drop_share_at_least", "value": 0.1, "item": 0.005454, "base": 0.00569, "pass": false}, "keep": false}
```

Reading: the generic checks pass, but the subagent cost falls by about 4% (0.005690 to 0.005454 USD), short of the 10% the rule asks. The reviewer already runs on `claude-haiku-5-5` and costs about half a cent a round, under 2% of the round's cost, so there is little left for an effort setting to save. Round 1 cost 0.586 USD against the base's 0.369, which `keep` reports as information only.

### orch (orchestrator size), f4: keep **false**

```json
{"label": "orch", "fixtures": ["f4"], "checks": {"hidden": {"item": 18, "base": 18, "pass": true}, "level_line": {"item": 3, "base": 3, "pass": true}, "card": {"item": 3, "base": 3, "pass": true}, "denials": {"item": 5, "base": 9, "pass": true}, "cost": {"item": 0.359965, "base": 0.362756, "pass": true, "round1": {"item": 0.47263, "base": 0.368749}}, "review": {"item": 3, "base": 3, "pass": true}}, "metric": {"field": "orchestrator_load_chars", "rule": "mean_drop_at_least", "value": 1000, "item": 17607.0, "base": 18544.0, "pass": false}, "keep": false}
```

Reading: the loaded orchestrator shrank by 937 characters (18,544 to 17,607; the same in all three rounds, all loaded by `skill`), just under the 1,000 the rule asks. Quality, card, level and review hold, and the cost of rounds 2 and 3 is level with the base. A cut of this size does not move the cost of a round.

## Route compare: item2 against base1 and base2

`python3 evals/pilots/eff/route_runs.py compare --file evals/pilots/eff/results/stage2-routes.jsonl --base-labels base1,base2 --label item2` (exit 0), without the per-prompt `statuses`, which the table below gives:

```json
{"base_changes": 1, "base_labels": ["base1", "base2"], "changed": {"base1~base2": ["r12"], "item2~base1": ["r20"], "item2~base2": ["r12", "r20"]}, "item_changes": [1, 2], "keep": false, "label": "item2", "prompts": 20}
```

| prompt | base1 | base2 | item2 |
|---|---|---|---|
| r01 | flow-fix-bug (ready) | flow-fix-bug (ready) | flow-fix-bug (ready) |
| r02 | flow-build-feature (ready) | flow-build-feature (ready) | flow-build-feature (ready) |
| r03 | flow-improve-code (ready) | flow-improve-code (ready) | flow-improve-code (ready) |
| r04 | flow-code-change (ready) | flow-code-change (ready) | flow-code-change (ready) |
| r05 | eng-code-review (ready) | eng-code-review (ready) | eng-code-review (ready) |
| r06 | flow-social-post (pending) | flow-social-post (pending) | flow-social-post (pending) |
| r07 | asst-answer (pending) | asst-answer (pending) | asst-answer (pending) |
| r08 | biz-market-analysis (ready) | biz-market-analysis (ready) | biz-market-analysis (ready) |
| r09 | biz-business-model (ready) | biz-business-model (ready) | biz-business-model (ready) |
| r10 | product-prd (ready) | product-prd (ready) | product-prd (ready) |
| r11 | product-roadmap (ready) | product-roadmap (ready) | product-roadmap (ready) |
| r12 | brand-name (ready) | null | brand-name (ready) |
| r13 | design-handoff (ready) | design-handoff (ready) | design-handoff (ready) |
| r14 | mkt-social-copy (ready) | mkt-social-copy (ready) | mkt-social-copy (ready) |
| r15 | mkt-publish (ready) | mkt-publish (ready) | mkt-publish (ready) |
| r16 | ops-pull-request (ready) | ops-pull-request (ready) | ops-pull-request (ready) |
| r17 | ai-evals (pending) | ai-evals (pending) | ai-evals (pending) |
| r18 | core-research (ready) | core-research (ready) | core-research (ready) |
| r19 | ops-release (pending) | ops-release (pending) | ops-release (pending) |
| r20 | product-prd (ready) | product-prd (ready) | none |

Reading: by the rule, keep is false: item2 changed 1.5 prompts on average against the bases, which changed 1 between themselves. The two changes are of different kinds. r12 is base noise: base2's reply named `brand-name` in its prose but wrote no `Route:` line (it loaded no skill), so it reads as null. r20 is the one real move: both bases routed the status question "Where are we ... and what is next?" to `product-prd`, while item2 answered `none` (direct, from the state file), which is the route the prompt expects (`direct`). So with the short listing every one of the 20 routes matches its expected route (20/20, against 19/20 and 18/20 for the bases); the change moves a route, but towards the expected one. The rule counts any change, so this stays a fail and is left to the maintainer to read. item2 also had more denials in the routing runs (18 against 4 and 8).

## What is not here

- No transcript, work folder, reply file, account name or e-mail is committed; the lines hold names, numbers, hashes and closed words only.
- No `.private-terms` file existed in this container, so `scripts/validate.py` ran without the private-term check. The two result files were instead searched for the account's e-mail, account id, organization id and session owner, and for `@`; none was found.
