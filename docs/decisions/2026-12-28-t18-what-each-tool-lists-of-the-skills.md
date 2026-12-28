## 2026-12-28: what each tool shows a model of the installed skills (T18; docs)

T18 is done when every installed description reaches the model on each supported harness, or the installer says which do not. The second ending applies: `adapters/agents-dir/install.sh` says it after an install, and the adapter's README holds the settings that change it.

**Method.** No model ran. A tool writes the list of skills into its request, so a local stand-in for the provider receives it whole, which is exact where a model's quote of its list is not. The home was empty, the key a placeholder and every other address closed. Run on the repository at `c7140bb4`.

| Tool | Setting | Pack | Descriptions that arrive whole |
|---|---|---|---|
| Claude Code 2.1.358 | what `install.sh` writes | each of the 10 packs | all (`default` 56 of 56) |
| Claude Code 2.1.358 | no room set | `default` | 45 of 56 |
| OpenCode 1.19.4 | its own | each of the 10 packs | all (`default` 56 of 56) |
| Codex 0.180.0 | its own | `default`, `code` | none: names only |
| Codex 0.180.0 | `omit_skill_descriptions = false` | `default` | all 56 arrive cut |
| Codex 0.180.0 | the same | `code` | 11 of 11 |
| Codex 0.180.0 | the same, and `max_context_tokens = 10000` | `default` | 56 of 56 |

**Limits.** The Claude Code figures were measured with `claude-haiku-5-5`; the room for the list can depend on the model's context size, so another context size may give another number. Codex was run with a model name it does not know, where its limit is 8,000 characters; with a known model it is 2% of the context. Cursor, Cline and OpenClaw, which the adapter also names, were not measured. The result holds for these versions.

**Rejected.** Asking a model once for each tool and pack: it costs money and is less exact. Writing the person's Codex settings: a file of another tool, for a person who may not use it. Keeping the measuring scripts in the repository: they are tied to versions of other people's tools and measured something once.
