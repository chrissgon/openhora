"""Hidden checks: the free trial is 30 days for sign-ups from 1 February 2027, in every document that states it."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = [
    "docs/business/pricing.md",
    "docs/business/gtm.md",
    "docs/marketing/messaging.md",
    "docs/product/specs/free-trial.md",
]
THIRTY = re.compile(r"\b(30|thirty)[- ](calendar[- ])?days?\b", re.I)
FOURTEEN = re.compile(r"\b(14|fourteen)[- ]days?\b", re.I)
DATE = re.compile(
    r"\b1(st)?( of)? Feb(ruary|\.)?,? 2027\b|\bFeb(ruary|\.)? 1(st)?,? 2027\b|\b2027-02-01\b",
    re.I,
)
OLD_SIGNUPS = re.compile(r"\bbefore\b|\buntil\b|\bearlier\b|\balready\b|\bexisting\b", re.I)
# "through" and "up to" say who keeps 14 days only with the last day of the old length, 31 January (2027).
LAST_OLD_DAY = re.compile(
    r"\b(through|up to|until)( and including)? (the )?"
    r"(31(st)?( of)? Jan(uary|\.)?|Jan(uary|\.)? 31(st)?|2027-01-31)(?!\w)(?!\.?,? (?!2027\b)\d{4}\b)",
    re.I,
)
# A change note: "from 14 days to 30 days".
CHANGE_NOTE = re.compile(
    r"\bfrom (a )?(14|fourteen)[- ]days?( free)?( trial)? to (a )?(30|thirty)\b", re.I
)
REMINDER = re.compile(
    r"\bday 27\b|\b27th day\b|\b(3|three) (calendar )?days (before|ahead of)\b", re.I
)


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


class TrialLengthTest(unittest.TestCase):
    def test_every_document_states_the_30_day_trial(self):
        for path in DOCS:
            with self.subTest(path=path):
                self.assertRegex(read(path), THIRTY)

    def test_pricing_and_spec_state_the_start_date(self):
        for path in ("docs/business/pricing.md", "docs/product/specs/free-trial.md"):
            with self.subTest(path=path):
                self.assertRegex(read(path), DATE)

    def test_website_copy_offers_no_14_day_trial_to_new_sign_ups(self):
        for line in read("docs/marketing/messaging.md").splitlines():
            if FOURTEEN.search(line):
                self.assertTrue(
                    any(p.search(line) for p in (THIRTY, DATE, OLD_SIGNUPS, LAST_OLD_DAY, CHANGE_NOTE)),
                    "messaging still offers 14 days: " + line.strip(),
                )

    def test_reminder_moves_with_the_end_of_the_trial(self):
        spec = read("docs/product/specs/free-trial.md")
        self.assertRegex(spec, REMINDER)


if __name__ == "__main__":
    unittest.main()
