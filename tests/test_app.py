from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


from backend.app import main, llm
from backend.app.db import connect
from test_index import Stub
from qdrant_client import QdrantClient


def test_flow(tmp_path, monkeypatch):
    db = connect("sqlite:///" + str(tmp_path / "test.db"))
    v = QdrantClient(":memory:")
    monkeypatch.setattr(main, "sessions", lambda: db)
    monkeypatch.setattr(main, "index", lambda: v)
    monkeypatch.setattr(main.ret, "encoder", Stub)
    w = client.post("/collections", json={"name": "Team"}).json()["id"]
    params = dict(workspace=w, session="one")
    body = dict(**params, question="How long?")
    assert client.post("/query", json=body).json()["abstained"]
    doc = client.post(
        "/documents", params={"workspace": w}, files={"files": ("a.txt", b"14 days")}
    ).json()[0]
    for quote, abstain in [("30 days", True), ("14 days", False)]:
        monkeypatch.setattr(
            llm,
            "generate",
            lambda *_: (
                '{"quotes":[{"source":1,"quote":"' + quote + '"}]}',
                {},
                "fake",
            ),
        )
        result = client.post("/query", json=body).json()
        assert result["abstained"] == abstain
    assert client.post(
        "/feedback", json={"id": result["id"], "feedback": "helpful"}
    ).is_success
    assert len(client.get("/history", params=params).json()) == 3
    assert client.delete("/documents/" + doc["id"]).is_success
    assert client.post("/query", json=body).json()["abstained"]
