## 2026-12-29: the card of a size the person chose still says that security was read (leftovers-3; issue #1604)

A change in which security was read is planned with every step and a review, and the card says why. When the person then chooses `standard`, the plan has no review step, and the card said only "You chose this size.": the one fact that makes the choice matter was gone from the card they approve.

**Decision.** The reason of such a size is `LEVEL_YOURS_SECURITY`: that the change touches security, then that the person chose the size. The line already says "with no separate review". No plan, no hash and no choice changes.

**Rejected.** A review step the plan adds by itself at `standard`: the plan with every step has it and is what the person gets when they choose nothing. A large change in one go keeps its review by a rule of its own, because there one job replaces every step. Refusing `standard` there: more than #1604 decided; only `small` is refused.

**Left as it is.** A size chosen where security was not read at all says only that the person chose it.
