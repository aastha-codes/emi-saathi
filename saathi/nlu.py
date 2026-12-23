"""Rule-based understanding for Hindi, Hinglish, English and Telugu.

Used in demo mode (no API key), as the fallback when the LLM fails, and as a safety net:
the hardship check here always runs, even when Sarvam 105B does the understanding.
"""
import re
from datetime import date, timedelta

INTENTS = [
    "affirm", "deny", "identity_answer", "third_party", "wrong_number", "pay_now", "paid",
    "promise", "partial", "hardship", "dispute", "human_request", "ai_question",
    "callback_later", "refuse", "abuse", "language_request", "verify_refusal", "payment_issue", "fear", "wellbeing_check", "waiver_request", "credit_question", "unclear",
]

_DEV = str.maketrans("०१२३४५६७८९", "0123456789")
_TEL = str.maketrans("౦౧౨౩౪౫౬౭౮౯", "0123456789")


def norm_digits(s: str) -> str:
    return s.translate(_DEV).translate(_TEL)


def _nasal(x: str) -> str:
    """Treat chandrabindu and anusvara alike: 'जाऊँ' and 'जाऊं' are both common spellings."""
    return x.replace("ँ", "ं")


def _has(text: str, words) -> bool:
    t = _nasal(text)
    return any(_nasal(w) in t for w in words)


def _has_prefix(text: str, words) -> bool:
    """Latin entries match at the start of a word and may run on ('police aa' matches 'police aayegi')."""
    t = _nasal(text)
    return any(re.search(r"(?<![a-z])" + re.escape(_nasal(w)), t) if w.isascii() else _nasal(w) in t for w in words)


def _has_phrase(text: str, words) -> bool:
    """Latin phrases match on word edges ('spend it all' must not match 'end it all'); other scripts as substrings."""
    t = _nasal(text)
    for w in words:
        w = _nasal(w)
        if w.isascii():
            if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", t):
                return True
        elif w in t:
            return True
    return False


def _has_token(text: str, words) -> bool:
    """Whole tokens in any script: 'हां' must not match inside 'यहां' or 'देहांत'."""
    tokens = set(re.split(r"[\s,.!?।\"'“”‘’]+", _nasal(text)))
    return any(_nasal(w) in tokens for w in words)


