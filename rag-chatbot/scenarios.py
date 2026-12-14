"""Run the support desk's four scenarios, each on its own thread, and check every path."""

import uuid

from langchain_core.messages import HumanMessage
from langgraph.types import Command

from support import build_desk, run_turn

SCENARIOS = [
    ("happy path: a help question", "How long does a refund take to reach my card?", None,
     ["classify", "help_centre", "critic", "completed"]),
    ("branching path: an order's status", "Where is order 1042?", None,
     ["classify", "orders", "critic", "completed"]),
    ("human review: a refund, approved", "I want my money back for order 1045.", "approve",
     ["classify", "__interrupt__", "refund", "completed"]),
    ("human review: a refund, rejected", "Please refund order 1044.", "reject",
     ["classify", "__interrupt__", "refund", "rejected"]),
    ("failure: an order that does not exist", "Where is order 9999?", None,
     ["classify", "__error_handler__orders", "sent_to_person"]),
]


def main():
    """Run each scenario on a new thread; print its path and whether it was the one expected."""
    desk = build_desk()
    for name, message, decision, expected in SCENARIOS:
        config = {"configurable": {"thread_id": str(uuid.uuid4())}}
        path = run_turn(desk, config, {"messages": [HumanMessage(message)]})
        if decision:
            path += run_turn(desk, config, Command(resume=decision))
        state = desk.get_state(config).values
        print("as expected:" if path == expected else "UNEXPECTED:", name)
        print("  path: ", " > ".join(path))
        print("  reply:", state["messages"][-1].content)


if __name__ == "__main__":
    main()
