# Architecture

This document describes the current Idea Enhancer v3 application flow. Repository experiments and legacy source files not included in the Vite production build are not part of this architecture.

## System overview

```text
Idea page
   │
   ├── Offline ────────────────────────────┐
   ├── Online ──→ OpenAlex / GitHub /       │
   │              Crossref / arXiv          │
   └── Hybrid ──→ Local first; router may ──┤
                   request live discovery   │
                                             ▼
                                     FastAPI (src/main.py)
                                             │
                           ┌─────────────────┴────────────────┐
                           ▼                                  ▼
                   Local retrieval                    Live research
               BM25 + Chroma vectors              normalized candidates
                      + RRF                       BM25 + dense + RRF
                           └─────────────────┬────────────────┘
                                             ▼
                                  Research results page
                                             │ explicit action
                                             ▼
                             Gemini evidence-grounded analysis
```

The browser consists of three static pages: `index.html`, `results.html`, and `enhance.html`. Vite serves them during development and proxies API requests to FastAPI. `vite.config.js` limits the production build to these pages and their assets; it does not copy the repository dataset or `.env`.

## Main components

| Component | Files | Responsibility |
|---|---|---|
| Browser UI | `index.html`, `results.html`, `enhance.html`, `app.css`, `intake.js`, `results.js`, `enhance.js`, `site-settings.js`, `ui.js` | Idea entry, search-mode selection, evidence display, sun/moon theme, and enhancement request |
| API | `src/main.py`, `src/search_gateway.py` | Request validation, route orchestration, safe error responses, CORS |
| Local search | `src/database.py`, `src/core/` | Load canonical records, BM25 and vector retrieval, rank fusion, evidence fields, persistent index lifecycle |
| Live discovery | `src/live_search/` | Bounded requests to OpenAlex, GitHub, Crossref, and arXiv; normalization, provider status, live ranking |
| Hybrid router | `src/search_routing.py` | Transparent specificity assessment and local-confidence heuristic used by the browser |
| Gemini enhancement | `src/enhance/` | Evidence request validation, model fallback, output validation, and local usage counters |
| Data | `data/historical_projects.csv` | Active canonical local collection; other data files are not implicitly indexed |

## Search behavior

### Local retrieval

`src/core/dataset_loader.py` validates the canonical CSV schema and rejects malformed rows instead of silently skipping them. The active file currently contains 1,998 records. `CoreSearchEngine` sends the same normalized query and `top_k` to BM25 and vector retrievers, fuses their ranks with RRF, then attaches text-derived evidence.

ChromaDB's persistent index is local and rebuildable from the canonical data. The database facade caches one engine and releases its owned vector client during application shutdown. The embedding model and vector index may need to be initialized on first use.

### Live discovery

`LiveSearchService` queries configured discovery providers concurrently and normalizes their records into provider-neutral candidate contracts. Candidate and request bounds are enforced before ranking. Provider state distinguishes empty success from timeout, rate limit, invalid response, and other failures. Online results are not silently replaced with local results.

Live candidate ranking uses provider-native discovery separately from local BM25 and dense ranks; RRF combines ranks without pretending that raw scores share a scale. Provider text is external input and is rendered as text in the browser.

The optional `scripts/import_reviewed_provider_records.py` utility can create a separate canonical CSV from provider records explicitly marked approved by a human reviewer. It never writes into the active dataset automatically and refuses to overwrite its output.

### Hybrid routing

The browser requests `/search` first in Hybrid mode. The API returns a deterministic idea-specificity assessment and a routing recommendation. Vague ideas stay local and prompt the student to add detail. For sufficiently specific ideas, Hybrid skips live search only when a top local record has both BM25 and vector rank 1 and enough shared content terms; otherwise the browser requests `/live-search`.

This rule is a heuristic, not a trained novelty detector or a calibrated relevance threshold. The router cannot establish that an idea is original.

## Gemini enhancement

The enhancement page submits the idea and selected, bounded evidence only after the student chooses to analyze it. The API accepts only server-configured Gemini models. The preferred model is tried first; the provider then follows the configured fallback order as needed.

The response schema requires evidence IDs for evidence-backed overlap claims and marks general advice separately. Model output is still fallible and must be reviewed. App-observed requests, answers, and failures are stored by model and UTC day in an ignored local SQLite database. These counters do not report Google's remaining quota.

API credentials remain server-side. The frontend calls `GET /enhance/models` for configured model names and observed usage but never receives the Gemini key.

## Privacy boundaries

- Offline discovery uses `/search` only and does not send the idea to live research providers.
- Online discovery always sends the idea to configured external discovery providers.
- Hybrid discovery may send the idea to those providers when local evidence is uncertain.
- Gemini receives the idea and selected evidence only when the student activates enhancement.
- The browser uses session storage to carry the current idea and evidence between pages; the app has no server-side account or cloud search history.

## Scoring and evidence semantics

- `bm25_rank` is the keyword retriever's position.
- `vector_rank` or `dense_rank` is the semantic retriever's position.
- `rrf_score` is a rank-fusion value.
- `semantic_similarity` is a raw model-derived retrieval signal when supplied.
- `shared_elements`, `shared_concepts`, and explanations are deterministic text-derived evidence, not proof of equivalence.

Do not present any ranking value as a similarity percentage or originality score. Missing source metadata remains unknown. Structural dataset validation does not independently verify every source or description; see [Dataset Readiness](DATASET_READINESS.md).

## Runtime and build

- Python API: `src.main:app`, FastAPI/Uvicorn on `127.0.0.1:8000` by default.
- Frontend: Vite on `127.0.0.1:5500`; API proxy routes are defined in `vite.config.js`.
- Windows one-click startup: [`Run Idea Enhancer.cmd`](<../Run Idea Enhancer.cmd>).
- macOS startup: `run_mac.sh`.
- Production frontend output: only the three primary pages and their required assets.

The live service has bounded per-process concurrency but no user authentication or per-user request quota. Shared deployments require reviewed hosting, provider policies, monitoring, and edge request limits; this local student application is not presented as production-ready.
