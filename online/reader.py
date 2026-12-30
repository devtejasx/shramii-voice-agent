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
from voice_agent.detail import ANY_TIME, HOUR, HOURS, NOT_HOME, QUESTION, TIME, VAGUE, find_question
from voice_agent.messages import SPOKEN_APPLIANCE
from voice_agent.models import ReplyFacts
from voice_agent.rag import HINDI_ANSWERS, load_passages

RECORDED = json.loads(Path(__file__).with_name("recorded.json").read_text(encoding="utf-8"))

# ---- what is wrong. Hindi phrases become English. An English sentence is kept as the customer said it. ----
FAULTS = [
    (r"chingaari|chingari|चिंगारी", "gives off sparks"), (r"jalne ki|जलने की|aag jaisi", "has a burning smell"),
    (r"dhuaa?n|धुआँ|धुआं", "gives off smoke"), (r"jhatka|current (lag|maa?r)|झटका|करंट", "gives an electric shock"),
    (r"thand[aiy]+ (hawa )?na|ठंड[ाीे]( हवा)? नहीं|cooling na", "is not cooling"), (r"cooling (bahut |thodi )?kam|kam thand|(कूलिंग|ठंडा) (बहुत )?कम|कम ठंड", "is not cooling well"),
    (r"garam (paani |pani )?na|(गरम|गर्म) (पानी )?नहीं", "is not heating"),
    (r"dheere.*garam|der se garam", "heats slowly"), (r"tapak|ris raha|leak (kar|ho)|टपक|रिस रहा|लीक", "leaks water"),
    (r"(paani|pani|पानी) ((?!na|नहीं|kam|कम)\S+ ){0,2}(gir|nikal|beh|bah|गिर|निकल|बह)(?!ut|ुत)\S* (?!na|नहीं)", "leaks water"),
    (r"(paani|pani|पानी) (bahut |बहुत )?(kam|कम)\b", "has a low water flow"), (r"bara?f|बर्फ", "has too much ice"),
    (r"band ho ja|बंद हो जा", "turns off by itself"), (r"chalu na|start na|on na|चालू नहीं|शुरू नहीं|band (hai|pad)|बंद (है|पड़)", "does not start"),
    (r"awaa?z na|आवाज़ नहीं", "has no sound"), (r"awaa?z|shor |आवाज़ (कर|आ रही|बहुत)|बहुत आवाज़|शोर", "makes a noise"), (r"tasveer|picture na|तस्वीर नहीं", "has no picture"),
    (r"ghoom na|घूम नहीं", "does not spin"), (r"hilt[ai]|hil rah|हिलत|हिल रह", "shakes a lot"), (r"badbu|बदबू", "has a bad smell"),
    (r"kaam na|chal na|nahi chal|चल नहीं|नहीं चल|काम नहीं|kharab|ख़राब|खराब", "does not work"),
]
FILLER = set("haan ha ji yes ok okay hello theek thik hai bas karwana boliye thanks please actually well my the a i am here speaking is it hi no nahi pata जी हाँ हां ठीक है".split())

# ---- a request for a person, or a question. Neither says what is wrong with the machine. ----
PERSON = re.compile(r"(talk|speak|connect|transfer)\b.{0,20}\b(manager|human|person|someone|agent|owner)|(manager|insaan|aadmi|owner|kisi) se baa?t|(मैनेजर|इंसान|आदमी|मालिक|किसी) से बात", re.I)
ASKS = re.compile(r"\s*((what|which|how|who|when|where|why|is|are|do|does|can|could|will|would|should|may|kya|kitn[aei]|kab|kaun|kahan|kaise)\b|क्या|कितन|कब |कौन|कहाँ|कैसे)", re.I)

# ---- when ----
SLOT_OF_HOUR = {9: "09-11", 10: "09-11", 11: "11-13", 12: "11-13", 1: "11-13", 2: "14-16", 3: "14-16", 4: "16-18", 5: "16-18"}
BOOKED = r"same time|booked|(wahi|yahi|usi|us) (time|samay|pe|par)|(time|samay) (wahi|yahi)|time (theek|thik|sahi|is fine|is ok|is good)|(that|the) time|(वही|यही|उसी) (समय|टाइम|ठीक)|(समय|टाइम) (वही|यही|ठीक)"
PART_OF_DAY = [(r"morning|subah|सुबह", "09-11"), (r"noon|dopahar|दोपहर", "14-16"), (r"evening|shaam|sham\b|शाम", "16-18")]
DAYS = [(r"day after tomorrow|parso|परसों", "day after tomorrow"), (r"next week|agle hafte|अगले हफ़?्ते", "next week"), (r"monday|somva+r|सोमवार", "Monday"),
        (r"tuesday|mangalva+r|मंगलवार", "Tuesday"), (r"wednesday|budhva+r|बुधवार", "Wednesday"), (r"thursday|guruva+r|गुरुवार", "Thursday"),
        (r"friday|shukrava+r|शुक्रवार", "Friday"), (r"saturday|shaniva+r|शनिवार", "Saturday"), (r"sunday|raviva+r|itva+r|रविवार", "Sunday")]
