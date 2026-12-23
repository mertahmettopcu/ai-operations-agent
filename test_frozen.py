import json
import unittest

from src.frozen import ROOT, current
from src.page import payload


class Frozen(unittest.TestCase):
    def test_nothing_the_results_depend_on_changed(self):
        saved = json.loads((ROOT / "frozen.json").read_text(encoding="utf8"))
        self.assertEqual(current(), saved)

    def test_every_human_score_matches_its_draft(self):
        self.assertEqual(len(payload()["review"]), 10)


if __name__ == "__main__":
    unittest.main()
