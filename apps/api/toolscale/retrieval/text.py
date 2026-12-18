from __future__ import annotations

import re

STOP = {
    "a", "an", "the", "to", "for", "of", "and", "or", "in", "on", "my", "me", "i", "is", "are", "was", "be", "with",
    "please", "can", "you", "could", "would", "want", "need", "this", "that", "it", "from", "by", "at", "do", "does",
    "what", "show", "get", "give", "all", "any", "some", "there", "about", "as", "how", "your", "our", "we", "us",
}
CAMEL = re.compile(r"([a-z0-9])([A-Z])")
SPLIT = re.compile(r"[^a-z0-9]+")


BRANDS = re.compile(r"PayPal|GitHub|WhatsApp|OAuth|PayPal's", re.I)


def stem(w: str) -> str:
    for suf in ("ations", "ation", "ings", "ing", "ies", "ied", "es", "ed", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            if suf in ("ies", "ied"):
                return w[: -len(suf)] + "y"
            if suf == "es" and not (w[-3] in "sxz" or w.endswith(("ches", "shes"))):
                return w[:-1]
            if suf == "s" and w.endswith("ss"):
                return w
            return w[: -len(suf)]
    return w


def tokenize(text: str) -> list[str]:
    text = BRANDS.sub(lambda m: m.group(0).lower(), text)
    text = CAMEL.sub(r"\1 \2", text).lower()
    return [stem(t) for t in SPLIT.split(text) if t and t not in STOP and not t.isdigit()]
