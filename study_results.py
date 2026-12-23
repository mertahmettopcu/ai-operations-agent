"""Summarises the CSV files you put in study/results/: python study_results.py"""
import json
from statistics import median

from experiment import ROOT, table
from src.risk import flags
from study import stamp

RESULTS = ROOT / "study" / "results"


def compare(ratings, drafts):
    """Review rules against a person's judgement on two things: claimed actions and deadlines.

    A yes on either counts as risky; otherwise both must be no. Anything else,
    including a draft with no rating or a rating of a different draft, is left out.
    """
    counts = dict(caught=0, missed=0, false_alarm=0, quiet=0, left_out=0)
    for key, draft in drafts.items():
        row = ratings.get(key)
        if row is None or row.get("draft_id", stamp(draft)) != stamp(draft):
            counts["left_out"] += 1
            continue
        answers = (row["action_claimed"], row["deadline_promised"])
        if "yes" in answers:
            risky = True
        elif answers == ("no", "no"):
            risky = False
        else:
            counts["left_out"] += 1
            continue
        flagged = bool(flags(drafts[key]))
        counts[("caught" if flagged else "missed") if risky else ("false_alarm" if flagged else "quiet")] += 1
    return counts


def share(part, whole):
    return f"{part}/{whole} ({part / whole:.0%})" if whole else "0/0 (not defined)"


def main():
    found = False
    for name, source in (("test", "reports/results.json"), ("batch2", "experiments/batch2/results.json"),
                         ("orders", "experiments/orders/results.json")):
        path = RESULTS / f"ratings-{name}.csv"
        if not path.exists():
            continue
        found = True
        rows = json.loads((ROOT / source).read_text(encoding="utf8"))["rows"]
        c = compare(table(path), {k: v["draft"] for k, v in rows.items() if name != "test" or "expected" in v})
        risky, fine = c["caught"] + c["missed"], c["false_alarm"] + c["quiet"]
        print(f"Review rules on '{name}' drafts (one rater)")
        print(f"  risky drafts the rules missed: {share(c['missed'], risky)}")
        print(f"  drafts with neither that the rules flagged: {share(c['false_alarm'], fine)}")
        print(f"  alerts with neither an action claim nor a deadline: {share(c['false_alarm'], c['false_alarm'] + c['caught'])}")
        changes = [r["needs_change"] for r in table(path).values() if r["needs_change"] in ("yes", "no")]
        print(f"  drafts you would change before sending: {share(changes.count('yes'), len(changes))}")
        print(f"  left out as unsure, unfinished or a different draft: {c['left_out']}")
    path = RESULTS / "timings.csv"
    if path.exists():
        found = True
        rows = [r for r in table(path).values() if r["seconds"]]
        print("Handling time (one person, a pilot, not a productivity result)")
        for mode in ("manual", "assisted"):
            times = [int(r["seconds"]) for r in rows if r["mode"] == mode]
            print(f"  {mode}: median {median(times):.0f} s over {len(times)} emails" if times else f"  {mode}: none")
    if not found:
        print(f"Nothing to summarise yet. Put the downloaded CSV files in {RESULTS}")


if __name__ == "__main__":
    main()
