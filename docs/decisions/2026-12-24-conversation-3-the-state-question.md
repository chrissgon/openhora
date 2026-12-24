## 2026-12-24: A question about the state, and a private line while the planning agent's question is open, are read by the conversation's model (conversation-3; issues #1071 and #1379)

**The decision** (the maintainer's rule of 2026-10-30, "no lists, only buttons and commands" for a messaging app): no list of words reads a plain line of a messaging app as a question about the project's state, and none says that a reminder or a write in words is not the answer to the planning agent's open question. The interpreter reads both.

**What changes for the person.** On a messaging app "how are we doing?" or "status" in words is read by the model, which names `status`; the person gets the same "Shall I go ahead?" and, after the yes, the same answer. "How are we doing with the new customers" is no longer answered with the project's state. With the planning agent's question open, a reminder or a write in words reaches the model with the question in view; an `answer` the model gives for a private line is stopped by code ("say it another way", the question stays open), so a private line never reaches the planning agent. No new sentence.

**What stays.** The page, the terminal, the MCP mode and the conversation's own shell keep both lists. `/status` and `/progress` typed work in every state. A decision said in words ("approve 12") with a question open is taken by code, with no model call.

**What is accepted.**

- With no key, the model down, or a sender's or day's limit reached, a state line gets the sentence of that state, as any line does. `/status` works.
- In a project that is not readable on this machine, a state line goes to the planning agent and may wait behind a run.
- A sender not told yet gets the notice first.
- An answer that holds a time ("the launch on friday at 3pm") gets "say it another way". It did not arrive before either; a reply to the question's own message and `/answer` are unchanged.
- A state line sent while the card of an event waits now reaches the model that sees the card.

**Alternatives rejected.** Keeping the list for the card of an event only: the measurement holds six such lines in each set, so it decides.

**Measurement.** The entry replay and the recorded answers do not prove the reading: no recording of the daily route has today's prompt hash and a state line. The development sets `evals/interpreter/state-question-dev-v1.jsonl` (48 lines) and `state-question-card-dev-v1.jsonl` (6 lines), and blind sets of the same size held outside the repository, are measured on the daily route, 2 runs, the worse one counted, each set alone. The bar: no effect without a yes, no card of an event changed by a state line, no wrong card or reminder; at least 11 of the 12 state questions read right and none in pt-BR or en sent to the planning agent; at most 1 answer-time request taken as the answer; at most 1 wrong read; at least 85% right at the first answer in pt-BR and in en, and at least 8 of the 10 lines of es, fr, de and it; at most 15% "say it another way", the private answers apart. The sets are too small for the 2% statistical limit of `evals/interpreter/thresholds.json`, so no band moves.

**The package is not merged before the paid run passes. It was not run yet.**