def _has_word(text: str, words) -> bool:
    """Whole-word match for short Latin words (so 'ha' doesn't match 'hai')."""
    return any(re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", text) for w in words)


# ---------- language ----------
HI_MARKERS = ["haan", "haanji", "nahi", "nahin", "kal", "kar", "dunga", "dungi", "hoon", "hun", "main",
              "aap", "ji", "paise", "paisa", "bhai", "theek", "thik", "abhi", "baad", "kya", "hai", "hain",
              "tak", "mera", "meri", "mujhe", "bol", "raha", "rahi", "unki", "unka", "ghar", "naukri", "tareekh",
              "tarikh", "diya", "gaya", "hogaya", "karunga", "karungi", "mein", "aadha", "baat", "sakta", "sakti",
              "karna", "karo", "kariye", "karein", "baje", "shaam", "subah", "dopahar", "raat", "bhejo", "bhej", "dena",
              "hoga", "hogi", "kab", "kyun", "kaise", "accha", "acha", "chahiye", "wala", "wali", "se", "ko", "ka",
              "ki", "ke", "hua", "nahi", "baaki", "baki", "unka", "abhi", "kal", "parso", "hafte", "mahine"]
TE_MARKERS = ["andi", "ledu", "cheyyandi", "repu", "sare", "naaku", "naku", "meeru", "kattesanu", "avunu",
              "nenu", "ellundi", "kadatanu", "matladandi", "unnaru", "intlo", "vachhe", "nela", "garu", "chestanu",
              "cheppandi", "enti", "emiti", "ippudu", "tarvata", "pampandi"]


def detect_language(text: str, current: str) -> tuple[str, bool]:
    """Return (language, confident). Script decides first; for Latin text, word markers."""
    for rng, code in (("\u0B80-\u0BFF", "ta-IN"), ("\u0C80-\u0CFF", "kn-IN"), ("\u0D00-\u0D7F", "ml-IN"),
                      ("\u0980-\u09FF", "bn-IN"), ("\u0A80-\u0AFF", "gu-IN"), ("\u0A00-\u0A7F", "pa-IN"),
                      ("\u0B00-\u0B7F", "od-IN")):
        if re.search("[" + rng + "]", text):
            return code, True
    if re.search(r"[\u0C00-\u0C7F]", text):
        return "te-IN", True
    if re.search(r"[\u0900-\u097F]", text):
        return "hi-IN", True
    words = re.findall(r"[a-z]+", text.lower())
    if not words:
        return current, False
    te = sum(w in TE_MARKERS for w in words)
    hi = sum(w in HI_MARKERS for w in words)
    if te and te >= hi:
        return "te-IN", True
    if hi:
        return "hi-IN", True
    if len(words) >= 3:
        return "en-IN", True
    return current, False


LANG_REQUEST = {
    "te-IN": ["telugu lo", "telugu mein", "telugu me", "తెలుగులో", "తెలుగు లో", "in telugu"],
    "hi-IN": ["hindi mein", "hindi me", "hindi lo", "हिंदी में", "हिन्दी में", "in hindi", "హిందీలో"],
    "en-IN": ["in english", "english please", "english mein", "english me", "इंग्लिश में", "ఇంగ్లీష్‌లో", "english lo"],
}

# ---------- intents ----------
# Latin keywords are matched as whole words, so "accidentally", "ridiculous" or "phone died" don't trigger.
HARDSHIP_WORDS = ["hospital", "hospitalised", "hospitalized", "hospitalisation", "bimar", "beemar", "unemployed",
                  "jobless", "cancer", "dialysis", "icu", "accident", "surgery", "flood", "floods", "pregnant",
                  "disabled", "viklang", "chemo", "chemotherapy", "bedridden", "fired", "sick", "unwell", "dehant",
                  "crop", "crops", "robbery", "burglary"]
HARDSHIP = ["naukri chali", "naukri chhoot", "naukri chut", "job chali", "job gayi", "job chala", "lost my job",
            "lost job", "laid off", "no job", "naukri nahi", "job nahi hai", "kaam nahi hai", "kaam chala gaya",
            "passed away", "guzar gaye", "guzar gayi", "died last", "father died", "mother died", "husband died",
            "wife died", "son died", "daughter died", "death in the family", "business band", "dukaan band",
            "dukan band", "business shut", "shop closed", "crop fail", "fasal kharab", "fasal barbad",
            "salary nahi aayi", "salary nahi mili", "salary not paid", "not getting salary", "medical emergency",
            "medical bills", "had an operation", "operation hua", "operation hai", "delivery hui", "in the hospital",
            "udyogam poyindi", "got fired", "mar gaya", "mar gayi", "mar gaye", "expire ho gaye", "expire ho gayi",
            "expire ho gaya", "death ho gayi", "death ho gaya", "not well", "not keeping well", "health is bad",
            "देहांत", "tabiyat kharab", "tabiyat theek nahi", "tabiyat thik nahi", "tabiyat bigad", "tabiyet kharab",
            "तबीयत खराब", "तबीयत ख़राब", "तबीयत ठीक नहीं", "तबियत खराब", "तबियत ठीक नहीं", "तबीयत बिगड़", "unpaid leave",
            "chori ho", "चोरी हो", "burned down", "burnt down", "tankhwah nahi", "retrenched", "स्वर्गवास", "thap ho",
            "paralysed", "paralyzed", "లకవా", "ఊడిపోయింది", "పంట నష్ట", "దొంగతనం", "ఒంట్లో బాగోలేదు", "ఆరోగ్యం బాగోలేదు", "ఆరోగ్యం బాలేదు",
            "नौकरी चली", "नौकरी छूट", "नौकरी नहीं", "बेरोज़गार", "बेरोजगार", "बीमार", "अस्पताल", "हॉस्पिटल",
            "एक्सीडेंट", "ऑपरेशन", "गुज़र गए", "गुजर गए", "गुज़र गई", "गुजर गई", "निधन", "मौत हो", "दुकान बंद",
            "धंधा बंद", "व्यापार बंद", "बाढ़", "फसल खराब", "फसल बर्बाद", "सैलरी नहीं", "इलाज", "कैंसर", "आईसीयू",
            "काम नहीं है", "काम छूट",
            "ఉద్యోగం పోయింది", "ఉద్యోగం లేదు", "పని లేదు", "పని పోయింది", "హాస్పిటల్", "ఆసుపత్రి", "ఆపరేషన్",
            "చనిపోయారు", "చనిపోయాడు", "చనిపోయింది", "వరద", "పంట పోయింది", "జీతం రాలేదు", "చికిత్స", "క్యాన్సర్",
            "యాక్సిడెంట్", "ప్రమాదం జరిగ", "ప్రమాదంలో", "దెబ్బ తగిలింది"]
DISTRESS = ["disappear forever", "ending it", "end it all", "giving up on life", "give up on life",
            "better off without me", "sab khatam karna", "hamesha ke liye so", "mar hi ja", "jeena hi nahi", "jeene ki koi wajah",
            "jeene ki wajah nahi", "मर ही जा", "जीने की कोई वजह", "जीना ही नहीं", "ముగించేస్తాను", "ఇక ఉండలేను",
            "don't see a way out", "dont see a way out", "do not see a way out", "no way out", "no way forward",
            "can't take it anymore", "cant take it anymore", "can't take this anymore", "cannot take this anymore",
            "can't go on like this", "cannot go on like this", "give up on everything", "koi raasta nahi", "koi rasta nahi",
            "sab chhod ke chala jaun", "sab chhod ke chali jaun", "sab chhodke chala jaun", "chhod ke chala jaun",
            "chhod ke chali jaun", "chhodkar chala jaun", "kahin chala jaun", "jee ke kya", "jeeke kya",
            "कोई रास्ता नहीं", "सब छोड़ के चला जाऊं", "सब छोड़कर चला जाऊं", "सब छोड़ के चली जाऊं", "छोड़ के चला जाऊं",
            "जी के क्या करूं", "దారి లేదు", "ఇంక భరించలేను", "ఇంకా భరించలేను", "బతకాలని లేదు",
            "suicide", "khudkushi", "khud khushi", "kill myself", "end my life", "ending my life", "take my own life",
            "hurt myself", "don't want to live", "dont want to live", "do not want to live", "no point living",
            "no point in living", "nothing to live for", "want to die", "wanna die", "no reason to live", "end it all",
            "can't go on living", "cannot go on living", "jeena nahi", "jeene ka mann nahi", "jeene ka koi",
            "marna chahta", "marna chahti", "mar jaunga", "mar jaungi", "mar jaun", "jaan de dunga", "jaan de dungi",
            "zindagi khatam", "fansi laga", "phansi laga", "faansi laga", "fansi lag", "phansi lag", "faansi lag",
            "fansi pe", "phansi pe", "faansi pe", "fanda", "phanda", "फंदा", "फांसी", "फाँसी", "zeher kha", "zehar kha", "jahar kha",
            "jaan le lunga", "jaan le lungi", "apni jaan le", "apni jaan de", "hang myself", "mar jana chahta", "mar jana chahti",
            "rather die", "rather be dead", "sleeping pills", "neend ki goli", "overdose", "jump off the", "jump off a", "jump from the", "jump from a", "jump in front of",
            "marna hai", "marna chahiye", "mar jaana hai", "nahi jee sakta", "nahi ji sakta", "nahi jee sakti",
            "nahi ji sakti", "jee nahi sakta", "ji nahi sakta", "latak ja", "latak jaunga", "latak jaungi", "pankhe se",
            "zeher", "zehar", "jahar", "ending everything", "end everything", "nothing left for me", "as well be dead",
            "jeene ka koi matlab", "jeene ka matlab nahi", "khudkhushi", "khud khushi hi",
            "sab khatam kar dunga", "sab khatam kar dungi", "zindagi se tang", "jeena nahi chahta",
            "jeena nahi chahti", "better off dead",
            "जान ले लूंगा", "जान ले लूंगी", "अपनी जान ले", "अपनी जान दे", "मरना है", "नहीं जी सकता", "नहीं जी सकती",
            "जी नहीं सकता", "लटक जा", "पंखे से", "ज़हर", "जहर", "బతకను", "చావే", "చనిపోతాను", "చచ్చిపోతాను",
            "చనిపోవాలని", "ఏ దారీ లేదు", "ఉరి వేసుకుంటా", "नींद की गोली", "ज़िंदगी से तंग", "जिंदगी से तंग",
            "सब खत्म कर दूंगा", "सब खत्म कर दूंगी", "मर जाना चाहता", "मर जाना चाहती",
            "आत्महत्या", "ख़ुदकुशी", "खुदकुशी", "जान दे दूं", "मर जाऊं", "मर जाऊंगा", "मर जाऊंगी", "मरना चाहता",
            "मरना चाहती", "जीना नहीं", "जीने का मन नहीं", "ज़िंदगी खत्म", "जिंदगी खत्म", "फांसी", "ज़हर खा",
            "जहर खा",
            "ఆత్మహత్య", "చచ్చిపోతాను", "చచ్చిపోవాలని", "చనిపోవాలని", "చనిపోతా", "చావాలని", "బ్రతకాలని లేదు",
            "బతకాలని లేదు", "ప్రాణం తీసుకుంటా", "ఉరి వేసుకుంటా", "విషం తాగుతా", "ఇక బతకలేను", "ఇక బ్రతకలేను",
            "బ్రతకడం ఇష్టం లేదు", "బతకడం ఇష్టం లేదు", "నిద్ర మాత్రలు"]
HUMAN = ["officer", "manager", "human", "insaan", "real person", "kisi se baat", "kisi aadmi", "agent se",
         "अधिकारी", "मैनेजर", "इंसान", "किसी से बात", "అధికారి", "మేనేజర్", "మనిషి", "talk to a person",
         "speak to someone", "speak to a person", "branch se baat"]
AI_Q_WORDS = ["robot", "bot", "ai", "machine", "computer", "scam", "fraud", "fake", "asli", "nakli"]
AI_Q = ["is this real", "are you real", "are you a person", "how do i know", "रोबोट", "मशीन", "फ्रॉड", "धोखा",
        "नकली", "రోబో", "మోసం", "నిజమేనా", "ఏఐ"]
THIRD_WORDS = ["wife", "husband", "brother", "sister", "son", "daughter", "father", "mother", "uncle", "aunt",
               "friend", "colleague", "neighbour", "neighbor", "relative", "patni", "pati", "behen", "dost", "his",
               "her"]
# "<name> ka bhai", "unki mummy", "main uska dost" ...
THIRD_RE = re.compile(
    r"(?<![a-z])(ka|ki|ke|unka|unki|unke|uska|uski|uske)\s+(bhai|bhaiya|behen|bahen|maa|mummy|mummy|mom|papa|beta|"
    r"beti|biwi|wife|husband|pati|patni|dost|saas|sasur|chacha|chachi|mama|mami|bhabhi|devar|jija|padosi)(?![a-z])|"
    r"(?<![a-z])main\s+(unka|unki|uska|uski)(?![a-z])|"
    r"(का|की|के|उनका|उनकी|उसका|उसकी)\s+(भाई|बहन|माँ|मां|मम्मी|पापा|बेटा|बेटी|पत्नी|पति|बीवी|दोस्त|सास|ससुर|चाचा|भाभी)")
THIRD = ["bhai hoon", "unka bhai", "भाई हूँ", "बहन हूँ", "unki", "unka", "woh ghar", "wo ghar",
         "ghar pe nahi", "ghar par nahi", "not home", "not here", "he's not", "she's not", "he is not", "she is not",
         "पत्नी", "बेटा", "बेटी", "उनकी", "घर पर नहीं", "घर पे नहीं", "intlo leru", "unavailable", "मम्मी",
         "ఇంట్లో లేరు", "వాళ్ళ అన్న", "ఆయన అన్న"]
# Telugu relation words are matched as whole tokens: "అన్న" (brother) must not fire inside "అన్నారు" (said)
TE_REL = {"భార్య", "భార్యని", "భార్యను", "భర్త", "భర్తని", "తమ్ముడు", "తమ్ముడిని", "అన్నయ్య", "అన్నయ్యని",
          "అక్క", "అక్కని", "చెల్లి", "చెల్లెలు", "చెల్లిని", "కొడుకు", "కొడుకుని", "కూతురు", "కూతురిని", "నాన్న",
          "నాన్నని", "అమ్మ", "అమ్మని", "స్నేహితుడు", "స్నేహితుడిని", "ఫ్రెండ్"}


def _third_party(t: str) -> bool:
    tokens = set(re.split(r"[\s,.!?।\"'“”‘’]+", t))
    return bool(THIRD_RE.search(t)) or _has(t, THIRD) or _has_word(t, THIRD_WORDS) or bool(tokens & TE_REL)


WRONG = ["wrong number", "galat number", "गलत नंबर", "తప్పు నంబర్", "no one by that name", "koi nahi rehta",
         "yahan koi", "ఆ పేరుతో ఎవరూ"]
NO_MONEY = ["don't have", "dont have", "do not have", "no money", "can't pay", "cannot pay", "cant pay", "paise nahi",
            "paisa nahi", "paise nahin", "nahi de sakta", "nahi de sakti", "पैसे नहीं", "पैसा नहीं", "नहीं दे सकता",
            "నా దగ్గర డబ్బు లేదు", "డబ్బులు లేవు", "కట్టలేను"]
# afraid of threats: police, court, visits, family being told
FEAR = ["police bhej", "police aa", "police case", "police ko", "police mein", "police station", "pulis bhej",
        "call the police", "send the police", "send police", "police will", "jail ho", "jail bhej", "jail jaana",
        "jail mein", "go to jail", "me in jail", "ले जाओगे", "అరెస్ట్", "tell my neighbours", "tell my neighbors", "jail hog", "jail hoga", "jail hogi", "jail ho jayegi", "arrest kar", "arrest me", "arrested", "to court", "court case", "court mein",
        "court le", "case karoge", "case kar doge", "kya karoge", "kya kar loge", "kya kar lenge", "ghar aaoge",
        "ghar aa jaoge", "ghar aayenge", "ghar pe aa", "ghar par aa", "gharwalon ko", "ghar walon ko", "family ko bata",
        "what will you do", "will you send", "are you threatening", "threaten", "dhamki", "recovery agent",
        "agent bhej", "gunde", "goonde", "goons", "bhejoge", "tell my family", "tell my wife", "tell my husband",
        "tell my parents", "tell my boss", "tell my office", "tell my employer", "inform my", "office mein bata",
        "bataoge", "bata doge", "gaadi utha", "gadi utha", "bike utha", "utha loge", "utha le jaoge", "seize my",
        "take my bike", "take my car", "send someone", "come to my house", "come to my home", "come to my office",
        "पुलिस भेज", "पुलिस आ", "पुलिस केस", "पुलिस को", "जेल हो", "जेल भेज", "गिरफ्तार", "कोर्ट में",
        "कोर्ट ले", "क्या करोगे", "क्या कर लोगे", "घर आओगे", "घर आएंगे", "घरवालों को", "घर वालों को", "धमकी",
        "भेजोगे", "बताओगे", "बता दोगे", "उठा लोगे", "పోలీస్", "జైలు", "కోర్టు", "ఏం చేస్తారు", "ఇంటికి వస్తారా",
        "ఇంటికి మనుషుల", "మనుషుల్ని పంప", "ఆఫీసుకి వస్తారా", "బెదిరి"]
# past-tense payment: "UPI se 20 ko bheja tha", "account se kat gaya"
DISPUTE_PAST = re.compile(
    r"\b(di|diya|diye|ki|kiya|kiye|bheja|bheji|bhej di|bhej diya|bhar di|bhar diya|bhara|bhari|jama kiya|"
    r"jama kar di|jama kar diya|transfer kiya|kar di|kar diya|ho gaya|ho gayi|kat gaya|kat gaye|kat gayi)\s+(\w+\s+)?"
    r"(tha|thi|the)\b|(दी|दिया|दिए|की|किया|किए|भेजा|भेजी|भेज दिया|भेज दी|भर दिया|भर दी|भरा|भरी|जमा किया|जमा कर दी|"
    r"ट्रांसफर किया|कर दी|कर दिया|हो गया|हो गई|कट गया|कट गए|कट गई)\s+(\S+\s+)?(था|थी|थे)|"
    r"\b(i|we)\s+(have\s+|had\s+)?(already\s+)?(paid|made (the |a )?payment|sent (the |it|money)|transferred)\b", re.I)
# money already left the account: before a link, "I paid earlier"; after a link, "it went through"
DEBITED = ["auto-debited", "auto debited", "paisa kat", "paise kat", "account se kat", "khate se kat", "amount kat", "kat chuka", "kat chuke",
           "debit ho gaya", "debit ho gaye", "debit ho chuka", "deducted", "got debited", "was debited", "already debited",
           "पैसा कट", "पैसे कट", "अकाउंट से कट", "खाते से कट", "डेबिट हो गया", "कट चुका", "డబ్బులు కట్ అయ్యాయి",
           "డెబిట్ అయింది"]
# "kar chuka", "ho chuka": "already done", which counts only when the sentence is about money
DISPUTE_CTX = ["kar chuka", "kar chuki", "ho chuka", "ho chuki", "कर चुका", "कर चुकी", "हो चुका", "हो चुकी",
               "pay kar diya", "pay kar di", "payment kar diya", "payment kar di", "payment ho gaya", "just paid",
               "paid just now", "bhej diya", "bhar diya", "पेमेंट कर दिया", "पेमेंट हो गया", "भेज दिया", "भर दिया"]
WAIVER_Q = ["waive", "waiver", "maaf", "late fee hata", "penalty hata", "charge hata", "fee hata", "kam kar", "kam ho",
            "reduce", "discount", "settlement", "settle", "ots", "one time settlement", "restructure", "माफ", "माफ़",
            "कम कर", "छूट", "सेटलमेंट", "మాఫీ", "తగ్గించ", "రాయితీ", "సెటిల్"]
CREDIT_Q = ["cibil", "sibil", "credit score", "credit record", "credit history", "सिबिल", "क्रेडिट स्कोर",
            "సిబిల్", "క్రెడిట్ స్కోర్"]
HARDSHIP_RE = re.compile(r"salary.{0,25}\b(nahi|nahin|not)\b.{0,12}(aayi|aaya|aa rahi|mili|mila|paid|come|credited)|"
                         r"सैलरी.{0,25}नहीं.{0,10}(आई|आया|मिली|मिला)|జీతం.{0,20}(రాలేదు|ఇవ్వలేదు)")
# words about life or death that aren't on the distress list: check on the borrower before anything else
LIFE_WORDS = ["jeena", "jeene", "jina", "jeeke", "marna", "marne", "marun", "maru", "marunga", "marungi", "die",
              "suicidal", "hopeless", "zindagi", "zindagee"]
LIFE = ["जीना", "जीने", "मर ", "मर गया", "मर जा", "मर ही", "मरना", "मरने", "मौत", "ज़िंदगी", "जिंदगी",
        "బతక", "బ్రతక", "చావ", "చనిపో", "చచ్చి", "ప్రాణం"]
# ambiguous on their own ("mar gaye, itni garmi"): ask before pausing a willing payer
WEAK_HARDSHIP = ["mar gaya", "mar gayi", "mar gaye", "sick", "unwell", "fired", "not well", "hospital"]
# a past-tense sentence only counts as "already paid" if it is about money, not "maine call kiya tha"
PAY_CTX = ["paisa", "paise", "payment", "pay", "emi", "upi", "amount", "rupaye", "rupees", "₹", "kist", "kisht",
           "installment", "instalment", "transfer", "bheja", "bheji", "jama", "paid", "पैसा", "पैसे", "पेमेंट",
           "भुगतान", "ईएमआई", "किस्त", "किश्त", "रुपये", "भेजा", "भेजी", "जमा", "ట్రాన్స్ఫర్", "bhar diya", "bhar di",
           "bhara", "भर दिया", "भर दी", "भरा"]
DISPUTE = ["settled this", "i settled", "bheja tha", "bhej diya tha", "already sent", "sent it on", "i sent it",
           "भेजा था", "भेज दिया था", "ముందే పంపాను", "పంపేశాను",
           "kar diya tha", "already paid", "paid already", "already pay", "pehle hi de", "pehle hi kar", "pehle hi bhar",
           "pehle hi pay", "kaat liya", "kat liya", "made the payment", "made a payment",
           "de diya tha", "कर दिया था", "पहले ही दे", "पहले ही कर", "पहले ही भर", "काट लिया", "दे दिया था", "ముందే కట్టాను",
           "ఇప్పటికే కట్టాను", "already kattesanu", "already kattanu", "i have paid", "i paid it"]
PAID = ["done", "paid", "ho gaya", "hogaya", "kar diya", "kar di", "pay kar", "हो गया", "कर दिया", "कर दी",
        "కట్టేశాను", "కట్టాను", "అయిపోయింది", "chesanu", "kattesanu", "completed", "transferred"]
PAY_NOW = ["link bhej", "link send", "send the link", "send me the link", "send link", "link de", "abhi kar",
           "abhi pay", "pay now", "pay right away", "pay today", "aaj kar", "लिंक भेज", "अभी कर", "आज कर",
           "లింక్ పంపండి", "లింక్ పంపు", "ఇప్పుడే కడతాను", "ippude", "ఈ రోజే", "right now", "i'll pay now",
           "will pay now", "abhi de", "अभी दे"]
PARTIAL = ["aadha", "half", "partial", "thoda", "kuch hissa", "part of", "some of it", "आधा", "थोड़ा", "कुछ हिस्सा",
           "సగం", "కొంత", "konchem", "kuch paise"]
PROMISE = ["kar dunga", "kar dungi", "de dunga", "de dungi", "dunga", "dungi", "karunga", "karungi", "will pay",
           "i'll pay", "i will pay", "can pay", "कर दूँगा", "कर दूंगा", "दे दूँगा", "दे दूंगा", "दूँगी", "दूंगी",
           "करूँगा", "करूंगा", "కడతాను", "కట్టేస్తాను", "కడతా", "చెల్లిస్తాను", "kadatanu", "chellistanu",
           "salary", "सैलरी", "జీతం", "tak", "तक", "by"]
CALL_REQUEST = ["call me", "call karna", "call karo", "call kariye", "call kijiye", "call back", "callback",
                "phone karna", "phone karo", "कॉल करना", "कॉल करो", "कॉल कीजिए", "फ़ोन करना", "फोन करना",
                "కాల్ చేయండి", "ఫోన్ చేయండి", "call cheyyandi"]
CALLBACK = ["busy", "baad mein", "baad me", "later", "call back", "callback", "meeting", "driving", "बाद में",
            "व्यस्त", "తర్వాత", "బిజీ", "not a good time", "abhi nahi baat", "call me", "call karna", "call karo",
            "call kariye", "call kijiye", "phone karna", "phone karo", "कॉल करना", "कॉल करो", "कॉल कीजिए",
            "फ़ोन करना", "फोन करना", "కాల్ చేయండి", "ఫోన్ చేయండి", "call cheyyandi"]
NOT_PAID = ["not", "nahi", "nahin", "yet", "fail", "failed", "isn't", "isnt", "didn't", "didnt", "haven't",
            "havent", "hasn't", "error", "problem", "issue", "expired", "nahi mila", "nahi aaya", "didn't get", "नहीं", "फेल", "फ़ेल", "दिक्कत", "ఇంకా", "లేదు",
            "కాలేదు", "ఫెయిల్", "సమస్య"]
REFUSE = ["nahi dunga", "nahi dungi", "nahi karunga", "won't pay", "will not pay", "not paying", "नहीं दूँगा",
          "नहीं दूंगा", "नहीं करूँगा", "కట్టను", "kattanu", "nahi bharunga"]
ABUSE = ["bakwas", "shut up", "stupid", "idiot", "nonsense", "बकवास", "बेवकूफ", "చెత్త", "pagal ho kya",
         "pagal hai kya", "aap pagal", "tum pagal", "पागल हो क्या", "पागल है क्या"]
VERIFY_REFUSE = ["kyun bataun", "why should i", "nahi bataunga", "nahi bataungi", "won't tell", "not telling",
                 "क्यों बताऊँ", "नहीं बताऊँगा", "ఎందుకు చెప్పాలి", "చెప్పను"]
AFFIRM_WORDS = ["haan", "haanji", "han", "ha", "ji", "yes", "yeah", "yep", "speaking", "sure", "okay", "ok", "theek",
                "thik", "sahi", "avunu", "sare", "nene", "right", "correct"]
AFFIRM_TOKENS = ["हाँ", "हां", "जी", "हांजी", "ठीक", "అవును", "ఔను", "సరే", "నేనే"]
NOT_OK = ["theek nahi", "thik nahi", "ठीक नहीं", "not ok", "not okay", "బాగోలేదు", "బాలేదు"]
AFFIRM = ["bol raha", "bol rahi", "that's me", "it's me", "this is", "बोल रहा", "बोल रही",
          "అవును", "ఔను", "నేనే", "మాట్లాడుతున్నా", "సరే"]
DENY_WORDS = ["nahi", "nahin", "no", "nope"]
DENY = ["नहीं", "లేదు"]                # "who is this?" is not a no: the agent asks again


def _is_affirm(t: str) -> bool:
    if _has(t, NOT_OK):
        return False
    return _has(t, AFFIRM) or _has_word(t, AFFIRM_WORDS) or _has_token(t, AFFIRM_TOKENS)


def _is_deny(t: str) -> bool:
    return _has(t, DENY) or _has_word(t, DENY_WORDS)


def _weekday_index(text: str):
    names = [
        (0, ["monday", "somvar", "सोमवार", "somavaram", "సోమవారం"]),
        (1, ["tuesday", "mangalvar", "मंगलवार", "mangalavaram", "మంగళవారం"]),
        (2, ["wednesday", "budhvar", "बुधवार", "budhavaram", "బుధవారం"]),
        (3, ["thursday", "guruvar", "गुरुवार", "guruvaram", "గురువారం"]),
        (4, ["friday", "shukravar", "शुक्रवार", "shukravaram", "శుక్రవారం"]),
        (5, ["saturday", "shanivar", "शनिवार", "shanivaram", "శనివారం"]),
        (6, ["sunday", "ravivar", "रविवार", "aadivaram", "ఆదివారం"]),
    ]
    for idx, ws in names:
        if _has(text, ws):
            return idx
    return None


def parse_date(text: str, today: date):
    """Promise date from free text. Returns (date or None, vague: bool)."""
    t = norm_digits(text.lower())
    if _has(t, ["next month", "agle mahine", "agle mahina", "अगले महीने", "vachhe nela", "వచ్చే నెల"]):
        m = re.search(r"(\d{1,2})", t)
        base = today.replace(day=1) + timedelta(days=32)
        day = int(m.group(1)) if m and 1 <= int(m.group(1)) <= 28 else min(today.day, 28)
        return base.replace(day=day), False
    if _has(t, ["next week", "agle hafte", "agle week", "अगले हफ्ते", "अगले हफ़्ते", "vachhe vaaram", "వచ్చే వారం"]):
        return today + timedelta(days=7), False
    mm = _month_date(t, today)
    if mm:
        return mm, False
    m = re.search(r"\b(\d{1,2})\s*(?:din|days|दिन|రోజుల)", t)
    if m and 0 < int(m.group(1)) <= 60:
        return today + timedelta(days=int(m.group(1))), False
    m = re.search(r"(?<![\d₹])(\d{1,2})\s*(?:tak|ko|tk|तक|को|లోపు|కి)(?![a-z])", t)
    if m and 1 <= int(m.group(1)) <= 31:
        t = t[:m.start()] + f"{m.group(1)} tareekh" + t[m.end():]
    m = re.search(r"\b(\d{1,2})\s*(?:st|nd|rd|th)?\s*(?:tareekh|tarikh|तारीख|तारीख़|tarik|date|తేదీ|తారీఖు|న\b|న |of)", t) \
        or re.search(r"(?:on|by)\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b", t) \
        or re.search(r"\b(\d{1,2})\s*న", t)
    if m:
        day = int(m.group(1))
        if 1 <= day <= 31:
            y, mo = today.year, today.month
            if day < today.day:
                mo += 1
                if mo == 13:
                    y, mo = y + 1, 1
            for d in (day, 30, 29, 28):     # clamp to month length
                try:
                    return date(y, mo, d), False
                except ValueError:
                    continue
    wd = _weekday_index(t)
    if wd is not None:
        delta = (wd - today.weekday()) % 7 or 7
        return today + timedelta(days=delta), False
    if _has(t, ["parso", "parson", "परसों", "day after tomorrow", "ellundi", "ఎల్లుండి"]):
        return today + timedelta(days=2), False
    if _has_word(t, ["kal", "tomorrow", "repu"]) or _has(t, ["कल", "రేపు"]):
        return today + timedelta(days=1), False
    if _has_word(t, ["aaj", "today", "ivala", "eeroju"]) or _has(t, ["आज", "ఈ రోజు", "ఈరోజు"]):
        return today, False
    if _has(t, ["salary", "सैलरी", "జీతం", "paise aane", "पैसे आने", "jab paise", "baad mein dunga", "soon", "jaldi"]):
        return None, True
    return None, False


MONTH_WORDS = [
    ["jan", "जनवरी", "జనవరి"], ["feb", "फ़रवरी", "फरवरी", "ఫిబ్రవరి"], ["mar", "मार्च", "మార్చి"],
    ["apr", "अप्रैल", "ఏప్రిల్"], ["may", "मई", "మే"], ["jun", "जून", "జూన్"], ["jul", "जुलाई", "జూలై"],
    ["aug", "अगस्त", "ఆగస్టు"], ["sep", "सितंबर", "సెప్టెంబర్"], ["oct", "अक्टूबर", "అక్టోబర్"],
    ["nov", "नवंबर", "నవంబర్"], ["dec", "दिसंबर", "డిసెంబర్"],
]


def _month_date(t: str, today: date):
    """'25 dec', '2 January', 'दिसंबर 28', 'జనవరి 5'."""
    for i, names in enumerate(MONTH_WORDS):
        for nm in names:
            pat = (r"(?<![a-z])" + nm + r"[a-z]*") if nm.isascii() else re.escape(nm)
            m = re.search(r"(\d{1,2})\s*(?:st|nd|rd|th)?\s*(?:of\s+)?" + pat, t) or re.search(pat + r"\s*(\d{1,2})(?!\d)", t)
            if m:
                day = int(m.group(1))
                year = today.year + (1 if i + 1 < today.month else 0)
                try:
                    return date(year, i + 1, day)
                except ValueError:
                    return None
    return None


def parse_callback_time(text: str, now):
    """'shaam 6 baje', '6 pm', 'kal subah 10', 'సాయంత్రం 6 గంటలకు' -> datetime, else None."""
    from datetime import datetime as _dt
    t = norm_digits(text.lower())
    m = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.|baje|बजे|గంటలకు|గంటల|o'clock|bje)", t)
    if not m:
        m2 = re.search(r"(shaam|sham|शाम|సాయంత్రం|evening|subah|सुबह|ఉదయం|morning|dopahar|दोपहर|afternoon|మధ్యాహ్నం)\s*(\d{1,2})", t)
        if not m2:
            return None
        hour, minute, suffix = int(m2.group(2)), 0, ""
    else:
        hour, minute, suffix = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if hour > 23 or minute > 59:
        return None
    pm = suffix.startswith("p") or _has(t, ["shaam", "sham", "शाम", "సాయంత్రం", "evening", "raat", "रात", "night"])
    afternoon = _has(t, ["dopahar", "दोपहर", "afternoon", "మధ్యాహ్నం"])
    morning = suffix.startswith("a") or _has(t, ["subah", "सुबह", "ఉదయం", "morning"])
    if hour < 12 and (pm or (afternoon and hour <= 5) or (not morning and 1 <= hour <= 7)):
        hour += 12
    day = now.date()
    if _has_word(t, ["kal", "tomorrow", "repu"]) or _has(t, ["कल", "రేపు"]):
        day = day + timedelta(days=1)
    when = _dt.combine(day, _dt.min.time()).replace(hour=hour, minute=minute)
    if when <= now:
        when += timedelta(days=1)
    return when


def parse_amount(text: str, total: int):
    t = norm_digits(text.lower()).replace(",", "")
    if _has(t, ["aadha", "half", "आधा", "సగం", "sagam"]):
        return round(total / 2)
    for m in re.finditer(r"(?:₹|rs\.?|inr)?\s*(\d{3,6})", t):
        v = int(m.group(1))
        if 100 <= v < total and not (2020 <= v <= 2035):
            return v
    return None


def parse_birth_year(text: str):
    m = re.search(r"\b(19[2-9]\d|200\d)\b", norm_digits(text))
    return int(m.group(1)) if m else None


def _says_own_name(t: str, name: str) -> bool:
    """'Nahi nahi, main hi Rahul hoon' / 'No, I'm Rahul' / 'Rahul bol raha hoon' -> the borrower."""
    n = name.lower()
    if not re.search(r"(?<![a-z])" + re.escape(n) + r"(?![a-z])", t):
        return False
    if (re.search(r"(?<![a-z])" + re.escape(n) + r"\s?['’]s\b", t) or re.search(r"\b(i'?m|i am)\s+(his|her)\b", t)
            or re.search(r"\bmy\s+(son|daughter|wife|husband|father|mother|brother|sister|dad|mom|mum)\b", t)):
        return False                       # "I'm Mohan's wife", "Arjun is my son": someone else
    return _has(t, ["main hi", "main ", "i'm", "i am", "this is", "bol raha", "bol rahi", "speaking", "it's",
                    "मैं", "నేనే", "నేను"]) and not THIRD_RE.search(t)


def classify(text: str, stage: str, today: date, total_due: int = 0, now=None, name: str | None = None) -> dict:
    """Return {'intent', 'date', 'date_vague', 'amount', 'birth_year', 'requested_language'}."""
    t = " " + norm_digits(text.lower()).replace("sick of", "tired of") + " "
    out = {"intent": "unclear", "date": None, "date_vague": False, "amount": None,
           "birth_year": parse_birth_year(text), "requested_language": None, "source": "rules",
           "callback_at": None, "digits4": None}
    d4 = re.findall(r"(?<!\d)(\d{4})(?!\d)", norm_digits(text))
    out["digits4"] = d4[0] if d4 else None
    for lang, keys in LANG_REQUEST.items():
        if _has(t, keys):
            out["requested_language"] = lang
    d, vague = parse_date(text, today)
    out["date"], out["date_vague"] = d, vague
    amt = parse_amount(text, total_due) if total_due else None

    def done(intent):
        out["intent"] = intent
        return out

    if _has_phrase(t, DISTRESS):
        out["distress"] = True
        return done("hardship")
    hard = _has_phrase(t, HARDSHIP) or _has_word(t, HARDSHIP_WORDS) or bool(HARDSHIP_RE.search(t))
    if hard:
        strong = (_has_phrase(t, [w for w in HARDSHIP if w not in WEAK_HARDSHIP]) or bool(HARDSHIP_RE.search(t))
                  or _has_word(t, [w for w in HARDSHIP_WORDS if w not in WEAK_HARDSHIP]))
        if not strong and stage in ("resolve", "await_payment", "confirm_ptp"):
            return done("hardship_check")
        return done("hardship")
    if _has_word(t, LIFE_WORDS) or _has(t, LIFE):
        return done("wellbeing_check")
    if _has_prefix(t, FEAR):
        return done("fear")
    if _has_phrase(t, CREDIT_Q):
        return done("credit_question")
    if _has_phrase(t, WAIVER_Q):
        return done("waiver_request")
    if _has(t, HUMAN):
        return done("human_request")
    if _has(t, AI_Q) or _has_word(t, AI_Q_WORDS):
        return done("ai_question")
    if _has(t, ABUSE):
        return done("abuse")
    if out["requested_language"]:
        return done("language_request")
    if now is not None and _has(t, CALLBACK):
        out["callback_at"] = parse_callback_time(text, now)
        if out["callback_at"] is None and d:
            from datetime import datetime as _dt
            out["callback_at"] = _dt.combine(d, _dt.min.time()).replace(hour=11)
    if stage == "confirm_person":
        if _has(t, WRONG):
            return done("wrong_number")
        if _third_party(t) and not THIRD_RE.search(t) and name and _says_own_name(t, name):
            return done("affirm")
        if _third_party(t):
            return done("third_party")
        if name and _says_own_name(t, name):
            return done("affirm")
        if _has(t, CALLBACK):
            return done("callback_later")
        if out["birth_year"] or _is_affirm(t):
            return done("affirm")
        if _is_deny(t):
            return done("deny")
        return out
    if stage == "verify2":
        if out["digits4"]:
            return done("identity_answer")
        if _has(t, VERIFY_REFUSE):
            return done("verify_refusal")
        if _has(t, CALLBACK):
            return done("callback_later")
        return out
    if stage == "verify":
        if out["birth_year"]:
            return done("identity_answer")
        if _has(t, VERIFY_REFUSE):
            return done("verify_refusal")
        if _has(t, CALLBACK):
            return done("callback_later")
        return out
    # resolve / await_payment / confirm_ptp
    if _has(t, REFUSE):
        return done("refuse")
    negated = _has_word(t, [w for w in NOT_PAID if w.isascii()]) or _has(t, [w for w in NOT_PAID if not w.isascii()])
    if stage == "await_payment" and negated and not d and not _has(t, PARTIAL):
        return done("payment_issue")
    past = bool(DISPUTE_PAST.search(t)) and _has_phrase(t, PAY_CTX) and not _has(t, ["call kiya", "phone kiya",
                                                                                      "bola tha", "baat ki"])
    if stage == "await_payment":
        disputed = _has(t, DISPUTE) or past
    else:
        disputed = (_has(t, DISPUTE) or past or _has(t, DEBITED)
                    or (_has(t, DISPUTE_CTX) and _has_phrase(t, PAY_CTX)))
    if stage == "await_payment" and (_has(t, PAID) or _has(t, DEBITED)) and not disputed:
        return done("paid")
    if disputed or (stage == "resolve" and _has(t, ["కట్టేశాను", "kattesanu", "కట్టాను", "చెల్లించాను", "పే చేశాను"])):
        return done("dispute")
    promise_words = _has_phrase(t, PROMISE) and not _has(t, CALL_REQUEST)
    if _has(t, CALLBACK) and not _has(t, PAY_NOW) and not ((d or vague) and promise_words):
        return done("callback_later")
    amount_context = _has(t, ["de sakta", "de sakti", "de dunga", "de dungi", "pay", "can", "abhi", "now", "rupaye",
                              "rupees", "rs", "₹", "aaj", "today", "दे सकता", "दे सकती", "दूँगा", "दूंगा", "रुपये",
                              "अभी", "आज", "కడతాను", "కట్టగలను", "రూపాయలు", "ఇప్పుడు", "ఈ రోజు", "kadatanu"])
    if _has(t, PARTIAL) or (amt and amount_context and stage in ("resolve", "await_payment", "confirm_ptp")):
        out["amount"] = amt or (round(total_due / 2) if total_due else None)
        return done("partial")
    if _has(t, PAY_NOW):
        if _has(t, NO_MONEY):
            return done("deny")            # "I don't have money right now": ask for a date, don't send a link
        return done("pay_now")
    if d or vague or _has_phrase(t, PROMISE):
        return done("promise")
    short = len(t.split()) <= 4            # a bare yes or no; longer sentences we don't understand go to "unclear"
    if short and not _has(t, NOT_OK) and (_has_word(t, AFFIRM_WORDS) or _has_token(t, AFFIRM_TOKENS)):
        return done("pay_now" if stage == "resolve" else "affirm")
    if short and _is_deny(t):
        return done("deny")
    return out
