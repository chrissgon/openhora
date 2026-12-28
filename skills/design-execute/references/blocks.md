# Blocks first, then the screen

Read this at round 2 of a screen built as a code prototype, and only then. A block is one region of the brief (Content, Regions). Each is built alone with its states and checked by a script; the screens are then put together from those same pieces.

`<round>` below is `docs/design/results/<artifact>/round-2/<direction>/`. The scripts are in the skill's `scripts/` folder; run each from the project root, as SKILL.md says. The results document's Tool line reads `code prototype`.

## The six steps

1. **List the blocks.** One row per region of the brief in the results document's table `Blocks`: name, the states that change it, the width it has on the screen, file (`<round>blocks/<name>.html`), check. If another results folder of the project already has a checked block of that name in the same direction, copy its file (it is checked again in step 4).
2. **One stylesheet.** Write `<round>blocks/blocks.css`: start with `*, *::before, *::after { box-sizing: border-box; }`, then the brief's values as custom properties, light and dark (`prefers-color-scheme`), then the classes of the blocks. Every page links this one file, after the product's real stylesheet when the brief names one; `blocks.css` then holds only what that stylesheet lacks.
3. **One file for each block, one at a time:** `<round>blocks/<name>.html`. Each state is an element with `data-block="<name>"` and `data-state="<state>"`, with `width: 100%; max-width: <its width on the wide screen>` so that it also fits the narrow width (below the brief's breakpoint, remove the max-width when the block fills the column), and with the longest real text of the brief included. A block that no state changes has one element, `data-state="default"`.
4. **Check all the blocks,** with the widths and modes of the brief's round-2 deliverables:
   `node <this skill's folder>/scripts/check_page.mjs --html <round>blocks/*.html --widths <w,w> --modes <light,dark> --colours docs/design/briefs/<artifact>.md --blocks <round>blocks --report <round>blocks/check.json`
   Repair and run again, at most 3 times. What is left becomes a finding.
5. **Look.** Render each block once with `screenshot.mjs`, look at it with the ten rules below, and repair. After a repair, run step 4 again.
6. **Make each screen** in `<round>`: copy the block elements unchanged (no class, attribute or text added or removed; a relative `src` or `href` is rewritten to point to the same file), link `blocks/blocks.css`, and use `screen.css` only to place them; a wrapper around a block may carry what places it. Then check and render:
   `node <this skill's folder>/scripts/check_page.mjs --html <the screen pages> --widths <w,w> --modes <light,dark> --colours docs/design/briefs/<artifact>.md --blocks <round>blocks --report <round>check.json`
   then render the screens with `screenshot.mjs` as [code-prototype.md](code-prototype.md) says.

## What the table says

`Check` is `ok` when neither report names that block in `failed_blocks`. Otherwise it is `finding F-<n>`, and the Critique section's findings list has the line `- F-<n>: <what is left, and at which width and mode>`. A problem of a screen that belongs to no block is a finding too. A report is `ok` or each of its problems is in a finding; never write `ok` for a check that did not run. When `check_page.mjs` exits 2, read the message, correct the command and run again. When the browser cannot start, leave the run `planned` and tell the user what the script printed. Only when it says there is no engine (the report it wrote has `"engine": null`), every Check is a finding that says `not checked` and why.

## The ten rules for the eye

| # | Rule |
|---|---|
| 1 | Draw only the states the brief lists. A missing text or state is one question at the end, never invented |
| 2 | A screen has its real height. A long panel scrolls inside; never draw a scroll bar by hand |
| 3 | One kind of container has one form everywhere: same corners, head and spacing |
| 4 | A control has the same height alone and inside a bar. On a phone the touch area grows, not the button |
| 5 | On a phone the most used controls are at the right, in the order of the markup |
| 6 | A new mode goes into a panel the page already has before a new panel is made |
| 7 | A menu floats over the page and never pushes it down |
| 8 | A selected row, a hover and a panel must differ in light and in dark |
| 9 | One mark for each meaning: a word with its badge needs no coloured border too |
| 10 | A count stands beside the title it counts; a control that sums up a list agrees with the list |
