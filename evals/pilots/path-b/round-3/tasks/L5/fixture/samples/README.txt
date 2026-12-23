demo-book/                  the book that we show to visitors; made with version 3.4.0 and earlier ones
scale-export.csv            what a hive scale writes: semicolons, a decimal comma, a column that we do not need
from-another-program.csv    inspections as a customer exported them from a table

Try things out on a copy, never here:

    cp -r samples/demo-book /tmp/book
    python3 -m skepwise --book /tmp/book --today 2026-10-20 reminders
