"""Two extra paid runs, kept apart from the reviewed results.

    python experiment.py batch2 --check    free: what would be sent and roughly what it costs
    python experiment.py batch2            new emails, unchanged prompt and review rules
    python experiment.py orders            the 60 test emails again, with the order record
    python experiment.py sonnet            the 60 test emails with a larger model
    python experiment.py haiku55           the 60 test emails with a newer small model
    python experiment.py sonnet-batch2     the new emails with the larger model
    python experiment.py sonnet-orders     the order lookup run with the larger model
    python experiment.py compare           free: put the saved drafts side by side

Results go to experiments/<name>/results.json. Each answer is saved as it
arrives, so a failed run continues where it stopped.
"""
import argparse
import json
import os
import time
from html import escape
from urllib.error import URLError

from dotenv import load_dotenv

from src import frozen
from src.agent import PROMPT, Agent, validate
from src.evaluation import LOW_CONFIDENCE, metrics
from src.orders import load, lookup
from src.risk import flags
from src.router import DATA, LABELS, baseline, read
from src.tables import by_id as table

ROOT = DATA.parent
BATCH = ROOT / "study" / "batch2"
# name: model, USD per million input and output tokens, request settings
OTHER_MODELS = {
    # Sonnet 5.6 always thinks and the thinking counts toward max_tokens.
    "sonnet": ("claude-sonnet-5-6", 2.0, 10.0, dict(max_tokens=2000, effort="low")),
    # Thinking off, like the reviewed Haiku 4.5 run.
    "haiku55": ("claude-haiku-5-5", 0.1, 0.5, dict(thinking={"type": "disabled"})),
}
ORDER_NOTE = """
The payload also has order_lookup, a read-only result from the order system.
Use only the facts in its record. If its status is not "found", say what you
need in order to check, and do not state that anything was done or confirmed."""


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
    emails = set(table(BATCH / "emails.csv"))
    if set(labels) - emails:
        raise SystemExit(f"my_labels.csv has ids that are not in the batch: {sorted(set(labels) - emails)[:5]}")
    if emails - set(labels):
        raise SystemExit(f"{len(emails - set(labels))} new emails have no label yet, e.g. {sorted(emails - set(labels))[:5]}")
    return labels


def parts(name):
    """Which emails a run uses, and which other model (None is the reviewed one)."""
    if name.startswith("sonnet-"):
        return name[len("sonnet-"):], "sonnet"
    return ("test", name) if name in OTHER_MODELS else (name, None)


def inputs(name):
    if parts(name)[0] == "batch2":
        return table(BATCH / "emails.csv")
    emails = read("emails")
    return {k: emails[k] for k in read("plan")}


def fingerprint(name, emails, accounts, labels):
    """Everything a run depends on. A resumed run must match what it started with."""
    used = [frozen.current(), emails, {k: accounts[v["account"]] for k, v in emails.items()}]
    emails_from, other = parts(name)
    if emails_from == "orders":
        used += [ORDER_NOTE, load()]
    elif emails_from == "batch2":
        used += [labels, table(BATCH / "plan.csv")]
    if other:
        used += [OTHER_MODELS[other]]
    return frozen.digest(json.dumps(used, sort_keys=True))


def saved_progress(out):
    """The newest readable checkpoint, including one that could not be renamed."""
    found = []
    for path in (out, out.with_suffix(".part")):
        try:
            found.append(json.loads(path.read_text(encoding="utf8")))
        except (OSError, ValueError):
            if path.exists():
                print(f"Warning: {path.name} cannot be read.")
    if not found and (out.exists() or out.with_suffix(".part").exists()):
        raise SystemExit(f"Saved answers in {out.parent} cannot be read. Do not delete them; ask for help first.")
    return max(found, key=lambda r: len(r["rows"]), default=None)


