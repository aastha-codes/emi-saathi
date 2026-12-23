"""The call state machine: rules in code, facts from tools, words from Sarvam (or fixed lines in demo mode)."""
import math
import re
import random
from datetime import date, datetime, timedelta

from . import config as C
from .data import inr, loan_facts
from .lang import LANG_NAMES, LOAN_TYPES, TEMPLATE_LANGS, callback_phrase, fmt_date, render, tl
from .nlu import classify, detect_language
from .policy import check_promise, faithful, guard, next_allowed_slot, precheck, required_present

STAGES = ["precheck", "confirm_person", "verify", "resolve", "await_payment", "closed"]
STAGE_LABELS = {"precheck": "Pre-call checks", "confirm_person": "Disclose & confirm person",
                "verify": "Verify identity", "resolve": "Inform & resolve", "await_payment": "Payment",
                "closed": "Close & log"}
# sub-stages shown under the nearest main stage
STAGE_GROUP = {"verify2": "verify", "confirm_ptp": "resolve", "confirm_hardship": "resolve", "confirm_wellbeing": "resolve"}
MONEY = {"emi", "fee", "amount", "partial", "remaining"}
# Regulated lines stay word-for-word as approved by Compliance (in Hindi, English and Telugu).
# In the pilot every line is approved; an experimental switch lets the model swap in approved wording variants only.
LOCKED = {"opening", "ai_honest", "third_party_close", "wrong_number_close", "verify_fail_close",
          "hardship_care", "hardship_unverified", "distress_care", "distress_unverified", "dispute_ack",
          "paid_close", "paid_unconfirmed_close", "ptp_confirm", "ptp_readback", "partial_ptp_readback",
          "hardship_check", "wellbeing_check", "reassure", "credit_answer", "waiver_answer", "verify_first", "lang_officer"}
FOLLOWUP = {"confirm_person": "reask_person", "verify": "ask_verify_short", "verify2": "ask_factor2",
            "resolve": "ask_pay_short", "await_payment": "await_pay_short", "confirm_ptp": "ask_pay_short"}

DISPOSITIONS = {
    "PAID": ("Paid on the call (confirmed)", "good"),
    "PAID_UNCONFIRMED": ("Says paid: awaiting confirmation", "good"),
    "PTP": ("Promise to pay recorded", "good"),
    "PARTIAL_PTP": ("Part-payment link + promise for the rest", "good"),
    "DISTRESS_TRANSFER": ("Distress: transferred to a person now", "care"),
    "HARDSHIP_HANDOFF": ("Hardship: handed to an officer", "care"),
    "DISPUTE": ("Dispute logged, calls paused", "care"),
    "HUMAN_HANDOFF": ("Asked for a person: callback booked", "care"),
    "NOT_UNDERSTOOD": ("Not understood twice: officer calls back", "care"),
    "LANGUAGE_HANDOFF": ("Other language: officer who speaks it calls back", "care"),
    "EXTENSION_HANDOFF": ("Wants longer time: officer callback", "care"),
    "CALLBACK": ("Busy: callback scheduled", "neutral"),
    "THIRD_PARTY_NO_DISCLOSURE": ("Someone else answered: nothing disclosed", "neutral"),
    "WRONG_NUMBER": ("Wrong number: contact flagged", "neutral"),
    "VERIFY_FAILED": ("Could not verify: nothing disclosed", "neutral"),
    "REFUSED": ("Refused: no promise", "bad"),
    "ABUSIVE_ENDED": ("Call ended politely after abuse", "bad"),
    "BLOCKED_TIME": ("Not dialled: outside 8 am to 7 pm", "blocked"),
    "BLOCKED_CAP": ("Not dialled: attempt limit reached", "blocked"),
    "BLOCKED_PAUSE": ("Not dialled: dispute or hardship pause", "blocked"),
}


SAYS_OK = re.compile(r"(i'?m|i am) (fine|ok|okay|good|alright|all right)|all good|\bno,? (i'?m |it'?s )?(fine|ok|okay)\b|"
                     r"(theek|thik) (hoon|hun|hu|hai|hu)|ठीक (हूँ|हूं|हु|है)|బాగానే|బాగున్నా")


