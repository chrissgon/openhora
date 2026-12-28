## 2026-12-28: a file left out of the conformance probes is also run (ci-conformance)

This corrects the **Limit** of `2026-12-28-ci-conformance-a-skill-module-is-not-a-command.md`.

**What was wrong.** The signs of an entry point are read from the text, and the text cannot name every way to read an argument or to start (`input()`, `fileinput.input()`, `sys.orig_argv`). A command written so, imported by a sibling, left the probes. Only a test that named `browser.mjs` as the one module would have caught it, which is the list of names that entry rejects.

**Decision.** Every file left out of the probes is run, with and without an argument, and must exit 0, print nothing and write nothing. The test that named `browser.mjs` as the only module is replaced by this one.

**Rejected.** More marks: the list has no end.

**Limit.** A file that is silent when run with empty standard input (a bare `cat`) would still be left out.
