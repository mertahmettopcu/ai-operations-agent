import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

import experiment
from src.agent import PROMPT
from src.orders import load, lookup
from src.router import read
from src.tables import by_id


class FakeAgent:
    """Stands in for the paid model. No network, no key."""
    model, rates = "fake", [1.0, 5.0]

    def __init__(self, fail_on=None):
        self.prompt, self.tokens, self.sent, self.fail_on = PROMPT, [0, 0], [], fail_on

    def _request(self, payload):
        self.sent.append(json.loads(payload))
        if len(self.sent) == self.fail_on:
            raise ValueError("broken reply")
        self.tokens[0] += 100
        self.tokens[1] += 20
        return dict(category="Order", confidence=.9, reason="r", history="h", draft="d")


class Lookup(unittest.TestCase):
    def test_statuses(self):
        records, emails = load(), read("emails")
        status = lambda k: lookup(emails[k]["account"], emails[k]["body"], records)["status"]
        self.assertEqual(status("E262"), "found")
        self.assertEqual(status("E274"), "ambiguous")
        self.assertEqual(status("E256"), "not_found")
        self.assertEqual(status("E247"), "no_reference")

    def test_another_customers_record_is_never_returned(self):
        self.assertEqual(lookup("C00", "Where is PO 603?", load())["status"], "not_found")


class Runner(unittest.TestCase):
    def test_resumes_after_a_failure_then_refuses_to_overwrite(self):
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            out = Path(folder) / "results.json"
            first = experiment.run("orders", FakeAgent(fail_on=2), out)
            self.assertFalse(first["complete"])
            self.assertEqual(len(first["rows"]), 59)
            again = FakeAgent()
            second = experiment.run("orders", again, out)
            self.assertTrue(second["complete"])
            self.assertEqual(len(again.sent), 1)
            self.assertEqual(second["tokens"], [6000, 1200])
            self.assertIn("order_lookup", again.sent[0])
            self.assertNotIn("label", json.dumps(again.sent[0]))
            with self.assertRaises(SystemExit):
                experiment.run("orders", FakeAgent(), out)

    def test_changed_inputs_stop_a_resume_and_bad_replies_stop_the_run(self):
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            out = Path(folder) / "results.json"

            class Broken(FakeAgent):
                def _request(self, payload):
                    self.sent.append(payload)
                    raise ValueError("broken reply")

            broken = Broken()
            experiment.run("orders", broken, out)
            self.assertEqual(len(broken.sent), 3)
            saved = json.loads(out.read_text(encoding="utf8"))
            out.write_text(json.dumps(dict(saved, inputs="something else")), encoding="utf8")
            with self.assertRaises(SystemExit):
                experiment.run("orders", FakeAgent(), out)
            out.with_suffix(".lock").touch()
            with self.assertRaises(SystemExit):
                experiment.run("orders", FakeAgent(), out)

    def test_reads_a_file_saved_by_turkish_excel(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "labels.csv"
            path.write_bytes("id;my_label\r\nE1;Sipariş\r\n".encode("cp1254"))
            self.assertEqual(by_id(path)["E1"]["my_label"], "Sipariş")


if __name__ == "__main__":
    unittest.main()
