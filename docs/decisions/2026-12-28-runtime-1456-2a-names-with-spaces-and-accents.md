## 2026-12-28: a change set takes names with spaces and letters of any script (RUNTIME-1456-2A; issue #1456, part A)

A name with a space or an accent was refused, and one refused name blocks the whole change set. Such names are normal for a person who does not write in English.

**Decided.** A closed set of names is taken, by one function carried letter for letter in `runtime/changeset.py` and `providers/vcs/github.py`; `contracts/runtime.md`, "The names a set takes", states the rule. ASCII names that were taken stay taken. Paths are compared by `NFC(casefold(NFD(path)))`, so that two spellings a Mac or a Windows disk reads as one file count as one. For a protected path that comparison is made beside the comparison as written, never instead of it: folding turns `ß` into two letters, and a pattern with `?` would stop covering a path it covers today.

**Rejected.** Renaming the file to a safe name (links to it break, and nobody asked). Taking whatever git takes (patterns, flags, `=`, which cuts the provider's `--file`, hidden characters and look-alikes). Fixing the form of an accent silently (the run's files and the set would name different files).

**Limits.** `[id].tsx`, `$x`, emoji and the long dash stay refused, and so does a decomposed name already in a repository. A whole word of another alphabet can still look like an English one, and so can letters outside the three alphabets of the mixing rule, or written as full-width or mathematical forms. A digit or a sign ends a word, so letters of two alphabets on its two sides pass. An ASCII path is compared with the protected paths as before, so `strasse/` is not covered by an entry `straße/`. An older Python knows fewer letters and refuses more. `CON.txt` and `.Claude` were taken before and still are.
