## 2026-12-23: the doctor says whether the skill list has room for the descriptions (T18, part of #863)

**The decision.** `python3 scripts/doctor.py [--project <dir>]` reports, for each adapter with an installer, whether the harness's list has room for the descriptions of the skills that are really installed: `fits`, `tight`, `short`, `not-set`, `none` or `not-known`, with what to do. It reads files only: no model call, no host, no write.

**Where the rule lives.** In the adapter: the doctor calls `check` of `adapters/<harness>/listing_budget.py` when there is one, and says `not-known` when there is none. Only `claude-code` has one. It shares the line and the margin with `compute`, whose output is unchanged. The rule is the one Claude Code publishes (code.claude.com/docs/en: skills, settings, settings-reference, env-vars, plugins-reference; read 2026-12-23): where personal, project and plugin-folder skills are found, the order of the settings files, the cut of a text at 1,536 characters, the hidden and the name-only skills.

**What counts.** What is in the folders, not what the pack says: a pack installed in parts, a short listing and skills of others are counted as they are. What cannot be seen (Claude Code's own skills, plugins installed another way, skills of an account, older command files, settings an organisation manages) is named in a note, and `fits` asks for the installer's margin on top of what was counted. With no value set, the room depends on the model, which the doctor does not know, so it says `not-set` and never `fits`.

**What cannot be read.** A settings file that cannot be read gives `not-known`, with its path and none of its text. A description that cannot be read is counted as its name; it can take at most the cut length, so the answer stands when both ends give the same one, and is `not-known` when they do not.

**The exit code never changes, `--strict` included.** Like the eval image, this is a report on the person's own tool, and partly an estimate; `--strict` stays the test of requirement classes.

**`agents-dir` stays `not-known`.** Several tools read that folder, each by its own rule. Codex publishes one (developers.openai.com/codex/skills, read 2026-12-23): 2% of the context window, 8,000 characters when the window is unknown, and by default no descriptions in the first list at all (`omit_skill_descriptions`). A check for it would need to know which tool the person uses.

**Rejected.** Asking the installed tool for its list: a model call. Counting the pack instead of the folders: it misses what others installed. Reading the tool's own list of installed plugins: no published format was found for it.

**Open in #863.** The measurement per harness and per pack of what reaches the model, and the other harnesses.
