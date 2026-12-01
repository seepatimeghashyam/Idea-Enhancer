# Idea Enhancer V2

**Engineering Project Intelligence Platform** — Helps engineering students evaluate project ideas against historical records and discover related academic papers/open-source repositories through intelligent hybrid search and multi-model AI enhancement.

---

## ✨ Key Features

| Feature | Description |
|---------|-------------|
| **🔍 Hybrid Search** | Smart routing: Local dataset for common domains, Live APIs for novel queries, or both |
| **📚 2,818 Real Records** | Collected from OpenAlex, CrossRef, GitHub, arXiv — all verified, no synthetic data |
| **🤖 Multi-Model AI** | 14 models across 5 providers: Gemini, OpenRouter, HuggingFace, Groq, Ollama (local) |
| **📊 Enhanced Results** | Tabbed UI (All/Papers/Repos/Local), filters, export (JSON/CSV/BibTeX/RIS) |
| **💾 Search History** | Timeline view, save/unsave, reload, export — all localStorage |
| **⚙️ Settings** | Model selection, API keys, provider toggles, privacy controls |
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

Use the Vite frontend because it proxies API requests to FastAPI. `python -m http.server` serves pages without that API proxy.

---

## 🔑 API Keys (Add to `.env`)

| Key | Purpose | Free Tier | Required? |
|-----|---------|-----------|-----------|
| `GEMINI_API_KEY` | Google Gemini models | 1500 req/day | **Yes** (for AI enhancement) |
| `GITHUB_TOKEN` | GitHub API rate limit | 5000 req/hr | No (unauthenticated works) |
| `OPENROUTER_API_KEY` | OpenRouter models | 50 req/day | No |
| `HUGGINGFACE_API_KEY` | HF Inference API | 30 req/day | No |
| `GROQ_API_KEY` | Groq ultra-fast inference | 14400 req/day | No |
| `SEMANTIC_SCHOLAR_API_KEY` | Semantic Scholar | Higher limits | No |
| `CORE_API_KEY` | CORE open access | Higher limits | No |

Get keys from: [Google AI Studio](https://aistudio.google.com), [GitHub](https://github.com/settings/tokens), [OpenRouter](https://openrouter.ai/keys), [HuggingFace](https://huggingface.co/settings/tokens), [Groq](https://console.groq.com/keys), [Semantic Scholar](https://www.semanticscholar.org/product/api), [CORE](https://core.ac.uk/services/api)

---

## 🌐 Application Pages

| Page | URL | Purpose |
|------|-----|---------|
| **Landing / Login** | `/` | Auth, animated hero, feature overview |
| **About** | `/about.html` | Methodology, architecture, data sources, scope |
| **Get Started** | `/get-started.html` | 3-step onboarding (account → prefs → ready) |
| **Search** | `/search.html` | Hybrid/Local/Live modes, samples, recent history |
| **Results** | `/results.html` | Tabs, filters, export, AI enhancer side panel |
| **History** | `/history.html` | Timeline, save/unsave, reload, export |
| **Settings** | `/settings.html` | Models, API keys, providers, privacy |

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
| `/v2/enhance/multi` | POST | **Multi-model AI** with comparison |
| `/v2/providers` | GET | List all search providers |
| `/v2/models` | GET | List all AI models |
| `/v2/search/additional` | POST | Search additional providers |
| `/v2/providers/test` | POST | Test provider API key |

---

## 📊 Datasets

| File | Records | Source | Description |
|------|---------|--------|-------------|
| `data/historical_projects_enriched.csv` | 1,998 | Institutional archives | Original dataset with 510 placeholder abstracts replaced by synthetic ones |
| `data/hybrid_local_real.csv` | **2,818** | Live APIs | **Real records** from OpenAlex (1,576), CrossRef (812), GitHub (430) |

**Total searchable: 4,816 records** across all engineering domains.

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
    ├── Live Search (OpenAlex, GitHub, Semantic Scholar, arXiv, CrossRef, CORE)
    ├── Multi-Model Enhancement (src/multi_model.py)
    └── Additional Providers (src/additional_providers.py)
```

**Stack:**
- Frontend: HTML, Tailwind CSS CDN, vanilla JavaScript (ES modules)
- API: Python 3.12+, FastAPI, Uvicorn
- Retrieval: rank-bm25, ChromaDB, sentence-transformers (BAAI/bge-small-en-v1.5)
- Fusion: Reciprocal Rank Fusion (RRF, k=60)
- Optional Reranking: cross-encoder/ms-marco-MiniLM-L-6-v2
- AI Models: 14 models across 5 providers (Gemini, OpenRouter, HF, Groq, Ollama)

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
│   ├── multi_model.py       # 14-model abstraction
│   ├── additional_providers.py # 4 additional free APIs
│   ├── core/                # BM25, Vector, RRF, Evidence
│   ├── live_search/         # OpenAlex, GitHub providers
│   ├── enhance/             # Gemini enhancement
│   └── database.py          # Engine factory
├── data/
│   ├── historical_projects_enriched.csv  (1,998)
│   └── hybrid_local_real.csv             (2,818)
├── tests/                      # 239 tests
└── venv/                       # Virtual environment (gitignored)
```

---

## 🎯 For College Submission (2nd Year CSE)

**What you can explain confidently:**

1. **Data Pipeline** — How 2,818 real records were collected from 4 free APIs with deduplication
2. **Hybrid Search Logic** — Query analysis → complexity/novelty scoring → smart routing
3. **Multi-Model AI** — Provider abstraction, fallback chains, caching, comparison view
4. **Frontend Architecture** — SPA with hash routing, View Transitions, localStorage auth
5. **Search Algorithms** — BM25, dense embeddings, RRF, cross-encoder reranking
6. **API Design** — RESTful endpoints, rate limiting, health checks, export formats
7. **Real-world Constraints** — Rate limits, API quotas, graceful degradation, privacy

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
