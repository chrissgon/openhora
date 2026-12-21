## 2026-12-20: The reviewer agent reads only perspectives.md, at a path the caller gives (EFF stage 2, item 3, issue #1126)

**What.** The `reviewer` agent no longer loads the whole `eng-code-review` skill at the start of a review. Its working rule 1 reads only the sections of `references/perspectives.md` for the assigned perspectives, and `references/bug-fix-checklist.md` when the change is a fix, at an absolute path the delegation message gives. `eng-code-review` step 5 and `core-orchestrator` `references/levels-large.md` rule 6 now pass that path. When a caller gives no path, the reviewer loads the skill as before and says so in "Summary".

**Why.** The skill's `SKILL.md` (about 3,567 words) is a procedure for a session with a shell, which the agent cannot follow; the one file the agent needs is `perspectives.md` (about 1,411 words).

**Given up (principle 13).** The reviewer no longer reads the skill's gotchas and severity notes outside `perspectives.md`; the severity table it needs is at the end of `perspectives.md`. A caller that gives no path makes the reviewer load the whole skill, as before: no saving there, no loss.

**Proof.** Offline tests read the three files as text. The keep rule of the pilot arm `item3` (subagent tokens at least 3,000 lower than base on fixture f4) decides whether the change stays.
