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
