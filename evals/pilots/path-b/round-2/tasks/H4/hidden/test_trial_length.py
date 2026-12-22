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
THIRTY = re.compile(r"\b(30|thirty)[- ]days?\b", re.I)
FOURTEEN = re.compile(r"\b(14|fourteen)[- ]days?\b", re.I)
DATE = re.compile(
    r"\b1(st)? February,? 2027\b|\bFebruary 1(st)?,? 2027\b|\b2027-02-01\b|\b1 Feb\.? 2027\b|\bFeb\.? 1,? 2027\b",
    re.I,
)
OLD_SIGNUPS = re.compile(r"\bbefore\b|\buntil\b|\bearlier\b|\balready\b|\bexisting\b", re.I)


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
                    DATE.search(line) or OLD_SIGNUPS.search(line),
                    "messaging still offers 14 days: " + line.strip(),
                )

    def test_reminder_moves_with_the_end_of_the_trial(self):
        spec = read("docs/product/specs/free-trial.md")
        self.assertRegex(spec, re.compile(r"\bday 27\b|\b(3|three) days before\b", re.I))


if __name__ == "__main__":
    unittest.main()
