## 2026-12-26: #1450 A2, the level of a change is read from the request, off by default

**Decision.** When both answers of the router name one flow with a choice of level, two more calls with no tools read `level`, `security` and `why` from the request. Only two readable answers lower the level, the higher one wins, and `security` of either keeps every step. The switch is the file `runtime/change_level.json`, which the repository does not hold, so nothing reads anything until the maintainer says to.

**Why.** A small change planned with every step costs many runs (issue #1450). A separate call, because the router's prompt and the record of its test must not change by one byte.

**Loss accepted.** A level read too small leaves out tests and review; both approvals remain, and the person sees the level and `why` on the card.

**Choices made while building.** The switch is a file of the runtime and not a project setting, since the question it waits on is the maintainer's. The answered questions of the request go to the two calls with it, since an answer can be what makes a change touch security. `security` true in one answer beside an unreadable one gives `LEVEL_SECURITY`, the sentence that says more. A run in which the router asked once more reads nothing. The prompt gives the rows of `levels.md` that a reader can judge from the request: the three sizes, security, a changed public interface or format (at least `standard`) and a migration or new major version (`large`); the person's "quick" or "small" never go below them. An answer with more than 20 words in `why` is read and cut; the card shows it between quotation marks. Each of the two calls has 120 seconds, no retry and no wait on a paused account, because the route lock is held. No time of a router call is on record (its test keeps token counts only, up to about 3,000 tokens of output on average for one model), so 120 seconds is a judgement and not a measure.

**Open.** The maintainer's answer on turning it on before its paid test; no model was called.
