# Prompting AI design tools

Lessons from real runs (a prompt-to-prototype tool, a generative design tool with a design-system project, design-tool integrations), written as rules. None of them is a rule of style: the prompt asks for the style the brief gives, and failure is what breaks that style.

## What makes a tool produce something worth keeping

- Say it is an exploration and describe the failure case in one sentence.

## What makes a tool copy or drift

- An attached design of the same artifact: the tool switches to design-to-code and reproduces it. Attach the brief and reference images instead; attach the old design only in round 2, as structure.
- Several directions in one run: the tool blends them. One run, one project or one file per direction.
- Token names without values: the tool falls back to its own palette. Write the values, or confirm the tool loaded the design system and still restate the brand colour and display size.
- A library the tool cannot load: the tool imitates the components with its own CSS. Make linking the real stylesheet (CDN URL pinned to a version) non-negotiable, and give real markup.
- Tool-side skills and kits are often invoked explicitly (a slash command); an uploaded skill that is never invoked does nothing.

## Shape of the prompt

1. One line: what to design, for whom, and that it is an exploration.
2. The failure case and what the references give.
3. `Direction:` slot, filled per run with one direction from the brief.
4. Non-negotiables: real assets or stylesheet, fonts, colours only from the brief, what never to add.
5. The scale and motion the direction needs.
6. Deliverables for this round (sizes, modes, states).

Keep the prompt short when the brief is attached (the prompt points at it); make it self-contained, with the copy and the structure inside, when the tool will not receive the brief as a file.
