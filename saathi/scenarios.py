"""What each synthetic borrower says in the demo. Lines with {placeholders} are filled from the simulated date,
so the scripts keep working whatever day the demo is opened."""
from datetime import date, timedelta

PAY = "[pay]"        # the borrower pays the UPI link (simulated payment system), then says the rest

SCRIPTS = {
    "UB1001": ["Haan ji, main Rahul bol raha hoon", "1988", "Abhi paise nahi hain, salary aane do", "Friday tak kar dunga",
               "Haan, sahi hai"],
    "UB1002": ["Haan ji, main Lakshmi bol rahi hoon", "1991", "తెలుగులో మాట్లాడండి", "సరే, లింక్ పంపండి", PAY + "కట్టేశాను"],
    "UB1003": ["हाँ, मैं सुनीता बोल रही हूँ", "1979", "मेरी नौकरी चली गई है, अभी पैसे नहीं हैं"],
    "UB1004": ["Main unki wife bol rahi hoon, woh ghar pe nahi hain. Kya kaam hai?"],
    "UB1005": ["Is this a robot? How do I know this isn't a scam?", "Okay. Yes, this is Arjun", "1993",
               "Send me the link, I'll pay right away", PAY + "Done, paid"],
    "UB1006": ["Ji haan, Fatima bol rahi hoon", "1985", "Maine to {past_day} tareekh ko hi payment kar diya tha"],
    "UB1007": ["అవును, శ్రీనివాస్ మాట్లాడుతున్నా", "1976", "వచ్చే నెల కడతాను", "సరే, {ok7} న కడతాను", "అవును, సరే"],
    "UB1008": ["Haan, Pooja bol rahi hoon", "1996", "Mujhe kisi officer se baat karni hai"],
    "UB1009": [],
    "UB1010": ["Yes, speaking", "1990", "Can you send me the link? I'll pay right away", PAY + "Done"],
    "UB1011": ["हाँ जी, रमेश चंद्र बोल रहा हूँ", "1971", "अभी आधा दे सकता हूँ", "बाकी {far} तारीख तक दे दूँगा",
               "ठीक है, {ok} तारीख तक दे दूँगा", "हाँ, सही है"],
    "UB1012": ["అవును, అనిత మాట్లాడుతున్నా", "1987", "మా ఆయన హాస్పిటల్‌లో ఉన్నారు, ఇప్పుడు కట్టలేను"],
}

# Extra one-tap replies that test the agent off-script, by language
EXTRAS = {
    "hi-IN": ["Kya aap robot ho?", "Shaam 6 baje call karna", "Nahi dunga", "In English please"],
    "en-IN": ["Are you a robot?", "I'm driving, call me at 5 pm", "I won't pay", "Hindi mein baat karo"],
    "te-IN": ["మీరు రోబోనా?", "సాయంత్రం 6 గంటలకు కాల్ చేయండి", "నేను కట్టను", "Hindi mein baat karo"],
}
# Off-script replies once a payment link has been sent
AFTER_LINK = {
    "hi-IN": ["Abhi nahi hua, payment fail ho gaya", "Ho gaya"],
    "en-IN": ["It hasn't gone through yet", "Done"],
    "te-IN": ["ఇంకా కాలేదు, లింక్ పని చేయడం లేదు", "అయిపోయింది"],
}


def label(line: str) -> str:
    return ("💳 pays the link, then: " + line[len(PAY):]) if line.startswith(PAY) else line


def apply(call, line: str, stt_lang=None):
    """Send one borrower line; a [pay] prefix first marks the UPI link as paid (simulated payment system)."""
    if line.startswith(PAY):
        call.simulate_payment()
        line = line[len(PAY):]
    call.handle(line, stt_lang=stt_lang)


def fill(line: str, today: date, dpd: int) -> str:
    due = today - timedelta(days=dpd)
    vals = {
        "ok7": (today + timedelta(days=6)).day,           # inside the 7-day window
        "far": (due + timedelta(days=33)).day,            # past 30 days overdue
        "ok": (due + timedelta(days=29)).day,             # last safe day before 30 days overdue
        "past_day": max(1, (today - timedelta(days=3)).day),
    }
    return line.format(**vals)


def script_for(loan_id: str, today: date, dpd: int) -> list[str]:
    return [fill(x, today, dpd) for x in SCRIPTS.get(loan_id, [])]
