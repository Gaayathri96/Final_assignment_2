from __future__ import annotations

from pathlib import Path

import pytest

import report_utils as ru
from tests.conftest import SAMPLE_REPORT, make_research


def test_clean_report_strips_markdown_fence() -> None:
    assert ru.clean_report("```markdown\n# Hi\n```") == "# Hi"
    assert ru.clean_report("  # Hi  ") == "# Hi"


def test_markdown_to_pdf_produces_pdf() -> None:
    pdf = ru.markdown_to_pdf(SAMPLE_REPORT)
    assert pdf.startswith(b"%PDF-")
    assert len(pdf) > 1000


def test_markdown_to_pdf_raises_on_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ru.pisa, "CreatePDF", lambda *a, **k: type("R", (), {"err": 1})())
    with pytest.raises(RuntimeError):
        ru.markdown_to_pdf("# x")


def test_linkify_wraps_bare_urls_only() -> None:
    out = ru._linkify("see https://a.com and [x](https://b.com)")
    assert "<https://a.com>" in out
    assert "(https://b.com)" in out


def test_check_report_passes_on_complete_report() -> None:
    rows = ru.check_report(SAMPLE_REPORT, make_research().model_dump())
    assert len(rows) == 3
    assert all(ok for _, ok, _ in rows), rows


def test_check_report_flags_missing_sections_and_prices() -> None:
    research = make_research(["Rs 100", "Not listed", "Not listed"]).model_dump()
    rows = {name: (ok, detail) for name, ok, detail in ru.check_report("# Title\n## Market Gap\n", research)}
    assert rows["All 6 report sections present"][0] is False
    assert "Sources" in rows["All 6 report sections present"][1]
    assert rows["Report cites source URLs"][0] is False
    assert rows["3+ competitors with price and source"][0] is False


def test_check_report_without_research() -> None:
    assert len(ru.check_report(SAMPLE_REPORT, None)) == 2


def test_price_history_detects_changes(tmp_path: Path) -> None:
    assert ru.price_changes(tmp_path, "Idea", "City") == []
    ru.save_history(tmp_path, "Idea", "City", make_research().model_dump())
    assert ru.price_changes(tmp_path, "Idea", "City") == []  # only one run so far

    second = make_research(["Rs 180", "Rs 170", "Rs 240", "Rs 99"]).model_dump()
    ru.save_history(tmp_path, "Idea", "City", second)
    changes = ru.price_changes(tmp_path, "Idea", "City")
    assert {"competitor": "MilletMan", "before": "Rs 150", "now": "Rs 170"} in changes
    assert {"competitor": "Extra1", "before": "(new)", "now": "Rs 99"} in changes
    assert len(changes) == 2


def test_slug_is_filesystem_safe() -> None:
    assert ru._slug("Millet Boxes!", "Coimbatore") == "millet-boxes-coimbatore"
