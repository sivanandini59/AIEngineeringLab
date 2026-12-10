"""THE FORM the model fills in. This is the only code file you change in Lab 1.

Each line is one box. Read it aloud as:   name of the box : what may go in it
"""
from typing import Literal

from pydantic import BaseModel, Field

MAX_SUMMARY_WORDS = 10          # a rule for the clerk: a form can't count words, so our code does


class TicketForm(BaseModel):
    priority: Literal["low", "medium", "high", "urgent", "unknown"]                # tick ONE of these words
    category: Literal["bug", "feature-request", "question", "billing", "unknown"]  # tick ONE of these words
    summary: str = Field(description="One sentence, 10 words or fewer")            # any text
    evidence: str = Field(description="The few words from the ticket that decided the priority")    # any text
    #CHANGE ME (Lab 1): delete the # at the start of the next line, and save. That switches on a fifth box.
    needs_human: bool = Field(description="True if a person must reply to this shop today")       # yes or no
