"""Run one investigation:  python main.py TXN009

TXN009 is a fraud alert in the sample data, TXN001 is a normal one.
After the report, the grounding checker verifies every number in it.
"""

import sys

from src.agent import format_report, investigate
from src.grounding import check_report
from src.tools import load_db


def main():
    alert_id = sys.argv[1] if len(sys.argv) > 1 else "TXN009"
    conn = load_db("data/transactions.csv")
    report = investigate(conn, alert_id)
    text = format_report(report)
    print(text)

    result = check_report(text, report["tool_facts"], report["derived_numbers"])
    print()
    if result["unsupported"]:
        print(f"Grounding check: FAILED - unsupported numbers: {result['unsupported']}")
    else:
        print(f"Grounding check: PASSED - all {result['checked']} numbers trace back to tool facts")


if __name__ == "__main__":
    main()
