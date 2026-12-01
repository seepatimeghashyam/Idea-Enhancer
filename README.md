# Idea Enhancer

Idea Enhancer helps engineering students compare an idea with a curated local project collection, optionally discover related papers and repositories online, and ask Gemini for evidence-grounded next steps.

## The three-step flow

1. **Idea:** Describe the project. Local search always runs first; you can opt in to live search.
2. **Research:** Review local BM25 + sentence-embedding results. If the match is uncertain and you opted in, OpenAlex, GitHub, Crossref, and arXiv are queried in parallel. You can also explicitly request live search.
3. **Enhance:** Choose a server-configured Gemini model and review its analysis, recommendations, and evidence citations.

Live results are never silently added to the saved local dataset. Only records a person has reviewed can be imported, using `scripts/import_reviewed_provider_records.py`. Search ranking is not a similarity percentage or originality guarantee, and source claims are not independently verified by the app.

## Run locally

Use Python 3.12. In PowerShell, from the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `GEMINI_API_KEY` in the server-side `.env` to enable enhancement. Optionally configure `GEMINI_MODELS` as a comma-separated ordered fallback list. Keep the key out of frontend files and version control.

After Python 3.12 and the requirements are installed, double-click `Run Idea Enhancer.cmd`. It starts the API and frontend if they are not already running, waits until both respond, and opens the app in your browser. Keep the two server windows open while using it. If startup reports missing dependencies, run the setup commands above first.

To start the API and static frontend manually instead, use separate terminals:

```powershell
python -m uvicorn src.main:app --reload
```

```powershell
python -m http.server 5500
```

Open [http://localhost:5500](http://localhost:5500). Search and enhancement use the API at `http://localhost:8000`. Live search also needs internet access; GitHub supports unauthenticated requests at a lower rate limit, or an optional server-side `GITHUB_TOKEN`.

The local vector index is built from `data/historical_projects.csv`. The first run may take longer while the local sentence-transformer model downloads and the index is prepared. Configure `EMBEDDING_MODEL`, `CHROMA_DB_PATH`, and `IDEA_ENHANCER_DATASET` in `.env` if needed. Live dense reranking is off by default (`LIVE_DENSE_SEARCH=0`) to avoid a second heavyweight model load; live results disclose when they use keyword-only ranking.

## Reviewed dataset imports

Provider responses are per-search research leads and are not persisted. To add reviewed records, prepare a JSON list of provider candidates and set `review_status` to `"approved"` only after human review. The importer validates source type, provider ID, description, and HTTPS source URL, preserves the baseline CSV, and refuses to overwrite an existing output:

```powershell
python scripts/import_reviewed_provider_records.py --input reviewed_records.json --output data/historical_projects_reviewed.csv
```

After reviewing the generated CSV, set `IDEA_ENHANCER_DATASET=./data/historical_projects_reviewed.csv` in `.env` and restart the API.

## Gemini usage and fallback

`GEMINI_MODELS` defines the ordered fallback chain; the preferred model selected in the UI is attempted first. The app records its own daily UTC request, answer, and failure counts per model in `GEMINI_USAGE_DB`. These are application-observed API attempts, not Google's remaining quota or a reservation of future capacity.

## Tests

```powershell
python -m pytest tests -q
```

## Documentation

- [API contract](docs/API_CONTRACT.md)
- [Live search providers and limitations](docs/LIVE_SEARCH.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Dataset readiness](docs/DATASET_READINESS.md)

The app is a research aid, not a plagiarism detector, originality checker, or substitute for verifying source records.
