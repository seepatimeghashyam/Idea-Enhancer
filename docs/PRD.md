# Product Requirements Document

## Product

**Idea Enhancer** is a local-first engineering project discovery tool for students. It helps a student compare a project idea with available project records and research evidence, then request a constrained, evidence-linked enhancement from Google Gemini.

This document describes the current v3 submission scope. It does not claim that every repository experiment or legacy page is part of the shipped application.

## Problem and intended user

Engineering students often choose a project before checking what related work already exists. They need a simple way to find comparable projects, papers, and repositories, understand what the evidence does and does not show, and identify practical ways to refine an idea.

The primary user is a student exploring a project idea on a personal computer. The application is a research assistant; it does not determine originality, academic suitability, or project completion.

## Product goals

1. Make keyword and semantic search against the local project collection available from one short workflow.
2. Provide an explicit Hybrid / Offline / Online choice without asking the student to choose individual providers.
3. Use external sources conditionally in Hybrid mode and show which sources responded.
4. Keep evidence separate from model-generated suggestions and make evidence references inspectable.
5. Keep model credentials on the server and make Gemini model fallback observable.
6. Preserve a lightweight, responsive interface with the existing day/sun and space/moon themes.

## Core user journey

1. **Idea:** The student describes the problem, intended users or environment, and any known methods or technologies.
2. **Research:** The app searches according to the selected mode and displays local matches, live matches, provider status, ranking signals, and source links.
3. **Enhance:** The student reviews selected evidence, chooses a configured Gemini model, and asks Gemini for overlap analysis and actionable suggestions.

The idea and selected evidence are held in browser session storage only to support navigation between steps. They are not stored as a server-side user history.

## Functional requirements

### FR-1: Idea intake and validation

- Accept a project idea of 10 to 2,000 characters.
- Give a concise prompt to add problem context, target users/environment, and a method or technology.
- Do not label an idea as original, complete, or innovative based only on text length or search results.

### FR-2: Local retrieval

- Search the configured canonical CSV using BM25 keyword retrieval and sentence-transformer vector retrieval.
- Fuse the ranked lists with Reciprocal Rank Fusion (RRF).
- Expose keyword rank, semantic rank, combined rank, and source metadata separately.
- Treat absent metadata as unknown rather than inventing values.

### FR-3: Online discovery

- Query OpenAlex, GitHub, Crossref, and arXiv through bounded backend requests.
- Normalize records while preserving provider identity and source links.
- Report provider errors, partial availability, degraded ranking, and empty success distinctly.
- Do not substitute local results for a failed online request.

### FR-4: Search modes and routing

- **Offline:** call only local search; no idea is sent to discovery providers.
- **Online:** call live research providers without first querying the local dataset.
- **Hybrid:** run local search first. Keep vague ideas local with a request for more detail. Skip online search when the strongest local match has both keyword/vector rank consensus and sufficient shared-term coverage; otherwise request live results.
- Keep the routing explanation visible to the student.

The Hybrid router is deterministic and interpretable. Its thresholds are heuristics, not a validated classifier or originality score.

### FR-5: Gemini enhancement

- Provide Gemini as the only supported LLM provider.
- Let the student select from the Gemini models configured by the server.
- Attempt configured models in order when the preferred model is unavailable or fails.
- Send the idea and selected research evidence to Gemini only after the student chooses the enhancement action.
- Require evidence-backed claims to cite submitted evidence IDs; general advice must be labelled separately.
- Show the model that answered and per-model requests, answers, and failures recorded by this app.

Usage counts are observational application counters, not Google quota balances or a guarantee of available quota.

### FR-6: User interface

- Ship the primary Idea, Research, and Enhance pages.
- Retain the Hybrid/Online/Offline control and sun/day, moon/space theme across pages.
- Use responsive layouts, readable contrast, accessible controls, and reduced-motion behavior.
- Keep individual provider configuration, API keys, and LLM-provider selection out of the browser UI.

## Non-functional requirements

- **Privacy:** Do not expose API keys in frontend assets. State clearly when Hybrid/Online discovery or Gemini enhancement sends content to an external provider.
- **Honesty:** Distinguish provider failure from empty results. Do not present RRF, semantic similarity, or local routing as a calibrated probability.
- **Reliability:** Return explicit API errors for unavailable search dependencies and invalid enhancement output.
- **Maintainability:** Keep retrieval, provider adapters, enhancement, API, and browser modules separated.
- **Performance:** Bound provider concurrency and request sizes; keep decorative motion lightweight and honor reduced-motion preferences.
- **Reproducibility:** Build the offline index from the canonical CSV and keep generated databases/indexes out of source control.

## Out of scope for this release

- Authentication, accounts, shared workspaces, cloud-synced search history, or analytics.
- Non-Gemini LLM providers, model comparison panels, or client-entered API keys.
- Automatic crawling of repository source code or full-text paper retrieval.
- Automatic dataset expansion from live search results.
- Cross-encoder reranking and automatic query expansion until the base workflow has a reviewed, human-labelled evaluation set.
- Any claim that the system can prove uniqueness, plagiarism, quality, or project completion.

Useful experiments and legacy source files may remain in the repository, but are not part of the primary production build unless explicitly wired into the core journey and tested.

## V2 feature disposition

| V2 work | v3 disposition |
|---|---|
| Vite build/dev proxy | Retained and narrowed to the three primary pages and active API routes |
| BM25 + vector search and RRF | Retained as the local search foundation |
| OpenAlex/GitHub research | Retained and extended with Crossref and arXiv |
| Dataset quality and human-labelled evaluation workflow | Retained as supporting documentation and tools; no benchmark quality claim is made |
| Reviewed provider-record import | Retained as an explicit, non-destructive curation tool; live results are never added automatically |
| Multiple LLM providers and model-comparison screens | Not shipped; the owner specified Gemini only |
| Account, API-key, and provider-settings screens | Not shipped; credentials stay server-side and search mode is selected in the header |
| Search-history screens and export controls | Not shipped in the core flow; they add UI and storage behavior not required for this release |
| WhatsApp sharing for results and enhancement | Reviewed but not shipped; it adds external sharing of user ideas and evidence outside the core workflow |
| Cross-encoder and automatic query expansion | Kept out of the active ranking path until a reviewed benchmark can show their benefit |

## Data and known constraints

- The active canonical dataset contains 1,998 records in `data/historical_projects.csv`.
- Structural validation and a successful search request do not establish relevance or source-level verification.
- Some institutional descriptions are marked as not independently verified; many records lack technology metadata. See [Dataset Readiness](DATASET_READINESS.md).
- Live search requires internet access and is subject to upstream availability and rate limits.
- Local semantic search and live dense ranking may require downloading the configured embedding model on first use.
- Gemini enhancement requires a valid server-side key and at least one model enabled for that key.

## Acceptance criteria

1. The Windows launcher starts the FastAPI API and Vite frontend from the project directory.
2. The production frontend build contains the three primary pages and their required JavaScript/CSS assets.
3. Offline mode calls local search and never calls `/live-search`.
4. Online mode calls `/live-search` without first calling `/search`.
5. Hybrid mode calls local search first and uses the returned routing metadata to decide whether to call live providers.
6. Search responses keep local/live evidence distinct and show source provenance and failure state.
7. Enhancement accepts only configured Gemini models and returns evidence references plus usage counts.
8. The backend test suite passes, and the frontend production build succeeds.

## Future evaluation

Before calibrating Hybrid thresholds, activating cross-encoder ranking, or claiming search-quality gains, create and review a fixed query/candidate relevance set. Compare BM25, vector, and fused results against human labels and document the evaluated dataset and limitations.
