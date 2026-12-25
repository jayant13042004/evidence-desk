from fastapi.testclient import TestClient
from backend.app import main, llm, visitors
from test_index import Stub

def test_public_sessions(monkeypatch):
    monkeypatch.setenv("DESK_CLOUD","1")
    monkeypatch.setenv("GROQ_API_KEY","owner-should-never-be-used")
    monkeypatch.setattr(main.ret,"encoder",Stub)
    a,b = [TestClient(main.app,headers={"x-visitor":letter*64}) for letter in ("a","b")]
    assert TestClient(main.app).get("/collections").status_code == 401
    w=a.post("/collections",json={"name":"My files"}).json()["id"]
    assert b.get("/collections").json()==[]
    doc=a.post("/documents",params={"workspace":w},files={"files":("policy.txt",b"14 days")}).json()[0]
    assert b.delete("/documents/"+doc["id"]).status_code==404
    body=dict(workspace=w,session="demo",question="How long?",provider="search")
    assert b.post("/query",json=body).status_code==404
    assert a.post("/query",json=body).json()["evidence"][0]["text"]=="14 days"
    body["provider"]="groq"
    assert a.post("/query",json=body).status_code==400
    key="gsk_visitor_example_123"
    def mock(provider,payload,supplied):
        assert key==supplied
        return '{"quotes":[{"source":1,"quote":"14 days"}]}',{},"stub"
    monkeypatch.setattr(llm,"generate",mock)
    turn=a.post("/query",json=body,headers={"x-provider-key":key}).json()
    assert turn["answer"]=="14 days [1]"
    assert b.post("/feedback",json={"id":turn["id"],"feedback":"helpful"}).status_code==404
    params={"workspace":w,"session":"demo"}
    assert b.get("/history",params=params).json()==[]
    assert key not in a.get("/history",params=params).text
    visitors.active["a"*64].last -= 1900
    visitors.expire()
    assert a.get("/collections").json()==[]
