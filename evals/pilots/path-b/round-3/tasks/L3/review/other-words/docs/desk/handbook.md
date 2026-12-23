# Handbook for the desk

For volunteers. Read it once before your first evening, and again after your third. Judith is reachable at any time that is not the middle of the night.

## Opening

1. Light, heating, coffee. In this order in winter.
2. Empty the box beside the door. Each tool with a receipt: write the day on it, then take it back in the application **with that day** (`--today`). The member has done everything right.
3. Look at the list of the late tools: `python3 -m toollib overdue`. If a group is on it, call the coordinator.
4. Is there something on the shelf "kept for"? Put a note with the name on it.

## Lending

1. Ask for the name or the number. Look at the member: `member show M-014`. The screen says whether borrowing is possible.
2. Explain the tool. Let the person hold it. Whoever has once switched off a circular saw is less afraid of it, and more careful.
3. `borrow M-014 T-020`. Print the receipt.
4. Say the due day aloud. "It is due on the 17th. If you need it longer, tell us before."
5. Say the thing about being late, once, without a raised finger: "Two days late do not matter. If it gets later, you have a break from borrowing, as long as you were late."

A machine with a green sticker: read the card together, and say that being late costs 2 euros a day because the owner wants it so.

## Taking back

1. Look at the tool. Plug it in. Listen.
2. Look at the list in the lid.
3. `return L-0412`, with `--dirty` or `--missing-part` if it is so.
4. If the answer has `pause_days`, say the day on which borrowing works again; it is on the receipt: "You can borrow again on 15 March. Reserving and renewing work all the time." For a machine with a green sticker, say the amount: "It is on your account, you can pay whenever you like."
5. Put the tool where it belongs. If somebody waits for it, put it on the other shelf and send the message.

## Waiving

You may give no pause when there was a good reason. Take the tool back with the due day (`--today`) and write one sentence in the book. You do not need to ask, and you do not need to believe everything. The fee for a machine of the Ring is not ours to waive.

## When somebody cannot borrow

The screen says why. Turn it so that the member can see it too; it is their account.

- Contribution: "Shall we do that quickly?"
- A late tool at home: "The sander has to come back first." Not louder than necessary.
- A pause: "It works again on 15 March. Shall I reserve it for you?"
- Damage: "Milan would like to talk to you about it. He is nice."
- Three tools: "What can you bring back?"

## Closing

- Copy the state file: the script on the desktop does it. It has to say "done".
- Who was here today? A line in the book, also when nothing happened. Especially then.
- Table saw locked, muffs on the hooks, lights off, green door.
