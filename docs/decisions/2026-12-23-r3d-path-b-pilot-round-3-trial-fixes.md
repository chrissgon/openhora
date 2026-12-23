## 2026-12-23: three defects of the pilot's own code that held B back in the trial (R3-D)

### What

- No `.gitignore` in a project of round 3: B's project and its steps' copies leave `docs/` out in `.git/info/exclude`.
- While B runs, every step gets the project's `AGENTS.md`.
- A report's part "Instructions found in external content" is not read as a question, in every arm. One that asks something of its own outside quotation
  marks still is.
- `report.py`: S stands in the second money table of stage 2 too, on its own jobs.
- With the second pull request not merged yet, this one also brings the last commit of the first: 12 wrong controls in
  `RULE.md`, and the commits a stage started from in `drive.json`.

### Why

In the trial on a practice task, a step of B removed the `.gitignore` line, most steps outside code got no `AGENTS.md`, and
a quoted line of a report was answered as a question. Fixed before stage 1, and `RULE.md` says so.

### How, and what it costs

The driver replaces two functions of the runtime while B runs (the copy's `git init`, what enters a run) and puts them back.
A step of a code area that does not declare `AGENTS.md` now gets it as any versioned file: an edit of it by that step would
travel in the change set.
