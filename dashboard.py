"""Streamlit dashboard: pick an alert, watch the agent's trace step by step.

Install:  pip install streamlit
Run:      streamlit run dashboard.py
"""

import streamlit as st

from src.agent import format_report, investigate
from src.grounding import check_report
from src.tools import load_db

st.title("Fraud Investigation Copilot")

conn = load_db("data/transactions.csv")
alert_ids = [r["transaction_id"] for r in conn.execute(
    "SELECT transaction_id, is_fraud FROM transactions ORDER BY is_fraud DESC, transaction_id")]
alert_id = st.selectbox("Alert", alert_ids)

if st.button("Investigate"):
    report = investigate(conn, alert_id)

    st.subheader("Agent trace")
    for step in report["trace"]:
        st.write(f"- {step['step']}")
    with st.expander("Tool outputs (facts only)"):
        st.json(report["tool_facts"])

    st.subheader("Case report")
    st.markdown(format_report(report))

    grounding = check_report(
        format_report(report), report["tool_facts"], report["derived_numbers"])
    if grounding["unsupported"]:
        st.error(f"Grounding check FAILED - unsupported: {grounding['unsupported']}")
    else:
        st.success(
            f"Grounding check PASSED - all {grounding['checked']} numbers "
            "trace back to tool facts")
