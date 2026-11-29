# 🚀 LaunchScout: Competitor Research Crew

A team of four CrewAI agents researches the market for a new business idea. It delivers a founder-friendly competitor report with prices, customer pain points, the market gap, recommended positioning and a 30-day launch plan, and every claim is linked to its source.

Without it, a marketing intern spends 2 to 3 days searching the web and copying results into Excel. LaunchScout does the same job in a few minutes.

## How it works

```
01 Idea input  →  02 Research  →  03 Reviews  →  04 Strategy  →  05 Write  →  06 Deliver
   (form)          Market          Review          Strategy        Report       view in app,
                   Researcher      Analyst         Analyst         Writer       .md / .pdf
```

The tasks run in order (`Process.sequential`). Each task receives the earlier tasks' output through `context`, the way a real team passes work along.

| Agent | Goal | Tools |
|---|---|---|
| 🔎 Market Researcher | Find 3 to 5 real competitors with prices, offers and sales channels | `SerperDevTool`, `ScrapeWebsiteTool` (pages trimmed to 8k chars) |
| 💬 Review Analyst | Find what customers like and complain about for each competitor | `SerperDevTool`, `ScrapeWebsiteTool` |
| 🧠 Strategy Analyst | Build a comparison matrix, find the market gap, suggest price and positioning | none (reasons over the first two agents' work) |
| 📝 Report Writer | Write the final report with numbered sources and save `report.md` | `FileWriterTool` |

Each task has an `expected_output` that spells out the exact format. The research task also returns a Pydantic model (`MarketResearch` → `Competitor[]`), so the app can check in code that there are at least 3 competitors and that each one has a price and a source URL.

## Report sections

| Section | Produced by |
|---|---|
| 1. Key Competitors (table with price, channel, strength, weakness) | Market Researcher |
| 2. What Customers Complain About | Review Analyst |
| 3. Market Gap | Strategy Analyst |
| 4. Recommended Positioning (one line with a price) | Strategy Analyst |
| 5. 30-Day Launch Plan | Report Writer |
| Sources (numbered, clickable URLs) | All agents |

## Setup

```bash
cd launchscout
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # then add your keys
```

`.env` needs:

- `SERPER_API_KEY`: free key from <https://serper.dev>
- `MODEL` plus a matching provider key. The default is `anthropic/claude-opus-5-5` with `ANTHROPIC_API_KEY`. Any CrewAI/LiteLLM model id works, for example `anthropic/claude-sonnet-5-5` (cheaper) or `openai/gpt-4o-mini` with `OPENAI_API_KEY`.

## Run

**Web app** (form, live step log, report viewer, Markdown/PDF download):

```bash
streamlit run app.py
```

**Command line:**

```bash
python main.py --idea "Healthy millet meal boxes delivered for lunch" --city Coimbatore --target "Office workers, age 25 to 40"
```

The output is saved to `output/report.md` and `output/report.pdf`.

## What the app shows

- **Live progress:** one status panel per agent, showing which agent is working, every tool call (search query or scraped URL) with a preview of the result, and a summary of what each agent found.
- **Report tab:** the rendered report, with **Download Markdown** and **Download PDF** buttons.
- **Competitor data tab:** the Researcher's structured table with source links.
- **Checks tab:** an automatic check against the assignment checklist (all 6 sections, 3+ competitors with a price and a source, cited URLs).

Everything comes from the form inputs, so the crew works for any idea and city without code changes.

## Stretch goals included

- **Hierarchical process:** turn on *Hierarchical process (Manager agent)* in the sidebar, or pass `--hierarchical` on the command line. A manager LLM then delegates to and reviews the four specialists.
- **Price-change tracking:** every run saves the competitor data to `output/history/<idea-city>.json`. Run the same idea and city again (for example weekly) and the *Competitor data* tab shows which prices changed and which competitors are new.

## Development (conventions from MicroSaaS-Template-Private)

The product is defined in [`INITIAL.md`](INITIAL.md) and the project rules are in [`CLAUDE.md`](CLAUDE.md). Both use the template's format, adapted to CrewAI + Streamlit.

```bash
pip install -r requirements-dev.txt
ruff check .              # lint (print() is banned; use logging)
pytest --cov              # 27 tests, fails under 80% coverage; LLM/Serper are mocked
```

**Docker:**

```bash
docker compose up --build      # reads keys from .env, serves http://localhost:8501
```

CI (`.github/workflows/ci.yml`) runs lint, the tests with the 80% coverage gate, and a Docker build on every push to `main`.

## Project files

```
launchscout/
├── app.py            # Streamlit UI (runs the crew in a thread, streams steps to the page)
├── crew.py           # Agents, tasks, Pydantic schema, crew builder
├── main.py           # CLI runner
├── report_utils.py   # Markdown → PDF, checklist checks, price history
├── tests/            # pytest suite (fake crew, no network)
├── INITIAL.md        # product definition (template format)
├── CLAUDE.md         # project rules (template format)
├── Dockerfile, docker-compose.yml
├── pyproject.toml    # ruff / pytest / coverage config
├── requirements.txt, requirements-dev.txt
└── .env.example
```
