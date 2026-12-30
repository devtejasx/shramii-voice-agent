"""Reads a customer's own words without a language model. Only the public demo uses it.

The 7B model needs a computer like a laptop, and the free web host is too small for it. So online:
  1. a reply or question from the script gets the answer that the real model gave on the laptop (recorded.json),
  2. any other words are read here, with lists of common phrases in English, Hindi and Hindi in English letters.
The checks in voice_agent/detail.py still run afterwards. What this file cannot read, the agent asks again or gives to a human.
"""
import json
import re
from pathlib import Path

from voice_agent.calling import STOP
from voice_agent.detail import ANY_TIME, NOT_HOME, TIME, VAGUE
from voice_agent.models import ReplyFacts
from voice_agent.rag import load_passages

RECORDED = json.loads(Path(__file__).with_name("recorded.json").read_text(encoding="utf-8"))

# ---- what is wrong. Hindi phrases become English. An English sentence is kept as the customer said it. ----
FAULTS = [
    (r"chingaari|chingari|चिंगारी", "gives off sparks"), (r"jalne ki|जलने की|aag jaisi", "has a burning smell"),
    (r"dhuaa?n|धुआँ|धुआं", "gives off smoke"), (r"jhatka|current lag|झटका|करंट", "gives an electric shock"),
    (r"thand[aiy]+ (hawa )?na|ठंड[ाीे]( हवा)? नहीं|cooling na", "is not cooling"), (r"garam na|गर[मी]?म? नहीं|गर्म नहीं", "is not heating"),
    (r"dheere.*garam|der se garam", "heats slowly"), (r"tapak|ris raha|leak (kar|ho)|टपक|रिस रहा|लीक", "leaks water"),
    (r"band ho ja|बंद हो जा", "turns off by itself"), (r"chalu na|start na|on na|चालू नहीं|शुरू नहीं|band (hai|pad)|बंद (है|पड़)", "does not start"),
    (r"awaa?z|shor |आवाज़ (कर|आ रही|बहुत)|बहुत आवाज़|शोर", "makes a noise"), (r"tasveer|picture na|तस्वीर नहीं", "has no picture"),
    (r"ghoom na|घूम नहीं", "does not spin"), (r"hilt[ai]|hil rah|हिलत|हिल रह", "shakes a lot"), (r"badbu|बदबू", "has a bad smell"), (r"kaam na|काम नहीं|kharab|ख़राब|खराब", "does not work"),
]
FILLER = set("haan ha ji yes ok okay hello theek thik hai bas karwana boliye thanks please actually well my the a is it hi no nahi pata जी हाँ हां ठीक है".split())

# ---- when ----
HOURS = {"nau": 9, "नौ": 9, "das": 10, "दस": 10, "gyarah": 11, "ग्यारह": 11, "barah": 12, "बारह": 12, "ek": 1, "एक": 1, "do": 2, "दो": 2,
         "teen": 3, "तीन": 3, "char": 4, "chaar": 4, "चार": 4, "paanch": 5, "panch": 5, "पांच": 5, "पाँच": 5}
HOUR = re.compile(rf"(?<!\S)(\d+|{'|'.join(HOURS)})(?::\d\d)?\s*(?:am|pm|a\.m|p\.m|baje|bje|बजे|o'?clock|(?:to|-|and|se|से)\s*\d)|(?:at|between)\s+(\d+)", re.I)
SLOT_OF_HOUR = {9: "09-11", 10: "09-11", 11: "11-13", 12: "11-13", 1: "11-13", 2: "14-16", 3: "14-16", 4: "16-18", 5: "16-18"}
BOOKED = r"same time|booked|(wahi|yahi|usi|us) (time|samay|pe|par)|(time|samay) (wahi|yahi)|time (theek|thik|sahi|is fine|is ok|is good)|(that|the) time|(वही|यही|उसी) (समय|टाइम|ठीक)|(समय|टाइम) (वही|यही|ठीक)"
PART_OF_DAY = [(r"morning|subah|सुबह", "09-11"), (r"noon|dopahar|दोपहर", "14-16"), (r"evening|shaam|sham\b|शाम", "16-18")]
DAYS = [(r"day after tomorrow|parso|परसों", "day after tomorrow"), (r"next week|agle hafte|अगले हफ़?्ते", "next week"), (r"monday|somva+r|सोमवार", "Monday"),
        (r"tuesday|mangalva+r|मंगलवार", "Tuesday"), (r"wednesday|budhva+r|बुधवार", "Wednesday"), (r"thursday|guruva+r|गुरुवार", "Thursday"),
        (r"friday|shukrava+r|शुक्रवार", "Friday"), (r"saturday|shaniva+r|शनिवार", "Saturday"), (r"sunday|raviva+r|itva+r|रविवार", "Sunday")]
