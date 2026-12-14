"""A support desk: one LangGraph graph that answers, looks orders up and pauses refunds."""

from langchain_core.messages import AIMessage, HumanMessage, get_buffer_string
from langchain_core.output_parsers import StrOutputParser
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import NodeError
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from audit import desk_record, mask_contact, write_log
from chatbot import make_clean_chain, make_model, make_rag_chain
from config import MAX_REVISIONS, MEMORY_MODE
from memory import ChatState, recall
from orders import issue_refund, look_up_order, make_orders_agent
from prompts import CRITIC_PROMPT, REVISE_PROMPT, ROUTE_PROMPT
from schemas import Request, Review

HANDOFF = "I have passed your message to a person on our support team. They will reply soon."


class DeskState(ChatState):
    """One conversation at the desk: ChatState's keys, the route, the order and the reply."""

    destination: str
    order_id: str
    context: str
    retrieved: list[str]
    draft: str
    decision: str
    feedback: str
    approved: bool
    revisions: int
    error: str
    outcome: str


def build_desk():
    """Build the support desk graph, with an in-memory checkpointer."""
    model = make_model()
    clean = make_clean_chain()
    triage = ROUTE_PROMPT | model.with_structured_output(Request)
    rag = make_rag_chain()
    agent = make_orders_agent(model)
    reviewer = CRITIC_PROMPT | model.with_structured_output(Review)
    reviser = REVISE_PROMPT | model | StrOutputParser()

    def classify(state):
        """Rewrite the newest message as a question, then pick its route and order number."""
        history = get_buffer_string(recall(state["messages"][:-1], MEMORY_MODE)) or "(none)"
        question = clean.invoke({"message": state["messages"][-1].content, "history": history})
        request = triage.invoke({"question": question})
        return {"question": question, "destination": request.destination,
                "order_id": request.order_id, "sources": [], "context": "", "draft": "",
                "feedback": "none", "revisions": 0, "error": "", "retrieved": []}

    def help_centre(state):
        """Answer from the help centre with the RAG chain; keep the articles it read."""
        result = rag.invoke({"question": state["question"]})
        return {"draft": result["answer"].answer, "sources": result["answer"].sources,
                "context": result["context"],
                "retrieved": [doc.metadata["source"] for doc in result["docs"]]}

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

    def critic(state):
        """Check the draft against the facts and the shop's rules."""
        review = reviewer.invoke({"context": state["context"], "draft": state["draft"]})
        return {"approved": review.approved, "feedback": review.feedback}

    def revise(state):
        """Rewrite the draft from the facts and the critic's feedback."""
        draft = reviser.invoke({"context": state["context"], "draft": state["draft"],
                                "feedback": state["feedback"]})
        return {"draft": draft.strip(), "revisions": state["revisions"] + 1}

    def after_review(state):
        """Send an approved draft; revise at most MAX_REVISIONS times, then ask a person."""
        if state["approved"]:
            return "completed"
        if state["revisions"] >= MAX_REVISIONS:
            return "sent_to_person"
        return "revise"

    def completed(state):
        """End here: send the draft to the customer."""
        return {"outcome": "completed", "messages": [AIMessage(state["draft"])]}

    def rejected(state):
        """End here: a person rejected the refund, so nothing was refunded."""
        reply = (f"A person reviewed your refund request for order {state['order_id']} "
                 "and did not approve it, so nothing was refunded.")
        return {"outcome": "rejected", "messages": [AIMessage(reply)]}

    def to_person(state, error: NodeError):
        """A node failed: keep what went wrong and send the message to a person."""
        return Command(update={"error": str(error.error)}, goto="sent_to_person")

    def sent_to_person(state):
        """End here: a person on the support team takes the message over."""
        return {"outcome": "sent_to_person", "messages": [AIMessage(HANDOFF)]}

    builder = StateGraph(DeskState)
    builder.add_node(classify)
    builder.add_node(help_centre)
    builder.add_node(orders, error_handler=to_person)
    builder.add_node(refund, error_handler=to_person)
    builder.add_node(critic)
    builder.add_node(revise)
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
    builder.add_edge("help_centre", "critic")
    builder.add_edge("orders", "critic")
    builder.add_conditional_edges("critic", after_review,
                                  ["completed", "revise", "sent_to_person"])
    builder.add_edge("revise", "critic")
    builder.add_conditional_edges(
        "refund",
        lambda state: "completed" if state["decision"] == "approve" else "rejected",
        ["completed", "rejected"],
    )
    builder.add_edge("completed", END)
    builder.add_edge("rejected", END)
    builder.add_edge("sent_to_person", END)
    return builder.compile(checkpointer=InMemorySaver())


def run_turn(desk, config, payload):
    """Stream one turn node by node; return the names of the nodes it passed through."""
    path = []
    for update in desk.stream(payload, config, stream_mode="updates"):
        path.extend(update)
    if not desk.get_state(config).interrupts:
        write_log(desk_record(desk.get_state(config).values))
    return path


def main():
    """Chat at the Customer prompt; when a refund pauses, ask the person at the keyboard."""
    desk = build_desk()
    config = {"configurable": {"thread_id": "terminal"}}
    while True:
        message = input("Customer: ").strip()
        if not message:
            break
        path = run_turn(desk, config, {"messages": [HumanMessage(mask_contact(message))]})
        pending = desk.get_state(config).interrupts
        if pending:
            print("Waiting for a person:", pending[0].value)
            decision = input("approve or reject: ").strip()
            path += run_turn(desk, config, Command(resume=decision))
        state = desk.get_state(config).values
        print("Assistant:", state["messages"][-1].content)
        print("Path:", " > ".join(path))
        print("Outcome:", state["outcome"], "| Sources:", ", ".join(state["sources"]) or "none")


if __name__ == "__main__":
    main()
