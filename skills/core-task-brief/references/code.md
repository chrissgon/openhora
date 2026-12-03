# A brief for a `code` task

Read this at the step that writes the brief when `Kind` is `code`.

What is specific to code: every anchor is a place of the project that you have opened, with the line's text copied; `Acceptance` has a command the executor runs and the session reruns; `Result` carries the executor's check line.

- An anchor is `path:line` in a code span, a dash, and the text of that line in a second code span. The checker looks for the text within 3 lines of the line number, so write the line as it is now, with its indentation dropped or kept, but never reworded.
- A file the task creates has no anchor of its own. Anchor the place that calls it, or the neighbouring file whose style it copies, and name the new file in `Change`.
- The check command is run by the executor before and after the change. Write its expected result as a line the command prints, never "it works".
- Attack each invariant in a scratch copy: write one way the change could break it, and make sure an acceptance command would fail then. An invariant no criterion catches gets a criterion.

## Worked example

A brief for a task of the fictional project `tinykv`. The executor is the skill `eng-implement`.

```markdown
# Brief: expire keys on read

- Owner: core-task-brief
- Language: en
- Status: draft
- Date: 2031-03-04

## Task
`Store.get` returns nothing for a key whose time to live has passed.

## Kind
code

## Skill
eng-implement

## Anchors
- `src/tinykv/store.py:41` — `    def get(self, key):`
- `src/tinykv/store.py:42` — `        return self._data.get(key)`
- `tests/test_store.py:18` — `def test_get_missing_key():`

## Change
In `src/tinykv/store.py`, `get` compares the stored expiry of the key with `self._clock()`. When the expiry is not None and is not later than now, it deletes the key and returns None. `set` and `delete` are not edited. The tests in `tests/test_store.py` for expiry are the only tests changed, and they are already written and failing.

## Invariants
1. A key set with no time to live is returned on every read.
2. `get` of a missing key still returns None and raises nothing.
3. `Store.set` and `Store.delete` behave as before.

## Acceptance
- `python3 -m pytest tests/test_store.py -q` → `0 failed`
- `python3 -m pytest tests -q` → `0 failed`, with the same number of tests passing as before plus the expiry tests.

## Out of scope
- `docs/workbench/state.md`
- `src/tinykv/persist.py` and everything under `tests/` except the expiry tests

## Stop if
- an anchor does not match the code
- the change needs `set` or `persist.py` to change
- a test other than the expiry tests fails after the change

## Review
standard: no entry of the hard-limit list applies; it changes the read path of an in-memory store.

## Assumptions
Assumption: `self._clock` exists and returns seconds, as `set` uses it at `src/tinykv/store.py:30`.
```

After the executor ends, its `Result` reads:

```markdown
## Result
- Check: `python3 -m pytest tests/test_store.py -q` → before: `3 failed, 9 passed`; after: `12 passed`
- Files changed: src/tinykv/store.py
```
