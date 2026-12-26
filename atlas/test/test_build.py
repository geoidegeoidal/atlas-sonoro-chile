import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "tools"))
import build  # noqa: E402
import facts  # noqa: E402

POINTS = [[0, 250, 0.02], [1, 1000, 0.5], [2, 4000, 1.0], [9, 11000, 0.25], [300, 880, 0.75]]


class Pack(unittest.TestCase):
    def test_text_that_the_page_can_read_back(self):
        """The page's own test (shape.test.js) reads this exact text."""
        self.assertEqual(build.pack(POINTS), "'p%FoPeo~!){e9!~!~!~!:D(h")

    def test_uses_only_letters_that_need_no_escape(self):
        text = build.pack([[i, 200 + i * 100, i / 100] for i in range(100)])
        self.assertFalse(set(text) & set('"\\<\n'))


class Facts(unittest.TestCase):
    def test_status_is_read_in_any_of_the_ways_people_write_it(self):
        self.assertEqual([facts.level(c) for c in ("LC", "nt", "Casi Amenazada", "Near Threatened", "NA", None)], ["LC", "NT", "NT", "NT", None, None])

    def test_reach_leaves_out_the_rare_wanderer(self):
        self.assertEqual(facts.reach([-20.0] + [-35.0] * 30 + [-40.0] * 9), [-35.0, -40.0])


if __name__ == "__main__":
    unittest.main()
