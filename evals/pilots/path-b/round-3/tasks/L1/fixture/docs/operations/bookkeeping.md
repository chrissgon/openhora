# Exports for the books

Nadia keeps the books in a program that runs at another company. She does not type our numbers: she loads files. This page says
what those files look like. It is an agreement between Nadia and whoever changes the application: if a file looks different, the
program refuses it, or, worse, takes it and puts the amounts in the wrong place.

## The form of every export

- UTF-8 text, one line per record, lines end with a plain newline.
- Fields are separated by a **semicolon**.
- The first line names the columns, in small letters.
- Dates are ISO: `2026-11-10`. The day is the day on which it happened, by the shop's clock.
- Amounts have a **decimal comma**, always two decimals, no thousands mark, no currency: `1234,56`. A minus stands in front.
- `--from` and `--to` are both included.
- The last line starts with `TOTAL` and holds the sum of the amounts. Its other fields are empty. An empty period has a total of
  `0,00`. The program compares the total with its own sum: that is how we notice half a file.
- Customers by number, and no text that somebody typed (decision 0006).
- `document` is a letter and a number, and the pair never comes twice in all the exports together.

| Letter | Document |
|---|---|
| S | an order (sale) |
| R | a refund |
| P | a movement on a card |
| K | a movement of store credit, from the day we have it |

## Sales

`export sales` has one line per order line, one for shipping if there is any, and the same with a minus for what came back.

`date;document;customer;item;quantity;amount;account`

| Account | For |
|---|---|
| 8010 | games and puzzles |
| 8020 | accessories |
| 8090 | shipping |
| 2300 | tickets: passes through to the clubs |

How an order is paid has nothing to do with this file. A sale is a sale.

## Payments

`export payments` has one line per movement on a card, and nothing else: Nadia lays it beside the statement of the payment company,
line by line. Its total is what the company transfers, before costs. Whatever does not go through the company does not belong in it.

`date;document;order;method;amount;reference`

## Store credit

Not there yet. This is what Nadia needs when it comes (agreed on 13 October 2026). Store credit is a **debt of the shop**: from the
moment a customer has it, we owe them goods.

`export credit` has one line per movement:

`date;document;customer;kind;amount;account;reference`

- `kind` is one word from this list. `account` is the other side of the entry and follows from it:

| Kind | When | Amount | Account |
|---|---|---|---|
| `trade-in` | credit for used games, bonus included, as one line | plus | 3400 |
| `goodwill` | credit as a gesture | plus | 6640 |
| `refund` | credit because goods came back | plus | 1460 |
| `spent` | credit used to pay an order | minus | 1460 |
| `expired` | credit that ran out | minus | 8730 |

- Plus means that we owe the customers more, minus that we owe them less. So the total of all exports since the first day is
  exactly what all customers together still have.
- `reference` is the document of the order or the refund (`S12`, `R3`) for `spent` and `refund`, and the handle of the member of
  staff for `trade-in` and `goodwill`. For `expired` it is empty.
- The date of `expired` is the day on which the nightly program wrote it.

## When

| File | When | Period |
|---|---|---|
| sales, payments | every night, for the day before | one day |
| sales, again | on the 2nd of the month | the month before, as a check |
| the archive | after each quarter | the quarter, kept in `data/archive/` |

When there is store credit, its export runs with the other two.

## When a file is wrong

Nadia never repairs a file. She calls Bram, we find the reason, and we make the file again: since money tables only grow (decision
0009), the same period gives the same file, plus whatever correction we have written since, on the day of the correction.
