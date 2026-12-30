"""Every fixed sentence the agent can say, with the way it is spoken:  python -m voice.sentences > voice/sentences.json"""
import json
import os
import sys

os.environ.setdefault("USE_DATABASES", "0")      # the mock data is enough here

from online import reader  # noqa: E402
from voice_agent.messages import MESSAGES, say  # noqa: E402
from voice_agent.speech import language, sentences, spoken  # noqa: E402
from voice_agent.store import BOOKINGS, WAITLIST  # noqa: E402


def every_line() -> list[str]:
    lines = [say("menu", c, c["slot"]) for c in BOOKINGS.values()] + [say("offer", c, slot) for c in WAITLIST.values() for slot in c["can_take"]]
    for customer in (BOOKINGS["B01"], BOOKINGS["B03"]):      # one speaks Hindi and one speaks English
        lines += [say(key, customer) for key in MESSAGES if key not in ("menu", "offer", "ask")]
        for first in ([], ["appliance_problem"], ["landmark"], ["appliance_problem", "landmark"]):
            lines += [say("ask", customer, missing=first + last) for last in ([], ["preferred_slot"], ["exact_slot"], ["new_time"]) if first + last]
    lines += [reader.fixed_answer(source, lang) for source, _, _ in reader.ANSWERS for lang in ("en", "hi")]
    lines += [a["answer"] for a in reader.RECORDED["questions"].values() if a["answer"]]
    return lines


def every_sentence() -> dict[str, str]:
    return {part: spoken(part, language(part)) for line in every_line() for part in sentences(line)}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(every_sentence(), ensure_ascii=False, indent=1))
