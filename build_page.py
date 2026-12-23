"""Refresh the static demo page and the README from the saved results: python build_page.py"""
import json

from src.evaluation import readme
from src.page import ROOT, build


def main():
    (ROOT / "docs" / "index.html").write_text(build(), encoding="utf8")
    report = json.loads((ROOT / "reports" / "results.json").read_text(encoding="utf8"))
    (ROOT / "README.md").write_text(readme(report), encoding="utf8")


if __name__ == "__main__":
    main()
