## 2026-12-26: Nothing enters the project when a run's changes cannot be read (#1454)

**What was wrong.** When the difference of a code run could not be taken, the return no longer knew which files travel in the change set, so it wrote the tracked documents under `docs/` into the project before the person's yes. The review could also be released, by the person or by a mode, and the work was lost.

**Decided.**

- With no change set, no file of the run enters the project: documents, machine files and the state file too. Each is listed in `kept`, and stays in the run folder.
- A container error and a failed store are treated as a failed difference, and no half-written change set stays.
- Such a review is released by nobody. The person is refused with the sentence a blocked change set already gets, and every mode holds it.
- The card says it in the person's language (`RUN_WORK_NOT_READ`) and asks for an answer, which runs the work again.

**Rejected.** Handing the return the tracked paths of the copy and keeping only new files outside the state file: it still writes part of a run that nobody could read.

**Cost.** Documents of such a run, which were good, come back only after it is run again.
