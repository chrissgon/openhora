## 2026-12-20: Effort per agent, stated in the core and mapped by the adapter (EFF2 item 6; issue #1126)

An agent states how much reasoning it needs in `metadata.effort`, one of `light`, `standard` or `deep`. The validator rejects any other value and accepts an absent key. The Claude Code adapter maps the words in `build.py` (`light` to `low`, `standard` to `medium`, `deep` to `high`) and writes `effort:` into the built agent's frontmatter, unless the agent's override already sets it. The other adapters ignore the key.

Levels (maintainer's decision D9): reviewer, implementer and researcher `standard`; social-manager `light`. Each agent's `metadata.version` is raised by its minor part. `AGENTS.md` gains one sentence about the key (D14).

Given up: effort per step of the main session. The quality of a review at a lower effort is read only through the findings and the hidden tests of fixture f4, so the reviewer is not set to `light`. The implementer, the researcher and the social-manager levels are measured by no arm.

Keep rule: the pilot arm (`--label item6 --arms E --fixtures f4`) keeps the item when the reviewer starts a review in at least 2 of 3 rounds, reports findings in each, and its subagent cost is at least 10% below base; if the harness's default effort for the reviewer's model is already `medium`, nothing changes and the item is dropped.
