## 2026-12-13: The video identity skill, and the lesson of its first real run (VQ-P7a-2)

**What it builds on.** VQ-P7a-1 (`reference-export`) copies the closed numbers of a measured video into the project, `.workbench-local/video/facts/<id>.json`, marked `own` or `reference`. This package is the skill that reads those copies: `brand-video-identity` 0.1.0, with `scripts/aggregate_facts.py` (a median, quartiles and a count for each token of a closed list, whose source is `own` or `reference`), `scripts/check_identity.py` (the identity JSON against its closed schema and the aggregate, every figure of the document against the key it cites), `references/tokens.json` (the closed list, read by both scripts; `references/tokens.md` says it in words and a test keeps the two equal), and a template.

**The lesson of the real run** (8 public short videos of 4 creators, 2 each, measured on the Mac with the same copy rules; the numbers stay in the maintainer's project).

- Stable across all creators: speech rate about 179 words a minute (the middle half 152 to 204), the first word at 0 s, about 11 words in the first 3 s, subtitle cues of 5 words lasting about 1.4 s, only hard cuts, low saturation. A hook (the first beat) with a question or a digit in only 1 of 8.
- Split in two styles: cuts a minute of 0, 0, 2.1, 2.1 against 6.8, 9.2, 9.3, 14.3. The median of all eight (4.4) describes none of them; shot length split the same way. **Rule:** when the videos of a token split in two groups, the skill asks which group to follow and never averages across them; once chosen, every token is recomputed on that group's videos (`--only`). The split is found by code: each side keeps at least 2 videos, and the lower side's largest value times 2 is at most the upper side's smallest.
- Noisy or missing: the end of the hook (3 to 64 s), the caption band (two videos with none), zoom `unknown` in every video (the measuring image has no stabiliser filter), the first-3-seconds cut count (0 in 7 of 8).
- Source limits: the subtitle cues are the platform's caption track, not the captions burned into the picture; a platform may give subtitles only for a language asked for in its own code, and before that was fixed no reference of it had speech facts.

**Readings of the spec** (each a choice where the brief left room).

1. The aggregate also prints `gap` (own and reference medians apart by more than the references' own spread, the 75th minus the 25th percentile, with at least 3 references) and `reference_spread`, so that stop rule 5 is computed and not judged.
2. A token with a `split` has no value in the JSON: status `open`, value null. Once the person chooses a group, the aggregate is run with `--only` on that group's ids, the JSON carries `group` (`token`, `side`, `videos`) and the checker requires that run.
3. The closed token list is a JSON file, `references/tokens.json`, and both scripts read it from there; a share of cuts (hard, soft, fade to black) is the counted field divided by `cuts.count`. A yes-or-no token (the hook is a question, holds a digit) has as value the number of videos where it is true.
4. A string in a facts file that is not one of the export's closed words (or a key that is not lower-case letters, digits and underscores) skips the whole file with the reason `unexpected text`; the script never prints it. The skill opens the file to quote the string as an instruction found in external content.
5. Medians and quartiles are inclusive and rounded to 2 decimals, halves up.

**What is not here.** No real video, link or creator is named in the skill, its fixtures or its cases. The own-video path is covered by cases only: it is grounded by a run again once the maintainer has published about 5 videos. Lab evidence and the batched full test wait for the maintainer's machine; the scratch trial writes no evidence.
