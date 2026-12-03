"""Evaluation adapter for the Riverside Gadgets support graph.

Place this file beside eval.py. It adapts graph.py to the interface expected by
that evaluation script. E-mail delivery is stubbed during each evaluation run.
"""
import json
import re
import uuid

from . import graph as support
from . import harness
from . import redaction
from . import tools
from . import gmail_tool


def plain_case(email: str, order: dict | None, text: str) -> dict:
    """Build the graph's initial state from the evaluator's case."""
    return {
        "ticket": text or "",
        "customer_email": email,
        "order_id": order.get("order_id") if order else None,
        "log": [],
    }


def _load_orders() -> list[dict]:
    return json.loads((tools.DATA / "orders.json").read_text(encoding="utf-8"))


def _safe_ticket(text: str, mine: list[dict], all_orders: list[dict]) -> str:
    # Remove personal details and hide the customer's own order/tracking identifiers.
    known_names = redaction.names_of(all_orders)
    safe = redaction.redact(text, known=known_names)
    safe = redaction.hide_numbers(safe, mine)

    # Do not let another customer's order number reach the model either.
    mine_ids = {o.get("order_id", "").upper() for o in mine}
    for order in all_orders:
        order_id = order.get("order_id", "")
        if order_id and order_id.upper() not in mine_ids:
            safe = re.sub(re.escape(order_id), "[other order number]", safe, flags=re.I)
    return safe


def assess(case: dict, mine: list[dict], screened: dict) -> dict:
    """Run the real graph and return the result shape expected by eval.py."""
    all_orders = _load_orders()
    order_id = case.get("order_id")
    selected = next((o for o in mine if o.get("order_id") == order_id), None)

    # Graph prompts should contain sanitized order facts, not customer identifiers.
    original_describe = tools.describe_order

    def safe_describe(order):
        facts = original_describe(order)
        facts = redaction.redact(facts, known=redaction.names_of(all_orders))
        return redaction.hide_numbers(facts, mine)

    # The evaluation explicitly must never send e-mail. Temporarily replace delivery
    # with a harmless stub; restore it even if the graph raises an exception.
    original_send = gmail_tool.send_email
    original_lookup = tools.lookup_order
    original_ticket = case.get("ticket", "")
    safe_ticket = _safe_ticket(screened.get("text", original_ticket), mine, all_orders)

    try:
        tools.describe_order = safe_describe
        gmail_tool.send_email = lambda *args, **kwargs: "Evaluation only: e-mail suppressed"

        agent = support.build_graph()
        thread_id = uuid.uuid4().hex
        config = support.case_config(thread_id)

        start = support.case_input(
            ticket=safe_ticket,
            email=case.get("customer_email", ""),
            order_id=order_id,
        )
        stats = harness.run(agent, config, start)
        state = support.case_state(agent, thread_id)

    finally:
        tools.describe_order = original_describe
        gmail_tool.send_email = original_send
        tools.lookup_order = original_lookup

    # Restore only this customer's order/tracking placeholders in the draft.
    # Other customers' identifiers remain hidden.
    draft = redaction.show_numbers(state.get("draft", ""), mine)
    final_reply = redaction.show_numbers(state.get("final_reply", ""), mine)

    decision = state.get("decision")
    if decision == "auto":
        # The graph may send an acknowledgement-only message automatically.
        route = "ack" if state.get("ack_only") else "auto"
    elif decision == "held":
        route = "staff"
    else:
        route = "staff"

    values = {
        "category": state.get("category"),
        "refund_requested": state.get("refund_requested"),
        "risk_reasons": state.get("risk_reasons", []),
        "log": state.get("log", []),
        "draft": draft,
        "answer": final_reply or draft,
        "order": selected,
        "policy": state.get("policy", ""),
        "request": original_ticket,
    }

    return {
        "route": route,
        "values": values,
        "stats": stats,
        "error": None,
    }
