"""Helpers: PDF export, report quality checks, and price-change history."""
from __future__ import annotations

import io
import json
import re
from datetime import datetime
from pathlib import Path

import markdown
from xhtml2pdf import pisa

REQUIRED_SECTIONS = [
    ("Key Competitors", r"^##\s*1?\.?\s*Key Competitors"),
    ("Customer Complaints", r"^##\s*2?\.?\s*What Customers Complain"),
    ("Market Gap", r"^##\s*3?\.?\s*Market Gap"),
    ("Recommended Positioning", r"^##\s*4?\.?\s*Recommended Positioning"),
    ("30-Day Launch Plan", r"^##\s*5?\.?\s*30-Day Launch Plan"),
    ("Sources", r"^##\s*Sources"),
]

URL_RE = re.compile(r"https?://[^\s)\]>\"']+")

PDF_CSS = """
@page { size: A4; margin: 1.8cm; }
body { font-family: Helvetica; font-size: 10.5pt; color: #1f2933; line-height: 1.45; }
h1 { font-size: 20pt; color: #0b4f6c; margin-bottom: 4pt; }
h2 { font-size: 14pt; color: #0b4f6c; border-bottom: 1px solid #c9d6df; padding-bottom: 2pt; margin-top: 14pt; }
h3 { font-size: 12pt; }
table { width: 100%; margin: 6pt 0; }
th { background: #e6f0f5; font-weight: bold; }
th, td { border: 1px solid #c9d6df; padding: 4pt; font-size: 9pt; vertical-align: top; }
a { color: #0b6e99; }
code { font-family: Courier; }
"""


def clean_report(text: str) -> str:
    """Strip a stray ```markdown fence if the model wrapped the report in one."""
    t = text.strip()
    m = re.match(r"^```(?:markdown|md)?\s*\n(.*)\n```$", t, re.S)
    return m.group(1).strip() if m else t


def _linkify(md_text: str) -> str:
    """Turn bare URLs into Markdown links so they are clickable in HTML/PDF."""
    return re.sub(r"(?<![(<\[])(https?://[^\s)\]>]+)", r"<\1>", md_text)


def markdown_to_pdf(md_text: str) -> bytes:
    html_body = markdown.markdown(_linkify(md_text), extensions=["tables", "sane_lists"])
    html = f"<html><head><meta charset='utf-8'><style>{PDF_CSS}</style></head><body>{html_body}</body></html>"
    buf = io.BytesIO()
    result = pisa.CreatePDF(html, dest=buf, encoding="utf-8")
    if result.err:
        raise RuntimeError("PDF generation failed")
    return buf.getvalue()


def check_report(md_text: str, research: dict | None) -> list[tuple[str, bool, str]]:
    """Return (check, passed, detail) rows for the assignment checklist."""
    rows: list[tuple[str, bool, str]] = []
    missing = [name for name, pat in REQUIRED_SECTIONS if not re.search(pat, md_text, re.M | re.I)]
    rows.append(("All 6 report sections present", not missing,
                 "missing: " + ", ".join(missing) if missing else "ok"))

    urls = set(URL_RE.findall(md_text))
    rows.append(("Report cites source URLs", len(urls) >= 3, f"{len(urls)} unique URLs"))

    if research:
        comps = research.get("competitors", [])
        good = [c for c in comps
                if c.get("sources") and c.get("price") and "not listed" not in c["price"].lower()]
        rows.append(("3+ competitors with price and source", len(good) >= 3,
                     f"{len(good)} of {len(comps)} competitors have a price and a source"))
    return rows


# --------------------------------------------------------------------------- #
# History (stretch goal: re-run and highlight price changes)
# --------------------------------------------------------------------------- #
def _slug(*parts: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", " ".join(parts).lower()).strip("-")[:80]


def save_history(history_dir: Path, idea: str, city: str, research: dict) -> Path:
    history_dir.mkdir(parents=True, exist_ok=True)
    path = history_dir / f"{_slug(idea, city)}.json"
    runs = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    runs.append({"timestamp": datetime.now().isoformat(timespec="seconds"), "research": research})
    path.write_text(json.dumps(runs, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def price_changes(history_dir: Path, idea: str, city: str) -> list[dict]:
    """Compare the last two saved runs for this idea+city."""
    path = history_dir / f"{_slug(idea, city)}.json"
    if not path.exists():
        return []
    runs = json.loads(path.read_text(encoding="utf-8"))
    if len(runs) < 2:
        return []
    prev, cur = runs[-2], runs[-1]
    old = {c["name"].lower(): c for c in prev["research"].get("competitors", [])}
    changes = []
    for c in cur["research"].get("competitors", []):
        o = old.get(c["name"].lower())
        if o is None:
            changes.append({"competitor": c["name"], "before": "(new)", "now": c["price"]})
        elif o.get("price") != c.get("price"):
            changes.append({"competitor": c["name"], "before": o.get("price"), "now": c["price"]})
    return changes
