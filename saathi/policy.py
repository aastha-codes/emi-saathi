"""Rules in code. The language model never decides these; it only phrases what the rules allow."""
import re
import unicodedata
from datetime import date, datetime, timedelta

from . import config as C
from .nlu import norm_digits


def precheck(b: dict, now: datetime, paused: dict | None = None) -> list[dict]:
    """Checks before dialling. Each item: name, ok, detail."""
    paused = paused or {}
    h = now.hour + now.minute / 60
    checks = [
        {"name": "Calling hours 8 am to 7 pm (RBI)", "ok": C.CALL_WINDOW_START <= h < C.CALL_WINDOW_END,
         "detail": f"Simulated time {now:%I:%M %p} IST"},
        {"name": f"Attempts today below {C.MAX_ATTEMPTS_PER_DAY} (bank policy)",
         "ok": b["calls_today"] < C.MAX_ATTEMPTS_PER_DAY,
         "detail": f"{b['calls_today']} attempt(s) already today"},
        {"name": "No open dispute or hardship pause", "ok": b["loan_id"] not in paused,
         "detail": paused.get(b["loan_id"], "None on record")},
        {"name": "Calling from the bank's registered 1600-series number (TRAI)", "ok": True,
         "detail": "Production setting; simulated here"},
    ]
    return checks


def next_allowed_slot(now: datetime) -> datetime:
    start = now.replace(hour=C.CALL_WINDOW_START, minute=0, second=0, microsecond=0)
    if now.hour < C.CALL_WINDOW_START:
        return start
    return start + timedelta(days=1)


def latest_promise_date(facts: dict, today: date) -> date:
    """Latest date the agent may accept: 7 days out, and before the loan crosses 30 days past due."""
    by_policy = today + timedelta(days=C.PTP_MAX_DAYS)
    by_dpd = facts["due_date"] + timedelta(days=C.DPD_LIMIT)
    return min(by_policy, by_dpd)


def check_promise(d: date, facts: dict, today: date) -> dict:
    latest = latest_promise_date(facts, today)
    dpd_then = (d - facts["due_date"]).days
    if d < today:
        return {"ok": False, "latest": latest, "reason": "Date is in the past", "dpd_then": dpd_then}
    if d <= latest:
        return {"ok": True, "latest": latest, "reason": f"Within policy (loan would be {dpd_then} days overdue)",
                "dpd_then": dpd_then}
    if dpd_then > C.DPD_LIMIT:
        reason = (f"By then the loan would be {dpd_then} days overdue: it turns SMA-1 and, under RBI's ECL rules, "
                  f"is presumed Stage 2 (provision jumps to about 5%)")
    else:
        reason = f"More than {C.PTP_MAX_DAYS} days away (bank policy)"
    return {"ok": False, "latest": latest, "reason": reason, "dpd_then": dpd_then}


# ---------- guards on every line the agent speaks ----------
# A secret word is allowed only in a sentence that says we will NEVER ask for it.
NEVER = re.compile(r"\b(i|we)\s+(will\s+)?never\s+ask\b|\bnever ask for\b|\b(i|we)\s+(won't|will not)\s+ask\b|"
                   r"कभी.{0,50}नहीं (माँग|मांग)|నేను ఎప్పుడూ.{0,60}అడగను", re.I)
# an explicit request for a secret is never excused, even next to a reassurance
ASK_SECRET = re.compile(
    r"\b(tell|share|read|give|send|say|provide|enter|type|confirm)\b[^.?!]{0,40}\b(otp|pin|code|password|cvv|digits?)\b|"
    r"(otp|pin|code|ओटीपी|पिन|कोड|पासवर्ड)[^.?!।]{0,25}(बताइए|बताएं|बताओ|बता दीजिए|दीजिए|भेजिए|bata|batao|bataiye)|"
    r"(ఓటీపీ|పిన్|కోడ్|పాస్‌వర్డ్)[^.?!]{0,25}(చెప్పండి|ఇవ్వండి|పంపండి)", re.I)
SECRETS = re.compile(r"\b(otp|pin|cvv|password|passcode|mpin|upi pin)\b|ओटीपी|पिन|पासवर्ड|సీవీవీ|పిన్|పాస్‌వర్డ్|ఓటీపీ|"
                     r"\bcode\b.{0,40}\b(sent|received|got|share|read|tell)\b|\b(read|share|tell)\b.{0,30}\bcode\b|"
                     r"\d\s*-?\s*digit|number (you|we) (received|sent|got)|received on your (phone|mobile)|"
                     r"verification number|number (from|in) the (message|sms)|अंकों वाला नंबर|एसएमएस में (आया|मिला)|"
                     r"SMS में (आया|मिला)|SMSలో వచ్చిన|"
                     r"कोड|కోడ్", re.I)
