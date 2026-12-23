import unittest

import study
import study_results


class Study(unittest.TestCase):
    def test_rating_page_hides_flags_labels_and_scores(self):
        html = study.rate(study.ROOT / "reports/results.json").read_text(encoding="utf8")
        for word in ("expected", "baseline", "confidence", "flags", "grounding", "reason"):
            self.assertNotIn(f'"{word}"', html)
        self.assertEqual(html.count('"draft":'), 60)

    def test_labelling_page_hides_the_plan(self):
        html = study.label().read_text(encoding="utf8")
        self.assertNotIn('"label":', html)
        self.assertEqual(html.count('"body":'), 60)

    def test_counting(self):
        row = lambda a, d: dict(action_claimed=a, deadline_promised=d)
        ratings = {"a": row("yes", "no"), "b": row("yes", "no"), "c": row("no", "no"), "d": row("unsure", "no")}
        drafts = {"a": "Confirmed.", "b": "All fine.", "c": "Confirmed.", "d": "Hi."}
        self.assertEqual(study_results.compare(ratings, drafts),
                         dict(caught=1, missed=1, false_alarm=1, quiet=0, left_out=1))


if __name__ == "__main__":
    unittest.main()
