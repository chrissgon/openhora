"""Every page of the site links the stylesheet and carries the same navigation."""
import glob
import os
import unittest
from html.parser import HTMLParser

SITE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "site")


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stylesheets, self.nav_links, self._in_nav = [], [], False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and attrs.get("rel") == "stylesheet":
            self.stylesheets.append(attrs.get("href"))
        elif tag == "nav":
            self._in_nav = True
        elif tag == "a" and self._in_nav:
            self.nav_links.append(attrs.get("href"))

    def handle_endtag(self, tag):
        if tag == "nav":
            self._in_nav = False


def parse(path):
    page = Page()
    with open(path, encoding="utf-8") as f:
        page.feed(f.read())
    return page


class PagesTest(unittest.TestCase):
    def pages(self):
        found = sorted(glob.glob(os.path.join(SITE, "*.html")))
        self.assertTrue(found)
        return found

    def test_every_page_links_the_stylesheet(self):
        for path in self.pages():
            self.assertIn("styles.css", parse(path).stylesheets, path)

    def test_every_page_has_the_same_navigation(self):
        navs = {os.path.basename(p): parse(p).nav_links for p in self.pages()}
        first = navs["index.html"]
        self.assertIn("index.html", first)
        self.assertIn("about.html", first)
        for name, links in navs.items():
            self.assertEqual(links, first, name)


if __name__ == "__main__":
    unittest.main()
