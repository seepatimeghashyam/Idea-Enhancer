# Idea Enhancer

Idea Enhancer helps engineering students investigate a project idea before they commit to building it. It searches a local collection of project records, can discover related research and repositories online, and uses Google Gemini to produce evidence-linked suggestions.

The app is intentionally organized around three steps: **Idea → Research → Enhance**. It is a research aid, not a plagiarism detector or a guarantee that an idea is original.

## What it does

- **Hybrid search:** searches the local collection first and checks online sources when the idea is specific enough and the local evidence is uncertain.
- **Offline search:** runs keyword and semantic retrieval against the local collection only. It does not send the search idea to discovery providers.
- **Online search:** searches OpenAlex, GitHub, Crossref, and arXiv without first querying the local collection.
- **Evidence-based enhancement:** sends the selected idea and retrieved evidence to Gemini. The response distinguishes evidence-supported observations from general suggestions and links claims to evidence IDs.
- **Gemini fallback and usage counts:** tries configured Gemini models in order and records app-observed requests, answers, and failures by model and UTC day. These counts are not Google quota balances.
- **Sun/day and moon/space themes:** the theme and search mode are saved in the browser.

## What was carried forward from v2

The v3 core keeps Vite, the local BM25/vector pipeline, four live research providers, source-aware result handling, dataset-quality documentation, and the fixed-snapshot evaluation tools. The production build does not expose the legacy multi-provider AI/settings screens or account/history pages: they conflict with the Gemini-only, low-clutter flow or depend on routes no longer used by the core app. Experimental reranking and query-expansion code is not enabled until it is evaluated against reviewed relevance labels.

The newer v2 WhatsApp-sharing additions were reviewed but are not included. Sharing ideas, research evidence, and Gemini analysis through an external messaging service adds a separate privacy decision and extra controls outside the core workflow.

## Run on Windows

Requirements: Python 3.12, Node.js 20 or newer, and npm.

1. Double-click [`Run Idea Enhancer.cmd`](<./Run Idea Enhancer.cmd>). It checks for the required tools, prepares a virtual environment and dependencies when needed, creates `.env` from `.env.example` if missing, and starts the API and Vite frontend.
2. Keep the opened server window running. The app opens at [http://127.0.0.1:5500](http://127.0.0.1:5500).
3. Add your `GEMINI_API_KEY` to `.env` to enable enhancement. Local search does not require a Gemini key. Live research requires internet access.

The first local semantic search may download the embedding model and build a ChromaDB index. This can take time and requires internet access on first use.

### Manual Windows setup

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
npm ci
Copy-Item .env.example .env
npm run start:dev
```

### macOS

With Python 3.12 and Node.js 20 or newer installed, run:

```bash
./run_mac.sh
```

The Vite development server proxies API requests to FastAPI. Do not serve the pages with `python -m http.server` for local development; that server does not provide the API proxy.

## Search modes

| Mode | Behavior | External discovery providers |
|---|---|---|
| **Hybrid** | Local BM25 and vector search first; a deterministic specificity and local-evidence check decides whether to search online. | Only when the router recommends online search |
| **Offline** | Local BM25 and vector search only. | Never |
| **Online** | Searches OpenAlex, GitHub, Crossref, and arXiv directly. | Always |

Hybrid routing is a transparent heuristic, not a learned novelty detector. A vague idea is kept local and prompts the user to add detail. A strong local keyword/vector consensus avoids an online call; uncertain local evidence triggers one. An empty result never proves originality.

Selecting Gemini enhancement is a separate action. The idea and selected evidence are sent to Google for that request, regardless of the discovery mode used.

## Configuration

Copy `.env.example` to `.env` and set only the keys needed for your use:

| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | Server-side key required for Gemini enhancement |
| `GEMINI_MODELS` | Gemini model IDs in preferred/fallback order |
| `GITHUB_TOKEN` | Optional server-side GitHub token for higher API limits |
| `IDEA_ENHANCER_DATASET` | Optional path to an alternate canonical-format CSV |
| `EMBEDDING_MODEL`, `CHROMA_DB_PATH` | Local semantic model and persistent index settings |
| `LIVE_DENSE_SEARCH`, `LIVE_EMBEDDING_MODEL` | Live-result ranking configuration |
| `CORS_ALLOWED_ORIGINS` | Additional exact HTTPS frontend origins for a separate deployment |

The default Gemini chain uses `gemini-3.8-flash`, `gemini-3.5-flash-lite`, and `gemini-3.1-flash-lite`. Model access depends on the key and Google account; configure only model IDs available to your account. Never place secrets in frontend files or commit `.env`.

## Data and limitations

The active local search dataset is [`data/historical_projects.csv`](data/historical_projects.csv), with 1,998 records. Structural validation does not establish that each description is source-verified or that records are relevant to a query. Some institutional descriptions are explicitly marked as not independently verified, many technology fields are empty, and source links have not all been checked for reachability or reuse permission. See [Dataset Readiness](docs/DATASET_READINESS.md).

Other CSVs, provider captures, and benchmark artifacts in the repository are not automatically loaded by the application. Only the canonical dataset is used unless `IDEA_ENHANCER_DATASET` points to another compatible file.

To add provider results to a separate local collection, first review them and set `review_status` to `approved` in a provider snapshot. Then run:

```powershell
python scripts/import_reviewed_provider_records.py --input path\to\reviewed-snapshot.json --output data\historical_projects_reviewed.csv
```

The script preserves the existing canonical data, imports only explicitly approved records with source links and descriptions, validates the resulting CSV, and refuses to overwrite an existing output. To search the new file, set `IDEA_ENHANCER_DATASET=data/historical_projects_reviewed.csv` in `.env`. Live results are never added automatically.

Live provider availability and rate limits vary. Ranking signals are not probabilities or percentages, and the system has not established a universal relevance threshold. Gemini output can be incomplete or wrong; review its evidence links and suggestions.

The application has no accounts, cloud user history, or multi-provider LLM settings. The local browser stores the current idea and selected research evidence in session storage to move between the three steps.

## Development and verification

```powershell
python -m pytest -q
npm run build
```

The production build contains only the three primary pages and their assets; it does not copy the repository data or `.env` into `dist/`.

See the [Product Requirements Document](docs/PRD.md), [API contract](docs/API_CONTRACT.md), [Architecture](docs/ARCHITECTURE.md), and [Live research notes](docs/LIVE_SEARCH.md) for implementation details.
