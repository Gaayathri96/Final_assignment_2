"""Shared fixtures. External services (LLM, Serper, websites) are always mocked."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import crew  # noqa: E402

SAMPLE_REPORT = """# Competitor Report: Healthy Millet Meal Boxes, Coimbatore
_Prepared 29 November 2026 for office workers_

## 1. Key Competitors
| Competitor | Price / meal | Channel | Strength | Weakness |
|---|---|---|---|---|
| GreenBowl | Rs 180 [1] | Swiggy | Branding | Same menu |
| MilletMan | Rs 150 [2] | WhatsApp | Price | Late |
| FitPlate | Rs 240 [3] | App | Tracking | Expensive |

## 2. What Customers Complain About
- Same menu every day (GreenBowl, MilletMan) [1][2]

## 3. Market Gap
No rotating weekly menu with a monthly office plan under Rs 200.

## 4. Recommended Positioning
"Fresh millet lunch, new menu every day, Rs 3,999 per month"

## 5. 30-Day Launch Plan
Week 1: Tie up with 3 IT parks.

## Sources
1. https://www.swiggy.com/greenbowl
2. https://maps.google.com/milletman
3. https://fitplate.example.com/menu
"""


def make_research(prices: list[str] | None = None) -> crew.MarketResearch:
    prices = prices or ["Rs 180", "Rs 150", "Rs 240"]
    names = ["GreenBowl", "MilletMan", "FitPlate", "Extra1", "Extra2"]
    return crew.MarketResearch(
        competitors=[
            crew.Competitor(
                name=names[i], website=None, price=p, offers="monthly plan", channels=["Swiggy"],
                strength="s", weakness="w", sources=[f"https://example.com/{i}"],
            )
            for i, p in enumerate(prices)
        ],
        notes="sample",
    )


class FakeCrew:
    """Stands in for crewai.Crew: emits callbacks like a real sequential run."""

    def __init__(self, step_callback: Any = None, task_callback: Any = None,
                 research: crew.MarketResearch | None = None, fail: bool = False) -> None:
        self.step_callback, self.task_callback = step_callback, task_callback
        self.research = research or make_research()
        self.fail = fail
        self.tasks: list[Any] = []
        self.inputs: dict | None = None

    def kickoff(self, inputs: dict) -> SimpleNamespace:
        self.inputs = inputs
        if self.fail:
            raise RuntimeError("401 invalid x-api-key")
        from crewai.agents.parser import AgentAction, AgentFinish

        for name in crew.AGENT_ORDER:
            if self.step_callback:
                self.step_callback(AgentAction(thought="thinking", tool="Search the internet",
                                               tool_input='{"search_query": "millet"}', text="", result="results"))
                self.step_callback(AgentFinish(thought="done", output="final", text=""))
            if self.task_callback:
                self.task_callback(SimpleNamespace(agent=name, raw=f"{name} output"))
        self.tasks = [SimpleNamespace(output=SimpleNamespace(pydantic=self.research))]
        return SimpleNamespace(raw=SAMPLE_REPORT, token_usage=None)


@pytest.fixture
def tmp_output(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirect report output to a temp dir."""
    monkeypatch.setattr(crew, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(crew, "REPORT_PATH", tmp_path / "report.md")
    return tmp_path


@pytest.fixture
def fake_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SERPER_API_KEY", "test-serper")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-anthropic")
    monkeypatch.setenv("MODEL", "anthropic/claude-opus-5-5")
