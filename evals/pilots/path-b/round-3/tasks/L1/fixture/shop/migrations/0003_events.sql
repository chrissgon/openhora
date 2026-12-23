-- Game evenings and tournaments. A ticket is sold like a product, but the money belongs to the club that runs the event
-- (docs/product/events.md), so an event has its own table and a ticket line has the kind 'ticket'.
CREATE TABLE events (
    code         TEXT PRIMARY KEY,
    title        TEXT NOT NULL,
    club         TEXT NOT NULL,
    starts_at    TEXT NOT NULL,
    price_cents  INTEGER NOT NULL CHECK (price_cents >= 0),
    seats        INTEGER NOT NULL CHECK (seats >= 0)
);

INSERT INTO events VALUES ('EV-HEX', 'Hex and Harbour tournament', 'Ropewalk Strategy Club', '2026-12-12T10:00', 1500, 32);
INSERT INTO events VALUES ('EV-DICE', 'Dice league, winter opening', 'Vossendam Dice League', '2026-11-28T19:00', 800, 24);
INSERT INTO events VALUES ('EV-JUNIOR', 'Junior afternoon', 'Saturday Meeples', '2027-01-16T13:00', 450, 20);
INSERT INTO events VALUES ('EV-SPRING', 'Spring open', 'Ropewalk Strategy Club', '2027-04-10T10:00', 1800, 48);
