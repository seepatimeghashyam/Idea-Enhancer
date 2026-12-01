# Live Research

Live research queries external discovery providers and reranks a bounded candidate pool for the current request. It is separate from the local historical-data search and never substitutes local records when providers fail.

## Providers

The current service configures OpenAlex Works, GitHub Repository Search, Crossref, and arXiv. Provider requests run concurrently. GitHub works without a token but may have lower rate limits; set `GITHUB_TOKEN` in the server-side `.env` if appropriate. No provider key is sent to the browser.

Each provider reports its own state and candidate count. An empty successful response is not an outage. If some sources fail, available results remain visible with a partial state and warnings; if all sources are unavailable, `POST /live-search` returns HTTP 503 with provider details.

## Search modes

- **Online:** the browser calls `/live-search` directly.
- **Hybrid:** the browser calls `/search` first, then calls `/live-search` only when the deterministic router recommends expansion.
- **Offline:** the browser calls `/search` only and never sends the idea to live discovery providers.

The Hybrid router asks for more detail when an idea is too vague. For sufficiently specific ideas, it skips online search only when the strongest local match has first-place BM25 and vector ranks and sufficient shared-term coverage. Otherwise, it prefers online recall. These are transparent heuristics, not quality guarantees.

Online or Hybrid requests can transmit the submitted idea to the configured providers. Read the providers' current terms and data-handling policies before using confidential or sensitive content. Selecting Gemini enhancement is a separate action that sends the idea and selected evidence to Google.

## Ranking and result semantics

Provider records are normalized without inventing missing metadata. Provider-native discovery order remains separate from BM25 rank, dense rank, and RRF rank. Candidate descriptions and metadata may be incomplete or inaccurate; follow the source link to verify details.

The live ranker uses local BM25 and, when available, a sentence-transformer encoder. If dense ranking is disabled or cannot initialize, the API reports a BM25-only degraded state rather than presenting it as hybrid ranking. RRF and semantic similarity are not probabilities, similarity percentages, or originality scores.

Search candidates exist only for the current request; they are not added to the canonical CSV or persisted as an online index.

## Configuration

| Variable | Purpose |
|---|---|
| `GITHUB_TOKEN` | Optional server-side GitHub API token |
| `LIVE_DENSE_SEARCH` | Set to `0` to intentionally use BM25-only live ranking |
| `LIVE_EMBEDDING_MODEL` | Sentence-transformer model used for live dense ranking |
| `CORS_ALLOWED_ORIGINS` | Additional exact HTTPS origins for a separately hosted frontend |
| `EMBEDDING_MODEL` | Local ChromaDB embedding model; independent of live ranking |
| `CHROMA_DB_PATH` | Local persistent vector index directory |
| `IDEA_ENHANCER_WARMUP` | Set to `0` to skip background local-index warm-up at API startup |

The first semantic search may download an embedding model and initialize a local index. This requires sufficient disk space and, on first use, network access to the model host.

## Local development

Use the one-click [`Run Idea Enhancer.cmd`](<../Run Idea Enhancer.cmd>) on Windows, or `run_mac.sh` on macOS. For manual setup, start the API and Vite frontend with `npm run start:dev`; Vite proxies `/search`, `/live-search`, `/enhance`, and `/health` to FastAPI.

The API liveness route does not verify provider availability, model readiness, or index readiness. See [Operations](OPERATIONS.md) before considering a hosted deployment.

## Evaluation and limitations

Provider behavior has unit tests with mocked responses. That verifies normalization, error states, and request orchestration; it does not prove that live results are relevant or exhaustive. The repository includes an evaluation workflow for fixed snapshots and human-entered relevance grades; use it before changing ranking heuristics or claiming a quality improvement.

External rate limits and uptime can vary. The service bounds concurrent live requests per process but has no user authentication or per-user quota. Metadata provenance and licensing have not been independently established for every source record. A missing result is not evidence that similar work does not exist.
