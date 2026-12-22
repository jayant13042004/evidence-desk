"""End-to-end smoke using the local Compose API and synthetic data only."""

import uuid, httpx
from pathlib import Path
from backend.app.evaluation import corpus, grade

with httpx.Client(base_url="http://127.0.0.1:8000", timeout=300) as c:
    print(c.get("/health").raise_for_status().json())
    w = (
        c.post("/collections", json=dict(name="Smoke " + str(uuid.uuid4())[:8]))
        .raise_for_status()
        .json()["id"]
    )
    docs = (
        c.post(
            "/documents",
            params=dict(workspace=w),
            files=[
                ("files", (p.name, p.read_bytes()))
                for p in sorted(Path("data/sample").glob("*.txt"))
            ],
        )
        .raise_for_status()
        .json()
    )
    print([d["status"] for d in docs], flush=True)
    assert all(d["status"] == "ready" for d in docs)
    _, cases = corpus()
    for i in [0, 8, 9]:
        case = cases[i]
        a = (
            c.post(
                "/query",
                json=dict(
                    workspace=w,
                    question=case["question"],
                    session="smoke",
                    provider="gemini" if i == 8 else "groq",
                    mode="hybrid",
                ),
            )
            .raise_for_status()
            .json()
        )
        print(i + 1, a["answer"], grade(case, a), flush=True)
    for d in docs:
        c.delete("/documents/" + d["id"]).raise_for_status()
    assert not c.get("/documents", params=dict(workspace=w)).json()
