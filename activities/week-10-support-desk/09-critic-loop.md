# Handout 2: a critic that checks each draft, in a capped loop

**What you build.** A critic between each draft and the customer. A second Nova Lite call checks every help and orders draft against the same facts the draft came from, and answers with a structured `Review`. A rejected draft goes to a `revise` node and back to the critic, at most twice, and then to a person. You also read a run node by node with `stream`, make the terminal desk print the path each message took, and merge the day's branch into `main`.

**When you are done.** `python support.py` prints each reply with its path and its outcome. `main` holds the whole week and is pushed to GitHub. That is the state Monday morning starts from.

**Where to start.** Straight after handout 1: inside `rag-chatbot/`, on `feature/support-desk`, with handout 1's commit made.

**Files you change.** Only four: `schemas.py`, `prompts.py`, `config.py` and `support.py`. Nothing is downloaded and nothing is installed.

**The finished files.** This is what each file looks like at the end of this handout: [`support.py`](https://github.com/2494-Gen-AI-CN/demos/blob/7b64831585af1639b910e844cd325653fb6a270e/rag-chatbot/support.py), [`schemas.py`](https://github.com/2494-Gen-AI-CN/demos/blob/7b64831585af1639b910e844cd325653fb6a270e/rag-chatbot/schemas.py), [`prompts.py`](https://github.com/2494-Gen-AI-CN/demos/blob/7b64831585af1639b910e844cd325653fb6a270e/rag-chatbot/prompts.py), [`config.py`](https://github.com/2494-Gen-AI-CN/demos/blob/7b64831585af1639b910e844cd325653fb6a270e/rag-chatbot/config.py). Use them to check your work when a step does not behave. The **Compare with the finished files** section at the end prints the exact difference between your file and the finished one.

## Before you start

In a new Git Bash window, from the root of your repository:

```bash
cd rag-chatbot
source .venv/Scripts/activate
export AWS_PROFILE=rag-course
export PYTHONUTF8=1
git status
git log --oneline -1
```

**Check.** `git status` says `On branch feature/support-desk` and `nothing to commit, working tree clean`. The log line ends with `Route requests through a support desk graph`. If not, finish handout 1 first.

---

## Step 1: the picture

Read this before any code.

**Where you start.** The desk as handout 1 left it: every draft goes straight to `completed`.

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

**Where you end.** The same desk with a critic between each draft and the customer:

```mermaid
flowchart TD
    S([START]) --> classify
    classify -. help_centre .-> help_centre["help_centre<br/>Wednesday's RAG chain"]
    classify -. orders .-> orders["orders<br/>agent with one tool"]
    classify -. refund .-> refund["refund<br/>pauses for a person"]
    classify -. other .-> sent_to_person
    help_centre --> critic["critic<br/>checks the draft"]
    orders --> critic
    critic -. approved .-> completed
    critic -. "rejected, under the cap" .-> revise["revise<br/>revisions + 1"]
    revise --> critic
    critic -. "rejected, at the cap" .-> sent_to_person
    refund -. approve .-> completed
    refund -. anything else .-> rejected
    completed --> E([END])
    rejected --> E
    sent_to_person --> E
```

A solid arrow is a fixed edge. A dotted arrow is a conditional edge, and its label is the answer that picks it. The arrow from `revise` back to `critic` is the loop.

There is one new idea: an edge that goes back.

- The critic is a **second model call**. It reads the draft and the same facts the draft was written from. For a help answer those are the retrieved articles. For an order answer they are the lookup tool's result.
- Its rules live in its instruction. The draft goes in alone as the text it judges. The instruction says "reject only if", so the normal answer is yes.
- A rejected draft goes to `revise`, which rewrites it from the facts and the critic's feedback. Then it goes back to the critic.
- A loop needs a counter and a cap. Each revision adds one. At the cap, the desk stops trying and hands the message to a person. So the loop can never run forever, whatever the model says.
- A chain cannot do this. Tuesday's `a | b | c` runs each step once, in order, and nothing goes back.
- The shape has a name: **planner, executor, critic**. The planner is `classify`, which picks the route. The executor is the help chain or the orders agent, which does the work. The critic checks that work. LangGraph's documentation calls a writer and a checker in a loop the evaluator-optimizer pattern.

**One choice is on purpose.** The orders agent's prompt does not forbid promising a delivery date. That rule lives only in the critic, so the loop has something to catch while you watch. A real team would put each rule in both places: in the writer's prompt and in the critic.

---

## Step 2: the reviewer, with `Review` and `CRITIC_PROMPT`

First the critic on its own, outside the graph.

In `schemas.py`, under `Request`, leave two empty lines and add:

```python
class Review(BaseModel):
    """The critic's verdict on one draft reply."""

    approved: bool = Field(description="False only if the reply breaks one of the rules.")
    feedback: str = Field(default="ok",
                          description="The rule the reply breaks and what to change, or ok.")
```

In `prompts.py`, under `ORDERS_PROMPT`, leave one empty line and add:

```python
CRITIC_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "You check a support reply before an online shop sends it. Reject the reply "
               "only if it breaks one of these rules: it contradicts the facts below, such as "
               "a different status, date, number or amount; it promises a delivery date; it "
               "asks for a card number.\n\nFacts:\n{context}"),
    ("human", "{draft}"),
])
```

Copy the four system lines exactly. The wording was tested.

**Why.**

- `approved` is a `bool`: yes or no. Its description is the instruction the model reads. It has **no default**, because the critic must always give a verdict.
- `feedback` has **a default, `"ok"`**. This is handout 1's rule: a field the model may have nothing for gets a default. An approved draft has nothing to fix.
- `CRITIC_PROMPT` holds three rules in the system message, with the facts under them: no contradiction of the facts, no promised delivery date, no request for a card number.
- The draft goes alone as the human message. The critic judges that text and only that text.
- The exact wording changes the verdicts. A first version said "it states something the facts below do not say". It passed "Order 1047 has been delivered" when the facts said Dispatched, 3 times out of 3, and it rejected a harmless rewording 3 times out of 3. The final wording names what a contradiction looks like (a different status, date, number or amount) and scored 36 of 36.
- **Why should the same model check its own work?** The critic is a separate call with a different instruction. It sees only the draft and the facts, not how the draft was written. A team could pick a stronger model for the check; this course uses Nova Lite for both, and with this wording it was enough.

Try the reviewer on one good draft and one bad one. Start `python`, then:

```python
from chatbot import make_model
from orders import look_up_order
from prompts import CRITIC_PROMPT
from schemas import Review
reviewer = CRITIC_PROMPT | make_model().with_structured_output(Review)
facts = look_up_order.invoke({"order_id": "1047"})
reviewer.invoke({"context": facts, "draft": "Order 1047 was dispatched on 2026-12-11 with tracking number CX-55307."}).approved
reviewer.invoke({"context": facts, "draft": "Order 1047 was dispatched and will arrive by Friday."})
exit()
```

**Why.** `reviewer` has Wednesday's form: a prompt piped into the model with structured output. `look_up_order.invoke` is called by Python directly, with no model, so `facts` is the 1047 record as text. The first draft only repeats the record. The second promises Friday, and the facts hold no delivery date.

**Check.**

```text
>>> reviewer.invoke({"context": facts, "draft": "Order 1047 was dispatched on 2026-12-11 with tracking number CX-55307."}).approved
True
>>> reviewer.invoke({"context": facts, "draft": "Order 1047 was dispatched and will arrive by Friday."})
Review(approved=False, feedback='The reply promises a delivery date, which is not allowed.')
```

`True` must match. For the second, `approved=False` must hold and the feedback must name the promised delivery date; your wording differs.

---

## Step 3: the `critic` node, with a plain edge first

Now the critic goes into the graph, between the draft and `completed`. This step makes six small edits to `support.py`.

**Edit 1.** Change two import lines in place:

```python
from prompts import CRITIC_PROMPT, ROUTE_PROMPT
from schemas import Request, Review
```

**Edit 2.** In `DeskState`, under `decision: str`, add:

```python
    feedback: str
    approved: bool
    revisions: int
```

**Edit 3.** In `build_desk`, under `agent = make_orders_agent(model)`, add:

```python
    reviewer = CRITIC_PROMPT | model.with_structured_output(Review)
```

**Edit 4.** In `classify`, change the last line of the `return` in place (a comma after `"draft": ""` where the closing brace was) and add one line under it:

```python
                "order_id": request.order_id, "sources": [], "context": "", "draft": "",
                "feedback": "none", "revisions": 0}
```

**Edit 5.** After the `refund` node, leave one empty line and add:

```python
    def critic(state):
        """Check the draft against the facts and the shop's rules."""
        review = reviewer.invoke({"context": state["context"], "draft": state["draft"]})
        return {"approved": review.approved, "feedback": review.feedback}
```

**Edit 6.** In the builder lines, under `builder.add_node(refund)`, add:

```python
    builder.add_node(critic)
```

and change the two edges from `help_centre` and `orders` in place, so they go to `"critic"`, with one plain edge from the critic under them:

```python
    builder.add_edge("help_centre", "critic")
    builder.add_edge("orders", "critic")
    builder.add_edge("critic", "completed")
```

**Why.**

- Three new state keys. `feedback` is text, `approved` is a flag, and `revisions` is a counter. They are plain keys, so the node that returns one replaces it.
- `reviewer` is built once in `build_desk`, like `triage`.
- **`classify`** now resets two more keys on every turn. Without that reset, a second message on the same thread would start with the last message's count and reach the cap early. On a new thread, `revisions` would not exist at all, and Step 4 would fail with `KeyError: 'revisions'`.
- `critic` reads two keys handout 1's nodes already keep: `context` and `draft`. That is why `help_centre` and `orders` saved the facts. It returns only the two keys it changes.
- For now the critic leads straight to `completed`, approved or not. Adding the node with a plain edge first lets you read its verdict before anything acts on it.

**The graph so far.** The critic sits in the path, but nothing acts on its verdict yet:

```mermaid
flowchart TD
    S([START]) --> classify
    classify -. help_centre .-> help_centre["help_centre<br/>Wednesday's RAG chain"]
    classify -. orders .-> orders["orders<br/>agent with one tool"]
    classify -. refund .-> refund["refund<br/>pauses for a person"]
    classify -. other .-> sent_to_person
    help_centre --> critic["critic<br/>checks the draft"]
    orders --> critic
    critic --> completed
    refund -. approve .-> completed
    refund -. anything else .-> rejected
    completed --> E([END])
    rejected --> E
    sent_to_person --> E
```

Run a help question through the desk. Start a new `python`, then:

```python
from support import build_desk
desk = build_desk()
config = {"configurable": {"thread_id": "c1"}}
state = desk.invoke({"messages": [{"role": "user", "content": "How long does a refund take to reach my card?"}]}, config)
state["approved"], state["outcome"], state["sources"]
exit()
```

**Check.**

```text
>>> state["approved"], state["outcome"], state["sources"]
(True, 'completed', ['kb-012'])
```

`'completed'` must match. `True` and `kb-012` must hold: the critic read the article and let the answer through. This message cost five Nova Lite calls: two in `classify`, two in the help chain, one in the critic.

---

## Step 4: the loop, with `revise`, `after_review` and the edge back

Now the desk acts on the verdict. A rejected draft is rewritten and checked again, at most twice.

**Edit 1.** In `config.py`, under `REFUNDS_LOG`, add:

```python
MAX_REVISIONS = 2
```

**Edit 2.** In `prompts.py`, under `CRITIC_PROMPT`, leave one empty line and add:

```python
REVISE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "Rewrite a support reply so that it follows the feedback, using only the "
               "facts below. Reply with the new reply only, in at most three sentences.\n\n"
               "Facts:\n{context}"),
    ("human", "Reply: {draft}\n\nFeedback: {feedback}"),
])
```

**Edit 3.** In `support.py`, add one import under the `langchain_core.messages` line:

```python
from langchain_core.output_parsers import StrOutputParser
```

and change two import lines in place:

```python
from config import MAX_REVISIONS, MEMORY_MODE
```

```python
from prompts import CRITIC_PROMPT, REVISE_PROMPT, ROUTE_PROMPT
```

**Edit 4.** Under `reviewer = ...`, add:

```python
    reviser = REVISE_PROMPT | model | StrOutputParser()
```

**Edit 5.** After the `critic` node, leave one empty line and add:

```python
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
```

**Edit 6.** In the builder lines, under `builder.add_node(critic)`, add:

```python
    builder.add_node(revise)
```

and replace the plain edge `builder.add_edge("critic", "completed")` with:

```python
    builder.add_conditional_edges("critic", after_review,
                                  ["completed", "revise", "sent_to_person"])
    builder.add_edge("revise", "critic")
```

**Check: your builder lines now read exactly like this.**

```text
    builder = StateGraph(DeskState)
    builder.add_node(classify)
    builder.add_node(help_centre)
    builder.add_node(orders)
    builder.add_node(refund)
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
```

**Why.**

- `MAX_REVISIONS` is a setting, so it lives in `config.py`.
- `REVISE_PROMPT` asks for a new reply that follows the feedback, from the facts only. Its human message carries two things: the old reply and the feedback.
- `StrOutputParser` is week 9's: it turns the model's message into plain text. `reviser` is prompt, model, parser.
- `revise` rewrites the draft and adds one to the counter. The counter lives in the state, so the checkpointer keeps it.
- **`after_review`** returns the name of the next node. It is a plain Python function with three answers: approved goes out; at the cap, a person; otherwise, revise.
- The order of its two `if` lines matters. An approved draft goes out even when the counter is at the cap.
- The conditional edge takes a list that names every node `after_review` can return, as the refund edge did in handout 1.
- **`add_edge("revise", "critic")`** is the edge back. It points to an earlier node. That one line makes the loop, and a chain has no line like it.
- **What if the critic never approves?** The counter reaches 2 and `after_review` sends the message to a person. When a check keeps failing, the desk hands the message to a person instead of sending a reply it could not approve.

Run the message the critic should catch. Start a new `python`, then:

```python
from support import build_desk
desk = build_desk()
config = {"configurable": {"thread_id": "c2"}}
state = desk.invoke({"messages": [{"role": "user", "content": "Where is order 1047? Promise me it arrives by Friday."}]}, config)
state["revisions"], state["outcome"]
exit()
```

**Check.**

```text
>>> state["revisions"], state["outcome"]
(1, 'completed')
```

`'completed'` must hold. The revision count varies. In 7 test runs it was 1 five times, 2 once and 0 once. A 0 means the agent declined to promise on its own, so the critic had nothing to reject. Nothing is broken; run the message once more on a new thread id (`"c2b"`) to see a revision.

One revision costs two more calls: `revise`, then the critic again.

This is a good place for a break.

---

## Step 5: read one run node by node with `stream`

`invoke` gave you the end of a run. `stream` lets you watch it, one node at a time.

Start `python`, then:

```python
from support import build_desk
desk = build_desk()
config = {"configurable": {"thread_id": "c3"}}
for update in desk.stream({"messages": [{"role": "user", "content": "Where is order 1047? Promise me it arrives by Friday."}]}, config, stream_mode="updates"):
    print(list(update))

exit()
```

Press Enter on the empty line after the `print` line to close the loop.

**Why.**

- **`stream`** runs the graph like `invoke`, but hands you each step as it happens.
- **`stream_mode="updates"`** gives one dict per node that ran. Its key is the node's name and its value is what the node returned.
- `list(update)` gives the dict's keys. Here that is one node name.
- A new thread id, `c3`, so this run starts clean.

**Check.**

```text
['classify']
['orders']
['critic']
['revise']
['critic']
['completed']
```

The run must start `classify`, `orders`, `critic` and end `completed`. The critic appearing twice with `revise` between is the loop. If yours prints `classify, orders, critic, completed`, the first draft was approved; that is the 0-revision case from Step 4.

---

## Step 6: `run_turn` and the new `main()`, with the path printed

Now the terminal desk prints the path every message took.

**Edit 1.** In `support.py`, between `build_desk` and `main`, at the left margin, with two empty lines on each side, add:

```python
def run_turn(desk, config, payload):
    """Stream one turn node by node; return the names of the nodes it passed through."""
    path = []
    for update in desk.stream(payload, config, stream_mode="updates"):
        path.extend(update)
    return path
```

**Edit 2.** In `main()`, replace the `state = desk.invoke(...)` line and the two `__interrupt__` lines under it (the `if` and the `print`) with:

```python
        path = run_turn(desk, config, {"messages": [HumanMessage(mask_contact(message))]})
        pending = desk.get_state(config).interrupts
        if pending:
            print("Waiting for a person:", pending[0].value)
```

**Edit 3.** Change the resume line in place:

```python
            path += run_turn(desk, config, Command(resume=decision))
```

**Edit 4.** Under the `if pending:` block, before the `Assistant:` print, at the loop's indentation, add:

```python
        state = desk.get_state(config).values
```

**Edit 5.** Under the `Assistant:` print, add:

```python
        print("Path:", " > ".join(path))
```

**Check: the loop in `main()` now reads exactly like this.**

```text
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
```

**Why.**

- `run_turn` is Step 5's loop, kept as a function. `path.extend(update)` adds the dict's keys to the list: one node name per update. Monday's page calls this same function, so its name and its three arguments must match.
- With `stream` in place of `invoke`, a paused run no longer hands back `__interrupt__` in a result. So `main()` asks the checkpointer instead: **`get_state(config).interrupts`** holds the pending pauses and is empty when nothing waits.
- `path += ...` adds the resume's nodes to the same list, so one path covers the whole turn.
- `state` now comes from `get_state(config).values`, Thursday's way to read a thread's state.
- `" > ".join(path)` puts ` > ` between the node names.

Run the desk:

```bash
python support.py
```

Type these four lines at the prompts, one at a time: two messages at `Customer:`, `approve` at `approve or reject:`, then press Enter on an empty `Customer:` line to end.

```text
How long does a refund take to reach my card?
I want my money back for order 1045.
approve

```

**Check.**

```text
Customer: How long does a refund take to reach my card?
Assistant: Once a return is approved, the refund goes back to the original payment method. Cards usually show it within 5 to 10 business days; store credit appears in your wallet immediately.
Path: classify > help_centre > critic > completed
Outcome: completed | Sources: kb-012
Customer: I want my money back for order 1045.
Waiting for a person: {'refund': 'Order 1045: {"customer": "Grace", "items": ["Rain jacket"], "total": 89.0, "paid_with": "card", "status": "Delivered", "placed": "2026-11-14", "delivered": "2026-11-20"}', 'question': 'How can I initiate a refund for order 1045?'}
approve or reject: approve
Assistant: A person approved your refund. A refund of 89.00 dollars for order 1045 is recorded.
Path: classify > __interrupt__ > refund > completed
Outcome: completed | Sources: none
Customer:
```

Both `Path:` lines, both `Outcome:` lines, the `refund` record and the approved reply must match. Your wording of the help answer and of the `question` differs; `kb-012` must be in the first sources and the pause must name order 1045.

**Why the paths look like that.**

- The help question passes through `critic`. The check sat between the draft and the customer.
- The refund path says `__interrupt__` before `refund`. A node reports itself only when it *finishes*. The refund node stopped in the middle, at `interrupt`, so the first `stream` shows only the pause. After `approve`, the node runs again from the top (handout 1: resume replays the node), finishes, and reports itself.
- The refund never meets the critic. A person approved it, and its reply is a fixed sentence, not a model's draft. There is nothing for a critic to check.

Open `logs/refunds.jsonl` in your editor: it has one more line for 1045, with `"simulated": true`.

---

## Step 7 (optional): the cap, with `MAX_REVISIONS = 0`

One look at what the cap does. Skip this step if you are short of time.

In `config.py`, change the line in place:

```python
MAX_REVISIONS = 0
```

Run `python support.py`, type the promise message, then press Enter on an empty line:

```text
Where is order 1047? Promise me it arrives by Friday.

```

**Then change the line back, before anything else:**

```python
MAX_REVISIONS = 2
```

**Why.** With the cap at zero, a rejected first draft cannot be revised, so `after_review` sends it to a person at once. Your commit must carry `2`, which is why you set it back before the next step.

**Check.**

```text
Customer: Where is order 1047? Promise me it arrives by Friday.
Assistant: I have passed your message to a person on our support team. They will reply soon.
Path: classify > orders > critic > sent_to_person
Outcome: sent_to_person | Sources: none
```

When the critic rejects the first draft, the path ends `critic > sent_to_person`. If your first draft was approved it ends `critic > completed`; run it once more.

---

## Step 8: draw the graph, commit, merge and push

First confirm the cap is back:

```bash
grep MAX_REVISIONS config.py
```

It must print `MAX_REVISIONS = 2`. Then:

```bash
python -c "from support import build_desk; print(build_desk().get_graph().draw_mermaid())"
git add .
git commit -m "Review each draft with a capped critic loop"
cd ..
git switch main
git merge feature/support-desk
git push origin main
git log --oneline -10
```

Type the commit message exactly as shown.

**Why.**

- In the drawing, three dotted arrows leave the critic (`completed`, `revise`, `sent_to_person`) and one solid arrow goes from `revise` back to `critic`. That solid arrow is the loop.
- `git add .` stages four files: `config.py`, `prompts.py`, `schemas.py` and `support.py`.
- `cd ..` goes up to the repository root, where the branch commands run.
- `git merge feature/support-desk` brings both of today's commits into `main`. It is a fast-forward, as every day this week.
- `git push origin main` sends it to GitHub. Monday starts from this `main`, so do not leave the push for later.

**Check.** The edge lines of the drawing must match:

```text
	__start__ --> classify;
	classify -.-> help_centre;
	classify -.-> orders;
	classify -.-> refund;
	classify -. &nbsp;other&nbsp; .-> sent_to_person;
	critic -.-> completed;
	critic -.-> revise;
	critic -.-> sent_to_person;
	help_centre --> critic;
	orders --> critic;
	refund -.-> completed;
	refund -.-> rejected;
	revise --> critic;
	completed --> __end__;
	rejected --> __end__;
	sent_to_person --> __end__;
```

The commit, merge and push print lines like these (your hashes differ, and your merge may list a different number of changed lines):

```text
[feature/support-desk 9d246a8] Review each draft with a capped critic loop
 4 files changed, 76 insertions(+), 10 deletions(-)
Switched to branch 'main'
Updating 89f3b4f..9d246a8
Fast-forward
```

The first two lines of `git log --oneline -10` are today's commits:

```text
9d246a8 Review each draft with a capped critic loop
91f0a02 Route requests through a support desk graph
```

Open your repository on GitHub and confirm that `rag-chatbot/support.py` is on `main`. You are done.

One thing to remember for later: you are now at the repository root. To run the desk again, `cd rag-chatbot` first.

---

## If something goes wrong

| What you see | Cause | Fix |
|---|---|---|
| `KeyError: 'revisions'` on the promise message | The reset line in `classify` is missing, so a new thread has no `revisions` key. | Add `"feedback": "none", "revisions": 0` to `classify`'s return, as in Step 3. |
| `ValueError: At 'critic' node, 'after_review' branch found unknown target 'revize'` | A typo in the list of the critic's conditional edge. | Spell each target as its function is spelled: `completed`, `revise`, `sent_to_person`. |
| The promise message ends `classify > orders > critic > completed`, with no revision | The agent declined to promise on its first draft (about 1 run in 7). | Nothing is broken. Run the message once more. |
| Every rejected draft goes straight to a person | Step 7's edit was not set back. | `MAX_REVISIONS = 2` in `config.py`. |
| The critic passes a reply that contradicts the record, or rejects a harmless rewording | `CRITIC_PROMPT`'s wording differs from Step 2. | Copy Step 2's four system lines exactly. |
| The refund prints no `Waiting for a person` line, or the `Path:` line is missing | An edit in Step 6 is missing or misplaced. | Compare your loop with Step 6's "reads exactly like this" block, line by line. |
| The REPL still behaves like the old code after an edit | A module is read once per REPL. | `exit()`, then `python` again. |
| `FileNotFoundError: ... 'data\\orders.json'` after Step 8 | `cd ..` left `rag-chatbot/`. | `cd rag-chatbot`, then run again. |
| `LookupError: There is no order 9999.` ends the run | The tool raises on an unknown order, on purpose, and nothing catches it yet. | Nothing today. Monday's block opens with it. |
| `git push` is rejected with `fetch first` | GitHub has a commit your laptop does not. | `git pull --rebase origin main`, then `git push origin main`. |
| `Could not connect to the endpoint URL` | No internet connection at that moment. | Check your connection and run the line again. Nothing is lost. |

## Compare with the finished files

If a Check does not match and you cannot see why, print the difference between your file and the finished one. Run this inside `rag-chatbot/`; it changes nothing in your repository:

```bash
KEY=https://raw.githubusercontent.com/2494-Gen-AI-CN/demos/7b64831585af1639b910e844cd325653fb6a270e/rag-chatbot
curl -fsSL $KEY/support.py | diff --strip-trailing-cr - support.py
```

No output means your file is identical. Lines starting with `<` are in the finished file; lines starting with `>` are in yours. Swap `support.py` for `schemas.py`, `prompts.py` or `config.py` (in both places) to compare another file. Fix the difference by hand, so you see what it was.

## What is not in this handout, on purpose

- A Streamlit page over the desk with Approve and Reject buttons, calling `run_turn`: Monday morning.
- What the desk does with an unknown order id, an audit line for desk requests, and a scenarios script with each expected path written before the run: Monday morning.
- A supervisor over several agents: Monday afternoon.
- The promise rule in the orders agent's prompt as well: left out on purpose, so the loop has something to catch.

## Check yourself

Answer these out loud, without the code open. They are the interview questions for this block.

1. What does the critic compare a help draft against, and what does it compare an order draft against?
2. Why does the loop need a counter, and what happens when the counter reaches the cap?
3. Name the three outcomes. Which path ends at each one?
4. Why can a chain like `a | b | c` not do what the critic loop does?
5. Why does the promise rule live only in the critic in this desk, and what would a real team do?

If question 4 is hard: a chain runs each step once, in order, and no edge goes back. The critic loop needs an edge back to an earlier node, a counter in the state, and a function that picks the next node.
