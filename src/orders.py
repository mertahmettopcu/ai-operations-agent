"""Read-only order lookup over data/orders.csv (synthetic records).

The lookup is plain code, not a model decision: it takes the reference an email
names and returns that customer's record, or says why there is none.
"""
import re

from .router import DATA
from .tables import rows

# A number counts only when a word says what it is. "80 anyway" is a quantity.
REFERENCE = re.compile(r"\b(?:po|order|invoice|invocie|consignment)\s*(?:no\.?|number|ref\.?)?\s*#?\s*(\d{2,6})\b", re.I)


FIELDS = ("reference", "type", "status", "item", "quantity", "total_gbp", "date")


def load(path=DATA / "orders.csv"):
    return rows(path)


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
    record = {k: hits[0][k] for k in FIELDS}
    return {"status": "found", "record": record}
