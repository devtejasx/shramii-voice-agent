"""Everything the agent says on the phone, in English and Hindi. Fixed text, so the model can never change it."""

MESSAGES = {
    "menu": {
        "en": "Hello {name}, this is HomeFix about your {appliance} visit tomorrow, {slot}. "
              "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.",
        "hi": "नमस्ते {name}, HomeFix से आपकी {appliance} विज़िट के बारे में कॉल है, कल {slot}. "
              "कल की विज़िट पक्की करने के लिए 1 दबाएँ, रद्द करने के लिए 2, समय बदलने के लिए 3 दबाएँ।",
    },
    "offer": {
        "en": "Hello {name}, this is HomeFix. You are on our waiting list and a {appliance} visit has opened tomorrow, {slot}. "
              "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.",
        "hi": "नमस्ते {name}, HomeFix से कॉल है। आप वेटिंग लिस्ट में हैं और कल {slot} {appliance} विज़िट का समय खाली हुआ है। "
              "कल की विज़िट पक्की करने के लिए 1 दबाएँ, रद्द करने के लिए 2, समय बदलने के लिए 3 दबाएँ।",
    },
    "confirmed": {"en": "Thank you, your visit is confirmed.", "hi": "धन्यवाद, आपकी विज़िट पक्की है।"},
    "cancelled": {"en": "Your visit is cancelled. There is no charge. Goodbye.",
                  "hi": "आपकी विज़िट रद्द कर दी गई है। कोई शुल्क नहीं लगेगा। नमस्ते।"},
    "reschedule": {"en": "Sure, let us find another time.", "hi": "ठीक है, दूसरा समय देखते हैं।"},
    "wrong_key": {"en": "Sorry, that is not a valid choice.", "hi": "माफ़ कीजिए, यह सही विकल्प नहीं है।"},
    "wrong_key_end": {"en": "Sorry, I could not understand your choice. Our team will call you.",
                      "hi": "माफ़ कीजिए, मैं आपका विकल्प समझ नहीं पाया। हमारी टीम आपको कॉल करेगी।"},
    "ask": {"en": "Please tell me {fields}.", "hi": "कृपया बताइए: {fields}।"},
    "details_done": {"en": "Thank you, I have noted everything. We will send you a message with the final time.",
                     "hi": "धन्यवाद, मैंने सब नोट कर लिया है। पक्का समय हम आपको मैसेज से भेजेंगे।"},
    "details_unclear": {"en": "Thank you. A person from our team will call you to complete the details.",
                        "hi": "धन्यवाद। बाकी जानकारी के लिए हमारी टीम आपको कॉल करेगी।"},
    "danger": {"en": "This can be dangerous. Please switch off the main power, do not touch the appliance and keep away from it. "
                     "A person from our team will call you right now.",
               "hi": "यह खतरनाक हो सकता है। कृपया मेन स्विच बंद करें, मशीन को न छुएँ और उससे दूर रहें। हमारी टीम आपको अभी कॉल करेगी।"},
    "no_faq": {"en": "I do not have that information. A person from our team will call you back with the answer.",
               "hi": "यह जानकारी मेरे पास नहीं है। हमारी टीम आपको कॉल करके जवाब देगी।"},
}

FIELDS = {
    "appliance_problem": {"en": "what is wrong with the appliance", "hi": "मशीन में क्या खराबी है"},
    "landmark": {"en": "a landmark near your home", "hi": "घर के पास की कोई पहचान (लैंडमार्क)"},
    "preferred_slot": {"en": "what time suits you", "hi": "आपको कौन सा समय ठीक रहेगा"},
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
    fields = ", ".join(FIELDS[f][lang] for f in missing)
    return MESSAGES[key][lang].format(name=customer["name"], appliance=appliance, fields=fields,
                                      slot=SPOKEN_SLOT[slot][lang] if slot else "")
