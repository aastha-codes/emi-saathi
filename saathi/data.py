"""Synthetic loan book. Every name, number and account here is made up."""
import csv
import os
from datetime import date, timedelta

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(HERE, "data", "borrowers.csv")

INT_FIELDS = ("emi", "days_past_due", "late_fee", "birth_year", "past_bounces", "calls_today")


def load_borrowers(path: str = CSV_PATH) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in INT_FIELDS:
            r[k] = int(r[k])
        r["first_name"] = r["name"].split()[0]
    return rows


def loan_facts(b: dict, today: date) -> dict:
    """What the core banking system would return for this loan (the 'get_loan_status' tool)."""
    due = today - timedelta(days=b["days_past_due"])
    return {
        "loan_id": b["loan_id"],
        "loan_type": b["loan_type"],
        "emi": b["emi"],
        "late_fee": b["late_fee"],
        "total_due": b["emi"] + b["late_fee"],
        "due_date": due,
        "days_past_due": b["days_past_due"],
        "bucket": "SMA-0 (1-30 days)" if b["days_past_due"] <= 30 else "SMA-1 (31-60 days)",
    }


def inr(n: float) -> str:
    """Indian digit grouping: 118400 -> ₹1,18,400."""
    n = int(round(n))
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    return ("-" if n < 0 else "") + "₹" + s