AWAY = r"travell?ing|out of (town|station)|bahar (ja|hu|hoon)|बाहर (जा|हूँ|हूं)"
CANCEL = r"\bcancel\b|(do not|don'?t) need|zaroorat na|नहीं चाहिए|ज़रूरत नहीं|जरूरत नहीं|रद्द"

# ---- where ----
SIDES = [(r"saamne|samne|सामने", "opposite"), (r"peeche|piche|पीछे", "behind"), (r"bagal|बगल", "next to"), (r"upar|ऊपर", "above"), (r"neeche|नीचे", "below"), (r".", "near")]
PLACE_HINDI = re.compile(r"((?:\S+\s+){1,4})(?:ke|k|के)\s+(paas|pass|nazdeek|saamne|samne|peeche|piche|bagal|upar|neeche|पास|नज़दीक|नजदीक|सामने|पीछे|बगल|ऊपर|नीचे)( mein| me| में)?", re.I)
PLACE_ENGLISH = re.compile(r"\b(near|opposite|behind|next to|beside|in front of|close to|above|below|across from|by the|landmark (?:is|hai)|landmark)\s+(?!\d)(.+?)"
                           r"(?=\s*[.,!?।]|\s+(?:and|but|so|please|same|that|you|come|tomorrow|at|i|it|the booked|booked|aur)\b|$)", re.I)
BEFORE_PLACE = set("ghar home house hum ham main mera mere hamara hai hain h aur and makaan raha rahi rahe hota aata ata landmark is ji घर हम मैं मेरा मेरे हमारा है हैं और मकान रहा रही रहे लैंडमार्क जी".split())
PLACE_WORDS = {"मंदिर": "temple", "मस्जिद": "mosque", "स्कूल": "school", "सरकारी": "government", "बैंक": "bank", "अस्पताल": "hospital", "पार्क": "park", "बस": "bus",
               "स्टैंड": "stand", "स्टेशन": "station", "रेलवे": "railway", "पेट्रोल": "petrol", "पंप": "pump", "डाकघर": "post office", "थाने": "police station",
               "बाज़ार": "market", "बाजार": "market", "चौक": "chowk", "मॉल": "mall", "कॉलेज": "college", "होटल": "hotel"}
LETTERS = dict(zip("अआइईउऊएऐओऔकखगघचछजझटठडढणतथदधनपफबभमयरलवशषसह",
                   "a a i i u u e ai o au k kh g gh ch chh j jh t th d dh n t th d dh n p ph b bh m y r l v sh sh s h".split()))
SIGNS = dict(zip("ािीुूेैोौॉंँ", "a i i u u e ai o au o n n".split()))

