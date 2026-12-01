# Idea Enhancer — Architecture

## System overview

The app is a three-step browser workflow backed by one FastAPI service:

```text
Idea intake
   │
   ├─ POST /search ── local CSV → BM25 + sentence embeddings → RRF
   │                         └── deterministic route advice (no online call)
   │
   ├─ optional POST /live-search ── OpenAlex, GitHub, Crossref, arXiv
   │                                  └── bounded provider pool → local ranking
   │
   └─ POST /enhance ── submitted evidence → Gemini fallback chain
                         └── citation-validated response
```

Local search always runs first. The frontend shows the user's consent checkbox unchecked by default; routing advice alone never triggers an external request. Online records are kept in the current browser session and are not added to the canonical dataset. A separate importer only merges records marked approved after human review.

The product reports evidence and suggestions, not a similarity percentage, originality decision, or independent verification of source claims.

## Components

| Component | Responsibility |
|---|---|
| `index.html`, `results.html`, `enhance.html` | Idea input, research review, and Gemini analysis pages |
| `ui.js`, `intake.js`, `results.js`, `enhance.js` | API requests, consent flow, safe text rendering, and per-session evidence transfer |
| `src/main.py` | FastAPI routes, request validation, CORS, error envelopes, and response mapping |
| `src/core/` | Local BM25 retrieval, ChromaDB vector retrieval, scoring, and rank fusion |
| `src/search_routing.py` | Deterministic idea-specificity and local-vs-online advice |
| `src/live_search/` | Provider adapters, candidate normalization, bounded concurrent discovery, and ranking |
| `src/enhance/` | Gemini provider fallback, evidence validation, response contracts, and SQLite request counts |
| `scripts/import_reviewed_provider_records.py` | Human-reviewed import to a separate canonical CSV |

## Search and consent flow

1. The browser stores the idea and one-query online consent in `sessionStorage`.
2. `POST /search` runs local BM25 and vector search and returns matches, raw retrieval signals, specificity advice, and an uncalibrated routing recommendation.
3. If the idea is sufficiently specific, local results are uncertain, and the user opted in, the browser separately calls `POST /live-search`. Otherwise the user may explicitly start that request after reviewing the consent control.
4. The live service calls providers concurrently with bounded requests and candidate counts. Results include per-provider state and are never silently merged into local search.
5. On the enhancement page, only the displayed local/live evidence is sent to `/enhance`. Gemini receives untrusted evidence as data; output citations are checked against the exact submitted evidence IDs.

## Provider and model boundaries

- OpenAlex and Crossref provide scholarly metadata; arXiv provides paper metadata; GitHub provides repository metadata. Missing provider fields remain unknown.
- Live dense reranking is disabled by default to avoid loading a second large embedding model. When unavailable or disabled, the response discloses keyword-only ranking.
- Gemini is the only generation provider. `GEMINI_MODELS` defines the ordered fallback chain; a model selected by the user is attempted first.
- The SQLite counters record attempts, answers, and failures observed by this app per model and UTC day. They do not measure Google's remaining quota.
- API keys and provider credentials remain server-side.

## Data and persistence

- `data/historical_projects.csv` is the default local dataset.
- ChromaDB stores the local vector index under the configured, gitignored path and can be rebuilt from the dataset.
- Live provider results and submitted idea/evidence are session-scoped, not stored as permanent user history.
- Gemini usage counters are stored in the configured SQLite file.
- Reviewed imports preserve the source dataset and write to a new CSV; the app does not import provider responses automatically.

## Scoring and known limits

BM25 and vector ranks are distinct retrieval signals. RRF is an ordering value, not a probability or percentage. Local-vs-online thresholds are conservative heuristics and have not been calibrated against a representative labeled evaluation set. Provider outages, API quotas, the local dataset's coverage, and model availability can all affect results.

See [API Contract](API_CONTRACT.md), [Live Search](LIVE_SEARCH.md), and [Dataset Readiness](DATASET_READINESS.md) for request shapes and operational limitations.
