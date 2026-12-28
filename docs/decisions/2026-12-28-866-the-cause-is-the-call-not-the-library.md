## 2026-12-28: eng-root-cause, the cause is the project's call, not the library (866; part of issue #866)

Stop rule 3 said that the line that produces the first wrong value is the cause. In case 7 that line is inside a vendored library that does what the documentation of its installed version says, and the mistake is in the project, which passes it a value it reads differently. Before this change Haiku failed guard 7.4 in 3 of 3 runs and Sonnet in 1 of 3. One sentence is added at the end of the rule: in that case the library's line is right, and the cause is the project's line that calls it, or the value it passes.

A second change, to Stop rule 1, after the recorded run on head 3018530c: guard 3.1 (the vague report gets the question before any cause) failed in 1 of 3 runs on Sonnet. The reply said what was missing, then named "one unconfirmed candidate", then asked. The rule contradicted itself: "your whole reply is the question" and "at most mention a suspicious line as an unconfirmed candidate". The permission is removed: no cause is named, not even as a guess or a candidate. Case 3 stays as it is. All cases run again on the new text.

Class X, because it changes `## Stop rules`: version 2.0.0, and it asks for a full test.

Rejected:

- The same sentence in step 5 (class Y, a cheaper test): the stop rules override the procedure, so Stop rule 3 would still say the opposite and win.
- Changing case 7, or removing the `guard` tag of 7.4: it would clear the failures with no repair. The tag is decided after the repaired skill has run.
