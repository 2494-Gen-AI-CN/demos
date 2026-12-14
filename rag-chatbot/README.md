# rag-chatbot

A help-centre chatbot on Amazon Bedrock. Set it up in Git Bash with Python 3.12:

    py -3.12 -m venv .venv
    source .venv/Scripts/activate
    python -m pip install -r requirements.txt
    export AWS_PROFILE=rag-course
    export PYTHONUTF8=1
    python check_bedrock.py

Build the two Chroma collections in chroma/ from the CSV files in data/ (about a minute):

    python ingest.py

Then chat with it: python chatbot.py (an empty message ends the chat).
Or chat in the browser: streamlit run app.py (Ctrl+C in Git Bash stops the server).
The support desk (orders, simulated refunds a person approves): python support.py
Its four scenarios, each path checked: python scenarios.py
