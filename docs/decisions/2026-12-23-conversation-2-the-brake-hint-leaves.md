## 2026-12-23: No list of words reads a brake when no model can read (conversation-2; issue #1071, named in #1380)

**The decision** (the maintainer): words are read by the model; code reads only buttons and typed commands. So the closed list that read a brake said in words ("stop task 3") when no model could read, to show the command to type, is deleted with its two sentences (`IX_OUTAGE_BRAKE`, `IX_TYPE_BRAKE`).

**What a person gets now.**

- With no key, the service down or a spent limit, a brake in words gets the sentence of the state, the same as every other line. That sentence says that buttons and commands work and names `/help`.
- In a project that is not readable (no entry in force for its language, or no time zone), a brake in words goes to the planning agent like any other line. It may wait behind the current run. With a question of the planning agent open, it is taken as its answer.
- With conversation open nothing changes: the model reads the brake and asks before it acts, at once, while the planning agent works too.
- `/cancel`, `/stop-task`, `/retry` and the buttons work in every state of the conversation; while the planning agent is answering, a typed command is refused and must be sent again.

**What stays in code.** A private line (a reminder, a write) in a project that is not readable gets the typed command and goes to no model and no planning agent.

**Alternatives rejected.** Keeping the list for the outage only: it is a list of words that picks an operation, which the rule forbids, and it answered only the closed forms it knew.
