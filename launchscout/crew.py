"""LaunchScout crew: four agents that research competitors for a new business idea.

The crew is built from form inputs only (idea, city, target customer, known
competitors), so it works for any idea and city without code changes.
"""
from __future__ import annotations

import os
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

from crewai import LLM, Agent, Crew, Process, Task
from crewai_tools import FileWriterTool, ScrapeWebsiteTool, SerperDevTool
from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()

# CrewAI prints emoji in its logs; the default Windows console codepage (cp1252)
# can't encode them and its event handlers crash with 'charmap' errors.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

OUTPUT_DIR = Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)
REPORT_PATH = OUTPUT_DIR / "report.md"

DEFAULT_MODEL = "anthropic/claude-opus-5-5"
SCRAPE_CHAR_LIMIT = 8000


# --------------------------------------------------------------------------- #
# Structured output for the Market Researcher (makes the "3+ competitors, each
# with a price and a source" rule checkable in code).
# --------------------------------------------------------------------------- #
class Competitor(BaseModel):
    name: str = Field(description="Business name")
    website: str | None = Field(default=None, description="Main website or listing URL")
    price: str = Field(
        description="Typical price with its unit, e.g. 'Rs 180 per meal' or 'Rs 899 per month'. "
        "'Not listed' if unknown"
    )
    offers: str = Field(description="Plans, subscriptions, discounts or bundles")
    channels: list[str] = Field(
        description="Sales channels, e.g. own website, app, WhatsApp, marketplaces or delivery apps"
    )
    strength: str = Field(description="Main strength, one short phrase")
    weakness: str = Field(description="Main weakness, one short phrase")
    sources: list[str] = Field(description="Full URLs of the pages the price and facts came from")


class MarketResearch(BaseModel):
    competitors: list[Competitor]
    notes: str = Field(default="", description="Caveats about data quality or missing prices")


# --------------------------------------------------------------------------- #
# Tools
# --------------------------------------------------------------------------- #
class TrimmedScrapeTool(ScrapeWebsiteTool):
    """ScrapeWebsiteTool that trims long pages so they don't flood the context."""

    def _run(self, **kwargs: Any) -> Any:  # type: ignore[override]
        text = super()._run(**kwargs)
        if isinstance(text, str) and len(text) > SCRAPE_CHAR_LIMIT:
            return text[:SCRAPE_CHAR_LIMIT] + "\n...[page trimmed]"
        return text


PROVIDER_KEYS = {
    "anthropic": ("ANTHROPIC_API_KEY", "sk-ant-"),
    "openai": ("OPENAI_API_KEY", "sk-"),
    "gemini": ("GEMINI_API_KEY", ""),
    "groq": ("GROQ_API_KEY", "gsk_"),
}


def required_keys(model: str) -> list[str]:
    provider = model.split("/")[0] if "/" in model else "openai"
    env = PROVIDER_KEYS.get(provider, (None, ""))[0]
    return ["SERPER_API_KEY"] + ([env] if env else [])


def key_problems(model: str | None = None) -> list[str]:
    """Explain missing, placeholder or wrong-provider API keys before the crew runs."""
    model = model or os.getenv("MODEL", DEFAULT_MODEL)
    problems: list[str] = []
    for env in required_keys(model):
        value = os.getenv(env, "").strip()
        if not value:
            problems.append(f"{env} is missing in .env")
        elif "dummy" in value.lower() or "replace" in value.lower():
            problems.append(f"{env} is still a placeholder; paste your real key in .env")
    provider = model.split("/")[0]
    if provider in PROVIDER_KEYS:
        env, prefix = PROVIDER_KEYS[provider]
        value = os.getenv(env, "").strip()
        if value and prefix and not value.startswith(prefix):
            hint = " (this looks like an OpenAI key: set MODEL=openai/gpt-4o-mini and OPENAI_API_KEY)" \
                if value.startswith("sk-proj-") or (provider == "anthropic" and value.startswith("sk-")) else ""
            problems.append(f"{env} does not look like a {provider} key (expected '{prefix}...'){hint}")
        if provider == "openai" and value.startswith("sk-ant-"):
            problems.append("OPENAI_API_KEY is an Anthropic key: set MODEL=anthropic/claude-opus-5-5 instead")
    return problems


def _llm() -> LLM:
    # Sampling params (temperature/top_p) are intentionally left unset:
    # current Claude models reject them.
    return LLM(model=os.getenv("MODEL", DEFAULT_MODEL), max_tokens=16000)


