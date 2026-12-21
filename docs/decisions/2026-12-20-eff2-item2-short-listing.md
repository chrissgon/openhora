## 2026-12-20: A short skill listing for the Claude Code build (EFF2-ITEM2; #1126 item 2)

Decision: the adapter's build and installer take `--listing full|short`. `short` builds `skills/` with the `core-orchestrator` link alone, so the session lists one skill instead of the pack's, and the other skills are loaded by reading their `SKILL.md` from the checkout. The default stays `full` on this branch; the maintainer's decision D7 of stage 2 makes `short` the installer's default once the item is kept by the pilot and the routing runs (a one-line change of `LISTING` in `install.sh`).

Core: `frontmatter.py installed <name>` prints the path of an installed skill's `SKILL.md` (in the pack, or any sibling outside a checkout) or says it is not installed; step 4 of `core-orchestrator` uses it and defines loading a skill as "through the list of skills when it holds the skill, otherwise reading that `SKILL.md`"; the small `Next:` line of `gate.py` says the same. Class Y for `core-orchestrator` (no stop rule, gate or side effect edited); the full test is folded into the one at landing.

Given up (principle 13): a skill the session does not list has no `/openhora:<skill>` command; an agent that loads a skill by name finds only the listed one (the skills that `implementer`, `researcher` and `social-manager` list in `metadata.skills` are not listed under `short`; none is on a stage 1 session path; the reviewer gets file paths from ITEM-3); a description no longer helps the harness choose when to load a skill, so routing rests on the routing table and `gate.py`. Saved: about 44,500 characters of listing in every session. Kept only if the pilot's first-prompt tokens fall by at least 5,000 against the base, the five generic checks hold and no route moves in the routing runs.

A person who builds a non-default pack with `short` sets `WORKBENCH_PACK` to that pack, since `frontmatter.py installed` reads the pack from it.

Alternative rejected: shortening every description instead (already done on 2026-12-08, 25,302 characters left) keeps the listing but still pays for it in every session.
