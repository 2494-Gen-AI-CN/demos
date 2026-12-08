"""Triage support tickets with a LangGraph graph, and answer order questions with an agent."""

import operator
from typing import Annotated, Literal, TypedDict

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware, SummarizationMiddleware
from langchain.tools import tool
from langchain_aws import ChatBedrockConverse
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from pydantic import BaseModel, Field

MODEL = ChatBedrockConverse(model="amazon.nova-lite-v1:0", region_name="us-east-1",
                            temperature=0.2, max_tokens=300)


class TicketState(TypedDict):
    """What the graph knows about one support ticket."""

    message: str
    category: str
    reply: str
    steps: Annotated[list[str], operator.add]


class Category(BaseModel):
    """The kind of support ticket."""

    category: Literal["question", "refund", "complaint"] = Field(
        description="question for how-to questions, refund for money back, complaint otherwise")


def classify(state):
    """Label the ticket with one category."""
    labeller = MODEL.with_structured_output(Category)
    result = labeller.invoke([SystemMessage("Classify the customer's support ticket."),
                              HumanMessage(state["message"])])
    return {"category": result.category, "steps": ["classify"]}


def answer(state):
    """Answer a question ticket in two sentences."""
    reply = MODEL.invoke([SystemMessage("Answer the customer in two sentences."),
                          HumanMessage(state["message"])])
    return {"reply": reply.text, "steps": ["answer"]}


def escalate(state):
    """Pause for a human decision before replying to a refund or a complaint."""
    decision = interrupt({"ticket": state["message"], "category": state["category"]})
    return {"reply": f"A support lead reviewed your ticket: {decision}.", "steps": ["escalate"]}


def route(state):
    """Name the next node from the category."""
    return "answer" if state["category"] == "question" else "escalate"


def build_graph():
    """Build and compile the triage graph with a checkpointer."""
    builder = StateGraph(TicketState)
    builder.add_node("classify", classify)
    builder.add_node("answer", answer)
    builder.add_node("escalate", escalate)
    builder.add_edge(START, "classify")
    builder.add_conditional_edges("classify", route, ["answer", "escalate"])
    builder.add_edge("answer", END)
    builder.add_edge("escalate", END)
    return builder.compile(checkpointer=InMemorySaver())


ORDERS = {
    "1042": "shipped on 2026-12-10, arriving in 2 to 4 business days",
    "1043": "waiting for payment",
    "1044": "delivered on 2026-12-08",
}


@tool
def order_status(order_id: str) -> str:
    """Look up the status of an order by its four-digit order number."""
    return ORDERS.get(order_id, "no order with that number")


@tool
def issue_refund(order_id: str) -> str:
    """Refund one order in full."""
    return f"refund issued for {order_id}"


def build_agent():
    """Build an order agent with two tools, a human approval and a running summary."""
    return create_agent(
        MODEL, tools=[order_status, issue_refund],
        system_prompt="You help customers of an online shop. Look orders up with the tools.",
        middleware=[
            HumanInTheLoopMiddleware(interrupt_on={"issue_refund": True, "order_status": False}),
            SummarizationMiddleware(model=MODEL, trigger=("messages", 10), keep=("messages", 4)),
        ],
        checkpointer=InMemorySaver())
