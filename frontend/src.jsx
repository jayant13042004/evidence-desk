import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";
const api = import.meta.env.VITE_API_URL || "/api";
const session = (sessionStorage.session ||= crypto.randomUUID());
async function request(path, body, method = "POST") {
  const options =
    body instanceof FormData
      ? { method, body }
      : body
        ? {
            method,
            body: JSON.stringify(body),
            headers: { "Content-Type": "application/json" },
          }
        : { method: method === "DELETE" ? method : "GET" };
  const res = await fetch(api + path, options);
  if (!res.ok) {
    const info = await res.json();
    throw Error(
      typeof info.detail === "string" ? info.detail : "Check your inputs.",
    );
  }
  return res.json();
}
function Desk() {
  const [spaces, setSpaces] = useState([]),
    [w, select] = useState(""),
    [docs, setDocs] = useState([]),
    [turns, setTurns] = useState([]),
    [busy, wait] = useState(false),
    [error, warn] = useState("");
  async function run(fn) {
    wait(true);
    warn("");
    try {
      await fn();
    } catch (e) {
      warn(e.message);
    } finally {
      wait(false);
    }
  }
  async function refresh(id) {
    setDocs(await request("/documents?workspace=" + id));
    setTurns(await request("/history?workspace=" + id + "&session=" + session));
  }
  useEffect(() => {
    run(async () => {
      const all = await request("/collections");
      setSpaces(all);
      if (all.length) {
        select(all[0].id);
        await refresh(all[0].id);
      }
    });
  }, []);
  function submit(fn) {
    return (e) => {
      e.preventDefault();
      const form = e.currentTarget;
      run(() => fn(new FormData(form), form));
    };
  }
  return (
    <>
      <header>
        ◈　Evidence Desk <small>Single-user workspace</small>
      </header>
      <fieldset disabled={busy}>
        <aside>
          <h2>Collections</h2>
          <form
            onSubmit={submit(async (data, f) => {
              const item = await request(
                "/collections",
                Object.fromEntries(data),
              );
              setSpaces([...spaces, item]);
              select(item.id);
              await refresh(item.id);
              f.reset();
            })}
          >
            <input
              required
              name="name"
              placeholder="New collection"
              aria-label="Collection name"
            />
            <button>Create</button>
          </form>
          {w && (
            <>
              <select
                aria-label="Collection"
                value={w}
                onChange={(e) => {
                  const id = e.target.value;
                  select(id);
                  setTurns([]);
                  setDocs([]);
                  run(() => refresh(id));
                }}
              >
                {spaces.map((x) => (
                  <option key={x.id} value={x.id}>
                    {x.name}
                  </option>
                ))}
              </select>
              <h2>Documents</h2>
              <p>PDF, DOCX, TXT or CSV · 5 MB each</p>
              <form
                onSubmit={submit(async (data, f) => {
                  const items = await request(
                    "/documents?workspace=" + w,
                    data,
                  );
                  warn(
                    items
                      .filter((x) => x.error)
                      .map((x) => x.name + " · " + x.error)
                      .join(", "),
                  );
                  await refresh(w);
                  f.reset();
                })}
              >
                <input
                  type="file"
                  required
                  multiple
                  name="files"
                  aria-label="Documents"
                />
                <button>Index files</button>
              </form>
              {docs.map((x) => (
                <p key={x.id}>
                  {x.name} · {x.status}{" "}
                  <button
                    className="light"
                    onClick={() =>
                      confirm(
                        "Remove from search? Saved history retains quotes.",
                      ) &&
                      run(async () => {
                        await request("/documents/" + x.id, null, "DELETE");
                        await refresh(w);
                      })
                    }
                  >
                    Remove
                  </button>
                </p>
              ))}
            </>
          )}
        </aside>
        <main>
          <h1>Ask your documents</h1>
          <p role="status">
            {busy
              ? "Working…"
              : error ||
                (!w
                  ? "Create a collection to begin."
                  : !docs.length
                    ? "Add documents to start searching."
                    : "Your question and passages go to the selected provider.")}
          </p>
          {w && (
            <form
              onSubmit={submit(async (data, f) => {
                await request("/query", {
                  ...Object.fromEntries(data),
                  workspace: w,
                  session,
                  document: data.get("document") || null,
                });
                await refresh(w);
                f.elements.question.value = "";
              })}
            >
              <textarea
                required
                maxLength="1500"
                name="question"
                placeholder="Ask a question…"
                aria-label="Question"
              />
              <select name="mode" aria-label="Retrieval">
                <option value="hybrid">Hybrid</option>
                <option value="dense">Dense</option>
                <option value="rerank">Hybrid + rerank</option>
              </select>
              <select name="provider" aria-label="Provider">
                <option value="groq">Groq</option>
                <option value="gemini">Gemini</option>
              </select>
              <select key={w} name="document" aria-label="Document">
                <option value="">All documents</option>
                {docs.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
              <button disabled={!docs.some((x) => x.status === "ready")}>
                Ask →
              </button>
            </form>
          )}
          {turns.map(({ id, question, result: r, feedback }) => (
            <article key={id}>
              <h2>{question}</h2>
              <p>{r.answer}</p>
              {r.citations.map((c, i) => (
                <strong key={i}>
                  [{c.source}] {c.document} · {c.location}{" "}
                </strong>
              ))}
              <details>
                <summary>
                  Evidence ({r.evidence.length}) · {r.provider} · {r.latency_ms}{" "}
                  ms
                </summary>
                {r.evidence.map((x, i) => (
                  <blockquote key={x.id}>
                    [{i + 1}] {x.document} · {x.location}
                    <br />
                    {x.text}
                  </blockquote>
                ))}
              </details>
              {["helpful", "unhelpful"].map((v) => (
                <button
                  key={v}
                  className={feedback === v ? "" : "light"}
                  onClick={() =>
                    run(async () => {
                      await request("/feedback", { id, feedback: v });
                      await refresh(w);
                    })
                  }
                >
                  {v}
                </button>
              ))}
            </article>
          ))}
        </main>
      </fieldset>
    </>
  );
}
createRoot(document.getElementById("root")).render(<Desk />);

