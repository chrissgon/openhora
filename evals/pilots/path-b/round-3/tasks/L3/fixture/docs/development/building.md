# How the application is built

About fifteen small modules, one file of state, one file of numbers, a folder of templates.

    cli, api                      the two doors: the desk and the platform
      |
    loans, bench, reservations    what happens
      |
    members, tools, charges, late what is true
      |
    settings, store, dates, errors

    render, notices, reports      what people read

## Habits

- **The numbers of the rules come from `config/library.json`** (decision 0020), through `settings`. A number that no longer has a rule leaves the file. `settings` stops at once when somebody asks for a name that is not there, and that is how you find the places you have forgotten.
- **One rule, the one of today.** We do not build "until March this, from March that" into the program. A new version goes on the computer of the desk on the evening before a rule becomes valid. A program with a date switch has two rules forever, and nobody dares to remove the old one.
- **The state survives.** The file of the desk was begun in 2020. A new version must read it as it is. A field that is missing gets the meaning it had before the field existed. Lines about charges and payments are never removed or changed, and their kinds stay readable: last year's fees are still on last year's report.
- **Both doors do the same.** The desk and the platform call the same functions. A rule that stands in `cli.py` or `api.py` is in the wrong place.
- **A refusal has a code.** The codes are in `docs/api/errors.md`, and they are a promise.
- **A template gets names, not sentences.** The words are in `templates/`, the numbers from `render.common`. If a name is no longer used by any template, it leaves `render.common` too.
- **Days are days.** No hours, no time zones, only in the workshop.

## The command line

`python3 -m toollib --help` lists the commands. Each prints one JSON object. Exit code 0: done. 2: a rule refused it. A command that is refused does not write the file.

## A new version

1. The rule is decided and stands in `docs/policy/`.
2. Numbers, code, templates, tests.
3. The reference of the interface with its list of changes.
4. The number of the version (`docs/releases/README.md`) and the note.
5. A copy of the real file on another computer, and one Saturday played through with it.
6. On the evening before: copy the state, put the new version in its place, `overdue`, `notices`, print the signs again.
