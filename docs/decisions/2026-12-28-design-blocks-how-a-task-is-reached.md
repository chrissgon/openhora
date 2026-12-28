## 2026-12-28: each flow says how its task is reached (DESIGN-BLOCKS; `design-ux-flows` 1.4.0; #982)

The flows listed the steps of a task and nothing about where a person finds its start, so a task done many times a day could sit behind a settings page and pass every check.

- Each flow now has `Frequency:` (`often`, `sometimes`, `rarely`; `(assumed)` with no source) and `Access:` (screen, region, number of actions on a wide and on a narrow screen). The header has `Entry: SCREEN-n`. The skill decides them and asks nothing.
- `lint_flows.py` requires these fields and checks them: `access-count` (the number is the number of numbered steps; the narrow one is not smaller), `access-region` (the region is one of the screen's) and `access-often` (an often task starts on `Entry`, in one of its first three regions, or says why not).
- `design-system` and `design-brief` read the flows and do not change: only this skill runs this lint.

Rejected: a limit on the number of actions. It would be a number from memory, an invented rule.
