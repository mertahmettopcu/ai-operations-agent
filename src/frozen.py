"""Fingerprints of what the reviewed results and the next test depend on.

frozen.json is written once. A test compares it with the files, so a change to
the prompt, the review rules, the threshold or a saved result is visible.
"""
import hashlib

from .agent import MODELS, PROMPT, SCHEMA
from .evaluation import LOW_CONFIDENCE
from .router import DATA

ROOT = DATA.parent
FILES = ("src/risk.py", "src/router.py", "data/emails.csv", "data/plan.csv", "data/train.csv", "data/accounts.csv", "data/llm_cache/replies.json",
         "reports/results.json", "reports/human_review.csv")


def digest(text):
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def current():
    marks = {name: digest((ROOT / name).read_text(encoding="utf-8-sig")) for name in FILES}
    marks["prompt"] = digest(PROMPT + repr(SCHEMA))
    marks["model"] = MODELS["anthropic"][0]
    marks["low_confidence"] = LOW_CONFIDENCE
    return marks
