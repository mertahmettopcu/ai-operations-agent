import csv
import json
import platform
from pathlib import Path
from uuid import uuid4
from tempfile import TemporaryDirectory

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import confusion_matrix

from .risk import flags
from .router import DATA, LABELS

ROOT = DATA.parent
MANUAL = dict(triage=30, lookup=60, writing=90)
ASSISTED = dict(route_check=15, history_check=20, editing=45, waiting=5)
HANDOFF = 60
CLOSER = 60
LOW_CONFIDENCE = 0.8
SAMPLE = ("E241", "E242", "E243", "E244", "E245", "E247", "E252", "E275", "E278", "E299")


def metrics(test, field):
    matrix = confusion_matrix([x["expected"] for x in test], [x[field] for x in test],
                              labels=LABELS)
    good = int(matrix.trace())
    return dict(correct=good, accuracy=good / len(test), matrix=matrix.tolist(),
                misses=[x["id"] for x in test if x["expected"] != x[field]])


def chart(report, path):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), layout="constrained")
    for ax, field in zip(axes, ("category", "baseline")):
        matrix = report["metrics"][field]["matrix"]
        ax.imshow(matrix, cmap="Blues", vmin=0, vmax=max(map(sum, matrix)))
        for i, row in enumerate(matrix):
            for j, n in enumerate(row):
                if i != j and n:
                    ax.add_patch(plt.Rectangle((j-.5, i-.5), 1, 1, color="#ffe1cf"))
                ax.text(j, i, str(n), ha="center", va="center", fontsize=13,
                        color="white" if i == j and n >= 9 else "#112b45")
        ax.set_xticks(range(len(LABELS)), LABELS)
        ax.set_yticks(range(len(LABELS)), LABELS)
        ax.set_xlabel("Predicted queue")
        ax.spines[:].set_visible(False)
    axes[0].set_ylabel("Assigned intent")
    axes[0].set_title("Live LLM" if report["live"] else "LLM fixtures · provisional")
    axes[1].set_title("SVM baseline")
    fig.suptitle(report["source"], fontsize=11, weight="bold")
    fig.savefig(path, dpi=155)
    plt.close(fig)


def review(report, path):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "source", "email", "history", "draft", "intent_1_5",
                    "grounding_1_5", "clarity_1_5", "next_step_1_5", "notes"])
        for k in SAMPLE:
            x = report["rows"][k]
            w.writerow([k, report["source"], x["body"], x["history"], x["draft"]] + [""] * 5)


def details(report, test):
    lines = ["# Routing errors", report["source"]]
    for field, name in (("category", "LLM"), ("baseline", "SVM")):
        lines.append("## " + name)
        errors = [x for x in test if x["expected"] != x[field]]
        if not errors:
            lines.append("No mismatches in this run.")
        for x in errors:
            lines.extend([f"### {x['id']} · {x['style']}", x["body"],
                          f"Assigned {x['expected']}. Predicted {x[field]}."])
            if field == "category":
                lines.append(x["reason"])
    return "\n\n".join(lines)


def second_batch():
    """Metrics of the second batch, only once that run is complete."""
    path = ROOT / "experiments" / "batch2" / "results.json"
    if path.exists():
        saved = json.loads(path.read_text(encoding="utf8"))
        if saved.get("complete"):
            return saved["metrics"]


def batch_line():
    intro = ("- **A second synthetic batch.** [60 new emails](study/batch2/emails.csv), written by a different AI "
             "from the category definitions alone, with queues [assigned before writing](study/batch2/plan.csv). "
             "The prompt, review rules and threshold are fingerprinted in [frozen.json](frozen.json). ")
    m = second_batch()
    if not m:
        return intro + "`python experiment.py batch2` runs them once, after their labels have been checked without seeing the assigned queues."
    n = m["test"]
    return intro + (f"**Run once, after the model was chosen:** the model routed {m['category']['correct']}/{n} as assigned and the baseline "
                    f"{m['baseline']['correct']}/{n}. Claude Haiku, a smaller model from the same family, labelled them and I reviewed each label, both without seeing the assigned queues; the reviewed labels matched the assigned queues on "
                    f"{m['my_labels_match_plan']}/{n}. " + (
                        f"Of {m['misroutes']} misrouted emails, {m['misroutes_low_confidence']} fell below the confidence "
                        f"threshold and {m['misroutes_in_queue']} reached the review queue, which held {m['review_queue']} emails."
                        if m["misroutes"] else f"The review checks held {m['review_queue']} emails for a person."))


def readme(report):
    m = report["metrics"]
    llm, svm = m["category"], m["baseline"]
    n = m["test"]
    status = ("Live results cover only the synthetic test set." if report["live"] else
              "The same AI author wrote the emails and the cached answers. "
              "The chart and error list show cached examples. They do not reproduce the reviewed live run.")
    table = [f"**LLM results are {report['source']}.**" if not report["live"]
             else f"**{report['source']}.**", "", status, "",
             "| Routing measure | LLM " + ("live" if report["live"] else "replay") + " | SVM baseline |",
             "|---|---:|---:|",
             f"| Accuracy | {llm['accuracy']:.1%} | {svm['accuracy']:.1%} |",
             f"| Correct | {llm['correct']}/{n} | {svm['correct']}/{n} |"]
    for i, label in enumerate(LABELS):
        a, b = llm["matrix"][i], svm["matrix"][i]
        table.append(f"| {label} | {a[i]}/{sum(a)} | {b[i]}/{sum(b)} |")
    if report["live"]:
        table.extend(["", f"Estimated API cost for this run was USD {report['estimated_usd']:.6f}."])
    if not report["live"]:
        table = [f"Offline fixtures are {report['source']}.", "", status]
    text = (ROOT / "src/readme.md.in").read_text(encoding="utf8")
    return text.format(table="\n".join(table), **m, **{k: report[k] for k in
                       ("training_size", "accounts", "emails")}, sample=len(SAMPLE), batch2=batch_line())


def publish(report):
    test = [x for x in report["rows"].values() if "expected" in x]
    m = report["metrics"] = {field: metrics(test, field) for field in ("category", "baseline")}
    closer = sum(x["confidence"] < LOW_CONFIDENCE or bool(flags(x["draft"])) for x in test)
    m.update(closer=CLOSER, closer_count=closer, test=len(test), python=platform.python_version(), labels=LABELS,
             manual=MANUAL, assisted=ASSISTED, handoff=HANDOFF,
             saved=round(sum(MANUAL.values()) - sum(ASSISTED.values()) -
                         HANDOFF * len(m["category"]["misses"]) / len(test) -
                         CLOSER * closer / len(test), 2))
    target = ROOT if report["live"] else ROOT / "offline"
    with TemporaryDirectory(dir=ROOT) as folder:
        stage = Path(folder)
        out = stage / "reports"
        out.mkdir()
        chart(report, out / "routing.png")
        review(report, out / "human_review.csv")
        (out / "errors.md").write_text(details(report, test), encoding="utf8")
        (out / "results.json").write_text(json.dumps(report, indent=2), encoding="utf8")
        (stage / "README.md").write_text(readme(report), encoding="utf8")
        (target / "reports").mkdir(parents=True, exist_ok=True)
        current = target / "reports/human_review.csv"
        if current.exists() and current.read_bytes() != (out / current.name).read_bytes():
            (out / current.name).rename(out / f"review_new_{uuid4().hex}.csv")
        for file in [*out.iterdir(), stage / "README.md"]:
            file.replace(target / file.relative_to(stage))
