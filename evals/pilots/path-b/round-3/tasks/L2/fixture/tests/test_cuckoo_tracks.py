import unittest
from datetime import datetime

from stavewell import plans
from stavewell.cuckoo import limits, tracks
from stavewell.cuckoo.player import Player
from stavewell.errors import BadFile, NotFound, PlanLimit

WAV = b"RIFF\x00\x00\x00\x00WAVEfmt "
MP3 = b"ID3\x04\x00"
OGG = b"OggS\x00\x02"


def track(piece="p1", part="Alto"):
    return tracks.Track(piece, part, "mp3", 180, 3_000_000, "leader", datetime(2026, 2, 1, 20, 0))


class Files(unittest.TestCase):
    def test_we_look_at_the_bytes(self):
        self.assertEqual(tracks.kind_of(WAV), "wav")
        self.assertEqual(tracks.kind_of(MP3), "mp3")
        self.assertIsNone(tracks.kind_of(OGG))

    def test_a_kind_that_we_do_not_take(self):
        with self.assertRaises(BadFile):
            tracks.check_file(OGG, 60, 1000)

    def test_too_long_and_too_large(self):
        self.assertEqual(tracks.check_file(MP3, 12 * 60, 30 * 1024 * 1024), "mp3")
        with self.assertRaises(BadFile):
            tracks.check_file(MP3, 12 * 60 + 1, 1000)
        with self.assertRaises(BadFile):
            tracks.check_file(WAV, 60, 30 * 1024 * 1024 + 1)


class Room(unittest.TestCase):
    def full_up(self, plan):
        book = tracks.Tracks(plan)
        for index in range(limits.SONGS[plan.key]):
            book.add(track(f"p{index}"))
        return book

    def test_songs_by_plan(self):
        for plan, songs in ((plans.Plan("small", add_on=True), 25), (plans.Plan("chamber"), 60), (plans.Plan("full"), 200)):
            book = self.full_up(plan)
            self.assertEqual(len(book.songs()), songs)
            with self.assertRaises(PlanLimit):
                book.add(track("one more"))
            book.add(track("p0", "Bass"))

    def test_small_without_the_add_on(self):
        with self.assertRaises(PlanLimit):
            tracks.Tracks(plans.Plan("small")).add(track())

    def test_parts_of_a_song(self):
        book = tracks.Tracks(plans.Plan("full"))
        for number in range(8):
            book.add(track(part=f"Part {number}"))
        book.add(track(part="Part 3"))
        with self.assertRaises(PlanLimit):
            book.add(track(part="Part 9"))

    def test_a_singer_hears_their_part_else_everybody(self):
        book = tracks.Tracks(plans.Plan("full"))
        book.add(track(part=tracks.EVERYBODY))
        book.add(track(part="Alto"))
        self.assertEqual(book.for_singer("p1", "Alto").part, "Alto")
        self.assertEqual(book.for_singer("p1", "Bass").part, tracks.EVERYBODY)
        with self.assertRaises(NotFound):
            book.for_singer("p2", "Bass")


class Playing(unittest.TestCase):
    def test_speed_stays_inside(self):
        player = Player(seconds=200)
        self.assertEqual([player.with_speed(s).speed for s in (10, 62, 63, 100, 300)], [60, 60, 65, 100, 110])

    def test_loop(self):
        player = Player(seconds=200).with_loop(40, 30)
        self.assertEqual(player.loop, (30, 40))
        self.assertEqual(player.with_speed(80).real_seconds(), 12.5)
        self.assertEqual(Player(seconds=200).with_loop(50, 50.5).loop, (50, 52))
        self.assertIsNone(player.without_loop().loop)


if __name__ == "__main__":
    unittest.main()
