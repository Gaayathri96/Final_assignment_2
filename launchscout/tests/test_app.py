"""Streamlit UI tests with a fake crew (no network)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from streamlit.testing.v1 import AppTest

import crew
from tests.conftest import ROOT, FakeCrew

APP = str(ROOT / "app.py")


def _fill(at: AppTest, idea: str = "Millet boxes", city: str = "Coimbatore", target: str = "Office workers") -> None:
    inputs = {t.label: t for t in at.text_input}
    inputs["Business idea *"].input(idea)
    inputs["City *"].input(city)
    inputs["Target customer *"].input(target)


@pytest.fixture
def patched(tmp_output: Path, fake_keys: None, monkeypatch: pytest.MonkeyPatch) -> dict:
    state: dict = {"fail": False}

    def fake_build(hierarchical: bool = False, step_callback: Any = None, task_callback: Any = None) -> FakeCrew:
        return FakeCrew(step_callback, task_callback, fail=state["fail"])

    monkeypatch.setattr(crew, "build_crew", fake_build)
    return state


def test_form_renders(fake_keys: None) -> None:
    at = AppTest.from_file(APP).run(timeout=60)
    assert not at.exception
    assert {"Business idea *", "City *", "Target customer *"} <= {t.label for t in at.text_input}


def test_validation_requires_fields(patched: dict) -> None:
    at = AppTest.from_file(APP).run(timeout=60)
    at.button[0].click().run(timeout=60)
    assert any("Please fill in" in e.value for e in at.error)


def test_missing_keys_reported(patched: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    at = AppTest.from_file(APP).run(timeout=60)
    monkeypatch.setenv("SERPER_API_KEY", "")
    _fill(at)
    at.button[0].click().run(timeout=60)
    assert any("SERPER_API_KEY" in e.value for e in at.error)


def test_full_run_shows_progress_report_and_checks(patched: dict, tmp_output: Path) -> None:
    at = AppTest.from_file(APP).run(timeout=60)
    _fill(at)
    at.button[0].click().run(timeout=120)

    assert not at.exception
    assert not at.error
    labels = [s.label for s in at.status]
    assert len(labels) == 4 and all("done" in label for label in labels)
    assert any("Competitor Report" in m.value for m in at.markdown)
    assert any("All 6 report sections present" in m.value for m in at.markdown)
    assert (tmp_output / "report.md").exists()
    assert list((tmp_output / "history").glob("*.json"))


def test_crew_error_is_shown(patched: dict) -> None:
    patched["fail"] = True
    at = AppTest.from_file(APP).run(timeout=60)
    _fill(at)
    at.button[0].click().run(timeout=120)
    assert any("401" in e.value for e in at.error)
