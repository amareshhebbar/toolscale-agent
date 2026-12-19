from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from datasets import Dataset
from sentence_transformers.cross_encoder import CrossEncoder, CrossEncoderTrainer, CrossEncoderTrainingArguments
from sentence_transformers.cross_encoder.losses import BinaryCrossEntropyLoss


def read(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


def rerank_accuracy(model: CrossEncoder, rows: list[dict], corpus: dict[str, str], rng: random.Random) -> float:
    ids = list(corpus)
    hit = 0
    for r in rows:
        pos = r["relevant"][0]
        cands = [pos] + rng.sample([i for i in ids if i not in r["relevant"]], 15)
        scores = model.predict([(r["query"], corpus[c]) for c in cands], show_progress_bar=False)
        hit += int(cands[int(scores.argmax())] in r["relevant"])
    return hit / max(1, len(rows))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="router/data")
    p.add_argument("--base", default="cross-encoder/ms-marco-MiniLM-L-6-v2")
    p.add_argument("--out", default="models/reranker")
    p.add_argument("--epochs", type=int, default=1)
    p.add_argument("--batch", type=int, default=64)
    p.add_argument("--lr", type=float, default=2e-5)
    p.add_argument("--push", default="")
    a = p.parse_args()
    d = Path(a.data)
    rng = random.Random(7)
    corpus = {r["id"]: r["text"] for r in read(d / "corpus.jsonl")}
    rows = []
    for r in read(d / "train.jsonl"):
        rows.append({"query": r["query"], "passage": r["positive"], "label": 1.0})
        for n in r["negatives"]:
            rows.append({"query": r["query"], "passage": n, "label": 0.0})
    rng.shuffle(rows)
    model = CrossEncoder(a.base, num_labels=1)
    test = read(d / "test_human.jsonl")
    before = rerank_accuracy(model, test, corpus, random.Random(1))
    args = CrossEncoderTrainingArguments(
        output_dir=a.out + "-ckpt",
        num_train_epochs=a.epochs,
        per_device_train_batch_size=a.batch,
        learning_rate=a.lr,
        warmup_ratio=0.1,
        fp16=True,
        save_strategy="no",
        logging_steps=50,
        report_to="none",
    )
    CrossEncoderTrainer(model=model, args=args, train_dataset=Dataset.from_list(rows), loss=BinaryCrossEntropyLoss(model)).train()
    after = rerank_accuracy(model, test, corpus, random.Random(1))
    model.save_pretrained(a.out)
    Path(a.out, "eval_report.json").write_text(json.dumps({"base": a.base, "top1_of_16_before": before, "top1_of_16_after": after, "train_rows": len(rows)}, indent=1))
    print(json.dumps({"before": before, "after": after}))
    if a.push:
        model.push_to_hub(a.push)


if __name__ == "__main__":
    main()