AWAY = r"travell?ing|out of (town|station)|bahar (ja|hu|hoon)|बाहर (जा|हूँ|हूं)"
CANCEL = r"\bcancel\b|(do not|don'?t) need|zaroorat na|नहीं चाहिए|ज़रूरत नहीं|जरूरत नहीं|रद्द"

# ---- where ----
SIDES = [(r"saamne|samne|सामने|opposite", "opposite"), (r"peeche|piche|पीछे|behind", "behind"), (r"bagal|बगल|next to", "next to"), (r"upar|ऊपर", "above"), (r"neeche|नीचे", "below"), (r".", "near")]
SIDE_HINDI = "(paas|pass|nazdeek|near|saamne|samne|opposite|peeche|piche|behind|bagal|upar|neeche|पास|नज़दीक|नजदीक|सामने|पीछे|बगल|ऊपर|नीचे)"
PLACE_HINDI = re.compile(rf"((?:\S+\s+){{1,4}})(?:ke|k|के)\s+{SIDE_HINDI}( mein| me| में)?", re.I)
# The words after the landmark. Speech has no full stops, so these words show where the name ends.
END = (r"(?=\s*[.,!?।]|\s+(?:and|but|so|please|same|that|you|come|tomorrow|at|i|it|my|the booked|booked|aur|hai|h|subah|shaam|sham|dopahar|kal|time|morning|evening|noon|any ?time|"
       r"\d+ ?(?:am|pm|a\.m|p\.m|baje|o'?clock)|और|है|सुबह|शाम|दोपहर|कल|समय|टाइम|\S+ बजे)(?!\S)|$)")
HOME = r"(?:my |our |the |mere |hamare |मेरे |हमारे )?(?:home|house|place|ghar|घर)"
PLACE_AFTER_HOME = re.compile(rf"\b(near|nearby|close to|opposite|behind|next to) {HOME} (?:is|there is|we have) (?:a |an |the )?(.+?){END}|(?<!\S){HOME} (?:ke|के) {SIDE_HINDI}(?: mein| me| में)? (.+?){END}", re.I)
PLACE_BEFORE_HOME = re.compile(rf"((?:[^\s.,!?।]+ ){{1,5}})(?:is )?(?:near|nearby|near to|close to|opposite|behind|next to) {HOME}(?!\S*\s+is\b)", re.I)
PLACE_ENGLISH = re.compile(rf"(?<!\S)(near ?by to|near ?by|near to|near|opposite to|opposite|behind|next to|beside|adjacent to|in front of|close to|above|below|across from|by the|"
                           rf"(?:(?:my|the|mera|मेरा) )?(?:landmark|लैंडमार्क)(?: name)?(?: near {HOME})?(?: (?:is|would be|will be|hai|है))?)[ :]+(?!\d+(?!\S*(?:st|nd|rd|th)\b))(.+?){END}", re.I)
# A name without "near": "City Mall", "PES University". The last word shows that it is a place.
PLACE_NOUN = (r"(?:temple|mandir|mosque|masjid|church|gurud?wara|mall|park|garden|school|college|university|hospital|clinic|bank|atm|station|(?:bus|auto|taxi) (?:stand|stop)|metro|market|bazaa?r|chowk|circle|"
              r"petrol (?:pump|bunk)|post office|hotel|theatre|theater|cinema|stadium|library|bakery|medical|pharmacy|supermarket|apartments?|flyover|lake|statue|museum|airport|"
              r"मंदिर|मस्जिद|चर्च|गुरुद्वारा|मॉल|पार्क|स्कूल|कॉलेज|यूनिवर्सिटी|विश्वविद्यालय|अस्पताल|हॉस्पिटल|बैंक|स्टेशन|बस स्टैंड|बस स्टॉप|मेट्रो|बाज़ार|बाजार|मार्केट|चौक|सर्कल|पेट्रोल पंप|डाकघर|होटल|स्टेडियम|अपार्टमेंट|झील)")
