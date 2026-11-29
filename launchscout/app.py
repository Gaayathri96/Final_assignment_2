"""LaunchScout - Streamlit UI for the competitor research crew.

Run:  streamlit run app.py
"""
from __future__ import annotations

import os
import queue
import threading
import time
from typing import Any

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from crew import AGENT_ORDER, OUTPUT_DIR, REPORT_PATH, build_crew, make_inputs  # noqa: E402
from report_utils import (  # noqa: E402
    check_report,
    clean_report,
    markdown_to_pdf,
    price_changes,
    save_history,
)

HISTORY_DIR = OUTPUT_DIR / "history"
AGENT_ICONS = {"Market Researcher": "🔎", "Review Analyst": "💬", "Strategy Analyst": "🧠", "Report Writer": "📝"}

st.set_page_config(page_title="LaunchScout", page_icon="🚀", layout="wide")


# --------------------------------------------------------------------------- #
# Crew runner (background thread -> queue -> UI)
# --------------------------------------------------------------------------- #
def _short(text: Any, n: int = 300) -> str:
    s = str(text or "").strip().replace("\n", " ")
    return s if len(s) <= n else s[:n] + "…"


def run_crew_in_thread(inputs: dict, hierarchical: bool, events: queue.Queue[dict]) -> None:
    def on_step(step: Any) -> None:
        tool = getattr(step, "tool", None)
        if tool:
            events.put({"type": "tool", "tool": tool,
                        "input": _short(getattr(step, "tool_input", ""), 200),
                        "result": _short(getattr(step, "result", ""), 300)})
        else:
            thought = getattr(step, "thought", "") or getattr(step, "output", "")
            if thought:
                events.put({"type": "thought", "text": _short(thought, 300)})

    def on_task(output: Any) -> None:
        events.put({"type": "task_done", "agent": str(getattr(output, "agent", "")),
                    "summary": _short(getattr(output, "raw", ""), 500)})

    try:
        crew = build_crew(hierarchical=hierarchical, step_callback=on_step, task_callback=on_task)
        result = crew.kickoff(inputs=inputs)
        research = None
        first = crew.tasks[0].output
        if first is not None and first.pydantic is not None:
            research = first.pydantic.model_dump()
        events.put({"type": "done", "report": str(result.raw), "research": research,
                    "usage": getattr(result, "token_usage", None)})
    except Exception as exc:  # surface any failure in the UI
        events.put({"type": "error", "error": f"{type(exc).__name__}: {exc}"})


# --------------------------------------------------------------------------- #
# Sidebar: settings and key check
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.header("⚙️ Settings")
    model = st.text_input("LLM model", os.getenv("MODEL", "anthropic/claude-opus-5-5"),
                          help="Any CrewAI/LiteLLM model id, e.g. anthropic/claude-sonnet-5-5 or openai/gpt-4o-mini")
    os.environ["MODEL"] = model
    hierarchical = st.toggle("Hierarchical process (Manager agent)", value=False,
                             help="Stretch goal: a manager agent delegates to the four specialists.")
    st.divider()
    st.caption("API keys (from .env)")
    provider_key = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY",
                    "gemini": "GEMINI_API_KEY", "groq": "GROQ_API_KEY"}.get(model.split("/")[0], None)
    for key in filter(None, ["SERPER_API_KEY", provider_key]):
        st.write(("✅ " if os.getenv(key) else "❌ ") + key)


# --------------------------------------------------------------------------- #
# Header + form
# --------------------------------------------------------------------------- #
st.title("🚀 LaunchScout")
st.caption(
    "A crew of four AI agents researches your market and writes a competitor report "
    "with prices, gaps and a launch plan."
)

cols = st.columns(4)
for col, name in zip(cols, AGENT_ORDER, strict=True):
    col.markdown(f"**{AGENT_ICONS[name]} {name}**")

with st.form("idea_form"):
    idea = st.text_input("Business idea *", placeholder="Healthy millet meal boxes delivered for lunch")
    c1, c2 = st.columns(2)
    city = c1.text_input("City *", placeholder="Coimbatore")
    target = c2.text_input("Target customer *", placeholder="Office workers, age 25 to 40")
    known = st.text_input("Known competitors (optional, comma separated)")
    submitted = st.form_submit_button("Research my market", type="primary", width="stretch")

