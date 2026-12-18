# Week 10: build the support desk at home

Friday of week 10. You work through these two handouts on your own laptop, at your own pace, in your own repository. Together they turn Thursday's chatbot in `rag-chatbot/` into a support desk: one LangGraph graph that routes each message, looks orders up, pauses before a refund and checks every draft before it goes out.

| Order | Handout | What you build |
|---|---|---|
| 1 | [`08-support-desk-graph.md`](08-support-desk-graph.md) | Routes, an orders agent with one tool, a refund that waits for a person |
| 2 | [`09-critic-loop.md`](09-critic-loop.md) | A critic that checks each draft in a capped loop; the day's merge and push |

Do them in order. The second starts from the commit the first one ends with. Finish both and push before Monday morning: Monday's block starts from the `main` that handout 2 pushes.

## What you need

- Your own repository, with `rag-chatbot/` as Thursday left it.
- An internet connection. Every run calls Amazon Bedrock with your `rag-course` profile, and the last step pushes to GitHub. Both handouts together make about 60 small model calls, which costs about one cent.
- Nothing new is installed.

## How to read a handout

Every step has the same parts:

- **What you do**: the code or commands, in the order you type them. Type the code instead of pasting it. You remember a name better once you have typed it.
- **Why**: what each new line is for. Read these before you run anything. They are the part you will be asked about in an interview.
- **Check**: the output to expect. Some lines must match exactly. Where a model writes the words, the Check says what must hold instead, because the wording changes from run to run.

## The finished files

The finished code is in the demo repository, on the branch `prep/week-10`, one commit per handout. Use it to check your work.

- After handout 1: [`support.py`](https://github.com/2494-Gen-AI-CN/demos/blob/91f0a02dcd36e50d1d9011c5950474cf193b25de/rag-chatbot/support.py), [`orders.py`](https://github.com/2494-Gen-AI-CN/demos/blob/91f0a02dcd36e50d1d9011c5950474cf193b25de/rag-chatbot/orders.py), [`schemas.py`](https://github.com/2494-Gen-AI-CN/demos/blob/91f0a02dcd36e50d1d9011c5950474cf193b25de/rag-chatbot/schemas.py), [`prompts.py`](https://github.com/2494-Gen-AI-CN/demos/blob/91f0a02dcd36e50d1d9011c5950474cf193b25de/rag-chatbot/prompts.py), [`config.py`](https://github.com/2494-Gen-AI-CN/demos/blob/91f0a02dcd36e50d1d9011c5950474cf193b25de/rag-chatbot/config.py), [`data/orders.json`](https://github.com/2494-Gen-AI-CN/demos/blob/91f0a02dcd36e50d1d9011c5950474cf193b25de/rag-chatbot/data/orders.json)
- After handout 2: [`support.py`](https://github.com/2494-Gen-AI-CN/demos/blob/7b64831585af1639b910e844cd325653fb6a270e/rag-chatbot/support.py), [`schemas.py`](https://github.com/2494-Gen-AI-CN/demos/blob/7b64831585af1639b910e844cd325653fb6a270e/rag-chatbot/schemas.py), [`prompts.py`](https://github.com/2494-Gen-AI-CN/demos/blob/7b64831585af1639b910e844cd325653fb6a270e/rag-chatbot/prompts.py), [`config.py`](https://github.com/2494-Gen-AI-CN/demos/blob/7b64831585af1639b910e844cd325653fb6a270e/rag-chatbot/config.py)

## If you are stuck

1. Read the **If something goes wrong** table at the end of the handout. It lists the errors we have seen, each with its cause and its fix.
2. Compare your file with the finished one. Each handout ends with a **Compare with the finished files** section that prints the difference between your file and ours.
3. Post the full error text and the step number in the class chat. A screenshot of the last ten lines of the terminal is enough.

Looking at the finished file is fine. Read it before you copy anything from it, because Project 2 asks your team to build these same nodes.
