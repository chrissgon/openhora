## 2026-12-28: the record of the check of an imported skill goes beside it (#911; package 911)

`core-security-audit` wrote every vetting record under `docs/security/` of the folder it ran in. For an imported skill that folder is the checkout of the public repository, and `skill_import.py audit` copied the record into the import and asked the person to delete the first one by hand.

**Decision.** This builds what was decided on 2026-10-17. When the folder the skill is asked to check has the plain file `evals/import/record.json`, the record is written as `evals/import/vetting-<date>.md` of that folder, never over an existing one. With a link in the skill, it stays under `docs/security/`. `skill_import.py audit` uses in place a record that already is a file of that `evals/import/`. `outputs` does not change: it lists files of a project.

**Rejected.** Only the tool changes and moves the file at the end (until then the record sits in the public checkout, and a script deletes a person's file). Always beside the checked skill (a skill received in a project is not an import, and its record belongs to the project). The path given in the request (it breaks the skill's rule that nothing outside `docs/security/` is created).
