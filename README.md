# Idea Enhancer V2

**Engineering Project Intelligence Platform** — Helps engineering students investigate local historical records and discover related academic papers and open-source repositories through hybrid search and Gemini-powered evidence review.

---

## ✨ Key Features

| Feature | Description |
|---------|-------------|
| **🔍 Hybrid Search** | Smart routing: Local dataset for common domains, Live APIs for novel queries, or both |
| **📚 Local Collection** | 1,998 records are loaded by core search; metadata completeness varies and records are not all independently verified |
| **🤖 Gemini Enhancement** | Gemini model fallback chain is configured server-side with `GEMINI_MODELS` |
| **📊 Enhanced Results** | Tabbed UI (All/Papers/Repos/Local), filters, export (JSON/CSV/BibTeX/RIS) |
| **💾 Search History** | Timeline view, save/unsave, reload, export — all localStorage |
| **Mentor Project Review** | Upload CSV/XLSX/XLS semester data, search EL titles and descriptions, and inspect project, team, and mentor details |
| **⚙️ Settings** | Search preferences, Gemini settings, research provider toggles, privacy controls |
| **🎨 Modern UI** | 7 pages, particle backgrounds, View Transitions, dark/light theme |

---

## 🚀 Run on macOS (Apple Silicon)

Requirements: Python 3.12 and Node.js 20 or newer. With Homebrew:

```bash
brew install python@3.12 node
```

After cloning the `final` branch, double-click **Run Idea Enhancer.command** in the project folder. It prepares the Python and Node dependencies on first launch, starts both servers, and opens the site in your browser. Press **Ctrl+C** in the Terminal window to stop the app.

You can also start it from Terminal:

```bash
./run_mac.sh
```

