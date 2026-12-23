"""Read a CSV that may have been opened and saved again in Excel."""
import csv
from io import StringIO


def rows(path):
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1254")  # Excel on Turkish Windows
    head = text.split("\n", 1)[0]
    delimiter = ";" if head.count(";") > head.count(",") else ","
    return list(csv.DictReader(StringIO(text, newline=""), delimiter=delimiter))


def by_id(path):
    found = rows(path)
    table = {r["id"]: r for r in found}
    if len(table) != len(found):
        raise SystemExit(f"{path.name} lists the same id more than once.")
    return table
