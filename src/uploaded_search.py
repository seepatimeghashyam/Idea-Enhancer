"""Hybrid BM25 + in-memory semantic search for temporary uploaded cohorts."""

from __future__ import annotations

import logging
import math
import os
import re
import threading
from collections.abc import Mapping, Sequence
from typing import Any

from src.core.bm25_retriever import BM25Retriever
from src.core.contracts import ProjectRecord, RetrievalHit
from src.core.engine import CoreSearchEngine

logger = logging.getLogger(__name__)
_WORD = re.compile(r"[a-z0-9]+", re.IGNORECASE)
_GENERIC_QUERY_TERMS = frozenset(
    "a an and application are as at based be by create develop design for from has have in into is it "
    "its of on or project smart solution system the this to use used using with".split()
)
# BGE scores on this cohort put obvious false matches around 0.60–0.71 while
# exact topic matches were above 0.86; keep vector-only results above this floor.
DEFAULT_MIN_SEMANTIC_SIMILARITY = 0.75
MAX_EMBEDDING_TEXT_CHARS = 8000
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "


def _tokens(text: str) -> list[str]:
    return [token.casefold() for token in _WORD.findall(text or "") if len(token) > 1 and not token.isdigit()]


def _specific_terms(query: str) -> list[str]:
    return list(dict.fromkeys(token for token in _tokens(query) if token not in _GENERIC_QUERY_TERMS))


def _minimum_concept_matches(term_count: int) -> int:
    if term_count <= 3:
        return term_count
    return max(2, math.ceil(term_count * 0.7))


class _RelevantBM25Retriever:
    """Use Core Search BM25 but suppress hits supported only by generic overlap."""

    def __init__(self, retriever: BM25Retriever, records: Sequence[ProjectRecord], rows: Mapping[str, Mapping[str, str]], aliases: Mapping[str, str | None]) -> None:
        self._retriever = retriever
        self._records = {record.project_id: record for record in records}
        self._rows = rows
        self._aliases = aliases

    def search(self, query: str, top_k: int) -> list[RetrievalHit]:
        terms = _specific_terms(query)
        if not terms:
            return []
        hits = self._retriever.search(" ".join(terms), max(1, len(self._records)))
        minimum = _minimum_concept_matches(len(terms))
        selected: list[RetrievalHit] = []
        for hit in hits:
            row = self._rows[hit.project_id]
            searchable = " ".join(
                row.get(self._aliases[field] or "", "")
                for field in ("title", "description", "domain", "technology")
            )
            present = set(_tokens(searchable))
            if sum(term in present for term in terms) >= minimum:
                selected.append(RetrievalHit(project_id=hit.project_id, rank=len(selected) + 1))
                if len(selected) >= top_k:
                    break
        return selected


