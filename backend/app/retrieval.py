import os, re, hashlib
from functools import lru_cache
from qdrant_client import QdrantClient, models as m
from rank_bm25 import BM25Okapi

MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-small-en-v1.5")
RERANK = os.getenv("RERANK_MODEL", "Xenova/ms-marco-MiniLM-L-6-v2")
CACHE = os.getenv("FASTEMBED_CACHE_PATH", ".cache")
INDEX = "chunks_" + hashlib.sha256(MODEL.encode()).hexdigest()[:12]


@lru_cache
def encoder():
    if os.getenv("DESK_CLOUD") == "1":
        from .compact import Model
        return Model("encoder")
    from fastembed import TextEmbedding

    return TextEmbedding(MODEL, cache_dir=CACHE, threads=3)


@lru_cache
def reranker():
    if os.getenv("DESK_CLOUD") == "1":
        from .compact import Model
        return Model("reranker")
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    return TextCrossEncoder(RERANK, cache_dir=CACHE, threads=3)


def vectors():
    if url := os.getenv("QDRANT_URL"):
        return QdrantClient(url=url, api_key=os.getenv("QDRANT_API_KEY"), timeout=20)
    return QdrantClient(path=".cache/vectors")


def put(client, rows):
    embeddings = list(encoder().passage_embed([r["text"] for r in rows]))
    if not client.collection_exists(INDEX):
        client.create_collection(
            INDEX,
            vectors_config=m.VectorParams(
                size=len(embeddings[0]), distance=m.Distance.COSINE
            ),
        )
    points = [
        m.PointStruct(id=r["id"], vector=v.tolist())
        for r, v in zip(rows, embeddings, strict=True)
    ]
    client.upsert(INDEX, points, wait=True)


def remove(client, ids):
    if ids and client.collection_exists(INDEX):
        client.delete(INDEX, ids, wait=True)


def tokens(s):
    return re.findall(r"\w+", s.lower())


def fuse(*lists):
    scores = {}
    for ids in lists:
        for rank, i in enumerate(ids, 1):
            scores[i] = scores.get(i, 0) + 1 / (60 + rank)
    return sorted(scores, key=scores.get, reverse=True)


def search(client, rows, q, mode, k=5):
    if not rows or not tokens(q):
        return []
    lookup = {r["id"]: r for r in rows}
    vector = next(iter(encoder().query_embed(q))).tolist()
    hits = client.query_points(
        INDEX,
        query=vector,
        query_filter=m.Filter(must=[m.HasIdCondition(has_id=list(lookup))]),
        limit=20,
    ).points
    dense = {h.id: h.score for h in hits}
    ids = list(dense)
    if mode != "dense":
        scores = BM25Okapi([tokens(r["text"]) or ["_"] for r in rows]).get_scores(
            tokens(q)
        )
        lexical = [rows[i]["id"] for i in scores.argsort()[::-1] if scores[i] > 0][:20]
        ids = fuse(ids, lexical)
    results = [
        dict(lookup[i], cosine=dense.get(i), rank=n) for n, i in enumerate(ids, 1)
    ]
    if mode == "rerank" and results:
        results = results[:20]
        for r, s in zip(
            results, reranker().rerank(q, [x["text"] for x in results]), strict=True
        ):
            r["rerank"] = float(s)
        results.sort(key=lambda r: r["rerank"], reverse=True)
    return results[:k]
