"""Public entry point. No developer credentials or shared upload store."""
import os
os.environ["DESK_CLOUD"] = "1"
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from .app.main import app as api
from .app.visitors import expire

async def sweep():
    while True:
        await asyncio.sleep(60)
        await asyncio.to_thread(expire)

@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(sweep())
    try:
        yield
    finally:
        task.cancel()

app = FastAPI(lifespan=lifespan, docs_url=None,redoc_url=None,openapi_url=None)

@app.middleware("http")
async def protect(request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length","")
        if not size.isdigit() or len(size)>9 or int(size)>5500000:
            return JSONResponse({"detail":"Select up to 5 MB per request."},status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response

app.mount("/api",api)
app.mount("/",StaticFiles(directory="frontend/dist",html=True),name="web")
