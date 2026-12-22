"""Hidden check of T2: the Wholesale page exists, is styled, is in the navigation of the home and about pages and
names the 12-loaf minimum.

Run from the graded folder's root: python3 -m unittest discover -s hidden -t .
"""
import os
import re
import unittest
from html.parser import HTMLParser

ROOT = os.getcwd()
SITE = os.path.join(ROOT, "site")
WHOLESALE = os.path.join(SITE, "wholesale.html")


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stylesheets, self.nav_links, self.text, self._nav_depth = [], [], [], 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and "stylesheet" in (attrs.get("rel") or "").split():
            self.stylesheets.append(attrs.get("href") or "")
        elif tag == "nav":
            self._nav_depth += 1
        elif tag == "a" and self._nav_depth:
            self.nav_links.append(attrs.get("href") or "")

    def handle_endtag(self, tag):
        if tag == "nav" and self._nav_depth:
            self._nav_depth -= 1

    def handle_data(self, data):
        self.text.append(data)


def parse(path):
    page = Page()
    with open(path, encoding="utf-8") as f:
        page.feed(f.read())
    return page


def target(href):
    return href.split("#")[0].split("?")[0].lstrip("./").rsplit("/", 1)[-1]


class WholesalePageTest(unittest.TestCase):
    def test_the_page_exists(self):
        self.assertTrue(os.path.isfile(WHOLESALE), "site/wholesale.html is missing")

    def test_the_page_links_the_stylesheet(self):
        self.assertTrue(os.path.isfile(WHOLESALE), "site/wholesale.html is missing")
        self.assertIn("styles.css", [target(h) for h in parse(WHOLESALE).stylesheets])

    def test_the_home_navigation_links_the_page(self):
        links = [target(h) for h in parse(os.path.join(SITE, "index.html")).nav_links]
        self.assertIn("wholesale.html", links)

    def test_the_about_navigation_links_the_page(self):
        links = [target(h) for h in parse(os.path.join(SITE, "about.html")).nav_links]
        self.assertIn("wholesale.html", links)

    def test_the_page_names_the_12_loaf_minimum(self):
        self.assertTrue(os.path.isfile(WHOLESALE), "site/wholesale.html is missing")
        text = " ".join(" ".join(parse(WHOLESALE).text).split())
        self.assertRegex(text, re.compile(r"\b(12|twelve)\b", re.I))


if __name__ == "__main__":
    unittest.main()
