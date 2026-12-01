# Idea Enhancer API Contract

The frontend talks to the local FastAPI service through the Vite development proxy. The public API in this release consists of liveness, local search, live search, and Gemini enhancement routes.

## Conventions

- Requests and responses use JSON.
- Error responses use:

```json
{
  "status": "error",
  "error_code": "ERROR_CODE",
  "message": "A user-safe explanation.",
  "details": null
}
```

- Search ideas are trimmed and must contain 10–2,000 characters.
- `top_k` defaults to 5 and is bounded to 1–20 for search routes.
- RRF scores and semantic similarity values are ranking signals, not percentages or probabilities.

## `GET /health`

Returns `200 {"status":"ok"}` when the API process is serving requests. This is a liveness check only; it does not prove that the local index, embedding model, Gemini, or external providers are available.

## `POST /search`

Searches the canonical local CSV using BM25 and vector retrieval, then fuses the results with Reciprocal Rank Fusion.

### Request

```json
{
  "idea": "A low-cost wearable that detects heat stress in outdoor workers",
  "top_k": 5
}
```

`idea` is required. `top_k` is optional; out-of-range integer values are clamped and reported in `warnings`. Invalid body shapes return HTTP 422.

### Success response

```json
{
  "status": "success",
  "query": "A low-cost wearable that detects heat stress in outdoor workers",
  "result_count": 1,
  "matches": [
    {
      "project_id": "record-id",
      "title": "Example record title",
      "description_excerpt": "Record description",
      "source_type": "institutional_project",
      "source_url": null,
      "year": null,
      "domain": null,
      "technologies": null,
      "rank": 1,
      "bm25_rank": 1,
      "vector_rank": 2,
      "rrf_score": 0.032,
      "bm25_score": null,
      "vector_similarity": null,
      "shared_elements": ["wearable", "heat"],
      "verification_status": "checked"
    }
  ],
  "message": null,
  "warnings": [],
  "idea_assessment": {
    "word_count": 11,
    "content_term_count": 6,
    "specificity": "sufficient",
    "suggestion": null
  },
  "routing": {
    "search_online": true,
    "reason": "no_local_match",
    "local_confidence": "weak"
  }
}
```

The record values above are illustrative. `bm25_score` and `vector_similarity` can be `null`; they are not normalized to the same scale. The router returns `search_online`, a reason, and a coarse local-confidence label. This metadata guides Hybrid mode but does not measure originality.

If there are no returned records, the route still returns HTTP 200 with an empty `matches` array and a message that no records were returned from the current search. This is not a claim that similar work does not exist.

## `POST /live-search`

Queries OpenAlex, GitHub, Crossref, and arXiv concurrently, then ranks a bounded set of normalized candidates. It never substitutes the local CSV for unavailable providers.

### Request

Uses the same request shape and bounds as `POST /search`.

### Success response

The response contains `status`, `search_state`, `query`, `result_count`, `matches`, `message`, `providers`, `ranking_mode`, `warnings`, and `recurring_evidence`.

- `search_state` distinguishes `complete`, `partial`, `degraded`, and `no_candidates`.
- Each `providers` entry reports its state, candidate count, and any safe error details.
- `ranking_mode` indicates whether hybrid BM25/dense ranking ran, BM25-only fallback was used, or ranking was not run.
- Each match keeps provider identity, source URL, available metadata, provider discovery rank, BM25/dense/fused ranks, and text-derived evidence separate.
- `semantic_similarity` and `rrf_score` are raw ranking signals, not probabilities.

If all configured providers are unavailable, the route returns HTTP 503 with `error_code: "LIVE_SEARCH_UNAVAILABLE"` and provider states in `details`. A provider that successfully returns no records is reported as an empty result rather than an outage.

## `GET /enhance/models`

Returns the Gemini model IDs configured on the server and app-observed per-model counters for the current UTC day:

```json
{
  "provider": "gemini",
  "models": ["gemini-3.8-flash", "gemini-3.5-flash-lite"],
  "usage_date": "UTC",
  "usage_counts": {
    "gemini-3.8-flash": {
      "model": "gemini-3.8-flash",
      "requests": 2,
      "answers": 1,
      "failures": 1
    }
  },
  "usage_note": "Counts are requests observed by this app, not remaining Google quota."
}
```

Counters are stored locally in an ignored SQLite file. They are informational and do not expose or estimate Google's remaining quota.

## `POST /enhance`

Requests evidence-grounded analysis from the configured Gemini provider. The frontend calls this route only after the student chooses the enhancement action.

### Request

```json
{
  "idea": "A low-cost wearable that detects heat stress in outdoor workers",
  "model": "gemini-3.8-flash",
  "evidence": [
    {
      "id": "local:record-id",
      "title": "Related project title",
      "description": "Relevant source description",
      "url": "https://example.org/source",
      "source": "Local collection",
      "rank": 1
    }
  ]
}
```

`evidence` is optional and limited to 20 items. Each item requires a unique `id`, title, source, and positive rank; descriptions are bounded and links, when present, must use HTTPS. `model` is optional but must be configured by the server.

### Success response

Returns `status`, `idea`, `scope`, `coverage`, `overlap_summary`, five dimension facets, recommendations, the submitted evidence, warnings, `model_used`, and updated `usage_counts`.

Evidence-backed facet or recommendation claims include evidence IDs from the request. General advice is labelled `general_advice` and must not cite evidence IDs.

### Errors

| HTTP | `error_code` | Meaning |
|---|---|---|
| 422 | `VALIDATION_ERROR` | Invalid request or evidence |
| 422 | `INVALID_MODEL` | Requested model is not configured by the server |
| 503 | `GEMINI_CONFIGURATION_ERROR` | Missing or invalid Gemini configuration |
| 503 | `GEMINI_UNAVAILABLE` | Configured models could not complete the request |
| 502 | `GEMINI_INVALID_OUTPUT` | Model output did not meet the response contract |
| 500 | `ENHANCEMENT_FAILED` | Unexpected server-side failure |

## Browser mode behavior

Hybrid, Offline, and Online are frontend preferences; the frontend chooses between `/search` and `/live-search`:

| Mode | Request sequence |
|---|---|
| Offline | `/search` only |
| Online | `/live-search` only |
| Hybrid | `/search`, then `/live-search` only when `routing.search_online` is true |

Gemini enhancement is a separate, explicit action. Choosing Offline prevents calls to discovery providers; it does not prevent the student from later submitting the idea and selected evidence to Gemini for enhancement.
