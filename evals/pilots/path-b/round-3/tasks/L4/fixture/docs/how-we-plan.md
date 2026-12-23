# How we plan

*Paavo Rintala and Fenna Osterley, October 2025. Written after the summer in which three people built the same thing.*

All of us do this beside something else. Whoever opens a plan has an evening and wants to know: what is the next thing, and when is it done? So a plan is a list, and not a drawing.

## The five papers

For everything that takes longer than a week, there are five papers. Each one decides something for the next.

1. **What it does** (`docs/product/`): the rules, with their numbers, and the numbers of the requirements beside them. Whatever is not to be done stands there as well, with the reason.
2. **How one goes through it** (`docs/design/`, "flows"): step by step, for each person who uses it. Including the ways that go wrong.
3. **What one sees** (`docs/design/`, "screens"): each screen with its words, with what stands there if there is nothing, and what stands there if something goes wrong.
4. **How it is built** (`docs/architecture/`): what is stored, which states there are, which modules, what happens with old data.
5. **In which order** (`docs/plan/`): the tasks.

## A task

Each task is a section of its own, in exactly this form. A small program of Paavo's reads it.

    ### T1: A short title

    - Covers: R-12
    - Needs: nothing
    - Slice: 1
    - Days: 1
    - Done when: one sentence that somebody else can check

- **T and a number,** from T1 on without a gap, in the order in which they are done.
- **Covers:** the requirements, with commas. Each requirement that is to be built stands in at least one task. A requirement that has fallen away stands in none.
- **Needs:** the tasks that have to be finished before, with commas, or `nothing`. Only tasks that stand above it. A task that needs something from below stands in the wrong place.
- **Slice:** which part it belongs to. The first slice comes first, then the second.
- **Days:** whole or half days of work. **Never more than 3.** Whatever is larger is two tasks. Nobody has more than three evenings before something else comes up.
- **Done when:** something that can be seen from outside. "The code is written" is not it.

A task may cover several requirements if one cannot build them separately. It may also cover none (`Covers: none`) if it is only preparation. Then the sentence behind "Done when" has to say what for.

## What we do not do

- Dates beside tasks. The list says the order. Fenna says the day.
- Names beside tasks. Whoever has time takes the next one.
- A task "tests" at the end. The tests of a task belong to the task.
- A task "documents" at the end. If a command is new, it stands in `docs/architecture/commands.md` in the same evening. The test looks.

## When something changes

Whoever changes a rule changes the first paper, and then looks at what follows from it in the four others. It takes ten minutes. If we do not do it, it takes a summer.
