from backend.app.db import connect, Workspace, Doc
from backend.app import library as lib, retrieval as r
from qdrant_client import QdrantClient
import numpy as np


class Stub:
    def passage_embed(self, texts):
        return [np.array([1.0, 0.0]) for t in texts]

    def query_embed(self, q):
        return self.passage_embed([q])


def test_index(monkeypatch):
    monkeypatch.setattr(r, "encoder", Stub)
    v = QdrantClient(":memory:")
    with connect("sqlite://")() as db:
        db.add(Workspace(id="w", name="test"))
        db.commit()
        a = lib.ingest(db, v, "w", "a.txt", b"30 days")
        assert lib.ingest(db, v, "w", "b.txt", b"30 days")["duplicate"]
        assert not lib.evidence(db, "other")
        assert (
            r.search(v, lib.evidence(db, "w"), "days", "hybrid")[0]["text"] == "30 days"
        )
        lib.delete(db, v, db.get(Doc, a["id"]))
        assert not lib.evidence(db, "w") and v.count(r.INDEX).count == 0
    assert r.fuse(["a", "b"], ["b", "c"])[0] == "b"
