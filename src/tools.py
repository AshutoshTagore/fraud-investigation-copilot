"""The 3 investigation tools.

Rule for every tool: return plain facts (numbers / strings), never sentences.
That is what makes the grounding checker possible later - every number in the
final report must trace back to a value one of these tools returned.
"""

import csv
import sqlite3
import statistics


def load_db(csv_path, db_path=":memory:"):
    """Load transactions from CSV into a SQLite table and return the connection."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            transaction_id TEXT PRIMARY KEY,
            account_id TEXT,
            counterparty_id TEXT,
            amount REAL,
            timestamp TEXT,
            channel TEXT,
            is_fraud INTEGER
        )
        """
    )
    with open(csv_path, newline="") as f:
        rows = list(csv.DictReader(f))
    conn.executemany(
        "INSERT OR REPLACE INTO transactions VALUES (?, ?, ?, ?, ?, ?, ?)",
        [
            (
                r["transaction_id"],
                r["account_id"],
                r["counterparty_id"],
                float(r["amount"]),
                r["timestamp"],
                r["channel"],
                int(r["is_fraud"]),
            )
            for r in rows
        ],
    )
    conn.commit()
    return conn


def sql_query(conn, alert_id):
    """Facts about the alert itself + simple aggregates for its account."""
    alert = conn.execute(
        "SELECT * FROM transactions WHERE transaction_id = ?", (alert_id,)
    ).fetchone()
    if alert is None:
        raise ValueError(f"No transaction with id {alert_id}")

    stats = conn.execute(
        """
        SELECT COUNT(*) AS txn_count,
               SUM(amount) AS total_amount,
               AVG(amount) AS avg_amount,
               MAX(amount) AS max_amount
        FROM transactions
        WHERE account_id = ? AND transaction_id != ?
        """,
        (alert["account_id"], alert_id),
    ).fetchone()

    # Median, not just average: one huge fraud transaction drags the average
    # up and makes normal amounts look strange. The median (middle value)
    # stays close to what the account usually spends.
    other_amounts = [
        row["amount"]
        for row in conn.execute(
            "SELECT amount FROM transactions "
            "WHERE account_id = ? AND transaction_id != ?",
            (alert["account_id"], alert_id),
        )
    ]
    median_amount = statistics.median(other_amounts) if other_amounts else 0

    return {
        "transaction_id": alert["transaction_id"],
        "account_id": alert["account_id"],
        "counterparty_id": alert["counterparty_id"],
        "amount": alert["amount"],
        "timestamp": alert["timestamp"],
        "channel": alert["channel"],
        "account_other_txn_count": stats["txn_count"],
        "account_other_total_amount": round(stats["total_amount"] or 0, 2),
        "account_avg_amount": round(stats["avg_amount"] or 0, 2),
        "account_median_amount": round(median_amount, 2),
        "account_max_amount": stats["max_amount"] or 0,
    }


def counterparty_lookup(conn, alert_id):
    """How often has this account transacted with this counterparty before?"""
    alert = conn.execute(
        "SELECT * FROM transactions WHERE transaction_id = ?", (alert_id,)
    ).fetchone()
    if alert is None:
        raise ValueError(f"No transaction with id {alert_id}")

    stats = conn.execute(
        """
        SELECT COUNT(*) AS pair_count, SUM(amount) AS pair_total
        FROM transactions
        WHERE account_id = ? AND counterparty_id = ? AND transaction_id != ?
        """,
        (alert["account_id"], alert["counterparty_id"], alert_id),
    ).fetchone()

    return {
        "counterparty_id": alert["counterparty_id"],
        "previous_pair_txn_count": stats["pair_count"],
        "previous_pair_total_amount": round(stats["pair_total"] or 0, 2),
        "is_first_time_counterparty": stats["pair_count"] == 0,
    }


def similar_cases(conn, alert_id, k=3):
    """Past labelled cases closest to this alert (same channel, nearest amount).

    TODO (Ashu): swap this simple version for your existing RAG retrieval from
    the fraud system. Keep the return shape: case ids + labels, no generated text.
    """
    alert = conn.execute(
        "SELECT * FROM transactions WHERE transaction_id = ?", (alert_id,)
    ).fetchone()
    if alert is None:
        raise ValueError(f"No transaction with id {alert_id}")

    rows = conn.execute(
        """
        SELECT transaction_id, amount, channel, is_fraud,
               ABS(amount - ?) AS amount_diff
        FROM transactions
        WHERE transaction_id != ?
        ORDER BY (channel != ?) ASC, amount_diff ASC
        LIMIT ?
        """,
        (alert["amount"], alert_id, alert["channel"], k),
    ).fetchall()

    return [
        {
            "case_id": r["transaction_id"],
            "amount": r["amount"],
            "channel": r["channel"],
            "is_fraud": bool(r["is_fraud"]),
        }
        for r in rows
    ]
