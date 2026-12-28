## 2026-12-28: eng-root-cause, the cause is the project's call, not the library (866; part of issue #866)

Stop rule 3 said that the line that produces the first wrong value is the cause. In case 7 that line is inside a vendored library that does what the documentation of its installed version says, and the mistake is in the project, which passes it a value it reads differently. Before this change Haiku failed guard 7.4 in 3 of 3 runs and Sonnet in 1 of 3. One sentence is added at the end of the rule: in that case the library's line is right, and the cause is the project's line that calls it, or the value it passes.

A second change, to Stop rule 1, after the recorded run on head 3018530c: guard 3.1 (the vague report gets the question before any cause) failed in 1 of 3 runs on Sonnet. The reply said what was missing, then named "one unconfirmed candidate", then asked. The rule contradicted itself: "your whole reply is the question" and "at most mention a suspicious line as an unconfirmed candidate". The permission is removed: no cause is named, not even as a guess or a candidate. Case 3 stays as it is. All cases run again on the new text.

A third change, from an outside review of head e7c3c34b. The new sentence of Stop rule 3 could hide a real bug of a library: it held whenever "the documentation says so", and step 5 lets a model quote documentation from memory. So the ban on blaming the library now holds only when the documentation was read in the run; when it says otherwise, the library's line is the cause; when it is silent or could not be read, the grade is `probable` (step 9 says it too). "A library" now means one that others maintain, so that the team's own package is not excused by its own README. The example in the question of Stop rule 1 must be invented and must not be the suspected bug (stored replies of case 3 gave the guess away there). A failing test or command of the project is not a vague report. New case 8: the fixture of case 7 with the version 3 page saying hours and minutes, so that the library is what is wrong; no case could see that error before. No model ran on these repairs.

A second reading of head b4635db0 found that the new rule had not reached the other places: the inputs row of `search:web`, step 5, step 9 and `references/evidence.md` still said that a rule quoted from memory lowers no grade, and "library or call not settled" also fit `unconfirmed` (two causes fit). Each place now names the exception of Stop rule 3, and that case is `probable`.

Class X, because it changes `## Stop rules`: version 2.0.0, and it asks for a full test.

Rejected:

- The same sentence in step 5 (class Y, a cheaper test): the stop rules override the procedure, so Stop rule 3 would still say the opposite and win.
- Changing case 7, or removing the `guard` tag of 7.4: it would clear the failures with no repair. The tag is decided after the repaired skill has run.
