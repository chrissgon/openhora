## 2026-12-20: A cost counter on Stop, and two hook profiles (EFF2-ITEM5; issue #1126)

**Decision.** The Claude Code adapter gets `hooks/cost_counter.py`, a Stop hook that writes, per session, the tokens and the cost by model, skill and tool into `<project>/.workbench-local/costs/<session_id>.json` (git-ignored by a `.gitignore` of `*` it creates). It writes no transcript text. The installer and the build take `--hooks standard|minimal`: `standard`, the default, installs the skill gate and the cost counter; `minimal` installs no hook. Decision D8 of the plan: yes.

**Why.** The cost of real sessions was not visible; the counter makes it visible and saves nothing by itself. It lives in the adapter because the transcript format and the hook events belong to one harness.

**Given up (principle 13).** Skill attribution is by "last loaded", so a message that mixes two skills' work counts for the later one. The cost is a recomputation from the price table, not the harness's own figure, and a model missing from the table has no cost. `minimal` drops the skill gate too, so a small change can skip its chosen skill's load; the gate is a measured aid, not a hard limit.

**Not changed.** No skill, flow or agent changes, so no bump and no lab run: the eval container stages skills, not the plugin build.