PLACE_NAME = re.compile(rf"((?:[^\s.,!?।]+ ){{0,3}}?{PLACE_NOUN}(?: {PLACE_NOUN})*)(?![^\s.,!?।])", re.I)
NOT_IN_A_NAME = set("""good fine great perfect sorry what pardon repeat again hello wait know understand any thing something a an the is are was be it its this that there my our your his her we i you he she they am in on at to of for from with by near and or but so not no come visit send please yes ok okay
    very too making make makes does do doing did has have had working work cool cooling cold heat heating hot leaking leak leaks noise water start starting starts turn turns broken problem issue time same booked anytime tomorrow
    am pm morning evening afternoon noon baje subah shaam sham dopahar kal ke ka ki ko se me mein par pe hai h hain ho hoon aur raha rahi rahe nahi na mat ghar home house live living landmark mera mere meri hamara hum ek jo wahi yahi theek thik
    aana aao aaiye aa jao thanda garam paani pani awaaz awaz chal band fridge refrigerator ac tv geyser microwave dishwasher purifier machine
    है हैं हूँ हूं हो और का की के को से में पर मेरा मेरे मेरी हमारा घर हम मैं रहा रही रहे नहीं न ना लैंडमार्क एक वही यही ठीक समय टाइम बजे सुबह शाम दोपहर कल आना आइए आओ जाना जी हाँ हां फ्रिज एसी टीवी गीज़र मशीन पानी ठंडा गरम आवाज़ चल बंद""".split())
NO_LANDMARK_HERE = re.compile(rf"(there is |there'?s |i have )?(no|not any|koi|कोई) (landmark|लैंडमार्क)( near {HOME})?( nahin?| नहीं)?( hai| है)?", re.I)
NO_LANDMARK = re.compile(r"\b(don'?t|do not|not|no|none|nothing|nahi|nahin|nai|koi|pata)\b|नहीं|कोई|पता", re.I)
BEFORE_PLACE = set("ghar home house hum ham main mera mere hamara hai hain h aur and makaan raha rahi rahe hota aata ata landmark is ji घर हम मैं मेरा मेरे हमारा है हैं और मकान रहा रही रहे लैंडमार्क जी".split())
PLACE_WORDS = {"मंदिर": "temple", "मस्जिद": "mosque", "स्कूल": "school", "सरकारी": "government", "बैंक": "bank", "अस्पताल": "hospital", "पार्क": "park", "बस": "bus",
               "स्टैंड": "stand", "स्टॉप": "stop", "स्टेशन": "station", "यूनिवर्सिटी": "university", "हॉस्पिटल": "hospital", "मार्केट": "market", "मेट्रो": "metro", "सिटी": "city",
               "सर्कल": "circle", "चर्च": "church", "अपार्टमेंट": "apartment", "स्टेडियम": "stadium", "रेलवे": "railway", "पेट्रोल": "petrol", "पंप": "pump", "डाकघर": "post office", "थाने": "police station",
               "बाज़ार": "market", "बाजार": "market", "चौक": "chowk", "मॉल": "mall", "कॉलेज": "college", "होटल": "hotel"}
LETTERS = dict(zip("अआइईउऊएऐओऔकखगघचछजझटठडढणतथदधनपफबभमयरलवशषसह",
                   "a a i i u u e ai o au k kh g gh ch chh j jh t th d dh n t th d dh n p ph b bh m y r l v sh sh s h".split()))
SIGNS = dict(zip("ािीुूेैोौॉंँ", "a i i u u e ai o au o n n".split()))

