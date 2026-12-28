## 2026-12-28: the documentation follows every change found (skills-1133; #1133)

**Decision, proposed: it waits for the maintainer and for the recorded tests.** `eng-docs` 3.0.0, class X. When the request names no plan, task, base commit or diff, stop rule 2 finds the change (the uncommitted changes of the code and the commits made after the documents last changed), documents every one the documents do not describe yet, asks nothing and says where each was found. It asks when there is none, or no git history to compare. A question about whether the documents still hold is answered and nothing is written. A secret in a change is never copied. The finished reply starts with the changes documented. A new case holds two changes that no document describes.

**Why.** The project and its git history hold the answer, so asking which change to document only delays the work.

**Rejected.** Asking with one change recommended (today's rule): in the stored runs of the first version of the case, the smaller model did the useful thing in 4 of 4.

**What the tests showed.** The lab evidence of the Claude models is committed (events 20261228T074559Z-04c61e34 and 20261228T074910Z-21d59064). The models run through OpenRouter are not measured yet for this text.
