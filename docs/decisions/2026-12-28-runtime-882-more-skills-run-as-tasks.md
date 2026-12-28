## 2026-12-28: three more skills run as tasks, the others are written exceptions (runtime-882; issue #882)

**Built.** `eng-codebase-map`, `brand-profile` and `brand-video-identity` have a runtime manifest and are in the pack of their area. `core-critique`, `core-research` and `product-roadmap`, which had a manifest, are in a pack too.

**A new manifest key, `one_of_outputs`.** `eng-codebase-map` declares two documents and writes one, by its own rule, so a run with a manifest alone ended `unclassified`. A group says which outputs stand for each other: when a run wrote one, the others are not missing. A file that was only there already settles nothing.

**What stays out, and why** (`runtime/tests/test_plan_routed_skills.py` holds the same list):

| Skill | Why it is not run as a task |
|---|---|
| `ops-repo-baseline` | A run's copy holds no history and no file with what looks like a credential: its report would call the repository clean |
| `core-security-audit` | The copy leaves out the files a check must see (a secret, a link, a tool's settings folder): it could answer "install" |
| `core-project-init` | The state file it creates is refused when the project has none, and `AGENTS.md` and `.gitignore` do not come back |
| `core-skill-creator` | It changes the platform's own repository and runs its lab tests, which start containers |
| `mkt-publish` | It stays a code path: code publishes after the approval of the exact content |
| `ops-ci-pipeline` | Its gate asks to push and deploy, and no gate of a task can do either. A later path: a flow that writes the pipeline and ends in `ops-pull-request` |
| `ops-branch-sync`, `core-agents-md` | Refused before this entry, for the reasons beside them in the test |

Five more have a manifest and are in no pack in use: `asst-answer` (the optional assistant area: `ask` runs it once a project gives an area agent the pack `assistant`), `eng-security-review` (it reads the alerts through the code host, which a run does not have), `mkt-engage` and `mkt-vote-round` (they run through the marketing area agent's handlers; `packs/marketing.txt` is not in use) and `mkt-video-animations` (only the video operation runs it).

**Questions after a working file.** A run that wrote only working files under `.workbench-local/`, and the state file, and asks is a `question`: `brand-video-identity` writes its aggregate before it asks.

**What a person is not told.** A codebase map can miss a file the copy left out (it looks like it holds a credential), and the card does not say so.

**Rejected.** A manifest for the two checking skills with a warning on the card: a warning beside "0 findings" is still a false "clean". Changing the outputs of `eng-codebase-map` in its frontmatter: a new content hash asks for a paid test. `brand-profile` with the web forced on: it was never measured so, and it would stop seeing the project's files.

**What it costs.** No skill changed, so no version bump and no lab test.
