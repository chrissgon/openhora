## 2026-12-14: brand-video-identity 0.2.0, what the first real run found unclear (VQ-P7a-3; issue #1063, revision 4)

The skill's first run on a real project met eight places where the procedure, the template or the check script left the model to guess. All eight are Y changes:

1. After a group of a split is chosen, `sources`, the lines `Own videos:` and `Reference videos:` and the counts of the state's Decisions line come from `files` of the group's aggregate, and the document names the token and the side in one line with no digit.
2. `group.videos` is the number of ids passed to `--only`, equal to `files.own + files.reference` of the group's aggregate.
3. The open questions come from the group's aggregate only: a token that split on every video and not on the group gets its group value and no question.
4. An answered question leaves the document: with none open, Open questions holds `none` and the readiness is `Ready: yes`.
5. The yes-or-no form is `<k> of <n>` with "of" in the language of the request (`1 de 4`, `1/4`, an optional trailing word); the check accepts it and prints the form.
6. The reason of an `unknown` or `open` line is written in words, and the check accepts on such a line only the figure `3` and the token's own `n`.
7. Step 8 writes the state file as `contracts/state.md` says: the header date, one row per output, the Decisions line with the group chosen, the open questions still open.
8. Colours and fonts of the brand file are one line each, citing `line <a>` or `lines <a> to <b>`; with more than one set, the base set is copied and the set left out is named under Assumptions.

A ninth change is a new eval case (8), the path no case ran: a split already answered in the request, with the figures of the group and of all the references told apart.

Left out, because each is not a Y change or not this skill's to fix:

- Stop rule 3's wording for "I have not posted yet" in another language: case 6 already covers it, and a change to `## Stop rules` is an X change.
- `../../shared/references/asking.md` not resolving from a bare copy of the skill: staging and the installers place `shared/references/` beside the skills folder, and twelve skills cite it the same way.
- A split the request already answers still writes a draft first (stop rule 4): fixing it edits `## Stop rules` (X); it waits for the next X change of the skill.

What the change does not verify: no lab test or quick trial was run; the supervisor runs the scratch trial.
