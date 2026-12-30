# Evidence Desk

Search PDF, DOCX, TXT and CSV files and verify each answer against the original passage. Evidence Desk combines semantic search, keyword ranking and optional cross-encoder reranking. Gemini or Groq selects quotations, and the server checks each quotation against its cited passage before displaying it.

[Live application](https://evidence-desk-jayant.onrender.com/) · [Interactive benchmark](https://jayant13042004.github.io/evidence-desk-explorer/#results) · [Deployment](docs/DEPLOYMENT.md) · [Design decisions](docs/DECISIONS.md)

## Try it without an API key

Select **Try sample documents**, ask **Where is Atlas hosted?** and choose **Find passages**. Check Atlas.txt, section 6 for Dublin. Compare the same question across retrieval modes. For generated answers, supply your own provider key and use non-sensitive files. The Render service can take a minute to wake. The standalone benchmark runs in the browser while you wait.

## Retrieval results

| Method | Recall@5 | MRR@5 | Mean retrieval time |
|---|---:|---:|---:|
| Dense | 98.33% | 0.9120 | 18.51 ms |
| Hybrid (dense + BM25) | 96.67% | 0.8619 | 20.37 ms |
| Hybrid + cross-encoder | 100% | 0.9759 | 172.33 ms |

The [local benchmark](docs/BENCHMARK.md) compares three methods on 100 synthetic questions over 80 passages. Quality averages cover 90 answerable questions. Timing covers all 100 and excludes indexing and generation. Reranking recovered missing evidence at about 9.3 times the mean dense search latency. Answer accuracy and cloud latency require separate tests.

## Architecture

```mermaid
flowchart LR
 UI[React / Vite] --> API[FastAPI]
 API --> Parse[Validate and chunk]
 Parse --> SQL[(PostgreSQL)]
 Parse --> Embed[Local BGE]
 Embed --> V[(Qdrant)]
 API --> Search[Scoped dense and BM25]
 SQL --> Search
 V --> Search
 Search --> R[RRF and optional cross-encoder]
 R --> L[Gemini or Groq]
 L --> Check[Verify quotes or abstain]
 Check --> SQL
 Check --> UI
 Eval[Benchmark runner] --> Search
```

## Run locally

Use Docker Desktop with Linux containers and Node 24. From the repository root in PowerShell, create .env only if missing. Fill in at least one provider key and select that provider in the UI. Never put keys in frontend variables. Initial downloads require internet access. Model inference runs on CPU. Provider calls use your quota and may incur fees.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
docker compose up -d --build
Invoke-RestMethod http://127.0.0.1:8000/health
npm.cmd ci --prefix frontend
npm.cmd run dev --prefix frontend
```

On macOS/Linux use `cp -n .env.example .env`, the same Compose command and npm instead of npm.cmd. Open http://127.0.0.1:5175 or the port printed by Vite. The dev proxy forwards /api to the loopback backend. Stop Vite with Ctrl+C and run `docker compose down` to keep named volumes. The database password in Compose is for the private local Docker network only.

**Demo in two minutes.** Create a collection. Upload data/sample/Atlas.txt and Beacon.txt together. Ask “What are Atlas and Beacon used for?” Expand Evidence and compare the references with each first section. Vote, switch to rerank and ask “How much does Atlas cost?” Expect insufficient evidence. Remove Atlas and retry an Atlas question. Re-uploading identical bytes returns the existing document. Delete failed entries before retrying.

## Development and tests

Python 3.12 and uv are convenient for running without containers. Stop the Compose API before starting another server on 8000. Standalone mode uses desk.db and .cache/vectors, separate from Docker.

```powershell
uv venv --python 3.12 .venv
uv pip install -r requirements.txt
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m backend.app.evaluation
npm.cmd run build --prefix frontend
.venv\Scripts\python -m uvicorn backend.app.main:app
```

On Unix replace .venv\Scripts\python with .venv/bin/python. Tests use stub embeddings and providers. The benchmark downloads local models. Optional live checks are `python smoke.py` for two direct provider calls and `python check_live.py` for three requests against a running API. Use the virtual environment. The latter leaves a test collection and its history after deleting its synthetic documents.

## API

Open http://127.0.0.1:8000/docs for interactive input schemas. JSON unless specified.

| Request | Inputs and result |
|---|---|
| GET /health | Process liveness only |
| POST or GET /collections | Create with name or list IDs and names |
| POST /documents?workspace=ID | Multipart files, up to ten, 5 MB each. Returns per-file name, status, ID when stored and optional error or duplicate flag |
| GET /documents?workspace=ID | Document metadata and status |
| DELETE /documents/{id} | Removes chunks and vectors, returns deleted ID |
| POST /query | workspace, session, question, optional document ID, mode dense/hybrid/rerank and provider groq/gemini. Returns id, answer, abstained, citations, evidence, latency_ms, usage and nullable estimated_cost_usd |
| GET /history?workspace=ID&session=ID | Last 30 saved turns, newest first |
| POST /feedback | Turn id and feedback helpful or unhelpful |
| POST /evaluations/run | 202 with run_id for isolated v1 retrieval |
| GET /evaluations/{run_id} | Status and, when complete, summary and cases |

Both evaluation routes require X-Admin-Token matching ADMIN_TOKEN. They are disabled without it. Set a random value in .env, recreate the API, and supply the same value to your shell as ADMIN_TOKEN. Run one worker. A restart can interrupt an evaluation.

```powershell
$headers = @{"X-Admin-Token"=$env:ADMIN_TOKEN}
$run = Invoke-RestMethod -Method Post -Headers $headers http://127.0.0.1:8000/evaluations/run
Invoke-RestMethod -Headers $headers "http://127.0.0.1:8000/evaluations/$($run.run_id)"
```

403 indicates admin access denied, 404 missing record, 409 conflict, 413 file count, 422 schema error, 429 shared limit of 30 uploads or questions per minute, 503 query dependency failure. File validation failures appear within the upload list. Check storage availability for unexpected 500s.

## Deployment and boundaries

On Render, select **Try sample documents** and **Find passages** for key-free search. Select Gemini or Groq and enter your own key for cited answers. Your key passes through the server over HTTPS for each request and is forwarded to the selected provider. Page memory retains it until cleared, switched or reloaded. Use non-sensitive samples.

The free server may take about a minute to wake. Temporary visitor sessions expire after about 30 minutes idle or on restart. Limits include 24 simultaneous sessions, eight collections, 12 documents, 160 passages and 30 saved turns per visitor. Upload up to 5 MB per batch. The public API adds /api to local routes, uses X-Visitor for session access and X-Provider-Key for generation. Evaluation administration stays disabled. The benchmark page displays recorded local results.

Local Compose uses PostgreSQL and Qdrant with persistent volumes. It is designed for one user on loopback. Neither mode provides enterprise accounts. History can retain citations after document deletion. Scanned pages require external OCR. CSV needs UTF-8 with a header. Answers use the current question and retrieved evidence.
