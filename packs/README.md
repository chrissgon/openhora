# Packs: what gets installed

Harnesses load the name and description of every installed skill into every session, and most cap that catalog and truncate beyond it. Installing everything always does not scale past a few dozen skills. A pack is the unit of installation: a list of skill patterns that an adapter resolves against `skills/` at install time.

```
packs/default.txt     everything except optional areas; what `install.sh` uses when no --pack is given
packs/all.txt         everything, optional areas included
packs/assistant.txt   the optional assistant area only
packs/business.txt    the business area: the scope of the task runtime's business area agent
packs/brand.txt       the five skills of the brand flow (flows/brand.json), `brand-profile` and `brand-video-identity`: the scope of the task runtime's brand area agent
packs/design.txt      the design chain: the four skills of the design flow (flows/design.json) and the PRD and the two steps after the brief (`product-prd`, `design-execute`, `design-handoff`), `product-backlog` (flows/new-project.json) and `product-roadmap`: the scope of the task runtime's design area agent
packs/planning.txt    the router skill, the brief, the critique and the research (`core-orchestrator`, `core-clarify`, `core-critique`, `core-research`): the scope of the task runtime's planning agent
packs/code.txt        the two skills of the code-change flow (flows/code-change.json) and the engineering skills of the build-feature, improve-code and fix-bug flows, and `eng-codebase-map`: the scope of the task runtime's engineering area agent
packs/marketing.txt   the two skills the marketing area agent's handlers run (`mkt-engage`, `mkt-vote-round`) and the weekly routine of the published posts: the scope of the task runtime's marketing area agent; not in the packs in use
packs/content.txt     the three skills that write content through a task (`mkt-content-plan`, `mkt-social-copy`, `mkt-messaging`): the scope of the task runtime's content area agent; `mkt-publish` is in no pack, it stays a code path of the runtime
```

## Format

One pattern per line. `#` starts a comment.

- `eng-*` — glob on the skill name
- `area:engineering` — every skill whose `metadata.area` matches
- `!asst-*` — exclusion, applied after inclusions
- `biz-business-model` — an exact skill name

Resolve a pack with `python3 scripts/select_skills.py --pack <name>`; adapters accept `--pack <name>`. One pack is installed at a time: installing another pack removes what the earlier one installed and the new one does not select. A pack that selects no skill is reported and installs nothing (`assistant` selects `asst-answer`, the skill the runtime's `ask` runs; it is the only skill of that area today).

Add a pack when a real installation needs a different subset (a project that only does engineering, a marketing team). Do not add packs speculatively.
