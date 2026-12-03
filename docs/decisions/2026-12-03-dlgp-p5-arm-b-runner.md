## 2026-12-03: Arm B installs the project's delegation block in each round's copy (DLG-P P5; issue #1090)

Decision: for arm B (`--plugin-dir` given) the runner of the pilot runs `skills/core-project-init/scripts/init_project.py --root <work> --apply --autonomy end --docs all --name pilot` on the round's copy before the baseline commit. It creates `docs/workbench/state.md` and the workbench section of `AGENTS.md`. The script is deterministic and calls no model. The scorer's base for arm B is the copy after the install, so those two files never count as outside scope, and the baseline commit comes after the install, so `git diff` shows only the session's work. A non-zero exit of the script fails the round: no line is appended. The prompt stays word for word the same in both arms.

The block is the one the project's own onboarding writes, installed by the same script a person would run. Arm A has neither the block nor the workbench plugin and keeps a pristine fixture as its base. The session environment of arm B sets `WORKBENCH_ROOT` and keeps the VM's default of `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`.

OPEN-7 (autonomy mode): `end` is chosen because a headless round has no person to approve a checkpoint. Recommendation: keep `end`.

The runner also gets `--dry-run-setup`, which builds the round folders, prints their paths as JSON and exits 0 without calling `claude`, so the setup can be tested offline. Arm B without `--plugin-dir`, or arm A with one, is refused (exit 2).

Alternatives rejected: putting the block into the prompt (the prompt must stay identical across arms), and a per-round checkpoint mode (nobody could answer it).
