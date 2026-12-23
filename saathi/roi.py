"""Same formulas as the Task 1 case study (page 4, use case #4), so the numbers tie out."""
CR = 1e7

BASE = dict(acc=3, hum=120, mins=6, rate=3.15, tel=0.4, share=70, roll=1.0, bal=1.5, pd=20, lgd=60, fix=3)


def emi_value(acc, hum, mins, rate, tel, share, roll, bal, pd, lgd, fix) -> dict:
    """acc: lakh accounts entering 1-30 DPD a month; hum: ₹ cost of human contact per account; mins: AI minutes
    per account a month; rate/tel: ₹ per minute; share: % of accounts the agent handles without a person (its own retries included);
    roll: percentage-point fall in roll-forward to 31+ DPD; bal: ₹ lakh average balance; pd/lgd: %; fix: ₹ cr a year."""
    ai_per_acc = mins * (rate + tel)
    handled = acc * 1e5 * share / 100 * 12
    staff_saved = handled * hum
    spend = acc * 1e5 * 12 * ai_per_acc
    kept = roll / 100 * acc * 1e5 * 12
    loss_avoided = kept * bal * 1e5 * pd / 100 * lgd / 100
    net = staff_saved + loss_avoided - spend - fix * CR
    net_no_roll = staff_saved - spend - fix * CR
    loss_per_pp = 1 / 100 * acc * 1e5 * 12 * bal * 1e5 * pd / 100 * lgd / 100
    # Roll-rate fall at which avoided credit loss alone pays for Sarvam + telephony + fixed cost
    # (i.e. counting no staff savings at all). Case-study base case: 0.16 points.
    breakeven_pp = (spend + fix * CR) / loss_per_pp if loss_per_pp else None
    return {
        "ai_per_account": ai_per_acc, "staff_saved_cr": staff_saved / CR, "loss_avoided_cr": loss_avoided / CR,
        "spend_cr": spend / CR, "fixed_cr": fix, "net_cr": net / CR, "net_no_roll_cr": net_no_roll / CR,
        "loans_kept_current": kept, "breakeven_roll_pp": breakeven_pp,
        "gross_to_spend": (staff_saved + loss_avoided) / (spend + fix * CR) if spend else None,
    }
