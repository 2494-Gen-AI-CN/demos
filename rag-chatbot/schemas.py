"""Pydantic models the chat model fills through structured output."""

from typing import Literal

from pydantic import BaseModel, Field


class CitedAnswer(BaseModel):
    """An answer to a customer with the ids of the articles it used."""

    answer: str = Field(
        description="The reply to the customer from the context only, or that you do not know."
    )
    sources: list[str] = Field(
        description="The ids in square brackets in the context that the reply used, such as kb-012."
    )
    answered: bool = Field(description="False when the context does not hold the answer.")


class Route(BaseModel):
    """Where the help centre should send a customer's question."""

    destination: Literal["help_centre", "other"] = Field(
        description="help_centre for questions about orders, accounts, payments, delivery "
                    "or the shop's app; other for anything else."
    )
