## 2026-12-28: A screen is put together from blocks that a script checked (issue #982; design-execute 2.5.0)

**Decision.** In round 2 of a screen built as a code prototype, `design-execute` builds each region of the brief alone with its states, checks it with a script, puts the screen together from those same pieces and checks that they were not changed (`references/blocks.md`). The blocks are the regions of the brief: `lint_brief.py` already checks that list against the flows, so there is no second list to keep. The person is asked once, for the finished screens, as before. The class is Y.

**What a script does, and what stays for the eye.** `scripts/check_page.mjs` measures six things (sideways, outside, cut, colour, contrast, changed). Ten general rules stay for the model to look at. `lint_result.py` asks for the table `Blocks` when the brief is a screen, the tool is the code prototype and a run of round 2 is done.

**Phone images.** A headless window has a floor of about 500 px, so through the command line a narrow page was laid out wide and cropped, and the script said `ok`. Under 500 px `screenshot.mjs` now drives the system browser through `--remote-debugging-pipe` and sets the layout width. The browser part is `scripts/browser.mjs`, imported by both scripts. No package.

**Rejected.** A table of blocks in `design-system` (a second list of the same regions, which a model must keep equal to the first); a brief of type `blocks` (it changes `design-brief` too, for a list the brief already has); blocks in round 1 (three directions times all blocks, while round 1 chooses the look); the person approving each block (the goal is the opposite); a longer list of rules for the eye (most rules of one product belong to that product).

**Choices made while building.** A finding is named `F-<n>` in the Critique list, and a block's check is `ok` or `finding F-<n>`, so that the lint can tell that the finding exists. A page with no marked element, compared with `--blocks`, is a problem: else leaving the attributes out passes with nothing compared. An element wholly left of the page is a closed panel and is not reported.

**Not proven here.** That blocks first makes a better screen is what the trial and the lab test measure; no model was run to build this.
