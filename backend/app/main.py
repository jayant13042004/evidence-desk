from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from collections import deque
from dotenv import load_dotenv

load_dotenv()
app = FastAPI(title="Evidence Desk")


@app.get("/health")
def health():
    return {"status": "ok"}


from fastapi import Depends, UploadFile, HTTPException, Header, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Literal
from functools import lru_cache
import os, time, secrets
from datetime import datetime, timezone
from threading import RLock
from . import retrieval as ret, library, llm
from .db import connect, Workspace, Doc, Turn, Run

lock = RLock()
recent = deque()


@app.middleware("http")
async def limit_work(request: Request, call_next):
    # A single shared quota for this single-user process.
    if request.method == "POST" and request.url.path in {"/query", "/documents"}:
        now = time.monotonic()
        while recent and now - recent[0] >= 60:
            recent.popleft()
        if len(recent) >= 30:
            return JSONResponse({"detail": "Please retry in a minute."}, status_code=429)
        recent.append(now)
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "X-Admin-Token"],
)


@lru_cache
def sessions():
    return connect(os.getenv("DATABASE_URL", "sqlite:///desk.db"))


@lru_cache
def index():
    return ret.vectors()


def database(request: Request):
    if os.getenv("DESK_CLOUD") == "1":
        from .visitors import visitor_db
        with visitor_db(request) as db:
            yield db
        return
    with sessions()() as db:
        yield db


def vectors(db):
    return db.info.get("vectors") or index()


def require(db, model, i):
    obj = db.get(model, i)
    if not obj:
        raise HTTPException(404, "Record not found")
    return obj


class Collection(BaseModel):
    name: str = Field(min_length=1, max_length=80, pattern=r"\S")


@app.post("/collections")
def create(body: Collection, db=Depends(database)):
    with lock:
        if db.info.get("cloud") and db.query(Workspace).count() >= 8:
            raise HTTPException(409, "Limit of eight collections per session.")
        if db.query(Workspace).filter_by(name=body.name).first():
            raise HTTPException(409, "Name taken")
        w = Workspace(name=body.name)
        db.add(w)
        db.commit()
        return w


@app.get("/collections")
def collections(db=Depends(database)):
    return db.query(Workspace).all()


@app.post("/documents")
def upload(workspace: str, files: list[UploadFile], db=Depends(database)):
    require(db, Workspace, workspace)
    if len(files) > 10:
        raise HTTPException(413, "At most ten files")
    out = []
    for file in files:
        name = (file.filename or "").replace("\\", "/").split("/")[-1][:200]
        data = file.file.read(5000001)
        try:
            if len(data) > 5000000:
                raise ValueError("Limit is 5 MB")
            with lock:
                out.append(library.ingest(db, vectors(db), workspace, name, data))
        except Exception as e:
            db.rollback()
            reason = (
                str(e)
                if type(e) == ValueError and e.__traceback__.tb_next is None
                else "Check format, encoding, size or scanned pages"
            )
            if "OCR" in str(e):
                reason = "No text on one or more pages. OCR required."
            out.append(dict(name=name, status="invalid", error=reason))
    return out


@app.get("/documents")
def documents(workspace: str, db=Depends(database)):
    return [library.describe(d) for d in db.query(Doc).filter_by(workspace=workspace)]


@app.delete("/documents/{id}")
def delete(id: str, db=Depends(database)):
    with lock:
        library.delete(db, vectors(db), require(db, Doc, id))
    return {"deleted": id}


class Query(BaseModel):
    workspace: str
    session: str = Field(min_length=1, max_length=100)
    question: str = Field(min_length=1, max_length=1500, pattern=r"\S")
    provider: Literal["groq", "gemini", "search"] = "groq"
    mode: Literal["dense", "hybrid", "rerank"] = "hybrid"
    document: str | None = None


@app.post("/query")
def query(body: Query, request: Request, db=Depends(database)):
    start = time.perf_counter()
    require(db, Workspace, body.workspace)
    key = None
    if db.info.get("cloud") and body.provider != "search":
        key = request.headers.get("x-provider-key", "").strip()
        if not 15 <= len(key) <= 256 or not key.isascii() or not key.isprintable():
            raise HTTPException(400, "Enter a valid key for the selected provider.")
        if (body.provider == "groq") != key.startswith("gsk_"):
            raise HTTPException(400, "Check the key and provider selection.")
    try:
        with lock:
            rows = ret.search(
                vectors(db),
                library.evidence(db, body.workspace, body.document),
                body.question,
                body.mode,
            )
        result = llm.answer(body.question, rows, body.provider, key)
    except llm.httpx.HTTPStatusError as error:
        if error.response.status_code == 429:
            raise HTTPException(429,"Provider quota reached. Try again later.") from None
        raise HTTPException(502,"Provider rejected the request. Check your key and model access.") from None
    except Exception:
        raise HTTPException(
            503, "Check model download, index, provider credentials and quota."
        ) from None
    result["latency_ms"] = round((time.perf_counter() - start) * 1000)
    turn = Turn(
        workspace=body.workspace,
        session=body.session,
        question=body.question,
        result=result,
        created=datetime.now(timezone.utc).isoformat(),
    )
    if db.info.get("cloud"):
        for old in db.query(Turn).order_by(Turn.created.desc()).offset(29):
            db.delete(old)
    db.add(turn)
    db.commit()
    return dict(result, id=turn.id)


@app.get("/history")
def history(workspace: str, session: str, db=Depends(database)):
    return (
        db.query(Turn)
        .filter_by(workspace=workspace, session=session)
        .order_by(Turn.created.desc())
        .limit(30)
        .all()
    )


class Vote(BaseModel):
    id: str
    feedback: Literal["helpful", "unhelpful"]


@app.post("/feedback")
def feedback(body: Vote, db=Depends(database)):
    require(db, Turn, body.id).feedback = body.feedback
    db.commit()
    return body


from threading import Lock

evaluation_lock = Lock()


def admin(x_admin_token: str = Header(default="")):
    token = os.getenv("ADMIN_TOKEN", "")
    if not token or not secrets.compare_digest(token.encode(), x_admin_token.encode()):
        raise HTTPException(403, "Admin token required")


def execute(run_id):
    from .evaluation import evaluate

    try:
        with sessions()() as db:
            run = db.get(Run, run_id)
            try:
                run.result = dict(status="complete", **evaluate())
            except Exception as e:
                run.result = dict(status="failed", error=type(e).__name__)
            db.commit()
    finally:
        evaluation_lock.release()


@app.post("/evaluations/run", dependencies=[Depends(admin)], status_code=202)
def start(tasks: BackgroundTasks, db=Depends(database)):
    if not evaluation_lock.acquire(False):
        raise HTTPException(409, "Evaluation active")
    try:
        record = Run(result={"status": "running"})
        db.add(record)
        db.commit()
        tasks.add_task(execute, record.id)
        return {"run_id": record.id}
    except Exception:
        evaluation_lock.release()
        raise


@app.get("/evaluations/{run_id}", dependencies=[Depends(admin)])
def results(run_id: str, db=Depends(database)):
    return require(db, Run, run_id).result
