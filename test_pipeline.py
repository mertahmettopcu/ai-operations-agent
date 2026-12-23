import csv
import io
import json
import os
import random
import unittest
import re
from shutil import which
from subprocess import run
from contextlib import redirect_stdout
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from run import main
from src.agent import Agent, validate
from src.page import build
from src.router import DATA, LABELS, read


class Checks(unittest.TestCase):
    def test_plan(self):
        targets = LABELS * 15
        random.Random(87).shuffle(targets)
        plan = read("plan")
        self.assertEqual(list(plan), [f"E{i}" for i in range(241, 301)])
        self.assertEqual([v["label"] for v in plan.values()], targets)
        self.assertFalse(plan.keys() & read("train").keys())

    def test_validation(self):
        a = Agent()
        with self.assertRaises(ValueError):
            a.process({"id": "E241", "body": "edited"}, {})
        for bad in [True, 2, -1, "high"]:
            with self.assertRaises(ValueError):
                validate(dict(a.cache["E241"]["output"], confidence=bad))

    def test_app(self):
        app = AppTest.from_file(str(DATA.parent / "app.py")).run()
        self.assertFalse(app.exception)

    def test_static_page_is_current(self):
        page = (DATA.parent / "docs/index.html").read_text(encoding="utf8")
        self.assertEqual(page, build(), "Run: python build_page.py")

    @unittest.skipUnless(which("node"), "node is not installed")
    def test_page_script_parses(self):
        scripts = re.findall(r"<script>(.*?)</script>", build(), re.S)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "page.js"
            path.write_text("\n".join(scripts), encoding="utf8")
            done = run([which("node"), "--check", str(path)], capture_output=True, text=True, encoding="utf8")
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_live_paths(self):
        for provider in ["openai", "anthropic"]:
            with self.subTest(provider=provider), TemporaryDirectory() as folder:
                root = Path(folder)
                copytree(DATA.parent / "src", root / "src")
                env = {"LLM_PROVIDER": provider, provider.upper()+"_API_KEY": "mock"}
                with patch.dict(os.environ, env), patch("src.evaluation.ROOT", root), \
                     patch("src.agent.urlopen", side_effect=self.mock_api) as mock, \
                     redirect_stdout(io.StringIO()) as output:
                    main()
                    self.assertFalse((root / "reports").exists())
                    sheet = root / "offline/reports/human_review.csv"
                    with sheet.open(encoding="utf-8-sig") as f:
                        reviews = list(csv.reader(f))[1:]
                    self.assertEqual(len(reviews), 10)
                    self.assertTrue(all(x[-5:] == [""] * 5 for x in reviews))
                    sheet = root / "reports/human_review.csv"
                    sheet.parent.mkdir()
                    sheet.write_text("completed review")
                    main(True)
                    self.assertEqual(mock.call_count, 60)
                    result = json.loads((root / "reports/results.json").read_text(encoding="utf8"))
                    self.assertEqual(result["metrics"]["category"]["correct"], 15)
                    self.assertEqual(result["metrics"]["saved"], -10)
                    self.assertAlmostEqual(result["estimated_usd"],
                                           .0099 if provider == "openai" else .024)
                    self.assertIn("Estimated API cost", output.getvalue())
                    self.assertIn("25.0%", (root / "README.md").read_text(encoding="utf8"))
                    self.assertEqual(sheet.read_text(), "completed review")
                    self.assertTrue(list(sheet.parent.glob("review_new_*.csv")))
                    self.assertIn("E257", (root / "README.md").read_text(encoding="utf8"))
                    mock.side_effect = ValueError("provider failure")
                    with self.assertRaises(ValueError):
                        main(True)
                    self.assertEqual(json.loads((root / "reports/results.json").read_text(encoding="utf8")), result)

    def mock_api(self, req, timeout):
        payload = json.loads(req.data)
        msg = json.loads(payload["messages"][-1]["content"])
        self.assertEqual(set(msg), {"email", "account"})
        self.assertEqual(set(msg["account"]), {"account", "company", "prior_orders",
                                               "prior_claims", "cadence"})
        text = json.dumps(dict(category="Order", confidence=.6, reason="Mock",
                               draft="Test reply", history="Test history"))
        if "openai.com" in req.full_url:
            response = dict(choices=[dict(message=dict(content=text))],
                            usage=dict(prompt_tokens=100, completion_tokens=20))
        else:
            response = dict(content=[dict(type="text", text=text)],
                            usage=dict(input_tokens=100, output_tokens=20))
        return io.BytesIO(json.dumps(response).encode())
