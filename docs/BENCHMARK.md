# Retrieval report · v1

All ten product sheets in data/sample were created for this project. The names, policies and values are synthetic. No external data is needed. Each document contains eight single-sentence sections. Each of the first eight questions per product targets one section, the ninth requires a pair of products and the tenth concerns a missing fact. The templates are shared, so generalization to varied writing, ambiguous synonyms or lengthy PDFs remains unmeasured.

The 100 JSONL cases pair expected values with file and section references. The source matrix and question templates were reviewed together. corpus() checks each expected string against its section on every run. This is a controlled benchmark with generated labels, without independent human annotation. For a second version, add redacted real documents with permission, have a second reviewer check relevance, and reserve separate development and test sets before tuning.

Run `python -m backend.app.evaluation` from the root. This uses a separate in-memory Qdrant instance, cosine similarity, BAAI/bge-small-en-v1.5 and Xenova/ms-marco-MiniLM-L-6-v2 via FastEmbed. The same 80 passages and question order apply to every method. Look in reports/retrieval.json for every top five and score. The checked-in results are in [v1-results.json](../data/v1-results.json).

| Method | Recall@5 | Precision@5 | MRR@5 | Mean retrieval ms |
|---|---:|---:|---:|---:|
| Dense | .9833 | .2156 | .9120 | 18.51 |
| Hybrid | .9667 | .2111 | .8619 | 20.37 |
| Hybrid + cross-encoder | 1.0000 | .2222 | .9759 | 172.33 |

Average over the 90 answerable queries. Recall divides the number of retrieved gold passages by the number required. Precision divides hits by five, so the best possible mean here is 100 / 450. Reciprocal rank uses the first correct result and zero for a miss. Time averages all 100 local queries per method including first use, excluding indexing and generation. Hardware, cache and model versions affect timing.

Hybrid missed all gold for case 2, ranking Atlas export information first for a user-role question. Many passages repeat the product name, giving BM25 limited discrimination. Dense lost one source for cases 19, 39 and 99. Hybrid lost one for 29, 79 and 99. Reranking recovered these at about nine times dense latency. I would try dense first on these sheets and rerank when multi-source coverage matters. Hybrid remains available for exact identifiers.

## Answer evaluation

`python -m backend.app.evaluation --provider groq --limit 10` can send up to 30 requests. Change groq to gemini as needed. The full run can use 300 calls per provider. Review quota first. Results go to reports/<provider>.json. The protected HTTP runner only compares retrieval.

Scores include abstention decision accuracy, expected value containment, fraction of required sources cited and fraction of citations matching gold. An exact quote validator rejects unsupported strings. These proxies can miss a wrong relationship or an incomplete sentence. Review relevance by reading the question next to the answer and deciding whether all parts were answered directly. Check faithfulness by opening the referenced sections and checking that qualifications were preserved. Inspect errors separately because failed generation skips grading. No price is assumed when billing data is unavailable.

A limited live Docker check used hybrid retrieval. Groq returned inventory reconciliation for Atlas (case 1), Gemini cited both Atlas and Beacon for case 9, and Groq abstained on Atlas pricing (case 10). These three answers matched the references on inspection. No full generation benchmark was run.
