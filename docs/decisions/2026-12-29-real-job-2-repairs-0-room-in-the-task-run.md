## 2026-12-29: what a card says of the files left out moves to `refusal_note.py` (REAL-JOB-2-REPAIRS-0)

`runtime/ops_task_run.py` stood at 1,190 of the 1,200 lines a file of the operations layer may have, with several changes of it on their way.

**Decision.** The functions that word the files a run did not get, or that did not come back, move to `runtime/refusal_note.py`, which words the other reasons of a card: `lost`, `withheld_lines`, `cut_list`, `WITHHELD_LINE` and `LISTED_MAX`. No behaviour changes. The names lose their first underscore, since another module reads them now.

**Rejected.** A new module: these forty-five lines belong with the notes. The change-set functions: they are many, tests and other changes hold them by name, and they are read together with the run.
