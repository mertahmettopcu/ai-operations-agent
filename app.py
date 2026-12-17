"""Streamlit host for the inbox demo. The interface itself lives in ui/inbox.html."""
import csv
import json
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from src.risk import flags

ROOT = Path(__file__).parent
REPORTS = ROOT / "reports"
DATA = ROOT / "data"


def read_csv(path):
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def payload():
    run = json.loads((REPORTS / "results.json").read_text(encoding="utf8"))
    accounts = {r["account"]: r for r in read_csv(DATA / "accounts.csv")}
    rows = []
    for row in run["rows"].values():
        if "expected" not in row:
            continue
        acct = accounts.get(row["account"], {})
        rows.append({k: row.get(k) for k in (
            "id", "account", "company", "body", "category", "confidence", "reason",
            "history", "draft", "expected", "baseline", "style")} | {
            "orders": acct.get("prior_orders"), "claims": acct.get("prior_claims"),
            "cadence": acct.get("cadence"), "flags": flags(row.get("draft"))})

    review, review_ids = [], []
    for r in read_csv(REPORTS / "human_review.csv"):
        scores = [r.get(k) for k in ("intent_1_5", "grounding_1_5", "clarity_1_5", "next_step_1_5")]
        if all(s not in (None, "") for s in scores):
            review.append([int(float(s)) for s in scores])
            review_ids.append(r["id"])

    mine = {r["id"]: r.get("my_label", "") for r in read_csv(DATA / "my_labels.csv")}
    plan = {r["id"]: r["label"] for r in read_csv(DATA / "plan.csv")}
    labels = None
    if mine and all(mine.get(i) for i in plan):
        by_id = {r["id"]: r for r in rows}
        n = len(plan)
        po = sum(mine[i] == plan[i] for i in plan) / n
        pe = sum(sum(mine[i] == l for i in plan) * sum(plan[i] == l for i in plan)
                 for l in set(plan.values())) / n ** 2
        labels = {
            "kappa": round((po - pe) / (1 - pe), 2) if pe < 1 else 1.0,
            "plan": sum(mine[i] == plan[i] for i in plan),
            "llm": sum(by_id[i]["category"] == mine[i] for i in plan if i in by_id),
            "n": len(plan),
        }

    m = run["metrics"]
    return {
        "live": run["live"], "source": run["source"], "rows": rows,
        "labels": m["labels"], "llm": m["category"], "svm": m["baseline"],
        "saved": m.get("saved"), "manual": m.get("manual"), "assisted": m.get("assisted"),
        "handoff": m.get("handoff"), "cost": run.get("estimated_usd"),
        "emails": run.get("emails"), "accounts": run.get("accounts"),
        "review": review, "review_ids": review_ids, "agreement": labels,
    }


st.set_page_config(page_title="AI Operations Agent", page_icon="📨", layout="wide",
                   initial_sidebar_state="collapsed")
st.markdown("""<style>
#MainMenu, header, footer {visibility: hidden;}
.block-container {padding: 0.6rem 0.8rem 0 0.8rem; max-width: 100%;}
</style>""", unsafe_allow_html=True)

data = payload()
html = (ROOT / "ui" / "inbox.html").read_text(encoding="utf8")
html = html.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
components.html(html, height=900, scrolling=False)
