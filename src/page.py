"""Builds the demo page from the saved report. Used by app.py and build_page.py."""
import csv
import json
from pathlib import Path

from .evaluation import second_batch
from .risk import flags

ROOT = Path(__file__).resolve().parents[1]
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
        shown = next((x["draft"] for x in rows if x["id"] == r["id"]), None)
        same = shown is not None and (r.get("draft") or "").replace("\r\n", "\n") == shown.replace("\r\n", "\n")
        if same and all(s not in (None, "") for s in scores):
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

    lookups, lookup_correct = [], None
    path = ROOT / "experiments" / "orders" / "results.json"
    if path.exists():
        extra = json.loads(path.read_text(encoding="utf8"))
        if extra.get("complete"):
            lookup_correct = extra["metrics"]["category"]["correct"]
            for key, row in extra["rows"].items():
                if key in run["rows"] and "draft" in row:
                    lookups.append({"id": key, "lookup": row["lookup"], "after": row["draft"],
                                    "before": run["rows"][key]["draft"], "email": run["rows"][key]["body"]})

    m = run["metrics"]
    previous = None
    path = ROOT / "experiments" / "haiku45" / "results.json"
    if path.exists():
        old = json.loads(path.read_text(encoding="utf8"))
        previous = {"id": "E263", "draft": old["rows"]["E263"]["draft"], "n": old["metrics"]["test"],
                    "correct": old["metrics"]["category"]["correct"]}

    return {
        "previous": previous,
        "live": run["live"], "source": run["source"], "rows": rows,
        "labels": m["labels"], "llm": m["category"], "svm": m["baseline"],
        "saved": m.get("saved"), "manual": m.get("manual"), "assisted": m.get("assisted"),
        "handoff": m.get("handoff"), "closer": m.get("closer"), "cost": run.get("estimated_usd"),
        "emails": run.get("emails"), "accounts": run.get("accounts"),
        "review": review, "review_ids": review_ids, "agreement": labels, "lookups": lookups, "lookupCorrect": lookup_correct, "batch2": second_batch(),
    }


def build():
    html = (ROOT / "ui" / "inbox.html").read_text(encoding="utf8")
    return html.replace("__DATA__", json.dumps(payload(), ensure_ascii=False).replace("</", "<\\/"))
