"""Compare your manual labels with the assignment plan and the LLM predictions.

Usage (from the project's inbox folder):
    python compare_labels.py

Reads data/my_labels.csv, data/plan.csv and reports/results.json.
Writes reports/label_agreement.md.
"""
import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent
LABELS = ["Order", "Price", "Complaint", "Delivery"]
ALIASES = {"o": "Order", "p": "Price", "c": "Complaint", "d": "Delivery"}


def norm(value):
    value = (value or "").strip()
    if not value:
        return ""
    value = ALIASES.get(value.lower(), value.capitalize())
    if value not in LABELS:
        raise SystemExit(f"Unknown label: {value!r}. Use Order, Price, Complaint or Delivery.")
    return value


def rows(path):
    # Accepts comma or semicolon (Turkish Excel saves CSV with ';').
    text = Path(path).read_text(encoding="utf-8-sig")
    delim = ";" if text.splitlines()[0].count(";") > text.splitlines()[0].count(",") else ","
    return list(csv.DictReader(text.splitlines(), delimiter=delim))


def read_csv(path, key):
    return {r["id"]: norm(r[key]) for r in rows(path)}


mine = read_csv(ROOT / "data/my_labels.csv", "my_label")
plan = read_csv(ROOT / "data/plan.csv", "label")
results = json.loads((ROOT / "reports/results.json").read_text(encoding="utf-8"))
llm = {i: results["rows"][i]["category"] for i in plan if i in results["rows"]}

missing = [i for i in plan if not mine.get(i)]
if missing:
    raise SystemExit(f"{len(missing)} emails have no label yet, e.g. {missing[:5]}")


def acc(a, b):
    hits = sum(a[i] == b[i] for i in plan)
    return hits, f"{hits / len(plan):.1%}"


def kappa(a, b):
    n = len(plan)
    po = sum(a[i] == b[i] for i in plan) / n
    ca, cb = Counter(a[i] for i in plan), Counter(b[i] for i in plan)
    pe = sum(ca[l] * cb[l] for l in LABELS) / n ** 2
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


h_p, a_p = acc(mine, plan)
h_l, a_l = acc(llm, mine)
h_lp, a_lp = acc(llm, plan)
source = results.get("source", "unknown")
disagree = [i for i in plan if mine[i] != plan[i]]

lines = [
    "# Label agreement",
    "",
    f"LLM source: {source}",
    "",
    "| Comparison | Match | Rate |",
    "|---|---:|---:|",
    f"| My labels vs assignment plan | {h_p}/60 | {a_p} (kappa {kappa(mine, plan):.2f}) |",
    f"| LLM vs my labels | {h_l}/60 | {a_l} |",
    f"| LLM vs assignment plan | {h_lp}/60 | {a_lp} |",
    "",
    "## Where I disagreed with the plan",
    "",
    "| ID | Email | Plan | Mine | LLM |",
    "|---|---|---|---|---|",
]
bodies = {r["id"]: r["email"] for r in rows(ROOT / "data/my_labels.csv")}
for i in disagree:
    lines.append(f"| {i} | {bodies[i].replace('|', '/')} | {plan[i]} | {mine[i]} | {llm[i]} |")

out = ROOT / "reports/label_agreement.md"
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines[4:9]))
print(f"\nWrote {out}")
