## 2026-12-27: the brand flow asks for the brand's own texts, and goes on without them (runtime-1453; #1453)

**Decision.** A voice run that wrote no `voice.md` opens one card on the voice step itself, which asks for texts the brand wrote. It takes an answer, and its release button means "go on without them". No new kind of step, no change in the store, no skill changed, no file added to the project. The answers stay in the store; the next run reads them from a file of its copy only. A text in an answer counts as the brand's unless any answer denies or doubts it, and the model reads that, not code. The skill's reply is hidden only for the plain stop, read from names and a question mark, never from sentences.

**Why.** The plan card sent the person to a skill that cannot run here, the step ended `blocked` with no card or with a card by the language of the reply, and nothing asked for the texts.

**Rejected.** A texts file in the project (a public file, a lock, a crash case); picking files by the time or the name they were sent with; a step that asks before the voice (asks also when the texts exist); a `question` card (no button for "there are none"); always showing the reply; a `voice.md` "not defined" written in the project (another skill would take it for a real voice); changing the skills (needs lab tests, and the flow does not need it).

**What it gives up.** The person cannot correct the texts by hand, a later request asks again, and the texts must be pasted in the reply.

**Not proven.** The last real run did not pass the line set before it: of 30 doubt cases on Haiku 5.5, 23 were clean, 6 quoted the excluded text as what does not fit, and 1 took it as the brand's own. The maintainer saw these numbers and decided on 2026-12-27 to build it, with the improvement of the skill in its own issue.
