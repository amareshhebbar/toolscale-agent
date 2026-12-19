from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from toolscale.config import get_settings
from toolscale.registry.catalog import load_json, parse_all
from toolscale.retrieval.embedder import QUERY_PREFIX
from toolscale.retrieval.synth import load_cache, template_queries


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="router/data")
    p.add_argument("--holdout", default="twilio")
    p.add_argument("--negatives", type=int, default=3)
    p.add_argument("--seed", type=int, default=13)
    a = p.parse_args()
    s = get_settings()
    rng = random.Random(a.seed)
    cache_file = Path(s.data_dir) / "tools.json"
    tools = load_json(cache_file) if cache_file.exists() else parse_all(s.specs_dir)
    synth = load_cache(Path(s.data_dir) / "synth_queries.jsonl")
    by_group: dict[tuple[str, str], list] = {}
    by_service: dict[str, list] = {}
    for t in tools:
        t.examples = []
        by_group.setdefault((t.service, t.group), []).append(t)
        by_service.setdefault(t.service, []).append(t)
    cards = {t.id: t.card() for t in tools}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    train, dev = [], []
    for t in tools:
        if t.service == a.holdout:
            continue
        queries = synth.get(t.id) or template_queries(t, 6)
        pool = [x for x in by_group[(t.service, t.group)] if x.id != t.id]
        pool += rng.sample([x for x in by_service[t.service] if x.id != t.id], k=min(10, len(by_service[t.service]) - 1))
        for q in queries:
            negs = rng.sample(pool, k=min(a.negatives, len(pool))) if pool else []
            row = {"query": q, "tool_id": t.id, "positive": cards[t.id], "negatives": [cards[n.id] for n in negs]}
            (dev if rng.random() < 0.05 else train).append(row)
    test = []
    ev = Path(s.eval_dir) / "datasets" / "tool_selection.jsonl"
    for line in ev.read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            test.append({"query": r["query"], "relevant": r["expected"]})
    holdout = []
    held = by_service.get(a.holdout, [])
    for t in rng.sample(held, k=min(300, len(held))):
        for q in (synth.get(t.id) or template_queries(t, 3))[:3]:
            holdout.append({"query": q, "relevant": [t.id]})
    for name, rows in (("train", train), ("dev", dev), ("test_human", test), ("test_holdout", holdout)):
        (out / f"{name}.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    (out / "corpus.jsonl").write_text("\n".join(json.dumps({"id": i, "text": c}) for i, c in cards.items()) + "\n")
    (out / "meta.json").write_text(json.dumps({"query_prefix": QUERY_PREFIX, "holdout": a.holdout, "tools": len(tools), "train": len(train), "dev": len(dev), "test_human": len(test), "test_holdout": len(holdout), "llm_queries": len(synth)}, indent=1))
    print(json.dumps({"train": len(train), "dev": len(dev), "test_human": len(test), "test_holdout": len(holdout), "corpus": len(cards)}))


if __name__ == "__main__":
    main()
