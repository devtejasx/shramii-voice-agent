"""Everything the agent says on the phone, in English and Hindi. Fixed text, so the model can never change it.
The agent is a woman (बोल रही हूँ, चाहती हूँ), because the recorded voice is a woman's."""

MESSAGES = {
    "menu": {
        "en": "Hello {name}, this is HomeFix. Your {appliance} repair is booked for tomorrow, from {slot}. "
              "Press 1 to confirm the visit, 2 to cancel it, or 3 to reschedule.",
        "hi": "नमस्ते {name} जी, मैं HomeFix से बोल रही हूँ। कल {slot} के बीच हमारा टेक्नीशियन {appliance} ठीक करने आएगा। "
              "विज़िट पक्की करने के लिए 1 दबाएँ, रद्द करने के लिए 2 दबाएँ, और समय बदलने के लिए 3 दबाएँ।",
    },
    "offer": {
        "en": "Hello {name}, this is HomeFix. You are on our waiting list, and a {appliance} repair slot has opened tomorrow, from {slot}. "
              "Press 1 to take it, 2 to say no, or 3 to ask for another time.",
        "hi": "नमस्ते {name} जी, मैं HomeFix से बोल रही हूँ। आप हमारी वेटिंग लिस्ट में हैं, और कल {slot} के बीच {appliance} ठीक करने का समय खाली हुआ है। "
              "यह समय लेने के लिए 1 दबाएँ, मना करने के लिए 2 दबाएँ, और दूसरे समय के लिए 3 दबाएँ।",
    },
    "confirmed": {"en": "Thank you, your visit is confirmed.", "hi": "धन्यवाद, आपकी विज़िट पक्की हो गई है।"},
    "cancelled": {"en": "Your visit is cancelled. There is no charge. Goodbye.",
                  "hi": "आपकी विज़िट रद्द कर दी गई है। इसका कोई शुल्क नहीं लगेगा। नमस्ते।"},
    "reschedule": {"en": "Sure, let us find another time.", "hi": "ठीक है, दूसरा समय देखते हैं।"},
    "wrong_key": {"en": "Sorry, that is not a valid choice.", "hi": "माफ़ कीजिए, यह सही विकल्प नहीं है।"},
    "wrong_key_end": {"en": "Sorry, I could not understand your choice. Our team will call you.",
                      "hi": "माफ़ कीजिए, मैं आपका विकल्प समझ नहीं पाई। हमारी टीम आपको कॉल करेगी।"},
    "ask": {"en": "Please tell me {fields}.", "hi": "कृपया बताइए, {fields}।"},
    "details_done": {"en": "Thank you, I have noted everything. We will send you a message with the final time.",
                     "hi": "धन्यवाद, मैंने सब नोट कर लिया है। पक्का समय हम आपको मैसेज से भेज देंगे।"},
    "details_unclear": {"en": "Thank you. A person from our team will call you to complete the details.",
                        "hi": "धन्यवाद। बाकी जानकारी के लिए हमारी टीम आपको कॉल करेगी।"},
    "not_home": {"en": "No problem. Tomorrow's booked visit is not confirmed any more.",
                 "hi": "कोई बात नहीं। कल की विज़िट अब पक्की नहीं है।"},
    "vague_time": {"en": "I want to be sure about the time.", "hi": "मैं समय पक्का करना चाहती हूँ।"},
    "slot_full": {"en": "That time is full right now. If it does not open up, a person from our team will call you with other times.",
                  "hi": "वह समय अभी भरा हुआ है। अगर वह खाली नहीं हुआ, तो हमारी टीम दूसरा समय बताने के लिए आपको कॉल करेगी।"},
    "stop_calls": {"en": "Sorry for the trouble. We will not call you again. Goodbye.",
                   "hi": "परेशानी के लिए माफ़ कीजिए। हम आपको दोबारा कॉल नहीं करेंगे। नमस्ते।"},
    "danger": {"en": "This can be dangerous. Please switch off the main power, do not touch the appliance and keep away from it. "
                     "A person from our team will call you right now.",
               "hi": "यह खतरनाक हो सकता है। कृपया मेन स्विच बंद करें, मशीन को न छुएँ, और उससे दूर रहें। हमारी टीम आपको अभी कॉल करेगी।"},
    "no_faq": {"en": "I do not have that information. A person from our team will call you back with the answer.",
               "hi": "यह जानकारी मेरे पास नहीं है। हमारी टीम आपको कॉल करके बताएगी।"},
}

FIELDS = {
    "appliance_problem": {"en": "what is wrong with the appliance", "hi": "मशीन में क्या खराबी है"},
    "landmark": {"en": "a landmark near your home", "hi": "घर के पास कौन सा लैंडमार्क है"},
    "preferred_slot": {"en": "what time suits you", "hi": "आपको कौन सा समय ठीक रहेगा"},
    "exact_slot": {"en": "which of these times you want: 9 to 11, 11 to 1, 2 to 4 or 4 to 6",
                   "hi": "इनमें से कौन सा समय चाहिए: 9 से 11, 11 से 1, 2 से 4, या 4 से 6"},
    "new_time": {"en": "which other day or time suits you", "hi": "कौन सा दूसरा दिन या समय ठीक रहेगा"},
}

SPOKEN_SLOT = {
    "09-11": {"en": "9 to 11 am", "hi": "सुबह 9 से 11 बजे"},
    "11-13": {"en": "11 am to 1 pm", "hi": "सुबह 11 से दोपहर 1 बजे"},
    "14-16": {"en": "2 to 4 pm", "hi": "दोपहर 2 से 4 बजे"},
    "16-18": {"en": "4 to 6 pm", "hi": "शाम 4 से 6 बजे"},
}

SPOKEN_APPLIANCE = {
    "refrigerator": ("fridge", "फ्रिज"), "ac": ("AC", "एसी"), "washing_machine": ("washing machine", "वॉशिंग मशीन"),
    "geyser": ("geyser", "गीज़र"), "dishwasher": ("dishwasher", "डिशवॉशर"), "tv": ("TV", "टीवी"),
    "microwave": ("microwave", "माइक्रोवेव"), "water_purifier": ("water purifier", "वॉटर प्यूरीफायर"),
}


def say(key: str, customer: dict, slot: str = "", missing: list[str] = ()) -> str:
    lang = customer["language"]
    appliance = SPOKEN_APPLIANCE[customer["appliance"]][0 if lang == "en" else 1]
    asked = [FIELDS[f][lang] for f in missing]
    fields = f"{', '.join(asked[:-1])}{', and ' if lang == 'en' else ', और '}{asked[-1]}" if len(asked) > 1 else "".join(asked)
    return MESSAGES[key][lang].format(name=customer["name"], appliance=appliance, fields=fields,
                                      slot=SPOKEN_SLOT[slot][lang] if slot else "")