# ---- questions ----
ANSWERS = [     # id of the passage, and words that point to it
    ("price-3", r"(?=.*(\bac\b|एसी|air con))(?=.*(gas|गैस))"),
    ("price-4", r"(?=.*(fridge|refrigerator|फ्रिज))(?=.*(gas|गैस))"),
    ("price-2", r"(?=.*(\bac\b|एसी))(?=.*(service|servicing|cleaning|सर्विस|सफाई))"),
    ("price-5", r"thermostat"),
    ("price-6", r"drain pump"),
    ("price-7", r"(?=.*(washing|वॉशिंग))(?=.*(cleaning|सफाई))"),
    ("price-8", r"\belement|एलिमेंट"),
    ("price-9", r"magnetron"),
    ("price-10", r"filter|फिल्टर|फ़िल्टर"),
    ("price-11", r"backlight"),
    ("price-12", r"spray arm"),
    ("faq-5", r"(?=.*(cancel|reschedul|रद्द))(?=.*(charge|free|fee|pais|paise|चार्ज|पैसे))"),
    ("faq-3", r"warrant|guarant|वारंटी|गारंटी"),
    ("faq-4", r"\bupi\b|\bcard\b|\bpay\b|payment|यूपीआई|पेमेंट|कार्ड|भुगतान"),
    ("faq-1", r"sunday|working hours|timings?|itva+r|raviva+r|रविवार|इतवार|कब खुल"),
    ("faq-7", r"original|genuine|asli|असली|ओरिजिनल"),
    ("faq-8", r"how long|kitna (time|samay|der)|kitni der|कितनी देर|कितना (समय|टाइम)"),
    ("faq-6", r"which appliances|do you (repair|fix)|theek karte|ठीक करते"),
    ("faq-9", r"(need|have) to be (at )?home|ghar (par|pe) (rehna|hona)|घर पर (रहना|होना)"),
    ("faq-10", r"prepare|taiya+ri|तैयारी"),
    ("faq-2", r"(?!.*(repair|मरम्मत|रिपेयर|thee?k kar)).*(visit.*(cost|charge|fee)|charge|fees\b|चार्ज|शुल्क|फीस)"),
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


def named(words: str) -> str:
    """The end of the words, back to the first one that cannot be part of a name: "not cooling City Mall" -> "City Mall"."""
    name = []
    for word in reversed(words.split()):
        if word.lower() in NOT_IN_A_NAME or re.fullmatch(r"(?!build|shopp|cross|park|hous)\w{3,}ing", word, re.I) or word[0].isdigit() and not re.match(r"\d+(st|nd|rd|th)$", word, re.I):
            break
        name.insert(0, word)
    return " ".join(name)


def spoken_name(name: str) -> str:
    """The name without the small words around it, in English letters: "है हनुमान मंदिर है" -> "hanuman temple"."""
    words = re.sub(r"[.,!?।]", " ", name).split()
    while words and words[0].lower() in FILLER | BEFORE_PLACE | {"it's", "its", "that", "this", "the", "there", "near", "a", "an", "please", "ek", "bada", "badi", "को", "में", "एक", "बड़ा", "बड़ी"}:
        words = words[1:]
    while words and words[-1].lower() in FILLER | BEFORE_PLACE:
        words = words[:-1]
    return " ".join(latin(w) for w in words)


def bare_place(text: str) -> str | None:
    """We asked only for the landmark (and maybe the time), so a short answer is the landmark: "Jayanagar", "it is Gopalan Arcade"."""
    text = re.sub(rf"{HOUR.pattern}|\b(am|pm|baje)\b|बजे", " , ", text, flags=re.I)
    for piece in re.split(r"[.,!?।]|\band\b|\baur\b|और", text):
        if any(p.search(piece) for p in (TIME, VAGUE, NOT_HOME, STOP, QUESTION, PERSON, NO_LANDMARK)) or ASKS.match(piece) or re.search(f"{AWAY}|{CANCEL}", piece, re.I) or first(DAYS, piece):
            continue
        place = re.sub(r"\b(live|stay|living|staying|located) (in|at|on)\b|\b(home|house|ghar) (is )?(in|at|on)\b", " ", piece, flags=re.I)
        name = spoken_name(place)
        words = named(place.strip()).split() or named(re.sub(r"\s+\S+\s*$", "", place)).split()
        if len(name) >= 3 and len(name.split()) == len(spoken_name(" ".join(words)).split()) <= 5:       # nothing but a name
            return name
    return None


def find_place(text: str) -> tuple[str | None, str]:
    """The landmark, and the text without it."""
    text = NO_LANDMARK_HERE.sub(" . ", text)
    if m := PLACE_AFTER_HOME.search(text):
        return f"{first(SIDES, m[1] or m[3])} {spoken_name(m[2] or m[4])}", text.replace(m[0], " . ", 1)
    if (m := PLACE_BEFORE_HOME.search(text)) and (name := PLACE_NAME.search(m[1])):
        return f"near {spoken_name(named(name[1]) or name[1])}", text.replace(m[0], " . ", 1)
    if m := PLACE_HINDI.search(text):
        words = m[1].split()
        start = max([i + 1 for i, w in enumerate(words) if w.lower() in BEFORE_PLACE or w[-1] in ".,!?।"], default=0)
        if words[start:]:
            name = " ".join(words[start:])
            return f"{first(SIDES, m[2])} {' '.join(latin(w) for w in words[start:])}", text.replace(name, " . ", 1).replace(m[0][len(m[1]):], " ", 1)
    if m := PLACE_ENGLISH.search(text):
        said = m[1].lower()
        side = "near the" if said == "by the" else "" if re.search("landmark|लैंडमार्क", said) else "near" if said.startswith("near") else said.removesuffix(" to") if said == "opposite to" else said
        name = " ".join(latin(w) for w in m[2].split())
        if name and not re.fullmatch(HOME, name, re.I):
            return f"{side} {name}".strip(), text.replace(m[0], " . ", 1)
    for m in PLACE_NAME.finditer(text):
        name = named(m[1])
        before = text[:m.end()].removesuffix(name)
        piece = re.split(r"[.,!?।]", before)[-1] + name + re.split(r"[.,!?।]", text[m.end():])[0]
        # "I came home from school" is not a landmark. One word alone counts only in a very short answer.
        if name and not re.search(r"\b(to|from|se) $", before, re.I) and (len(name.split()) > 1 or len(spoken_name(piece).split()) == 1):
            return spoken_name(name), f"{before} . {text[m.end():]}"
    return None, text


def find_time(text: str) -> str | None:
    if ANY_TIME.search(text):
        return "any"
    if m := HOUR.search(text):
        hour = m[1] or m[2]
        return SLOT_OF_HOUR.get(HOURS.get(hour.lower()) or (int(hour) - 12 if int(hour) > 12 else int(hour)))
    return "booked_time" if re.search(BOOKED, text, re.I) else first(PART_OF_DAY, text)


def find_request(text: str) -> str | None:
    """What a person has to answer: a question that is not about the visit time, or a wish to talk to somebody."""
    pieces = [p.strip() for p in re.split(r"(?<=[.,!?।])", text) if p.strip()]
    for piece in pieces:
        about_the_visit = TIME.search(piece) or first(DAYS, piece) or re.search(r"\b(come|aa? sak)", piece, re.I)
        if PERSON.search(piece) or (piece.endswith("?") and ASKS.match(piece) and not about_the_visit):
            return piece
    return next(filter(None, map(find_question, pieces)), None) or find_question(text)


def name_of(appliance: str, text: str) -> str:
    """The booked appliance, or another one when the customer only talks about that one."""
    said = [key for key, (english, hindi) in SPOKEN_APPLIANCE.items() if re.search(rf"\b({english}|{key})\b|{hindi}", text, re.I)]
    return (appliance if appliance in said or not said else said[0]).replace("_", " ").replace("ac", "AC")


def find_problem(text: str, appliance: str, asked: bool = True) -> str | None:
    if fault := first(FAULTS, text):
        return f"{appliance} {fault}"
    if not asked:           # we know the problem already, so other words must not replace it
        return None
    for piece in re.split(r"(?<=[.,!?।])|\band\b|\baur\b|और", text):
        if PERSON.search(piece) or ASKS.match(piece):
            continue
        piece = piece.strip(" .,!?।")
        not_a_problem = any(p.search(piece) for p in (TIME, VAGUE, NOT_HOME, STOP, QUESTION)) or re.search(f"{AWAY}|{CANCEL}", piece, re.I) or first(DAYS, piece)
        if not not_a_problem and len([w for w in piece.split() if w.lower() not in FILLER]) >= 2 and len(piece.split()) >= 3:
            return re.sub(r"\s+(my house is|house is|we (live|are)|i live|ghar|घर)\s*$", "", piece.strip(), flags=re.I)
    return None


def read_reply(reply: str, customer: dict, slot: str, asked_for: list[str]) -> ReplyFacts:
    """The same job as ask_model in voice_agent/detail.py."""
    if reply in RECORDED["replies"]:
        return ReplyFacts(**RECORDED["replies"][reply])
    text = " ".join(reply.split())
    landmark, rest = find_place(text)
    day = first(DAYS, text)
    problem_asked = not asked_for or "appliance_problem" in asked_for
    problem = find_problem(rest, name_of(customer["appliance"], text), problem_asked)
    if not (landmark or problem or problem_asked) and "landmark" in asked_for:
        landmark = bare_place(text)
    return ReplyFacts(
        appliance_problem=problem, landmark=landmark,
        preferred_slot=None if day else find_time(text), other_day=day and " ".join(filter(None, [day, first([(r"morning|subah|सुबह", "morning"), (r"evening|shaam|शाम", "evening")], text)])),
        plan_change="cancel" if re.search(CANCEL, text, re.I) else "not_home" if re.search(AWAY, text, re.I) else None,
        is_dangerous=bool(re.search("electric shock|sparks|smoke|burning", problem or "")), customer_question=find_request(text))


def fixed_answer(source: str, language: str) -> str:
    if language == "hi":
        return HINDI_ANSWERS[source]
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
