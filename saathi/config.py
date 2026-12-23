"""Business rules and prices in one place, so a bank can review them without reading the agent code."""

BANK = "Union Bank of India"
AGENT_NAME = "EMI Saathi"
HELPLINE = "1800 2333"          # Union Bank all-India toll-free number (bank website, Contact Us)

# RBI recovery conduct: calls only between 8 am and 7 pm
CALL_WINDOW_START = 8           # hour, IST
CALL_WINDOW_END = 19            # calls must start before 7 pm

# Bank policy (configurable): attempts per borrower per day
MAX_ATTEMPTS_PER_DAY = 3

# Promise-to-pay policy: within 7 days and before the loan crosses 30 days past due
# (above 30 days the loan becomes SMA-1 and, under RBI's ECL rules from 1 Apr 2027, is presumed Stage 2)
PTP_MAX_DAYS = 7
DPD_LIMIT = 30

# Verification: tries before the agent ends the call without sharing anything
MAX_VERIFY_TRIES = 2

# A call that runs this long is handed to a person
MAX_USER_TURNS = 10

# Prices (Sarvam public pricing; Growth tier voice-agent rate, telephony per 30-second pulse)
VOICE_RATE_PER_MIN = 3.15       # INR per minute, Sarvam Voice Agents (Growth tier)
TELEPHONY_PER_PULSE = 0.20      # INR per 30-second pulse
WORDS_PER_MIN = 140             # used to estimate call length when there is no audio

# Live-mode safety limits per browser session (keeps a public demo link cheap)
SESSION_LIMITS = {"llm": 150, "stt": 60, "tts": 120}   # override with [SESSION_LIMITS] in Streamlit secrets

LLM_MODEL = "sarvam-105b-conversations"     # reasoning always off, low latency for turn-by-turn use
AUDIT_MODEL = "sarvam-105b"                 # used for the optional after-call audit
STT_MODEL = "saaras:v4"
TTS_MODEL = "bulbul:v4-flash"
TTS_FALLBACK_MODEL = "bulbul:v3"
TTS_FALLBACK_SPEAKER = "priya"

# Bulbul v4-flash voices per language (female, customer or banking style where available)
TTS_VOICES = {
    "hi-IN": "ritu_hi_banking",
    "en-IN": "simran_en_customer",
    "te-IN": "kavitha_te_conversation",
    "bn-IN": "roopa_bn_conversational",
    "gu-IN": "pooja_gu_customer",
    "mr-IN": "ishita_mr_conversational",
    "kn-IN": "chaitra_kn_conversation",
    "pa-IN": "anand_pa_customer",
}
