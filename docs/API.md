# Evidence Desk API

[Project overview](../README.md) · [Local development](DEVELOPMENT.md)

Open http://127.0.0.1:8000/docs for interactive input schemas. JSON unless specified.

| Request | Inputs and result |
|---|---|
| GET /health | Process liveness only |
| POST or GET /collections | Create with name or list IDs and names |
| POST /documents?workspace=ID | Multipart files, up to ten, 5 MB each. Returns per-file name, status, ID when stored and optional error or duplicate flag |
| GET /documents?workspace=ID | Document metadata and status |
| DELETE /documents/{id} | Removes chunks and vectors, returns deleted ID |
| POST /query | workspace, session, question, optional document ID, mode dense/hybrid/rerank and provider search/groq/gemini. Returns id, answer, abstained, citations, evidence, latency_ms, usage and nullable estimated_cost_usd |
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

400 indicates a missing or malformed cloud provider key, 401 a missing or malformed visitor token, 403 admin access denied, 404 missing record, 409 conflict, 413 file count, 422 schema error, 429 shared limit of 30 uploads or questions per minute, 502 provider rejection, 503 service or query dependency failure. File validation failures appear within the upload list. Check storage availability for unexpected 500s.

## Example search

Use a collection ID returned by `GET /collections` with at least one ready document. The local API accepts the following JSON at `POST /query` without a provider key.

```json
{
  "workspace": "<collection-id>",
  "session": "atlas-demo",
  "question": "Where is Atlas hosted?",
  "mode": "rerank",
  "provider": "search"
}
```

The question accepts up to 1,500 characters. The session groups history and does not supply conversation context. Omitting `mode` selects hybrid retrieval. Omitting `provider` selects Groq. Set `search` explicitly for retrieval alone. Inspect `evidence` for source text and locations. A response can abstain even when the HTTP request succeeded.

## Hosted demo

On Render, select **Try sample documents** and **Find passages** for key-free search. Select Gemini or Groq and enter your own key for cited answers. Your key passes through the server over HTTPS for each generation request and is forwarded to the selected provider. Page memory retains it until cleared, switched or reloaded. Use non-sensitive samples.

The free server may take about a minute to wake. Temporary visitor sessions expire after about 30 minutes idle or on restart. Limits include 24 simultaneous sessions, eight collections, 12 documents, 160 passages and 30 saved turns per visitor. Upload up to 5 MB per batch. The public API adds /api to local routes, uses X-Visitor for session access and X-Provider-Key for generation. Evaluation administration stays disabled. The benchmark page displays recorded local results.

The browser generates a 64-character lowercase hexadecimal visitor token. Treat it as private since possession grants access to the temporary workspace. Keep provider keys out of URLs, logs and browser storage. See [deployment](DEPLOYMENT.md) for the service configuration.