# ---- questions ----
QUESTION = re.compile(r"how (much|long|many)|do you|can i|will i|is there|are you|(which|what) .*\?|kitn[aei]|kya |क्या |कितन", re.I)
ANSWERS = [     # id of the passage, words that point to it, and its Hindi answer. The English answer is the passage itself.
    ("price-3", r"(?=.*(\bac\b|एसी|air con))(?=.*(gas|गैस))", "एसी में गैस भरने का दाम ₹2,499 है। लीक की जाँच इसमें शामिल है।"),
    ("price-4", r"(?=.*(fridge|refrigerator|फ्रिज))(?=.*(gas|गैस))", "फ्रिज में गैस भरने का दाम ₹2,199 है।"),
    ("price-2", r"(?=.*(\bac\b|एसी))(?=.*(service|servicing|cleaning|सर्विस|सफाई))", "एसी की सर्विस और सफ़ाई का दाम ₹599 है।"),
    ("price-5", r"thermostat", "फ्रिज का थर्मोस्टेट बदलने का दाम ₹1,150 है। पार्ट इसमें शामिल है।"),
    ("price-6", r"drain pump", "वॉशिंग मशीन का ड्रेन पंप बदलने का दाम ₹1,350 है। पार्ट इसमें शामिल है।"),
    ("price-7", r"(?=.*(washing|वॉशिंग))(?=.*(cleaning|सफाई))", "वॉशिंग मशीन की पूरी सफ़ाई का दाम ₹699 है।"),
    ("price-8", r"\belement|एलिमेंट", "गीज़र का हीटिंग एलिमेंट बदलने का दाम ₹950 है। पार्ट इसमें शामिल है।"),
    ("price-9", r"magnetron", "माइक्रोवेव का मैग्नेट्रॉन बदलने का दाम ₹1,800 है। पार्ट इसमें शामिल है।"),
    ("price-10", r"filter|फिल्टर|फ़िल्टर", "वॉटर प्यूरीफायर के फ़िल्टर बदलने का दाम ₹1,250 है।"),
    ("price-11", r"backlight", "टीवी की बैकलाइट ठीक करने का दाम ₹2,300 है।"),
    ("price-12", r"spray arm", "डिशवॉशर का स्प्रे आर्म बदलने का दाम ₹850 है। पार्ट इसमें शामिल है।"),
    ("faq-5", r"(?=.*(cancel|reschedul|रद्द))(?=.*(charge|free|fee|pais|paise|चार्ज|पैसे))", "विज़िट से 2 घंटे पहले तक रद्द करना या समय बदलना मुफ़्त है। उसके बाद ₹299 लगते हैं।"),
    ("faq-3", r"warrant|guarant|वारंटी|गारंटी", "मरम्मत पर 30 दिन की और नए पुर्ज़ों पर 90 दिन की वारंटी है।"),
    ("faq-4", r"\bupi\b|\bcard\b|\bpay\b|payment|यूपीआई|पेमेंट|कार्ड|भुगतान", "काम पूरा होने के बाद आप UPI, कार्ड या नकद से पैसे दे सकते हैं।"),
    ("faq-1", r"sunday|working hours|timings?|itva+r|raviva+r|रविवार|इतवार|कब खुल", "टेक्नीशियन सोमवार से शनिवार, सुबह 9 से शाम 6 बजे तक आते हैं। रविवार को छुट्टी रहती है।"),
    ("faq-7", r"original|genuine|asli|असली|ओरिजिनल", "हाँ, हम ब्रांड के असली पुर्ज़े लगाते हैं। न मिलने पर टेक्नीशियन पहले आपसे पूछता है।"),
    ("faq-8", r"how long|kitna (time|samay|der)|kitni der|कितनी देर|कितना (समय|टाइम)", "ज़्यादातर मरम्मत 45 से 90 मिनट में हो जाती है।"),
    ("faq-6", r"which appliances|do you (repair|fix)|theek karte|ठीक करते", "हम फ्रिज, एसी, वॉशिंग मशीन, गीज़र, डिशवॉशर, टीवी, माइक्रोवेव और वॉटर प्यूरीफायर ठीक करते हैं।"),
    ("faq-9", r"(need|have) to be (at )?home|ghar (par|pe) (rehna|hona)|घर पर (रहना|होना)", "हाँ, पूरी विज़िट के दौरान घर पर कोई बड़ा व्यक्ति होना चाहिए।"),
    ("faq-10", r"prepare|taiya+ri|तैयारी", "मशीन के आसपास की जगह खाली रखें। बिल या मॉडल नंबर हो, तो पास रखें।"),
    ("faq-2", r"(?!.*(repair|मरम्मत|रिपेयर|thee?k kar)).*(visit.*(cost|charge|fee)|charge|fees\b|चार्ज|शुल्क|फीस)", "विज़िट का शुल्क ₹299 है। मरम्मत करवाने पर यह नहीं लगता।"),
]


def first(table: list, text: str) -> str | None:
    return next((value for pattern, value in table if re.search(pattern, text, re.I)), None)


def latin(word: str) -> str:
    """A Hindi place name in English letters: हनुमान -> hanuman."""
    if word in PLACE_WORDS:
        return PLACE_WORDS[word]
    out = ""
    for here, after in zip(word, word[1:] + " "):
        out += SIGNS.get(here) or LETTERS.get(here, here if here.isascii() else "")
        if here in LETTERS and LETTERS[here][0] not in "aeiou" and (after in LETTERS or after in "ंँ"):
            out += "a"
    return out


