from pathlib import Path
import json, uuid, time, statistics
from dotenv import load_dotenv

load_dotenv()
from qdrant_client import QdrantClient
from . import retrieval as ret, llm
from .ingestion import chunks


def ref(r):
    return r["document"] + "#" + r["location"]


def corpus():
    rows = []
    for path in sorted(Path("data/sample").glob("*.txt")):
        for part in chunks(path.name, path.read_bytes(), 140, 25):
            row = dict(document=path.name, **part)
            rows.append(dict(row, id=str(uuid.uuid5(uuid.NAMESPACE_URL, ref(row)))))
    cases = [json.loads(x) for x in Path("data/v1.jsonl").read_text().splitlines()]
    source = {ref(r): r["text"] for r in rows}
    for c in cases:
        for value, key in zip(c["expected_answer"], c["gold_passages"], strict=True):
            if value not in source[key]:
                raise ValueError(key)
    return rows, cases


def metrics(case, hits):
    gold = set(case["gold_passages"])
    if not gold:
        return {}
    ranks = [i for i, x in enumerate(hits, 1) if ref(x) in gold]
    return dict(
        recall5=len(ranks) / len(gold),
        precision5=len(ranks) / 5,
        mrr5=1 / min(ranks) if ranks else 0,
    )


def grade(case, a):
    cited = {ref(c) for c in a["citations"]}
    gold = set(case["gold_passages"])
    out = dict(abstention_correct=a["abstained"] != case["answerable"])
    if gold:
        out.update(
            answer_contains_gold=all(
                v.lower() in a["answer"].lower() for v in case["expected_answer"]
            ),
            relevant_sources=len(cited & gold) / len(gold),
        )
    if cited:
        out["citation_precision"] = len(cited & gold) / len(cited)
    return out


def evaluate(provider=None, limit=100):
    rows, cases = corpus()
    v = QdrantClient(":memory:")
    ret.put(v, rows)
    report = dict(
        version="v1", embedding=ret.MODEL, reranker=ret.RERANK, summary={}, cases=[]
    )
    for mode in ("dense", "hybrid", "rerank"):
        results = []
        for case in cases[:limit]:
            start = time.perf_counter()
            hits = ret.search(v, rows, case["question"], mode)
            scores = metrics(case, hits)
            item = dict(**case, mode=mode, hits=[ref(x) for x in hits], scores=scores)
            scores["retrieval_ms"] = (time.perf_counter() - start) * 1000
            if provider:
                try:
                    item["response"] = llm.answer(case["question"], hits, provider)
                    scores.update(grade(case, item["response"]))
                except Exception as e:
                    item["error"] = type(e).__name__
                scores["total_ms"] = (time.perf_counter() - start) * 1000
            results.append(item)
        report["summary"][mode] = {
            k: round(
                statistics.mean(
                    float(x["scores"][k]) for x in results if k in x["scores"]
                ),
                4,
            )
            for k in sorted(set().union(*(x["scores"] for x in results)))
        }
        report["summary"][mode]["errors"] = sum("error" in x for x in results)
        report["cases"].extend(results)
    v.close()
    return report


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["groq", "gemini"])
    parser.add_argument("--limit", type=int, choices=range(1, 101), default=100)
    args = parser.parse_args()
    report = evaluate(args.provider, args.limit)
    path = Path("reports")
    path.mkdir(exist_ok=True)
    (path / f"{args.provider or 'retrieval'}.json").write_text(
        json.dumps(report, indent=2)
    )
    print(json.dumps(report["summary"], indent=2))
