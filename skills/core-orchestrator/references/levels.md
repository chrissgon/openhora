# Levels of the code flows

Read this on a code route of step 9 of `SKILL.md`. At `standard` or `large`, also read [levels-large.md](levels-large.md) before you write the card or go on at that level: it holds the steps of those levels and rules 2, 4, 5 and 6. The steps are the `by_level` key of `flows/<name>.json`; a test keeps both files equal to it.

## 1. The level

Take every signal that applies; the highest level among them wins.

| Signal | Level |
|---|---|
| The change touches 1 or 2 files and fewer than 50 lines, tests not counted | small |
| It touches 3 to 10 files, or 50 to 400 lines | standard |
| It touches more than 10 files, or more than 400 lines | large |
| It touches security: authentication, authorization, a secret, a permission, input from outside the program | at least standard |
| It changes or removes an existing public interface or format that others already read: an exported function, an API route, a command-line option, a file format, a schema | at least standard |
| It migrates data or a schema, or moves a dependency to a new major version | large |
| The person says "quick" or "small" | small |
| The person says "with review", "careful" or "large" | large |

Count files and lines from the request and the files you have seen; before you have read them, the count is an estimate (rule 3). Write the level in one line, `Level: <level> (<reason>)`, where the reason is the signal that decided it, for example `Level: standard (changes the exported function parse_date)`. The person changes the level with one word, `small`, `standard` or `large`: write the card again with that level and the reason `set by the person`. When the work outgrows its level (more files or lines, a signal found later), write a new `Level:` line with the reason and go on with the steps of the new level from the first one not done.

## 2. The card

Write it below the routing block, in 4 to 6 lines, before any tool call that reads or changes code, at every level, `small` included; with the level estimated from the request when the files are not read yet (rule 3). Then start the first step without waiting for an answer (at `large`, Stop rule 6 comes first):

```
Flow: <flow-fix-bug | flow-code-change | flow-improve-code | flow-build-feature>
Level: <level> (<reason>)
Steps: <the Steps cell of that level>
Documents: <the Documents cell of that level>
Change the level with one word: small, standard or large.
```

The card suggests the steps; it does not force them. A step of the card that you leave out gets one line, `Deviation: <step> because <reason>`, in the reply where you leave it out. The stop rules and the confirmation gates of the skills a step loads hold at every level.

## 3. Rules of every level

1. At `small`, do the steps yourself in this session: load none of their skills and write no document. Before any file is written, ask a decision the request leaves open only when it changes what the person sees or an interface (a name others call, a format, a default), with a recommended answer; never ask for the name of a test or of an internal variable. When the change is done, propose the commit and do not make it; a pull request is prepared only when the person asks for it.
3. The first `Level:` line, in the card, is an estimate from the request. Once you have read the files the change touches (for `flow-fix-bug`, once the cause is known: a file and a line), write a new `Level:` line only when the level changes. For `flow-fix-bug`, find the cause first: at an estimated `small`, in this session, writing nothing; otherwise with the `root-cause` step. When the level rises above `small`, the `root-cause` step writes the plan with the cause you found.
7. Tests: at `small` and `standard`, run only the tests of what changed (the test files of the changed modules and the tests you added); run the whole suite only at the end of a `large` change, or when the person asks. When the project's `AGENTS.md` says which tests to run, it wins.
8. When the checks fail twice on the same change, do not try a third time: write a new `Level:` line one step up, with the reason `checks failed twice`, and go on with that level's steps from the first one not done. At `large`, Stop rule 6. A check fails when it fails after a change meant to make it pass; the first, expected failure of a test you just wrote does not count.
9. When the last step is done, end the reply with the line `Next task: clear or compact the conversation first.`, above the `Skill check` line when the reply ends with one.
10. After the person answers a question of rule 1 or approves the plan of Stop rule 6, keep the level and go on from the first step not done; write no new card.

## 4. Steps at small

### flow-fix-bug

| Level | Steps | Documents |
|---|---|---|
| small | tests (eng-unit-tests) → implement (eng-implement) | none |

### flow-code-change

| Level | Steps | Documents |
|---|---|---|
| small | implement (eng-implement) | none |

### flow-improve-code

| Level | Steps | Documents |
|---|---|---|
| small | refactor (eng-refactor) | none |

### flow-build-feature

| Level | Steps | Documents |
|---|---|---|
| small | tests (eng-unit-tests) → implement (eng-implement) | none |
