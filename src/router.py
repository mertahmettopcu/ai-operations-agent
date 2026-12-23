import csv
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import make_pipeline, FeatureUnion
from sklearn.svm import LinearSVC

DATA = Path(__file__).resolve().parents[1] / "data"
LABELS = ["Order", "Price", "Complaint", "Delivery"]


def read(name, key="id"):
    with (DATA / f"{name}.csv").open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    result = {x[key]: x for x in rows}
    if len(rows) != len(result):
        raise ValueError(f"Duplicate key in {name}")
    return result


def baseline(targets=None):
    emails, train = read("emails"), read("train")
    features = FeatureUnion([
        ("words", TfidfVectorizer(ngram_range=(1, 2), stop_words="english")),
        ("chars", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))),
    ])
    model = make_pipeline(features, LinearSVC(random_state=42))
    model.fit([emails[k]["body"] for k in train], [v["label"] for v in train.values()])
    targets = emails if targets is None else targets
    return dict(zip(targets, model.predict([v["body"] for v in targets.values()])))
