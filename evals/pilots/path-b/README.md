# Path B pilot

## Purpose

- The pilot answers one question (`PILOT-SPEC` section 1): does a process compiled by code help Haiku 5.5 finish complex work that spans several areas, compared with the same skills organised by the model itself?
- It writes no lab evidence and moves no band; it sits outside the measurement fingerprint, and its provenance cannot be checked.
- Its tests live in `evals/tests/test_pilot_b_*.py`, where CI collects them.

## Layout

```
evals/pilots/path-b/
  README.md               purpose, layout, the compile's command; GB3 adds "Running the pilot"
  compile.py              the frozen compile: targets, pick prompt and parser, closure, flow file
  preset_fixes.json       the corrected order and texts of build-feature
  RULE.md                 the committed decision rule (GB1)
  tasks/T1 ... T5/        task.json, key.json, assertions.json, expected.json, fixture/, hidden/ (GB1)
  drive.py arms.py decide.py report.py   the driver, the arms' calls, the rule, the report (GB3)
  results/ report.md      the real run (GB4)
```

## The compile

```
python3 evals/pilots/path-b/compile.py --project <dir> [--pick <id>]... [--accept <skill>]... [--name <flow>] [--targets] [--prompt --request <text>]
```

- `--targets` prints the closed list; `--prompt --request` prints the pick prompt; otherwise the picks are compiled and the flow file and its report are printed. A refusal prints `Error: <code>: <message>` and exits 3; a usage error exits 2.
- Target kinds, in this order: `preset:<flow>` (a whole flow), `doc:<path>` (a document), `doc:<path>#<heading>` (one section), `new:<template>=<slug>` (a new document).
- **Frozen once merged.** After the merge of GB2, no commit changes `compile.py` or `preset_fixes.json`; the merge commit is the freeze commit that `RULE.md` names. A later bug is reported, never fixed in place.
- Departures from the task doc, ruled by the supervisor:
  - `view_of` returns a fourth key, `flows`: the parsed project flow files, which `targets` needs because `view["files"]` holds only hashes.
  - A `new:` pick that binds into a preset node also binds its own placeholder to its slug in that node.
  - A pulled node binds `<feature>`, `<task>` and `<change>` to the process slug.
  - The picks are put in the order of the target list, and the tasks are ordered by what each needs (ties: list order); `order-conflict` is only a true cycle; `unmet-row` is raised when nothing provides a required group.
  - `AGENTS.md` and other paths outside `docs/` are not targets (`unknown-target`); `preset:design` is excluded; a dependent that would be refused when accepted is not offered (`report.dependents_refused`); a heading with " — " round-trips through `parse_pick`.
  - A preset with a skill outside the default pack is dropped; a project flow with a workbench flow's name is shadowed and listed in `report.shadowed`; an invalid flow name raises `bad-slug`; `required_cells` is public.
  - A pulled node binds its placeholders to the path it was pulled for. Each offered dependent is test-compiled alone, so accepting several together can still be refused (for example over the limit of 12 tasks); the shapes' full offered sets are tested.
  - `document-before-code-writes-tracked` means a non-code node that writes a tracked path and is not a transitive dependant of every code node; the compile adds no edge.

## Running the pilot

Written by GB3.
