# The till screen: notes for whoever looks after it

Callum, last changed on 24 November 2026.

## The two screens

The first screen is for us. The second one is turned to the customer and shows, from top to bottom: the lines, the discount if there is one, shipping, the total in large letters. In January there will be two more lines under the total: "Store credit" and "By card".

If only the card pays, I hide the line for the credit. So I do not need a different answer for that case, only a zero.

## What the till calls

| When | Command |
|---|---|
| a game is scanned | `quote` with everything so far |
| the customer says who they are | `customer show`, from January also the credit |
| the customer pays | `checkout` |
| something comes back | `order`, then `refund` |
| the shop closes | `report day` |

A command takes about a tenth of a second. The scan sounds faster than the screen moves, which some people find exciting.

## Colours

Green: done. Yellow: a rule said no, and there is a sentence. Red: call Bram. If you see red more than once a year, something is wrong with us and not with you.

## The question about credit

When the customer has credit, the first screen asks "Use store credit?" with two large buttons. The default is no: nobody should find out at home that something was used without asking. The till never sends an amount. It sends the wish, and the application does the sum.

If credit pays for everything, the device stays dark and no token is sent. I have tried that with a fake answer and it looks strange but good.

## What I once got wrong

- I added up the lines myself and was a cent off. Never calculate on this side.
- I read the message instead of the code. The message changed. Read the code.
- I kept the name of the last customer on the screen. The next one was his wife, and it was her present.
