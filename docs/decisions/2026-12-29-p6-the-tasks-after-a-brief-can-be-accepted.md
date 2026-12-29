## 2026-12-29: The tasks that follow a brief can be accepted (P6)

A delivery routed again after its brief to one skill gave a task with an empty text, as a first plan of one skill does, and the
yes to its card was refused with "text is empty": the store allowed an empty text for a plan and not for an accepted card.

- **Decision:** the task keeps its empty text and the store accepts it for this card alone, the one with a `route` in its
  payload. The run gets the plain request, and the brief is in the project.
- **Rejected:** writing a text for the task. It changes what a model reads, with one delivery it says the request twice, and
  the cards already open would stay refused, since their tasks are stored.
- **Unchanged:** the public `tasks_add` and a backlog's sub-tasks still refuse an empty text.
