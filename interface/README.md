# The local interface

The folder `runtime/service.py` serves: the static files of the page a person uses to work with the task runtime on
their own machine. It holds no rule of the work. Which words a pending decision takes, what a state leads to and what a
hash must equal are decided by the operations layer (`runtime/ops.py`) and the store; the page shows what an operation
returned and sends what the person typed or clicked.

## What is here

The page is the redesigned interface: the 29 screens of `js/screens/` (SCREEN-1 to SCREEN-29 of the index board), built from the blocks of `js/blocks/`, wired to the service by the controllers of `js/app/`. The names SCREEN-n, UB-n, REQ-n and FLOW-n are the ids of the design boards, the specs and `docs/design/flows.md` of the maintainer's documents.

| Path | What |
|---|---|
| `index.html`, `favicon.svg` | The one page (its title is "openhora") and its icon, the simplified owl mark (the service also answers `/favicon.ico`, which browsers ask for by default, with the same file). No inline script, no inline style: every rule is in a stylesheet of `css/`, linked in the order of the table "Where a rule goes" below, and the one script is the module `js/app/main.js`. The body holds one element, `#app`, and a `<noscript>` line. The Perfect UI script is not loaded: no block needs it. |
| `js/app/main.js` | The shell. It applies the colour mode before the first draw, shows the entry gate (SCREEN-1) while the page holds no token, then opens the route the hash names: one persistent base screen at a time (the city, the building, its phone layout at 899 px or less, the audit screen), the overlay the route opens over it, and the parts with no route of their own (the bottom panel's feed, the settings popover, the tour, the pairing dialog). It draws the frame's chrome (the top bar, the left list, the follow bar, the agent rail, the toasts) from `models/chrome.js`, keeps the list's tab, search and filters, the request followed and the toasts closed in memory for the session, works out the state the service lets the base draw ("Errors and states" below), and closes one layer per press of Escape. A 401 takes the page back to the entry gate with the refusal sentence. Everything it takes of the browser comes through `createApp(env)`, so a test drives it with a fake window, document and client. |
| `js/app/routes.js` | The page's routes ("The routes" below): a pure parser and the builders of every hash the page links to. No document, no client, no storage. |
| `js/app/layers.js` | The layers of the page and the way out of each: the Escape order, the opener stack ("Back to <opener>") and the close-to-parent rule. Pure: it returns what one press does and the shell acts on it. |
| `js/app/prefs.js` | The five preferences of the settings popover (SCREEN-21): the colour mode, the bubbles, day and night, sound, and seasons and holidays, each in the tab's `sessionStorage` under its own key (`openhora.pref.mode`, `.bubbles`, `.daylight`, `.sound`, `.seasons`), defaults dark, important, automatic, off, on. A refused storage keeps them in memory for the page load. It also puts the colour mode on the root element (`data-pui-mode`). |
| `js/app/reads.js` | The read cache: for each read a mounted screen registered (`reads.use(key, api.<read>, ...args)`), the service's last answer and the error of the last read that failed, kept current by one coalesced reload at a time ("How the page stays current" below). It answers `can(project, op)` from the `permissions` of `GET /projects`. It names no read of its own but `projects` and every accepted project's `pending`, which the chrome needs. |
| `js/app/world.js` | The world behind the building (SCREEN-3's `buildingBackdrop` takes it): the Reception, the Archive, the control room, one room per area and the break room, each agent's figure with its state and its look (`agentLook`, from `js/office/look.js`), over the art the port holds (`js/office/art/decor/scenes.js`). Rooms the art lacks keep the caption "building art not exported yet". Pure. The stored layout and the clock (day and night, the seasons) are not read yet: the world is this default until the service has them. |
| `js/app/models/<area>.js` | Pure functions from the service's answers to each screen's `set()` model: `chrome`, `city`, `building`, `phone`, `inbox`, `card`, `drawer`, `places`, `board`, `longform`, `control`, `guide`, `team`, `feed`, `replay`, `detail`, `chain`, `day`, `audit`, `settings`, `tour`, `pair`. A part whose read the service lacks gets its block's "not available" or error state, with the sentence "This needs a newer openhora service.", never invented data. Tested under Node over the demo's fixtures. |
| `js/app/mount/index.js`, `js/app/mount/<area>.js` | The registry of the mounts and the mounts themselves. A mount is the one controller of a screen or a group of screens: it creates the screen, registers its reads, calls the screen's `set` with the model, and wires the screen's handlers to the client. `BASES` (city, building, phone, audit), `OVERLAYS` (inbox, drawer, card, places, board, longform, control, guide, team, replay, detail, chain, day), `PARTS` (feed, settings, tour, pair) and `ENTRY` (the entry gate). Its contract (`mount(ctx)`, `update`, `dispose`, `layers`, `escape`, `panel`, `open`) is in the file's header. Only these mounts and `js/longform/` send a write. |
| `js/screens/` | The 29 screens: `frame.js` (`createDesktopFrame` and `createPhoneFrame`, the chrome the boards share, built from the blocks) and one module per screen, `<slug>.js`, that composes the blocks as its board draws them. "The screens" below says how one is built. |
| `js/blocks/` | The blocks (UB-00 to UB-31), the parts every screen is made of. Each module starts with `// @ts-check` and a header that says what it draws, carries JSDoc types, imports only `../dom.js`, `../format.js`, `../frame/icons.js`, `../frame/arrows.js`, the painter of `../office/art/` and its own folder, and reaches no service: it draws what its `set` is given and calls its handlers. Their classes are all `wb-blk-`. The rows below name the groups. |
| `js/blocks/` (UB-00 to UB-04) | `children.js` (`syncChildren`: a re-render keeps the nodes that stay, so the focused one is never detached); `bust.js` (an agent's 20 x 20 bust from the renderer, shown at 30 px); `spinner.js`; the top bar (UB-01): `topbar.js` (one popover at a time), `switcher.js`, `spend.js` with its pure `spend-model.js`, `inbox-button.js` and `settings.js` (the settings popover's groups, the storage note, the pairing line and "Forget the token", which only calls a handler); the inbox drawer (UB-02): `inbox.js` and its pure `inbox-model.js`; the world controls (UB-03): `world-controls.js` (zoom out, zoom in, fit and "Edit the office", drawn only with `canEdit`); the left list (UB-04): `left-list.js` (Back to the city, the Rooms and Places tabs, the search, the filters, the agent and place rows) and its pure `left-list-model.js`. |
| `js/blocks/feed*.js`, `team.js`, `replay-*.js`, `time-bar.js`, `agents-filter.js`, `mini-player.js` | The bottom panel (UB-05, UB-12): `feed.js` (the panel, its tabs Feed, Team and Replay and its closed line), `feed-line.js`, `feed-avatar.js` and the pure `feed-model.js`; `team.js` (the team channel's column); the replay tab: the pure `replay-model.js`, the time bar, the Agents filter past 5 agents, the open tab's body, the closed line's mini player and `replay-tab.js` (the L and Esc keys, the "Replay HH:MM" badge and the tint over the world). |
| `js/blocks/toasts*.js`, `follow-bar*.js` | The decision toasts (UB-06: the three oldest open decisions keep their places, the rest are counted, "+N more waiting" opens the oldest of them; no timer) and the follow bar (UB-07: the tracked request's chip, its title, "n of m steps done", up to three "now in <room>" chips, the steps menu). |
| `js/blocks/agent-*.js` | The agent drawer (UB-08, SCREEN-4): `agent-drawer.js` (the head with Follow and Pause or Resume, the tabs Now, Chat, Profile and Settings, the composer at the Chat tab's foot), `agent-now.js`, `agent-chat.js`, `agent-profile.js` (with the three erase dialogs), `agent-settings.js` (Mode, Model, Autonomous work), `agent-parts.js` (the avatar, the row, the command block with Copy) and the pure `agent-model.js`; the agent rail (UB-21): `agent-rail.js` and its pure `agent-rail-model.js`. |
| `js/blocks/forms.js`, `copy.js`, `dialog.js`, `pairing.js`, `dropzone.js` | The forms and dialogs (UB-09): fields in the library's field group, the command with Copy ("Copied" for 2 seconds) and the entry gate's token command and numbered foot, the dialog (the safe action first and focused, Tab held inside, Escape refused while in flight, the focus given back to the opener), the pairing dialog and sheet, and the Model section's consent part; the drop zone of every place that takes a file. |
| `js/blocks/table.js`, `cells.js`, `tip.js`, `pager.js`, `date-range*.js`, `timeline.js` | Tables and timelines (UB-10), the control room's parts. |
| `js/blocks/pixel-art.js`, `world-*.js` | The world pieces (UB-11) and the world's dress (UB-22 to UB-31): the art canvas at a whole scale, the figure, the labels and bubbles, the brackets and markers, the world's twin list (the keyboard's way through the world), the canvas fallback and the city's empty card; `world-dress.js`, `world-dress-copy.js` and `world-dress-date.js` (which dress a date wears: a holiday of the language's region wins, else the hemisphere's season). |
| `js/blocks/guide*.js`, `tour.js` | The setup guide (UB-13: three tabs of parts, each with its commands, its link and "Tour this part") and the tour (the Watcher owl speaking each step beside a spotlight on the real element; it writes nothing and presses nothing). |
| `js/blocks/editor-*.js` | The editor tools (UB-14). They keep no draft and write nothing. The editor is not offered until the service reads and writes the layout. |
| `js/blocks/decision-card*.js` | The decision card (UB-15, SCREEN-5): one waiting decision shown by its exact content and answered there and only there, one button per word of its `actions`; `decision-card-model.js` holds its words and buttons. |
| `js/blocks/task-detail*.js`, `request-detail.js`, `day-decisions.js` | The drawer contents of UB-16: a task with its runs, a request with its steps, and the decisions agents took on one runtime day with Reopen. |
| `js/blocks/chain-view.js`, `audit.js`, `audit-model.js` | The audit (UB-17): one chain's messages in the drawer (SCREEN-9) and the audit screen with its seven filters (SCREEN-10). Read only. |
| `js/blocks/place-*.js` | The place panels (UB-18): `place-panel.js` (the shell: the right drawer on a computer, the bottom sheet on the phone, its head with "Back to <opener>" and Close), `place-channel.js`, `place-archive.js` with `place-new-source.js`, `place-source.js`, `place-board.js` (a room's board), `place-reminders.js`, and `place-forms.js` (the long-form views: instructions, held files, routines and the frame of the videos). |
| `js/blocks/phone-*.js` | The phone shell (UB-19, SCREEN-26): one column with the world, the icon bar, the spend row, the follow bar or the notice, the list drawer, the agents' row, the world controls (zoom out, zoom in and fit, in the computer's order: fit always stands with the zoom buttons, never in the icon bar; maintainer, 2026-12-20), the toasts and the bottom sheet (`phone-sheet.js`: three positions, its handle, its keys and its drag); `createPhoneGate` is the entry gate's frame. |
| `js/blocks/ribbon-frame.js` | The demo copy's ribbon frame (UB-20, SCREEN-27): the strip with its badge and "Start over" ("Next step" under reduced motion) and the page in the height it leaves. Its words come from the caller, since no module under `js/` names the demo. |
| `js/longform/` | The long-form modules kept from the earlier page: the videos (`lobby-videos.js` with its pure `lobby-video-model.js`, the caption review `lobby-captions.js` with its pure `lobby-captions-model.js`, `storyboard.js`, `video-checklist.js`), mounted unchanged in the Videos form of the long-form panel (SCREEN-16) by `js/app/mount/longform.js`; and the three form modules (`lobby-instructions.js`, `lobby-attachments.js`, `lobby-routines.js`), which the page no longer mounts (the instructions, the held files and the routines are the built views of `blocks/place-forms.js`) and which keep their tests. Each reads, writes and follows its jobs through the client it is given; their rules are in `css/longform.css`. |
| `js/api.js` | The client of the service: one function per route of `ROUTES` in `runtime/service.py`, named after the operation. `pollJob` asks for a running job every second (at least 200 ms) and asks nothing while the document is hidden. `onWrite` registers the one function called after the service answered any POST; `onAuthFailure` the one called on a 401; `version` and `versions` read the change signal. `tokenFile` reads `GET /token-file` with no bearer header, so the entry gate can show the command before the page has a token. Every request is sent with `referrerPolicy: "same-origin"`, never `no-referrer`: by the Fetch spec a POST under `no-referrer` carries `Origin: null`, which the service refuses (Safari and so a phone follow it), while `same-origin` keeps the page's real Origin and sends a referrer to this service alone (the token is never in a URL). `send` hands every request to `js/transport.js` and holds no network call of its own. One POST sends bytes (the recording, as the body with its own type) and the video's download answers `{blob, name}` where `name` is `video-<12 hex>.mp4` or `video.mp4`. |
| `js/transport.js` | The one place the page reaches the network: `transport(url, init)` returns a Response, and here it is the browser's own request function and nothing else. No flag, query string or stored value changes it. The demo copy ("The demo mode" below) has this file replaced by one that answers from memory. |
| `js/token.js` | The token for this session: in memory and in the tab's `sessionStorage` under `openhora.token`, nowhere else. |
| `js/watch.js` | The page's liveness, with no knowledge of the screens: `createWatcher` reads the change signal and asks for a reload ("How the page stays current" below); `coalesce` makes the reload one at a time. It keeps time and reads only through what it is given, so a test drives it with a fake clock (`runtime/tests/test_interface_watch.py`). |
| `js/dom.js` | Building elements: `h()` for HTML and `svg()` for a drawing: strings become text, a style or an event attribute is refused, and `svg()` refuses a link too. |
| `js/format.js`, `js/permissions.js`, `js/cards/plan-rows.js`, `js/cards/deliver.js`, `js/brand.js` | Pure helpers the page uses: display words and numbers; what the project's channel policy lets the page draw (`can`, `withheld`, `lineText`); what a plan's payload shows (the limits line and its language line, the whole hash); `onLoopback(host)`, true only for `127.0.0.1`, `localhost`, `[::1]` and `::1` and failing closed, a courtesy and never the rule, since the service refuses the upload, the still, the download and the approval of a delivery on the local network (limits L67 and L68); and `markImage(size)`, the one module that names the mark file `brand/openhora-mark.svg` (an `<img>` sized by its own attributes, never a `data:` address). |
| `js/markdown.js`, `js/markdown-view.js`, `js/models.js`, `js/control-model.js`, `js/waits.js` | Pure helpers kept for the parts that will need them: the one Markdown renderer (DOM nodes only; raw HTML, comments and entities stay text; a link is an anchor only for a route of this page; at most 200,000 characters rendered), which the decision card's mount (`js/app/mount/card.js`) hands to the card for the body of a question, an acceptance and a review and the planning agent's reply, and, not imported by the page today, its "Plain text" view; the words of a model choice; the control room's figures; what a task waits for. Their tests are `test_interface_markdown.py`, `test_interface_models.py` and `test_interface_kept_helpers.py`. |
| `js/office/look.js`, `js/office/hash.js`, `js/office/art/` | An agent's look from its name (`lookFor`, pure and deterministic, seeded by `hash.js`'s `fnv1a32`), and the art: the ported characters of Habblaud ("Ported code" below) and `art/decor/`, the holiday, season and outdoor pieces and the outside of the building, painted by code. |
| `js/frame/icons.js`, `js/frame/arrows.js` | Icons drawn by a CSS mask from `icons/`, and arrow-key movement in a list. |
| `css/` | The page's own rules ("Where a rule goes" below). `css/base.css` derives the page's own tokens (`--wb-raised`, `--wb-ground`, `--wb-elev`, ...) from the library's, with no colour literal but the brand pair and the closed list beside it ("The brand" below). A `url()` in a stylesheet is relative to `css/` (`../icons/`, `../vendor/fonts/`). |
| `icons/` | One clean SVG file per icon, drawn by a CSS mask in the colour of the text. The icons are Lucide's (ISC licence; `icons/LICENSE` holds its text); see "The icons' source" below. |
| `brand/` | `brand/openhora-mark.svg`, the full mark, a drawing with no script, link or embedded data, shown by `js/brand.js`. |
| `vendor/perfectui/` | The styling library, copied unchanged, with a README that records the package, the exact version, the licence and the sha256 of every file. |
| `vendor/fonts/` | The brand typefaces: Inter 400 and 600 for text, JetBrains Mono 400 and 700 for code, hashes and commands, Space Grotesk 500 for the wordmark, Pixelify Sans 600 for titles (`--wb-font-title`), as woff2 latin subsets, with their SIL OFL 1.1 licence texts and a README that records the sha256 of every file. `css/base.css` declares them with `@font-face` (`font-display: swap`) by relative paths; `index.html` preloads nothing. |
| `demo/` | The demo mode, the screens page and the blocks' gallery ("The demo mode" below). The service never serves it. |

### The icons' source

The icons of `icons/` are drawings of the Lucide icon set (the repository `lucide-icons/lucide`, compared at the release `1.94.0`), under the ISC licence, whose text is `icons/LICENSE` (with the MIT notice of the portions derived from Feather, where the file carries one). 44 of the 87 files are Lucide's drawing at that release. Drawn or changed here, or of another Lucide release: `ban, book-open, calendar, circle-check, clock, cloud, compass, credit-card, file, hard-drive, inbox, layers, list, log-out, mail, message-circle, message-square, moon, pause, play, radio, redo-2, route, search, send, settings, skip-back, skip-forward, sliders-horizontal, smartphone, sparkles, undo-2, upload, users, zoom-in, zoom-out`. With no Lucide icon of the same name: `building-2, check-mark, circle-alert, circle-help, octagon-square, trash-2, triangle-alert`. A new icon from Lucide keeps that licence; an icon drawn here is added to these lists.

## Where a rule goes

`index.html` links four stylesheets after the library's, in this order, and the order is the cascade: of two rules of the same weight that apply to one element, the one in the later file wins.

| File | What is in it |
|---|---|
| `css/base.css` | The fonts, the page's tokens (`:root`), the library's overrides, the reset, the icons, and the parts more than one module draws: dots, tiles, chips, meters, form fields, the checkbox, the command block, rendered Markdown, the reduced-motion rule |
| `css/longform.css` | The rules of the long-form modules of `js/longform/`, copied from the earlier page's sheets so that the modules keep their look. `runtime/tests/test_interface_longform_css.py` keeps every class those modules build covered |
| `css/blocks.css` | The blocks (UB-00 to UB-31), in block order: every rule in the `wb-blk-` namespace, one line each |
| `css/screens.css` | The screens: the frame's layout first (the world, the bars, the list, the rail, the toasts, the controls, the bottom panel and the overlay slot), then one section per screen in screen order, each headed `/* --- SCREEN-NN <name> --- */` and followed by two blank lines; every rule in the `wb-scr-` namespace, one line each, tokens only. It names no block class: the only block names in it are the custom properties a block reads for its placing |

- **A rule goes to the file of what its selectors serve**: a block's rule to its section of `blocks.css`, a screen's to its section of `screens.css`, a rule two modules share to `base.css`. A screen never restyles a block by the block's class.
- **`blocks.css` and `screens.css` stay the last two sheets**, so a screen's placing wins over a block's default. The order of the links is checked by `runtime/tests/test_interface_blocks.py`, and the whole text, read in link order, by `runtime/tests/interface_css.py` (`interface_css()`: every test that looks at "the stylesheet" reads that).
- **Every rule is one line and uses tokens only**; `runtime/tests/test_interface_blocks_guards.py` fails on a `data:` image in a stylesheet of the page.

## The brand

The page's primary colour is the library's one token `--pui-theme`, set once at `:root` in `css/base.css` to the brand pair `light-dark(#6B4429, #C99A6E)` (a brown on a light ground, a lighter brown on a dark one); the one other token of the library the page sets is `--pui-radius`, 0.625 rem. Everything that is "the theme" reads that token and nothing else: the tints derived from it, the meters, the focus rings, the outline buttons. To change the primary, change that one line. It is the only colour literal in the stylesheet beside the design system's closed list in `css/base.css`, `--wb-link` and `--wb-kind-doing`, each marked `openhora only`, and `runtime/tests/test_interface_files.py` keeps it so. The figures' own colours are the one exception: the painter's palettes in `js/office/art/` and the look's lists in `js/office/look.js`.

The favicon (`favicon.svg`) and the mark (`brand/openhora-mark.svg`) are the identity's drawings with their provenance metadata block and the namespace declaration that only that block used removed, and nothing else changed; a test records the hash of each file and the first path of each drawing, so a new drawing changes those two lines on purpose.

## How to open it

```
python3 runtime/service.py --project <dir>
```

`--project` repeats: the service holds every project it is started with, one building each, and the set is fixed until it is started again. The page does not add or remove a project and never opens a folder.

The service prints one JSON line with the page's `url` and the path of the `token_file`. Open the url in a browser. With the service's opt-in `--lan` it also prints `lan_url`, the address to open on a phone, and a warning first; the page is the same and the token is pasted by hand (it is never in the address). Until the pairing routes land, the LAN page shows the same token prompt as the loopback page.

While the page holds no token it shows the entry gate (SCREEN-1, `js/screens/entry_gate.js`, mounted by `js/app/mount/entry.js`): a technical sheet with the mark, the address the page was opened on and the colour-mode button. It reads `GET /token-file` (the one request the page sends without a token: no bearer header) and shows "Run this in a terminal" with the command the service built for the browser's system and Copy, then the token field and Continue. The command puts the token on the clipboard (`pbcopy` on macOS, `Set-Clipboard` on Windows) or prints it in the terminal (`cat` on Linux); the token itself is never shown on the page. The page picks one of the strings the service gave and builds no command and joins no path into one; a system the page does not tell apart, an older service and an error leave the sentence about the file whose path the service printed. `GET /token-file` answers the loopback only, so a phone gets the sentence and no command. Continue checks the shape of the pasted text and keeps it in memory and in the tab's `sessionStorage` (which the browser drops when the tab closes); "Forget the token" in the settings popover clears both. The service writes a new token at every start, so after a restart the page asks again. Then the page opens the route the hash named, or the city.

## The routes

`js/app/routes.js` is the one list of the page's hashes. `<id>` is the 12-character id the service gives a project, `<name>` an agent name, a number has at most 9 digits.

| Hash | Base | Over it | Screen |
|---|---|---|---|
| (no token) | entry gate | none | SCREEN-1 `entry_gate` |
| `#/`, `#/city` | city | none | SCREEN-2 `city_view` |
| `#/inbox` | city | inbox (drawer) | SCREEN-29 `inbox` |
| `#/p/<id>` | building | none | SCREEN-3 `building_view` (SCREEN-26 `phone_layout` on a phone) |
| `#/p/<id>/agent/<name>` | building | agent drawer | SCREEN-4 `agent_drawer` |
| `#/p/<id>/card/<decision>` | building | card (drawer) | SCREEN-5 `decision_card` |
| `#/p/<id>/object/channel/<platform>` | building | place panel | SCREEN-12 `channel_panel` |
| `#/p/<id>/object/archive/sources` | building | place panel | SCREEN-13 `archive_panel` |
| `#/p/<id>/object/source/<source id>` | building | place panel | SCREEN-14 `source_panel` |
| `#/p/<id>/object/board/<area or reception>` | building | place panel | SCREEN-15 `room_board` |
| `#/p/<id>/object/instructions/project`, `held-files/project`, `routines/project`, `videos/project` | building | place panel | SCREEN-16 `long_form_panel` |
| `#/p/<id>/object/reminders/project` | building | place panel | SCREEN-17 `reminders_panel` |
| `#/p/<id>/control`, `/control/skills`, `/control/costs`, `/control/connections` | building | control room (wide) | SCREEN-18 to 20 `control_skills`, `control_costs`, `control_connections` |
| `#/p/<id>/edit` | building until the editor lands | none | SCREEN-23 `editor` (not mounted yet) |
| `#/p/<id>/guide` | building | guide (drawer) | SCREEN-24 `setup_guide` |
| `#/p/<id>/audit[?<key>=<value>&...]` | audit | none | SCREEN-10 `audit` |
| `#/p/<id>/team` | building | bottom panel on Team | SCREEN-7 `team_channel` |
| `#/p/<id>/timelapse` | building | bottom panel on Replay | SCREEN-11 `timelapse` |
| `#/p/<id>/request/<n>`, `#/p/<id>/task/<n>` | building | detail (drawer) | SCREEN-8 `task_detail` |
| `#/p/<id>/chain/<n>` | building | chain view (drawer) | SCREEN-9 `chain_audit` |
| `#/p/<id>/agent-decisions/<YYYY-MM-DD>` | building | day list (drawer) | SCREEN-28 `day_decisions` |
| `#/p/<id>/inbox` | building | inbox (drawer) | SCREEN-29 `inbox` |

An object's id is checked by its kind's rule; the audit's query keeps only its closed keys (`agent`, `kind`, `chain`, `level`, `provenance`, `resolution`, `day`) and the values that pass their lists. A hash that names no project is the city; a hash of a valid project whose rest matches no form, or whose id fails its rule, is that project's building, so it opens no panel. The feed's open or closed state, the settings popover (SCREEN-21), the pairing dialog (SCREEN-22), the tour (SCREEN-25), the confirmation dialogs and the list's Places tab have no hash.

- **Deep links.** Every route reopens on reload and from a copied link; a route asked before the token is opened after it. A route of a project the service does not hold draws the building's `unknown-project` state.
- **Back.** Opening a layer pushes its hash. Closing a layer goes to its parent route: `history.back()` when the page's own trail says the entry before is that parent, else `location.replace(parent)`, so Back never reopens what was just closed.
- **Escape**, one layer per press, stopping at the first that applies (`js/app/layers.js`): a dialog, a popover or the tour; content opened from another drawer content goes back to its opener ("Back to <opener>"); the drawer, or the audit screen, or the Team tab on `#/p/<id>/team`; a replay back to live; the edit mode (asking first when the draft changed); the follow; a building with no other layer goes back to the city. A focused field that holds typed text keeps Escape for itself: the mounts of the drawer, the place panels, the long-form panel, the inbox and the guide stop such a press at their block, in the capture phase, before the block closes (`keepFieldEscape` of `js/app/mount/detail.js`). A card or a task opened from an agent's drawer or a room's board names it (`openCard` of `mount/card.js`, `openTask` of `mount/detail.js`): its head shows "Back to <name>", and Back and Escape return there.
- **The opener stack** is pushed by an overlay opened from another (a card over a drawer, the inbox, a board, a day list or a detail; a source over the Archive; a task over a drawer) and kept in memory with the route: a reload keeps the route but not the stack, so its head shows Close only.
- **Switching project** keeps an agent's drawer only where the project has that agent, and otherwise opens the building.

## The rules of these files

- **Nothing from another host.** No CDN, no font host, no analytics, no remote import. Every `src`, `href`, `import`,
  `url(` and `fetch` is a relative path inside this folder, a `/api/` path of the service or its one open path, `/token-file`. The typefaces are files of `vendor/fonts/`, named by `@font-face` in `css/base.css`.
- **No build step, no package.** There is no manifest and no tool to run: a file here is the file the browser gets. The modules of `js/app/`, `js/screens/`, `js/blocks/` and `js/office/`, and the demo's screens modules, carry JSDoc types and `// @ts-check`, and `python3 scripts/typecheck_interface.py` checks them with the TypeScript compiler (`--noEmit`, `strict`; config in `scripts/typecheck/tsconfig.json`, outside this folder, so there is still no manifest here). The compiler is fetched at one exact pinned version (see the script) into a temporary cache, only to run that check; nothing it makes is served, bundled or committed. `scripts/tests/test_typecheck_interface.py` runs it (skipped where node, npx or the npm registry is missing).
- **The token lives in memory and in `sessionStorage`, nowhere else.** Never in a URL, a cookie or `localStorage`; the
  client sends it only as the `Authorization: Bearer` header and logs nothing. Beside the token, `sessionStorage` holds only the five preferences of `js/app/prefs.js` under their `openhora.pref.` keys; no other module touches it, and no module of the page touches `localStorage`. `runtime/tests/test_interface_files.py` keeps that.
- **Text is text.** What came from the service goes into the page with `textContent` or a text node; the page never builds
  markup from a string.
- **No import map.** The service's policy (`default-src 'self'`) forbids an inline script, and an import map is one, so a
  module imports another by a relative path.
- **The screens stay pure; the app adapts.** No screen or block imports `api.js`. Only `js/app/mount/*.js` and `js/longform/*.js` call a write of the client, and every hash the page links to is built by `js/app/routes.js`.
- **A list from `querySelectorAll` is a NodeList in a browser**: wrap it in `Array.from` (or spread it) before an array method. The fake document of the tests returns arrays and hides this.
- **The styling library's images are blocked by the policy.** Perfect UI draws the tick of a checked `pui-checkbox` as an
  inline `data:` image, which `img-src 'self'` does not allow. `css/base.css` draws that tick from `icons/check-mark.svg`, the library's own
  mark in a file of this folder, so the policy stays as it is; a new control of the library that draws a `data:` image gets the same
  treatment.

`runtime/tests/test_interface_files.py` keeps these rules: the routes the client calls are routes of the service, nothing
is loaded from another host, no inline script or forbidden call is in a page file, the page is one policy-safe document that loads `js/app/main.js`, every module parses under `node --check`, and every vendored file has the hash its README records.

## The vendored libraries, and how to update one

Perfect UI (the styling library) is copied from its npm package without an edit. To
update it: in a folder outside the repository run `npm pack <package>@<version>`, unpack the tarball, replace the
folder under `vendor/` with the package's files exactly as its README lists them, rewrite the version and the hashes in
that README (`shasum -a 256 <file>`), and run `pytest -q runtime/tests/test_interface_files.py`. A vendored file is never
edited by hand: a change to one fails that test. The fonts are updated as `vendor/fonts/README.md` says.

## How the page stays current

The page is always current with the runtime. While the tab is visible `js/watch.js` asks the service for the change signal once a second
(`GET /api/v1/versions`: for each project a number that grows on every write to its store, whoever wrote it: this page, the dispatcher's
thread, the terminal). When a number moved, the read cache (`js/app/reads.js`) reads again every read of that project that a mounted screen holds, and the cross-project reads (the project list, every project's pending decisions for the inbox and the toasts), so a change made anywhere is on the screen within about two seconds. With nothing changing, the page makes one small request a second, plus one full reload after 30 quiet seconds as a safety net; while the tab is hidden it asks nothing, and when it is visible again it reloads once; a failed read is tried again after 10 seconds.

After any write the page sends it reloads at once, when the answer returns (`api.onWrite`), and a job it started is followed with `api.pollJob`; a mount that awaits the reload joins the one the client already asked for (`coalesce`), and the page's own write is not reloaded again by the next read of the signal, because a reload reads the signal before its data and the watcher takes that as its baseline. A read nobody holds any more is parked (at most 64), so a panel closed and opened again draws its last answer at once and reads again only when its project moved. A failed read keeps the last answer beside the error. When the service gives read families in `/versions`, `reads.js` narrows a reload to the reads of the families that moved (turned off until then, `FAMILIES`). A server push would save the second a poll waits; the service sends one response per request and holds no connection (`contracts/runtime.md`, "The change signal"), so it is not built.

## Errors and states

| Case | What the page draws |
|---|---|
| The service unreachable | The city: the band with Try again over the city last read. The building: the band with Try again over the world last read. The phone: the shell's notice, "Cannot reach the service at <address>." |
| 401 | Back to the entry gate with the refusal sentence. |
| 412, a configuration not accepted | The building: the world last read is dimmed and the band shows the service's sentence and its `next` command with Copy, with no accept control. The phone: the notice with the command. |
| 409, refused or busy | The service's sentence in the control that sent it; what the person typed stays. |
| A read the service lacks (404) | The part's "not available" state: "This needs a newer openhora service." |
| No canvas | The line and the world's twin list in full. |
| A project the service does not hold | The building's band and the camera controls alone. |
| Loading; no area agent | The building's `loading` state; `empty`, the rooms alone and the sentence "This project has no area agents in its configuration." |

## The phone layout

At 899 px or less (`PHONE_QUERY` of `js/app/main.js`, `matchMedia("(max-width: 899px)")`) the base is the phone frame: SCREEN-26 (`js/app/mount/phone.js`) for a building, the city's phone layout for the city. A change of width rebuilds the base and opens the route again. The routes are the same; every overlay opens in the shell's bottom sheet (`frame.shell.sheet`) at the position its screen chooses, half or full, and at full the world under it is inert. The sheet's handle is a button named "Panel size, <position>" that moves by a tap, the keys or a drag. The editor is not offered on a phone. The icon bar holds, left to right, help, settings, fit, the next project, the project's name (its list of projects), the list, the feed and the inbox with its count; the spend row opens every meter in the sheet.

## What the page sends

Only the mounts (`js/app/mount/*.js`) and the long-form modules (`js/longform/*.js`) call a write of `js/api.js`; the set of writes is derived from `api.js` itself (every exported function whose body sends a POST), with a named exemption list for a POST that only reads. `runtime/tests/test_interface_files.py` (`test_every_client_function_the_page_names_exists_and_only_the_mounts_and_the_long_forms_write`) holds it.

A card draws one button per word of its decision's `actions` and none for a word it does not know. A failure is written in the control that sent it, the buttons are enabled again and what the person typed stays; the card is read again, never changed by the page itself. What a project's channel policy withholds from the page is not drawn (`js/permissions.js`, through `reads.can`): `GET /projects` answers, per project, the names the page may use (`permissions.allowed`: plain operation names and the pairs `approve:plan|acceptance|effect|go-ahead`, `approve:effect:<word>` and `set-mode:down|up`); a control the policy withholds is left out and a line says "Turned off for the page: <operations>. Use the terminal."; a project entry without the key allows everything. Cancelling and narrowing an agent's mode are brakes and are never withheld. This only stops the page drawing a control the service would refuse: the service's 409 stays the backstop for anything sent anyway.

**Every approval sends the hash of the exact content it drew** (principle 11 of `AGENTS.md`), never a hash read at the click. Each path has its own guard file:

| Path | Guard |
|---|---|
| The decision card and the inbox's expanded decision: a plan's approve carries `payload.plan_sha256`, an effect's `payload_sha256`, never the other field and never an empty string; a plan or an effect with no hash sends no approval at all; an acceptance's approve sends no `sha256`; a re-read with another hash draws nothing over the card | `runtime/tests/test_interface_app_approvals_card.py` |
| The consent of the Model section: `give-consent` carries the sha256 of the warning the section drew and the `config_sha256` of the same `agents` answer; with no `crypto.subtle` no consent button is drawn | `runtime/tests/test_interface_app_approvals_consent.py` |
| The profile: `profile-accept` and `profile-reject` carry the drawn proposal's sha256, `profile-set` the base sha256 of the answer that drew the section | `runtime/tests/test_interface_app_approvals_profile.py` |
| The long forms: the routines approval carries the sha256 of the `routines` answer whose preview was drawn, and sends nothing when a newer answer came in and is not drawn yet; the instructions' Save carries the base sha256 read with the text drawn | `runtime/tests/test_interface_app_approvals_longform.py` |
| The video's draft, media and audio approvals of the kept modules | `runtime/tests/test_interface_draft.py`, `test_interface_videos.py`, `test_interface_captions.py`, `test_interface_audio.py` |

## How the service serves it

`python3 runtime/service.py --project <dir>` binds `127.0.0.1` only and serves this folder at `/`; the opt-in `--lan` (never the default, with a warning that the page and the token then cross the network unencrypted) also serves it on one private LAN address, to open it on a phone on the same wifi. A file is served when
all of these hold, and is a 404 otherwise:

- its real path (links resolved) is inside this folder, and no part of the path is empty, `.` or `..`, or starts with a dot;
- its extension is one the service knows (html, css, js, json, svg, images, fonts, glTF models, txt): an unknown extension
  is never served;
- it is a regular file of at most 16 MiB. There is no directory listing;
- it is not under `demo/` (the demo mode's files, "The demo mode" below): the service never serves them, by any spelling of the path or case.

Every response carries `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`; an HTML or SVG document also
carries `Content-Security-Policy: default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; frame-ancestors 'none'` and `Referrer-Policy: no-referrer`. So a page
here loads nothing from another host (no CDN, no font service, no analytics), runs no inline script or style that the
policy does not allow, and cannot be put in a frame; its images and the one video it plays before an approval are its own files or `blob:` URLs it built from bytes it
fetched itself (never `data:`). The modules place things with `element.style.setProperty` (the CSSOM, which the policy allows) and draw the art on canvases.

The static files need no token and hold no data. Everything a page shows comes from `/api/v1/...`, which needs the
token: the person pastes it once per browser session from the token file the service prints the path of (never the token
itself), and the page sends it as `Authorization: Bearer <token>`. It is never in a URL, a
cookie, a log line or the page's source. The service has no cross-origin header, so no other origin can read an answer.
`runtime/tests/test_service_office_page.py` checks that the real service serves the page, its stylesheets, its modules and the art, with the page's policy.

## What a page must do with what it receives

- **Text is text.** A reply, a title, a comment and every field a model or another person wrote leaves the service as a
  JSON string; a page puts it in the document as text (`textContent`), never as markup.
- **A path is data.** Results carry host paths (a run folder, an effect's file). They are shown as text, never as a link
  to open.
- **A job is asked for again.** A route whose operation calls a model or a platform answers `202` with a job; the page asks
  `GET /api/v1/jobs/<n>` until its `state` is `done` or `failed`. The records are in the store; a job lives only in the
  service's memory.
- **A button for each word of `actions`, and for no other.** Whether a decision can be approved, rejected, answered or
  released is the operation's answer.

## What the approval of an effect is worth

An effect (a pull request prepared up to its confirmation gate) is approved from the page with the hash of the content the
page showed: the card draws the exact content and keeps `payload_sha256` with it, and the click sends that hash, which the operations
layer compares with the effect's file before it executes anything. The guarantee is that the person's browser sent the hash
of the content it displayed. The token and the checks of `Host` and `Origin` keep a stranger and another page from sending
it; they cannot tell a click from a script that holds the token, which is the person's own machine and account. A chat
channel and the MCP channel never approve an effect: the service passes the channel `page` itself, and a request cannot name
one.

## The figures

Each agent's figure, bust and avatar is one of Habblaud's procedural characters (decision `docs/decisions/2026-11-28-art1-office-art-habblaud.md`), drawn by code from `js/office/art/character/` by `js/blocks/pixel-art.js`: 24 by 34 art pixels, shown at a whole scale with crisp pixels. Each agent has a look of its own, built from its name (`lookFor` of `js/office/look.js`: the same name always gives the same look, and the agent's hue stays its accent as the colour of its top). The world (`js/app/world.js`) puts a figure where the art holds its place and lists every agent in the world's twin list, which is the keyboard's and the screen reader's way through the world.

The building is a persistent scene (`js/office/stage.js`): each figure is kept by its agent's id across reloads of the reads, its frames run at the renderer's durations while its pose animates (typing, the raised hand, waiting, standing, sitting), only the frame that changed is painted, and under `prefers-reduced-motion: reduce` every figure stands on its first frame. Moves snap today; the stage's `mover` is where walking goes (WP-3), and `setView` where the camera goes (WP-7).

### Ported code

| File | Source | Commit | Licence | Where the notice is |
|---|---|---|---|---|
| `js/office/art/api.js` (the character, furniture, floor, wall and room-theme types, the furniture catalogue, the tile size and the art direction notes) | Habblaud (the repository `marmottajr/habblaud`), `client/src/art/api.ts` (the character, furniture and surface parts) | `faa1a012b5fbf632c66dc6801c5383e53a542406` | MIT, copyright 2026 Márcio Junior | the header of each file, which carries the licence text in full; types moved into JSDoc, comments translated to English; screens, icons and the module contract are not ported |
| `js/office/art/core/color.js`, `core/pixbuf.js` | `client/src/art/core/color.ts` and `pixbuf.ts` | `faa1a01` | MIT, copyright 2026 Márcio Junior | the header of each file; types moved into JSDoc, comments translated, logic unchanged |
| `js/office/art/core/sprite.js` | `client/src/art/core/sprite.ts` | `faa1a01` | MIT, copyright 2026 Márcio Junior | the header; the whole file (the buffer sprites, the furniture sheets, `trim`) |
| `js/office/art/core/rng.js` | `shared/hash.ts` | `faa1a01` | MIT, copyright 2026 Márcio Junior | the header; `hash32` and `mulberry32`; `hash32` is the same function as `js/office/hash.js` `fnv1a32` (a test says so) |
| `js/office/art/furniture/kit.js`, `furniture/common.js`, `furniture/office.js`, `furniture/wall.js`, `furniture/index.js` (all 46 kinds of furniture) | `client/src/art/furniture/kit.ts`, `common.ts`, `office.ts`, `wall.ts` and `index.ts` | `faa1a01` | MIT, copyright 2026 Márcio Junior | the header of each file; types moved into JSDoc, comments translated, logic unchanged (the same random draws in the same order); nothing draws them in a screen yet |
| `js/office/art/surfaces/floor.js`, `surfaces/rug.js`, `surfaces/walls.js`, `theme.js` | `client/src/art/surfaces/floor.ts`, `rug.ts`, `walls.ts` and `client/src/art/theme.ts` | `faa1a01` | MIT, copyright 2026 Márcio Junior | the header of each file; types moved into JSDoc, comments translated, logic unchanged |
| `js/office/art/surfaces/draw.js` | `client/src/art/index.ts` (lines 154-307, the floors, rugs and walls) | `faa1a01` | MIT, copyright 2026 Márcio Junior | the header; the functions draw on a `PixelBuf` instead of a canvas context, and the caches are module maps of buffers |
| `js/office/art/character/render.js`, `character/hair.js` (all 20 poses and 14 hair styles) | `client/src/art/character/render.ts` and `hair.ts` | `faa1a01` | MIT, copyright 2026 Márcio Junior | the header of each file; types moved into JSDoc, comments translated, logic unchanged (the same pixels for the same request) |
| `js/office/art/character/appearance.js` (the lists and `appearanceKey`) | `shared/appearance.ts` and `client/src/art/character/appearance.ts` | `faa1a01` | MIT, copyright 2026 Márcio Junior | the header; the editor (`editorOptions`, `editorConflict`, `fitToOptions`), the validation of what an API sends, the names and the translations are not ported |
| `js/office/building/constants.js`, `building/types.js`, `building/builder.js`, `building/geometry.js` | `client/src/world/constants.ts` (the building's dimensions and the walking speed only), `world/layout/types.ts`, `builder.ts` and `geometry.ts` | `faa1a01` | MIT, copyright 2026 Márcio Junior | the header of each file; types moved into JSDoc, comments translated, logic unchanged; `AreaKind` gains `"archive"` and `"control"`; the walking speed is 3.2 tiles a second (decision 12 of 2026-12-21) |
| `js/office/building/room.js` | `client/src/world/layout/room.ts` | `faa1a01` | MIT, copyright 2026 Márcio Junior | the header; the project room's layout with the same seeds and draws; the 2 by 3 desk island is one row of up to four desks (decision 8 of 2026-12-21) |
| `js/office/building/core.js`, `building/corridor.js` | `client/src/world/layout/core.ts` (the walls, the lifts, the Reception and the break room; not the restroom or the cafe) and `corridor.ts` | `faa1a01` | MIT, copyright 2026 Márcio Junior | the header of each file; ids and talk groups renamed to English; the break room's arcades and shelves are a kitchen counter |

Left out on purpose: everything of Habblaud's `client/public/assets/`, `brand/`, `illustrations/`, `og-image.png` and `scripts/assets/` (AI-generated, licence unstated), and its `server/`, `shared/world/` and World service. Each ported file names the repository and the commit but links to nothing: the page's own files name no host (`runtime/tests/test_interface_files.py`). The pieces of `js/office/art/decor/` are new code in the style of Habblaud's art, not a port. In `js/office/building/`, `rooms.js` (the Archive and the control room: their contents are an assumption), `cells.js` (the walk cells) and `plan.js` (`planBuilding`) are new code.

### The dress of a date

The world is dressed by one calendar, `js/office/dress/calendar.js`: one row per festivity or season, with its rule (a range of dates, a range of days around Easter, or a season), its languages and region, and its art. The rule: the first festivity of the project's language whose dates hold the clock's local day or, with no language (the city), the first festivity of the default region, Brazil; else the season of the hemisphere of the clock's time zone, with every Brazilian zone counting as south; else none; and none when the person turned seasons off. The clock is the runtime's (`GET /clock`), or the browser's own day and zone while the service gives none. `js/app/dress.js` is the page's one entry (`dressFor`, `paintDress`, `roomArtOf`, `costumeFor`, `dressWorld`). It dresses the outside of the building, the figures' costumes the renderer draws on every pose, the phone's world and the city's model (`data-dress` on the city); the rooms' art is exposed for the room generator to come.

To add a festivity: add `js/office/dress/<id>.js` exporting its art (`DressArt`, `office/art/decor/scenes.js`), and in `calendar.js` one import line and one row; nothing else.

## The canvas art

The pixels the maintainer drew on the design canvas (the owl and its bust, the lock, the hourglass, zzz and star icons, the rain cloud and the
confetti) are code in `js/office/canvas/`, generated by `scripts/art_canvas.py` from the PNGs and the manifest in `scripts/art_canvas/`. Each module
exports `W`, `H`, `FRAMES`, `PALETTE`, `ROWS` and `paint(frame)`, and `index.js` lists them as `CANVAS_PIECES`. Never edit a module by hand:
change the PNG, update its sha256 in the manifest and run `python3 scripts/art_canvas.py --write`; `--check` (run by
`scripts/tests/test_art_canvas.py`) fails while a module and its PNG disagree. The maintainer's own art (decisions of 2026-12-21).

## The screens

The screens (SCREEN-1 to SCREEN-29 of the index board) are built by composing the blocks of `js/blocks/` exactly as the screen boards draw them. The page mounts them through `js/app/mount/`; the screens page of the demo (`demo/screens.html`) shows every frame of every board with fictional data, beside the blocks' gallery.

- **Where they live.** A screen is `js/screens/<slug>.js` (its slug is in `demo/screens.js`, `SCREENS`), its rules are its section of `css/screens.css`, its demo is `demo/screen-<slug>.js` and its test file is `runtime/tests/test_interface_screens_<slug>.py`. A screen too long for one module splits into `js/screens/<slug>-<part>.js`. Its model and its mount are `js/app/models/<area>.js` and `js/app/mount/<area>.js`, tested in `runtime/tests/test_interface_app_<area>.py`.
- **The frame.** `js/screens/frame.js` builds the chrome the boards share. `createDesktopFrame({ backdrop, parts, handlers, agentLook, listLayout })` returns `{ el, world, top, follow, list, rail, toasts, controls, panel, overlay, setOverlay, setPanel }`: the blocks UB-01, UB-07, UB-04, UB-21, UB-06, UB-03 and UB-05 (the bottom panel), each drawn unless `parts` sets it to false (a part not drawn is `null`), each with handlers that do nothing unless `handlers.<part>` gives some; the screen gives each block its data with the block's own `set`. `setPanel("closed" | "open" | "hidden")` tells the frame how the bottom panel stands. `setOverlay(node, place)` puts one node over the world: `drawer` (380 px at the right, under the bars, left of the rail), `wide` (the same at 700 px), `full` (the whole area under the top bar), `dialog` (a dim layer, the node centred) or `free` (the screen's section places it); `setOverlay(null)` empties it. `panelFocus(root)` is the rule of a panel a screen opens over its frame: `opened(node, focus)` moves the focus into the node when the person's press opened it, and `leave(node, remove)` gives it back to that opener once the node is gone. `createPhoneFrame({ backdrop, parts, handlers, agentLook, opens, meterHref, onOpen, listLayout, lift })` returns the phone shell (UB-19) with the world, the follow bar, the agents' row and the toasts put in their places and the feed's line in its sheet; what a screen opens in the sheet goes through `frame.shell.sheet`.
- **One frame per base.** On the page each base screen (the city, the building, the phone layout, the audit screen) builds its frame once, and every other screen is given it: `createScreen({ frame, ... })` puts the screen's content in that frame's overlay or sheet instead of building a new frame, leaves the frame's handlers to the host and takes away only what it put there. So a route change never repaints the world nor loses the list's tab, search and filters.
- **The backdrop contract.** The world behind a screen is not the screen's: it is a function `backdrop(layout)`, `layout` being `"desk"` or `"phone"`, given by the caller, that returns a new element filling the world each time it is called. On the page it is `buildingBackdrop` of `js/screens/building_view.js` over the world of `js/app/world.js`; the screens page passes the same over Northwind's world (`worldBackdrop` in `demo/screens.js`).
- **The demo module.** `demo/screen-<slug>.js` carries `// @ts-check`, holds the screen's fictional data (or imports it from `demo/screen-<slug>-data.js`) and exports `frames({ backdrop })`, which returns one entry per frame of its board, keyed by the frame's id (`"s3-c"`, `"s3-p"`, ...): `{ el, caption }`. It starts from the shared chrome (`dressDesk(createDesktopFrame(...), ...)` of `demo/screens-data.js`) and changes only what its board changes.
- **The rules.** A screen module carries `// @ts-check` and imports only the frame helpers (`../dom.js`, `../format.js`, `../frame/icons.js`, `../frame/arrows.js`), the scene engine (`../office/stage.js`, pure: it holds no DOM, timer or clock, the page injects them), the blocks (`../blocks/<block>.js`) and the screens (`./frame.js`, `./<slug>.js`); it reaches no service, stores nothing and names no block class (a block is changed through its own `set` and handlers). Every name and figure in a demo is fictional, every domain `.example`. When a block lacks what a board draws, the screen draws the closest thing the block allows and records the gap; it never copies or edits the block.
- **The test file.** `runtime/tests/test_interface_screens_<slug>.py` imports `run_node` and `needs_node` from `test_interface_blocks` (whose fake document is `runtime/tests/interface_kit.py`'s), builds the screen in Node with the demo's data, and checks what its board draws, each frame its demo returns and its section of `css/screens.css`. `test_interface_screens.py` holds the checks every screen shares.

## The mock rule

Until the service has every route the page needs, every function of `js/api.js` (but `tokenFile`) is written `return mocked("<its name>", () => send(...))`: the real request is written out in full, and while the table `MOCKS` of `js/mocks/index.js` holds a line `<its name>`, that same request (bearer header, JSON body, refusal as an `ApiError`, reload after a write) is answered by the mock world instead of the network. Going live for one function is deleting its one line from `MOCKS`; going live for all is emptying the table. A function whose route the service does not have yet carries the line `// A route the service does not have yet: G-<n>.` (the gaps of the interface plan) and sends the route its design names. The mock world is the demo's world, moved to `js/mocks/` (`world*.js`, `content.js`, `fixtures/`; the demo copy imports it from there, so the page and the demo show one dataset): the routes the service has answer in their fixtures' keys, the gaps in their designs' shapes (`world-gaps.js`), and a write changes the world, an approval checked against the hash of the exact content. What stays real: the token file's read, and the token check (the mock of `versions` asks the real service first, so a refused token is the page's 401). Tests turn every mock off with `OPENHORA_MOCKS=off` (`runtime/tests/conftest.py` sets it for the whole suite; `test_interface_mocks.py` turns them on for its own runs).

Going live is batch by batch (D-api's B0..B6). `runtime/tests/test_interface_mocks.py` keeps a set `LIVE` of the functions whose line was deleted on purpose. The threads of G-32 (the team channel, each agent's own thread but the planning agent's) open only while `conversation` answers from the world or the service has G-32 (`api.threadsOpen`, the constant `THREADS`); against today's service the page reads none of them and offers no composer there.

Since API-B1 every read and every route the service does not have yet goes to the service (a gap answers 404 and the page draws 'This needs a newer openhora service.'); the 49 lines left are writes, which the world refuses for a real project's id until their batch (D-api B3..B6) deletes them. API-B2 deleted the lines of the instructions, the profiles, a source's description, a run's verdict, a reminder's forget and restore, a routine's pause and cancel, and a flow's save: those writes reach the service.

## The demo mode

`demo/` is the interface with fictional data and no service, for a page that embeds it (the website's tour). It holds plain ES modules and no build tool of its own, and the running service never serves it: only a built copy has it. `python3 scripts/build_demo.py --out <dir>` copies this folder without `demo/` and this README, writes `demo/*` into the copy, overwrites the copy's `js/transport.js` with `demo/transport.js`, and adds `demo/demo.css` and `demo/boot.js` to the copy's `index.html` as a link and a module script (no inline script: the policy stays `default-src 'self'`; `boot.js` runs before `js/app/main.js`). Every URL in the copy is relative, so the folder is served as static files from any path. It prints the output folder, the number of files and the total size. Nothing in the interface the service serves can switch to the demo: `js/transport.js` there is the browser's request function, and `runtime/tests/test_interface_demo.py` checks it.

| File | What |
|---|---|
| `demo/transport.js` | The demo's transport: every route the client calls is answered as a Response with the JSON the service gives, from the world in memory; it never calls the network. The one world that the transport and `boot.js` share is `js/mocks/instance.js`'s, the same the page's mocks answer from. |
| `js/mocks/world.js`, `world-state.js`, `world-reads.js`, `world-writes.js`, `world-places.js`, `world-gaps.js`, `world-story.js`, `world-activity.js`, `util.js` | The world (in `js/mocks/` since the mock rule, which the demo imports, so the page's mocks and the demo show one dataset): the screens' one fictional dataset, three projects (Northwind site, Harbor app and Atlas docs) with their agents (Ada, Bruno and Clara beside each project's Reception), requests, a plan, tasks, runs, decisions, a conversation, documents, profiles, sources, reminders, costs and caps. A write behaves like the runtime's operation, in memory: approving a plan or an effect checks the sha256 the page sends against the hash of the exact content (computed with the browser's crypto), a profile is written only over the text whose hash the page read, a move down of an agent's mode applies and a move up leaves the configuration not accepted (every route of the project answers 412 with the command, as the runtime does). What the demo does not do is refused with the service's own shape and a sentence that says it is not part of the demo. The routes of the long-form panels (instructions, held files, routines, videos and the media they read) answer 404 `not_mocked`: those panels open on the running service only. `world-story.js` holds the changes the autopilot makes. On the page's mocks, the activity driver (`world-activity.js`) makes the world move by itself: every 6 seconds of the world's clock, on its own rows only, an agent starts a task, takes steps, asks another agent and gets an answer, waits for a review that is released, and every second cycle a run fails; it plays only when the world answers `/versions` (never once that line is live) and is off in the tests and in the demo. |
| `js/mocks/content.js`, `js/mocks/fixtures/`, `js/mocks/fixtures.js` | The words and numbers (invented), and the shapes: the answers of the real operations, written by `python3 scripts/demo_fixtures.py --write` from a scratch project (no model call) and rewritten to fictional names. The world fills the rows of the fixtures, so a key the operations add shows up there first; a test fails when an operation's keys change and the fixtures were not written again. The skills fixture is the one non-fictional data: the workbench's own skills, versions and bands from the snapshot in `docs/inventory.md` (its commit is in the fixture). |
| `demo/scenario.js` | The autopilot: eight steps as data in 57 seconds (the office overview, a team message and the plan card it opens, approved by the plan's hash, Ada's drawer while she builds, Bruno's post card approved by the hash of its exact content, the Reception's board and the request's acceptance, the Archive, the control room and the spend meters), each with the route to show, its length, the changes it makes and a caption key (the embedding page shows the words). The autopilot presses the page's own buttons where a person would; a change that stands in for a press is made when the page did not. |
| `demo/bridge.js` | The embedding page's control, by `postMessage`, heard only from the same origin and from the window that frames the demo. In: `{type: "play" \| "pause" \| "replay" \| "goto", step}`. Out: `{type: "ready" \| "step" \| "took-over" \| "ended", step, id}`; `ready` carries the number of steps. |
| `demo/boot.js`, `demo/demo.css` | The start: a fictional token set through `js/token.js` (so the entry gate never shows; it opens nothing), SCREEN-27's ribbon frame around the page ("Demo · fictional data" with "Start over", and "Next step" under reduced motion), the autopilot and the bridge. A press, the wheel, a key or a touch by the visitor stops the autopilot and posts `took-over`; the page then answers the visitor from the world as it stands. Under `prefers-reduced-motion: reduce` the autopilot does not advance by itself. |
| `demo/screens.html`, `screens.js`, `screens-page.css`, `screens-data.js`, `screen-<slug>.js` | The screens page: the 29 screens in order, each frame at its board's size (1440 x 900 and 390 x 760), dark with a Light switch; served by the demo build at `demo/screens.html`, never linked from the page. `screens-data.js` is the chrome every screen shares by default (Northwind site, Ada, Bruno and Clara, request #12) and the helpers `dressDesk` and `dressPhone`. |
| `demo/gallery.html`, `gallery.css`, `gallery.js`, `gallery-data.js`, `gallery-<block>.js` | The blocks' gallery: every block in every state, dark and light side by side, fictional data; served by the demo build at `demo/gallery.html`, never linked from the page. Each `gallery-<block>.js` is one block's section, imported by `gallery.js` with one line. |

The demo asks the network for nothing but the page's own files: the built tree holds no `fetch(`, request object, socket, beacon or absolute URL in any JS file, and `runtime/tests/test_interface_demo.py` says so.

## Not here

`accept-config` is not a route: a configuration hash is accepted in the terminal only, so a page can never accept the
change that widens what an agent may do. The same holds for `set-mode --accept`, the one terminal command that sets a wider mode and accepts it: the mode route takes the mode and nothing else, and the agent drawer's Settings tab only shows that command to copy. `run-next` is not a route either: the dispatcher decides what runs.

The editor (SCREEN-23) is not mounted until the service reads and writes the stored layout of the world (its route draws the building), and the parts whose reads the service does not have yet draw their "not available" state until it delivers them; the clock of the world and the pairing of a phone are among them.