# --------------------------------------------------------------------------- #
# Agents
# --------------------------------------------------------------------------- #
def build_agents(llm: LLM) -> dict[str, Agent]:
    search = SerperDevTool(n_results=10)
    scrape = TrimmedScrapeTool()

    researcher = Agent(
        role="Market Researcher",
        goal=(
            "Find 3 to 5 real competitors for {idea} in {city}, with their prices, "
            "offers and sales channels, each backed by a source URL."
        ),
        backstory=(
            "You spent eight years scouting local food and consumer businesses for an "
            "Indian venture fund. You never trust a single listing: you cross-check "
            "marketplaces, Google Maps, Instagram, JustDial and the brand's own site. "
            "You never invent a business or a price, and you always note the exact page "
            "where a number came from."
        ),
        tools=[search, scrape],
        llm=llm,
        max_iter=20,
        verbose=True,
    )

    reviewer = Agent(
        role="Review Analyst",
        goal=(
            "Find what customers like and complain about for each competitor found, "
            "with links to the reviews."
        ),
        backstory=(
            "You are a customer-insight analyst who reads hundreds of Google, JustDial, "
            "marketplace, Reddit and Instagram reviews a week. You separate one-off rants from "
            "repeated patterns and you quote real customers instead of guessing."
        ),
        tools=[search, scrape],
        llm=llm,
        max_iter=20,
        verbose=True,
    )

    strategist = Agent(
        role="Strategy Analyst",
        goal=(
            "Turn the competitor and review research into a comparison matrix, the single "
            "clearest market gap, and a recommended price and positioning for the founder."
        ),
        backstory=(
            "You are a former management consultant who has helped 40+ small brands "
            "launch in tier-2 Indian cities. You reason only from the evidence handed to "
            "you, show your logic, and give one sharp recommendation instead of a list of "
            "maybes."
        ),
        tools=[],
        llm=llm,
        verbose=True,
    )

    writer = Agent(
        role="Report Writer",
        goal=(
            "Write a clean, founder-friendly competitor report with every price and claim "
            "linked to its source, and save it as report.md."
        ),
        backstory=(
            "You write investor memos and launch playbooks for first-time founders. You "
            "use short sentences, tables and numbered sources, and you turn strategy into "
            "a concrete week-by-week plan."
        ),
        tools=[FileWriterTool()],
        llm=llm,
        verbose=True,
    )
    return {"researcher": researcher, "reviewer": reviewer, "strategist": strategist, "writer": writer}


