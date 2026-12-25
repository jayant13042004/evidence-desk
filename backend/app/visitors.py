"""Per-visitor storage for one ephemeral web worker."""
import re
import time
from contextlib import contextmanager
from tempfile import TemporaryDirectory
from threading import Lock
from fastapi import HTTPException
from qdrant_client import QdrantClient
from sqlalchemy.pool import NullPool
from .db import connect

active = {}
guard = Lock()

class Visitor:
    def __init__(self):
        self.folder = TemporaryDirectory()
        self.sessions = connect("sqlite:///" + self.folder.name + "/desk.db", poolclass=NullPool)
        self.vectors = QdrantClient(":memory:")
        self.last = time.monotonic()
        self.busy = False

    def close(self):
        self.vectors.close()
        self.sessions.kw["bind"].dispose()
        self.folder.cleanup()

def expire():
    with guard:
        for token, v in list(active.items()):
            if not v.busy and time.monotonic() - v.last > 1800:
                active.pop(token).close()

@contextmanager
def visitor_db(request):
    token = request.headers.get("x-visitor","")
    if not re.fullmatch("[a-f0-9]{64}",token):
        raise HTTPException(401,"Open the app to start a private session.")
    with guard:
        if token not in active:
            if len(active) >= 24:
                raise HTTPException(503,"The demo is busy. Please try later.")
            active[token] = Visitor()
        visitor = active[token]
        if visitor.busy:
            raise HTTPException(409,"Wait for your previous request to finish.")
        visitor.busy = True
    try:
        with visitor.sessions() as db:
            db.info.update(cloud=True,vectors=visitor.vectors)
            yield db
    finally:
        with guard:
            visitor.last = time.monotonic()
            visitor.busy = False
