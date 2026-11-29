# Final Assignment 2: LaunchScout

**LaunchScout** is a CrewAI crew of four agents (Market Researcher, Review Analyst, Strategy Analyst and Report Writer). It researches competitors for a new business idea and delivers a sourced report with prices, complaints, the market gap, positioning and a 30-day launch plan. The app is built with Streamlit and shows the agents' progress live.

➡️ **The project, with setup, screenshots and sample input and output, is in [`launchscout/`](launchscout/README.md).**

```bash
cd launchscout
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # add SERPER_API_KEY + your LLM key
streamlit run app.py
```

![LaunchScout report](launchscout/docs/screenshots/3-report.png)

## Repository structure

```
Final_assignment_2/
├── .github/workflows/ci.yml   # lint + tests (80% coverage gate) + Docker build
├── .gitignore                 # ignores .env, .venv, caches, output/
├── README.md                  # this file
└── launchscout/               # the project
    ├── app.py                 # Streamlit UI
    ├── crew.py                # 4 agents, tasks, Pydantic schema
    ├── main.py                # command-line runner
    ├── report_utils.py        # PDF export, report checks, price history
    ├── tests/                 # pytest suite (no network, fake crew)
    ├── examples/              # sample inputs with report.md / report.pdf
    ├── docs/screenshots/      # screenshots used in the README
    ├── scripts/               # capture_demo.py (re-takes screenshots)
    ├── requirements.txt       # runtime dependencies (pinned)
    ├── requirements-dev.txt   # + pytest, ruff, selenium
    ├── .env.example           # copy to .env and add your keys
    ├── Dockerfile, docker-compose.yml
    └── pyproject.toml         # ruff / pytest / coverage config
```

API keys live only in `launchscout/.env`, which git ignores. `output/` is created when the app runs.
