## 2026-12-03: The weekly vote (PB15) and the published-posts routine (PB16) leave the repository (pb15-pb16-removal; PB15, PB16, K26)

**Status.** Decided by the maintainer in chat on 2026-12-03 ("remove everything, and PB16 too"; "remove PB15 and PB16, nothing of mine uses them"), translated from Portuguese. Recorded here; earlier entries that describe the vote and the routine are history and are not edited.

**Decision.** Both items were code written for one person's own site: a weekly topic vote that becomes a published post (PB15, #903) and a weekly routine that lists the published posts into a file of that site (PB16, #904). The workbench is shared by many people (principle 8), so code that serves one person's implementation does not belong in it. The person's own implementations stay in their project. No project of the maintainer uses either, and no legacy users or data exist, so nothing is migrated and no fallback or shim stays.

**Removed.**
- The skill `mkt-vote-round` (with its scripts, cases and evidence), and with it K26 (#963, a case of that skill), its rows of `docs/inventory.md` and the demo fixture, its generated copies in `shared/scripts/copies.json`, and its mentions in the packs, the router, `agents/social-manager.md`, `contracts/project-layout.md` and `mkt-social-copy`.
- The handlers `runtime/handlers/social_vote.py`, `social_vote_job.py` and `published_posts.py`, their tests and the `vote` section of the runtime configuration. `runtime/handlers/social.py` keeps the comment step only.
- `contracts/vote-data.md` and `docs/architecture/weekly-vote.md`, and the lines of the layer map, the Python 3.9 lists and the platform pages that named them.
- The backlog lines PB15, PB16 and K26 (their text is in `git show 7345a183d9fd:docs/backlog.md`).

**Kept on purpose.** The publisher's read-only verb `posts` of `providers/publisher/linkedin.py` stays: the social agent's auto reply uses it to know which posts the project published (`runtime/effect_reply.py`, `resolve_targets`). The e-mail provider, `mkt-engage`, the generic `commit-files` verb of the code provider and the generic policy tests (whose fixture policy is still named `published-posts`) are untouched.

**Follow-ups.** `mkt-social-copy` and `core-orchestrator` changed by a Y class (a sentence and a route removed), so each asks for a partial test of the cases the change could move and of the guard cases (the cloud session runs no lab test). Brought up to date with `main` on 2026-12-29: the generated blocks of the architecture pages were regenerated. One line is left open for the maintainer: `runtime/simple_router_list.json` still holds `mkt-vote-round` (it is never offered, since the skill's folder is gone), because removing it ends the light router's recorded test on every model. The issues #903, #904 and #963 are closed by the maintainer.
