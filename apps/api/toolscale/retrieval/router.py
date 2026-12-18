from __future__ import annotations

import re

SERVICE_WORDS = {
    "paypal": ["paypal", "invoice", "invoicing", "dispute", "payout", "venmo"],
    "stripe": ["stripe", "charge", "payment intent", "paymentintent", "checkout session", "setup intent"],
    "github": ["github", "repo", "repository", "pull request", "pr ", "issue", "gist", "workflow run", "commit", "branch"],
    "slack": ["slack", "channel", "dm ", "direct message", "emoji", "workspace"],
    "twilio": ["twilio", "sms", "text message", "phone number", "voice call", "whatsapp"],
}
EXPLICIT = {s: re.compile(rf"\b{s}\b", re.I) for s in SERVICE_WORDS}


def guess_services(query: str, available: set[str] | None = None) -> list[str]:
    q = query.lower()
    explicit = [s for s, rx in EXPLICIT.items() if rx.search(q)]
    if explicit:
        return [s for s in explicit if not available or s in available]
    hits = []
    for svc, words in SERVICE_WORDS.items():
        if any(w in q for w in words[1:]):
            hits.append(svc)
    if available:
        hits = [h for h in hits if h in available]
    return hits if len(hits) == 1 else []
