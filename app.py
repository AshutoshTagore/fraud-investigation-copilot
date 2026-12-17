"""FastAPI endpoint for the copilot.

Install:  pip install fastapi uvicorn
Run:      uvicorn app:app --reload
Then open http://127.0.0.1:8000/investigate/TXN008
(or any transaction_id from data/transactions.csv)
"""

from fastapi import FastAPI, HTTPException

from src.agent import format_report, investigate
from src.grounding import check_report
from src.tools import load_db

app = FastAPI(title="Fraud Investigation Copilot")
conn = load_db("data/transactions.csv")


@app.get("/investigate/{alert_id}")
def investigate_alert(alert_id: str):
    try:
        report = investigate(conn, alert_id)
    except ValueError:
        raise HTTPException(status_code=404, detail=f"No transaction {alert_id}")
    text = format_report(report)
    grounding = check_report(text, report["tool_facts"], report["derived_numbers"])
    return {
        "alert_id": alert_id,
        "summary": report["summary"],
        "evidence": report["evidence"],
        "risk_factors": report["risk_factors"],
        "recommended_action": report["recommended_action"],
        "grounding_check": {
            "passed": not grounding["unsupported"],
            "numbers_checked": grounding["checked"],
            "unsupported": grounding["unsupported"],
        },
        "plan": report["plan"],
        "trace": report["trace"],
        "tool_trace": report["tool_facts"],
    }
