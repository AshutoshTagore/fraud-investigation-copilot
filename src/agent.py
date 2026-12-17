"""Agent: plan -> call tools -> draft report -> grounding check.

The plan is explicit and fixed (sql_query -> counterparty_lookup ->
similar_cases -> report), and every step is recorded in the trace so the
dashboard/API can show exactly what the agent did, in order. This is a
small hand-rolled agent loop rather than LangGraph: same plan/tools/report
shape, no framework dependency, every line explainable.

The report is drafted with plain rules from tool facts only (no LLM yet,
so token cost is zero). When an LLM drafts the summary later, the grounding
checker verifies every number it writes.
"""

from src.tools import counterparty_lookup, similar_cases, sql_query


PLAN = [
    "1. sql_query: alert fields + account median/max",
    "2. counterparty_lookup: previous transactions with this counterparty",
    "3. similar_cases: nearest past labelled cases",
    "4. Draft fixed-format report from tool facts only",
    "5. Grounding check: verify every number against tool facts",
]


def investigate(conn, alert_id):
    """Run the 3 tools on one alert and build the fixed-format report."""
    trace = [{"step": PLAN[0], "tool": "sql_query"}]
    facts = sql_query(conn, alert_id)
    trace.append({"step": PLAN[1], "tool": "counterparty_lookup"})
    counterparty = counterparty_lookup(conn, alert_id)
    trace.append({"step": PLAN[2], "tool": "similar_cases"})
    cases = similar_cases(conn, alert_id, k=3)
    trace.append({"step": PLAN[3], "tool": "report"})
    trace.append({"step": PLAN[4], "tool": "grounding_check"})

    evidence = [
        f"Alert amount: {facts['amount']:.2f} via {facts['channel']} at {facts['timestamp']}",
        f"Account median amount (other txns): {facts['account_median_amount']:.2f}",
        f"Account max amount (other txns): {facts['account_max_amount']:.2f}",
        f"Previous txns with this counterparty: {counterparty['previous_pair_txn_count']}",
        "Similar past cases: "
        + ", ".join(
            f"{c['case_id']} (amount {c['amount']:.2f}, fraud={c['is_fraud']})"
            for c in cases
        ),
    ]

    risk_factors = []
    if facts["account_median_amount"] and facts["amount"] > 3 * facts["account_median_amount"]:
        risk_factors.append(
            "Amount is more than 3x the account median "
            f"({facts['amount']:.2f} vs median {facts['account_median_amount']:.2f})"
        )
    if counterparty["is_first_time_counterparty"]:
        risk_factors.append("First transaction with this counterparty")
    fraud_cases = sum(1 for c in cases if c["is_fraud"])
    if fraud_cases >= 2:
        risk_factors.append(
            f"{fraud_cases} of {len(cases)} similar past cases were fraud"
        )
    if not risk_factors:
        risk_factors.append("No strong risk signals from tool facts")

    if len(risk_factors) >= 2 and "No strong" not in risk_factors[0]:
        action = "Hold transaction and escalate for manual review"
    elif "No strong" in risk_factors[0]:
        action = "Allow transaction, no action needed"
    else:
        action = "Flag for monitoring, allow with step-up verification"

    risk_count = 0 if "No strong" in risk_factors[0] else len(risk_factors)
    summary = (
        f"Alert {facts['transaction_id']}: {facts['amount']:.2f} via "
        f"{facts['channel']} from {facts['account_id']} to "
        f"{facts['counterparty_id']}. "
        f"{risk_count} risk factor(s) found from tool evidence."
    )

    return {
        "summary": summary,
        "evidence": evidence,
        "risk_factors": risk_factors,
        "recommended_action": action,
        "tool_facts": {
            "sql_query": facts,
            "counterparty_lookup": counterparty,
            "similar_cases": cases,
        },
        # Numbers the report uses that are counts/thresholds derived from
        # the facts, not facts themselves. The grounding checker allows
        # these explicitly instead of guessing.
        "derived_numbers": [3, fraud_cases, len(cases), risk_count],
        "plan": PLAN,
        "trace": trace,
    }


def one_shot_note(conn, alert_id):
    """Baseline for comparison: one-shot note from similar cases only.

    This mimics the old one-shot RAG note: retrieve similar cases, write the
    note in one pass, no account/counterparty tools. Without account facts
    it estimates the account median from the similar cases - exactly the
    kind of unsupported claim the grounding checker exists to catch.
    """
    facts = sql_query(conn, alert_id)
    cases = similar_cases(conn, alert_id, k=3)
    fraud_cases = sum(1 for c in cases if c["is_fraud"])
    estimated_median = round(sum(c["amount"] for c in cases) / len(cases), 2)
    action = (
        "Hold transaction and escalate for manual review"
        if fraud_cases >= 2
        else "Allow transaction, no action needed"
    )
    summary = (
        f"Alert {facts['transaction_id']}: {facts['amount']:.2f} via "
        f"{facts['channel']}. Account median amount is about "
        f"{estimated_median:.2f} based on similar cases. "
        f"{fraud_cases} of {len(cases)} similar past cases were fraud."
    )
    return {
        "summary": summary,
        "evidence": [
            "Similar past cases: "
            + ", ".join(
                f"{c['case_id']} (amount {c['amount']:.2f}, fraud={c['is_fraud']})"
                for c in cases
            )
        ],
        "risk_factors": [f"{fraud_cases} of {len(cases)} similar past cases were fraud"],
        "recommended_action": action,
        # Only what the one-shot method actually retrieved: the alert row
        # basics and the similar cases. The estimated median is NOT in here,
        # so the grounding checker flags it as unsupported.
        "tool_facts": {
            "alert": {
                "transaction_id": facts["transaction_id"],
                "amount": facts["amount"],
                "channel": facts["channel"],
            },
            "similar_cases": cases,
        },
        "derived_numbers": [fraud_cases, len(cases)],
        "plan": ["1. similar_cases retrieval", "2. One-shot note"],
        "trace": [{"step": "1. similar_cases retrieval", "tool": "similar_cases"},
                  {"step": "2. One-shot note", "tool": "report"}],
    }


def format_report(report):
    lines = ["## Summary", report["summary"], "", "## Evidence"]
    lines += [f"- {e}" for e in report["evidence"]]
    lines += ["", "## Risk factors"]
    lines += [f"- {r}" for r in report["risk_factors"]]
    lines += ["", "## Recommended action", report["recommended_action"]]
    return "\n".join(lines)
