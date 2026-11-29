"""Crew structure tests: the assignment checklist, checked in code (no API calls)."""
from __future__ import annotations

import re

import pytest
from crewai import Crew, Process
from crewai_tools import FileWriterTool, ScrapeWebsiteTool, SerperDevTool

import crew


@pytest.fixture
def built(fake_keys: None) -> Crew:
    return crew.build_crew()


def test_four_agents_with_distinct_roles_goals_backstories(built: Crew) -> None:
    assert [a.role for a in built.agents] == crew.AGENT_ORDER
    assert len({a.goal for a in built.agents}) == 4
    assert len({a.backstory for a in built.agents}) == 4


def test_agent_tools_match_spec(built: Crew) -> None:
    tools = {a.role: [type(t) for t in a.tools] for a in built.agents}
    for role in ("Market Researcher", "Review Analyst"):
        assert any(issubclass(t, SerperDevTool) for t in tools[role])
        assert any(issubclass(t, ScrapeWebsiteTool) for t in tools[role])
    assert tools["Strategy Analyst"] == []
    assert tools["Report Writer"] == [FileWriterTool]


def test_tasks_sequential_with_context_chain(built: Crew) -> None:
    assert built.process == Process.sequential
    research, reviews, strategy, report = built.tasks
    assert reviews.context == [research]
    assert strategy.context == [research, reviews]
    assert report.context == [research, reviews, strategy]
    assert research.output_pydantic is crew.MarketResearch
    assert report.output_file and report.output_file.endswith("report.md")


def test_every_task_has_specific_expected_output(built: Crew) -> None:
    for task in built.tasks:
        assert len(task.expected_output) > 150
    writer_spec = built.tasks[3].expected_output
    for heading in ["Key Competitors", "What Customers Complain About", "Market Gap",
                    "Recommended Positioning", "30-Day Launch Plan", "Sources"]:
        assert heading in writer_spec


def test_prompts_only_use_form_placeholders(built: Crew) -> None:
    """Works for any idea/city: prompts contain no hardcoded city, only known placeholders."""
    allowed = set(crew.make_inputs("i", "c", "t"))
    for task in built.tasks:
        assert "Coimbatore" not in task.description
        assert set(re.findall(r"{(\w+)}", task.description + task.expected_output)) <= allowed
    for agent in built.agents:
        assert set(re.findall(r"{(\w+)}", agent.goal)) <= allowed


def test_hierarchical_process(fake_keys: None) -> None:
    built = crew.build_crew(hierarchical=True)
    assert built.process == Process.hierarchical
    assert built.manager_llm is not None


def test_make_inputs_defaults() -> None:
    inputs = crew.make_inputs("  Idea ", "Pune ", " Students", "")
    assert inputs["idea"] == "Idea"
    assert inputs["city"] == "Pune"
    assert inputs["known_competitors"] == "none given"
    assert inputs["output_dir"]


def test_llm_uses_model_env_without_sampling_params(fake_keys: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODEL", "anthropic/claude-sonnet-5-5")
    llm = crew._llm()
    assert "claude-sonnet-5-5" in llm.model
    assert getattr(llm, "temperature", None) is None


def test_trimmed_scrape_tool_truncates(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ScrapeWebsiteTool, "_run", lambda self, **kw: "x" * (crew.SCRAPE_CHAR_LIMIT + 50))
    out = crew.TrimmedScrapeTool()._run(website_url="https://example.com")
    assert out.endswith("[page trimmed]")
    assert len(out) < crew.SCRAPE_CHAR_LIMIT + 30


def test_trimmed_scrape_tool_keeps_short_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ScrapeWebsiteTool, "_run", lambda self, **kw: "short page")
    assert crew.TrimmedScrapeTool()._run(website_url="https://example.com") == "short page"


def test_key_problems_ok(fake_keys: None) -> None:
    assert crew.key_problems() == []
    assert crew.required_keys("anthropic/claude-opus-5-5") == ["SERPER_API_KEY", "ANTHROPIC_API_KEY"]


def test_key_problems_detects_placeholder_and_missing(fake_keys: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SERPER_API_KEY", "dummy-serper-key-replace-me")
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    problems = crew.key_problems("anthropic/claude-opus-5-5")
    assert any("SERPER_API_KEY is still a placeholder" in p for p in problems)
    assert any("ANTHROPIC_API_KEY is missing" in p for p in problems)


def test_key_problems_detects_openai_key_in_anthropic_slot(fake_keys: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-proj-abc123")
    problems = crew.key_problems("anthropic/claude-opus-5-5")
    assert any("looks like an OpenAI key" in p for p in problems)


def test_key_problems_detects_anthropic_key_in_openai_slot(fake_keys: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-ant-abc")
    problems = crew.key_problems("openai/gpt-4o-mini")
    assert any("is an Anthropic key" in p for p in problems)


def test_prompts_have_no_sample_specific_wording(built: Crew) -> None:
    """Prompts must not steer every idea toward the brief's millet/lunch example."""
    banned = ["millet", "meal", "lunch", "swiggy", "zomato", "it parks", "greenbowl", "coimbatore"]
    texts = [t.description + t.expected_output for t in built.tasks]
    texts += [a.goal + a.backstory for a in built.agents]
    texts += [str(crew.Competitor.model_json_schema())]
    for text in texts:
        low = text.lower()
        allowed_example = low.replace("rs 180 per meal", "")
        assert not [w for w in banned if w in allowed_example], [w for w in banned if w in allowed_example]
