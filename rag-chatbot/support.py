"""A support desk: one LangGraph graph that answers, looks orders up and pauses refunds."""

from langchain_core.messages import AIMessage, HumanMessage, get_buffer_string
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from audit import mask_contact
from chatbot import make_clean_chain, make_model, make_rag_chain
from config import MEMORY_MODE
from memory import ChatState, recall
from orders import issue_refund, look_up_order, make_orders_agent
from prompts import ROUTE_PROMPT
from schemas import Request

HANDOFF = "I have passed your message to a person on our support team. They will reply soon."


class DeskState(ChatState):
    """One conversation at the desk: ChatState's keys, the route, the order and the reply."""

    destination: str
    order_id: str
    context: str
    draft: str
    decision: str
    outcome: str


def build_desk():
    """Build the support desk graph, with an in-memory checkpointer."""
    model = make_model()
    clean = make_clean_chain()
    triage = ROUTE_PROMPT | model.with_structured_output(Request)
    rag = make_rag_chain()
    agent = make_orders_agent(model)

    def classify(state):
        """Rewrite the newest message as a question, then pick its route and order number."""
        history = get_buffer_string(recall(state["messages"][:-1], MEMORY_MODE)) or "(none)"
        question = clean.invoke({"message": state["messages"][-1].content, "history": history})
        request = triage.invoke({"question": question})
        return {"question": question, "destination": request.destination,
                "order_id": request.order_id, "sources": [], "context": "", "draft": ""}

    def help_centre(state):
        """Answer from the help centre with the RAG chain; keep the articles it read."""
        result = rag.invoke({"question": state["question"]})
        return {"draft": result["answer"].answer, "sources": result["answer"].sources,
                "context": result["context"]}

    def orders(state):
        """Ask the orders agent; its tool results are the facts, its last message the draft."""
        result = agent.invoke({"messages": [HumanMessage(state["question"])]})
        facts = [m.content for m in result["messages"] if m.type == "tool"]
        return {"draft": result["messages"][-1].text.strip(), "context": "\n".join(facts)}

    def refund(state):
        """Look the order up, then pause until a person approves or rejects the refund."""
        order = look_up_order.invoke({"order_id": state["order_id"]})
        decision = interrupt({"refund": order, "question": state["question"]})
        if decision != "approve":
            return {"decision": decision}
        done = issue_refund.invoke({"order_id": state["order_id"]})
        return {"decision": decision, "draft": f"A person approved your refund. {done}"}

    def completed(state):
        """End here: send the draft to the customer."""
        return {"outcome": "completed", "messages": [AIMessage(state["draft"])]}

    def rejected(state):
        """End here: a person rejected the refund, so nothing was refunded."""
        reply = (f"A person reviewed your refund request for order {state['order_id']} "
                 "and did not approve it, so nothing was refunded.")
        return {"outcome": "rejected", "messages": [AIMessage(reply)]}

    def sent_to_person(state):
        """End here: a person on the support team takes the message over."""
        return {"outcome": "sent_to_person", "messages": [AIMessage(HANDOFF)]}

    builder = StateGraph(DeskState)
    builder.add_node(classify)
    builder.add_node(help_centre)
    builder.add_node(orders)
    builder.add_node(refund)
    builder.add_node(completed)
    builder.add_node(rejected)
    builder.add_node(sent_to_person)
    builder.add_edge(START, "classify")
    builder.add_conditional_edges(
        "classify",
        lambda state: state["destination"],
        {"help_centre": "help_centre", "orders": "orders", "refund": "refund",
         "other": "sent_to_person"},
    )
    builder.add_edge("help_centre", "completed")
    builder.add_edge("orders", "completed")
    builder.add_conditional_edges(
        "refund",
        lambda state: "completed" if state["decision"] == "approve" else "rejected",
        ["completed", "rejected"],
    )
    builder.add_edge("completed", END)
    builder.add_edge("rejected", END)
    builder.add_edge("sent_to_person", END)
    return builder.compile(checkpointer=InMemorySaver())


def main():
    """Chat at the Customer prompt; when a refund pauses, ask the person at the keyboard."""
    desk = build_desk()
    config = {"configurable": {"thread_id": "terminal"}}
    while True:
        message = input("Customer: ").strip()
        if not message:
            break
        state = desk.invoke({"messages": [HumanMessage(mask_contact(message))]}, config)
        if "__interrupt__" in state:
            print("Waiting for a person:", state["__interrupt__"][0].value)
            decision = input("approve or reject: ").strip()
            state = desk.invoke(Command(resume=decision), config)
        print("Assistant:", state["messages"][-1].content)
        print("Outcome:", state["outcome"], "| Sources:", ", ".join(state["sources"]) or "none")


if __name__ == "__main__":
    main()
