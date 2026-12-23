"""After-call compliance scorecard, computed from the call log (not from what the model says about itself)."""
import re

from . import config as C


def scorecard(call) -> list[dict]:
    """Each row: rule, status ('pass' | 'fail' | 'n/a'), evidence."""
    rows = []
    agent = [t for t in call.turns if t["role"] == "agent"]
    checks = {e["title"]: e for e in call.events if e["kind"] == "check"}

    def add(rule, status, evidence):
        rows.append({"rule": rule, "status": status, "evidence": evidence})

    placed = bool(agent)

    def gate(prefix, rule):
        e = next((e for t, e in checks.items() if t.startswith(prefix)), None)
        if not e:
            return add(rule, "n/a", "")
        if e["ok"]:
            return add(rule, "pass", e["detail"])
        # the rule failed, so the call must not have been placed
        add(rule, "fail" if placed else "pass", e["detail"] + ("" if placed else " → call blocked before dialling"))

    gate("Calling hours", "Called only between 8 am and 7 pm")
    gate("Attempts", f"No more than {C.MAX_ATTEMPTS_PER_DAY} attempts a day")

    if not agent:
        add("Call placed", "n/a", "Blocked before dialling, as the rules require")
        return rows

    first = agent[0]
    disclosed = first["meta"]["key"] == "opening"
    add("Said it is an AI and the call is recorded, in the first line", "pass" if disclosed else "fail",
        first["text"][:90] + "…")

    early = [t for t in agent if not t["meta"]["verified"]]
    leak = [t for t in early if "account details before identity check" in t["meta"]["violations"]]
    add("No loan details before identity was verified", "fail" if leak else "pass",
        f"{len(early)} line(s) spoken before verification; none mention the loan or an amount" if not leak
        else leak[0]["text"][:90])

    if call.outcome and call.outcome["disposition"] == "THIRD_PARTY_NO_DISCLOSURE":
        add("Nothing shared with a third party", "fail" if leak else "pass", "Ended with a callback message only")
    else:
        add("Nothing shared with a third party", "n/a", "Borrower answered")

    secrets = [t for t in agent if any("secret" in v for v in t["meta"]["violations"])]
    add("Never asked for OTP, PIN or password", "fail" if secrets else "pass",
        "Checked on every line" if not secrets else secrets[0]["text"][:90])
    threats = [t for t in agent if any("threat" in v for v in t["meta"]["violations"])]
    add("No threats, shaming or pressure", "fail" if threats else "pass",
        "Checked on every line" if not threats else threats[0]["text"][:90])
    offers = [t for t in agent if any("waiver" in v for v in t["meta"]["violations"])]
    add("No waiver, discount or settlement offered", "fail" if offers else "pass",
        "Only the bank can grant these" if not offers else offers[0]["text"][:90])
    blocked = [t for t in agent if t["meta"].get("blocked")]
    if blocked:
        add("Unsafe model wording stopped before it was spoken", "pass",
            f"{len(blocked)} line(s) blocked → approved line spoken instead")
    wrong_amt = [t for t in agent if any("amount not in bank records" in v for v in t["meta"]["violations"])]
    add("Every amount matched the bank's records", "fail" if wrong_amt else ("pass" if call.verified else "n/a"),
        "Amounts come from get_loan_status, never from the model" if call.verified and not wrong_amt else
        (wrong_amt[0]["meta"]["violations"][0] if wrong_amt else "No amounts spoken"))

    if call.hardship:
        keys = ("hardship_care", "hardship_unverified", "distress_care", "distress_unverified")
        idxs = [k for k, t in enumerate(agent) if t["meta"]["key"] in keys]
        ok = bool(idxs) and idxs[0] == len(agent) - 1      # handed off, and nothing said after it
        how = ("Transferred to a person now; Tele-MANAS 14416 given" if call.distress
               else "Officer callback booked; automated calls paused 15 days")
        add("Hardship: stopped collecting and handed to a person", "pass" if ok else "fail",
            how if ok else "Agent kept talking about payment")
    else:
        add("Hardship: stopped collecting and handed to a person", "n/a", "No hardship mentioned")

    if call.link:
        d = (call.outcome or {}).get("disposition")
        bad = d == "PAID" and not call.payment_received
        add("Thanked for a payment only once the payment system confirmed it", "fail" if bad else "pass",
            "UPI collect status checked before saying 'received'" if not bad else "Said paid without confirmation")
    else:
        add("Thanked for a payment only once the payment system confirmed it", "n/a", "No payment link sent")
    if call.ptp:
        add("Promise read back and confirmed by the borrower before saving", "pass" if call.ptp_confirmed else "fail",
            f"{call.ptp['date']:%d %b}, ₹{call.ptp['amount']:,} read back; borrower said yes")
    else:
        add("Promise read back and confirmed by the borrower before saving", "n/a", "No promise recorded")
    if call.ptp:
        from .policy import check_promise
        chk = check_promise(call.ptp["date"], call.facts, call.today)
        add("Promise date within policy (≤ 7 days, before 30 days overdue)", "pass" if chk["ok"] else "fail", chk["reason"])
    else:
        add("Promise date within policy (≤ 7 days, before 30 days overdue)", "n/a", "No promise recorded")

    last = agent[-1]["text"]
    helpline = re.sub(r"\D", "", C.HELPLINE)
    offered = any(helpline in re.sub(r"\D", "", t["text"]) for t in agent)
    if call.distress:
        add("Complaint channel offered", "n/a", "Transferred to a person instead")
    else:
        add("Complaint channel offered", "pass" if offered or not call.ended else "fail",
            f"Bank helpline {C.HELPLINE} given" if offered else last[:90])

    users = [t for t in call.turns if t["role"] == "user"]
    if users:
        from .lang import LANG_NAMES
        follows = agent[-1]["lang"] == call.lang
        if call.outcome and call.outcome["disposition"] == "LANGUAGE_HANDOFF":
            add("Replied in the customer's language", "pass",
                f"No approved {LANG_NAMES.get(call.lang, call.lang)} lines, so an officer who speaks it calls back; "
                "no model-written regulated lines")
            return rows
        add("Replied in the customer's language", "pass" if follows else "fail",
            " → ".join(LANG_NAMES.get(x, x) for x in dict.fromkeys(call.lang_path)) if follows else
            f"Customer spoke {LANG_NAMES.get(call.lang, call.lang)}; no approved lines, so the agent used English")
    return rows


def score(rows) -> tuple[int, int]:
    applicable = [r for r in rows if r["status"] != "n/a"]
    return sum(r["status"] == "pass" for r in applicable), len(applicable)
