# Boulder Hall booking

Class booking for a climbing gym. Members log in, see the week's classes and book a place. Staff cancel or move classes from an admin page.

- Stack: Node 22, Express, PostgreSQL. Bookings are rows of the `bookings` table (member, class, status).
- Users: about 600 members and 6 staff.
- Members can cancel their own booking until 2 hours before the class.
- E-mails go out through the `mailer` module; there is no other notification channel.
