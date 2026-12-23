"""Write the static demo page served by GitHub Pages: python build_page.py"""
from src.page import ROOT, build

(ROOT / "docs" / "index.html").write_text(build(), encoding="utf8")