def check(name):
    emails = inputs(name)
    emails_from, other = parts(name)
    before = saved_progress(ROOT / "experiments" / name / "results.json")
    left = len(emails) - len(before["rows"] if before else {})
    saved = json.loads((ROOT / "reports/results.json").read_text(encoding="utf8"))
    model, price = frozen.current()["model"], 1.0
    if other:
        model, price = OTHER_MODELS[other][0], OTHER_MODELS[other][1] * 1.3  # newer models count about 30% more tokens
    print(f"{name}: {left} of {len(emails)} requests still to send, model {model}")
    print(f"Rough cost: USD {saved['estimated_usd'] * price * left / 60:.2f}")
    if other == "sonnet":
        ceiling = left * OTHER_MODELS[other][3]["max_tokens"] * OTHER_MODELS[other][2] / 1_000_000
        print(f"Thinking is billed too. Even if every reply used the full limit, output would be at most USD {ceiling:.2f}.")
    unchanged = frozen.current() == json.loads((ROOT / "frozen.json").read_text(encoding="utf8"))
    print("Prompt, rules and saved results unchanged since freezing:", "yes" if unchanged else "NO")
    load_dotenv(ROOT / ".env")
    print("API key found:", "yes" if os.environ.get("ANTHROPIC_API_KEY") else "NO (put .env in the project folder)")
    if emails_from == "orders":
        records = load()
        states = [lookup(v["account"], v["body"], records)["status"] for v in emails.values()]
        print({s: states.count(s) for s in sorted(set(states))})
    elif emails_from == "batch2":
        try:
            my_labels()
            print("Your labels: complete")
        except SystemExit as missing:
            print("Your labels:", missing)


def run(name, agent=None, out=None):
    if frozen.current() != json.loads((ROOT / "frozen.json").read_text(encoding="utf8")):
        raise SystemExit("The prompt, rules or saved results changed since freezing (frozen.json).")
    out = out or ROOT / "experiments" / name / "results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    lock = out.with_suffix(".lock")
    try:
        lock.open("x").close()
    except FileExistsError:
        raise SystemExit(f"Another run seems to be active. If not, delete {lock} and try again.")
    try:
        return collect(name, agent, out)
    finally:
        lock.unlink()


def collect(name, agent, out):
    emails_from, other = parts(name)
    labels = my_labels() if emails_from == "batch2" else None
    emails, accounts = inputs(name), read("accounts", "account")
    mark = fingerprint(name, emails, accounts, labels)
    report = saved_progress(out) or dict(name=name, complete=False, inputs=mark, tokens=[0, 0], rows={}, failures=[])
    if report["inputs"] != mark:
        raise SystemExit(f"Emails, labels or records changed after this run started. Keep {out} as it is, "
                         "or move it aside and say why when you report the new one.")
    if report["complete"]:
        raise SystemExit(f"{out} is already complete. The first result is the one that counts.")
    if agent is None:
        os.environ["LLM_PROVIDER"] = "anthropic"
        agent = Agent(live=True)
        if other:
            model, into, out_of, settings = OTHER_MODELS[other]
            agent.model, agent.rates = model, (into, out_of)
            for key, value in settings.items():
                setattr(agent, key, value)
    records = load() if emails_from == "orders" else None
    if records is not None:
        agent.prompt = PROMPT + ORDER_NOTE
    spent = list(report["tokens"])

    def save():
        report.update(tokens=[a + b for a, b in zip(spent, agent.tokens)], model=agent.model)
        report["estimated_usd"] = sum(n * r for n, r in zip(report["tokens"], agent.rates)) / 1_000_000
        part = out.with_suffix(".part")
        part.write_text(json.dumps(report, indent=2), encoding="utf8")
        for attempt in range(5):
            try:
                return part.replace(out)
            except PermissionError:  # an antivirus or editor holds the file for a moment
                time.sleep(1)
        raise SystemExit(f"Could not rename {part}. Your answers are in it; close what has it open and run again.")

    save()  # fail here, before paying, if the folder cannot be written
    in_a_row = 0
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
            in_a_row += 1
            if in_a_row == 3:
                print("Three bad replies in a row, stopping so no more money is spent.")
                break
            continue
        in_a_row = 0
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
    plan = table(BATCH / "plan.csv") if parts(report["name"])[0] == "batch2" else read("plan")
    test = [dict(r, expected=plan[k]["label"]) for k, r in rows.items()]
    wrong = {r["id"] for r in test if r["category"] != r["expected"]}
    low = {r["id"] for r in test if r["confidence"] < LOW_CONFIDENCE}
    queue = low | {r["id"] for r in test if flags(r["draft"])}
    old = baseline(emails)
    for item in test:
        item["baseline"] = old[item["id"]]
    report["metrics"] = dict(
        category=metrics(test, "category"), baseline=metrics(test, "baseline"), test=len(test),
        flagged=sum(bool(flags(r["draft"])) for r in test),
        low_confidence=len(low), review_queue=len(queue), misroutes=len(wrong),
        misroutes_low_confidence=len(wrong & low), misroutes_in_queue=len(wrong & queue))
    if labels:
        report["metrics"]["matches_my_labels"] = sum(rows[k]["category"] == v for k, v in labels.items())
        report["metrics"]["my_labels_match_plan"] = sum(plan[k]["label"] == v for k, v in labels.items())
    for key in ("category", "baseline"):
        m = report["metrics"][key]
        print(f"{'model' if key == 'category' else 'baseline'}: {m['correct']}/{len(test)} routed as planned")


