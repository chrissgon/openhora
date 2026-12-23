## 2026-12-23: a resume behind the extra CA of an event that ran without it is refused (CLOSE-CA; infrastructure of the runner)

While the gate file does not say `"extra_ca_evidence": true`, `--resume` with `WB_EVAL_EXTRA_CA` set of an open event that may still write evidence, and whose passes ran without the CA, is refused before any run. Before, the resume made the event a trial for good: it wrote no evidence and no longer blocked a new event, so a test that went badly could be dropped with no trace. This corrects the rule that the first pass behind the CA makes the event a trial, "a resumed one too".

- An event that ran behind the CA, or is a trial for another reason, resumes as before. With the key on, nothing changes.
- The way on is to resume without the variable where the event began, or to close it.
- Rejected: keeping the resume and writing a record of the dropped test. It adds a second record path for a case a refusal prevents.

No file of the measurement fingerprint and no gate file changes.
