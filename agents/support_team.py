"""Coordinate support agents: a supervisor with two workers, and order lookups fanned out."""

import operator
from typing import Annotated, Literal, TypedDict

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_aws import ChatBedrockConverse
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from pydantic import BaseModel, Field

MODEL = ChatBedrockConverse(model="amazon.nova-lite-v1:0", region_name="us-east-1",
                            temperature=0.2, max_tokens=300)

ORDERS = {"1042": "shipped", "1043": "waiting for payment", "1044": "delivered"}
POLICIES = {
    "refund": "Refunds reach the original payment method in 5 to 10 business days.",
    "return": "Only unworn items can be returned.",
}


@tool
def order_status(order_id: str) -> str:
    """Return the status of one order, such as 1042."""
    return ORDERS.get(order_id, "unknown order")


@tool
def policy_text(topic: str) -> str:
    """Return the shop's policy on one topic: refund or return."""
    return POLICIES.get(topic, "no policy on that topic")


ORDERS_AGENT = create_agent(MODEL, tools=[order_status],
                            system_prompt="You check the status of orders with your tool.")
POLICY_AGENT = create_agent(MODEL, tools=[policy_text],
                            system_prompt="You look up refund and return policies with your tool.")


class TeamState(TypedDict):
    """The customer's message, the workers' notes, the next step and the reply."""

    message: str
    notes: Annotated[list[str], operator.add]
    next: str
    reply: str


class Next(BaseModel):
    """The supervisor's choice of who works next."""

    worker: Literal["orders", "policy", "reply"] = Field(
        description="orders for an order's status, policy for refunds or returns, reply when done")


def supervisor(state):
    """Choose the next worker; code, not the model, runs each worker at most once."""
    done = {note.split(":")[0] for note in state["notes"]}
    if done == {"orders", "policy"}:
        return {"next": "reply"}
    chooser = MODEL.with_structured_output(Next)
    text = f"Message: {state['message']}\nNotes so far: {state['notes']}"
    choice = chooser.invoke([SystemMessage("Choose who works next on this support message."),
                             HumanMessage(text)]).worker
    if choice in done or choice == "reply":
        choice = "policy" if "orders" in done else "orders"
    return {"next": choice}


def orders(state):
    """Ask the orders agent about the order part; keep its answer as a note."""
    request = f"{state['message']}\nAnswer only the order status part."
    result = ORDERS_AGENT.invoke({"messages": [HumanMessage(request)]})
    return {"notes": [f"orders: {result['messages'][-1].text.strip()}"]}


def policy(state):
    """Ask the policy agent about the policy part; keep its answer as a note."""
    request = f"{state['message']}\nAnswer only the refund or return part."
    result = POLICY_AGENT.invoke({"messages": [HumanMessage(request)]})
    return {"notes": [f"policy: {result['messages'][-1].text.strip()}"]}


def reply(state):
    """Write the customer's reply from the workers' notes."""
    notes = "\n".join(state["notes"])
    rules = "Reply to the customer in two sentences. Use only the facts the notes found."
    answer = MODEL.invoke([SystemMessage(rules),
                           HumanMessage(f"Message: {state['message']}\nNotes:\n{notes}")])
    return {"reply": answer.text.strip()}


def build_team():
    """Build the team: a supervisor, two workers that report back to it, and the reply."""
    builder = StateGraph(TeamState)
    builder.add_node("supervisor", supervisor)
    builder.add_node("orders", orders)
    builder.add_node("policy", policy)
    builder.add_node("reply", reply)
    builder.add_edge(START, "supervisor")
    builder.add_conditional_edges(
        "supervisor",
        lambda state: state["next"],
        ["orders", "policy", "reply"],
    )
    builder.add_edge("orders", "supervisor")
    builder.add_edge("policy", "supervisor")
    builder.add_edge("reply", END)
    return builder.compile()


class LookupState(TypedDict):
    """Order ids in, one status line per id out."""

    order_ids: list[str]
    results: Annotated[list[str], operator.add]


def fan_out(state):
    """Send one lookup per order id, all in the same step."""
    return [Send("lookup", {"order_id": order_id}) for order_id in state["order_ids"]]


def lookup(state):
    """Look up one order's status; no model call."""
    order_id = state["order_id"]
    return {"results": [f"{order_id}: {ORDERS.get(order_id, 'unknown')}"]}


def build_lookups():
    """Build the fan-out: one lookup per order id, joined by the reducer."""
    builder = StateGraph(LookupState)
    builder.add_node("lookup", lookup)
    builder.add_conditional_edges(START, fan_out, ["lookup"])
    builder.add_edge("lookup", END)
    return builder.compile()
