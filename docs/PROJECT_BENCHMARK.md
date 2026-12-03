# Idea Enhancer project benchmark

**Run date:** 2026-12-03  
**Branch and revision:** `main`, `80ec260`  
**Environment:** macOS 26.6.2, Apple Silicon, Python 3.12.16, Node 26.0.0

## Summary

The local BM25 search path is fast on the current 1,998-record dataset: warm searches took about 0.7–1.1 ms on average for result limits of 5–20. The production build and backend test suite pass. Search relevance is **not benchmarked yet**: the saved 15-query candidate pool has 563 candidates, but none has a human relevance grade. No performance or quality comparison against another product is claimed.

## Local search latency

This measures `CoreSearchEngine` with BM25 and its evidence extraction, with vector retrieval disabled, matching the default local configuration. Dataset loading and BM25 index creation were measured separately. One warm-up search was excluded. For each result limit, 15 representative queries were each run 10 times (150 measured searches per limit).

| Result limit | Average | Median (p50) | p95 | Maximum |
|---:|---:|---:|---:|---:|
| 5 | 0.76 ms | 0.73 ms | 1.15 ms | 1.76 ms |
| 10 | 0.81 ms | 0.79 ms | 1.24 ms | 1.45 ms |
| 20 | 1.13 ms | 0.97 ms | 2.56 ms | 4.46 ms |

Dataset read: **8.06 ms**. BM25 index construction: **29.68 ms**. Combined engine initialization: **37.75 ms**. These are in-process retrieval measurements; they exclude Python process startup, FastAPI/HTTP overhead, browser rendering, vector model initialization, and all network calls.

## Reliability and build checks

| Check | Result |
|---|---|
| Backend test suite | **239 passed**, 159 warnings, 2.40 s |
| Vite production build | **Passed**, 115 ms |
| Canonical dataset validation | **1,998 records; 0 blocking errors; 1,819 review warnings** |

The dataset validator's warnings are data-review issues and should not be represented as 1,819 runtime failures. The dependency/test warnings should be reviewed separately before a production deployment.

## Search-quality benchmark status

The repository contains 15 saved query pools and an annotation sheet with 563 candidate rows. **0 rows are graded.** Consequently there is no defensible Precision@5, Recall@10, MRR@10, nDCG@10, or measured ranking improvement to report.

The next valid comparison is to have reviewers label each candidate from 0 (irrelevant) to 3 (highly relevant), with short rationales and confidence, then compare ranking methods on those same frozen candidate pools. Compare the current BM25 baseline with any enabled vector/hybrid configuration. Report per-query and aggregate metrics; keep reviewer labels separate from AI-generated suggestions. The existing label template is `data/benchmark/annotation_sheet.csv`.

## External-service scope

Live OpenAlex/GitHub latency and Gemini enhancement latency were not measured in this run. They depend on network, provider rate limits, model availability, and API configuration. Measure them separately over repeated requests, reporting provider/model, success and failure counts, and p50/p95; do not mix those timings with local retrieval latency. No competitor-product comparison was performed because a fair test requires the same frozen queries, candidate corpus, and relevance labels.

## Reproduction

```bash
.venv/bin/python -m pytest tests -q
npm run build
.venv/bin/python scripts/validate_dataset.py data/historical_projects.csv
```

The local latency measurements above were taken in-process on the environment listed at the top; they are not end-to-end browser/API timings.
