## 2026-12-23: a step the platform starts leaves no words of the content in its output file (STEP-OUT, #1408)

**The decision.** What `run-step` prints when the dispatcher starts it is kept in `<data_dir>/task-runs/children/` for 14 days. With `--unattended`, `run_step` (`runtime/ops_steps.py`) now leaves `next` and `detail` out of its answer. `next` can hold up to 30 characters of a post; the person still reads it in the task's note and state. `detail` is the exact sentence of a service, which the engine promises never to store: any unattended kind that gave one would store it there. None does today (only `send-email` gives one, and a person starts it), so this part is a guard.

**An error nobody expected.** Python prints the message of an exception on the last line, and a message can quote content. With `--unattended` such an error is raised again as an `OpsError` that holds its type (with the system's closed word, such as `ENOSPC`) and the file and line of each call, and no message. The exit code stays 1, so the dispatcher records a crash as before.

**A refusal of the configuration.** When the configuration changes between the dispatcher's check and the start of the step, the refusal quotes what changed, an account's address among it. With `--unattended` it is one fixed sentence; the person reads the whole refusal at their next command.

**The person's own start is unchanged.** `run-step` and `run-next` typed by a person, and the starts made from an account's request (`runtime/account_start.py`), return the whole answer. `run-task` on a step task takes the dispatcher's path, as it already did for the brake, so its answer has no `next` either.

**Who read it.** Nothing in the runtime reads the file: the dispatcher reads the exit code (`ops_runs.reap`). Two tests read `next` in the answer and now read the task's record.

**Rejected.** Deleting the files sooner: they would still hold the words. A hook on the interpreter (`sys.excepthook`): it changes the whole process, and `run_step` is also called inside other processes.

**What stays.** Files written before this change are deleted as today: at the first start of a child after 14 days. Any other refusal the platform words itself (an `OpsError`) is printed as it is: it can name a path or a request number. The output of a skill's run (`run-task`) goes to the same folder and is not changed here: it has its own answer, and `runtime/ops_task_run.py` prints a whole traceback.
