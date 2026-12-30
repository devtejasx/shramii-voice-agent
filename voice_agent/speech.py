"""How the agent's lines are read aloud.

A voice reads "₹2,499", "AC" or an English name inside a Hindi sentence badly. spoken() writes them the way a person says them.
web/audio/ holds a recorded clip for every fixed sentence. The browser's own voice reads only sentences without a clip.
"""
import re

NAMES = {"Anita Sharma": "अनीता शर्मा", "Joseph Mathew": "जोसेफ़ मैथ्यू", "Farah Khan": "फ़राह ख़ान", "Suresh Patil": "सुरेश पाटिल",
         "Deepa Nair": "दीपा नायर", "Imran Qureshi": "इमरान क़ुरैशी", "Kavita Rao": "कविता राव", "Manoj Gupta": "मनोज गुप्ता",
         "Lakshmi Iyer": "लक्ष्मी अय्यर", "Rohit Verma": "रोहित वर्मा", "Neha Joshi": "नेहा जोशी", "Vikram Singh": "विक्रम सिंह",
         "Priya Das": "प्रिया दास", "Harish Reddy": "हरीश रेड्डी"}
WORDS = {"hi": {**NAMES, "HomeFix": "होम फ़िक्स", "UPI": "यू पी आई", "एसी": "ए सी", "टीवी": "टी वी", "AC": "ए सी", "TV": "टी वी"},
         "en": {"HomeFix": "Home Fix", "UPI": "U P I", "AC": "A C", "TV": "T V"}}

HINDI = ("शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस "
         "तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चौवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास "
         "पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर "
         "सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्यासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी "
         "नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे").split()
ENGLISH = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen").split()
TENS = "- - twenty thirty forty fifty sixty seventy eighty ninety".split()


def number(n: int, lang: str) -> str:
    """2499 -> दो हज़ार चार सौ निन्यानवे, two thousand four hundred and ninety-nine."""
    if n > 99_999:
        return " ".join(ENGLISH[int(d)] if lang == "en" else HINDI[int(d)] for d in str(n))
    if n >= 1000:
        return f"{number(n // 1000, lang)} {'thousand' if lang == 'en' else 'हज़ार'} {number(n % 1000, lang) if n % 1000 else ''}".strip()
    if n >= 100:
        rest = number(n % 100, lang) if n % 100 else ""
        return f"{number(n // 100, lang)} hundred{' and ' + rest if rest else ''}" if lang == "en" else f"{HINDI[n // 100]} सौ {rest}".strip()
    if lang == "hi":
        return HINDI[n]
    return ENGLISH[n] if n < 20 else TENS[n // 10] + (f"-{ENGLISH[n % 10]}" if n % 10 else "")


def spoken(text: str, lang: str) -> str:
    for written, said in WORDS[lang].items():
        text = re.sub(rf"(?<![\w]){re.escape(written)}(?![\w])", said, text)
    text = re.sub(r"(?<=\d) ?([ap])m\b", lambda m: f" {m[1].upper()} M", text)      # "11 am", but not "I am"
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    text = re.sub(r"₹\s?(\d+)", lambda m: f"{number(int(m[1]), lang)} {'rupees' if lang == 'en' else 'रुपये'}", text)
    return re.sub(r"\d+", lambda m: number(int(m[0]), lang), text)


def language(text: str) -> str:
    return "hi" if re.search(r"[\u0900-\u097F]", text) else "en"


def sentences(text: str) -> list[str]:
    """The page cuts a line in the same way, so each part finds its clip."""
    return re.split(r"(?<=[।.?!])\s+", text.strip())
