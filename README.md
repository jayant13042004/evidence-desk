# Evidence Desk

[Try the free browser demo](https://jayant13042004.github.io/evidence-desk-explorer/) · Search local TXT/CSV files and compare recorded rankings for 100 synthetic questions. The demo uses browser BM25. Live model calls, richer document parsing and persistent storage require the local backend.

[Deployment guide](DEPLOYMENT.md) · GitHub Pages, local Docker and optional private hosting


Teams need answers they can trace to the documents they uploaded. Evidence Desk retrieves passages, asks Gemini or Groq to select supporting text and verifies each quote before displaying an extractive answer. You can inspect the evidence and vote on the result.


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

Local Compose is the verified deployment. For a protected hosted demo, provision persistent PostgreSQL and Qdrant with TLS, set DATABASE_URL using postgresql+psycopg://, QDRANT_URL and QDRANT_API_KEY, and configure the model and provider variables in .env.example as backend secrets. Use the root Dockerfile on a [Render web service](https://render.com/docs/web-services) with /health, one process and sufficient RAM for both models. Cache downloads on a persistent FASTEMBED_CACHE_PATH if available. Render's [free service limits](https://render.com/docs/free) make disposable disk unsuitable for the local stores. Budget for persistent services before deployment.

Build [Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite) from frontend with npm run build and dist. Set VITE_API_URL to the HTTPS backend origin without a trailing slash before build and FRONTEND_ORIGIN on the backend to the exact frontend origin. Protect both origins with an authenticated gateway and restrict direct backend access before allowing external users. Verify health, upload, query, restart, persistence and deletion with synthetic data first. Cloud resources have not been created.

The app has no user authentication or ownership model. Collection and session IDs scope queries only. Original binaries are discarded. SQL retains text, turns and feedback, including evidence snapshots after document deletion. Questions and retrieved excerpts go to the chosen provider. History is displayed, not fed back into prompts. PDF pages without text require OCR externally. DOCX headers, layout and image contents are outside scope. CSV needs UTF-8 and a header. Do not expose these parsers to arbitrary public uploads. Ingestion is synchronous. See DECISIONS.md for scaling and recovery.
