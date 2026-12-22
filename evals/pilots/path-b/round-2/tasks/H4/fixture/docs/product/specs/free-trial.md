# Specification: free trial

- Status: approved by Leah Brandt (founder), 2026-11-02
- Ready for architecture: yes

## Requirements

- REQ-1: A new account starts a free trial of 14 days at sign-up, with every Team feature. Source: docs/business/pricing.md.
- REQ-2: No card is asked for to start the trial. Source: docs/business/pricing.md.
- REQ-3: A reminder email is sent on day 11 of the trial. Source: decision 2026-11-02.
- REQ-4: When the trial ends, the account becomes read-only until a plan is chosen; no note is deleted. Source: docs/business/pricing.md.
- REQ-5: The app shows the days left in the trial in the top bar. Source: founder, 2026-11-02.

## Edge cases

- EDGE-1: The user chooses a plan during the trial → the trial ends at once and billing starts that day.
- EDGE-2: The reminder email bounces → the top bar shows the reminder instead.

## Acceptance criteria

- AC-1 (Covers: REQ-1, REQ-2): Given a new visitor, When they sign up without a card, Then their account is on a trial that ends 14 days later.
- AC-2 (Covers: REQ-3): Given a trial that started on 1 March, When it is 11 March, Then the reminder email is sent.
- AC-3 (Covers: REQ-4): Given a trial that ended yesterday with no plan chosen, When the user opens a note, Then it opens read-only.
- AC-4 (Covers: REQ-5): Given a trial with 5 days left, When the user opens the app, Then the top bar says "5 days left in your trial".
- AC-5 (Covers: EDGE-1): Given a trial on day 6, When the user picks Team, Then billing starts that day and the top bar no longer shows the trial.
