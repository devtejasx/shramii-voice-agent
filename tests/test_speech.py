"""The agent must say names, numbers, times and prices the way a person does."""
import pytest

from voice_agent.messages import say
from voice_agent.speech import HINDI, language, number, sentences, spoken
from voice_agent.store import CUSTOMERS


@pytest.mark.parametrize("text, lang, said", [
    ("₹2,499", "hi", "दो हज़ार चार सौ निन्यानवे रुपये"),
    ("The visit charge is ₹299.", "en", "The visit charge is two hundred and ninety-nine rupees."),
    ("from 11 am to 1 pm", "en", "from eleven A M to one P M"),
    ("एसी का दाम ₹1,150 है", "hi", "ए सी का दाम एक हज़ार एक सौ पचास रुपये है"),
    ("I am at home", "en", "I am at home"),
])
def test_spoken(text, lang, said):
    assert spoken(text, lang) == said


def test_hindi_numbers_are_complete():
    assert len(HINDI) == 100 and len(set(HINDI)) == 100
    assert number(45, "hi") == "पैंतालीस" and number(90, "hi") == "नब्बे" and number(1000, "en") == "one thousand"


def test_a_hindi_call_has_no_latin_letters_or_digits_left():
    for customer in CUSTOMERS.values():
        if customer["language"] == "hi":
            line = spoken(say("menu", customer, "09-11"), "hi")
            assert not any(c.isascii() and c.isalnum() for c in line), line


def test_sentences_and_language():
    assert sentences("Thank you. Goodbye.") == ["Thank you.", "Goodbye."]
    assert language("धन्यवाद।") == "hi" and language("Thank you.") == "en"