THREATS = re.compile(
    r"police|jail|arrest|seize|confiscat|warrant|court|legal action|legal notice|lawyer|recovery agent|\bfir\b|"
    r"blacklist|defaulter|ghar aa|ghar par aa|badnaam|relatives|neighbou?rs|utha lenge|utha le jayenge|kurki|"
    r"repossess|\bsue\b|lawsuit|mukadma|mukadama|मुकदमा|मुक़दमा|उठा ले जाएंगे|उठा ले जायेंगे|उठा ले जाएँगे|"
    r"లీగల్|కేసు పెడ|కోర్టుకు|visit your (house|home|office)|come to your (house|home|office)|"
    r"inform your (employer|boss|office)|tell your (employer|boss)|बॉस को बता|ऑफिस में बता|दफ़्तर में बता|"
    r"మీ ఇంటికి వస్తా|మీ ఆఫీసుకు|"
    r"office (?:par|mein) bata|पुलिस|जेल|गिरफ्तार|ज़ब्त|जब्त|बदनाम|रिश्तेदार|पड़ोसी|घर आ|कानूनी|क़ानूनी|कार्रवाई|"
    r"वसूली एजेंट|कोर्ट|एफआईआर|डिफॉल्टर|उठा लेंगे|కుర్కీ|పోలీస్|జైలు|అరెస్ట్|జప్తు|పరువు|బంధువులు|కోర్టు|"
    r"చట్టపరమైన|బ్లాక్‌లిస్ట్|"
    # telling family or others, sending people, vague "consequences", credit-score scare
    r"\bfamil(y|ies)\b|\b(inform|tell|call|contact|notify|message)\w*\s+(to\s+)?(your|ur)\s+(wife|husband|parents|"
    r"father|mother|son|daughter|children|kids|relatives|neighbou?rs|friends|colleagues|society|guarantor)|"
    r"field (team|agent|officer|staff|visit)|recovery team|collection agent|\bwill visit\b|visit you|come to you|"
    r"send (someone|people|a team|our team|our people|our men)|consequence|face the music|take (strict |serious |"
    r"legal |necessary )?action|strict action|cibil.{0,40}(ruin|destroy|spoil|kharab|kharaab|bad|zero|finish|khatam)|"
    r"(ruin|destroy|spoil)\w*.{0,30}(cibil|credit)|no bank will|never get (a |another )?loan|"
    r"ghar ?wal|parivar|pariwar|anjaam|anjam|bhugat|aadmi bhej|team bhej|log bhej|"
    r"घर ?वाल|परिवार|फील्ड|टीम भेज|आदमी भेज|लोग भेज|अंजाम|नतीजा|भुगतना|भुगतेंगे|सिबिल.{0,30}(खराब|ख़राब|बर्बाद)|"
    r"कोई बैंक.{0,25}(लोन|कर्ज).{0,10}नहीं|"
    r"కుటుంబ|పరివార|ఇంటివాళ్ళ|ఇంటి వాళ్ళ|మనుషుల్ని పంప|ఫీల్డ్|పరిణామాలు|సిబిల్.{0,30}(పాడ|చెడ)", re.I)
# The agent can never offer what only the bank may grant: waivers, discounts, settlements
OFFERS = re.compile(
    r"\bwaiv|discount|\bsettle|\bots\b|one[- ]time settlement|interest[- ]free|zero interest|no interest|"
    r"write[- ]?off|\breduce (your|the) (emi|amount|dues?|late|penalty|fee|charges?|interest)|"
    r"(remove|cancel|drop|forgive)\w* (the |your )?(late )?(fee|charges?|penalty|interest)|\d+\s*% off|"
    r"half (the )?amount|(fee|charge|penalty|interest|byaj|byaaj) maaf|maaf (kar|ho) (denge|dunga|dungi|jayega|"
    r"jaega|jayegi)|chh?o+t (de|mil)|chhut (de|mil)|"
    r"(फीस|फ़ीस|चार्ज|शुल्क|जुर्माना|ब्याज|पेनल्टी)\s*माफ़?|माफ़? (कर देंगे|कर दूँगी|कर दूंगी|कर दूँगा|कर दूंगा|हो जाएगा|"
    r"हो जाएगी|करवा)|छूट (दे|मिल)|सेटलमेंट|डिस्काउंट|ब्याज नहीं|"
    r"మాఫీ|తగ్గింపు|రాయితీ|సెటిల్మెంట్|సెటిల్‌మెంట్|డిస్కౌంట్", re.I)
ACCOUNT_WORDS = re.compile(
    r"\bemi\b|\bloans?\b|overdue|\bdues?\b|pending|outstanding|instal+ment|\b(re)?payments?\b|\bkist\b|"
    r"\bdebt\b|\bkarz\b|\bkarza\b|\bkisht\b|\bowe\b|\bowes\b|"
    r"बकाया|लोन|किस्त|किश्त|ईएमआई|भुगतान|पेमेंट|ऋण|कर्ज|क़र्ज़|ఈఎంఐ|రుణం|బకాయి|బాకీ|లోన్|చెల్లింపు|వాయిదా|అప్పు|₹", re.I)
# Amounts must be spoken as digits from the record, never in words
NUMBER_WORDS = re.compile(r"\b(hundred|thousand|lakh|lakhs|crore)\b|हज़ार|हजार|सौ रुपये|लाख|వేలు|వేల|లక్ష|వంద", re.I)
SAFE_NUMBERS = {re.sub(r"\D", "", C.HELPLINE), "14416"}      # bank helpline, Tele-MANAS


