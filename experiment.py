"""Two extra paid runs, kept apart from the reviewed results.

    python experiment.py batch2 --check    free: what would be sent and roughly what it costs
    python experiment.py batch2            new emails, unchanged prompt and review rules
    python experiment.py orders            the 60 test emails again, with the order record

Results go to experiments/<name>/results.json. Each answer is saved as it
arrives, so a failed run continues where it stopped.
"""
import argparse
import csv
import json
import os

from src import frozen
from src.agent import PROMPT, Agent, validate
from src.evaluation import LOW_CONFIDENCE, metrics
from src.orders import load, lookup
from src.risk import flags
from src.router import DATA, LABELS, baseline, read

ROOT = DATA.parent
BATCH = ROOT / "study" / "batch2"
ORDER_NOTE = """
The payload also has order_lookup, a read-only result from the order system.
Use only the facts in its record. If its status is not "found", say what you
need in order to check, and do not state that anything was done or confirmed."""


def table(path):
    with path.open(encoding="utf-8-sig") as f:
        text = f.read().splitlines()
    delimiter = ";" if text[0].count(";") > text[0].count(",") else ","
    return {r["id"]: r for r in csv.DictReader(text, delimiter=delimiter)}


def my_labels():
    path = BATCH / "my_labels.csv"
    if not path.exists():
        raise SystemExit(f"Label the new emails first (study/label.html), then save the file as {path}")
    short = {"o": "Order", "p": "Price", "c": "Complaint", "d": "Delivery"}
    labels = {}
    for key, row in table(path).items():
        value = (row.get("my_label") or "").strip()
        value = short.get(value.lower(), value.capitalize())
        if value in LABELS:
            labels[key] = value
    missing = set(table(BATCH / "emails.csv")) - set(labels)
    if missing:
        raise SystemExit(f"{len(missing)} new emails have no label yet, e.g. {sorted(missing)[:5]}")
    return labels


def inputs(name):
    if name == "batch2":
        return table(BATCH / "emails.csv")
    emails = read("emails")
    return {k: emails[k] for k in read("plan")}


def check(name):
    emails = inputs(name)
    saved = json.loads((ROOT / "reports/results.json").read_text(encoding="utf8"))
    print(f"{name}: {len(emails)} requests to {frozen.current()['model']}")
    print(f"Rough cost: USD {saved['estimated_usd'] * len(emails) / 60:.2f} (the reviewed 60-email run)")
    unchanged = frozen.current() == json.loads((ROOT / "frozen.json").read_text(encoding="utf8"))
    print("Prompt, rules and saved results unchanged since freezing:", "yes" if unchanged else "NO")
    if name == "orders":
        records = load()
        states = [lookup(v["account"], v["body"], records)["status"] for v in emails.values()]
        print({s: states.count(s) for s in sorted(set(states))})


def run(name, agent=None, out=None):
    if frozen.current() != json.loads((ROOT / "frozen.json").read_text(encoding="utf8")):
        raise SystemExit("The prompt, rules or saved results changed since freezing (frozen.json).")
    labels = my_labels() if name == "batch2" else None
    emails, accounts = inputs(name), read("accounts", "account")
    out = out or ROOT / "experiments" / name / "results.json"
    report = dict(name=name, complete=False, tokens=[0, 0], rows={}, failures=[])
    if out.exists():
        report = json.loads(out.read_text(encoding="utf8"))
        if report["complete"]:
            raise SystemExit(f"{out} is already complete. The first result is the one that counts.")
    if agent is None:
        os.environ["LLM_PROVIDER"] = "anthropic"
        agent = Agent(live=True)
    records = load() if name == "orders" else None
    if records is not None:
        agent.prompt = PROMPT + ORDER_NOTE
    spent = list(report["tokens"])

    def save():
        report.update(tokens=[a + b for a, b in zip(spent, agent.tokens)], model=agent.model)
        report["estimated_usd"] = sum(n * r for n, r in zip(report["tokens"], agent.rates)) / 1_000_000
        out.parent.mkdir(parents=True, exist_ok=True)
        part = out.with_suffix(".part")
        part.write_text(json.dumps(report, indent=2), encoding="utf8")
        part.replace(out)

    for key, email in emails.items():
        if key in report["rows"]:
            continue
        account = accounts[email["account"]]
        payload = {"email": email["body"], "account": account}
        if records is not None:
            payload["order_lookup"] = lookup(email["account"], email["body"], records)
        try:
            result = validate(agent._request(json.dumps(payload)))
        except (ValueError, KeyError, StopIteration) as error:
            report["failures"].append(dict(id=key, error=str(error)[:200]))
            save()
            print(key, "failed; run the same command again to retry")
            continue
        row = dict(result, id=key, body=email["body"], account=email["account"], company=account["company"])
        if records is not None:
            row["lookup"] = payload["order_lookup"]
        report["rows"][key] = row
        save()
        print(f"{len(report['rows'])}/{len(emails)}", flush=True)

    if len(report["rows"]) == len(emails):
        report["complete"] = True
        summarise(report, emails, labels)
        save()
    print(f"Estimated API cost so far: USD {report['estimated_usd']:.4f}. Saved in {out}")
    return report


def summarise(report, emails, labels):
    rows = report["rows"]
    plan = table(BATCH / "plan.csv") if report["name"] == "batch2" else read("plan")
    test = [dict(r, expected=plan[k]["label"]) for k, r in rows.items()]
    old = baseline(emails)
    for item in test:
        item["baseline"] = old[item["id"]]
    report["metrics"] = dict(
        category=metrics(test, "category"), baseline=metrics(test, "baseline"), test=len(test),
        flagged=sum(bool(flags(r["draft"])) for r in test),
        low_confidence=sum(r["confidence"] < LOW_CONFIDENCE for r in test))
    if labels:
        report["metrics"]["matches_my_labels"] = sum(rows[k]["category"] == v for k, v in labels.items())
        report["metrics"]["my_labels_match_plan"] = sum(plan[k]["label"] == v for k, v in labels.items())
    for key in ("category", "baseline"):
        m = report["metrics"][key]
        print(f"{'model' if key == 'category' else 'baseline'}: {m['correct']}/{len(test)} routed as planned")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name", choices=["batch2", "orders"])
    parser.add_argument("--check", action="store_true", help="free: show what would run")
    args = parser.parse_args()
    check(args.name) if args.check else run(args.name)
