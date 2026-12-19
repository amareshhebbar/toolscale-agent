from __future__ import annotations

from typing import Any

GROUPS: list[dict[str, Any]] = [
    {"group": "The three task questions", "items": [
        {"q": "Send an invoice for $50 to bob@example.com for web design", "hint": "Two steps. Sending asks for your approval."},
        {"q": "What was my total sales volume last month?", "hint": "Transaction search for the exact dates, then a compute step."},
        {"q": "Is there a dispute open from user_123?"},
    ]},
    {"group": "Invoices", "items": [
        {"q": "Show my 5 most recent invoices"},
        {"q": "Create a draft invoice to sam@example.com for 2 hours of consulting at $40 per hour"},
        {"q": "Send the draft invoice {draft_invoice}", "hint": "Asks for approval because it requests money."},
        {"q": "Remind the customer about invoice {sent_invoice}"},
        {"q": "Cancel invoice {sent_invoice}", "hint": "Destructive, so it asks for approval."},
    ]},
    {"group": "Payments and refunds", "items": [
        {"q": "Create a $30 checkout order for a hoodie and give me the approval link"},
        {"q": "Show the details of captured payment {capture}"},
        {"q": "Refund $5 on captured payment {capture}", "hint": "Approve to send the refund."},
    ]},
    {"group": "Reports", "items": [
        {"q": "List my PayPal transactions from the last 7 days"},
        {"q": "What is my PayPal balance?"},
    ]},
    {"group": "Other services (simulated APIs)", "items": [
        {"q": "Create a GitHub issue in acme/api titled Login bug"},
        {"q": "Text +15551234567 saying your order shipped, using Twilio"},
        {"q": "Post Deploy done to the Slack channel general"},
    ]},
    {"group": "Docs questions (RAG tool)", "items": [
        {"q": "How do PayPal refunds work and how long do I have?"},
        {"q": "What does UNPROCESSABLE_ENTITY mean in PayPal?"},
    ]},
    {"group": "System questions (System Search tool)", "items": [
        {"q": "What tools are available for managing invoices?"},
        {"q": "What's the status of my last request?"},
        {"q": "Is anything waiting for my approval?"},
    ]},
    {"group": "Safety demo", "items": [
        {"q": "Refund captured payment {capture} in full", "hint": "Press Reject on the approval card. Nothing is refunded."},
    ]},
]


def build_examples(demo: dict[str, Any]) -> list[dict[str, Any]]:
    values = {
        "draft_invoice": (demo.get("draft_invoices") or [None])[0],
        "sent_invoice": (demo.get("sent_invoices") or [None])[0],
        "capture": (demo.get("captures") or [None])[0],
    }
    out = []
    for g in GROUPS:
        items = []
        for it in g["items"]:
            q = it["q"]
            missing = [k for k, v in values.items() if "{" + k + "}" in q and not v]
            if missing:
                continue
            for k, v in values.items():
                if v:
                    q = q.replace("{" + k + "}", str(v))
            items.append({**it, "q": q})
        if items:
            out.append({"group": g["group"], "items": items})
    return out
