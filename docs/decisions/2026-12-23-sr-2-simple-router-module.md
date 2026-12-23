## 2026-12-23: The simple router as one pure module (SR-2; nothing calls it yet)

**Decision.** `runtime/simple_router.py` holds the list, the prompt, the check of the answer, the route lines and the rule that says when it may be used. The tested pilot's code moves into it with the changes the maintainer's preparation asks: the project's packs for the list, the answers and the standing instructions in the prompt, the keys `rest` and `language`, and a refusal of a question already answered. Today's router stays in use: nothing calls the module, and `runtime/simple_router.json` ships with no test on record.

**The hash is over the whole file** (with the prompts of one fixed example, the model and the adapter). A changed comment turns the simple router off until a new test: a loss accepted so that no changed line of the parser, the limits or the lines runs untested. The project's list is not covered, because it changes with the skills; a wrong route is a plan card the person refuses.

**The model and the adapter stand in a data file**, `runtime/simple_router_pair.json`: no module of `runtime/` names a model id or an AI tool (R19), as the interpreter keeps its model ids in `interpreter_routes.json`. A file that cannot be read or has another key turns the simple router off; the hash covers both values. Rejected: an exemption in the test of that rule.

**Choices where the task left room.**
- The reason of a wrong key set now says "exactly the keys of the form above": the pilot's sentence named five keys, and the retry sends it to the model.
- `rest` is emptied for `direct`, `ask` and `none` before its length is checked, as the pilot does with `text`, so a long `rest` that is never used costs no retry.
- An earlier reply with several `Q<n>:` lines gives one earlier question for each; a text with no such line is compared whole.
- The 16,000 characters are those of the list's lines as the prompt writes them, line ends included.

**Rejected.** A list cut to fit the limits (the model could not know what is missing); the imported skills and the project's own flows in the list (today's router cannot choose them either).
