# Deploy Evidence Desk

## Live application

[Evidence Desk](https://evidence-desk-jayant.onrender.com/) runs on one Render Free web service in Singapore.

1. Use [evidence-desk](https://github.com/jayant13042004/evidence-desk) on main. Set PYTHON_VERSION=3.12.10, OPENBLAS_NUM_THREADS=1 and MALLOC_ARENA_MAX=2. Keep provider keys off the service.
2. Build with sh deploy/build.sh. This compiles the React client with VITE_CLOUD=true, downloads public ONNX models and includes the benchmark explorer.
3. Start with uvicorn backend.cloud:app --host 0.0.0.0 --port $PORT --no-access-log and health path /api/health. Use one worker because each process owns its visitor registry.
4. Verify the sample flow, upload, citations, feedback, deletion and session isolation. Render Free can sleep. Temporary SQLite and embedded Qdrant data expire on restart or after roughly 30 minutes idle. See [free service limits](https://render.com/docs/free).
5. Main pushes auto-deploy. Use [skip render] for documentation-only commits. For regressions, revert the faulty change and redeploy.

## Separate static explorer

The [public demo](https://jayant13042004.github.io/evidence-desk-explorer/) runs on GitHub Pages. Visitors can search sample passages or local TXT/CSV files and inspect the saved benchmark results. Files and search terms stay in the browser. Pages serves static assets. It cannot run the FastAPI process or protect provider secrets. Use the local full stack for model answers, PDF/DOCX parsing and persistent data. The private hosting options below are optional and unused.

## Update the public demo

Work in demo/ and run `node tests/explorer.mjs` from the main project root. Preview with `python -m http.server 8001 --bind 127.0.0.1 --directory demo`. Check that all public data is synthetic. Copy the reviewed demo files alone to a checkout of [evidence-desk-explorer](https://github.com/jayant13042004/evidence-desk-explorer) and push its main branch. Pages publishes from that repository's root. Never copy the entire project root. Verify the live page, examples and benchmark selector after publishing.

## Why Docker fits this project

A Dockerfile describes an image. An image packages the runtime, system libraries, Python dependencies and application. A container runs an image. The image does not contain your running database. Compose defines which containers run together, what ports are reachable, what settings they receive and where persistent data lives.

Follow one upload through compose.yaml. Vite on your computer proxies /api/documents to port 8000 on loopback. FastAPI extracts text, writes SQL rows to db:5432, computes embeddings locally and upserts points into vectors:6333. The names db and vectors resolve inside the Compose network. Inside api, localhost means api itself. Uvicorn listens on 0.0.0.0 inside the container so the port mapping can reach it. Binding the host side to 127.0.0.1 keeps other machines out.

The pg and vectors volumes must be kept together because both use the same chunk UUIDs. The models volume caches replaceable model downloads. Rebuilding the API does not erase these volumes. Docker Compose down preserves them by default. The -v option deletes named volumes, so avoid it for normal shutdown. Docker improves portability but it cannot guarantee identical results with floating Python dependencies, changing model revisions and hosted LLMs. Record tested versions before a release.

## 1. Local full stack on Windows

Open Docker Desktop in Linux container mode. Use Node 24 and Python 3.12. From the project root in PowerShell run the following. Keep the existing .env. A new checkout needs keys copied into a local .env from the example manually.

```powershell
docker version
docker compose version
docker compose config --quiet
docker compose up -d --build
docker compose ps
Invoke-RestMethod http://127.0.0.1:8000/health
npm.cmd ci --prefix frontend
npm.cmd run dev --prefix frontend
```

Open the address printed by Vite, usually http://127.0.0.1:5175. Open http://127.0.0.1:8000/docs for API examples. Wait for initial startup if the first health request fails. Never post the expanded Compose config or raw environment in a bug report.

```powershell
docker compose logs --tail 50 api
docker stats --no-stream
docker compose restart api
docker compose down
```

Use logs for startup errors and stats during real uploads and reranking to size a server. Restart tests a process restart. After changing environment variables use up -d again so Compose recreates changed containers. After changing Python code add --build. The local frontend is a separate development process, stopped with Ctrl+C.

## 2. Private Hugging Face Docker Space

[Spaces overview and hardware](https://huggingface.co/docs/hub/spaces-overview) · [Docker runtime](https://huggingface.co/docs/hub/spaces-sdks-docker) · [CLI](https://huggingface.co/docs/huggingface_hub/guides/cli)

CPU Basic currently offers 2 vCPU and 16 GB RAM free. Free hardware may sleep. Provider calls count against separate quotas. This variant uses SQLite and embedded Qdrant inside one container. Restarts or rebuilds can erase all evidence, session data and model downloads. Use the included synthetic files and keep originals elsewhere. There is no connection to the laptop database.

1. Sign in at https://huggingface.co/new-space. Name the Space evidence-desk. Select Docker, Blank, CPU Basic, and **Private**. Protected visibility can still expose the running app. Do not use Public.
2. In the Space settings add GROQ_API_KEY and/or GEMINI_API_KEY under Secrets. The UI defaults to Groq. Leave ADMIN_TOKEN unset to disable remote benchmarking. Leave DATABASE_URL and QDRANT_URL unset. Never upload .env. Model names can be set as nonsecret variables if the provider catalog changes.
3. Build the frontend with the default /api base. Remove any custom VITE_API_URL from frontend/.env files before building. Run the following in the root of the local project. The preparation script creates a fresh folder under .cache containing only the files needed by the demo.

```powershell
npm.cmd ci --prefix frontend
npm.cmd run build --prefix frontend
if (!(Test-Path .venv\Scripts\python.exe)) { uv venv --python 3.12 .venv }
$bundle = .venv\Scripts\python deploy/prepare_space.py
Get-ChildItem -Recurse -File $bundle
docker build -t evidence-space:local $bundle
docker run --rm -p 127.0.0.1:7860:7860 evidence-space:local
```

4. Open http://127.0.0.1:7860 and http://127.0.0.1:7860/api/health. This local image check uses no provider keys. Stop with Ctrl+C. The wrapper mounts the existing backend at /api before serving static assets at /. The Space Dockerfile runs as UID 1000. The ordinary root Dockerfile serves the backend alone.
5. Create a fine-grained Hugging Face token with write access to that Space at https://huggingface.co/settings/tokens. Authenticate in the terminal prompt. Replace YOUR_HANDLE with your actual Hugging Face username. Check the destination is the existing private Space before uploading.

```powershell
uvx hf auth login
uvx hf auth whoami
uvx hf upload YOUR_HANDLE/evidence-desk "$bundle" . --repo-type space
```

6. Inspect build and runtime logs in the Space. Wait for Running. Open the app while signed in. Verify a signed-out browser cannot access it. Use the checks below. For an update rebuild the UI, regenerate the bundle and repeat upload. The Space is a separate release from GitHub. Roll back by building a known-good Git commit in a clean checkout and uploading its bundle. Preserve source documents separately because redeploys can wipe the runtime disk.

## 3. Persistent private server

A single Ubuntu VM runs Caddy, the API, PostgreSQL and Qdrant. Start with a 4 GiB, two-vCPU machine as a sizing estimate. [DigitalOcean Basic](https://www.digitalocean.com/pricing/droplets) lists an example at $24/month before backups, tax and other usage. Measure peak memory with both models loaded. No server is needed for steps 1 or 2.

1. If you accept the cost, create an Ubuntu 24.04 LTS VM with SSH key access. Allow SSH only from your IP in its cloud firewall. No HTTP, database, vector or API ports need public ingress. Create a sudo-enabled account and verify SSH. Install Docker Engine and the Compose plugin following [Docker's Ubuntu instructions](https://docs.docker.com/engine/install/ubuntu/). Verify sudo docker compose version.
2. Prepare a release locally. Run after committing the deploy folder. The archive contains tracked source and the built frontend. Check it before transferring. Replace USER and SERVER_IP throughout.

```powershell
npm.cmd ci --prefix frontend
npm.cmd run build --prefix frontend
New-Item -ItemType Directory -Force .cache | Out-Null
git archive --format=tar -o .cache/release.tar HEAD
tar -rf .cache/release.tar frontend/dist
tar -tf .cache/release.tar
scp .cache/release.tar USER@SERVER_IP:release.tar
ssh USER@SERVER_IP
```

3. On the **new Linux host** run the following once. Use a fresh Compose project so the database password is set at first initialization. Avoid reusing an existing volume with another password. Add only the required provider keys in the editor. The database password is generated as hexadecimal so it is safe in a URL.

```bash
mkdir -p ~/evidence
cd ~/evidence
tar -xf ~/release.tar
umask 077
printf 'DB_PASSWORD=%s\n' "$(openssl rand -hex 32)" > .env
nano .env
sudo docker compose -p evidence -f compose.yaml -f deploy/compose.private.yaml config --quiet
sudo docker compose -p evidence -f compose.yaml -f deploy/compose.private.yaml up -d --build
sudo docker compose -p evidence -f compose.yaml -f deploy/compose.private.yaml ps
curl -f http://127.0.0.1:8080/api/health
```

4. On your Windows computer run the tunnel below and leave it open. Visit http://127.0.0.1:8080. The browser sends /api requests to Caddy. Caddy strips /api and forwards to api:8000 internally. SSH encrypts traffic between machines. Closing the tunnel removes your local access while the server keeps running.

```powershell
ssh -N -L 8080:127.0.0.1:8080 USER@SERVER_IP
```

5. Before updates quiesce writes, back up PostgreSQL with pg_dump and create a matching [Qdrant snapshot](https://qdrant.tech/documentation/concepts/snapshots/). Store encrypted copies off the VM and verify restores in a separate project. Retain the old release archive and model settings. Extract a new release into a fresh directory, securely reuse the existing .env, and keep the same -p evidence project name and both Compose files. Run up -d --build again. Never regenerate DB_PASSWORD on update. Roll back using the previous release and matching storage if the schema or embeddings changed. A volume survives container changes but cannot protect against losing the host.

## Verification and troubleshooting

- Check /api/health on either packaged version. This only proves the process responds. Create a collection and upload Atlas.txt and Beacon.txt from data/sample. Wait for ready. Expect model downloads during first use.
- Ask “What are Atlas and Beacon used for?” Verify inventory reconciliation and incident paging with both citations. Switch to rerank to exercise the second model. Ask “How much does Atlas cost?” and check abstention. Vote and refresh the same tab.
- Restart the API on the persistent stack and check the documents remain searchable. Delete Atlas and check a new query. Historical excerpts can remain. On Spaces expect data loss after restart.
- HTML returned for an API request means a wrong base path or missing proxy. A 503 warrants checking model downloads, network, quota and the selected API key. Check logs without copying secrets. A 429 can come from the shared process limit. Inspect memory if the worker exits during model loading.
- For public access, first add authentication and authorization across the API, isolate data per visitor, constrain uploads and spend, and define history deletion. A frontend password alone leaves a directly accessible API open. Consider a read-only demo with fixed public sample files, capped queries and no saved visitor history.

## Why not split everything across free tiers immediately?

[Vercel Hobby](https://vercel.com/pricing) suits a personal React frontend. [Render Free](https://render.com/pricing) offers 512 MB RAM, which leaves little headroom for the Python runtime, both ONNX models and parsing. [Neon](https://neon.com/docs/introduction/plans) and [Qdrant Cloud](https://qdrant.tech/documentation/cloud/create-cluster/) can replace the local stores. Free Qdrant clusters can suspend after a week of inactivity and be deleted after four weeks. A split deployment also requires an authenticated backend, HTTPS, correct CORS origins and monitoring multiple services. Keep it as a scaling exercise after measuring the workload.

