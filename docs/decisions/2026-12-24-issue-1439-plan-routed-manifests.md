## 2026-12-24: Runtime manifests of the routed skills (#1439)

**Why.** `product-roadmap`, `eng-security-review`, `ops-branch-sync` and `core-agents-md` had routing rows and a manifest of reply phrases only, so `plan.from_skill` refused them.

**Decided.**

- `product-roadmap` and `eng-security-review` have a whole manifest. Neither is a mandatory milestone: neither asks for the person's approval written inside a document.
- In a run, `eng-security-review` cannot fetch the alerts, so it asks for an export. Its gate (`dismiss`) has no effect kind: a gate run opens a review, and a dismissal is always the person's.
- Its manifest names the durable payload file, `.workbench-local/payloads/<date>/payload.md`. The `mktemp -d` fallback is not named (a manifest holds one path). Its `asking_openings` is empty: the templates open with `##`, which `runtime/endings.py` strips from a reply and not from an opening.
- `ops-branch-sync` stays refused, so nothing is delivered for it: a run's copy is a new repository with no remote and no history, and the skill would answer "already up to date", which is false.
- `core-agents-md` stays refused, so nothing is delivered for it: `AGENTS.md` is of the class `other` (`runtime/path_rule.py`) and `core` is no code area, so the run would end `done` with nothing returned while the reply says the file was updated.

`runtime/tests/test_plan_routed_skills.py` names these two, and the eleven routed skills with no manifest, as exceptions that may only shrink. The manifests are outside each skill's content hash, so no evidence or band changes.
