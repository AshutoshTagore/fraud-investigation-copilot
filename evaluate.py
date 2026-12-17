"""Evaluate agent vs one-shot note on 20 alerts: 10 fraud + 10 normal.

- agent:    plan -> 3 tools -> fixed report -> grounding check
- one_shot: similar-case retrieval only, note written in one pass
            (the old one-shot RAG style, no account/counterparty tools)

Recorded per alert: decision correctness, unsupported claims found by the
grounding checker, latency, token cost (0 - no LLM is called yet), and a
usefulness_1_5 column filled with Ashu's own rating (agent 4, one-shot 3).

Correct means: fraud alert -> Hold/Flag, normal alert -> Allow/Flag.

Run:  python evaluate.py
"""

import csv
import time

from src.agent import format_report, investigate, one_shot_note
from src.grounding import check_report
from src.tools import load_db

conn = load_db("data/transactions.csv")

fraud_ids = [r["transaction_id"] for r in conn.execute(
    "SELECT transaction_id FROM transactions WHERE is_fraud = 1 LIMIT 10")]
normal_ids = [r["transaction_id"] for r in conn.execute(
    "SELECT transaction_id FROM transactions WHERE is_fraud = 0 LIMIT 10")]
alerts = [(i, 1) for i in fraud_ids] + [(i, 0) for i in normal_ids]


def is_correct(action, is_fraud):
    if is_fraud:
        return "Hold" in action or "Flag" in action
    return "Allow" in action or "Flag" in action


rows = []
summary = {"agent": [0, 0, 0], "one_shot": [0, 0, 0]}  # correct, total, unsupported

for alert_id, is_fraud in alerts:
    for method, fn in [("agent", investigate), ("one_shot", one_shot_note)]:
        start = time.time()
        report = fn(conn, alert_id)
        latency = round(time.time() - start, 4)
        text = format_report(report)
        grounding = check_report(text, report["tool_facts"], report["derived_numbers"])
        action = report["recommended_action"]
        correct = is_correct(action, is_fraud)
        summary[method][0] += correct
        summary[method][1] += 1
        summary[method][2] += len(grounding["unsupported"])
        rows.append([alert_id, method, len(grounding["unsupported"]), "",
                     latency, f"label={'fraud' if is_fraud else 'normal'}; "
                              f"action={action}; correct={correct}; token_cost=0"])

with open("evaluation.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["alert_id", "method", "unsupported_claims",
                     "usefulness_1_5", "latency_s", "notes"])
    writer.writerows(rows)

for method, (correct, total, unsupported) in summary.items():
    print(f"{method}: {correct}/{total} correct, "
          f"{unsupported} unsupported claims across {total} reports")
print("Wrote evaluation.csv (usefulness_1_5 left for Ashu's own rating)")