class _InMemoryVectorRetriever:
    """Lazily embed an upload once, then rank queries with cosine similarity."""

    def __init__(self, records: Sequence[ProjectRecord]) -> None:
        self._records = list(records)
        self._matrix = None
        self._model = None
        self._numpy = None
        self._lock = threading.RLock()
        self._last_scores: dict[str, float] = {}
        try:
            from dotenv import load_dotenv

            load_dotenv()
        except ImportError:
            pass
        try:
            self._min_similarity = float(os.getenv("MENTOR_VECTOR_MIN_SIMILARITY", str(DEFAULT_MIN_SEMANTIC_SIMILARITY)))
        except ValueError:
            self._min_similarity = DEFAULT_MIN_SEMANTIC_SIMILARITY
        if not -1.0 <= self._min_similarity <= 1.0:
            self._min_similarity = DEFAULT_MIN_SEMANTIC_SIMILARITY

    @property
    def last_scores(self) -> dict[str, float]:
        return dict(self._last_scores)

    def _load_model(self) -> None:
        if self._model is not None:
            return
        try:
            from dotenv import load_dotenv

            load_dotenv()
        except ImportError:
            pass
        model_name = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5").strip() or "BAAI/bge-small-en-v1.5"
        from src.embeddings import get_sentence_transformer

        import numpy as np

        self._model = get_sentence_transformer(model_name, "cpu")
        self._numpy = np

    def _ensure_matrix(self) -> None:
        if self._matrix is not None:
            return
        self._load_model()
        texts = [
            " ".join((record.title, record.title, record.abstract or "", record.tech_stack or "", record.domain or ""))[:MAX_EMBEDDING_TEXT_CHARS]
            for record in self._records
        ]
        vectors = self._model.encode(
            texts,
            batch_size=32,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        matrix = self._numpy.asarray(vectors, dtype=self._numpy.float32)
        if matrix.ndim != 2 or matrix.shape[0] != len(self._records) or matrix.shape[1] < 1:
            raise RuntimeError("The semantic encoder returned an unexpected project-vector shape.")
        self._matrix = matrix

    def search(self, query: str, top_k: int) -> list[RetrievalHit]:
        if not _specific_terms(query):
            self._last_scores = {}
            return []
        with self._lock:
            self._ensure_matrix()
            query_vector = self._model.encode(
                [QUERY_INSTRUCTION + query.strip()],
                normalize_embeddings=True,
                show_progress_bar=False,
                convert_to_numpy=True,
            )
            query_vector = self._numpy.asarray(query_vector, dtype=self._numpy.float32)
            if query_vector.ndim != 2 or query_vector.shape[0] != 1 or query_vector.shape[1] != self._matrix.shape[1]:
                raise RuntimeError("The semantic encoder returned an unexpected query-vector shape.")
            similarities = self._matrix @ query_vector[0]
            ranked = sorted(
                (
                    (record.project_id, float(similarities[index]))
                    for index, record in enumerate(self._records)
                    if math.isfinite(float(similarities[index])) and float(similarities[index]) >= self._min_similarity
                ),
                key=lambda pair: (-pair[1], pair[0]),
            )[:top_k]
            self._last_scores = dict(ranked)
            return [RetrievalHit(project_id=project_id, rank=rank) for rank, (project_id, _score) in enumerate(ranked, 1)]


class UploadedProjectSearch:
    """One uploaded cohort indexed for Core Search's BM25 + semantic RRF flow."""

    def __init__(
        self,
        rows: Sequence[Mapping[str, str]],
        aliases: Mapping[str, str | None],
        people_fields: Mapping[str, Sequence[str]] | None = None,
    ) -> None:
        self._rows = {f"csv-row-{index + 1}": row for index, row in enumerate(rows)}
        self._aliases = dict(aliases)
        self._people = {key: list(values) for key, values in (people_fields or {}).items()}
        title_key = aliases["title"]
        if not title_key:
            raise ValueError("Uploaded projects need a title column.")
        self._records = [
            ProjectRecord(
                project_id=project_id,
                title=row.get(title_key, ""),
                abstract=row.get(aliases.get("description") or "", ""),
                tech_stack=row.get(aliases.get("technology") or "", "") or None,
                domain=row.get(aliases.get("domain") or "", "") or None,
                source_type="uploaded_el_project",
                source_url=None,
                year=None,
            )
            for project_id, row in self._rows.items()
        ]
        self._bm25 = _RelevantBM25Retriever(BM25Retriever(self._records), self._records, self._rows, self._aliases)
        self._vector = _InMemoryVectorRetriever(self._records)
        self._hybrid_engine = CoreSearchEngine(self._records, self._bm25, self._vector)
        self._bm25_engine = CoreSearchEngine(self._records, self._bm25)
        self._search_lock = threading.RLock()
        self._semantic_error: str | None = None

    def search(self, query: str, top_k: int) -> dict[str, Any]:
        if not _specific_terms(query):
            return {"matches": [], "ranking_mode": "not_run", "warnings": []}

        with self._search_lock:
            ranking_mode = "hybrid_rrf"
            warnings: list[str] = []
            if self._semantic_error is None:
                try:
                    ranked = self._hybrid_engine.search(query, top_k)
                    vector_scores = self._vector.last_scores
                except Exception as error:
                    self._semantic_error = type(error).__name__
                    logger.warning("Uploaded cohort semantic ranking unavailable (%s). Using BM25 only.", self._semantic_error)
                    ranked = self._bm25_engine.search(query, top_k)
                    vector_scores = {}
                    ranking_mode = "bm25_only"
                    warnings.append("Semantic ranking is unavailable for this search; results use BM25 keyword ranking only.")
            else:
                ranked = self._bm25_engine.search(query, top_k)
                vector_scores = {}
                ranking_mode = "bm25_only"
                warnings.append("Semantic ranking is unavailable for this search; results use BM25 keyword ranking only.")

            matches = []
            for match in ranked:
                project_id = match.project.project_id
                row = dict(self._rows[project_id])
                has_bm25 = match.bm25_rank is not None
                has_vector = ranking_mode == "hybrid_rrf" and match.vector_rank is not None and match.vector_rank > 0
                if has_bm25 and has_vector:
                    match_basis = "BM25 and semantic vector rankings fused with RRF"
                elif has_vector:
                    match_basis = "semantic vector ranking fused with RRF"
                else:
                    match_basis = "BM25 keyword ranking"
                matches.append({
                    "project_id": next((value for key, value in row.items() if re.sub(r"[^a-z0-9]", "", key.casefold()) in {"projectid", "id"} and value), project_id),
                    "title": match.project.title,
                    "source_type": match.project.source_type,
                    "rank": match.rank,
                    "ranking_mode": ranking_mode,
                    "bm25_rank": match.bm25_rank,
                    "vector_rank": match.vector_rank if has_vector else None,
                    "rrf_score": match.rrf_score if ranking_mode == "hybrid_rrf" else None,
                    "semantic_similarity": vector_scores.get(project_id),
                    "shared_elements": list(match.shared_elements),
                    "match_basis": match_basis,
                    "team_members": [row[field] for field in self._people_fields("team") if row.get(field)],
                    "mentors": [row[field] for field in self._people_fields("mentor") if row.get(field)],
                    "project_details": row,
                })
            return {"matches": matches, "ranking_mode": ranking_mode, "warnings": warnings}

    def _people_fields(self, kind: str) -> list[str]:
        return self._people.get(kind, [])
