## 2026-12-28: A narrow page is pictured at its width; blocks first was tried and dropped (issue #982; design-execute 2.5.0)

**What stays.** A headless window has a floor of about 500 px, so through the command line a narrow page was laid out wide and cropped, and `screenshot.mjs` said `ok`: no model can see a fault of the narrow layout in such a picture. Under 500 px the script now drives the system browser through `--remote-debugging-pipe` and sets the layout width. The browser part it needs is `scripts/browser.mjs`. From 500 px up nothing changes. No package.

**What was tried and dropped.** A block step in round 2 of a screen: each region of the brief built alone and checked by a new script (`check_page.mjs`: sideways, outside, cut, colour, contrast, changed), the screen then put together from the same pieces, a table `Blocks` in the results, and a new eval case. The bars were fixed before the trial: the new text had to win at least 7 of 8 blind pairs against the text of `main`, have at most half the problems, lose nothing and cost at most 2.5 times more.

**What the trial said** (8 runs of each text, on the cheaper lab model of the Claude account): the block step won 1 of 8 pairs. No state or text was lost and the price was 2.0 times. The check found 0 problems in both arms, so it showed no gain. By the rule fixed beforehand, a result of 4 or less drops the step, with no repair of the text. What decided the look (columns that start on one line, a short text that does not wrap, one margin on the phone) is nothing the script measured.

**Limit of what this says.** One judge and one brief, a very precise one: blocks first did not help there. It says nothing about a vague brief.
