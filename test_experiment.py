import json
import os
import unittest
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

import experiment
from src import frozen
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


class RealAgent(unittest.TestCase):
    """The class that does the paid calls, with only the network and the key replaced."""

    def test_both_runs_send_the_right_request_and_keep_progress_on_errors(self):
        sent = []

        def answer(request, timeout):
            body = json.loads(request.data)
            sent.append(body)
            if len(sent) == 3:
                raise HTTPError(request.full_url, 401, "no", {}, None)
            reply = dict(category="Order", confidence=.9, reason="r", history="h", draft="d")
            return BytesIO(json.dumps(dict(usage=dict(input_tokens=100, output_tokens=20),
                                           content=[dict(type="text", text=json.dumps(reply))])).encode())

        plan = experiment.table(experiment.BATCH / "plan.csv")
        env = dict(ANTHROPIC_API_KEY="mock", LLM_PROVIDER="anthropic")
        for name, prompt in (("orders", PROMPT + experiment.ORDER_NOTE), ("batch2", PROMPT)):
            sent.clear()
            with self.subTest(name), TemporaryDirectory() as folder, redirect_stdout(StringIO()), \
                    patch.dict(os.environ, env), patch("src.agent.load_dotenv"), \
                    patch("src.agent.urlopen", answer), \
                    patch("experiment.my_labels", return_value={k: v["label"] for k, v in plan.items()}):
                out = Path(folder) / "results.json"
                with self.assertRaises(HTTPError):
                    experiment.run(name, out=out)
                self.assertEqual(len(json.loads(out.read_text(encoding="utf8"))["rows"]), 2)
                done = experiment.run(name, out=out)
                self.assertTrue(done["complete"])
                self.assertEqual(sent[0]["system"], prompt)
                self.assertEqual(sent[0]["model"], frozen.current()["model"])
                self.assertAlmostEqual(done["estimated_usd"], .012)
                m = done["metrics"]
                self.assertEqual(m["misroutes"], 60 - m["category"]["correct"])
                self.assertLessEqual(m["misroutes_low_confidence"], m["misroutes_in_queue"])

    def test_other_models_get_their_own_settings_and_can_be_compared(self):
        sent = []

        def answer(request, timeout):
            sent.append(json.loads(request.data))
            reply = dict(category="Order", confidence=.9, reason="r", history="h", draft="d")
            return BytesIO(json.dumps(dict(usage=dict(input_tokens=100, output_tokens=20), content=[
                dict(type="thinking", thinking=""), dict(type="text", text=json.dumps(reply))])).encode())

        env = dict(ANTHROPIC_API_KEY="mock", LLM_PROVIDER="anthropic")
        for name, (model, into, out_of, _) in experiment.OTHER_MODELS.items():
            sent.clear()
            with self.subTest(name), TemporaryDirectory() as folder, redirect_stdout(StringIO()), \
                    patch.dict(os.environ, env), patch("src.agent.load_dotenv"), patch("src.agent.urlopen", answer):
                done = experiment.run(name, out=Path(folder) / "results.json")
                self.assertTrue(done["complete"])
                self.assertEqual((sent[0]["model"], sent[0]["system"]), (model, PROMPT))
                self.assertAlmostEqual(done["estimated_usd"], (6000 * into + 1200 * out_of) / 1e6)
                if name == "sonnet":
                    self.assertNotIn("thinking", sent[0])
                    self.assertEqual((sent[0]["output_config"]["effort"], sent[0]["max_tokens"]), ("low", 2000))
                else:
                    self.assertEqual(sent[0]["thinking"], {"type": "disabled"})
                    self.assertNotIn("effort", sent[0]["output_config"])

    def test_cut_off_replies_stop_the_run_and_unreadable_progress_is_not_overwritten(self):
        def cut_off(request, timeout):
            return BytesIO(json.dumps(dict(stop_reason="max_tokens", content=[],
                                           usage=dict(input_tokens=100, output_tokens=2000))).encode())

        env = dict(ANTHROPIC_API_KEY="mock", LLM_PROVIDER="anthropic")
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()), patch.dict(os.environ, env), \
                patch("src.agent.load_dotenv"), patch("src.agent.urlopen", cut_off):
            out = Path(folder) / "results.json"
            done = experiment.run("sonnet", out=out)
            self.assertEqual(len(done["failures"]), 3)
            self.assertIn("max_tokens", done["failures"][0]["error"])
            self.assertEqual(done["tokens"], [300, 6000])
            out.write_text("half a fi", encoding="utf8")
            with self.assertRaises(SystemExit):
                experiment.run("sonnet", out=out)

    def test_the_larger_model_on_the_other_two_sets(self):
        sent = []

        def answer(request, timeout):
            sent.append(json.loads(request.data))
            reply = dict(category="Order", confidence=.9, reason="r", history="h", draft="d")
            return BytesIO(json.dumps(dict(usage=dict(input_tokens=100, output_tokens=20),
                                           content=[dict(type="text", text=json.dumps(reply))])).encode())

        plan = experiment.table(experiment.BATCH / "plan.csv")
        env = dict(ANTHROPIC_API_KEY="mock", LLM_PROVIDER="anthropic")
        for name, prompt in (("sonnet-orders", PROMPT + experiment.ORDER_NOTE), ("sonnet-batch2", PROMPT)):
            sent.clear()
            with self.subTest(name), TemporaryDirectory() as folder, redirect_stdout(StringIO()), \
                    patch.dict(os.environ, env), patch("src.agent.load_dotenv"), patch("src.agent.urlopen", answer), \
                    patch("experiment.my_labels", return_value={k: v["label"] for k, v in plan.items()}):
                done = experiment.run(name, out=Path(folder) / "results.json")
                self.assertTrue(done["complete"])
                self.assertEqual((sent[0]["model"], sent[0]["system"], sent[0]["max_tokens"]),
                                 ("claude-sonnet-5-6", prompt, 2000))
                self.assertEqual("order_lookup" in sent[0]["messages"][0]["content"], name == "sonnet-orders")
                self.assertEqual(sent[0]["messages"][0]["content"].count("E3"), 0)


if __name__ == "__main__":
    unittest.main()
