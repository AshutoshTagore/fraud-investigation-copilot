"""Generate the synthetic sample dataset (deterministic, seed fixed).

The data is SYNTHETIC - invented for development and evaluation, not real
bank data. Normal transactions: small amounts to repeat counterparties.
Fraud transactions: large amounts to first-time counterparties, late night.
That pattern is exactly what the 3 tools are built to catch, so evaluation
numbers on this data are optimistic - the report says so honestly.

Run:  python generate_data.py   (rewrites data/transactions.csv)
"""

import csv
import random

random.seed(42)

rows = []
txn = 1

# 20 accounts, each with 8-12 normal transactions to 3 repeat counterparties
for acc in range(100, 120):
    account = f"ACC{acc}"
    counterparties = [f"CP{200 + acc * 3 + i}" for i in range(3)]
    base = random.choice([400, 700, 1200, 2500])
    for _ in range(random.randint(8, 12)):
        amount = round(base * random.uniform(0.5, 1.8))
        # occasional large but genuine payment (rent / fees) to a repeat
        # counterparty - an amount-only rule will wrongly hold these
        if random.random() < 0.08:
            amount = random.randint(12000, 30000)
        day = random.randint(1, 10)
        hour = random.randint(8, 21)
        rows.append(
            [
                f"TXN{txn:03d}",
                account,
                random.choice(counterparties),
                amount,
                f"2026-12-{day:02d}T{hour:02d}:{random.randint(0, 59):02d}:00",
                random.choice(["UPI", "UPI", "UPI", "NEFT"]),
                0,
            ]
        )
        txn += 1
    # 1 fraud transaction for half the accounts: large, first-time, late night
    if acc % 2 == 0:
        rows.append(
            [
                f"TXN{txn:03d}",
                account,
                f"CP{900 + acc}",
                round(base * random.uniform(8, 35)),
                f"2026-12-{random.randint(1, 10):02d}T23:{random.randint(30, 59):02d}:00",
                "UPI",
                1,
            ]
        )
        txn += 1

with open("data/transactions.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(
        ["transaction_id", "account_id", "counterparty_id", "amount",
         "timestamp", "channel", "is_fraud"]
    )
    writer.writerows(rows)

fraud = sum(r[6] for r in rows)
print(f"Wrote {len(rows)} synthetic transactions ({fraud} fraud, {len(rows) - fraud} normal)")
