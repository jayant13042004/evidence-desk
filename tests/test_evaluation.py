from backend.app.evaluation import corpus, metrics, grade
from backend.app.main import app
from fastapi.testclient import TestClient


def test_gold():
    rows, cases = corpus()
    assert len(cases) == 100
    first = rows[0]
    assert metrics(cases[8], [first]) == dict(recall5=0.5, precision5=0.2, mrr5=1)
    assert grade(cases[9], dict(abstained=True, citations=[]))["abstention_correct"]
    assert TestClient(app).post("/evaluations/run").status_code == 403
