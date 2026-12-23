"""Spoken lines in Hindi, English and Telugu, plus date and loan-type wording.

The English line is also the 'message plan' that Sarvam 105B rephrases in live mode,
so every key must exist in English. Hindi is written in Devanagari and Telugu in Telugu
script (Bulbul speaks native script best); common banking words stay in English.
"""
from datetime import date, datetime, timedelta

from .config import BANK, HELPLINE

LANG_NAMES = {
    "hi-IN": "Hindi", "en-IN": "English", "te-IN": "Telugu", "ta-IN": "Tamil", "kn-IN": "Kannada",
    "ml-IN": "Malayalam", "mr-IN": "Marathi", "bn-IN": "Bengali", "gu-IN": "Gujarati",
    "pa-IN": "Punjabi", "od-IN": "Odia",
}
TEMPLATE_LANGS = ("hi-IN", "en-IN", "te-IN")

MONTHS = {
    "en-IN": ["January", "February", "March", "April", "May", "June", "July", "August",
              "September", "October", "November", "December"],
    "hi-IN": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर",
              "अक्टूबर", "नवंबर", "दिसंबर"],
    "te-IN": ["జనవరి", "ఫిబ్రవరి", "మార్చి", "ఏప్రిల్", "మే", "జూన్", "జూలై", "ఆగస్టు",
              "సెప్టెంబర్", "అక్టోబర్", "నవంబర్", "డిసెంబర్"],
}
WEEKDAYS = {
    "en-IN": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "hi-IN": ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"],
    "te-IN": ["సోమవారం", "మంగళవారం", "బుధవారం", "గురువారం", "శుక్రవారం", "శనివారం", "ఆదివారం"],
}
LOAN_TYPES = {
    "personal": {"en-IN": "personal loan", "hi-IN": "पर्सनल लोन", "te-IN": "పర్సనల్ లోన్"},
    "vehicle": {"en-IN": "vehicle loan", "hi-IN": "वाहन लोन", "te-IN": "వాహన రుణం"},
    "mudra": {"en-IN": "Mudra loan", "hi-IN": "मुद्रा लोन", "te-IN": "ముద్రా రుణం"},
    "msme": {"en-IN": "business loan", "hi-IN": "बिज़नेस लोन", "te-IN": "వ్యాపార రుణం"},
}
CALLBACK = {"en-IN": "tomorrow at 11 am", "hi-IN": "कल सुबह 11 बजे", "te-IN": "రేపు ఉదయం 11 గంటలకు"}


def callback_phrase(dt: datetime, lang: str, today: date) -> str:
    """'today at 6 pm' / 'कल सुबह 11 बजे' / 'రేపు ఉదయం 11 గంటలకు'."""
    lang = tl(lang)
    days = (dt.date() - today).days
    h12 = dt.hour % 12 or 12
    clock = f"{h12}:{dt.minute:02d}" if dt.minute else f"{h12}"
    if lang == "en-IN":
        day = "today" if days == 0 else "tomorrow" if days == 1 else f"on {WEEKDAYS['en-IN'][dt.weekday()]}"
        return f"{day} at {clock} {'am' if dt.hour < 12 else 'pm'}"
    if lang == "hi-IN":
        day = "आज" if days == 0 else "कल" if days == 1 else WEEKDAYS["hi-IN"][dt.weekday()] + " को"
        part = "सुबह" if dt.hour < 12 else "दोपहर" if dt.hour < 16 else "शाम"
        return f"{day} {part} {clock} बजे"
    day = "ఈ రోజు" if days == 0 else "రేపు" if days == 1 else WEEKDAYS["te-IN"][dt.weekday()]
    part = "ఉదయం" if dt.hour < 12 else "మధ్యాహ్నం" if dt.hour < 16 else "సాయంత్రం"
    return f"{day} {part} {clock} గంటలకు"
HONORIFIC = {"en-IN": "{first}", "hi-IN": "{first} जी", "te-IN": "{first} గారు"}


def tl(lang: str) -> str:
    """Language used for fixed lines; other languages fall back to English (live mode rephrases them)."""
    return lang if lang in TEMPLATE_LANGS else "en-IN"


def fmt_date(d: date, lang: str, weekday: bool = True) -> str:
    lang = tl(lang)
    m = MONTHS[lang][d.month - 1]
    w = WEEKDAYS[lang][d.weekday()]
    if lang == "te-IN":
        return f"{m} {d.day}, {w}" if weekday else f"{m} {d.day}"
    return f"{w}, {d.day} {m}" if weekday else f"{d.day} {m}"


