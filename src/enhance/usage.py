"""Persistent, per-day application usage counts for Gemini models."""

from __future__ import annotations

import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path


class GeminiUsageStore:
    def __init__(self, path: str | Path | None = None) -> None:
        configured_path = path or os.getenv("GEMINI_USAGE_DB", "data/gemini_usage.sqlite3")
        self.path = Path(configured_path)
        self._lock = threading.Lock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS gemini_model_usage (
                    model TEXT NOT NULL,
                    usage_date TEXT NOT NULL,
                    requests INTEGER NOT NULL DEFAULT 0,
                    answers INTEGER NOT NULL DEFAULT 0,
                    failures INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (model, usage_date)
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=5.0)
        connection.execute("PRAGMA busy_timeout = 5000")
        return connection

    @staticmethod
    def _today() -> str:
        return datetime.now(timezone.utc).date().isoformat()

    def _increment(self, model: str, column: str) -> None:
        if column not in {"requests", "answers", "failures"}:
            raise ValueError("Unsupported Gemini usage counter.")
        with self._lock, self._connect() as connection:
            connection.execute(
                f"""
                INSERT INTO gemini_model_usage (model, usage_date, {column})
                VALUES (?, ?, 1)
                ON CONFLICT(model, usage_date)
                DO UPDATE SET {column} = {column} + 1
                """,
                (model, self._today()),
            )

    def record_request(self, model: str) -> None:
        self._increment(model, "requests")

    def record_answer(self, model: str) -> None:
        self._increment(model, "answers")

    def record_failure(self, model: str) -> None:
        self._increment(model, "failures")

    def counts(self, models: tuple[str, ...]) -> dict[str, dict[str, int | str]]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                """
                SELECT model, requests, answers, failures
                FROM gemini_model_usage
                WHERE usage_date = ?
                """,
                (self._today(),),
            ).fetchall()
        existing = {
            model: {"requests": requests, "answers": answers, "failures": failures}
            for model, requests, answers, failures in rows
        }
        return {
            model: {
                "model": model,
                "requests": int(existing.get(model, {}).get("requests", 0)),
                "answers": int(existing.get(model, {}).get("answers", 0)),
                "failures": int(existing.get(model, {}).get("failures", 0)),
            }
            for model in models
        }
