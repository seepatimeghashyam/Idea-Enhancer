"""Semantic and vector retrieval implementation using ChromaDB and sentence-transformers."""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

# Backward-compatibility shim for Python < 3.10 where slots=True is unsupported in dataclasses
if sys.version_info < (3, 10):
    import dataclasses

    _orig_dataclass = dataclasses.dataclass

    def _compat_dataclass(*args: Any, **kwargs: Any) -> Any:
        kwargs.pop("slots", None)
        return _orig_dataclass(*args, **kwargs)

    dataclasses.dataclass = _compat_dataclass  # type: ignore[assignment]

from src.core.contracts import ProjectRecord, RetrievalHit, build_search_text

DEFAULT_MODEL_NAME = "BAAI/bge-small-en-v1.5"
DEFAULT_CHROMA_PATH = "./chroma_db"
logger = logging.getLogger(__name__)


def _load_environment() -> None:
    """Load optional local configuration without importing it at module load."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv()


class VectorRetrieverError(RuntimeError):
    """Base error for vector retriever failures."""


class DuplicateProjectIDError(ValueError):
    """Raised when duplicate project identifiers are supplied to the retriever."""


class VectorIndexUnavailableError(VectorRetrieverError):
    """Raised when the vector index or embedding model cannot be initialized or accessed."""


class VectorRetriever:
    """Semantic vector retriever using ChromaDB and BAAI/bge-small-en-v1.5 embeddings."""

    def __init__(
        self,
        records: Sequence[ProjectRecord],
        embedder: Any = None,
        chroma_client: Any = None,
        collection_name: str | None = None,
        persist_directory: str | Path | None = None,
        auto_build: bool = True,
    ) -> None:
        self._records_map: dict[str, ProjectRecord] = {}
        for r in records:
            if r.project_id in self._records_map:
                raise DuplicateProjectIDError(f"Duplicate project ID found: {r.project_id!r}")
            self._records_map[r.project_id] = r

        self._records = list(records)
        self._embedder = embedder
        self._chroma_client = chroma_client
        self._owns_chroma_client = chroma_client is None
        self._collection_name = collection_name or "idea_enhancer_vector_index"
        self._persist_directory = persist_directory
        self._collection: Any = None
        self._is_indexed = False

        if auto_build and self._records:
            self.build_index()

    def close(self) -> None:
        """Release an owned persistent client when the application shuts down."""
        client = self._chroma_client
        self._collection = None
        self._is_indexed = False
        if self._owns_chroma_client and client is not None:
            self._chroma_client = None
            close = getattr(client, "close", None)
            if callable(close):
                close()
                return
            system = getattr(client, "_system", None)
            stop = getattr(system, "stop", None)
            if callable(stop):
                stop()
                return
            raise RuntimeError("The persistent vector client does not expose a shutdown method.")

    def _get_embedder(self) -> Any:
        if self._embedder is not None:
            return self._embedder
        _load_environment()
        model_name = os.getenv("EMBEDDING_MODEL", DEFAULT_MODEL_NAME).strip() or DEFAULT_MODEL_NAME
        try:
            from src.embeddings import get_sentence_transformer

            self._embedder = get_sentence_transformer(model_name, "cpu")
            return self._embedder
        except Exception as err:
            raise VectorIndexUnavailableError(
                f"Failed to load sentence-transformers embedding model '{model_name}': {err}"
            ) from err

    def _get_client(self) -> Any:
        if self._chroma_client is not None:
            return self._chroma_client
        _load_environment()
        persist_path = self._persist_directory or os.getenv("CHROMA_DB_PATH", DEFAULT_CHROMA_PATH)
        try:
            import chromadb
            from chromadb.config import Settings

            self._chroma_client = chromadb.PersistentClient(
                path=str(persist_path),
                settings=Settings(anonymized_telemetry=False),
            )
            return self._chroma_client
        except Exception as err:
            raise VectorIndexUnavailableError(
                f"Failed to initialize ChromaDB persistent client at '{persist_path}': {err}"
            ) from err

    def _index_signature(self, texts: list[str]) -> tuple[str, str]:
        _load_environment()
        model_name = os.getenv("EMBEDDING_MODEL", DEFAULT_MODEL_NAME).strip() or DEFAULT_MODEL_NAME
        records = sorted(zip((record.project_id for record in self._records), texts))
        payload = json.dumps(
            {"model": model_name, "records": records},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return model_name, hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @staticmethod
    def _get_collection_name(collection: Any) -> str | None:
        return collection if isinstance(collection, str) else getattr(collection, "name", None)

    def build_index(self, force: bool = False) -> None:
        """Reuse an unchanged persisted collection, otherwise rebuild its vectors."""
        if not self._records:
            self._is_indexed = True
            return

        client = self._get_client()
        texts = [build_search_text(record) for record in self._records]
        ids = [record.project_id for record in self._records]
        model_name, signature = self._index_signature(texts)
        metadata = {
            "hnsw:space": "cosine",
            "dataset_sha256": signature,
            "embedding_model": model_name,
        }

        existing = None
        list_collections = getattr(client, "list_collections", None)
        if callable(list_collections):
            names = {
                name
                for name in (self._get_collection_name(item) for item in list_collections())
                if isinstance(name, str)
            }
            if self._collection_name in names:
                existing = client.get_collection(self._collection_name)
                existing_metadata = getattr(existing, "metadata", None) or {}
                if (
                    not force
                    and existing_metadata.get("dataset_sha256") == signature
                    and existing_metadata.get("embedding_model") == model_name
                ):
                    try:
                        existing_count = existing.count()
                    except Exception as err:
                        logger.warning(
                            "Could not validate persisted Chroma collection '%s'; rebuilding it: %s",
                            self._collection_name,
                            err,
                        )
                    else:
                        if existing_count == len(self._records):
                            self._collection = existing
                            self._is_indexed = True
                            logger.info("Reusing validated Chroma collection '%s'.", self._collection_name)
                            return

        embedder = self._get_embedder()

        try:
            if existing is not None:
                client.delete_collection(self._collection_name)
            self._collection = client.create_collection(
                name=self._collection_name,
                metadata=metadata,
            )
        except Exception as err:
            raise VectorIndexUnavailableError(
                f"Failed to create ChromaDB collection '{self._collection_name}': {err}"
            ) from err

        try:
            embeddings = self._encode_texts(embedder, texts)
            self._collection.add(
                ids=ids,
                embeddings=embeddings,
                documents=texts,
            )
            self._is_indexed = True
        except Exception as err:
            raise VectorIndexUnavailableError(f"Failed to index project records in ChromaDB: {err}") from err

    def rebuild_index(self, records: Sequence[ProjectRecord] | None = None) -> None:
        """Rebuild index with new or existing records, clearing stale entries."""
        if records is not None:
            new_map: dict[str, ProjectRecord] = {}
            for r in records:
                if r.project_id in new_map:
                    raise DuplicateProjectIDError(f"Duplicate project ID found: {r.project_id!r}")
                new_map[r.project_id] = r
            self._records_map = new_map
            self._records = list(records)
        self.build_index(force=True)

    def _encode_texts(self, embedder: Any, texts: list[str]) -> list[list[float]]:
        if hasattr(embedder, "encode"):
            raw = embedder.encode(texts)
            if hasattr(raw, "tolist"):
                return raw.tolist()
            return list(raw)
        if callable(embedder):
            raw = embedder(texts)
            if hasattr(raw, "tolist"):
                return raw.tolist()
            return list(raw)
        raise VectorIndexUnavailableError("Configured embedder has no encode method and is not callable.")

    def _encode_query(self, embedder: Any, query: str) -> list[float]:
        if hasattr(embedder, "encode"):
            raw = embedder.encode(query)
            if hasattr(raw, "tolist"):
                return raw.tolist()
            return list(raw)
        if callable(embedder):
            raw = embedder([query])
            if isinstance(raw, list) and raw and isinstance(raw[0], (list, tuple)):
                raw = raw[0]
            if hasattr(raw, "tolist"):
                return raw.tolist()
            return list(raw)
        raise VectorIndexUnavailableError("Configured embedder has no encode method and is not callable.")

    def search(self, query: str, top_k: int) -> list[RetrievalHit]:
        """Perform semantic retrieval and return at most top_k candidates ordered by 1-based rank."""
        trimmed_query = query.strip()
        if not trimmed_query or not self._records or top_k <= 0:
            return []

        if not self._is_indexed:
            self.build_index()

        if self._collection is None:
            return []

        embedder = self._get_embedder()
        try:
            query_vector = self._encode_query(embedder, trimmed_query)
            limit = min(top_k, len(self._records))
            results = self._collection.query(
                query_embeddings=[query_vector],
                n_results=limit,
                include=["distances"],
            )
        except Exception as err:
            raise VectorIndexUnavailableError(f"Query execution failed in vector search: {err}") from err

        raw_ids: list[str] = []
        if results and "ids" in results and results["ids"] and len(results["ids"]) > 0:
            raw_ids = results["ids"][0]
        raw_distances: list[Any] = []
        if results and "distances" in results and results["distances"] and len(results["distances"]) > 0:
            raw_distances = results["distances"][0]

        hits: list[RetrievalHit] = []
        seen_ids: set[str] = set()
        rank = 1
        for index, pid in enumerate(raw_ids):
            if pid in self._records_map and pid not in seen_ids:
                seen_ids.add(pid)
                distance = raw_distances[index] if index < len(raw_distances) else None
                similarity = (
                    1.0 - float(distance)
                    if isinstance(distance, (int, float))
                    and not isinstance(distance, bool)
                    and math.isfinite(distance)
                    else None
                )
                hits.append(RetrievalHit(project_id=pid, rank=rank, score=similarity))
                rank += 1
                if len(hits) >= top_k:
                    break

        return hits