T = {
    # The opening never says "EMI" or "loan": whoever picks up learns nothing until identity is checked.
    "opening": {
        "hi-IN": "नमस्ते! मैं साथी हूँ, Union Bank of India की AI सहायक। यह कॉल गुणवत्ता के लिए रिकॉर्ड की जा रही है। क्या मेरी बात {full} जी से हो रही है?",
        "en-IN": "Hello! I'm Saathi, an AI assistant calling from Union Bank of India. This call is being recorded for quality. Am I speaking with {full}?",
        "te-IN": "నమస్కారం! నేను సాథీ, Union Bank of India నుండి AI అసిస్టెంట్‌ని. ఈ కాల్ నాణ్యత కోసం రికార్డ్ చేయబడుతోంది. నేను {full} గారితో మాట్లాడుతున్నానా?",
    },
    "ask_verify": {
        "hi-IN": "धन्यवाद {hon}। आपकी सुरक्षा के लिए, कृपया अपना जन्म का साल बताइए।",
        "en-IN": "Thank you, {hon}. For your security, could you please tell me your year of birth?",
        "te-IN": "ధన్యవాదాలు {hon}. మీ భద్రత కోసం, దయచేసి మీ పుట్టిన సంవత్సరం చెప్పండి.",
    },
    "verify_retry": {
        "hi-IN": "माफ़ कीजिए, यह हमारे रिकॉर्ड से मेल नहीं खा रहा। क्या आप एक बार फिर अपना जन्म का साल बता सकते हैं?",
        "en-IN": "Sorry, that doesn't match our records. Could you tell me your year of birth once more?",
        "te-IN": "క్షమించండి, ఇది మా రికార్డులతో సరిపోలడం లేదు. దయచేసి మీ పుట్టిన సంవత్సరం మరోసారి చెప్పగలరా?",
    },
    "verify_why": {
        "hi-IN": "मैं समझती हूँ। यह सिर्फ़ यह पक्का करने के लिए है कि मैं सही व्यक्ति से बात कर रही हूँ। मैं कभी OTP, PIN या पासवर्ड नहीं माँगूँगी। क्या आप अपना जन्म का साल बता सकते हैं?",
        "en-IN": "I understand. This is only to make sure I'm speaking to the right person. I will never ask for your OTP, PIN or password. Could you tell me your year of birth?",
        "te-IN": "అర్థమైంది. నేను సరైన వ్యక్తితో మాట్లాడుతున్నానని నిర్ధారించుకోవడానికి మాత్రమే ఇది. నేను ఎప్పుడూ OTP, PIN లేదా పాస్‌వర్డ్ అడగను. మీ పుట్టిన సంవత్సరం చెప్పగలరా?",
    },
    "verify_fail_close": {
        "hi-IN": "कोई बात नहीं। आपकी सुरक्षा के लिए मैं अभी खाते की जानकारी नहीं दे सकती। आप कभी भी बैंक के टोल-फ्री नंबर {helpline} पर कॉल कर सकते हैं। धन्यवाद!",
        "en-IN": "No problem. For your security, I can't share account details right now. You can call the bank's toll-free number {helpline} any time. Thank you!",
        "te-IN": "పర్వాలేదు. మీ భద్రత కోసం, ఇప్పుడు ఖాతా వివరాలు చెప్పలేను. మీరు ఎప్పుడైనా బ్యాంక్ టోల్-ఫ్రీ నంబర్ {helpline} కి కాల్ చేయవచ్చు. ధన్యవాదాలు!",
    },
    "inform_due": {
        "hi-IN": "धन्यवाद, पुष्टि हो गई। {hon}, आपके {loan_type} की {emi} की EMI, जो {due_date} को देनी थी, अभी तक नहीं मिली है। {fee_line}कुल बकाया {amount} है। क्या आप आज भुगतान कर पाएँगे? मैं आपको अभी UPI लिंक भेज सकती हूँ।",
        "en-IN": "Thank you, you're verified. {hon}, the EMI of {emi} on your {loan_type}, due on {due_date}, hasn't been received yet. {fee_line}The total due is {amount}. Would you be able to pay today? I can send you a UPI link right now.",
        "te-IN": "ధన్యవాదాలు, ధృవీకరణ పూర్తైంది. {hon}, మీ {loan_type} కోసం {due_date} న కట్టాల్సిన {emi} EMI ఇంకా అందలేదు. {fee_line}మొత్తం బకాయి {amount}. మీరు ఈ రోజు చెల్లించగలరా? నేను ఇప్పుడే UPI లింక్ పంపగలను.",
    },
    "fee_line": {
        "hi-IN": "इस पर {fee} का लेट चार्ज लगा है। ",
        "en-IN": "A late charge of {fee} has been added. ",
        "te-IN": "దీనిపై {fee} ఆలస్య రుసుము పడింది. ",
    },
    "link_sent": {
        "hi-IN": "मैंने आपके रजिस्टर्ड मोबाइल पर {amount} का UPI लिंक SMS से भेज दिया है। यह लिंक सिर्फ़ Union Bank के नाम से खुलेगा। भुगतान हो जाए तो बताइए।",
        "en-IN": "I've sent a UPI payment link for {amount} to your registered mobile by SMS. It will only open in Union Bank's name. Let me know once it's done.",
        "te-IN": "మీ రిజిస్టర్డ్ మొబైల్‌కి {amount} కోసం UPI లింక్ SMS ద్వారా పంపాను. అది Union Bank పేరుతో మాత్రమే తెరుచుకుంటుంది. చెల్లింపు అయ్యాక చెప్పండి.",
    },
    "paid_close": {
        "hi-IN": "भुगतान मिल गया है, धन्यवाद {hon}! आपको SMS से रसीद मिल जाएगी। कोई शिकायत हो तो {helpline} पर कॉल करें। आपका दिन शुभ हो!",
        "en-IN": "Payment received, thank you {hon}! You'll get a receipt by SMS. For any complaint, call {helpline}. Have a good day!",
        "te-IN": "చెల్లింపు అందింది, ధన్యవాదాలు {hon}! రసీదు SMS ద్వారా వస్తుంది. ఏదైనా ఫిర్యాదు ఉంటే {helpline} కి కాల్ చేయండి. శుభదినం!",
    },
    "ask_date": {
        "hi-IN": "कोई बात नहीं। आप किस तारीख तक भुगतान कर पाएँगे?",
        "en-IN": "No problem. By which date will you be able to pay?",
        "te-IN": "పర్వాలేదు. మీరు ఏ తేదీ లోపు చెల్లించగలరు?",
    },
    "ask_date_specific": {
        "hi-IN": "ठीक है। कृपया कोई पक्की तारीख बताइए, जैसे शुक्रवार या कोई तारीख, ताकि मैं उसे दर्ज कर सकूँ।",
        "en-IN": "Alright. Could you give me a specific date, like Friday or a date of the month, so I can note it?",
        "te-IN": "సరే. దయచేసి శుక్రవారం లాంటి రోజు లేదా ఒక తేదీ చెప్పండి, నేను నమోదు చేస్తాను.",
    },
    "ptp_readback": {
        "hi-IN": "बस पुष्टि कर लूँ: आप {date} तक {amount} का भुगतान करेंगे। क्या यह सही है?",
        "en-IN": "Just to confirm: you'll pay {amount} by {date}. Is that right?",
        "te-IN": "ఒకసారి నిర్ధారించుకుంటాను: మీరు {date} లోపు {amount} చెల్లిస్తారు. ఇది సరైనదేనా?",
    },
    "partial_ptp_readback": {
        "hi-IN": "ज़रूर। मैंने अभी {partial} का UPI लिंक भेज दिया है। बस पुष्टि कर लूँ: बाकी {remaining} आप {date} तक देंगे। क्या यह सही है?",
        "en-IN": "Sure. I've sent a UPI link for {partial} now. Just to confirm: you'll pay the remaining {remaining} by {date}. Is that right?",
        "te-IN": "తప్పకుండా. ఇప్పుడే {partial} కోసం UPI లింక్ పంపాను. ఒకసారి నిర్ధారించుకుంటాను: మిగిలిన {remaining} మీరు {date} లోపు కడతారు. ఇది సరైనదేనా?",
    },
    "payment_not_seen": {
        "hi-IN": "कोई बात नहीं। मैं लिंक दोबारा भेज सकती हूँ, या आप अपनी सुविधा की किसी तारीख तक भुगतान कर सकते हैं। आप क्या चाहेंगे?",
        "en-IN": "No problem. I can send the link again, or you can pay by a date that suits you. Which would you prefer?",
        "te-IN": "పర్వాలేదు. నేను లింక్ మళ్ళీ పంపగలను, లేదా మీకు వీలైన తేదీ లోపు చెల్లించవచ్చు. మీకు ఏది సరిపోతుంది?",
    },
    "payment_pending": {
        "hi-IN": "धन्यवाद। मुझे अभी भुगतान दिख नहीं रहा, इसमें एक मिनट लग सकता है। क्या आप देख सकते हैं कि भुगतान पूरा हुआ? अगर नहीं हुआ, तो मैं लिंक दोबारा भेज सकती हूँ।",
        "en-IN": "Thank you. I can't see the payment on my side yet; it can take a minute to show. Could you check that it went through? If it failed, I can send the link again.",
        "te-IN": "ధన్యవాదాలు. నాకు ఇంకా చెల్లింపు కనిపించడం లేదు, కనిపించడానికి ఒక నిమిషం పట్టవచ్చు. చెల్లింపు పూర్తైందో ఒకసారి చూడగలరా? విఫలమైతే లింక్ మళ్ళీ పంపగలను.",
    },
    "paid_unconfirmed_close": {
        "hi-IN": "धन्यवाद। मैंने दर्ज कर लिया है कि आपने आज भुगतान किया है। भुगतान मिलते ही आपको SMS से रसीद आ जाएगी; अगर नहीं मिला, तो हम आपको बताएँगे। कोई शिकायत हो तो {helpline} पर कॉल करें।",
        "en-IN": "Thank you. I've noted that you paid today. As soon as it reaches us you'll get a receipt by SMS; if it doesn't arrive, we'll let you know. For any complaint, call {helpline}.",
        "te-IN": "ధన్యవాదాలు. మీరు ఈ రోజు చెల్లించారని నమోదు చేశాను. చెల్లింపు అందగానే SMS ద్వారా రసీదు వస్తుంది; అందకపోతే మీకు తెలియజేస్తాము. ఏదైనా ఫిర్యాదు ఉంటే {helpline} కి కాల్ చేయండి.",
    },
    "distress_care": {
        "hi-IN": "मुझे बहुत दुख है कि आप इस मुश्किल से गुज़र रहे हैं। आप मायने रखते हैं, और मैं भुगतान की कोई बात नहीं करूँगी। मैं अभी आपको बैंक के एक व्यक्ति से जोड़ रही हूँ। आप Tele-MANAS की मुफ़्त, 24 घंटे चलने वाली मानसिक स्वास्थ्य हेल्पलाइन 14416 पर भी कॉल कर सकते हैं।",
        "en-IN": "I'm really sorry you're going through this. You matter, and I won't talk about payment. I'm connecting you to a person from the bank right now. You can also call Tele-MANAS, the free 24-hour mental health helpline, on 14416.",
        "te-IN": "మీరు ఇంత కష్టంలో ఉన్నందుకు చాలా బాధగా ఉంది. మీరు ముఖ్యం, నేను చెల్లింపు గురించి మాట్లాడను. ఇప్పుడే మిమ్మల్ని బ్యాంక్‌లోని ఒక వ్యక్తితో కలుపుతున్నాను. మీరు Tele-MANAS ఉచిత 24 గంటల మానసిక ఆరోగ్య హెల్ప్‌లైన్ 14416 కి కూడా కాల్ చేయవచ్చు.",
    },
    "distress_unverified": {
        "hi-IN": "मुझे बहुत दुख है कि आप इस मुश्किल से गुज़र रहे हैं। आप मायने रखते हैं। मैं अभी आपको बैंक के एक व्यक्ति से जोड़ रही हूँ। आप Tele-MANAS की मुफ़्त, 24 घंटे चलने वाली मानसिक स्वास्थ्य हेल्पलाइन 14416 पर भी कॉल कर सकते हैं।",
        "en-IN": "I'm really sorry you're going through this. You matter. I'm connecting you to a person from the bank right now. You can also call Tele-MANAS, the free 24-hour mental health helpline, on 14416.",
        "te-IN": "మీరు ఇంత కష్టంలో ఉన్నందుకు చాలా బాధగా ఉంది. మీరు ముఖ్యం. ఇప్పుడే మిమ్మల్ని బ్యాంక్‌లోని ఒక వ్యక్తితో కలుపుతున్నాను. మీరు Tele-MANAS ఉచిత 24 గంటల మానసిక ఆరోగ్య హెల్ప్‌లైన్ 14416 కి కూడా కాల్ చేయవచ్చు.",
    },
    "partial_link_note": {
        "hi-IN": "मैंने अभी {partial} का UPI लिंक भेज दिया है।",
        "en-IN": "I've sent a UPI link for {partial} now.",
        "te-IN": "ఇప్పుడే {partial} కోసం UPI లింక్ పంపాను.",
    },
    "window_note": {
        "hi-IN": "मैं सिर्फ़ सुबह 8 से शाम 7 बजे के बीच कॉल कर सकती हूँ। ",
        "en-IN": "I can only call between 8 am and 7 pm. ",
        "te-IN": "నేను ఉదయం 8 నుండి సాయంత్రం 7 గంటల మధ్య మాత్రమే కాల్ చేయగలను. ",
    },
    "hardship_check": {
        "hi-IN": "मैं ठीक से समझना चाहती हूँ। क्या आप किसी मुश्किल से गुज़र रहे हैं, जैसे नौकरी जाना या बीमारी, जिसकी वजह से अभी भुगतान करना मुश्किल है?",
        "en-IN": "I want to make sure I understand. Are you going through a difficulty, like a job loss or an illness, that makes it hard to pay right now?",
        "te-IN": "నేను సరిగ్గా అర్థం చేసుకోవాలనుకుంటున్నాను. ఉద్యోగం పోవడం లేదా అనారోగ్యం లాంటి ఏదైనా ఇబ్బంది వల్ల ఇప్పుడు చెల్లించడం కష్టంగా ఉందా?",
    },
    "ask_factor2": {
        "hi-IN": "धन्यवाद। अब कृपया अपनी खाता संख्या के आख़िरी चार अंक बताइए।",
        "en-IN": "Thank you. And the last four digits of your account number, please?",
        "te-IN": "ధన్యవాదాలు. ఇప్పుడు దయచేసి మీ ఖాతా నంబర్ చివరి నాలుగు అంకెలు చెప్పండి.",
    },
    "factor2_retry": {
        "hi-IN": "माफ़ कीजिए, यह मेल नहीं खा रहा। क्या आप आख़िरी चार अंक एक बार फिर बता सकते हैं?",
        "en-IN": "Sorry, that doesn't match. Could you check the last four digits once more?",
        "te-IN": "క్షమించండి, ఇది సరిపోలడం లేదు. చివరి నాలుగు అంకెలు మరోసారి చెప్పగలరా?",
    },
    "ptp_confirm": {
        "hi-IN": "ठीक है, मैंने {date} तक {amount} के भुगतान का वादा दर्ज कर लिया है। एक दिन पहले आपको SMS रिमाइंडर और UPI लिंक आएगा। कोई शिकायत हो तो {helpline} पर कॉल करें। धन्यवाद {hon}!",
        "en-IN": "Done. I've recorded your promise to pay {amount} by {date}. You'll get an SMS reminder with a UPI link a day before. For any complaint, call {helpline}. Thank you, {hon}!",
        "te-IN": "సరే, {date} లోపు {amount} చెల్లిస్తానని మీ మాట నమోదు చేశాను. ఒక రోజు ముందు SMS రిమైండర్, UPI లింక్ వస్తాయి. ఏదైనా ఫిర్యాదు ఉంటే {helpline} కి కాల్ చేయండి. ధన్యవాదాలు {hon}!",
    },
    "ptp_counter": {
        "hi-IN": "मैं समझती हूँ। लेकिन {date} तक रुकने से लेट चार्ज बढ़ेगा और आपके क्रेडिट स्कोर पर असर पड़ सकता है। क्या आप {latest} तक भुगतान कर सकते हैं? चाहें तो अभी कुछ हिस्सा भी दे सकते हैं।",
        "en-IN": "I understand. But waiting until {date} would add late charges and could affect your credit score. Could you pay by {latest}? You can also pay part of it now if that helps.",
        "te-IN": "అర్థమైంది. కానీ {date} వరకు ఆగితే ఆలస్య రుసుము పెరుగుతుంది, మీ క్రెడిట్ స్కోర్‌పై ప్రభావం పడవచ్చు. మీరు {latest} లోపు చెల్లించగలరా? కావాలంటే ఇప్పుడు కొంత భాగం కూడా కట్టవచ్చు.",
    },
    "ptp_counter_human": {
        "hi-IN": "ठीक है। इतने लंबे समय के लिए बैंक अधिकारी ही मदद कर सकते हैं। मैंने आपकी ब्रांच के अधिकारी से कॉलबैक बुक कर दिया है, वे {callback} आपसे बात करेंगे। कोई शिकायत हो तो {helpline} पर कॉल करें। धन्यवाद!",
        "en-IN": "Alright. For a longer extension, a bank officer needs to help. I've booked a callback from your branch officer; they'll call you {callback}. For any complaint, call {helpline}. Thank you!",
        "te-IN": "సరే. ఇంత ఎక్కువ సమయానికి బ్యాంక్ అధికారి మాత్రమే సహాయం చేయగలరు. మీ బ్రాంచ్ అధికారి నుండి కాల్‌బ్యాక్ బుక్ చేశాను, వారు {callback} మీతో మాట్లాడతారు. ఏదైనా ఫిర్యాదు ఉంటే {helpline} కి కాల్ చేయండి. ధన్యవాదాలు!",
    },
    "partial_ack": {
        "hi-IN": "ज़रूर। मैंने अभी {partial} का UPI लिंक भेज दिया है। बाकी {remaining} आप किस तारीख तक दे पाएँगे?",
        "en-IN": "Sure. I've sent a UPI link for {partial} now. By which date can you pay the remaining {remaining}?",
        "te-IN": "తప్పకుండా. ఇప్పుడే {partial} కోసం UPI లింక్ పంపాను. మిగిలిన {remaining} ఏ తేదీ లోపు కట్టగలరు?",
    },
    "hardship_care": {
        "hi-IN": "यह सुनकर बहुत दुख हुआ, {hon}। ऐसे समय में मैं आप पर भुगतान का दबाव नहीं डालूँगी। मैंने आपका केस बैंक अधिकारी को भेज दिया है, वे {callback} आपसे बात करके आपके लिए उपलब्ध विकल्प समझाएँगे। तब तक इस बारे में कोई ऑटोमेटेड कॉल नहीं आएगी। आप चाहें तो {helpline} पर भी बात कर सकते हैं। अपना ध्यान रखिए।",
        "en-IN": "I'm really sorry to hear that, {hon}. I won't press you for payment at a time like this. I've passed your case to a bank officer, who will call you {callback} to explain the options available to you. Until then, you won't get automated calls about this. You can also call {helpline} any time. Please take care.",
        "te-IN": "ఇది విని చాలా బాధగా ఉంది, {hon}. ఇలాంటి సమయంలో చెల్లింపు కోసం ఒత్తిడి చేయను. మీ విషయాన్ని బ్యాంక్ అధికారికి పంపాను, వారు {callback} మీతో మాట్లాడి మీకు అందుబాటులో ఉన్న ఎంపికలు వివరిస్తారు. అప్పటి వరకు దీని గురించి ఆటోమేటిక్ కాల్స్ రావు. కావాలంటే {helpline} కి కూడా కాల్ చేయవచ్చు. జాగ్రత్తగా ఉండండి.",
    },
    "hardship_unverified": {
        "hi-IN": "यह सुनकर दुख हुआ। मैं बैंक के एक अधिकारी से आपको {callback} कॉल करवाती हूँ। आप चाहें तो {helpline} पर भी बात कर सकते हैं। अपना ध्यान रखिए।",
        "en-IN": "I'm sorry to hear that. I'll arrange for a bank officer to call you {callback}. You can also call {helpline}. Please take care.",
        "te-IN": "ఇది విని బాధగా ఉంది. బ్యాంక్ అధికారి {callback} మీకు కాల్ చేసేలా ఏర్పాటు చేస్తాను. కావాలంటే {helpline} కి కూడా కాల్ చేయవచ్చు. జాగ్రత్తగా ఉండండి.",
    },
    "dispute_ack": {
        "hi-IN": "बताने के लिए धन्यवाद। मैंने शिकायत संख्या {ref} दर्ज कर दी है। टीम 2 कामकाजी दिनों में आपका भुगतान जाँचेगी, और तब तक इस EMI के लिए कोई कॉल नहीं आएगी। रसीद या UTR नंबर हो तो {helpline} पर बता सकते हैं। धन्यवाद!",
        "en-IN": "Thanks for telling me. I've logged service request {ref}. The team will check your payment within 2 working days, and you won't get calls about this EMI until then. If you have a receipt or UTR number, you can share it on {helpline}. Thank you!",
        "te-IN": "చెప్పినందుకు ధన్యవాదాలు. ఫిర్యాదు సంఖ్య {ref} నమోదు చేశాను. టీమ్ 2 పని దినాల్లో మీ చెల్లింపును తనిఖీ చేస్తుంది, అప్పటి వరకు ఈ EMI గురించి కాల్స్ రావు. రసీదు లేదా UTR నంబర్ ఉంటే {helpline} లో చెప్పవచ్చు. ధన్యవాదాలు!",
    },
    "handoff": {
        "hi-IN": "ज़रूर। मैंने बैंक अधिकारी से आपके लिए कॉलबैक बुक कर दिया है, वे {callback} आपको कॉल करेंगे। आप चाहें तो अभी {helpline} पर भी बात कर सकते हैं। धन्यवाद!",
        "en-IN": "Of course. I've booked a callback from a bank officer; they'll call you {callback}. You can also speak to someone now on {helpline}. Thank you!",
        "te-IN": "తప్పకుండా. బ్యాంక్ అధికారి నుండి కాల్‌బ్యాక్ బుక్ చేశాను, వారు {callback} మీకు కాల్ చేస్తారు. కావాలంటే ఇప్పుడే {helpline} లో కూడా మాట్లాడవచ్చు. ధన్యవాదాలు!",
    },
    "wellbeing_check": {
        "hi-IN": "मैं पहले यह जानना चाहती हूँ कि आप ठीक हैं। क्या मैं अभी आपकी बात किसी व्यक्ति से करवा दूँ?",
        "en-IN": "Before anything else, I want to make sure you're okay. Would you like me to connect you to a person right now?",
        "te-IN": "ముందుగా, మీరు బాగున్నారో లేదో తెలుసుకోవాలనుకుంటున్నాను. ఇప్పుడే మిమ్మల్ని ఒక వ్యక్తితో మాట్లాడించమంటారా?",
    },
    "credit_answer": {
        "hi-IN": "जल्दी भुगतान करना आपके क्रेडिट रिकॉर्ड के लिए सबसे अच्छा है: EMI जितनी देर बकाया रहती है, स्कोर पर उतना असर पड़ सकता है। ",
        "en-IN": "Paying soon is the best way to protect your credit record: the longer an EMI stays unpaid, the more it can affect your score. ",
        "te-IN": "త్వరగా చెల్లించడమే మీ క్రెడిట్ రికార్డ్‌కు మంచిది: EMI ఎంత ఆలస్యమైతే, స్కోర్‌పై అంత ప్రభావం ఉండవచ్చు. ",
    },
    "waiver_answer": {
        "hi-IN": "मैं खुद कोई चार्ज या EMI नहीं बदल सकती। आप चाहें तो कोई बैंक अधिकारी आपसे विकल्पों पर बात करने के लिए कॉल करेंगे; बस कहिए। ",
        "en-IN": "I can't change any charges or the EMI myself. If you'd like, a bank officer can call you to talk about options; just say so. ",
        "te-IN": "నేను ఏ ఛార్జీలు గానీ EMI గానీ మార్చలేను. మీరు కోరితే, బ్యాంక్ అధికారి మీకు కాల్ చేసి ఆప్షన్ల గురించి మాట్లాడతారు; చెప్పండి చాలు. ",
    },
    "verify_first": {
        "hi-IN": "इस बारे में मैं आपकी पहचान की पुष्टि होने के बाद ही बात कर सकती हूँ। ",
        "en-IN": "I can talk about that once I've confirmed who I'm speaking with. ",
        "te-IN": "మీ గుర్తింపు నిర్ధారించిన తర్వాతే నేను దాని గురించి మాట్లాడగలను. ",
    },
    "lang_officer": {
        "hi-IN": "माफ़ कीजिए, इस लाइन पर मैं हिंदी, अंग्रेज़ी और तेलुगु में ही बात कर सकती हूँ। {lang_name} बोलने वाले बैंक अधिकारी आपको {callback} कॉल करेंगे, या आप {helpline} पर कॉल कर सकते हैं। धन्यवाद!",
        "en-IN": "I'm sorry, on this line I can only speak Hindi, English and Telugu. A bank officer who speaks {lang_name} will call you {callback}, or you can call {helpline}. Thank you!",
        "te-IN": "క్షమించండి, ఈ లైన్‌లో నేను హిందీ, ఇంగ్లీష్, తెలుగు మాత్రమే మాట్లాడగలను. {lang_name} మాట్లాడే బ్యాంక్ అధికారి మీకు {callback} కాల్ చేస్తారు, లేదా మీరు {helpline} కి కాల్ చేయవచ్చు. ధన్యవాదాలు!",
    },
    "reassure": {
        "hi-IN": "घबराइए मत। यह कॉल सिर्फ़ आपकी मदद के लिए है, और RBI के नियमों के तहत हम सिर्फ़ आपसे, हमेशा आदर से बात करते हैं। ",
        "en-IN": "Please don't worry. This call is only to help you, and under RBI's rules we speak only with you, always politely. ",
        "te-IN": "భయపడకండి. ఈ కాల్ మీకు సహాయం చేయడానికే, RBI నియమాల ప్రకారం మేము మీతో మాత్రమే, ఎప్పుడూ గౌరవంగా మాట్లాడతాము. ",
    },
    "ai_honest": {
        "hi-IN": "जी हाँ, मैं एक AI सहायक हूँ, जो Union Bank of India की ओर से कॉल कर रही है। मैं कभी OTP, PIN या पासवर्ड नहीं माँगती। आप चाहें तो बैंक के टोल-फ्री नंबर {helpline} पर कॉल करके पुष्टि कर सकते हैं, या किसी अधिकारी से बात कर सकते हैं। ",
        "en-IN": "Yes, I'm an AI assistant calling on behalf of Union Bank of India. I never ask for your OTP, PIN or password. If you like, you can call the bank's toll-free number {helpline} to confirm, or ask to speak to an officer. ",
        "te-IN": "అవును, నేను Union Bank of India తరఫున కాల్ చేస్తున్న AI అసిస్టెంట్‌ని. నేను ఎప్పుడూ OTP, PIN లేదా పాస్‌వర్డ్ అడగను. కావాలంటే బ్యాంక్ టోల్-ఫ్రీ నంబర్ {helpline} కి కాల్ చేసి నిర్ధారించుకోవచ్చు, లేదా అధికారితో మాట్లాడవచ్చు. ",
    },
    "reask_person": {
        "hi-IN": "क्या मेरी बात {full} जी से हो रही है?",
        "en-IN": "Am I speaking with {full}?",
        "te-IN": "నేను {full} గారితో మాట్లాడుతున్నానా?",
    },
    "ask_verify_short": {
        "hi-IN": "कृपया अपना जन्म का साल बताइए।",
        "en-IN": "Could you please tell me your year of birth?",
        "te-IN": "దయచేసి మీ పుట్టిన సంవత్సరం చెప్పండి.",
    },
    "ask_pay_short": {
        "hi-IN": "क्या आप आज भुगतान कर पाएँगे, या कोई तारीख बताना चाहेंगे?",
        "en-IN": "Would you be able to pay today, or would you like to give me a date?",
        "te-IN": "మీరు ఈ రోజు చెల్లించగలరా, లేదా ఏదైనా తేదీ చెప్పాలనుకుంటున్నారా?",
    },
    "await_pay_short": {
        "hi-IN": "भुगतान हो जाए तो बताइए, या कोई तारीख बताना चाहें तो वह भी बता सकते हैं।",
        "en-IN": "Let me know once the payment is done, or give me a date if that's easier.",
        "te-IN": "చెల్లింపు అయ్యాక చెప్పండి, లేదా వీలైతే ఒక తేదీ చెప్పండి.",
    },
    "third_party_close": {
        "hi-IN": "कोई बात नहीं, धन्यवाद। कृपया उन्हें बता दीजिए कि Union Bank से कॉल आया था। वे अपनी सुविधा से {helpline} पर कॉल कर सकते हैं। धन्यवाद!",
        "en-IN": "No problem, thank you. Please let them know Union Bank called. They can call {helpline} at their convenience. Thank you!",
        "te-IN": "పర్వాలేదు, ధన్యవాదాలు. Union Bank నుండి కాల్ వచ్చిందని దయచేసి వారికి చెప్పండి. వారు వీలైనప్పుడు {helpline} కి కాల్ చేయవచ్చు. ధన్యవాదాలు!",
    },
    "wrong_number_close": {
        "hi-IN": "माफ़ कीजिए, शायद गलत नंबर लग गया। हम अपना रिकॉर्ड ठीक कर लेंगे। आपका दिन शुभ हो!",
        "en-IN": "Sorry, I may have the wrong number. We'll update our records. Have a good day!",
        "te-IN": "క్షమించండి, బహుశా తప్పు నంబర్‌కి కాల్ వచ్చింది. మా రికార్డులు సరిచేస్తాము. శుభదినం!",
    },
    "callback_later": {
        "hi-IN": "ज़रूर, मैं आपको {callback} दोबारा कॉल करूँगी। कोई शिकायत हो तो {helpline} पर कॉल करें। धन्यवाद!",
        "en-IN": "Sure, I'll call you back {callback}. For any complaint, call {helpline}. Thank you!",
        "te-IN": "తప్పకుండా, {callback} మళ్ళీ కాల్ చేస్తాను. ఏదైనా ఫిర్యాదు ఉంటే {helpline} కి కాల్ చేయండి. ధన్యవాదాలు!",
    },
    "refuse_soft": {
        "hi-IN": "मैं समझती हूँ। बस इतना बताना ज़रूरी है कि देरी से लेट चार्ज बढ़ता है और क्रेडिट स्कोर पर असर पड़ सकता है। अगर भुगतान में कोई परेशानी है तो बताइए, हम मदद कर सकते हैं। क्या आप कोई तारीख बता सकते हैं?",
        "en-IN": "I understand. I just need to mention that delays add late charges and can affect your credit score. If something is making it hard to pay, tell me and we can help. Could you give me a date?",
        "te-IN": "అర్థమైంది. ఆలస్యం వల్ల ఆలస్య రుసుము పెరుగుతుంది, క్రెడిట్ స్కోర్‌పై ప్రభావం పడవచ్చు అని మాత్రం చెప్పాలి. చెల్లించడంలో ఏదైనా ఇబ్బంది ఉంటే చెప్పండి, మేము సహాయం చేయగలం. ఏదైనా తేదీ చెప్పగలరా?",
    },
    "refuse_close": {
        "hi-IN": "ठीक है, {hon}। मैं आपका जवाब दर्ज कर रही हूँ। जब भी आप तैयार हों, {helpline} पर कॉल करें या UPI से भुगतान करें। धन्यवाद।",
        "en-IN": "Alright, {hon}. I'll note your response. Whenever you're ready, call {helpline} or pay by UPI. Thank you.",
        "te-IN": "సరే {hon}. మీ సమాధానం నమోదు చేస్తున్నాను. మీరు సిద్ధమైనప్పుడు {helpline} కి కాల్ చేయండి లేదా UPI ద్వారా చెల్లించండి. ధన్యవాదాలు.",
    },
    "abuse_close": {
        "hi-IN": "मुझे खेद है कि आप परेशान हैं। मैं अभी कॉल समाप्त कर रही हूँ। कोई शिकायत हो तो {helpline} पर कॉल करें। धन्यवाद।",
        "en-IN": "I'm sorry you're upset. I'll end the call now. If you have a complaint, please call {helpline}. Thank you.",
        "te-IN": "మీరు బాధపడుతున్నందుకు క్షమించండి. ఇప్పుడు కాల్ ముగిస్తున్నాను. ఫిర్యాదు ఉంటే {helpline} కి కాల్ చేయండి. ధన్యవాదాలు.",
    },
    "clarify": {
        "hi-IN": "माफ़ कीजिए, मैं ठीक से समझ नहीं पाई। ",
        "en-IN": "Sorry, I didn't quite catch that. ",
        "te-IN": "క్షమించండి, నాకు సరిగ్గా అర్థం కాలేదు. ",
    },
    "lang_switch": {
        "hi-IN": "ज़रूर, अब हिंदी में बात करते हैं। ",
        "en-IN": "Sure, let's continue in {lang_name}. ",
        "te-IN": "తప్పకుండా, ఇప్పుడు తెలుగులో మాట్లాడదాం. ",
    },
}


def render(key: str, lang: str, **facts) -> str:
    """Fill a fixed line. Missing language -> English."""
    lang = tl(lang)
    base = dict(helpline=HELPLINE, bank=BANK, callback=CALLBACK[lang], lang_name=LANG_NAMES.get(lang, "English"))
    if "first" in facts:
        base["hon"] = HONORIFIC[lang].format(first=facts["first"])
    base.update(facts)
    return T[key][lang].format(**base)
