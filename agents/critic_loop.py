"""Draft and review a support reply with a planner, an executor and a critic."""

import operator
from typing import Annotated, TypedDict

from langchain_aws import ChatBedrockConverse
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

MODEL = ChatBedrockConverse(model="amazon.nova-lite-v1:0", region_name="us-east-1",
                            temperature=0.2, max_tokens=300)

POLICY = ("Refunds reach the original card in 5 to 10 business days after we receive the item. "
          "Never promise a date. Never ask for a card number.")


class ReplyState(TypedDict):
    """What the planner, the executor and the critic share about one ticket."""

    ticket: str
    plan: str
    draft: str
    feedback: str
    approved: bool
    revisions: int
    log: Annotated[list[str], operator.add]


class Review(BaseModel):
    """The critic's verdict on one draft."""

    approved: bool = Field(description="True only if the draft follows every rule of the policy.")
    feedback: str = Field(description="What the next draft must change, or ok when approved.")


def ask(system, text):
    """Send one instruction and one text to the model and return its words."""
    return MODEL.invoke([SystemMessage(system), HumanMessage(text)]).text


def planner(state):
    """List what the reply must cover."""
    plan = ask("List in at most three short bullets what a reply to this ticket must cover.",
               state["ticket"])
    return {"plan": plan, "log": ["planner"]}


def executor(state):
    """Write a draft from the plan and the critic's last feedback."""
    count = state["revisions"] + 1
    text = (f"Ticket: {state['ticket']}\nPlan: {state['plan']}\n"
            f"Feedback on the last draft: {state.get('feedback', 'none')}")
    draft = ask("Reply in at most four sentences. Follow the plan; the feedback wins.", text)
    return {"draft": draft, "revisions": count, "log": [f"executor {count}"]}


def critic(state):
    """Check the draft against the shop's policy, and nothing else."""
    reviewer = MODEL.with_structured_output(Review)
    rules = f"Approve the reply only if it breaks no rule of this policy: {POLICY}"
    review = reviewer.invoke([SystemMessage(rules), HumanMessage(state["draft"])])
    return {"approved": review.approved, "feedback": review.feedback, "log": ["critic"]}


def after_review(state):
    """Send the draft back to the executor until it is approved or three are written."""
    if state["approved"] or state["revisions"] >= 3:
        return END
    return "executor"


def build_graph():
    """Build the graph: planner, executor and critic."""
    builder = StateGraph(ReplyState)
    builder.add_node("planner", planner)
    builder.add_node("executor", executor)
    builder.add_node("critic", critic)
    builder.add_edge(START, "planner")
    builder.add_edge("planner", "executor")
    builder.add_edge("executor", "critic")
    builder.add_conditional_edges("critic", after_review, ["executor", END])
    return builder.compile()