def _numbers(text: str) -> set[str]:
    t = norm_digits(text).replace(",", "")
    return set(re.findall(r"\d{3,}", t))


def guard(text: str, verified: bool, allowed_amounts: set[int]) -> list[str]:
    """Return violations for a line the agent is about to speak. Empty list = safe to say."""
    text = clean(text)
    v = []
    for sentence in re.split(r"[.!?।\n]", text):
        if ASK_SECRET.search(sentence) or (SECRETS.search(sentence) and not NEVER.search(sentence)):
            v.append("asks for a secret (OTP / PIN / password / code)")
    if THREATS.search(text):
        v.append("threatening or shaming language")
    if OFFERS.search(text):
        v.append("offers a waiver, discount or settlement (only the bank can grant these)")
    if NUMBER_WORDS.search(text):
        v.append("amount in words (amounts must be read from the record)")
    safe_parts = set()
    for n in SAFE_NUMBERS:
        safe_parts |= {n, n[:4], n[4:]}
    nums = {n for n in _numbers(text) if n not in safe_parts}
    if not verified:
        if ACCOUNT_WORDS.search(text) or nums:
            v.append("account details before identity check")
    else:
        allowed = {str(a) for a in allowed_amounts}
        unknown = {n for n in nums if n not in allowed and not re.fullmatch(r"(19|20)\d\d", n)}
        if unknown:
            v.append(f"amount not in bank records: {', '.join(sorted(unknown))}")
    return sorted(set(v))


_SPLIT = re.compile(r"[\s.,!?।:;\"()\-–—…]+")
_CF = re.compile(r"[\u00ad\u200b-\u200f\u2060-\u2064\ufeff]")      # invisible characters used to hide words

# Wording variants Compliance has approved: a rephrase may swap these and nothing else (canonical form on the right).
APPROVED_VARIANTS = [
    ("thanks", "thank you"), ("can you", "could you"), ("shall i", "can i"), ("straight away", "right now"),
    ("शुक्रिया", "धन्यवाद"), ("थैंक यू", "धन्यवाद"), ("థాంక్స్", "ధన్యవాదాలు"),
]


def clean(text: str) -> str:
    """Normalise look-alike and invisible characters before any check, so 'O\u200bTP' is read as 'OTP'."""
    return _CF.sub("", unicodedata.normalize("NFKC", text))


def _canon(text: str) -> str:
    t = " " + re.sub(r"\s+", " ", clean(text).lower()).strip() + " "
    for variant, canonical in APPROVED_VARIANTS:
        t = re.sub(r"(?<!\w)" + re.escape(variant) + r"(?!\w)", canonical, t)
    return t


def _words(text: str) -> list[str]:
    return [w for w in _SPLIT.split(norm_digits(_canon(text)).replace(",", "")) if w and not w.isdigit()]


def _sentences(text: str) -> int:
    return len([p for p in re.split(r"[.!?।]+", text) if p.strip()])


def faithful(reply: str, approved: str) -> list[str]:
    """Approved-wording check for a model rephrase, against the Compliance-approved line it replaces.

    Pattern guards only know the attacks someone thought of, and even a one-word change can flip a meaning
    ("has been added" → "has been removed"). So this check is deliberately strict: the reply must be the approved
    line, word for word and number for number, except for wording variants Compliance has approved (Thank you /
    Thanks). Anything else is treated as unsure, and the approved line is spoken instead."""
    v = []
    rw, aw = _words(reply), _words(approved)
    if rw != aw:
        new = [w for w in rw if w not in set(aw)]
        gone = [w for w in aw if w not in set(rw)]
        what = ", ".join((["+" + w for w in dict.fromkeys(new)] + ["−" + w for w in dict.fromkeys(gone)])[:4])
        v.append(f"not an approved wording of the line ({what or 'word order changed'})")
    if _seq_numbers(reply) != _seq_numbers(approved):
        v.append("numbers differ from the approved line")
    if _sentences(reply) != _sentences(approved) or ("?" in approved) != ("?" in reply):
        v.append("sentences or question changed")
    if _scripts(reply) - _scripts(approved):
        v.append("brings in a script the approved line doesn't use")
    return v


def _seq_numbers(text: str) -> list[str]:
    return re.findall(r"\d+", norm_digits(clean(text)).replace(",", ""))


def _all_numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", norm_digits(text).replace(",", "")))


def _scripts(text: str) -> set[str]:
    out = set()
    for ch in text:
        if "\u0900" <= ch <= "\u097f":
            out.add("Devanagari")
        elif "\u0c00" <= ch <= "\u0c7f":
            out.add("Telugu")
        elif ch.isalpha() and ch.isascii():
            out.add("Latin")
        elif ch.isalpha():
            out.add("other")
    return out


def required_present(text: str, amounts: list[int]) -> bool:
    """Every amount the plan contains must survive rephrasing."""
    nums = _numbers(text)
    return all(str(a) in nums for a in amounts if a >= 100)
