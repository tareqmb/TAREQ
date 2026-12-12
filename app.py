"""Rankings Expert: Streamlit interface for judges and rankings officers.

Run locally:  streamlit run app.py
The Gemini key is read from Streamlit secrets (GEMINI_API_KEY). Without a key the
app still runs: planning and the summary fall back to fixed rules, and the log says so.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from rex import methodology as M
from rex import pipeline, rankings
from rex.llm import LLM

DEMO_FILE = Path(__file__).parent / "data" / "demo_university.xlsx"
MAX_UPLOAD_MB = 5
DEFAULT_GOAL = ("Check our data for QS and THE, find the gaps with the most points available, "
                "and give me a low-cost improvement plan. Also look at Shanghai ranking.")

st.set_page_config(page_title="Rankings Expert", page_icon="📊", layout="wide")


def get_key() -> str | None:
    try:
        return st.secrets.get("GEMINI_API_KEY") or None
    except Exception:  # no secrets file
        return None


def df(rows, cols=None):
    d = pd.DataFrame(rows)
    return d[cols] if cols and not d.empty else d


# ---------------------------------------------------------------- header
st.title("Rankings Expert")
st.caption("A multi-agent assistant that checks university rankings data, finds the gaps worth the most points, "
           "and builds an improvement plan that a person approves before any report is written.")
st.info("Demo data only. The demo university and all of its figures are fictional. "
        "Scores are published indicator scores; the app does not predict ranks.", icon="ℹ️")

key = get_key()
with st.sidebar:
    st.header("How it works")
    st.markdown(
        "1. **Main Agent** reads your goal and plans the run.\n"
        "2. **Data Quality Agent** checks the raw data with the template rules.\n"
        "3. **QS Agent** and **THE Agent** derive ratios and measure headroom.\n"
        "4. **Risk Agent** lists what could go wrong at submission.\n"
        "5. **You** approve or reject each action.\n"
        "6. **Report Agent** writes the report from approved actions only."
    )
    st.divider()
    st.markdown("**Supported now:** QS 2027, THE 2027  \n**Planned:** " + ", ".join(M.PLANNED.values()))
    st.markdown("**Model:** " + ("Gemini (key set)" if key else "offline rules (no key set)"))
    st.markdown("**Sources:**")
    for r, s in M.SOURCES.items():
        st.markdown(f"- [{s['source']}]({s['url']})")

# ---------------------------------------------------------------- step 1: input
st.subheader("1. Goal and data")
goal = st.text_area("What do you want the agents to do?", DEFAULT_GOAL, height=90, max_chars=600)
src_choice = st.radio("Data", ["Use the demo university file", "Upload a file in the same template (v1.1)"],
                      horizontal=True)
upload = None
if src_choice.startswith("Upload"):
    upload = st.file_uploader("Template v1.1 (.xlsx)", type=["xlsx"])
    st.caption("Do not upload real institutional data to a public demo. Files are processed in memory and not stored.")
else:
    with open(DEMO_FILE, "rb") as fh:
        st.download_button("Download the demo file", fh.read(), "demo_university.xlsx")

if st.button("Run the agents", type="primary"):
    source = None
    if upload is not None:
        if upload.size > MAX_UPLOAD_MB * 1024 * 1024:
            st.error(f"File is larger than {MAX_UPLOAD_MB} MB.")
        else:
            source = upload.getvalue()
    elif src_choice.startswith("Use"):
        source = str(DEMO_FILE)
    else:
        st.warning("Upload a file first.")
    if source is not None:
        llm = LLM(api_key=key)
        with st.spinner("Agents are working..."):
            try:
                st.session_state.state = pipeline.analyse(goal.strip() or DEFAULT_GOAL, source, llm)
                st.session_state.llm = llm
                st.session_state.result = None
            except Exception as e:
                st.session_state.state = None
                st.error(f"The run stopped: {e}")

state = st.session_state.get("state")
if not state:
    st.stop()

plan, data = state["plan"], state["data"]

# ---------------------------------------------------------------- step 2: what the agents found
st.subheader("2. What the agents found")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Rankings checked", ", ".join(plan["rankings"]))
c2.metric("Critical data issues", sum(1 for i in state["issues"] if i.severity == "critical"))
c3.metric("Warnings", sum(1 for i in state["issues"] if i.severity == "warning"))
c4.metric("High risks", sum(1 for r in state["risks"] if r["level"] == "High"))
if plan["unsupported"]:
    st.warning("Not supported yet, left out of this run: " + ", ".join(M.PLANNED[r] for r in plan["unsupported"]))

tab_log, tab_q, tab_gap, tab_ratio, tab_risk = st.tabs(
    ["Execution log", "Data quality", "Score headroom", "Derived ratios", "Risks"])

with tab_log:
    st.dataframe(df(state["log"].entries, ["step", "time_utc", "agent", "action", "detail", "status", "ms"]),
                 hide_index=True, width="stretch")

with tab_q:
    if state["issues"]:
        st.dataframe(df([i.as_dict() for i in state["issues"]],
                        ["rule", "severity", "row_id", "ranking", "message", "fix"]),
                     hide_index=True, width="stretch")
        st.caption("Rules C1 to C5 come from the template. L1 to L6 are logical checks added by the agent. "
                   "A critical issue blocks the indicators it feeds until it is fixed.")
    else:
        st.success("No issues found.")

with tab_gap:
    for rk, rows in state["headrooms"].items():
        st.markdown(f"**{M.SOURCES[rk]['edition']}**  ({M.SOURCES[rk]['score_note']})")
        st.dataframe(df(rows, ["code", "name", "weight_pct", "score", "weighted_contribution", "points_available"]),
                     hide_index=True, width="stretch")
        scored = [r for r in rows if r["score"] is not None]
        if scored:
            pick = st.selectbox(f"What if ({rk}): pick a unit", [f"{r['code']} {r['name']}" for r in scored], key=f"wi_{rk}")
            gain = st.slider("Raise its published score by", 1, 30, 10, key=f"g_{rk}")
            code = pick.split(" ")[0]
            st.write(f"Overall score would rise by about **{rankings.what_if(rk, code, gain)}** points "
                     "(weight x gain). This is arithmetic on published weights, not a rank forecast.")
    if state["elig"]:
        e = state["elig"]
        st.caption(f"THE eligibility: {e['publications_5y']} publications in five years, threshold above {e['threshold']}.")

with tab_ratio:
    st.dataframe(df([d.__dict__ for d in state["derived"]], ["ranking", "indicator", "name", "value", "formula", "note"]),
                 hide_index=True, width="stretch")

with tab_risk:
    st.dataframe(df(state["risks"], ["level", "risk", "why", "action", "source"]), hide_index=True,
                 width="stretch")

# ---------------------------------------------------------------- step 3: human approval
st.subheader("3. Your approval")
st.caption("Nothing goes into the report until you approve it. Data fixes come first because they unblock the analysis.")
table = pd.DataFrame([{
    "Approve": r["type"] == "Data fix", "ID": r["id"], "Type": r["type"], "Ranking": r["ranking"],
    "Unit": r["unit"], "Action": r["action"], "Cost": r["cost"], "When": r["time_to_effect"],
    "Points available": r["points_available"], "Why": r["basis"],
} for r in state["recs"]])
edited = st.data_editor(table, hide_index=True, width="stretch",
                        disabled=[c for c in table.columns if c != "Approve"], key="approve_table")
role = st.text_input("Your role", "Rankings officer", max_chars=60)

if st.button("Approve selected and write the report", type="primary"):
    ids = edited.loc[edited["Approve"], "ID"].tolist()
    llm = st.session_state.get("llm") or LLM(api_key=key)
    with st.spinner("Writing the report..."):
        st.session_state.result = pipeline.finalise(state, ids, llm, role)

res = st.session_state.get("result")
if not res:
    st.stop()

# ---------------------------------------------------------------- step 4: report
st.subheader("4. Report")
st.markdown(res["summary"]["en"])
st.markdown(f'<div dir="rtl" style="text-align:right">{res["summary"]["ar"]}</div>', unsafe_allow_html=True)
m1, m2, m3, m4 = st.columns(4)
m1.metric("Approved actions", len(res["approved"]))
m2.metric("Agent time", f"{res.get('agent_ms', res['total_ms']) / 1000:.1f} s")
m3.metric("Model calls", res["llm_calls"])
m4.metric("Model cost (paid-tier estimate)", f"${res['cost_usd']:.4f}")
if res.get("review_s") is not None:
    st.caption(f"Agent time counts only the agents' own work. Your review time ({res['review_s']:.0f} s) is not included.")
st.download_button("Download report (Markdown)", res["markdown"], "rankings_expert_report.md")
st.download_button("Download execution log (JSON)",
                   json.dumps(state["log"].entries, ensure_ascii=False, indent=2), "execution_log.json")
with st.expander("Full report"):
    st.markdown(res["markdown"], unsafe_allow_html=True)