def compare():
    """A local page with the saved drafts of each model next to each other. No requests."""
    runs = {"Haiku 4.5": ROOT / "reports/results.json"}
    runs.update({OTHER_MODELS[n][0]: ROOT / "experiments" / n / "results.json" for n in OTHER_MODELS})
    plan, found = read("plan"), {}
    for title, path in runs.items():
        report = saved_progress(path)
        if report:
            if report.get("complete", True):
                found[title] = report
    emails = [k for k in inputs("sonnet")]
    html = ['<!DOCTYPE html><meta charset="utf-8"><title>Model comparison</title><style>body{font:15px/1.5 system-ui;'
            'max-width:1200px;margin:24px auto;padding:0 16px}div.r{display:grid;gap:12px;grid-template-columns:'
            f'repeat({len(found)},1fr)}}div.d{{border:1px solid #ccd;border-radius:8px;padding:10px}}'
            'b.f{color:#b45309}</style><h1>Same 60 emails, different models</h1><p>']
    for title, report in found.items():
        rows = [report["rows"][k] for k in emails]
        right = sum(r["category"] == plan[r["id"]]["label"] for r in rows)
        flagged = sum(bool(flags(r["draft"])) for r in rows)
        cost = report.get("estimated_usd", 0)
        line = f"{title}: {right}/{len(rows)} routed as planned, {flagged} drafts flagged by the wording rules, USD {cost:.3f}"
        print(line)
        html.append(escape(line) + "<br>")
    body = read("emails")
    for key in emails:
        html.append(f"<h3>{key} · {escape(plan[key]['label'])}</h3><p>{escape(body[key]['body'])}</p><div class=r>")
        for title, report in found.items():
            row = report["rows"][key]
            warn = "<br><b class=f>Flagged</b>" if flags(row["draft"]) else ""
            html.append(f"<div class=d><b>{escape(title)}</b> → {escape(row['category'])}<p>{escape(row['draft'])}</p>{warn}</div>")
        html.append("</div>")
    out = ROOT / "study" / "compare.html"
    out.write_text("".join(html), encoding="utf8")
    print(out)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name", choices=["batch2", "orders", *OTHER_MODELS, "sonnet-batch2", "sonnet-orders", "compare"])
    parser.add_argument("--check", action="store_true", help="free: show what would run")
    args = parser.parse_args()
    if args.name == "compare":
        compare()
    elif args.check:
        check(args.name)
    else:
        try:
            report = run(args.name)
        except (URLError, TimeoutError, ConnectionError) as error:  # HTTPError is a URLError
            raise SystemExit(f"Stopped: {error}. Answers received so far are saved; run the same command again. "
                             "(401 means the API key is wrong.)")
        if report["complete"] and not parts(args.name)[1]:
            import build_page
            build_page.main()
            print("README.md and docs/index.html now include this run.")
