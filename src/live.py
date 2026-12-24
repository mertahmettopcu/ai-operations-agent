"""Live classification of an email a visitor writes, used by the Streamlit app only.

Off unless LIVE_DEMO=1 and ANTHROPIC_API_KEY are set in the environment or in
Streamlit secrets, so a copy without them makes no API calls.
"""
import csv
import json
import os
import threading
from datetime import date

from .agent import Agent
from .risk import flags
from .router import DATA

MAX_PER_SESSION = 5
# Shared by all visitors. The counter lives in memory and restarts with the app,
# so also set a monthly spend limit in the provider console.
MAX_PER_DAY = 200
MAX_CHARS = 2000
NEW_SENDER = dict(account="NEW", company="New customer", prior_orders="0", prior_claims="0", cadence="none")
# Who a visitor can write as. Three existing accounts with different histories, plus a new one.
EXAMPLES = ("C04", "C13", "C20")


class DailyCap:
    def __init__(self, limit):
        self.limit, self.day, self.used = limit, None, 0
        self.lock = threading.Lock()

    def take(self):
        """Reserve one live call for today. Failed calls count too."""
        with self.lock:
            if self.day != date.today():
                self.day, self.used = date.today(), 0
            if self.used >= self.limit:
                return False
            self.used += 1
            return True


def _setting(name):
    value = os.getenv(name)
    if value:
        return value
    try:
        import streamlit as st
        return st.secrets.get(name)
    except Exception:
        return None


def enabled():
    return str(_setting("LIVE_DEMO")) == "1" and bool(_setting("ANTHROPIC_API_KEY"))


def senders():
    with open(DATA / "accounts.csv", encoding="utf-8-sig") as f:
        rows = {r["account"]: r for r in csv.DictReader(f)}
    return [NEW_SENDER] + [rows[a] for a in EXAMPLES]


def classify(body, sender="NEW"):
    # only the id comes from the page; the history itself is read here
    account = next((a for a in senders() if a["account"] == sender), NEW_SENDER)
    os.environ["LLM_PROVIDER"] = "anthropic"
    os.environ["ANTHROPIC_API_KEY"] = str(_setting("ANTHROPIC_API_KEY")).strip()
    agent = Agent(live=True)
    agent.attempts = 1  # a visitor is waiting, and a retry would be a second paid call
    out = agent.process(dict(body=body), account)
    return dict(category=out["category"], confidence=out["confidence"], reason=out["reason"],
                history=out["history"], draft=out["draft"], flags=flags(out["draft"]),
                account=account["account"], company=account["company"], orders=account["prior_orders"],
                claims=account["prior_claims"], cadence=account["cadence"])


def component(folder):
    """Declared here, not in app.py: Streamlit must find the calling module, and the main
    script is swapped in and out of sys.modules while other visitors' runs are going."""
    import streamlit.components.v1 as components
    return components.declare_component("inbox_demo", path=str(folder))


def why(err):
    """What went wrong, for the server log only. The provider's error text does not echo the key."""
    try:
        return f"HTTP {err.code} {json.load(err)['error']['message']}"[:300]
    except Exception:
        return f"{type(err).__name__} {getattr(err, 'code', '')}"


def handle(event, used, cap):
    """Answer one request from the page. Returns (result, calls used in this session)."""
    nonce = event.get("nonce")
    body = str(event.get("body") or "").strip()[:MAX_CHARS]

    def refuse(message):
        return dict(nonce=nonce, error=message), used

    if not enabled():
        return refuse("Live emails are switched off at the moment.")
    if not body:
        return refuse("Write a message first.")
    if used >= MAX_PER_SESSION:
        return refuse("You have used all live emails for this visit.")
    if not cap.take():
        return refuse("The demo has reached today's limit for live emails. Please try the saved ones.")
    used += 1  # counted before the call, so a failed call counts too
    try:
        return dict(classify(body, event.get("sender")), nonce=nonce, body=body), used
    except (Exception, SystemExit) as err:
        print("Live email failed:", why(err), flush=True)
        return refuse("The model could not answer this one. Please try again.")