On first launch, the script creates `.venv`, installs dependencies, and copies `.env.example` to `.env`. The browser opens at [http://127.0.0.1:5500](http://127.0.0.1:5500) when Vite starts. Add `GEMINI_API_KEY` to `.env` only if you want AI enhancement; local search works without it. Live search requires internet access. If macOS blocks the `.command` file, Control-click it and choose **Open**.

Manual setup:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci
cp .env.example .env
PATH="$PWD/.venv/bin:$PATH" npm run start:dev
```

Use the Vite frontend because it proxies API requests to FastAPI. `npm run start:dev` starts both servers; its API launcher prefers the project `.venv` Python, then falls back to Python 3 on `PATH`. To choose another interpreter, set `IDEA_ENHANCER_PYTHON` to its executable path. `python -m http.server` serves pages without that API proxy.

---

## 🔑 API Keys (Add to `.env`)

| Key | Purpose | Free Tier | Required? |
|-----|---------|-----------|-----------|
| `GEMINI_API_KEY` | Google Gemini models | Set by Google | **Yes** (for AI enhancement) |
| `GITHUB_TOKEN` | GitHub API rate limit | 5000 req/hr | No (unauthenticated works) |

Create a Gemini key in [Google AI Studio](https://aistudio.google.com/app/apikey) and keep it in the server-side `.env` file. GitHub search can run without a token, with lower rate limits.

---

## 🌐 Application Pages

| Page | URL | Purpose |
|------|-----|---------|
| **Landing / Login** | `/` | Product overview and role chooser |
| **Choose Workspace** | `/access.html` | Demo entry to student or mentor workspace |
| **About** | `/about.html` | Methodology, architecture, data sources, scope |
| **Get Started** | `/get-started.html` | 3-step onboarding (account → prefs → ready) |
| **Search** | `/search.html` | Hybrid/Local/Live modes, samples, recent history |
| **Mentor Workspace** | `/mentor.html` | Persistent local project library, roster, review notes/status, hybrid search, and exports |
| **Results** | `/results.html` | Tabs, filters, export, AI enhancer side panel |
| **History** | `/history.html` | Timeline, save/unsave, reload, export |
| **Settings** | `/settings.html` | Search preferences, Gemini fallback guidance, privacy |

---

## 🔧 V2 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Liveness probe |
| `/health/ready` | GET | Readiness + dependency checks |
| `/search` | POST | Original Core Search (local only) |
| `/live-search` | POST | Original Live Search (OpenAlex + GitHub) |
| `/enhance` | POST | Original Gemini enhancement |
| `/export` | GET | Export results (JSON/CSV/BibTeX) |
| `/v2/search/hybrid` | POST | **Smart hybrid search** (auto/local/live/hybrid) |
| `/v2/providers` | GET | List core and optional research providers |
| `/v2/search/additional` | POST | Search additional providers |
| `/v2/providers/test` | POST | Test provider API key |
| `/mentor/uploads` | POST | Validate and temporarily load a CSV or Excel workbook into the running API process |
| `/mentor/uploads/{upload_id}` | DELETE | Remove a temporary mentor CSV upload |
| `/mentor/search` | POST | Search the uploaded EL cohort, historical archive, or both |

---

## 📊 Datasets

| File | Records | Source | Description |
|------|---------|--------|-------------|
| `data/historical_projects.csv` | **1,998** | Curated historical collection | Canonical file loaded by core local search; completeness and verification vary by record |
| `data/hybrid_local_real.csv` | Not loaded by core search | Collected research data | Separate collection; not included in the active local search count |

The active core local search loads 1,998 records. Live search separately queries OpenAlex and GitHub when online mode is used. Crossref and arXiv data files are not evidence that those providers are active in the live search path.

Mentors can add students individually or import a roster CSV (`name`, optional `email`, optional `department`/`section`). Project imports accept CSV, `.xlsx`, or `.xls`, show a preview, skip exact title duplicates, and flag likely similar titles. The shared local library, roster, and review history persist in `data/mentor_workspace.sqlite3`; project files are temporarily held in API memory only until import. Mentor library search uses BM25 and semantic vectors fused with RRF; results retain team/mentor details and show ranking evidence. Mentors can search the college library, historical archive, online research, or all sources; source labels remain visible in combined results. The workspace supports review statuses, mentor notes, evidence-based discussion starters, and result exports. This is a local demo database on one machine, not secure accounts or a multi-computer college service. Use synthetic or de-identified records until real authentication and deployment security are implemented.

---

## 🧪 Testing

```bash
# Run all tests
python -m pytest tests -q

# Run with coverage
python -m pytest tests --cov=src --cov-report=term-missing
```

**239 tests passing** ✅

---

## 🏗️ Architecture

```
Frontend (7 pages, vanilla JS + Tailwind)
    ↓
FastAPI Backend (src/main.py)
    ├── Core Search (BM25 + ChromaDB + RRF)
    ├── Hybrid Search (src/hybrid_search.py)
    ├── Live Search (OpenAlex, GitHub)
    ├── Gemini Enhancement (server-configured fallback chain)
    └── Additional Providers (src/additional_providers.py)
```

**Stack:**
- Frontend: HTML, Tailwind CSS CDN, vanilla JavaScript (ES modules)
- API: Python 3.12+, FastAPI, Uvicorn
- Retrieval: rank-bm25, ChromaDB, sentence-transformers (BAAI/bge-small-en-v1.5)
- Fusion: Reciprocal Rank Fusion (RRF, k=60)
- Optional Reranking: cross-encoder/ms-marco-MiniLM-L-6-v2
- AI: Gemini API with configured model fallback chain

---

## 📁 Project Structure

```
Idea-Enhancer/
├── runcommand.cmd          # One-click startup (Windows)
├── test_run.py             # Pre-flight checks
├── requirements.txt        # Python dependencies
├── .env.example            # API key template
├── .env                    # Your API keys (gitignored)
├── config.js               # Frontend config
├── styles.css              # Global styles
├── index.html              # Landing/Login
├── about.html              # About/Methodology
├── get-started.html        # Onboarding
├── search.html             # Search workspace
├── results.html            # Results + enhancer
├── history.html            # Search history
├── settings.html           # Preferences
├── shared/
│   ├── auth.js             # localStorage auth
│   └── router.js           # Hash routing + View Transitions
├── scripts/
│   ├── collect_real_data.py    # Fetch real records from APIs
│   ├── create_hybrid_dataset.py # Generate curated dataset
│   ├── enrich_dataset.py        # Replace placeholder abstracts
│   └── audit_dataset.py         # Quality audit
├── src/
│   ├── main.py              # FastAPI app + V2 endpoints
│   ├── hybrid_search.py     # Smart routing engine
│   ├── enhance/             # Gemini evidence-grounded enhancement
│   ├── additional_providers.py # Optional individually callable research APIs
│   ├── core/                # BM25, Vector, RRF, Evidence
│   ├── live_search/         # OpenAlex, GitHub providers
│   ├── enhance/             # Gemini enhancement
│   └── database.py          # Engine factory
├── data/
│   ├── historical_projects_enriched.csv  (1,998)
│   └── hybrid_local_real.csv             (collected data, not loaded by core search)
├── tests/                      # 239 tests
└── venv/                       # Virtual environment (gitignored)
```

---

## 🎯 For College Submission (2nd Year CSE)

**What you can explain confidently:**

1. **Data Pipeline** — Core search loads 1,998 historical records; record completeness varies
2. **Hybrid Search Logic** — Query analysis → complexity/novelty scoring → smart routing
3. **Gemini Enhancement** — Evidence-grounded analysis using the server-configured Gemini fallback chain
4. **Frontend Architecture** — SPA with hash routing, View Transitions, localStorage auth
5. **Search Algorithms** — BM25, dense embeddings, RRF, cross-encoder reranking
6. **API Design** — RESTful endpoints, rate limiting, health checks, export formats
7. **Real-world Constraints** — Rate limits, API quotas, graceful degradation, privacy

Vector retrieval is disabled by default (`USE_VECTOR_SEARCH=0`) and can be enabled in `.env`. Authentication is a local demo flow, not production access control. Gemini enhancement requires a valid server-side key and was not verified as part of the latest local checks.

---

## 📄 License

MIT License — Free for educational and research use.

---

## 🤝 Contributing

1. Fork the repo
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📞 Support

- **Issues**: GitHub Issues tab
- **API Docs**: `http://localhost:8000/docs` (when running)
- **Health Check**: `http://localhost:8000/health/ready`

---

*Built for engineering students by engineering students. Happy researching! 🚀*
