"""A Streamlit chat page for the support desk, one conversation per browser tab."""

import uuid

import streamlit as st
from langchain_core.messages import HumanMessage
from langgraph.types import Command

from audit import mask_contact
from support import build_desk, run_turn


@st.cache_resource
def get_graph():
    """Build the graph and its checkpointer once, shared by every tab of this server."""
    return build_desk()


graph = get_graph()
st.title("Help centre assistant")
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.path = []
if st.sidebar.button("New conversation"):
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.path = []

config = {"configurable": {"thread_id": st.session_state.thread_id}}
snapshot = graph.get_state(config)
state = snapshot.values
for past in state.get("messages", []):
    with st.chat_message(past.type):
        st.write(past.content)
if st.session_state.path:
    st.caption("Path: " + " > ".join(st.session_state.path))
    st.caption("Sources: " + (", ".join(state["sources"]) or "none"))

if snapshot.interrupts:
    st.warning("A refund is waiting for a support lead: " + snapshot.interrupts[0].value["refund"])
    if st.button("Approve"):
        st.session_state.path += run_turn(graph, config, Command(resume="approve"))
        st.rerun()
    if st.button("Reject"):
        st.session_state.path += run_turn(graph, config, Command(resume="reject"))
        st.rerun()

message = st.chat_input("Ask about orders, refunds or your account",
                        disabled=bool(snapshot.interrupts))
if message:
    with st.chat_message("human"):
        st.write(message)
    with st.spinner("Working on it..."):
        payload = {"messages": [HumanMessage(mask_contact(message))]}
        st.session_state.path = run_turn(graph, config, payload)
    st.rerun()
