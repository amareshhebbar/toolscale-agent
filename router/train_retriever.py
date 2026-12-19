from __future__ import annotations

import argparse
import json
from pathlib import Path

from datasets import Dataset
from sentence_transformers import SentenceTransformer, SentenceTransformerTrainer, SentenceTransformerTrainingArguments, losses
from sentence_transformers.evaluation import InformationRetrievalEvaluator
from sentence_transformers.training_args import BatchSamplers


def read(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


def ir_eval(name: str, rows: list[dict], corpus: dict[str, str], prefix: str) -> InformationRetrievalEvaluator:
    queries = {f"q{i}": prefix + r["query"] for i, r in enumerate(rows)}
    relevant = {f"q{i}": set(r["relevant"]) for i, r in enumerate(rows)}
    return InformationRetrievalEvaluator(queries, corpus, relevant, name=name, accuracy_at_k=[1, 3, 8], precision_recall_at_k=[8], mrr_at_k=[10], show_progress_bar=False)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="router/data")
    p.add_argument("--base", default="BAAI/bge-small-en-v1.5")
    p.add_argument("--out", default="models/retriever")
    p.add_argument("--epochs", type=int, default=2)
    p.add_argument("--batch", type=int, default=64)
    p.add_argument("--lr", type=float, default=3e-5)
    p.add_argument("--push", default="")
    a = p.parse_args()
    d = Path(a.data)
    meta = json.loads((d / "meta.json").read_text())
    prefix = meta["query_prefix"]
    corpus = {r["id"]: r["text"] for r in read(d / "corpus.jsonl")}
    rows = []
    for r in read(d / "train.jsonl"):
        neg = r["negatives"][0] if r["negatives"] else ""
        rows.append({"anchor": prefix + r["query"], "positive": r["positive"], "negative": neg})
    train = Dataset.from_list([x for x in rows if x["negative"]])
    model = SentenceTransformer(a.base)
    evals = {"human": ir_eval("human", read(d / "test_human.jsonl"), corpus, prefix), "holdout": ir_eval("holdout", read(d / "test_holdout.jsonl"), corpus, prefix)}
    before = {k: e(model) for k, e in evals.items()}
    loss = losses.CachedMultipleNegativesRankingLoss(model, mini_batch_size=32)
    args = SentenceTransformerTrainingArguments(
        output_dir=a.out + "-ckpt",
        num_train_epochs=a.epochs,
        per_device_train_batch_size=a.batch,
        learning_rate=a.lr,
        warmup_ratio=0.1,
        fp16=True,
        batch_sampler=BatchSamplers.NO_DUPLICATES,
        save_strategy="no",
        logging_steps=50,
        report_to="none",
    )
    SentenceTransformerTrainer(model=model, args=args, train_dataset=train, loss=loss).train()
    after = {k: e(model) for k, e in evals.items()}
    model.save(a.out)
    report = {"base": a.base, "before": before, "after": after, "train_rows": len(train)}
    Path(a.out, "eval_report.json").write_text(json.dumps(report, indent=1, default=float))
    print(json.dumps({k: {m: round(float(v), 4) for m, v in after[k].items() if "accuracy" in m or "mrr" in m} for k in after}, indent=1))
    if a.push:
        model.push_to_hub(a.push)


if __name__ == "__main__":
    main()
