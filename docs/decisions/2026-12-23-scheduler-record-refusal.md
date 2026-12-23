## 2026-12-23: a job record the runner cannot use is refused like any other (SCHEDULER-RECORD-TRACEBACK, #1272)

**The decision.** A firing checks the shape of `job.json` before it reads anything in it, at both reads and on both scheduler providers: it is a file, it is valid JSON, it is an object that can be written back, its `kind` is absent or `recurring`, and its `status` is one the scheduler writes. A recurring job now reads its record again under `run.lock` too, as a one-shot job did. Whatever fails, or a kind that differs between the two reads, is a refusal: recorded, notified and unloaded, with nothing run. The checks are named one by one; no `except Exception` around the runner, which would also hide an error of the runner itself.

**Where the refusal is written.** In a new `job.json`, made only of what the runner knows without the record: the id from the unit's arguments (under the rule `schedule` uses), the label or unit name, `recurring` when either read says so, the status, a fixed reason and the time. `runs.jsonl` gets the firing too, also for a one-shot job, because the kind may be unknown. The unusable file is kept beside it as `job.unusable.json` (then `-2` to `-10`), by a rename: no link is followed and no earlier one is written over. Rejected: updating the unusable record in place, since text nobody approved would then be listed as the job's.

**What the notification says.** The job id of the unit and the fixed reason, never a value of the record. For the same reason the digest of the launch arguments is now compared before the check that names a file of the record.

**A recorded outcome stays.** When the second read is usable and its status is not `scheduled`, nothing runs and nothing is written, whatever the first read was.

**A missing record.** It is a refusal only for a job that was scheduled: its unit file is there, or an unusable record is already kept in the folder. Otherwise the firing stops with "no job with id", as before, and touches nothing: `schedule` fills a new folder before it writes the record, and a refusal at that moment would undo the job just approved. `schedule` archives a folder that keeps an unusable record instead of deleting it.

**Unchanged.** The approved digest and its check, the record a schedule writes, and a job scheduled earlier, which keeps its own runner copy and its stated behaviour until it is scheduled again.

**Known limits.** `list`, `schedule`, `cancel` and `resolve` still stop with a traceback on a record that is not JSON, until a firing has refused it. A key outside the digest that the runner never reads (`at_local`, `runner.copy`) is not checked. An edited `status` that is a known word is still taken as it reads. A `run.lock` that cannot be opened (a folder the runner may not write in) still ends the run in a traceback, with nothing run: that is the folder, not the record.
