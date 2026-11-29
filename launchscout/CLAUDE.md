# CLAUDE.md - LaunchScout Project Rules

> Adapted from `MicroSaaS-Template-Private/CLAUDE.md`. The template targets FastAPI/React/Postgres; this project keeps the assignment's CrewAI + Streamlit stack but follows the same standards.

---

## Tech Stack

- **Agents:** CrewAI + crewai-tools, Python 3.11+
- **UI:** Streamlit
- **LLM:** set by `MODEL` env var (CrewAI/LiteLLM id), default `anthropic/claude-opus-5-5`
- **Output:** Markdown + PDF (xhtml2pdf)

---

## Project Structure

```
launchscout/
├── app.py            # Streamlit UI: form, live step log, report tabs
├── crew.py           # Agents, tasks, Pydantic schema, build_crew()
├── main.py           # CLI runner
├── report_utils.py   # PDF export, checklist checks, price history
├── tests/            # pytest (crew, utils, CLI, Streamlit AppTest)
├── INITIAL.md        # Product definition
├── Dockerfile, docker-compose.yml
└── pyproject.toml    # ruff, pytest, coverage config
```

---

## Code Standards

- Type hints on every function.
- Prompts use only the form placeholders (`{idea}`, `{city}`, `{target}`, `{known_competitors}`, `{today}`, `{output_dir}`). Never hardcode a business or city.
- Each `Task` needs an `expected_output` that spells out the exact format.
- Do not pass `temperature`/`top_p` to current Claude models (they reject sampling params).
- Keep tool output bounded (see `TrimmedScrapeTool`).

## Forbidden

- `print()`: use `logging` (enforced by ruff `T20`)
- Hardcoded secrets: use `.env` (git-ignored); `.env.example` holds placeholders only
- Real network/LLM calls in tests: mock with `tests/conftest.py::FakeCrew`

---

## Validation

```bash
ruff check .
pytest --cov            # fails under 80%
docker build -t launchscout .
```

## Environment Variables

```env
SERPER_API_KEY=
MODEL=anthropic/claude-opus-5-5
ANTHROPIC_API_KEY=
```
