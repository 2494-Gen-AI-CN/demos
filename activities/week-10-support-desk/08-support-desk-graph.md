# Handout 1: a support desk graph that routes, looks orders up and pauses before a refund

**What you build.** A new file, `support.py`, holding one LangGraph graph. Its first node, `classify`, rewrites each customer message as a clear question and picks one of four routes. Help questions go to Wednesday's RAG chain, unchanged. Order questions go to an orders agent that looks the order up with a tool. Refund requests go to a node that pauses until a person types `approve` or `reject`. Anything else goes to a person.

**When you are done.** `python support.py` chats in the terminal. Every run ends at one of three named outcomes: `completed`, `rejected` or `sent_to_person`. Your branch `feature/support-desk` has one new commit.

**Where to start.** Steps 2 to 5 were done together on Thursday. If you finished them, run the check below and start at **Step 6**. If you missed some of Thursday, start at the first step you have not done.

**Files you do not touch.** `chatbot.py`, `memory.py`, `audit.py`, `retrieval.py`, `store.py`, `ingest.py`, `app.py`. The desk imports what they built.

**The finished files.** This is what each file looks like at the end of this handout: [`support.py`](https://github.com/2494-Gen-AI-CN/demos/blob/91f0a02dcd36e50d1d9011c5950474cf193b25de/rag-chatbot/support.py), [`orders.py`](https://github.com/2494-Gen-AI-CN/demos/blob/91f0a02dcd36e50d1d9011c5950474cf193b25de/rag-chatbot/orders.py), [`schemas.py`](https://github.com/2494-Gen-AI-CN/demos/blob/91f0a02dcd36e50d1d9011c5950474cf193b25de/rag-chatbot/schemas.py), [`prompts.py`](https://github.com/2494-Gen-AI-CN/demos/blob/91f0a02dcd36e50d1d9011c5950474cf193b25de/rag-chatbot/prompts.py), [`config.py`](https://github.com/2494-Gen-AI-CN/demos/blob/91f0a02dcd36e50d1d9011c5950474cf193b25de/rag-chatbot/config.py), [`data/orders.json`](https://github.com/2494-Gen-AI-CN/demos/blob/91f0a02dcd36e50d1d9011c5950474cf193b25de/rag-chatbot/data/orders.json). Use them to check your work when a step does not behave. The **Compare with the finished files** section at the end prints the exact difference between your file and the finished one.

## Before you start: open your window and check where you are

Open Git Bash at the root of your repository and run:

```bash
git status
cd rag-chatbot
source .venv/Scripts/activate
export AWS_PROFILE=rag-course
export PYTHONUTF8=1
python -c "from chatbot import make_model; from orders import make_orders_agent; from prompts import ORDERS_PROMPT; print('Steps 2 to 5 are done')"
```

**Why.** The four lines after `git status` are the ones every new Git Bash window needs: enter the folder, turn the venv on, name the AWS profile, and make Python read and write UTF-8. The last line imports the three things Thursday built. If one is missing, Python tells you which.

**Check.** `git status` names the branch `feature/support-desk`. The last line prints:

```text
Steps 2 to 5 are done
```

- If it prints that, go to **Step 6**.
- If `git status` says `On branch main`, you have not opened today's branch: start at **Step 2**.
- If you get `ModuleNotFoundError: No module named 'orders'` or `ImportError: cannot import name ...`, find the step below that creates the missing name and start there.

---

## Step 1: the picture

Read this before any code. It is the whole design.

**Where you start.** Thursday's graph in `memory.py`: one node, and no step is chosen.

```mermaid
flowchart TD
    S([START]) --> answer["answer<br/>Thursday's chain with memory"]
    answer --> E([END])
```

**Where you end.** The desk graph in `support.py`, at the end of this handout:

```mermaid
flowchart TD
    S([START]) --> classify
    classify -. help_centre .-> help_centre["help_centre<br/>Wednesday's RAG chain"]
    classify -. orders .-> orders["orders<br/>agent with one tool"]
    classify -. refund .-> refund["refund<br/>pauses for a person"]
    classify -. other .-> sent_to_person
    help_centre --> completed
    orders --> completed
    refund -. approve .-> completed
    refund -. anything else .-> rejected
    completed --> E([END])
    rejected --> E
    sent_to_person --> E
```

A solid arrow is a fixed edge. A dotted arrow is a conditional edge, and its label is the answer that picks it.

Six ideas are new. Each one comes back in a step below.

- A **conditional edge** is an edge with a question in it. A small function reads the state and returns a route name, and that name picks the next node.
- A **path map** is a dict from route name to node name. Here the route `other` goes to the node `sent_to_person`.
- A **tool** is a plain Python function that the model may ask us to run. The model never runs code. It only answers with a tool name and an argument.
- An **agent** is a model that decides for itself whether to call a tool, reads the result, and then answers. Ours is one worker inside the graph: the `orders` node.
- **`interrupt`** is a pause inside a node. The whole state waits in the checkpointer, under the thread id, until a person answers.
- The **refund is simulated**. It writes one line in a log file. No money moves.

**Why this shape.** The graph as a whole is a workflow: we drew every path, and the model only fills in a label. Only inside the `orders` node does the model decide something for itself (whether to call its tool). So when someone asks "is the whole desk an agent?", the answer is no. A router picks a branch. It calls nothing.

---

## Step 2: open the branch (done Thursday)

From the root of your repository, on a clean `main`:

```bash
git status
git switch -c feature/support-desk
cd rag-chatbot
source .venv/Scripts/activate
export AWS_PROFILE=rag-course
export PYTHONUTF8=1
python -m pip show langgraph langchain
ls chroma
```

**Why.**

- `git status` first, so you never branch from a tree with half-finished edits. If it is not clean, commit or `git stash` before you go on.
- `git switch -c feature/support-desk` opens today's branch from Thursday's `main`. Handout 2 merges it back.
- `pip show` confirms the two packages the desk needs. Both were installed in week 9.
- `ls chroma` confirms Monday's vector store is there. The help route searches it.

**Check.** These lines must appear:

```text
nothing to commit, working tree clean
Switched to a new branch 'feature/support-desk'
Name: langgraph
Version: 1.2.25
Name: langchain
Version: 1.5.2
```

`ls chroma` lists two folders with long names and `chroma.sqlite3`. If it prints nothing, run `python ingest.py` now. It takes about a minute.

---

## Step 3: fetch the orders and add two settings (done Thursday)

```bash
curl -fsSL -o data/orders.json https://raw.githubusercontent.com/2494-Gen-AI-CN/demos/main/rag-chatbot/data/orders.json
head -3 data/orders.json
```

In `config.py`, under `MEMORY_MODE = "window"`, leave one empty line and add:

```python
ORDERS_FILE = "data/orders.json"
REFUNDS_LOG = "logs/refunds.jsonl"
```

**Why.**

- A desk needs orders to look up. The file holds ten invented orders, `1041` to `1050`, with first names only. Typing ten records teaches nothing, so this is the one file you download.
- `curl -fsSL -o` is the week 4 download line: fail on an error, stay quiet, follow redirects, save to the file named after `-o`.
- Settings live in `config.py`, as in every block this week. `REFUNDS_LOG` sits in `logs/`, which `.gitignore` has ignored since Wednesday, so no refund line reaches GitHub.

**Check.** `curl` prints nothing. `head -3` prints:

```text
{
  "1041": {"customer": "Lena", "items": ["Wool scarf"], "total": 32.00, "paid_with": "card", "status": "Processing", "placed": "2026-12-12"},
  "1042": {"customer": "Omar", "items": ["Running shoes"], "total": 118.50, "paid_with": "card", "status": "Dispatched", "placed": "2026-12-08", "dispatched": "2026-12-10", "tracking": "CX-55120"},
```

---

## Step 4: two tools (done Thursday)

Create `orders.py`:

```python
"""The shop's orders: two tools over data/orders.json and an agent that answers with them."""

import json
from datetime import datetime, timezone
from pathlib import Path

from langchain.tools import tool

from audit import write_log
from config import ORDERS_FILE, REFUNDS_LOG

ORDERS = json.loads(Path(ORDERS_FILE).read_text(encoding="utf-8"))


@tool
def look_up_order(order_id: str) -> str:
    """Look up one order by its four-digit number, such as 1042, and return its details."""
    if order_id not in ORDERS:
        raise LookupError(f"There is no order {order_id}.")
    return f"Order {order_id}: {json.dumps(ORDERS[order_id])}"


@tool
def issue_refund(order_id: str) -> str:
    """Refund one order in full. Simulated: it writes one line to the refunds log."""
    total = ORDERS[order_id]["total"]
    write_log({"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "order_id": order_id, "amount": total, "simulated": True}, REFUNDS_LOG)
    return f"A refund of {total:.2f} dollars for order {order_id} is recorded."
```

**Why.**

- `ORDERS` is loaded once, when the module is imported. `Path(...).read_text` reads the file into one string and `json.loads` turns it into a dict keyed by order number.
- **`@tool`** is a decorator: it wraps the function below it and turns it into a tool a model can call.
- **The type annotations** (`order_id: str`, `-> str`) tell the model what argument to send.
- The docstring is the tool's description. The model reads it to decide when to call the tool. That is why it says what the tool does and gives an example number.
- **`raise LookupError(...)`** makes an unknown order an error, not an answer. A returned sentence such as "no such order" would look like a normal reply, and the graph would never learn that something failed. Monday's block decides what the desk does with this error.
- `issue_refund` reuses Wednesday's `write_log` with a different file. It writes four keys and does nothing else: no payment service, no card, no email.
- `{total:.2f}` prints a number with exactly two decimals: `89.00`, not `89.0`.

Try both tools. Start the REPL with `python`, then type:

```python
from orders import ORDERS, issue_refund, look_up_order
len(ORDERS)
look_up_order.invoke({"order_id": "1042"})
look_up_order.invoke({"order_id": "9999"})
issue_refund.invoke({"order_id": "1045"})
exit()
```

**Why.** `.invoke` with a dict runs a tool by hand. The dict holds the arguments by name, which is the same shape the model sends.

**Check.** `len(ORDERS)` is `10`. The 1042 lookup returns one line of text starting `'Order 1042: {"customer": "Omar"`. The 9999 lookup prints a traceback whose last line is exactly:

```text
LookupError: There is no order 9999.
```

That error is expected. Leave it unhandled. The refund returns:

```text
'A refund of 89.00 dollars for order 1045 is recorded.'
```

Then read the line the refund wrote:

```bash
tail -n 1 logs/refunds.jsonl
```

```text
{"time": "2026-12-14T20:05:21+00:00", "order_id": "1045", "amount": 89.0, "simulated": true}
```

Your time differs. The four keys, `"1045"`, `89.0` and `"simulated": true` must match.

---

## Step 5: the orders agent (done Thursday)

In `prompts.py`, under `ROUTE_PROMPT`, leave one empty line and add:

```python
ORDERS_PROMPT = ("You answer customers' questions about their orders for an online shop. "
                 "Look each order up with the look_up_order tool and answer only from what "
                 "it returns, in at most three sentences.")
```

In `orders.py`, add one import above `from langchain.tools import tool`:

```python
from langchain.agents import create_agent
```

and one under `from config import ORDERS_FILE, REFUNDS_LOG`:

```python
from prompts import ORDERS_PROMPT
```

Then, at the end of `orders.py`, after two empty lines:

```python
def make_orders_agent(model):
    """Build the orders worker: an agent that looks orders up with its one tool."""
    return create_agent(model, tools=[look_up_order], system_prompt=ORDERS_PROMPT)
```

**Why.**

- `ORDERS_PROMPT` is a plain string, not a chat prompt template. An agent takes its instruction as text, called the **system prompt**.
- "Answer only from what it returns" stops the agent from making up a status.
- **`create_agent`** builds an agent from a model, a list of tools and a system prompt.
- One tool in the list: the lookup. The agent cannot refund. Only the refund node calls `issue_refund`, and only after a person says yes. A model cannot misuse a tool it was never given.
- `make_orders_agent` takes the model as an argument, so `orders.py` never imports `chatbot.py`.
- What `create_agent` returns is a compiled LangGraph graph, like Thursday's. So it has `.invoke` and takes `{"messages": [...]}`.

Try the agent. Start `python`, then:

```python
from chatbot import make_model
from orders import make_orders_agent
result = make_orders_agent(make_model()).invoke({"messages": [{"role": "user", "content": "Where is order 1042?"}]})
[m.type for m in result["messages"]]
result["messages"][-1].text
exit()
```

**Why.** The list of message types shows the agent's loop:

- `human`: the customer's question.
- `ai`: the model's first answer. It holds no text, only a tool call: the name `look_up_order` and the argument `1042`. The model chose both.
- `tool`: the agent ran your function in Python and put the result into the conversation.
- `ai`: the model read the result and wrote the answer.

The same loop as a picture. This is the small graph `create_agent` builds for you:

```mermaid
flowchart LR
    Q([question]) --> M[model]
    M -. asks for a tool .-> T["tools<br/>look_up_order"]
    T --> M
    M -. no tool needed .-> A([answer])
```

So Python ran the tool, not the model. The model was called twice: once to ask for the tool, once to answer.

**Check.**

```text
>>> [m.type for m in result["messages"]]
['human', 'ai', 'tool', 'ai']
>>> result["messages"][-1].text
'Order 1042 has been dispatched on 2026-12-10. You can track it with the number CX-55120.'
```

The four types must match. Your wording of the answer differs; it must give the dispatch date or the tracking number from the record. If your types read `human, ai, tool, ai, tool, ai`, the model called the tool twice. That is harmless.

---

## Step 6: the `Request` schema, with four routes and an order number (start here on Friday)

Wednesday's router had two answers. The desk needs four, plus the order number.

In `schemas.py`, under `Route`, leave two empty lines and add:

```python
class Request(BaseModel):
    """Where the support desk should send a customer's message, and the order it names."""

    destination: Literal["help_centre", "orders", "refund", "other"] = Field(
        description="help_centre for how-to and policy questions about accounts, payments, "
                    "delivery, returns, refunds or the shop's app; orders for the status of "
                    "one numbered order; refund only when the customer asks for their money "
                    "back on one numbered order; other for anything else."
    )
    order_id: str = Field(default="none",
                          description="The four-digit order number in the question, or none.")
```

Copy the four description lines exactly. The wording was tested.

**Why.**

- `BaseModel`, `Field` and `Literal` are Wednesday's. The model fills this class through structured output.
- **`Literal`** allows exactly four values. The model cannot invent a fifth route.
- The description is the routing rule. The model reads it to choose. Notice that refunds appear twice: a question *about* refunds is `help_centre`; asking for your money back on one numbered order is `refund`. Before the word "refunds" was listed under help_centre, the question "How long does a refund take to reach my card?" was routed to `refund`.
- **`Field(default="none", ...)`** gives the field a value when the model has nothing to put there. Most messages name no order. Without the default, Nova Lite failed on 8 of 15 such messages in our tests. With it, 45 of 45 were routed correctly.
- The rule to remember for any schema: a field the model may have nothing for gets a default.
- **Why a new class and not two more values in `Route`?** `Route` belongs to Wednesday's chain, which `chatbot.py` and the Streamlit page still run. Changing it would change Thursday's chatbot. A new class beside it leaves the chatbot exactly as it was.

Try it on one message per route. Start `python`, then:

```python
from chatbot import make_model
from prompts import ROUTE_PROMPT
from schemas import Request
triage = ROUTE_PROMPT | make_model().with_structured_output(Request)
for q in ["How long does a refund take to reach my card?", "Where is order 1042?", "I want my money back for order 1045.", "Who won the hockey game last night?"]:
    print(triage.invoke({"question": q}))

exit()
```

Press Enter on the empty line after the `print` line to close the loop.

**Why.** `triage` is Wednesday's router chain with the new schema: the route prompt, piped into the model with structured output. `ROUTE_PROMPT` is not changed, because the field description carries the routing.

**Check.** Four lines, one per message. The model writes these labels, so they can vary, but in our tests they did not:

```text
destination='help_centre' order_id='none'
destination='orders' order_id='1042'
destination='refund' order_id='1045'
destination='other' order_id='none'
```

---

## Step 7: `support.py`, the desk with its help and orders routes

This is the longest step: 69 lines, in four parts. Type one part, read its **Why**, then type the next.

Create `support.py`.

**Part 1: the imports, `HANDOFF` and `DeskState`.**

```python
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
```

**Why.**

- You type every import now. `Command`, `interrupt`, `mask_contact` and the two tools are not used until Steps 8 and 9, so your editor may mark them as unused for a while. That is fine.
- From your own files the desk takes Tuesday's clean chain, Wednesday's RAG chain, Thursday's `ChatState` and `recall`, and this week's tools and schema.
- `HANDOFF` is the fixed reply when a person takes over.
- **`DeskState(ChatState)`** extends Thursday's state, which itself extends `MessagesState`. So the desk keeps `messages`, `question`, `summary` and `sources`, and adds six text keys.
- Two kinds of key sit side by side. `messages` has a reducer: what a node returns is *added* to the list. Every other key is *replaced* by the node that returns it.

**Part 2: `build_desk` down to the `classify` node.** Leave two empty lines after `DeskState`, then:

```python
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
```

**Why.**

- `build_desk` builds the parts once: the model, the clean chain, the router, the RAG chain and the agent. The nodes are defined inside it so they can use those parts.
- `classify` takes the conversation so far, which is every message but the newest (`[:-1]`), through Thursday's `recall`.
- The clean chain rewrites the newest message as one clear question, using that history. This is what lets a follow-up such as "can I get my money back for it?" work: the rewrite puts the order number back in.
- Then `triage` (Step 6's chain) labels the clean question.
- A node returns only the keys it changes. Three of them are reset on every turn: `sources`, `context` and `draft`. Without the reset, the last turn's sources would leak into this one.

**Part 3: the four other nodes.** Still inside `build_desk`, indented four spaces, with one empty line between nodes:

```python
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

    def completed(state):
        """End here: send the draft to the customer."""
        return {"outcome": "completed", "messages": [AIMessage(state["draft"])]}

    def sent_to_person(state):
        """End here: a person on the support team takes the message over."""
        return {"outcome": "sent_to_person", "messages": [AIMessage(HANDOFF)]}
```

**Why.**

- `help_centre` calls Wednesday's `make_rag_chain()`, unchanged. It keeps the answer as the `draft`, the cited ids as `sources`, and the retrieved text as `context`. Handout 2's critic reads that `context`.
- **Why `make_rag_chain()` and not `make_full_chain()`?** The full chain starts by masking, cleaning and routing. `classify` already cleans and routes, so the full chain would do both a second time: about two extra model calls on every help question. The RAG chain is the half the desk still needs.
- `orders` sends the clean question to the agent. The list comprehension keeps the content of every tool message (Step 5's `m.type == "tool"`). Those are the facts the answer came from, and they become the `context`.
- `completed` and `sent_to_person` are **outcome nodes**. Each adds one `AIMessage`, which is the reply the customer sees, and names the outcome.

**Part 4: the builder lines.** Still inside `build_desk`:

```python
    builder = StateGraph(DeskState)
    builder.add_node(classify)
    builder.add_node(help_centre)
    builder.add_node(orders)
    builder.add_node(completed)
    builder.add_node(sent_to_person)
    builder.add_edge(START, "classify")
    builder.add_conditional_edges(
        "classify",
        lambda state: state["destination"],
        {"help_centre": "help_centre", "orders": "orders", "refund": "sent_to_person",
         "other": "sent_to_person"},
    )
    builder.add_edge("help_centre", "completed")
    builder.add_edge("orders", "completed")
    builder.add_edge("completed", END)
    builder.add_edge("sent_to_person", END)
    return builder.compile(checkpointer=InMemorySaver())
```

**Why.**

- **`add_node(classify)`** passes the function alone. The node's name is the function's name. A typo in a later edge then fails when the graph is built, not in the middle of a run.
- **`add_conditional_edges`** takes three things: the node it leaves from, a function, and the path map.
  - The function is a `lambda` that returns the route the model chose.
  - The path map turns that route into a node name. For now `refund` goes to a person, like `other`. Step 8 gives it its own node.
- **`END`** marks where a run finishes. Only outcome nodes have an edge to it, so every run ends with a named outcome.
- `compile(checkpointer=InMemorySaver())` is Thursday's line. The desk keeps each conversation under a thread id.
- **Why build a graph by hand when `create_agent` builds one in a line?** `create_agent` gives one fixed loop: model, tools, model. Here we want steps we choose: classify first, then a branch, then a pause before a refund that no model can skip. So the desk is drawn by hand, and `create_agent` is used for one worker inside it.

**The graph so far.** The refund route has no node of its own yet, so it goes to a person:

```mermaid
flowchart TD
    S([START]) --> classify
    classify -. help_centre .-> help_centre["help_centre<br/>Wednesday's RAG chain"]
    classify -. orders .-> orders["orders<br/>agent with one tool"]
    classify -. refund .-> sent_to_person
    classify -. other .-> sent_to_person
    help_centre --> completed
    orders --> completed
    completed --> E([END])
    sent_to_person --> E
```

**Check 1: the file builds.** This line builds the graph and calls no model, so it catches typos for free:

```bash
python -c "from support import build_desk; build_desk(); print('the desk builds')"
```

```text
the desk builds
```

An `IndentationError`, `NameError` or `ValueError: Found edge ending at unknown node` names the line to fix. The four parts above are the whole file, in order.

**Check 2: two routes on one thread.** Start `python`, then:

```python
from support import build_desk
desk = build_desk()
config = {"configurable": {"thread_id": "d1"}}
state = desk.invoke({"messages": [{"role": "user", "content": "How long does a refund take to reach my card?"}]}, config)
state["outcome"], state["sources"]
desk.invoke({"messages": [{"role": "user", "content": "Where is order 1042?"}]}, config)["messages"][-1].content
exit()
```

**Why.** `config` with a `thread_id` is Thursday's. A graph with a checkpointer refuses to run without one. Each of these messages costs four Nova Lite calls: two in `classify` (rewrite, then route), and two in the route (the help chain rewrites and answers; the agent asks for the tool and answers).

```text
>>> state["outcome"], state["sources"]
('completed', ['kb-012'])
>>> desk.invoke({"messages": [{"role": "user", "content": "Where is order 1042?"}]}, config)["messages"][-1].content
'Your order 1042 has been dispatched on 2026-12-10. You can track it with the number CX-55120.'
```

`'completed'` must match. `kb-012` must be in the sources. Your wording of the 1042 answer differs; it must give the dispatch date or the tracking number.

This is a good place for a break. Every file runs as typed.

---

## Step 8: the refund pause, with `interrupt` and `Command(resume=...)`

If you open a new Git Bash window after a break, run `cd rag-chatbot`, `source .venv/Scripts/activate`, `export AWS_PROFILE=rag-course` and `export PYTHONUTF8=1` first.

A refund moves money. So before it, the desk stops and asks a person. This step makes six small edits to `support.py`, all inside `build_desk`.

**Edit 1.** After the `orders` node, leave one empty line and add:

```python
    def refund(state):
        """Look the order up, then pause until a person approves or rejects the refund."""
        order = look_up_order.invoke({"order_id": state["order_id"]})
        decision = interrupt({"refund": order, "question": state["question"]})
        if decision != "approve":
            return {"decision": decision}
        done = issue_refund.invoke({"order_id": state["order_id"]})
        return {"decision": decision, "draft": f"A person approved your refund. {done}"}
```

**Edit 2.** After the `completed` node, leave one empty line and add:

```python
    def rejected(state):
        """End here: a person rejected the refund, so nothing was refunded."""
        reply = (f"A person reviewed your refund request for order {state['order_id']} "
                 "and did not approve it, so nothing was refunded.")
        return {"outcome": "rejected", "messages": [AIMessage(reply)]}
```

**Edit 3.** In the builder lines, under `builder.add_node(orders)`, add:

```python
    builder.add_node(refund)
```

**Edit 4.** Under `builder.add_node(completed)`, add:

```python
    builder.add_node(rejected)
```

**Edit 5.** In the path map, change the first line in place, so the `"refund"` route goes to the node `"refund"`:

```python
        {"help_centre": "help_centre", "orders": "orders", "refund": "refund",
```

**Edit 6.** Under `builder.add_edge("orders", "completed")`, add the refund's own branch:

```python
    builder.add_conditional_edges(
        "refund",
        lambda state: "completed" if state["decision"] == "approve" else "rejected",
        ["completed", "rejected"],
    )
```

and under `builder.add_edge("completed", END)`, add:

```python
    builder.add_edge("rejected", END)
```

**Check: your builder lines now read exactly like this.**

```text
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
```

**Why.**

- `refund` is a plain node. There is no model call in it at all.
- It looks the order up first, so the person sees the record before deciding.
- **`interrupt(...)`** pauses the run right there. What you pass to it is what the person is shown: the order and the clean question. The whole state waits in the checkpointer under the thread id.
- When the person answers, `interrupt` *returns* that answer. Here it is `approve` or `reject`.
- Anything but exactly `approve` refunds nothing. A typo such as `Approve` or `aprove` is treated as a no. A typo can only refuse money, never send it.
- The refund's branch is a conditional edge with a **list** instead of a path map. The function returns a node name directly, and the list names every node it can return.
- Resume replays the node. When the run goes on, `refund` starts again from its first line. So `look_up_order` runs twice, which is harmless: it calls no model and writes nothing. This is why the refund write comes *after* the pause and never before it. A write placed before `interrupt` would happen twice.
- Never put `try` / `except Exception` around `interrupt`. The pause works by raising an exception called `GraphInterrupt`. A broad `except` swallows it, and the run carries on as if nobody had been asked.
- **Where would a real desk put a person in the loop?** Before any step that cannot be undone: money, a deleted account, an email to a customer. The pause sits after the facts are gathered and before the side effect.

Pause a refund and resume it. Start a **new** `python` (an old REPL still holds the old `support.py`), then:

```python
from langgraph.types import Command
from support import build_desk
desk = build_desk()
config = {"configurable": {"thread_id": "r1"}}
result = desk.invoke({"messages": [{"role": "user", "content": "I want my money back for order 1045."}]}, config)
result["__interrupt__"][0].value
desk.get_state(config).next
desk.invoke(Command(resume="approve"), config)["outcome"]
exit()
```

**Why.**

- The first `invoke` does not finish. It stops at the pause and returns what it has so far.
- **`result["__interrupt__"]`** is how a paused run tells you it paused. Each item's `.value` is what the node passed to `interrupt`.
- **`get_state(config).next`** names the node that will run next. `('refund',)` means the run is parked inside the refund node.
- **`Command(resume="approve")`** answers the pause. It goes to `invoke` with the *same* config, so the same thread carries on.
- The whole refund costs two Nova Lite calls, both in `classify`. Nothing after the pause calls the model.

**Check.**

```text
>>> result["__interrupt__"][0].value
{'refund': 'Order 1045: {"customer": "Grace", "items": ["Rain jacket"], "total": 89.0, "paid_with": "card", "status": "Delivered", "placed": "2026-11-14", "delivered": "2026-11-20"}', 'question': 'Can I get a refund for my order 1045?'}
>>> desk.get_state(config).next
('refund',)
>>> desk.invoke(Command(resume="approve"), config)["outcome"]
'completed'
```

The `refund` text, `('refund',)` and `'completed'` must match. Your wording of the `question` differs; it must name order 1045.

Then read the refunds log:

```bash
tail -n 1 logs/refunds.jsonl
```

It shows a new line for `"order_id": "1045"` with `"simulated": true`.

---

## Step 9: `main()`, the desk in the terminal

The last piece is a chat in the terminal, with you at the keyboard as the approver.

At the end of `support.py`, after two empty lines, with `def main` at the left margin (outside `build_desk`):

```python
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
```

In `README.md` (the one inside `rag-chatbot/`), under the `streamlit run app.py` line, add:

```text
The support desk (orders, simulated refunds a person approves): python support.py
```

**Why.**

- `main()` is Thursday's terminal loop, grown. An empty message ends the chat.
- One thread, `terminal`, for the whole run. So a follow-up message sees the earlier ones.
- `mask_contact` is Wednesday's. Each message is masked before the graph sees it, so the checkpoint never holds an email address or phone number.
- When the result holds `__interrupt__`, the run paused. The loop prints what the person must read, asks, and sends the answer back with `Command(resume=...)` on the same config.
- The last two lines are the guard from week 9. `main()` runs only when you start the file, not when another file imports it. Monday's page imports this file.

Run the desk:

```bash
python support.py
```

Type these four lines at the prompts, one at a time: two messages at `Customer:`, then `reject` at `approve or reject:`, then press Enter on an empty `Customer:` line to end.

```text
Where is order 1047?
can I get my money back for it?
reject

```

**Why this test.** The second message says "it". The clean step in `classify` reads the conversation and rewrites the question with the order number. So the pause names order 1047 without you typing it again, because Thursday's memory still works inside the new graph.

**Check.**

```text
Customer: Where is order 1047?
Assistant: Your order 1047 has been dispatched on 2026-12-11 and you can track it with the number CX-55307.
Outcome: completed | Sources: none
Customer: can I get my money back for it?
Waiting for a person: {'refund': 'Order 1047: {"customer": "Mei", "items": ["Board game", "Card game"], "total": 47.8, "paid_with": "card", "status": "Dispatched", "placed": "2026-12-09", "dispatched": "2026-12-11", "tracking": "CX-55307"}', 'question': 'Can I get a refund for order 1047, which was dispatched on 2026-12-11 with the tracking number CX-55307?'}
approve or reject: reject
Assistant: A person reviewed your refund request for order 1047 and did not approve it, so nothing was refunded.
Outcome: rejected | Sources: none
Customer:
```

The `refund` record, both `Outcome:` lines and the rejected reply must match. Your wording of the first answer and of the `question` differs; the pause must name order 1047.

Open `logs/refunds.jsonl` in your editor. It has no line for 1047: a rejected refund never reaches `issue_refund`.

---

## Step 10: draw the graph and commit

```bash
python -c "from support import build_desk; print(build_desk().get_graph().draw_mermaid())"
git add .
git commit -m "Route requests through a support desk graph"
```

Type the commit message exactly as shown.

**Why.**

- `python -c` runs the code in the quotes and exits. `draw_mermaid()` is Thursday's: the graph as text.
- Read the drawing against Step 1's picture. A solid arrow `-->` is a fixed edge. A dotted arrow `-.->` is a conditional edge. The `other` arrow carries a label because the path map sends the route `other` to a node with a different name.
- `git add .` stages seven files: the two new modules, the orders file, and the four files that grew. `logs/`, `chroma/` and `.venv/` stay out because `.gitignore` names them.

**Check.** The node and edge lines must match:

```text
graph TD;
	__start__([<p>__start__</p>]):::first
	classify(classify)
	help_centre(help_centre)
	orders(orders)
	refund(refund)
	completed(completed)
	rejected(rejected)
	sent_to_person(sent_to_person)
	__end__([<p>__end__</p>]):::last
	__start__ --> classify;
	classify -.-> help_centre;
	classify -.-> orders;
	classify -.-> refund;
	classify -. &nbsp;other&nbsp; .-> sent_to_person;
	help_centre --> completed;
	orders --> completed;
	refund -.-> completed;
	refund -.-> rejected;
	completed --> __end__;
	rejected --> __end__;
	sent_to_person --> __end__;
```

The commit prints a line like this (your hash differs; your file count is lower if you committed part of the work on Thursday):

```text
[feature/support-desk f407e45] Route requests through a support desk graph
 7 files changed, 196 insertions(+)
```

`LF will be replaced by CRLF` warnings after `git add .` are harmless.

Do not merge yet. Stay inside `rag-chatbot/` on `feature/support-desk`. Handout 2, [`09-critic-loop.md`](09-critic-loop.md), continues from here and does the merge.

---

## If something goes wrong

| What you see | Cause | Fix |
|---|---|---|
| `ModuleNotFoundError: No module named 'langchain_core'` | A new Git Bash window without the venv. | `cd rag-chatbot`, `source .venv/Scripts/activate`, the two `export` lines, then run again. |
| `FileNotFoundError: ... 'data\\orders.json'` | You started Python from the repository root. `orders.py` loads its file by a path inside `rag-chatbot/`. | `cd rag-chatbot`, then run again. |
| `ModelErrorException: Model produced invalid sequence as part of ToolUse`, or a pydantic `Field required`, on a message with no order number | `order_id` has no `default="none"`. | Give the field its default, as in Step 6. |
| "How long does a refund take?" pauses for a person | The `destination` description lost "refunds" under help_centre, or "one numbered order" under refund. | Copy Step 6's four description lines exactly. |
| `ValueError: Found edge ending at unknown node 'help_center'` | A typo in an edge. The node's name comes from the function, `help_centre`. | Spell the edge as the function is spelled. |
| The refund never pauses; no `__interrupt__` in the result | A `try` / `except Exception` around `interrupt`. | Remove the `try`. Never wrap `interrupt`. |
| `IndexError: list index out of range` inside `classify` on the resume | `Command(resume=...)` was sent with a different config, so a fresh run started on an empty thread. | Resume with the same `config` as the paused `invoke`. |
| The REPL still behaves like the old code after an edit | A module is read once per REPL. | `exit()`, then `python` again. |
| `LookupError: There is no order 9999.` ends the run | The tool raises on an unknown order, on purpose. | Nothing today. Monday's block catches it. |
| `AccessDeniedException` or `ExpiredTokenException` | `AWS_PROFILE` is not set in this window, or your keys changed. | `export AWS_PROFILE=rag-course`. If it persists, post the error in the class chat. |
| `Could not connect to the endpoint URL` | No internet connection at that moment. | Check your connection and run the line again. Nothing is lost. |

## Compare with the finished files

If a Check does not match and you cannot see why, print the difference between your file and the finished one. Run this inside `rag-chatbot/`; it changes nothing in your repository:

```bash
KEY=https://raw.githubusercontent.com/2494-Gen-AI-CN/demos/91f0a02dcd36e50d1d9011c5950474cf193b25de/rag-chatbot
curl -fsSL $KEY/support.py | diff --strip-trailing-cr - support.py
```

No output means your file is identical. Lines starting with `<` are in the finished file; lines starting with `>` are in yours. Swap `support.py` for `orders.py`, `schemas.py`, `prompts.py` or `config.py` (in both places) to compare another file. Fix the difference by hand, so you see what it was.

## What is not in this handout, on purpose

- A critic that checks each draft: handout 2.
- A Streamlit page over the desk with Approve and Reject buttons, what the desk does with an unknown order, and an audit line for desk requests: Monday morning.
- Several agents under a supervisor: Monday afternoon.

## Check yourself

Answer these out loud, without the code open. They are the interview questions for this block.

1. Who chooses the route of a message at the desk, and who chooses whether the lookup tool runs?
2. What does a conditional edge need, and what does the path map add?
3. A refund is paused. Where is the conversation kept while the person decides, and how does the run go on?
4. Why does the refund write happen after `interrupt`, and never before it?
5. Why does the orders agent get the lookup tool but not the refund tool?

If question 3 is hard: the paused state waits in the checkpointer under the thread id, and `Command(resume=...)` on the same thread runs the paused node again from its first line.
