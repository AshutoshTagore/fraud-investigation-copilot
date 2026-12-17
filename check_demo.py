"""Demo: watch the grounding checker catch a made-up number.

Run:  python check_demo.py
We take the real TXN009 report, secretly change 7305 to 99999 (the kind of
thing an LLM might invent), and the checker should flag 99999.
"""

from src.agent import format_report, investigate
from src.grounding import check_report
from src.tools import load_db

conn = load_db("data/transactions.csv")
report = investigate(conn, "TXN009")
text = format_report(report)

real = check_report(text, report["tool_facts"], report["derived_numbers"])
print("Real report:   ", real)

fake_text = text.replace("7305.00", "99999.00")
fake = check_report(fake_text, report["tool_facts"], report["derived_numbers"])
print("Tampered report:", fake)
print()
print("99999 appears in the report but in no tool output, so it is flagged.")
