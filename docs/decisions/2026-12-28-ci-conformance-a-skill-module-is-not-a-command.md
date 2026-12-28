## 2026-12-28: a module of a skill is not probed as a command (ci-conformance)

**What happened.** `scripts/tests/test_cli_conformance.py` probed every file directly under `skills/*/scripts/`. A change split a module (`browser.mjs`) out of a script, and the test failed on it on `main`. CI of that change was green: `scripts/select_tests.py` chose the test for no new file, because the test finds the files by a glob and names none.

**Decision.**
1. A file is a module, and not probed, only when both hold: another script of the same folder imports it by a relative path, and it shows no sign of reading arguments or of an entry point of its own. A Python import of a sibling by its module name counts as a relative path. Every other file is probed, and a doubtful mark (one in a comment, say) means probed.
2. Any file added, changed or deleted directly under `skills/*/scripts/` also selects the conformance test (rule 10 of the selector). The hook's `--direct` set is unchanged: CI's selection is the gate.

**Rejected.** A list of names (it grows by hand and can hold a command); the header comment "Not a command" (a claim nobody checks); a line in the expected-failures list (the list stays empty); changing the skill's file (its content hash is what the recorded model runs count for).

**Limit.** The signs of an entry point are read from the text. A file that a sibling imports, reads nothing of those signs and still does its work when run would be left out of the probes.
