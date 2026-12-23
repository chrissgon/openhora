# For the people who build the screens

The screens for the telephone are in another repository. They call the commands of `docs/development/commands.md` and show what comes back. This page collects what they rely on.

- **Every answer is one JSON object**, also a refusal. The exit code says which it is.
- **They show `honey_from` as it is**, with the sentence "Honey again from ...". They do not calculate with it.
- **The advice has three words**, `none`, `watch`, `treat`, with the colours grey, yellow, red.
- **The colour of a queen** is a word: `white`, `yellow`, `red`, `green`, `blue`. The screen draws a dot. If it is null, it draws nothing.
- **Reminders** come in the order of the answer. The screen makes one line of each. It does not know a kind that is not in `docs/product/reminders.md`.
- **Numbers** have at most one decimal. The screen shows a point or a comma, as the telephone is set. When somebody types, the screen sends a point.
- **A refusal** is shown with the sentence for its code in `config/sentences.json`. `message` is only for us.
- The register is a file. The screen offers to send it and does not open it.

If one of these has to change, talk to Tobiah first. The screens are updated by the shops of the telephones, and that takes up to two weeks. For so long an old screen talks to a new program.
