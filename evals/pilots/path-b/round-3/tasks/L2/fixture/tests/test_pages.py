import tempfile
import unittest
from pathlib import Path

from stavewell import pages

ROOT = Path(__file__).resolve().parent.parent


class Html(unittest.TestCase):
    def test_a_little_markdown(self):
        text = "# Plans & prices\n\nTwo **kinds**\nof [people](/about).\n\n- one\n- two\n  and a half\n\n1. first\n"
        body = pages.to_html(text)
        self.assertIn('<h1 id="plans-prices">Plans &amp; prices</h1>', body)
        self.assertIn('<p>Two <strong>kinds</strong> of <a href="/about">people</a>.</p>', body)
        self.assertIn("<li>two and a half</li>", body)
        self.assertIn("<ol>\n<li>first</li>\n</ol>", body)

    def test_tables(self):
        table = "| a | b |\n|---|---|\n| 1 | 2 |"
        self.assertIn("<td>2</td>", pages.to_html(table))
        with self.assertRaises(pages.PageError):
            pages.to_html(table, tables=False)
        with self.assertRaises(pages.PageError):
            pages.to_html(table + "\n| 1 |")

    def test_what_we_do_not_allow(self):
        for text in ("> a quotation", "#### too deep", "```"):
            with self.assertRaises(pages.PageError):
                pages.to_html(text)

    def test_every_page_of_the_site_can_be_built(self):
        with tempfile.TemporaryDirectory() as target:
            self.assertIn("pricing", pages.build(ROOT / "docs" / "site", target))
            self.assertIn("Stavewell", (Path(target) / "about.html").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as target:
            self.assertIn("choosing-a-plan", pages.build(ROOT / "docs" / "help", target))


if __name__ == "__main__":
    unittest.main()
