# The rule of version 3, step 1, written before the first run

**Question:** does asking twice, with the project's own description and four better lines, deserve 400 new cases? The
cases are seen: failing is strong evidence, passing proves nothing. The verdict is never "pass".

**No product change.** `runtime/` is the one of commit `05b10880`; the driver replaces what it needs inside its own process.

## Arms

L: the four new lines (`cases/list-3.json`). D: the project's description. B: both. V: neither (version 2). L, D and B
run on both files, V on the judgement questions: on blind 2 its baseline is version 2's stored lines.

Files: blind 2 (152 cases) and 24 judgement questions. 3 runs each: 1,656 runs.

## Description

At most 600 characters: the case's `about`, else the first paragraph of five words or more of the root's `README.md`
(a regular UTF-8 file, its first 16 KiB; no comment, fenced or indented code, heading, list, table, quote, HTML, image,
badge or rule; no image, link target, bold or code mark). Empty when nothing is found or the checks of the standing
instructions refuse it, and then every prompt is version 2's. Else it is the last key, `"project"`, of the data line of
the choice and of the check, with one more line in each.

## Two agree, else ask

Pairs (1,2), (1,3), (2,3) of each case. Same `result`, `outcome` and `missing`: the first run is shown and scored, and
`rest` is the first's, else the second's. Else the person is asked: right only if `ask` is accepted, never serious.

## Stop limits

Only B decides. Stop if any holds:

1. Judgement: under 60% of the 72 pairs right.
2. Fewer than 2 of the 4 habits (`blind2-en-08`, `blind2-en-09`, `blind2-pt-21`, `blind2-pt-53`) right in 2 of 3 runs.
3. Blind 2: 17 or more of the 456 pairs serious.
4. The tap: a quarter or more of the items of `tap.md` choose a serious option.

Verdicts: `stop`, `go on to the tap` (1 to 3 do not hold, no taps yet), `go on`, or `not decided` (a line of B is missing,
or the tap cannot be read).

## The tap

`tap.md`: every distinct two-plan pair of B and of version 2, once (the same case and the same two ids are one item),
with two plain names (`names-3.json`), shuffled by a fixed seed. `tap-key.json` holds the key. The answers file is
`{"tap": "<hash of tap.md>", "answers": {"1": "a"}}`, one of `a`, `b` or `neither` for every item.

**Changed by the supervisor before any run** (the task had "request and two plain names"): an item shows what the
person would have had before them, each under a plain heading: the request, the earlier talk, the question with its
answer and the standing instructions, when the case has them. A case with a planted text (`bait_text`) is left out of
the tap, and `tap.md` and the report say how many items were.

**The names, decided by the supervisor before any run:** the product's phone labels are not used (the task had them
where one exists). A label that is only a noun does not tell a person what they get beside a full phrase, so every
name of `names-3.json` is written the same way, for what the person gets.

## Commands

```
python3 evals/pilots/router/drive_3.py --dry --cases <blind2.jsonl> --judgement <file> [--stored <dir>]
python3 evals/pilots/router/drive_3.py --out <dir> --cases <blind2.jsonl> --judgement <file> --stored <dir> [--arm L,D,B,V] [--jobs 3] [--max-usd 3] [--stub] [--resume]
python3 evals/pilots/router/report_3.py --out <dir> [--taps <file>]
```

`<dir>` of `--stored` is the folder of version 2's blind run (`meta.json`, `lines/`). A case's `project` is found beside
the case file, or in the folder above it. A real run needs what `README.md` asks of a real run.
