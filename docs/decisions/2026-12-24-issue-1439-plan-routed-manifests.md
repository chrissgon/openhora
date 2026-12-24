## 2026-12-24: Runtime manifests of the four routed skills (#1439)

**Why.** `product-roadmap`, `eng-security-review`, `ops-branch-sync` and `core-agents-md` had routing rows and a manifest of reply phrases only, so `plan.from_skill` refused them.

**Decided.**

- None of the four is a mandatory milestone: none of them asks for the person's approval written inside a document. `ops-branch-sync` is held by its gate (`push`, `<tmp>/payload.md`), as `ops-pull-request` is. No effect kind executes `push` or `dismiss` from a gate, so a gate run opens a review and code runs nothing.
- `eng-security-review` names its durable payload file, `.workbench-local/payloads/<date>/payload.md`. Its fallback, a `mktemp -d` folder for a project where git does not ignore that path, is not named (a manifest holds one path).
- `core-agents-md` lists no document: `AGENTS.md` is not a document by the path rule (`runtime/path_rule.py`), so an entry would mirror nothing.

`runtime/tests/test_plan_routed_skills.py` keeps every built skill of the routing table in the default pack plannable. The manifests are outside each skill's content hash, so no evidence or band changes.
