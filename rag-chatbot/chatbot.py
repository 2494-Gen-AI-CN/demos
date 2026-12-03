"""A help-centre chatbot that answers customers through Amazon Bedrock."""

from langchain_aws import ChatBedrockConverse
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableLambda, RunnablePassthrough

from config import CHAT_MODEL_ID, REGION
from prompts import ANSWER_PROMPT, CLEAN_PROMPT
from retrieval import make_retriever, make_rewriter, multi_query_retrieve


def make_model():
    """Build the chat model: Nova Lite on Bedrock, through LangChain."""
    return ChatBedrockConverse(model=CHAT_MODEL_ID, region_name=REGION,
                               temperature=0.2, max_tokens=400)


def make_chain():
    """Fill the answer prompt, send it to the model and return the reply as a string."""
    return ANSWER_PROMPT | make_model() | StrOutputParser()


def format_docs(docs):
    """Join documents into one context: each one's id in brackets, then its text."""
    return "\n\n".join(f"[{doc.metadata['source']}] {doc.page_content}" for doc in docs)


def make_rag_chain():
    """Build the chain that finds articles for a question and answers from them."""
    model = make_model()
    retriever = make_retriever()
    rewriter = make_rewriter(model)
    find = RunnableLambda(lambda question: multi_query_retrieve(question, retriever, rewriter))
    return {"context": find | format_docs, "question": RunnablePassthrough()} | make_chain()


def make_clean_chain():
    """Rewrite a customer's message as one clear question and return it as a string."""
    return CLEAN_PROMPT | make_model() | StrOutputParser()


def make_full_chain():
    """Clean a customer's message, then answer it from the help-centre articles."""
    return make_clean_chain() | make_rag_chain()


def main():
    """Answer each message typed at the Customer prompt until an empty line."""
    chain = make_full_chain()
    while True:
        message = input("Customer: ").strip()
        if not message:
            break
        print("Assistant:", chain.invoke({"message": message}))


if __name__ == "__main__":
    main()
