"""Temporary CSV uploads and mentor-facing project lookup helpers."""

from __future__ import annotations

import csv
import datetime
import io
import re
import threading
import time
import uuid
from collections.abc import Mapping
from typing import Any


MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_CSV_ROWS = 10_000
MAX_COLUMNS = 100
UPLOAD_TTL_SECONDS = 8 * 60 * 60
MAX_RESULTS = 20

_sessions: dict[str, dict[str, Any]] = {}
_sessions_lock = threading.Lock()

_ALIASES = {
    "title": ("title", "projecttitle", "projectname", "project", "ideatitle"),
    "description": ("description", "abstract", "summary", "projectdescription", "problemstatement", "objective", "outcome"),
    "domain": ("domain", "area", "category", "field", "theme", "projecttheme"),
    "technology": ("technology", "technologies", "techstack", "tools", "platform"),
    "team": ("team", "teammembers", "members", "studentnames", "students", "teamname", "studentname"),
    "mentor": ("mentor", "mentorname", "guide", "guidename", "faculty", "facultymentor", "projectguide"),
}


class MentorCSVError(ValueError):
    """An uploaded mentor dataset is invalid or no longer available."""


def _key(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def _find_header(headers: list[str], field: str) -> str | None:
    normalized = { _key(header): header for header in headers }
    exact = next((normalized[name] for name in _ALIASES[field] if name in normalized), None)
    if exact:
        return exact
    for header in headers:
        key = _key(header)
        if field == "title" and ("title" in key or (key.startswith("project") and "name" in key)):
            return header
        if field == "team" and ("teammember" in key or "studentname" in key or "teamname" in key):
            return header
        if field == "mentor" and any(term in key for term in ("mentor", "projectguide", "facultyguide")):
            return header
        if field == "description" and any(term in key for term in ("description", "abstract", "problemstatement")):
            return header
        if field == "domain" and "theme" in key:
            return header
        if field == "technology" and any(term in key for term in ("technology", "techstack", "toolsused")):
            return header
    return None


def _people_headers(headers: list[str], field: str) -> list[str]:
    if field == "team":
        return [
            header for header in headers
            if any(part in _key(header) for part in ("team", "member", "student"))
            and not any(part in _key(header) for part in ("count", "usn", "studentid"))
        ]
    if field == "mentor":
        return [header for header in headers if any(part in _key(header) for part in ("mentor", "guide", "faculty"))]
    return []


def _clean_row(row: Mapping[str | None, str | None], headers: list[str]) -> dict[str, str]:
    return {header: (row.get(header) or "").strip() for header in headers}


def _expire_sessions() -> None:
    cutoff = time.monotonic() - UPLOAD_TTL_SECONDS
    for token, session in list(_sessions.items()):
        if session["created"] < cutoff:
            _sessions.pop(token, None)


def _cell_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    return str(value).strip()


def _records_from_rows(
    headers: list[str],
    values: list[list[Any]],
    *,
    skip_missing_titles: bool = False,
    first_data_row: int = 2,
    pad_short_rows: bool = False,
) -> dict[str, Any]:
    if not headers or any(not header for header in headers):
        raise MentorCSVError("The file needs a header row with a project-title column.")
    if len(headers) > MAX_COLUMNS:
        raise MentorCSVError(f"The file can contain at most {MAX_COLUMNS} columns.")
    if len(headers) != len(set(headers)):
        raise MentorCSVError("The file contains duplicate column names. Rename the duplicate headers and upload again.")
    aliases = {field: _find_header(headers, field) for field in _ALIASES}
    if not aliases["title"]:
        raise MentorCSVError("Could not find a project-title column. Use a header such as title, project_title, or project_name.")
    rows: list[dict[str, str]] = []
    skipped_missing_title = 0
    for row_number, values_row in enumerate(values, start=first_data_row):
        if len(values_row) > len(headers):
            extra_values = values_row[len(headers):]
            if any(_cell_text(value) for value in extra_values):
                raise MentorCSVError(f"Row {row_number} has values beyond the last header column.")
            values_row = values_row[:len(headers)]
        if len(values_row) < len(headers) and not pad_short_rows:
            raise MentorCSVError(f"Row {row_number} has a different number of columns than the header.")
        if pad_short_rows and len(values_row) < len(headers):
            values_row.extend([None] * (len(headers) - len(values_row)))
        clean = {header: _cell_text(value) for header, value in zip(headers, values_row)}
        if not any(clean.values()):
            continue
        if not clean[aliases["title"]]:
            if skip_missing_titles:
                skipped_missing_title += 1
                continue
            raise MentorCSVError(f"Row {row_number} has no project title.")
        if len(rows) >= MAX_CSV_ROWS:
            raise MentorCSVError(f"The file can contain at most {MAX_CSV_ROWS:,} project rows.")
        rows.append(clean)
    if not rows:
        raise MentorCSVError("The file has a header but no project rows.")

    token = uuid.uuid4().hex
    people = {field: _people_headers(headers, field) for field in ("team", "mentor")}
    with _sessions_lock:
        _expire_sessions()
        _sessions[token] = {
            "created": time.monotonic(), "headers": headers, "aliases": aliases,
            "people_fields": people, "rows": rows, "search_index": None,
        }
    found = [label for label in ("team", "mentor") if people[label]]
    return {
        "upload_id": token,
        "filename": "",
        "row_count": len(rows),
        "skipped_missing_title_count": skipped_missing_title,
        "headers": headers,
        "mapped_fields": {key: value for key, value in aliases.items() if value},
        "people_fields": people,
        "team_and_mentor_available": found,
        "preview": rows[:3],
        "expires_in_seconds": UPLOAD_TTL_SECONDS,
    }


def upload_spreadsheet(filename: str, content: bytes) -> dict[str, Any]:
    extension = filename.rsplit(".", 1)[-1].casefold() if "." in filename else ""
    if extension not in {"csv", "xlsx", "xls"}:
        raise MentorCSVError("Choose a CSV, XLSX, or XLS file to upload.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise MentorCSVError("The file must be 5 MB or smaller.")
    try:
        if extension == "csv":
            text = content.decode("utf-8-sig")
            all_rows = list(csv.reader(io.StringIO(text, newline=""), strict=True))
            header_index = next((i for i, row in enumerate(all_rows) if any(str(value).strip() for value in row)), None)
            if header_index is None:
                raise MentorCSVError("The CSV is empty.")
            result = _records_from_rows(
                [str(value).strip() for value in all_rows[header_index]],
                all_rows[header_index + 1:],
                first_data_row=header_index + 2,
            )
        elif extension == "xlsx":
            try:
                from openpyxl import load_workbook
            except ImportError as error:
                raise MentorCSVError("XLSX support is missing. Install the project requirements and restart the API.") from error
            workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            sheet = workbook.active
            if sheet.max_row and sheet.max_row > MAX_CSV_ROWS + 1:
                raise MentorCSVError(f"The worksheet can contain at most {MAX_CSV_ROWS:,} project rows.")
            if sheet.max_column and sheet.max_column > MAX_COLUMNS:
                raise MentorCSVError(f"The worksheet can contain at most {MAX_COLUMNS} columns.")
            iterator = iter(sheet.iter_rows(values_only=True))
            header_index = None
            first_row = None
            for index, row in enumerate(iterator):
                if any(_cell_text(value) for value in row):
                    header_index, first_row = index, row
                    break
            if first_row is None:
                raise MentorCSVError("The workbook’s first worksheet is empty.")
            headers = [_cell_text(value) for value in first_row]
            result = _records_from_rows(
                headers,
                [list(row) for row in iterator],
                skip_missing_titles=True,
                first_data_row=header_index + 2,
                pad_short_rows=True,
            )
            workbook.close()
        else:
            try:
                import xlrd
            except ImportError as error:
                raise MentorCSVError("XLS support is missing. Install the project requirements and restart the API.") from error
            workbook = xlrd.open_workbook(file_contents=content, on_demand=True)
            sheet = workbook.sheet_by_index(0)
            if sheet.nrows > MAX_CSV_ROWS + 1:
                raise MentorCSVError(f"The worksheet can contain at most {MAX_CSV_ROWS:,} project rows.")
            if sheet.ncols > MAX_COLUMNS:
                raise MentorCSVError(f"The worksheet can contain at most {MAX_COLUMNS} columns.")
            header_index = next((index for index in range(sheet.nrows) if any(_cell_text(value) for value in sheet.row_values(index))), None)
            if header_index is None:
                raise MentorCSVError("The workbook’s first worksheet is empty.")
            headers = [_cell_text(value) for value in sheet.row_values(header_index)]
            values = []
            for row_index in range(header_index + 1, sheet.nrows):
                converted = []
                for column_index, value in enumerate(sheet.row_values(row_index)):
                    if sheet.cell_type(row_index, column_index) == xlrd.XL_CELL_DATE:
                        value = xlrd.xldate.xldate_as_datetime(value, workbook.datemode)
                    converted.append(value)
                values.append(converted)
            result = _records_from_rows(
                headers,
                values,
                skip_missing_titles=True,
                first_data_row=header_index + 2,
                pad_short_rows=True,
            )
            workbook.release_resources()
    except MentorCSVError:
        raise
    except (csv.Error, UnicodeError) as error:
        raise MentorCSVError(f"Could not read this file: {error}") from error
    except Exception as error:
        raise MentorCSVError(f"Could not read this {extension.upper()} file. Check that it is a valid Excel workbook.") from error
    result["filename"] = filename[:180]
    return result


def upload_csv(filename: str, content: str) -> dict[str, Any]:
    """Backward-compatible helper for direct UTF-8 CSV callers."""
    return upload_spreadsheet(filename, content.encode("utf-8"))


def search_uploaded_detailed(upload_id: str, query: str, top_k: int) -> dict[str, Any]:
    with _sessions_lock:
        _expire_sessions()
        session = _sessions.get(upload_id)
    if session is None:
        raise MentorCSVError("This upload has expired or is unavailable. Upload the CSV again.")
    with _sessions_lock:
        index = session.get("search_index")
        if index is None:
            from src.uploaded_search import UploadedProjectSearch

            index = UploadedProjectSearch(session["rows"], session["aliases"], session["people_fields"])
            session["search_index"] = index
    return index.search(query, top_k)


def uploaded_rows(upload_id: str) -> tuple[list[dict[str, str]], dict[str, str | None], str]:
    """Return validated rows and mappings for a previewed upload."""
    with _sessions_lock:
        _expire_sessions()
        session = _sessions.get(upload_id)
    if session is None:
        raise MentorCSVError("This upload has expired or is unavailable. Upload the spreadsheet again.")
    return [dict(row) for row in session["rows"]], dict(session["aliases"]), str(session.get("filename") or "Import")


def search_uploaded(upload_id: str, query: str, top_k: int) -> list[dict[str, Any]]:
    """Backward-compatible convenience helper returning only matching rows."""
    return search_uploaded_detailed(upload_id, query, top_k)["matches"]


def remove_upload(upload_id: str) -> bool:
    with _sessions_lock:
        return _sessions.pop(upload_id, None) is not None

