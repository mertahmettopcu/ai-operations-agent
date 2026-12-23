"""Read-only order lookup over data/orders.csv (synthetic records).

The lookup is plain code, not a model decision: it takes the reference an email
names and returns that customer's record, or says why there is none.
"""
import csv
import re

from .router import DATA

# A number counts only when a word says what it is. "80 anyway" is a quantity.
REFERENCE = re.compile(r"\b(?:po|order|invoice|invocie|consignment)\s*(?:no\.?|number|ref\.?)?\s*#?\s*(\d{2,6})\b", re.I)


def load(path=DATA / "orders.csv"):
    with path.open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def references(body):
    return sorted(set(REFERENCE.findall(body)))


def lookup(account, body, records):
    refs = references(body)
    if not refs:
        return {"status": "no_reference"}
    hits = [r for r in records if r["account"] == account and r["reference"] in refs]
    if not hits:
        return {"status": "not_found", "references": refs}
    if len(hits) > 1 or len(refs) > 1:
        return {"status": "ambiguous", "references": refs}
    record = {k: v for k, v in hits[0].items() if k != "account"}
    return {"status": "found", "record": record}
