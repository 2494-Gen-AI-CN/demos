"""A help-centre chatbot that answers customers through Amazon Bedrock."""

from langchain_aws import ChatBedrockConverse
from langchain_core.output_parsers import CommaSeparatedListOutputParser, StrOutputParser

from config import CHAT_MODEL_ID, REGION
from prompts import ANSWER_PROMPT, KEYWORDS_PROMPT

SAMPLE_CONTEXT = (
    "[kb-001] title: Resetting a forgotten password\n"
    "text: Choose Forgot password on the sign-in screen, type the email address you registered "
    "with, and open the link we send to pick a new password. The link expires after 30 minutes."
    "\n\n[kb-012] title: Refund timelines\n"
    "text: Once a return is approved, the refund goes back to the original payment method. Cards "
    "usually show it within 5 to 10 business days; store credit appears in your wallet immediately."
)


def make_model():
    """Build the chat model: Nova Lite on Bedrock, through LangChain."""
    return ChatBedrockConverse(model=CHAT_MODEL_ID, region_name=REGION,
                               temperature=0.2, max_tokens=400)


def make_chain():
    """Fill the answer prompt, send it to the model and return the reply as a string."""
    return ANSWER_PROMPT | make_model() | StrOutputParser()


def ask(question, context):
    """Answer one question from the given context and return the answer's text."""
    return make_chain().invoke({"context": context, "question": question})


def keywords(question):
    """Ask the model for search keywords and parse its reply into a Python list."""
    parser = CommaSeparatedListOutputParser()
    chain = KEYWORDS_PROMPT | make_model() | parser
    return chain.invoke({"question": question,
                         "format_instructions": parser.get_format_instructions()})


def main():
    """Try the chatbot on sample questions and print what comes back."""
    print(ask("How long does a refund take?", SAMPLE_CONTEXT))
    print(ask("Do you sell gift cards?", SAMPLE_CONTEXT))
    print(keywords("I can't get into my account"))


if __name__ == "__main__":
    main()
