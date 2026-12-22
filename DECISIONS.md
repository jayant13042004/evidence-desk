# Decisions
A single FastAPI process keeps indexing and evaluation understandable. Compose runs PostgreSQL and Qdrant. SQLite and embedded Qdrant support laptop development.

## Boundaries and recovery
The backend stores parsed text instead of source binaries. SQL controls visibility and Qdrant stores only vectors keyed by chunk IDs. A process lock keeps simultaneous ingestion and deletion from racing within a single worker. It cannot make two stores atomic. Delete interrupted indexing, failed or deleting records and retry. Re-index all documents after changing the embedding model. The demo has no automated reconciliation or schema migrations.

Small collections allow one SQL scan and one BM25 rebuild per question. Both grow with corpus size. Use persistent lexical indexing and payload filters at scale. RRF avoids normalizing incompatible scores. The optional reranker trades latency for ordering quality. See BENCHMARK.md for the actual regression with hybrid.

Extractive answers simplify quote verification but limit synthesis. The provider function shares a contract for both REST APIs. FastEmbed supplies local ONNX models. The generated synthetic corpus makes source checks reproducible and leaves realistic enterprise testing open. Model downloads and dependency upgrades can change results.

A job token protects retrieval evaluation and a process-local quota limits query/upload traffic. The gateway, ownership, durable background jobs and data retention controls needed for a shared deployment remain future work.
