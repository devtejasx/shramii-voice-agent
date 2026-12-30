"""The structured JSON shapes that the agents fill in."""
import re
from typing import Literal

from pydantic import BaseModel, Field

SLOTS = ("09-11", "11-13", "14-16", "16-18")
Slot = Literal["09-11", "11-13", "14-16", "16-18"]


class ReplyFacts(BaseModel):
    """What the language model reads out of ONE customer reply."""

    appliance_problem: str | None = Field(description="What is wrong with the appliance, short, in English. null if not said.")
    landmark: str | None = Field(description="Place near the home that helps to find it, in English letters. null if not said.")
    preferred_slot: Literal["booked_time", "09-11", "11-13", "14-16", "16-18", "any"] | None = Field(
        description="booked_time if they accept the booked time. null if no time was said.")
    other_day: str | None = Field(
        description="Only if they want a day that is not tomorrow: that day in English, e.g. 'Friday evening'. Otherwise null.")
    plan_change: Literal["not_home", "cancel", "stop_calls"] | None = Field(
        description="not_home if they will not be home; cancel if they want no visit; stop_calls if we must not call again. Otherwise null.")
    is_dangerous: bool = Field(description="true only for fire, sparks, burning smell, electric shock or gas leak.")
    customer_question: str | None = Field(description="A question the customer asks US, in English. null if they ask nothing.")


class VisitDetails(BaseModel):
    """The final record for one visit, after all replies are merged."""

    appliance_problem: str | None = None
    landmark: str | None = None
    preferred_day: Literal["tomorrow", "another_day"] | None = None
    preferred_slot: Literal["booked_time", "09-11", "11-13", "14-16", "16-18", "any"] | None = None
    other_day: str | None = None
    plan_change: Literal["not_home", "cancel", "stop_calls"] | None = None
    is_dangerous: bool = False

    def with_day(self) -> "VisitDetails":
        """Work out the day in code: it is another day only if the customer named one that is not tomorrow (kal)."""
        named = (self.other_day or "").lower()
        another = bool(named) and (not re.search(r"\b(tomorrow|kal|today)\b", named) or "day after" in named)
        day = "another_day" if another else "tomorrow" if self.preferred_slot else None
        return self.model_copy(update={"preferred_day": day, "other_day": self.other_day if another else None})

    def missing(self) -> list[str]:
        """The details we still have to ask for."""
        gaps = [name for name in ("appliance_problem", "landmark") if not getattr(self, name)]
        if not self.preferred_slot and self.preferred_day != "another_day":
            gaps.append("new_time" if self.plan_change == "not_home" else "preferred_slot")
        return gaps


class FaqAnswer(BaseModel):
    """The model's answer to a customer question, using only the passages we give it.

    The order matters: the model fills the fields from top to bottom, so it writes the answer first and judges it last."""

    answer: str = Field(description="Short spoken answer in English, from the passages. Empty if they do not answer it.")
    source_ids: list[str] = Field(description="Ids of the passages used, e.g. ['faq-2']. Empty if not answered.")
    answer_is_in_passages: bool = Field(description="true if the passages directly answer this exact question, also when the answer is no.")
