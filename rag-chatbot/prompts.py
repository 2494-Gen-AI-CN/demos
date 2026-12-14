"""Prompt templates for the help-centre chatbot."""

from pathlib import Path

from langchain_core.load import dumps, loads
from langchain_core.prompts import ChatPromptTemplate

ANSWER_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You answer customers' questions for the help centre of an online shop. "
     "Use only the context below. If the context does not hold the answer, "
     "say that you do not know and suggest contacting support.\n\n"
     "Context:\n{context}"),
    ("human", "{question}"),
])

KEYWORDS_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "List search keywords for a help-centre search. {format_instructions}"),
    ("human", "{question}"),
])

REWRITE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "Rewrite the customer's question three different ways for a help-centre search. "
               "Write one question per line and nothing else."),
    ("human", "{question}"),
])

CLEAN_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "Rewrite the customer's message as one short, clear question about the online "
               "shop. Keep every detail that matters. Reply with the question only. "
               "Use the conversation so far to work out what the message refers to."),
    ("human", "Conversation so far:\n{history}\n\nNew message: {message}"),
])

ROUTE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "Decide where an online shop's help centre should send this question."),
    ("human", "{question}"),
])

ORDERS_PROMPT = ("You answer customers' questions about their orders for an online shop. "
                 "Look each order up with the look_up_order tool and answer only from what "
                 "it returns, in at most three sentences.")

CRITIC_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "You check a support reply before an online shop sends it. Reject the reply "
               "only if it breaks one of these rules: it contradicts the facts below, such as "
               "a different status, date, number or amount; it promises a delivery date; it "
               "asks for a card number.\n\nFacts:\n{context}"),
    ("human", "{draft}"),
])

REVISE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "Rewrite a support reply so that it follows the feedback, using only the "
               "facts below. Reply with the new reply only, in at most three sentences.\n\n"
               "Facts:\n{context}"),
    ("human", "Reply: {draft}\n\nFeedback: {feedback}"),
])

SUMMARY_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "Summarise this conversation between a customer and an online shop's help "
               "centre in at most three sentences. Keep order numbers and what was "
               "already answered."),
    ("human", "Earlier summary: {summary}\n\nConversation:\n{history}\n\nWrite the summary now."),
])


def save_prompt(prompt, path):
    """Save a prompt to a JSON file."""
    Path(path).write_text(dumps(prompt, pretty=True), encoding="utf-8")


def load_prompt(path):
    """Load a prompt back from a JSON file that save_prompt wrote."""
    return loads(Path(path).read_text(encoding="utf-8"), allowed_objects="core")
