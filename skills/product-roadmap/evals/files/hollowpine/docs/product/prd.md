# Hollowpine: wholesale ordering

Written by me (Mara), January 2038, with Teo, my co-founder who runs operations and builds the tools. Rough, but it is what we agreed after the last two meetings.

## What it is

Hollowpine Nursery sells plants to cafes, florists and garden shops. Today they order by phone and text message, and I retype everything into a spreadsheet at night. We want a simple web page where those customers order by themselves, and a back office where we see the day's orders and get them out the door.

## Who uses it

- Wholesale customers (about 60 now). They order every week or two, mostly the same things.
- Me and the two packers, who need to know what to pick each morning.
- The driver, who needs the list of stops.

## What we want to build

The main thing is the order page. Customers log in with their own account and see only the plants we have in stock, with their own prices (some customers get a better price list, that is a deal I already made with the bigger florists). They add quantities, send the order, and get an email that says we got it.

Stock has to be right. The stock sync is already done: Teo built it last month and it reads the grower's stock sheet every night, so nothing has to be typed by hand. We just plug it into the order page.

Customers pay by card on the order page, through a payment link, so we stop chasing invoices. This is a must for launch, otherwise the whole point (less chasing) is lost.

Most customers order the same thing every week, so standing orders are a big deal: a customer sets "10 trays of basil, every Tuesday" and it just shows up as an order each week, which they can still change before the cut-off.

The back office shows the day's orders in one list for the packers, and a picking sheet they can print.

The driver gets a route for the day, with stops in a sensible order, built from the orders that are ready to go out. I think this can wait until after launch, the driver knows the roads.

## Launch

I want this live for the spring plant sale on 14 March 2038. The sale is the busiest week of the year and if customers are already ordering on the page by then we will not drown in phone calls.

## Things we are not doing

- No retail customers, only wholesale.
- No mobile app, the web page is enough.

## Open

- Do we show prices before login? Probably not.
- Who sets up the first accounts? Me, by hand, for the 60 customers.
