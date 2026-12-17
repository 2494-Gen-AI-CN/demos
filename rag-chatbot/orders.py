"""The shops's orders: two tools over data/orders.json and an agent that answers with them."""

import json
from datetime import datetime, timezone
from pathlib import Path

from langchain.tools import tool
from langchain.agents import create_agent

from audit import write_log
from config import ORDERS_FILE, REFUNDS_LOG
from prompts import ORDERS_PROMPT

ORDERS = json.loads(Path(ORDERS_FILE).read_text(encoding="utf-8"))

@tool
def look_up_order(order_id: str) -> str:
    """Look up one order by it's four-digit number, such as 1042, and return its details."""
    if order_id not in ORDERS:
        raise LookupError(f"There is no order {order_id}.")
    return f"Order {order_id}: {json.dumps(ORDERS[order_id])}"

@tool
def issue_refund(order_id: str) -> str:
    """Refund one order in full. Simulated for demo: it writes one line to the refunds log."""
    total = ORDERS[order_id]["total"]
    
    write_log({"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "order_id": order_id, "amount": total, "simulated": True}, REFUNDS_LOG)
    
    return f"A refund of {total:.2f} dollars for order {order_id} is recorded."

def make_orders_agent(model):
    """Build the orders worker: an agent that looks orders up with it's one tool."""
    return create_agent(model, tools=[look_up_order], system_prompt=ORDERS_PROMPT)

