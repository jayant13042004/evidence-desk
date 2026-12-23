"""Same-origin wrapper for the private, disposable Space demo."""
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from backend.app.main import app as api

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/api", api)
app.mount("/", StaticFiles(directory="static", html=True), name="ui")
