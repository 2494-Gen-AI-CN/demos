"""A Streamlit chat page for the help-centre chatbot, one conversation per browser tab."""

import uuid

import streamlit as st 

from chatbot import make_full_chain, make_model
from config import MEMORY_MODE
from memory import build_graph, chat_turn

@st.cache_resource
def get_graph():
    """Build the graph and it's checkpointer once, shared by every tab of this server."""
    return build_graph(make_full_chain(), make_model(), MEMORY_MODE)

graph = get_graph()

st.title("Help centre assistant")

if "thread_id" not in st.session_state: 
    st.session_state.thread_id = str(uuid.uuid4())
if st.sidebar.button("New conversation"):
    st.session_state.thread_id = str(uuid.uuid4())

config = {"configurable": {"thread_id": st.session_state.thread_id}}

state = graph.get_state(config).values

if state.get("summary"):
    st.info(state["summary"])

for past in state.get("messages", []):
    with st.chat_message(past.type):
        st.write(past.content)
    
message = st.chat_input("Ask about orders, refunds or your account")

if message: 
    with st.chat_message("human"):
        st.write(message)
    with st.spinner("Searching the help centre..."):
        state = chat_turn(graph, st.session_state.thread_id, message)
    with st.chat_message("ai"):
        st.write(state["messages"][-1].content)
        st.caption("Sources: " + (",".join(state["sources"]) or "none"))
    