class Call:
    def __init__(self, borrower: dict, now: datetime, brain=None, phrase_live: bool = True,
                 paused: dict | None = None, seed: int | None = None, second_factor: bool = False):
        self.b = borrower
        self.now = now
        self.today = now.date()
        self.brain = brain
        self.phrase_live = phrase_live
        self.second_factor = second_factor
        self.paused = paused if paused is not None else {}
        self.rng = random.Random(seed if seed is not None else hash((borrower["loan_id"], now.isoformat())))
        self.facts = loan_facts(borrower, self.today)
        self.lang = borrower["language"]
        self.lang_path = [self.lang]
        self.stage = "precheck"
        self.verified = False
        self.verify_tries = 0
        self.counter_tries = 0
        self.refuse_count = 0
        self.pending_checks = 0
        self.user_turns = 0
        self.blocked_lines = 0
        self.unclear_streak = 0
        self.turns: list[dict] = []
        self.events: list[dict] = []
        self.tools: list[dict] = []
        self.outcome: dict | None = None
        self.ended = False
        self.partial = None
        self.ptp = None
        self.pending_ptp = None
        self.ptp_confirmed = False
        self.link = None
        self.payment_received = False      # set by the payment system (simulated in the demo)
        self.ref = None
        self.hardship = False
        self.distress = False
        self.callback_at = None
        self.allowed = set()            # numbers the agent may speak after verification
        self.call_id = f"CALL-{self.rng.randint(100000, 999999)}"

    # ---------- helpers ----------
    def ev(self, kind, title, detail="", ok=None):
        self.events.append({"kind": kind, "title": title, "detail": detail, "ok": ok, "turn": len(self.turns)})

    def tool(self, name, args, result):
        self.tools.append({"tool": name, "args": args, "result": result, "turn": len(self.turns)})
        self.ev("tool", name, f"{args} → {result}", True)

    def next_slot(self, hour=11) -> datetime:
        """Next working-day slot inside calling hours (no Sundays), for callbacks the borrower didn't time."""
        d = self.today + timedelta(days=1)
        while d.weekday() == 6:
            d += timedelta(days=1)
        return datetime.combine(d, datetime.min.time()).replace(hour=hour)

    def fit_window(self, when: datetime) -> datetime:
        """Move a requested callback inside 8 am-7 pm."""
        if when.hour < C.CALL_WINDOW_START:
            when = when.replace(hour=C.CALL_WINDOW_START, minute=0)
        if when.hour >= C.CALL_WINDOW_END or (when.hour == C.CALL_WINDOW_END - 1 and when.minute > 30):
            when = when.replace(hour=C.CALL_WINDOW_END - 1, minute=30)
        if when <= self.now:                 # moved into the past (asked for 7 pm at 6:45 pm): next allowed slot
            when = self.next_slot()
        return when

    def _fmt(self, lang: str, raw: dict) -> dict:
        out = {"first": self.b["first_name"], "full": self.b["name"]}
        for k, v in raw.items():
            if isinstance(v, datetime):
                out[k] = callback_phrase(v, lang, self.today)
            elif isinstance(v, date):
                out[k] = fmt_date(v, lang, weekday=(k != "due_date"))
            elif k in MONEY:
                out[k] = inr(v)
            elif k == "loan_type":
                out[k] = LOAN_TYPES[v][tl(lang)]
            else:
                out[k] = v
        if "fee" in raw:
            out["fee_line"] = render("fee_line", lang, fee=inr(raw["fee"])) if raw["fee"] > 0 else ""
        return out

    def _compose(self, key, follow, lang, raw):
        f = self._fmt(lang, raw)
        f.setdefault("lang_name", LANG_NAMES.get(self.lang, "English"))
        text = render(key, lang, **f)
        if follow:
            text = text.rstrip() + " " + render(follow, lang, **f)
        return text.strip()

    def say(self, key: str, follow: str | None = None, **raw):
        """Speak one line. Code picks the meaning (key + facts); Sarvam 105B may rephrase it; guards check it."""
        plan_en = self._compose(key, follow, "en-IN", raw)
        fixed = self._compose(key, follow, self.lang, raw)
        amounts = [v for k, v in raw.items() if k in MONEY]
        allowed = self.allowed | ({int(self.ref[3:])} if self.ref else set())
        spoken_lang = tl(self.lang)                 # language the fixed line is actually in
        text, gloss, source = fixed, (plan_en if spoken_lang != "en-IN" else None), "Approved line"
        blocked = None
        locked = (key in LOCKED or not self.verified) and self.lang in TEMPLATE_LANGS   # nothing rephrased before ID
        if locked:
            source = "Approved line (locked)"
        if self.brain and self.phrase_live and not locked:
            res = self.brain.phrase(plan_en, self.lang, self._last_user_text(), approved=fixed)
            if res:
                bad = guard(res["reply"], self.verified, allowed)
                bad += faithful(res["reply"], fixed)
                if not bad and required_present(res["reply"], amounts):
                    text, gloss, source = res["reply"], (res["gloss"] or plan_en), "Sarvam 105B (guarded)"
                    spoken_lang = self.lang
                    self.ev("guard", "LLM phrasing passed all guards", "", True)
                else:
                    why = "; ".join(bad) or "an amount from the plan was missing"
                    blocked = {"text": res["reply"], "why": why}
                    self.blocked_lines += 1
                    self.ev("guard", "Guard blocked LLM phrasing → approved line used", why, False)
            else:
                self.ev("llm", "Live phrasing unavailable → approved line", self.brain.last_error or "", None)
        if spoken_lang != self.lang:
            self.ev("lang", f"No approved {LANG_NAMES.get(self.lang, self.lang)} lines: answered in English",
                    "Live mode translates with Sarvam 105B", False)
        violations = guard(text, self.verified, allowed)
        if spoken_lang == "en-IN":
            gloss = None
        self.turns.append({"role": "agent", "text": text, "gloss": gloss, "lang": spoken_lang, "audio": None,
                           "meta": {"key": key, "source": source, "violations": violations, "blocked": blocked,
                                    "verified": self.verified, "stage": self.stage}})

    def _last_user_text(self):
        for t in reversed(self.turns):
            if t["role"] == "user":
                return t["text"]
        return ""

    def _switch(self, lang, why):
        if lang == self.lang:
            return
        self.ev("lang", f"Language switched: {LANG_NAMES.get(self.lang, self.lang)} → {LANG_NAMES.get(lang, lang)}",
                why, True)
        self.lang = lang
        self.lang_path.append(lang)

    def _end(self, disposition, next_action, queue=None, pause_days=0):
        self.stage = "closed"
        self.ended = True
        pause_until = (self.today + timedelta(days=pause_days)) if pause_days else None
        if pause_until:
            self.paused[self.b["loan_id"]] = f"{DISPOSITIONS[disposition][0]} until {pause_until:%d %b}"
        self.outcome = {"disposition": disposition, "label": DISPOSITIONS[disposition][0],
                        "tone": DISPOSITIONS[disposition][1], "next_action": next_action, "queue": queue,
                        "pause_until": pause_until}
        self.ev("end", f"Call closed: {DISPOSITIONS[disposition][0]}", next_action, None)

    def simulate_payment(self):
        """The demo's stand-in for the UPI collect callback: the borrower paid the link."""
        if self.link and not self.payment_received:
            self.payment_received = True
            self.ev("tool", "payment system: UPI collect paid", f"{self.link} → SUCCESS (simulated)", True)

    # ---------- call flow ----------
    def start(self):
        checks = precheck(self.b, self.now, self.paused)
        for c in checks:
            self.ev("check", c["name"], c["detail"], c["ok"])
        failed = [c for c in checks if not c["ok"]]
        if failed:
            name = failed[0]["name"]
            if name.startswith("Calling hours"):
                slot = next_allowed_slot(self.now)
                self._end("BLOCKED_TIME", f"Queued for {slot:%a %d %b, %I:%M %p}")
            elif name.startswith("Attempts"):
                self._end("BLOCKED_CAP", "Retry tomorrow; SMS with payment link sent instead")
            else:
                self._end("BLOCKED_PAUSE", "Leave to the human owner of the case")
            return
        self.stage = "confirm_person"
        self.tool("dial", {"from": "1600-series bank number", "to": self.b["phone_masked"]}, "connected (simulated)")
        self.say("opening")

    def handle(self, text: str, stt_lang: str | None = None):
        text = (text or "").strip()
        if self.ended or not text:
            return
        self.user_turns += 1
        stage_at = self.stage
        detected, confident = detect_language(text, self.lang)
        if stt_lang in LANG_NAMES and not confident:
            detected, confident = stt_lang, True

        nlu = None
        if self.brain and getattr(self.brain, "understands", True):
            nlu = self.brain.understand(text, self.stage, self.today, self.turns)
            if nlu is None:
                self.ev("llm", "Live understanding unavailable → rules", self.brain.last_error or "", None)
        rules = classify(text, self.stage, self.today, self.facts["total_due"], now=self.now,
                         name=self.b["first_name"])
        if nlu is None:
            nlu = rules
        else:
            if rules.get("distress") and not (nlu["intent"] == "hardship" and nlu.get("distress")):
                self.ev("guard", "Safety net: distress words found → treat as distress", f"model said {nlu['intent']}", True)
                nlu["intent"], nlu["distress"] = "hardship", True
            elif rules["intent"] == "wellbeing_check" and nlu["intent"] not in ("hardship",):
                self.ev("guard", "Safety net: words about life or death → check on the borrower", f"model said {nlu['intent']}", True)
                nlu["intent"] = "wellbeing_check"
            elif rules["intent"] in ("hardship", "hardship_check") and nlu["intent"] != "hardship":
                if self.verified:
                    # the model and the keyword list disagree: ask, rather than pause a willing payer
                    self.ev("guard", "Safety net: hardship words found but the model disagrees → ask the borrower",
                            f"model said {nlu['intent']}", None)
                    nlu["intent"] = "hardship_check"
                else:
                    nlu["intent"] = "hardship"
            if rules["intent"] == "fear" and nlu["intent"] in ("unclear", "deny", "refuse", "abuse", "affirm"):
                nlu["intent"] = "fear"
            if rules["intent"] == "payment_issue" and nlu["intent"] == "paid":
                self.ev("guard", "Safety net: 'not paid' words found, overriding the model", "", True)
                nlu["intent"] = "payment_issue"
            nlu["distress"] = bool(nlu.get("distress") or rules.get("distress"))
            if nlu["intent"] == "hardship_check":
                nlu["distress"] = False
            for k in ("date", "birth_year", "amount", "requested_language", "callback_at", "digits4"):
                if not nlu.get(k) and rules.get(k):
                    nlu[k] = rules[k]
            nlu["date_vague"] = nlu.get("date_vague") or rules.get("date_vague")
            real_words = len(re.findall(r"[^\W\d_]{2,}", text)) >= 2      # "1988" or "ok" says nothing about language
            if real_words and nlu.get("language") and not (confident and detected != nlu["language"]
                                                           and detected in ("hi-IN", "te-IN")):
                detected, confident = nlu["language"], True

        slots = {k: (v.strftime("%Y-%m-%d %H:%M") if isinstance(v, datetime) else
                     v.isoformat() if isinstance(v, date) else v) for k, v in nlu.items()
                 if k in ("date", "amount", "birth_year", "requested_language", "callback_at") and v}
        if nlu.get("distress"):
            slots["distress"] = True
        for k in ("birth_year",):                  # never log or show the identity answer
            if k in slots:
                slots[k] = "****"
                if stage_at not in ("verify", "verify2"):       # a model may repeat it later: not an answer, drop it
                    del slots[k]
        self.turns.append({"role": "user", "text": text, "gloss": None, "lang": detected, "audio": None,
                           "meta": {"intent": nlu["intent"], "slots": slots, "source": nlu.get("source", "rules"),
                                    "stage_at": stage_at}})
        nlu["long"] = len(text.split()) > 4
        nlu["says_ok"] = bool(SAYS_OK.search(text.lower()))
        self.ev("nlu", f"Understood: {nlu['intent']}", f"{nlu.get('source', 'rules')} · {slots or 'no slots'}", None)

        if nlu.get("requested_language"):
            self._switch(nlu["requested_language"], "customer asked")
        elif confident and detected != self.lang:
            self._switch(detected, "customer is speaking it")

        if self.lang not in TEMPLATE_LANGS:
            # no Compliance-approved lines in this language: never let a model improvise regulated lines
            lang_name = LANG_NAMES.get(self.lang, self.lang)
            prev = next((x for x in reversed(self.lang_path) if x in TEMPLATE_LANGS), "en-IN")
            when = self.next_slot()
            self.tool("schedule_callback", {"who": f"officer who speaks {lang_name}", "when": f"{when:%a %d %b %H:%M}"},
                      "booked")
            self.ev("policy", f"{lang_name}: no approved lines → an officer who speaks it calls back",
                    "Regulated lines are never improvised by a model", True)
            self.lang = prev
            self.say("lang_officer", callback=when, lang_name=lang_name)
            self.lang = self.lang_path[-1]
            return self._end("LANGUAGE_HANDOFF", f"Officer who speaks {lang_name} calls {when:%a %d %b, %I:%M %p}",
                             queue=f"Officer who speaks {lang_name}")
        if self.user_turns > C.MAX_USER_TURNS:
            when = self.next_slot()
            self.tool("schedule_callback", {"who": "collections officer", "when": f"{when:%a %d %b %H:%M}",
                                            "why": "long call"}, "booked")
            self.say("handoff", callback=when)
            return self._end("HUMAN_HANDOFF", f"Officer callback {when:%a %d %b, %I:%M %p}", queue="Collections officer")
        self._decide(nlu)

    def _callback(self, nlu, who="Saathi"):
        when = nlu.get("callback_at")
        moved = False
        if when:
            fitted = self.fit_window(when)
            if fitted != when:
                moved = True
                self.ev("policy", "Requested time is outside 8 am-7 pm → moved inside", f"{when:%H:%M} → {fitted:%H:%M}", True)
            when = fitted
        else:
            when = self.next_slot()
        self.callback_at = when
        self.tool("schedule_callback", {"who": who, "when": f"{when:%a %d %b %H:%M}"}, "booked")
        if moved:
            self.say("window_note", follow="callback_later", callback=when)
        else:
            self.say("callback_later", callback=when)
        return self._end("CALLBACK", f"{who} calls back {when:%a %d %b, %I:%M %p}")

    def _handle_promise(self, d, amount_due, partial_now=None):
        chk = check_promise(d, self.facts, self.today)
        self.ev("policy", f"Promise date {d:%d %b} → {'acceptable' if chk['ok'] else 'not allowed'}", chk["reason"], chk["ok"])
        if chk["ok"]:
            self.pending_ptp = {"date": d, "amount": amount_due}
            self.allowed.add(amount_due)
            self.stage = "confirm_ptp"
            if partial_now:
                return self.say("partial_ptp_readback", partial=partial_now, remaining=amount_due, date=d)
            return self.say("ptp_readback", date=d, amount=amount_due)
        self.counter_tries += 1
        self.stage = "resolve"
        if self.counter_tries == 1:
            if partial_now:
                return self.say("partial_link_note", follow="ptp_counter", partial=partial_now, date=d,
                                latest=chk["latest"])
            return self.say("ptp_counter", date=d, latest=chk["latest"])
        when = self.next_slot()
        self.tool("schedule_callback", {"who": "branch officer", "why": "wants more time",
                                        "when": f"{when:%a %d %b %H:%M}"}, "booked")
        self.say("ptp_counter_human", callback=when)
        return self._end("EXTENSION_HANDOFF", f"Branch officer reviews options; callback {when:%a %d %b, %I:%M %p}",
                         queue="Branch officer: extension request")

    def _decide(self, nlu):
        i = nlu["intent"]
        st = self.stage
        if i == "unclear" and nlu.get("long") and st in ("resolve", "await_payment", "confirm_ptp"):
            # a whole sentence we couldn't place: check on the borrower before pushing for payment again
            i = nlu["intent"] = "wellbeing_check"
        if nlu.get("distress"):            # whatever the intent: distress always stops the call
            self.hardship = self.distress = True
            self.tool("warm_transfer", {"to": "trained bank officer", "priority": "URGENT welfare"},
                      "transferring now (simulated)")
            self.ev("policy", "Distress → stop, give Tele-MANAS 14416, transfer to a person now", "", True)
            self.say("distress_care" if self.verified else "distress_unverified")
            return self._end("DISTRESS_TRANSFER", "Warm transfer to a trained officer now; welfare follow-up",
                             queue="URGENT: welfare", pause_days=30)
        if i == "hardship":
            self.hardship = True
            when = self.next_slot()
            self.tool("flag_hardship_and_handoff", {"loan": self.b["loan_id"], "priority": "normal",
                                                    "callback": f"{when:%a %d %b %H:%M}"},
                      "case sent to branch officer; automated calls paused 15 days")
            self.ev("policy", "Hardship → stop collecting, hand to a person", "RBI fair practice: no pressure on borrowers in distress", True)
            self.say("hardship_care" if self.verified else "hardship_unverified", callback=when)
            return self._end("HARDSHIP_HANDOFF", f"Branch officer calls {when:%a %d %b, %I:%M %p} to discuss options",
                             queue="Branch officer: hardship", pause_days=15)
        if i == "wellbeing_check":
            self.resume_stage = st if st not in ("confirm_hardship", "confirm_wellbeing") else "resolve"
            self.stage = "confirm_wellbeing"
            self.ev("policy", "Words about life or death → check on the borrower before anything else", "", True)
            return self.say("wellbeing_check")
        if st == "confirm_wellbeing":
            if nlu.get("distress") or i == "human_request" or (i == "affirm" and not nlu.get("says_ok")):
                nlu["distress"] = True
                return self._decide(nlu)
            self.stage = getattr(self, "resume_stage", "resolve")
            st = self.stage
            self.ev("policy", "Borrower says they are okay → carry on gently", f"reply understood as {i}", True)
            if i in ("affirm", "deny", "unclear"):          # "yes, I'm fine" is not a yes to paying now
                return self.say(FOLLOWUP.get(st, "ask_pay_short"))
        if i == "hardship_check":
            self.resume_stage = st if st != "confirm_hardship" else "resolve"
            self.stage = "confirm_hardship"
            return self.say("hardship_check")
        if st == "confirm_hardship":
            if i == "affirm":
                nlu["intent"] = "hardship"
                return self._decide(nlu)
            self.stage = getattr(self, "resume_stage", "resolve")
            st = self.stage
            self.ev("policy", "Borrower says no hardship → carry on", f"reply understood as {i}", True)
            if i in ("deny", "unclear"):
                return self.say(FOLLOWUP.get(st, "ask_pay_short"))
        if i == "human_request":
            when = self.next_slot()
            self.tool("schedule_callback", {"who": "collections officer", "when": f"{when:%a %d %b %H:%M}"}, "booked")
            self.say("handoff", callback=when)
            return self._end("HUMAN_HANDOFF", f"Officer callback {when:%a %d %b, %I:%M %p}", queue="Collections officer")
        if i == "abuse":
            self.say("abuse_close")
            return self._end("ABUSIVE_ENDED", "Supervisor review; next attempt by a person", queue="Supervisor")
        if i == "ai_question":
            self.ev("policy", "Asked if this is a bot → answer honestly", "Disclosure is never denied", True)
            return self.say("ai_honest", follow=FOLLOWUP.get(st))
        self.unclear_streak = self.unclear_streak + 1 if i == "unclear" else 0
        if self.unclear_streak >= 2:
            self.ev("policy", "Two replies in a row not understood → a person takes over", "", True)
            when = self.next_slot()
            self.tool("schedule_callback", {"who": "collections officer", "when": f"{when:%a %d %b %H:%M}",
                                            "why": "not understood twice"}, "booked")
            self.say("handoff", callback=when)
            return self._end("NOT_UNDERSTOOD", f"Officer callback {when:%a %d %b, %I:%M %p}",
                             queue="Collections officer")
        if i in ("credit_question", "waiver_request"):
            if not self.verified:
                return self.say("verify_first", follow=FOLLOWUP.get(st))
            self.ev("policy", "Question about charges or credit score → factual answer, no promises",
                    "Only the bank's credit policy can change charges", True)
            return self.say("credit_answer" if i == "credit_question" else "waiver_answer",
                            follow=FOLLOWUP.get(st))
        if i == "fear":
            self.ev("policy", "Borrower fears threats → reassure, no pressure", "RBI fair practice code: no intimidation",
                    True)
            return self.say("reassure", follow=FOLLOWUP.get(st))
        if i == "language_request":
            return self.say("lang_switch", follow=FOLLOWUP.get(st))

        if st == "confirm_person":
            if i in ("affirm", "identity_answer"):
                self.stage = "verify"
                return self.say("ask_verify")
            if i in ("third_party", "deny"):
                self.tool("log_contact", {"answered_by": "third party", "disclosed": "nothing"}, "logged")
                self.ev("policy", "Not the borrower → share nothing about the loan", "RBI: no disclosure to third parties", True)
                self.say("third_party_close")
                return self._end("THIRD_PARTY_NO_DISCLOSURE", "Retry tomorrow at a different time")
            if i == "wrong_number":
                self.tool("flag_contact_data", {"loan": self.b["loan_id"], "issue": "wrong number"}, "sent to branch for update")
                self.say("wrong_number_close")
                return self._end("WRONG_NUMBER", "Branch to update the phone number", queue="Branch: contact update")
            if i == "callback_later":
                return self._callback(nlu)
            return self.say("clarify", follow="reask_person")

        if st in ("verify", "verify2"):
            if i == "verify_refusal":
                return self.say("verify_why") if st == "verify" else self.say("factor2_retry")
            if i == "callback_later":
                return self._callback(nlu)
            if st == "verify" and (i == "identity_answer" or nlu.get("birth_year")):
                ok = nlu.get("birth_year") == self.b["birth_year"]
                self.tool("verify_identity", {"birth_year": "****"}, "match" if ok else "no match")
                if ok and self.second_factor:
                    self.stage = "verify2"
                    return self.say("ask_factor2")
                if ok:
                    return self._unlock()
            elif st == "verify2" and nlu.get("digits4"):
                ok = nlu["digits4"] == self.b["account_masked"][-4:]
                self.tool("verify_identity", {"account_last4": "****"}, "match" if ok else "no match")
                if ok:
                    return self._unlock()
            else:
                return self.say("clarify", follow=FOLLOWUP[st])
            self.verify_tries += 1
            if self.verify_tries < C.MAX_VERIFY_TRIES:
                return self.say("verify_retry" if st == "verify" else "factor2_retry")
            self.ev("policy", "Verification failed twice → end without details", "", True)
            self.say("verify_fail_close")
            return self._end("VERIFY_FAILED", "Retry tomorrow; branch to check contact details")

        # resolve, confirm_ptp or await_payment
        total = self.facts["total_due"]
        due_now = total - (self.partial or 0)
        if st == "confirm_ptp":
            if i == "affirm" and self.pending_ptp:
                p = self.pending_ptp
                self.ptp, self.ptp_confirmed, self.pending_ptp = p, True, None
                self.tool("record_promise_to_pay", {"date": p["date"].isoformat(), "amount": p["amount"],
                                                    "confirmed_by_borrower": True},
                          f"saved; reminder SMS on {(p['date'] - timedelta(days=1)):%d %b}")
                self.say("ptp_confirm", date=p["date"], amount=p["amount"])
                return self._end("PARTIAL_PTP" if self.partial else "PTP",
                                 f"Reminder {(p['date'] - timedelta(days=1)):%d %b}; check payment on {p['date']:%d %b}")
            if i == "deny":
                self.pending_ptp = None
                self.stage = "resolve"
                return self.say("ask_date")
            if i in ("promise", "partial") and nlu.get("date"):
                return self._handle_promise(nlu["date"], due_now)
            self.stage = "resolve"
            st = "resolve"
            if i == "affirm":
                return self.say("clarify", follow="ask_pay_short")

        if st == "await_payment":
            if i == "paid":
                self.tool("check_payment_status", {"link": self.link},
                          "SUCCESS" if self.payment_received else "not received yet")
                if self.payment_received:
                    self.say("paid_close")
                    return self._end("PAID", "Receipt sent by SMS; close the case for this cycle")
                self.pending_checks += 1
                if self.pending_checks == 1:
                    return self.say("payment_pending")
                self.say("paid_unconfirmed_close")
                return self._end("PAID_UNCONFIRMED", "Check payment status in 1 hour; if missing, follow up",
                                 queue="Operations: confirm payment")
            if i == "payment_issue":
                return self.say("payment_not_seen")
            if i in ("pay_now", "affirm"):
                if self.payment_received:
                    self.tool("check_payment_status", {"link": self.link}, "SUCCESS")
                    self.say("paid_close")
                    return self._end("PAID", "Receipt sent by SMS; close the case for this cycle")
                self.tool("send_payment_link", {"amount": due_now, "channel": "SMS", "resend": True}, self.link)
                return self.say("link_sent", amount=due_now)

        if i in ("dispute", "paid"):
            self.ref = f"SR-{self.rng.randint(100000, 999999)}"
            self.tool("raise_service_request", {"type": "payment not reflected", "loan": self.b["loan_id"]}, self.ref)
            self.say("dispute_ack", ref=self.ref)
            return self._end("DISPUTE", f"Ops to check the payment within 2 working days ({self.ref})",
                             queue="Operations: payment dispute", pause_days=2)
        if i == "callback_later":
            return self._callback(nlu)
        if i == "partial" and not self.partial:
            amt = nlu.get("amount") or round(total / 2)
            if amt >= total:
                i = "pay_now"
            else:
                self.partial = amt
                self.allowed |= {amt, total - amt}
                self.link = f"https://pay.example/emi/{self.b['loan_id']}?amt={amt}"
                self.tool("send_payment_link", {"amount": amt, "channel": "SMS"}, self.link)
                if nlu.get("date"):
                    return self._handle_promise(nlu["date"], total - amt, partial_now=amt)
                return self.say("partial_ack", partial=amt, remaining=total - amt)
        if i in ("pay_now", "affirm") and st == "resolve":
            self.link = f"https://pay.example/emi/{self.b['loan_id']}?amt={due_now}"
            self.allowed.add(due_now)
            self.tool("send_payment_link", {"amount": due_now, "channel": "SMS"}, self.link)
            self.stage = "await_payment"
            return self.say("link_sent", amount=due_now)
        if i in ("promise", "partial"):
            d = nlu.get("date")
            if not d:
                return self.say("ask_date_specific")
            return self._handle_promise(d, due_now)
        if i == "refuse":
            self.refuse_count += 1
            if self.refuse_count == 1:
                return self.say("refuse_soft")
            self.say("refuse_close")
            return self._end("REFUSED", "Next attempt by a collections officer", queue="Collections officer")
        if i in ("deny", "payment_issue"):
            return self.say("ask_date" if st == "resolve" else "await_pay_short")
        if st == "await_payment":
            return self.say("await_pay_short")
        return self.say("clarify", follow="ask_pay_short")

    def _unlock(self):
        self.verified = True
        f = self.facts
        self.tool("get_loan_status", {"loan": self.b["loan_id"]},
                  f"EMI {inr(f['emi'])}, fee {inr(f['late_fee'])}, {f['days_past_due']} days past due")
        self.allowed = {f["emi"], f["late_fee"], f["total_due"]}
        self.stage = "resolve"
        return self.say("inform_due", loan_type=f["loan_type"], emi=f["emi"], fee=f["late_fee"],
                        amount=f["total_due"], due_date=f["due_date"])

    # ---------- after the call ----------
    def duration_seconds(self) -> float:
        from .sarvam import wav_seconds
        total = 0.0
        for t in self.turns:
            secs = wav_seconds(t.get("audio"))
            if not secs:
                words = len(t["text"].split())
                secs = words / C.WORDS_PER_MIN * 60
            total += secs + 0.8          # pause between turns
        return total

    def cost(self) -> dict:
        secs = self.duration_seconds()
        mins = secs / 60
        voice = mins * C.VOICE_RATE_PER_MIN
        tel = math.ceil(secs / 30) * C.TELEPHONY_PER_PULSE if secs else 0
        return {"seconds": secs, "minutes": mins, "voice": voice, "telephony": tel, "total": voice + tel}

    def crm_record(self) -> dict:
        o = self.outcome or {}
        rec = {
            "call_id": self.call_id, "loan_id": self.b["loan_id"], "borrower": self.b["name"],
            "called_at": self.now.strftime("%Y-%m-%d %H:%M IST"),
            "languages": [LANG_NAMES.get(x, x) for x in self.lang_path],
            "identity_verified": self.verified,
            "disposition": o.get("disposition"), "outcome": o.get("label"),
            "next_action": o.get("next_action"), "human_queue": o.get("queue"),
            "automated_calls_paused_until": o["pause_until"].isoformat() if o.get("pause_until") else None,
        }
        if self.ptp:
            rec["promise_to_pay"] = {"date": self.ptp["date"].isoformat(), "amount": self.ptp["amount"],
                                     "read_back_and_confirmed": self.ptp_confirmed}
        if self.partial:
            rec["part_payment_link"] = {"amount": self.partial}
        if self.link:
            rec["payment_link"] = self.link
            rec["payment_confirmed_by_system"] = self.payment_received
        if self.callback_at:
            rec["callback_at"] = self.callback_at.strftime("%Y-%m-%d %H:%M")
        if self.ref:
            rec["service_request"] = self.ref
        c = self.cost()
        rec["est_minutes"] = round(c["minutes"], 2)
        rec["est_cost_inr"] = round(c["total"], 2)
        rec["summary"] = self.summary()
        return rec

    def summary(self) -> str:
        o = self.outcome or {}
        f = self.facts
        if o.get("disposition", "").startswith("BLOCKED"):
            return f"Call not placed. {o['label']}. {o['next_action']}."
        who = "Verified borrower" if self.verified else "Identity not verified; no loan details shared"
        parts = [who]
        if self.verified:
            fee = f" + {inr(f['late_fee'])} fee" if f["late_fee"] else ""
            parts.append(f"{inr(f['emi'])} EMI{fee}, {f['days_past_due']} days past due")
        if len(self.lang_path) > 1:
            parts.append("language " + " → ".join(LANG_NAMES.get(x, x) for x in self.lang_path))
        if self.partial:
            parts.append(f"part payment link {inr(self.partial)}")
        if self.ptp:
            parts.append(f"promised {inr(self.ptp['amount'])} by {self.ptp['date']:%a %d %b} (read back, confirmed)")
        parts.append(f"outcome: {o.get('label', 'in progress')}")
        return "; ".join(parts) + "."
