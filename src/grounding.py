"""Grounding checker: is every number in the report real?

Idea in one line: tools return facts, the report is written from those facts,
so every number in the report must appear in a tool's output (or be a simple
count we derived from it, like "3 of 3 similar cases"). If a number appears
in the report but nowhere in the facts, someone made it up - flag it.

This matters most when an LLM writes the report, because LLMs sometimes
invent numbers that sound right. The checker catches that before a human
ever sees the report.
"""

import re

NUMBER_PATTERN = re.compile(r"\d+(?:\.\d+)?")


def extract_numbers(text):
    """All numbers written in a piece of text, as floats."""
    return [float(n) for n in NUMBER_PATTERN.findall(text)]


def collect_fact_numbers(value):
    """Every number hiding inside tool outputs (dicts, lists, strings)."""
    numbers = []
    if isinstance(value, bool):
        pass  # True/False are labels, not numbers to verify
    elif isinstance(value, (int, float)):
        numbers.append(float(value))
    elif isinstance(value, str):
        numbers += extract_numbers(value)
    elif isinstance(value, dict):
        for v in value.values():
            numbers += collect_fact_numbers(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            numbers += collect_fact_numbers(v)
    return numbers


def check_report(report_text, tool_facts, derived_numbers=()):
    """Return {'checked': n, 'unsupported': [numbers not found in facts]}."""
    allowed = collect_fact_numbers(tool_facts) + [float(d) for d in derived_numbers]
    report_numbers = extract_numbers(report_text)
    unsupported = [
        n
        for n in report_numbers
        if not any(abs(n - a) < 0.01 for a in allowed)
    ]
    return {"checked": len(report_numbers), "unsupported": unsupported}
