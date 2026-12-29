## 2026-12-29: every refusal of a step says what to do (S3)

**Decision.** A failure of a step with an empty `next` gets one fixed sentence, "Start this step again. If it stops in the same place, cancel this request.", with its phrase key (`STEP_START_AGAIN`), in the engine (`runtime/steps.py`), for a task that fails at its start and for an error nobody expected (`runtime/ops_steps.py`). Not for a stopped or a cancelled task. A failure with a `next` of its own keeps it.

**Why.** Found in a real run of the weekly flow: most refusals of a step named nothing to do. It is true for every step, since no step has an effect outside before its approval, so to start it again is safe.

**What a person reads.** The step and the code, which are the reason, and then the sentence in their language: without the reason a person could cancel paid work that one repair would save. A phone gets the sentence alone. A note of an error nobody expected no longer asks to tell the maintainer.

**Not for an account write** (`runtime/account_start.py`): its request is dropped when the preparation fails, so there is no step to start again and no request to cancel. It says what it said before.

**Rejected.** A test that asks every refusal for a sentence of its own: more than 100 sentences, most for faults a person cannot repair, and nothing for an exception.
