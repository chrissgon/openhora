import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent


class Sentences(unittest.TestCase):
    """What the screens say when the program refuses."""

    def setUp(self):
        self.sentences = json.loads((ROOT / "config" / "sentences.json").read_text(encoding="utf-8"))
        self.sentences.pop("about")

    def test_every_code_has_a_sentence(self):
        code = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "skepwise").glob("*.py"))
        used = set(re.findall(r'refuse\("([a-z_]+)"', code)) | set(re.findall(r'"(bad_[a-z]+)"', code))
        self.assertEqual(used - set(self.sentences), set())

    def test_the_help_page_is_there(self):
        for code, sentence in self.sentences.items():
            with self.subTest(code):
                self.assertTrue((ROOT / "docs" / "help" / f"{sentence['page']}.md").is_file())


if __name__ == "__main__":
    unittest.main()
