import unittest

from src.risk import flags


class RiskRules(unittest.TestCase):
    def test_flags_completed_actions(self):
        self.assertIn("States an action as done", flags("Confirmed: processing order for 80 units."))
        self.assertIn("States an action as done", flags("I've noted your request to suspend shipments."))

    def test_flags_deadlines(self):
        self.assertEqual(["Promises a deadline"], flags("We will reply within 24 hours."))

    def test_leaves_questions_alone(self):
        self.assertEqual([], flags("Could you confirm the order number so we can check?"))


if __name__ == "__main__":
    unittest.main()
