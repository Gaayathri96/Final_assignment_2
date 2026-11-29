# INITIAL.md - LaunchScout Product Definition

> Follows the format of `MicroSaaS-Template-Private/INITIAL.md`, adapted to the assignment's stack (CrewAI + Streamlit).

---

## PRODUCT

**Name:** LaunchScout: Competitor Research Crew

**Description:** A team of four AI agents researches the market for a new business idea. It delivers a competitor report with prices, customer complaints, the market gap, a recommended positioning and a 30-day launch plan, and every claim is linked to its source. It replaces 2 to 3 days of manual searching and copying into Excel.

**Users:** founders, marketing teams, business consultants, students preparing pitch decks.

**Type:** AI agent app (internal tool / MicroSaaS MVP)

---

## TECH STACK

| Layer | Choice |
|-------|--------|
| Agents | CrewAI (`Agent`, `Task`, `Crew`, `Process.sequential`; hierarchical as a stretch goal) |
| Tools | `SerperDevTool`, `ScrapeWebsiteTool` (trimmed), `FileWriterTool` |
| LLM | Any CrewAI/LiteLLM model, set by `MODEL` (default `anthropic/claude-opus-5-5`) |
| UI | Streamlit with a live step log |
| Output | `output/report.md` + PDF (markdown → xhtml2pdf) |
| Storage | JSON price history in `output/history/` (no database needed for the MVP) |
| Auth | None (single-user local tool) |
| Deploy | Docker + docker-compose, GitHub Actions CI |

---

## MODULES

### Module 1: Idea Input

**Form fields:** business idea*, city*, target customer*, known competitors (optional)

**Validation:** the required fields must be filled in, and the needed API keys (`SERPER_API_KEY` + the LLM provider key) must be present.

### Module 2: Research Crew

| Agent | Goal | Tools | Task output |
|-------|------|-------|-------------|
| Market Researcher | 3 to 5 real competitors with prices, offers, channels | Serper, scraper | `MarketResearch` Pydantic model with sources |
| Review Analyst | Likes and complaints per competitor | Serper, scraper | Markdown per competitor plus common themes |
| Strategy Analyst | Matrix, market gap, price, positioning | none | Markdown with 5 fixed parts |
| Report Writer | Founder-friendly report with numbered sources | FileWriter | `report.md` with 6 sections |

The tasks run sequentially. Each task gets the earlier tasks' output as `context`.

### Module 3: Live Progress

There is one status panel per agent. It shows which agent is working, each tool call (query or URL) with a preview of the result, and a "Found:" summary when a task completes.

### Module 4: Report Delivery

**Tabs:** Report (rendered, with Markdown/PDF download), Competitor data (table plus price changes), Checks (the assignment checklist).

### Module 5: Price Tracking (Stretch)

Each run is saved per idea and city. Re-running shows which prices changed and which competitors are new.

---

## MVP SCOPE

Must Have:
- [x] Four agents with distinct role, goal, backstory and tools
- [x] Every task has an `expected_output` with an exact format
- [x] At least 3 competitors, each with a price and a source link (checked in code)
- [x] Report with all 6 sections, saved to file
- [x] Live "which agent is working" view
- [x] Works for any idea and city without code changes

Stretch:
- [x] Hierarchical process with a Manager agent
- [x] Re-run and highlight price changes
- [ ] Pitch Deck agent (6 slides)

---

## ACCEPTANCE CRITERIA

- [x] `pytest --cov` passes with 80%+ coverage (external services mocked)
- [x] `ruff check .` is clean
- [ ] `docker build` succeeds (checked in CI)
- [x] The sample input (millet meal boxes, Coimbatore, office workers 25 to 40) and own test data (car wash, Chennai) produce `report.md` and `report.pdf` (see `examples/`)

---

## RUN

```bash
streamlit run app.py
# or
python main.py --idea "..." --city "..." --target "..."
```
