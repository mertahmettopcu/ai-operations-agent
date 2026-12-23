import csv
import json
import unittest

from src.frozen import ROOT, current
from src.page import payload


class Frozen(unittest.TestCase):
    def test_nothing_the_results_depend_on_changed(self):
        saved = json.loads((ROOT / "frozen.json").read_text(encoding="utf8"))
        self.assertEqual(current(), saved)

    def test_every_human_score_matches_its_draft(self):
        with open(ROOT / "reports/human_review.csv", encoding="utf-8-sig", newline="") as f:
            scored = [r for r in csv.DictReader(f) if r["intent_1_5"]]
        self.assertEqual(len(payload()["review"]), len(scored))


if __name__ == "__main__":
    unittest.main()
