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


class Request(BaseModel):
    """Where the support desk should send a customer's message, and the order it names."""

    destination: Literal["help_centre", "orders", "refund", "other"] = Field(
        description="help_centre for how-to and policy questions about accounts, payments, "
                    "delivery, returns, refunds or the shop's app; orders for the status of "
                    "one numbered order; refund only when the customer asks for their money "
                    "back on one numbered order; other for anything else."
    )
    order_id: str = Field(default="none",
                          description="The four-digit order number in the question, or none.")


class Review(BaseModel):
    """The critic's verdict on one draft reply."""

    approved: bool = Field(description="False only if the reply breaks one of the rules.")
    feedback: str = Field(default="ok",
                          description="The rule the reply breaks and what to change, or ok.")