# --------------------------------------------------------------------------- #
# Tasks
# --------------------------------------------------------------------------- #
def build_tasks(agents: dict[str, Agent]) -> list[Task]:
    research = Task(
        name="Research",
        description=(
            "Business idea: {idea}\nCity: {city}\nTarget customer: {target}\n"
            "Known competitors (may be empty): {known_competitors}\n\n"
            "Search the web for businesses in or delivering to {city} that already sell "
            "something a {target} customer would buy instead of {idea}. Include every known "
            "competitor listed above, then add more until you have 3 to 5.\n"
            "For each competitor, find: the typical price with its unit (in Rs, per item, visit, plan or month), "
            "offers or subscription "
            "plans, sales channels, one strength and one weakness.\n"
            "Use the search tool with queries like '<idea keywords> {city}', "
            "'<idea keywords> {city} price', '<idea keywords> {city} subscription plans', and scrape "
            "the most useful pages to read actual prices.\n"
            "Rules: only real businesses you found in search results. Every competitor needs "
            "at least one full source URL. If a price truly is not published, write "
            "'Not listed' and say which page you checked. Write money as 'Rs 180', not the "
            "rupee symbol."
        ),
        expected_output=(
            "A MarketResearch object with 3 to 5 competitors. Each competitor has: name, "
            "website, price with its unit (e.g. 'Rs 180 per meal', 'Rs 899 per month'), offers, "
            "channels (list), strength, "
            "weakness, and sources (list of full https:// URLs where the price and facts "
            "were found). Plus a short notes field on data gaps."
        ),
        agent=agents["researcher"],
        output_pydantic=MarketResearch,
    )

    reviews = Task(
        name="Reviews",
        description=(
            "For each competitor in the research above, search for customer reviews and "
            "ratings (Google Maps, JustDial, marketplaces or delivery apps, Reddit, Instagram comments, "
            "blogs). Try queries like '<competitor> {city} reviews' and "
            "'<competitor> complaints'.\n"
            "Find what customers like and what they complain about, especially anything "
            "that matters to {target}. Group repeated complaints into themes and note which "
            "competitors each theme applies to. Do not invent quotes; if you find few "
            "reviews for a competitor, say so."
        ),
        expected_output=(
            "Markdown with one section per competitor:\n"
            "### <Competitor name>\n"
            "- Rating: <x.x/5 on platform, N reviews> or 'not found'\n"
            "- Likes: 2-3 bullets\n"
            "- Complaints: 2-3 bullets, short real quotes where possible\n"
            "- Sources: full URLs\n\n"
            "Then a final section '### Common complaint themes' listing 3-5 themes, each "
            "with the competitors it applies to, e.g. 'Same menu daily (A, B)'."
        ),
        agent=agents["reviewer"],
        context=[research],
    )

    strategy = Task(
        name="Strategy",
        description=(
            "Using only the competitor research and review findings above, help a founder "
            "launching '{idea}' in {city} for {target}.\n"
            "1. Build a comparison matrix of all competitors.\n"
            "2. Identify the ONE clearest market gap: something customers want that no "
            "competitor serves well, supported by the complaints and the price data.\n"
            "3. Recommend a price (per unit and, if sensible, a monthly plan) justified "
            "against competitor prices.\n"
            "4. Write a one-line positioning statement with the price in it.\n"
            "5. List the top 3 risks."
        ),
        expected_output=(
            "Markdown with exactly these parts:\n"
            "#### Comparison matrix\n"
            "| Competitor | Price | Channels | Offers | Strength | Weakness | Avg rating |\n"
            "#### Market gap\nOne paragraph (3-5 sentences) naming the gap and the evidence.\n"
            "#### Recommended price\nPrice per unit and monthly plan, with reasoning vs competitors.\n"
            "#### Positioning\nOne quoted line: who it is for, the key benefit, and the price.\n"
            "#### Risks\n3 bullets."
        ),
        agent=agents["strategist"],
        context=[research, reviews],
    )

    report = Task(
        name="Write",
        description=(
            "Write the final competitor report for a founder launching '{idea}' in {city} "
            "for {target}. Date: {today}. Use only facts from the research, reviews and "
            "strategy above.\n"
            "Every price, rating and complaint must carry a numbered citation like [1] that "
            "points to a full URL in the Sources section. Write money as 'Rs 180'.\n"
            "Then use the File Writer tool to save the full report with filename 'report.md', "
            "directory '{output_dir}' and overwrite true. Finally return the full report as "
            "your final answer (the report text only, no extra commentary)."
        ),
        expected_output=(
            "A Markdown document with this exact structure:\n"
            "# Competitor Report: <Idea>, <City>\n"
            "_Prepared <date> for <target customer>_\n"
            "## 1. Key Competitors\n"
            "A table with exactly these 5 columns and at least 3 rows:\n"
            "| Competitor | Price | Channel | Strength | Weakness |\n"
            "Put the citation inside the cell it supports, e.g. 'Rs 180 [1]'. Do not add a citations column.\n"
            "## 2. What Customers Complain About\n"
            "3-5 bullets, one complaint theme each, naming the competitors and ending with citations, e.g.\n"
            "'- <complaint theme in plain words> (<Competitor A>, <Competitor B>) [2][4]'\n"
            "## 3. Market Gap\nOne short paragraph.\n"
            "## 4. Recommended Positioning\nThe one-line positioning in quotes, the price, and 2-3 lines of why.\n"
            "## 5. 30-Day Launch Plan\n"
            "Week 1 to Week 4, 2-3 concrete actions each. Every action has a number target, e.g.\n"
            "'- <action specific to this business, city and customer> - target: <number>'.\n"
            "Base the actions on the market gap and target customer, not on generic advice.\n"
            "## Sources\nNumbered list [1] ... [n] of full clickable URLs."
        ),
        agent=agents["writer"],
        context=[research, reviews, strategy],
        output_file=str(REPORT_PATH),
    )
    return [research, reviews, strategy, report]


AGENT_ORDER = ["Market Researcher", "Review Analyst", "Strategy Analyst", "Report Writer"]


def build_crew(
    hierarchical: bool = False,
    step_callback: Callable[[Any], None] | None = None,
    task_callback: Callable[[Any], None] | None = None,
) -> Crew:
    llm = _llm()
    agents = build_agents(llm)
    tasks = build_tasks(agents)
    kwargs: dict[str, Any] = {}
    if hierarchical:
        # Stretch goal: a manager agent delegates and reviews the specialists' work.
        kwargs = {"process": Process.hierarchical, "manager_llm": llm}
    else:
        kwargs = {"process": Process.sequential}
    return Crew(
        agents=list(agents.values()),
        tasks=tasks,
        step_callback=step_callback,
        task_callback=task_callback,
        verbose=True,
        **kwargs,
    )


def make_inputs(idea: str, city: str, target: str, known_competitors: str = "") -> dict[str, str]:
    return {
        "idea": idea.strip(),
        "city": city.strip(),
        "target": target.strip(),
        "known_competitors": known_competitors.strip() or "none given",
        "today": date.today().strftime("%d %B %Y"),
        "output_dir": str(OUTPUT_DIR),
    }
