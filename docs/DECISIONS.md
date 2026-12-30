# Decisions

## Free public demo

GitHub Pages serves a separate public repository of static files. Browser BM25 lets a visitor search a small text collection without uploading it to a service. The benchmark viewer reads the recorded local experiment so reviewers can compare dense, hybrid and reranked results for the same question. There are no provider credentials or server-side model calls in this deployment. This choice avoids a second hosting account and ongoing compute costs. It limits the live demo to text search and recorded evaluation. The full application runs separately on Render with temporary visitor storage and optional visitor-supplied provider keys.
A single FastAPI process keeps indexing and evaluation understandable. Compose runs PostgreSQL and Qdrant. SQLite and embedded Qdrant support laptop development.

## Boundaries and recovery
The backend stores parsed text instead of source binaries. SQL controls visibility and Qdrant stores only vectors keyed by chunk IDs. A process lock keeps simultaneous ingestion and deletion from racing within a single worker. It cannot make two stores atomic. Delete interrupted indexing, failed or deleting records and retry. Re-index all documents after changing the embedding model. The demo has no automated reconciliation or schema migrations.

Small collections allow one SQL scan and one BM25 rebuild per question. Both grow with corpus size. Use persistent lexical indexing and payload filters at scale. RRF avoids normalizing incompatible scores. The optional reranker trades latency for ordering quality. See [the benchmark](BENCHMARK.md) for the actual regression with hybrid.

Extractive answers simplify quote verification but limit synthesis. The provider function shares a contract for both REST APIs. FastEmbed supplies local ONNX models. The generated synthetic corpus makes source checks reproducible and leaves realistic enterprise testing open. Model downloads and dependency upgrades can change results.

A job token protects retrieval evaluation and a process-local quota limits query/upload traffic. The gateway, ownership, durable background jobs and data retention controls needed for a shared deployment remain future work.
