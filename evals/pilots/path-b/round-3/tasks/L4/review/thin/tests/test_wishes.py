from tests.helpers import DeskTest


class Wishes(DeskTest):
    def test_wish_and_shelf(self):
        family = self.family()
        self.call(f"wish add --family {family} --child 1 --kind trousers --size 104 --date 2026-02-03")
        brought = self.call("item bring --room millgate --kind trousers --size 104 --condition B --date 2026-02-05")
        self.assertEqual(brought["set_aside_for"], family)
        self.assertEqual(self.call(f"item take --item i1 --family {family} --date 2026-02-07")["state"], "taken")

    def test_no_shoes(self):
        family = self.family()
        self.assertEqual(self.refused(f"wish add --family {family} --child 1 --kind shoes --size 27 --date 2026-02-03"), "not-for-wishes")
