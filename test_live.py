import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from src import live

REPLY = dict(category="Delivery", confidence=0.9, reason="Short delivery.", history="New sender.",
             draft="We have noted the shortage.")


class Response:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(dict(usage=dict(input_tokens=1, output_tokens=1), stop_reason="end_turn",
                               content=[dict(type="text", text=json.dumps(REPLY))])).encode()


@patch.dict("os.environ", {"LIVE_DEMO": "1", "ANTHROPIC_API_KEY": "test-key"})
class LiveTest(unittest.TestCase):
    def ask(self, body="10 boxes are missing", used=0, cap=None):
        return live.handle(dict(nonce="n1", body=body), used, cap or live.DailyCap(10))

    def test_reply_is_classified_and_flagged(self):
        with patch("src.agent.urlopen", return_value=Response()) as call:
            result, used = self.ask("x" * 5000)
        self.assertEqual((result["category"], result["nonce"], used), ("Delivery", "n1", 1))
        self.assertTrue(result["flags"])
        self.assertEqual(result["account"], "NEW")
        sent = json.loads(json.loads(call.call_args[0][0].data)["messages"][0]["content"])
        self.assertEqual(len(sent["email"]), live.MAX_CHARS)

    def test_sender_history_comes_from_our_file(self):
        for sender, expected in (("C13", "C13"), ("C01", "NEW"), ({"prior_orders": 999}, "NEW")):
            with patch("src.agent.urlopen", return_value=Response()) as call:
                result, _ = live.handle(dict(nonce="n", body="hi", sender=sender), 0, live.DailyCap(1))
            sent = json.loads(json.loads(call.call_args[0][0].data)["messages"][0]["content"])
            self.assertEqual((result["account"], sent["account"]["account"]), (expected, expected))

    def test_limits_stop_before_the_model(self):
        spent = live.DailyCap(0)
        with patch("src.agent.urlopen") as call:
            for kwargs in (dict(body="  "), dict(used=live.MAX_PER_SESSION), dict(cap=spent)):
                self.assertIn("error", self.ask(**kwargs)[0])
            with patch.dict("os.environ", {"LIVE_DEMO": "0"}):
                self.assertIn("error", self.ask()[0])
        call.assert_not_called()

    def test_log_says_why(self):
        body = io.BytesIO(b'{"error": {"message": "invalid x-api-key"}}')
        with patch("src.agent.urlopen", side_effect=HTTPError("u", 401, "no", {}, body)), patch("builtins.print") as log:
            self.ask()
        self.assertEqual(log.call_args[0][1], "HTTP 401 invalid x-api-key")

    def test_failure_is_one_call_and_still_counts(self):
        with patch("src.agent.urlopen", side_effect=TimeoutError) as call, patch("builtins.print"):
            result, used = self.ask()
        self.assertEqual((used, call.call_count), (1, 1))
        self.assertNotIn("test-key", result["error"])


if __name__ == "__main__":
    unittest.main()
