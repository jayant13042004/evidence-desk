# Evidence Desk

**Retrieval-augmented generation (RAG) for questions that need verifiable sources.** Search PDF, DOCX, TXT and CSV files, compare three retrieval methods, and trace each quoted answer to its file and location.

[Open the live app](https://evidence-desk-jayant.onrender.com/) · [Explore 100 benchmark questions](https://jayant13042004.github.io/evidence-desk-explorer/#results) · [Run locally](#run-locally)

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square)
![FastAPI backend](https://img.shields.io/badge/FastAPI-backend-00796B?style=flat-square)
![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-336791?style=flat-square)
![Qdrant vectors](https://img.shields.io/badge/Qdrant-vectors-A32B47?style=flat-square)
![ONNX CPU](https://img.shields.io/badge/ONNX-CPU-555C69?style=flat-square)
![React 19](https://img.shields.io/badge/React-19-176882?style=flat-square)
![Docker Compose](https://img.shields.io/badge/Docker-Compose-2164AD?style=flat-square)

**[Benchmark highlight](#what-the-benchmark-showed)** · On 90 answerable synthetic questions, reranking improved Recall@5 from 98.33% to 100%. Mean retrieval time rose from 18.51 to 172.33 ms across the full 100-question set.

## Try it without a key

In the live app, select **Try sample documents** and then **Find passages**. The suggested question asks what Atlas and Beacon are used for. Look for *inventory reconciliation* in Atlas.txt and *incident paging* in Beacon.txt. Switch from **Hybrid** to **Hybrid + rerank** and compare the order of the evidence.

For a cited answer like the one below, select Gemini or Groq and supply your own API key. The server forwards your question and selected passages to that provider. Use non-sensitive files. The free Render service may take a minute to wake. The [standalone explorer](https://jayant13042004.github.io/evidence-desk-explorer/) runs in the browser while you wait.

![Local Evidence Desk showing a Groq answer with two citations and the supporting passages from Atlas.txt and Beacon.txt](docs/assets/evidence-desk.png)

## What the benchmark showed

**Reranking recovered every labeled passage in the top five, at 9.3× the mean retrieval time of dense search.** The local run produced 300 rankings across 100 synthetic questions and 80 passages. Quality metrics cover the 90 answerable questions. Timing covers all 100 and excludes indexing and generation.

| Method | Recall@5 | MRR@5 | Mean retrieval time |
|---|---:|---:|---:|
| Dense | 98.33% | 0.9120 | 18.51 ms |
| Hybrid (dense + BM25) | 96.67% | 0.8619 | 20.37 ms |
| Hybrid + cross-encoder | 100% | 0.9759 | 172.33 ms |

**Why compare three methods?** For “Who is the intended user of Atlas?”, dense search ranked the correct passage fourth. Hybrid search put export information first and missed the answer in its top five. The cross-encoder recovered it. This makes dense retrieval a useful baseline and gives a concrete reason to test reranking when missing a source matters.

Recall@5 measures how much of the required evidence was retrieved. The experiment does not establish generated answer accuracy, cloud latency or performance on long, real-world documents. [Read the methodology](docs/BENCHMARK.md) or [inspect the recorded rankings](data/v1-results.json).

## How it works

```mermaid
flowchart TD
    Files[Uploaded documents] --> Parse[Extract text and retain locations]
    Parse --> SQL[(SQL records and chunks)]
    Parse --> BGE[BGE embeddings] --> Q[(Qdrant)]
    Ask[React client] --> API[FastAPI]
    API --> Scope[Select ready documents in scope]
    SQL --> Scope
    Scope --> Dense[Dense retrieval]
    Q --> Dense
    Scope --> BM[BM25 keyword retrieval]
    Dense --> Top[Top five passages]
    Dense --> Fusion[Reciprocal rank fusion]
    BM --> Fusion
    Fusion --> Top
    Fusion --> Cross[MiniLM cross-encoder] --> Top
    Top --> Gate{Enough evidence?}
    Gate -->|No| Stop[Abstain]
    Gate -->|Search only| Results[Display ranked passages]
    Gate -->|Generate| LLM[Gemini or Groq]
    LLM --> Validate{Valid sources and exact quotes?}
    Validate -->|Yes| Answer[Display cited answer]
    Validate -->|No| Stop
```

### Engineering decisions

| Challenge | Implementation and trade-off |
|---|---|
| Duplicate uploads and stale results | SHA-256 detects identical files within a collection. SQL tracks document state so only ready documents enter retrieval. SQL and Qdrant writes are separate and can require recovery. |
| Keywords and meaning rank passages differently | Hybrid retrieval combines BM25 and dense results by rank. The optional cross-encoder scores up to 20 candidates jointly with the question. It cannot recover a missing candidate. |
| A relevant-looking passage can support the wrong answer | A cosine threshold can trigger abstention before generation. The server checks every returned quote against its numbered passage. A genuine quote can still be irrelevant. |
| Provider access and cost | One adapter interface serves Gemini and Groq. Users explicitly choose the provider. The app reports available token usage and never silently switches providers. |
| Limited hosted memory | Render runs quantized ONNX models on CPU, with temporary SQLite and embedded Qdrant per visitor. Local Docker uses persistent PostgreSQL and Qdrant volumes. |

## Run locally

Install Docker Desktop with Linux containers and Node.js 24. From PowerShell, clone the repository and create the local configuration.

```powershell
git clone https://github.com/jayant13042004/evidence-desk.git
cd evidence-desk
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Set `GROQ_API_KEY` or `GEMINI_API_KEY` in `.env` for the local UI. Keep keys out of frontend variables. Generation uses your provider quota. For a key-free test, use the [search API](docs/API.md#example-search) or the hosted demo.

```powershell
docker compose up -d --build
npm.cmd ci --prefix frontend
npm.cmd run dev --prefix frontend
```

Open [the local UI](http://127.0.0.1:5175), create a collection and upload [Atlas.txt](data/sample/Atlas.txt) and [Beacon.txt](data/sample/Beacon.txt). Choose your configured provider. First use downloads the retrieval models. See [development and tests](docs/DEVELOPMENT.md) for macOS, Linux, standalone Python and benchmark commands.

## Project map

| Directory | Contents |
|---|---|
| [backend/app](backend/app/) | Ingestion, storage, retrieval, provider adapters, API routes and evaluation |
| [frontend](frontend/) | React interface for collections, questions, evidence and feedback |
| [data](data/) | Synthetic documents, labeled questions and recorded results |
| [tests](tests/) | Python tests and browser search regression checks |
| [demo](demo/) | Standalone search and benchmark explorer |
| [deploy](deploy/) | Render build script and optional private hosting configurations |

## Limits and next steps

The public demo isolates temporary sessions using a browser token. It has no user accounts. Sessions expire after about 30 minutes idle or a restart. Saved answers can retain quotations after document deletion. Scanned PDFs require external OCR.

The next evaluation should use independently labeled documents, measure false refusals and unsupported answers, and compare end-to-end tail latency across retrieval modes.

[API reference](docs/API.md) · [Development and tests](docs/DEVELOPMENT.md) · [Design decisions](docs/DECISIONS.md) · [Deployment](docs/DEPLOYMENT.md) · [Benchmark report](docs/BENCHMARK.md)
