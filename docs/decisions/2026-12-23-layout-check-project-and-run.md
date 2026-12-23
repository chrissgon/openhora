## 2026-12-23: a read-only check of where a project's files are, and of what a lab run wrote (LAYOUT-CHECK; issue #981, points 1 and 2)

`scripts/layout_check.py` has two subcommands, `project` and `run`.

- D1: one script, so that there is one reading of the contract: the skills' declarations, the owner table's rows, the slots no skill writes and the tree.
- D2: registering a document in `docs/workbench/state.md` is how a person says it is there on purpose.
- D3: only a place with evidence is a finding (exit 1). A file with no slot in the contract is a note (exit 0).
- D4: a place is named only on evidence: the Owner line of a skill, the same path in another letter case, a root folder beside the area folder of the same name, or a path only one other area can hold. A plain file name in another area is none, a planned slot is none, and a copy beside the live document is a note.
- D5: an ignored file is quiet, except under the workbench's own ignore block, which covers the area folders most likely to drift.
- D6: exit 3 when nothing was found but something could not be read, so that an incomplete answer never reads as clean.
- D7: the tree of the contract is parsed for the planned slots, which no other reader has.
- D8: `run` reads the facts the runner wrote, makes no comparison of its own and runs nothing. It allows what the case's other skills declare, since such a run hands work over to them.
- D9: what the contract does not settle is said on one line and never judged: folders directly under `docs/` it does not name (a documentation site and a folder named in another language look alike), a root folder named as an area when `docs/` has no such area, and other Markdown files a run created.
- D10: git runs with no protocol allowed and no lazy fetch, because the checked project's own git configuration could otherwise start a program.
- D11: the layer map lets this script, and no other new one, read `runtime/skill_meta.py` and `runtime/path_rule.py`: two rules that import nothing of the runtime and write nothing, reused instead of copied.

Known limits: a post or a document at the project's root with no Owner line is quiet, because a blog looks the same. Inside an area folder that git ignores, git names that folder's pattern, so a narrower ignore pattern there has no effect.
