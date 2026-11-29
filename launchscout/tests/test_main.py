from __future__ import annotations

from pathlib import Path

import pytest

import main
from tests.conftest import FakeCrew


def test_cli_writes_markdown_and_pdf(tmp_output: Path, fake_keys: None, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeCrew()
    monkeypatch.setattr(main, "build_crew", lambda hierarchical=False: fake)
    monkeypatch.setattr(main, "REPORT_PATH", tmp_output / "report.md")
    main.main(["--idea", "Millet boxes", "--city", "Coimbatore", "--target", "Office workers"])

    assert (tmp_output / "report.md").read_text(encoding="utf-8").startswith("# Competitor Report")
    assert (tmp_output / "report.pdf").read_bytes().startswith(b"%PDF-")
    assert fake.inputs is not None
    assert fake.inputs["city"] == "Coimbatore"
    assert fake.inputs["known_competitors"] == "none given"


def test_cli_prefers_file_written_by_report_writer(tmp_output: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    report = tmp_output / "report.md"
    report.write_text("```markdown\n# From FileWriterTool\n```", encoding="utf-8")
    monkeypatch.setattr(main, "build_crew", lambda hierarchical=False: FakeCrew())
    monkeypatch.setattr(main, "REPORT_PATH", report)
    md, _ = main.run(main.parse_args(["--idea", "x", "--city", "y", "--target", "z", "--hierarchical"]))
    assert md.read_text(encoding="utf-8") == "# From FileWriterTool"


def test_cli_requires_form_fields() -> None:
    with pytest.raises(SystemExit):
        main.parse_args(["--idea", "only idea"])


def test_cli_stops_on_bad_keys(fake_keys: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SERPER_API_KEY", "dummy-serper-key-replace-me")
    with pytest.raises(SystemExit):
        main.main(["--idea", "x", "--city", "y", "--target", "z"])
