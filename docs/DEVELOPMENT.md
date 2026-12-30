# Development and testing

[Project overview](../README.md) · [API reference](API.md) · [Benchmark methodology](BENCHMARK.md)

Run commands from the repository root.

## Local Docker stack

Use Docker Desktop with Linux containers and Node 24. From the repository root in PowerShell, create .env only if missing. Fill in at least one provider key and select that provider in the UI. Never put keys in frontend variables. Initial downloads require internet access. Embedding and reranking run on CPU. Generation uses the selected provider. Provider calls use your quota and may incur fees.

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
npm.cmd ci --prefix frontend
node tests/explorer.mjs
npm.cmd run build --prefix frontend
.venv\Scripts\python -m uvicorn backend.app.main:app
```

On Unix replace `.venv\Scripts\python` with `.venv/bin/python` and `npm.cmd` with `npm`. Start the Vite server in another terminal. The automated tests require no live provider keys. The benchmark downloads local models. Optional live checks are `python smoke.py` for two direct provider calls and `python check_live.py` for three requests against a running API. Use the virtual environment. The latter leaves a test collection and its history after deleting its synthetic documents.

## Local storage and uploads

Local Compose uses PostgreSQL and Qdrant with persistent volumes. It is designed for one user on loopback. Neither mode provides enterprise accounts. History can retain citations after document deletion. Scanned pages require external OCR. CSV needs UTF-8 with a header. Answers use the current question and retrieved evidence.
