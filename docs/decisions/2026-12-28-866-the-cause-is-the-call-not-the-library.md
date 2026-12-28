## 2026-12-28: eng-root-cause, the cause is the project's call, not the library (866; part of issue #866)

Stop rule 3 said that the line that produces the first wrong value is the cause. In case 7 that line is inside a vendored library that does what the documentation of its installed version says, and the mistake is in the project, which passes it a value it reads differently. Before this change Haiku failed guard 7.4 in 3 of 3 runs and Sonnet in 1 of 3. One sentence is added at the end of the rule: in that case the library's line is right, and the cause is the project's line that calls it, or the value it passes.

Class X, because it changes `## Stop rules`: version 2.0.0, and it asks for a full test.

Rejected:

- The same sentence in step 5 (class Y, a cheaper test): the stop rules override the procedure, so Stop rule 3 would still say the opposite and win.
- Changing case 7, or removing the `guard` tag of 7.4: it would clear the failures with no repair. The tag is decided after the repaired skill has run.