if submitted:
    missing = [k for k in ["SERPER_API_KEY", provider_key] if k and not os.getenv(k)]
    if not (idea and city and target):
        st.error("Please fill in business idea, city and target customer.")
    elif missing:
        st.error("Missing API key(s) in .env: " + ", ".join(missing))
    else:
        st.session_state.pop("result", None)
        if REPORT_PATH.exists():
            REPORT_PATH.unlink()
        inputs = make_inputs(idea, city, target, known)
        events: queue.Queue[dict] = queue.Queue()
        worker = threading.Thread(target=run_crew_in_thread, args=(inputs, hierarchical, events), daemon=True)
        worker.start()

        # ---------------- live progress ----------------
        st.subheader("Live progress")
        progress = st.progress(0.0, text="Starting crew…")
        status_boxes = {}
        for i, name in enumerate(AGENT_ORDER):
            if i == 0:
                status_boxes[name] = st.status(f"{AGENT_ICONS[name]} {name}: working…", state="running", expanded=True)
            else:
                status_boxes[name] = st.status(f"⏳ {name}: waiting", state="complete", expanded=False)

        current, start = 0, time.time()
        final: dict | None = None
        while True:
            try:
                ev = events.get(timeout=0.5)
            except queue.Empty:
                if not worker.is_alive() and events.empty():
                    break
                elapsed = int(time.time() - start)
                progress.progress(current / 4, text=f"{AGENT_ORDER[min(current, 3)]} is working… ({elapsed}s)")
                continue

            name = AGENT_ORDER[min(current, 3)]
            box = status_boxes[name]
            if ev["type"] == "tool":
                with box:
                    st.markdown(f"🛠️ **{ev['tool']}** `{ev['input']}`")
                    if ev["result"]:
                        st.caption(ev["result"])
            elif ev["type"] == "thought" and not hierarchical:
                with box:
                    st.caption(f"💭 {ev['text']}")
            elif ev["type"] == "task_done":
                with box:
                    st.success(f"Found: {ev['summary']}")
                box.update(label=f"✅ {name}: done", state="complete", expanded=False)
                current += 1
                if current < 4:
                    nxt = AGENT_ORDER[current]
                    status_boxes[nxt].update(
                        label=f"{AGENT_ICONS[nxt]} {nxt}: working…", state="running", expanded=True
                    )
                progress.progress(min(current, 4) / 4, text=f"{current}/4 tasks done")
            elif ev["type"] == "error":
                box.update(label=f"❌ {name}: failed", state="error")
                st.error(ev["error"])
                break
            elif ev["type"] == "done":
                final = ev
                break

        if final:
            for name in AGENT_ORDER:
                status_boxes[name].update(label=f"✅ {name}: done", state="complete", expanded=False)
            progress.progress(1.0, text=f"Done in {int(time.time() - start)}s")
            report = clean_report(REPORT_PATH.read_text(encoding="utf-8") if REPORT_PATH.exists() else final["report"])
            REPORT_PATH.write_text(report, encoding="utf-8")
            if final["research"]:
                save_history(HISTORY_DIR, idea, city, final["research"])
            st.session_state["result"] = {
                "report": report, "research": final["research"], "idea": idea, "city": city,
                "changes": price_changes(HISTORY_DIR, idea, city) if final["research"] else [],
            }


# --------------------------------------------------------------------------- #
# Results
# --------------------------------------------------------------------------- #
res = st.session_state.get("result")
if res:
    st.divider()
    tab_report, tab_data, tab_checks = st.tabs(["📄 Report", "📊 Competitor data", "✅ Checks"])

    with tab_report:
        d1, d2, _ = st.columns([1, 1, 3])
        d1.download_button("⬇️ Download Markdown", res["report"], file_name="report.md", mime="text/markdown")
        try:
            d2.download_button("⬇️ Download PDF", markdown_to_pdf(res["report"]), file_name="report.pdf",
                               mime="application/pdf")
        except Exception as exc:
            d2.warning(f"PDF export failed: {exc}")
        st.markdown(res["report"])

    with tab_data:
        if res["research"]:
            rows = [{
                "Competitor": c["name"], "Price": c["price"], "Offers": c["offers"],
                "Channels": ", ".join(c["channels"]), "Strength": c["strength"],
                "Weakness": c["weakness"], "Sources": "\n".join(c["sources"]),
            } for c in res["research"]["competitors"]]
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
            if res["research"].get("notes"):
                st.caption("Researcher notes: " + res["research"]["notes"])
            if res["changes"]:
                st.subheader("Price changes since last run")
                st.table(pd.DataFrame(res["changes"]))
            else:
                st.caption("Run the same idea and city again later to see price changes here.")
        else:
            st.info("Structured competitor data was not available for this run.")

    with tab_checks:
        for check, ok, detail in check_report(res["report"], res["research"]):
            st.write(("✅ " if ok else "⚠️ ") + f"**{check}** - {detail}")
        st.caption(f"Report saved to {REPORT_PATH}")
