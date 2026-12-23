"""A simulated day's campaign (8 am-7 pm) for the supervisor view. Rates are illustrations, tuned so that about 70%
of accounts are handled without a person, as the case study assumes; clearly labelled as simulated in the app."""
import random

# share of attempted accounts, by outcome (sums to 1)
MIX = [
    ("Promise to pay recorded", 0.35, "good"),
    ("Paid on the call (confirmed)", 0.15, "good"),
    ("Part-payment link + promise for the rest", 0.04, "good"),
    ("Not reached after 3 tries → person", 0.15, "neutral"),
    ("Busy: callback scheduled", 0.08, "neutral"),
    ("Someone else answered: nothing disclosed", 0.06, "neutral"),
    ("Could not verify: nothing disclosed", 0.02, "neutral"),
    ("Hardship: handed to an officer", 0.05, "care"),
    ("Asked for a person: callback booked", 0.04, "care"),
    ("Dispute logged, calls paused", 0.02, "care"),
    ("Refused: no promise", 0.04, "bad"),
]
FIRST = ["Amit", "Priya", "Ravi", "Sneha", "Imran", "Kavya", "Suresh", "Anjali", "Vikram", "Meena", "Arif", "Divya",
         "Naveen", "Pallavi", "Gopal", "Rekha", "Harish", "Swathi", "Manoj", "Farah"]
LAST = ["Sharma", "Reddy", "Yadav", "Naidu", "Khan", "Gupta", "Rao", "Mishra", "Patel", "Kumar", "Singh", "Goud"]
LANGS = [("Hindi", 0.6), ("Telugu", 0.3), ("English", 0.1)]     # the pilot: Hindi, Telugu, English in two states


def campaign(n: int = 500, seed: int = 11) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    labels = [m[0] for m in MIX]
    weights = [m[1] for m in MIX]
    tone = {m[0]: m[2] for m in MIX}
    for k in range(n):
        out = rng.choices(labels, weights)[0]
        lang = rng.choices([l for l, _ in LANGS], [w for _, w in LANGS])[0]
        reached = not out.startswith("Not reached")
        mins = round(rng.uniform(1.6, 4.2), 1) if reached else round(rng.uniform(0.3, 0.6), 1)
        emi = rng.choice([3200, 4500, 5600, 6800, 8400, 9900, 12500, 15800, 18400])
        rows.append({
            "loan_id": f"UB{20000 + k}",
            "borrower": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
            "language": lang, "outcome": out, "tone": tone[out], "minutes": mins, "emi": emi,
            "dpd": rng.randint(1, 29), "compliance": "12/12" if reached else "n/a",
        })
    return rows
