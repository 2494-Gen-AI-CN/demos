"""Mask contact details and write one JSON line per answer to the audit log."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from config import AUDIT_LOG

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\+?\(?\d(?:[ .()-]{0,2}\d){8,}")


def mask_contact(text):
    """Replace email addresses with [email] and phone numbers with [phone]."""
    return PHONE.sub("[phone]", EMAIL.sub("[email]", text))


def audit_record(result):
    """Pick the plain values of one answer that a support lead reads later."""
    return {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "message": result["message"],
        "route": result["route"].destination,
        "question": result["question"],
        "retrieved": [doc.metadata["source"] for doc in result["docs"]],
        "cited": result["answer"].sources,
        "answered": result["answer"].answered,
    }


def desk_record(state):
    """Pick the plain values of one finished desk request that a support lead reads later."""
    return {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "message": [m.content for m in state["messages"] if m.type == "human"][-1],
        "route": state["destination"],
        "order_id": state["order_id"],
        "question": state["question"],
        "retrieved": state["retrieved"],
        "cited": state["sources"],
        "flagged": [s for s in state["sources"] if s not in state["retrieved"]],
        "outcome": state["outcome"],
    }


def write_log(record, path=AUDIT_LOG):
    """Append one record to the log file as one line of JSON."""
    Path(path).parent.mkdir(exist_ok=True)
    with open(path, "a", encoding="utf-8") as log:
        log.write(json.dumps(record) + "\n")
