"""Persistent local/demo workspace for mentor rosters, projects, and reviews."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import uuid
import threading
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any


DB_PATH = Path(os.getenv("MENTOR_WORKSPACE_DB", Path(__file__).resolve().parents[1] / "data" / "mentor_workspace.sqlite3"))
STATUSES = {"Needs review", "Discussing", "Accepted", "Revise"}
_search_lock = threading.RLock()
_search_index: Any = None
_search_revision: int | None = None


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize() -> None:
    with _connect() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, normalized_title TEXT NOT NULL,
                details_json TEXT NOT NULL, source_file TEXT NOT NULL,
                imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS projects_title_idx ON projects(normalized_title);
            CREATE TABLE IF NOT EXISTS students (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL DEFAULT '',
                department TEXT NOT NULL DEFAULT '', idea TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Needs review', notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE UNIQUE INDEX IF NOT EXISTS students_email_idx ON students(lower(email)) WHERE email <> '';
            CREATE TABLE IF NOT EXISTS reviews (
                id TEXT PRIMARY KEY, student_id TEXT NOT NULL REFERENCES students(id) ON DELETE CASCADE,
                idea TEXT NOT NULL, status TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
                evidence_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
        """)


def _norm(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.casefold()).strip()


def preview_import(rows: list[dict[str, str]], title_field: str) -> dict[str, Any]:
    initialize()
    with _connect() as db:
        existing = [row[0] for row in db.execute("SELECT normalized_title FROM projects")]
    exact = 0
    similar: list[dict[str, str]] = []
    seen = set(existing)
    for row in rows:
        title = row.get(title_field, "").strip()
        normalized = _norm(title)
        if normalized in seen:
            exact += 1
            continue
        closest = max(((SequenceMatcher(None, normalized, value).ratio(), value) for value in seen), default=(0.0, ""))
        if closest[0] >= 0.88:
            similar.append({"title": title, "similar_to": closest[1], "similarity": round(closest[0], 3)})
        seen.add(normalized)
    return {"row_count": len(rows), "exact_duplicates": exact, "possible_duplicates": similar}


def import_projects(rows: list[dict[str, str]], title_field: str, filename: str) -> dict[str, Any]:
    global _search_index, _search_revision
    initialize()
    inserted = skipped = 0
    with _connect() as db:
        existing = {row[0] for row in db.execute("SELECT normalized_title FROM projects")}
        for row in rows:
            title = row.get(title_field, "").strip()
            normalized = _norm(title)
            if not normalized or normalized in existing:
                skipped += 1
                continue
            db.execute("INSERT INTO projects(id,title,normalized_title,details_json,source_file) VALUES(?,?,?,?,?)",
                       (uuid.uuid4().hex, title, normalized, json.dumps(row, ensure_ascii=False), filename[:180]))
            existing.add(normalized)
            inserted += 1
        if inserted:
            _search_index = None
            _search_revision = None
    return {"imported_count": inserted, "skipped_exact_duplicates": skipped, "total_projects": project_count()}


def search_projects(query: str, top_k: int) -> dict[str, Any]:
    """Search the durable shared library with the existing hybrid cohort engine."""
    global _search_index, _search_revision
    from src.mentor_csv import _find_header, _people_headers
    from src.uploaded_search import UploadedProjectSearch

    projects = list_projects()
    source_rows = [project["details"] for project in projects]
    if not source_rows:
        return {"matches": [], "warnings": [], "ranking_mode": "not_run"}
    rows = []
    for source_row in source_rows:
        keys = list(source_row)
        row = dict(source_row)
        for field in ("title", "description", "domain", "technology", "team", "mentor"):
            found = _find_header(keys, field)
            row[field] = source_row.get(found, "") if found else ""
        rows.append(row)
    aliases = {field: field for field in ("title", "description", "domain", "technology", "team", "mentor")}
    people = {"team": ["team"], "mentor": ["mentor"]}
    revision = len(projects)
    with _search_lock:
        if _search_index is None or _search_revision != revision:
            _search_index = UploadedProjectSearch(rows, aliases, people)
            _search_revision = revision
        result = _search_index.search(query, top_k)
    ids_by_title = {_norm(project["title"]): project["project_id"] for project in projects}
    for match in result["matches"]:
        match["project_id"] = ids_by_title.get(_norm(str(match.get("title") or "")), match.get("project_id"))
        match["dataset"] = "shared college library"
    return result


def list_projects() -> list[dict[str, Any]]:
    initialize()
    with _connect() as db:
        records = db.execute("SELECT * FROM projects ORDER BY imported_at DESC, title COLLATE NOCASE").fetchall()
    output = []
    for record in records:
        details = json.loads(record["details_json"])
        output.append({"project_id": record["id"], "title": record["title"], "details": details,
                       "source_file": record["source_file"], "imported_at": record["imported_at"]})
    return output


def project_count() -> int:
    initialize()
    with _connect() as db:
        return int(db.execute("SELECT COUNT(*) FROM projects").fetchone()[0])


def list_students() -> list[dict[str, Any]]:
    initialize()
    with _connect() as db:
        return [dict(row) for row in db.execute("""
            SELECT s.*, (SELECT COUNT(*) FROM reviews r WHERE r.student_id=s.id) AS review_count
            FROM students s ORDER BY s.updated_at DESC, s.name COLLATE NOCASE
        """)]


def add_student(name: str, email: str = "", department: str = "", idea: str = "") -> dict[str, Any]:
    initialize()
    if not name.strip():
        raise ValueError("Student name is required.")
    student_id = uuid.uuid4().hex
    try:
        with _connect() as db:
            db.execute("INSERT INTO students(id,name,email,department,idea) VALUES(?,?,?,?,?)",
                       (student_id, name.strip()[:160], email.strip()[:200], department.strip()[:120], idea.strip()[:2000]))
    except sqlite3.IntegrityError as error:
        raise ValueError("A student with this email is already in the roster.") from error
    return next(student for student in list_students() if student["id"] == student_id)


def save_review(student_id: str, idea: str, status: str, notes: str, evidence: list[dict[str, Any]]) -> dict[str, Any]:
    initialize()
    if status not in STATUSES:
        raise ValueError("Choose a valid review status.")
    review_id = uuid.uuid4().hex
    with _connect() as db:
        if not db.execute("SELECT 1 FROM students WHERE id=?", (student_id,)).fetchone():
            raise KeyError("Student was not found.")
        db.execute("UPDATE students SET idea=?, status=?, notes=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                   (idea.strip()[:2000], status, notes.strip()[:5000], student_id))
        db.execute("INSERT INTO reviews(id,student_id,idea,status,notes,evidence_json) VALUES(?,?,?,?,?,?)",
                   (review_id, student_id, idea.strip()[:2000], status, notes.strip()[:5000], json.dumps(evidence[:20], ensure_ascii=False)))
    return get_review(review_id)


def get_review(review_id: str) -> dict[str, Any] | None:
    initialize()
    with _connect() as db:
        row = db.execute("SELECT * FROM reviews WHERE id=?", (review_id,)).fetchone()
    if not row:
        return None
    record = dict(row)
    record["evidence"] = json.loads(record.pop("evidence_json"))
    return record


def reviews_for_student(student_id: str) -> list[dict[str, Any]]:
    initialize()
    with _connect() as db:
        ids = [row[0] for row in db.execute("SELECT id FROM reviews WHERE student_id=? ORDER BY updated_at DESC", (student_id,))]
    return [get_review(review_id) for review_id in ids]