def find_place(text: str) -> tuple[str | None, str]:
    """The landmark, and the text without it."""
    if m := PLACE_HINDI.search(text):
        words = m[1].split()
        start = max([i + 1 for i, w in enumerate(words) if w.lower() in BEFORE_PLACE or w[-1] in ".,!?।"], default=0)
        if words[start:]:
            name = " ".join(words[start:])
            return f"{first(SIDES, m[2])} {' '.join(latin(w) for w in words[start:])}", text.replace(name, " . ", 1).replace(m[0][len(m[1]):], " ", 1)
    if m := PLACE_ENGLISH.search(text):
        side = "near the" if m[1].lower() == "by the" else "" if "landmark" in m[1].lower() else m[1].lower()
        return f"{side} {m[2]}".strip(), text.replace(m[0], " . ", 1)
    return None, text


def find_time(text: str) -> str | None:
    if ANY_TIME.search(text):
        return "any"
    if m := HOUR.search(text):
        hour = m[1] or m[2]
        return SLOT_OF_HOUR.get(HOURS.get(hour.lower()) or (int(hour) - 12 if int(hour) > 12 else int(hour)))
    return "booked_time" if re.search(BOOKED, text, re.I) else first(PART_OF_DAY, text)


def find_problem(text: str, appliance: str) -> str | None:
    if fault := first(FAULTS, text):
        return f"{appliance} {fault}"
    for piece in re.split(r"[.,!?।]|\band\b|\baur\b|और", text):
        not_a_problem = any(p.search(piece) for p in (TIME, VAGUE, NOT_HOME, STOP, QUESTION)) or re.search(f"{AWAY}|{CANCEL}", piece, re.I) or first(DAYS, piece)
        if not not_a_problem and len([w for w in piece.split() if w.lower() not in FILLER]) >= 2 and len(piece.split()) >= 3:
            return re.sub(r"\s+(my house is|house is|we (live|are)|i live|ghar|घर)\s*$", "", piece.strip(), flags=re.I)
    return None


def find_question(text: str) -> str | None:
    for part in re.split(r"(?<=[.!?।])", text):
        if not (m := QUESTION.search(part)):
            continue
        if "?" not in part:         # speech has no punctuation. "charge kitna hai": the topic is just before the question word
            before = part[:m.start()].split()
            part = " ".join((before[-3:] if re.match("kitn|कितन", m[0], re.I) else []) + [part[m.start():]])
        if not HOUR.search(part):   # "can you come at 5?" is about the time and not for the FAQ
            return part.strip()
    return None


def read_reply(reply: str, customer: dict, slot: str, asked_for: list[str]) -> ReplyFacts:
    """The same job as ask_model in voice_agent/detail.py."""
    if reply in RECORDED["replies"]:
        return ReplyFacts(**RECORDED["replies"][reply])
    text = " ".join(reply.split())
    landmark, rest = find_place(text)
    day = first(DAYS, text)
    return ReplyFacts(
        appliance_problem=find_problem(rest, customer["appliance"].replace("_", " ").replace("ac", "AC")), landmark=landmark,
        preferred_slot=None if day else find_time(text), other_day=day and " ".join(filter(None, [day, first([(r"morning|subah|सुबह", "morning"), (r"evening|shaam|शाम", "evening")], text)])),
        plan_change="cancel" if re.search(CANCEL, text, re.I) else "not_home" if re.search(AWAY, text, re.I) else None,
        is_dangerous=False, customer_question=find_question(text))


def fixed_answer(source: str, language: str) -> str:
    hindi = next(a[2] for a in ANSWERS if a[0] == source)
    if language == "hi":
        return hindi
    text = next(doc.page_content for doc in load_passages() if doc.id == source)
    return text.split("? ", 1)[-1] if source.startswith("faq") else re.sub(r"^Price of (.+): (₹[\d,]+)\. (.+)$", r"\1 costs \2. \3", text)


def answer_question(question: str, language: str) -> dict:
    """The same job as answer_question in voice_agent/rag.py: an answer from the FAQ or price list, or none."""
    if recorded := RECORDED["questions"].get(f"{language}: {question}"):
        return recorded
    source = next((a[0] for a in ANSWERS if re.search(a[1] if not a[1].startswith("(?") else "^" + a[1], question, re.I)), None)
    if not source:
        return {"question": question, "answered": False, "answer": None, "sources": []}
    return {"question": question, "answered": True, "answer": fixed_answer(source, language), "sources": [source]}
