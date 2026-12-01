"""Merge explicitly reviewed provider records into a separate canonical CSV."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.dataset_loader import CANONICAL_DATASET_PATH, CANONICAL_COLUMNS, load_project_records


ALLOWED_PROVIDERS = frozenset({"openalex", "github", "crossref", "arxiv"})
APPROVED_VALUES = frozenset({"approved", "yes", "true"})
OUTPUT_COLUMNS = list(CANONICAL_COLUMNS)


def _approved(value: Any) -> bool:
    return value is True or (isinstance(value, str) and value.strip().casefold() in APPROVED_VALUES)


def _safe_source_url(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("Approved provider records need an HTTPS source_url.")
    parsed = urlsplit(value.strip())
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Approved provider records need a valid HTTPS source_url.")
    return value.strip()


def _year(record: dict[str, Any]) -> int | None:
    value = record.get("publication_year") or record.get("year")
    if isinstance(value, int) and not isinstance(value, bool) and 1000 <= value <= 9999:
        return value
    pushed = record.get("repository_pushed_at")
    if isinstance(pushed, str) and re.match(r"^\d{4}", pushed):
        year = int(pushed[:4])
        if 1000 <= year <= 9999:
            return year
    return None


def merge_reviewed_records(
    base_records: list[Any],
    candidates: list[dict[str, Any]],
) -> list[dict[str, str | int | None]]:
    """Return canonical rows; unapproved live results are never copied."""
    rows: list[dict[str, str | int | None]] = [
        {
            "project_id": record.project_id,
            "title": record.title,
            "abstract": record.abstract,
            "tech_stack": record.tech_stack,
            "domain": record.domain,
            "source_type": record.source_type,
            "source_url": record.source_url,
            "year": record.year,
        }
        for record in base_records
    ]
    seen_ids = {str(row["project_id"]) for row in rows}

    for index, candidate in enumerate(candidates, start=1):
        if not isinstance(candidate, dict):
            raise ValueError(f"Candidate {index} must be a JSON object.")
        if not _approved(candidate.get("review_status")):
            continue
        raw_provider = candidate.get("source_provider")
        provider = raw_provider.strip().casefold() if isinstance(raw_provider, str) else ""
        if provider not in ALLOWED_PROVIDERS:
            raise ValueError(f"Approved candidate {index} has an unsupported source_provider.")
        raw_provider_id = candidate.get("provider_id")
        raw_title = candidate.get("title")
        raw_abstract = candidate.get("description")
        raw_candidate_type = candidate.get("candidate_type")
        provider_id = raw_provider_id.strip() if isinstance(raw_provider_id, str) else ""
        title = raw_title.strip() if isinstance(raw_title, str) else ""
        abstract = raw_abstract.strip() if isinstance(raw_abstract, str) else ""
        candidate_type = raw_candidate_type.strip().casefold() if isinstance(raw_candidate_type, str) else ""
        if not provider_id or not title or not abstract:
            raise ValueError(
                f"Approved candidate {index} needs provider_id, title, and a source-provided description."
            )
        if candidate_type not in {"paper", "repository"}:
            raise ValueError(f"Approved candidate {index} has an unsupported candidate_type.")
        source_url = _safe_source_url(candidate.get("source_url"))

        stable_key = f"{provider}:{provider_id}"
        project_id = "provider_" + hashlib.sha256(stable_key.encode("utf-8")).hexdigest()[:20]
        if project_id in seen_ids:
            raise ValueError(f"Approved candidate {index} duplicates an existing provider record.")
        seen_ids.add(project_id)
        topics = candidate.get("topics")
        domain = ", ".join(item.strip() for item in topics if isinstance(item, str) and item.strip()) if isinstance(topics, list) else None
        language = candidate.get("programming_language")
        rows.append({
            "project_id": project_id,
            "title": title,
            "abstract": abstract,
            "tech_stack": language.strip() if isinstance(language, str) and language.strip() else None,
            "domain": domain or None,
            "source_type": f"{provider}_{candidate_type}",
            "source_url": source_url,
            "year": _year(candidate),
        })
    return rows


def import_reviewed_snapshot(input_path: Path, output_path: Path, base_path: Path) -> int:
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {output_path}")
    with input_path.open("r", encoding="utf-8") as source:
        payload = json.load(source)
    if not isinstance(payload, list):
        raise ValueError("The provider review snapshot must be a JSON list.")

    base_records = load_project_records(base_path)
    rows = merge_reviewed_records(base_records, payload)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            suffix=".csv",
            prefix="reviewed-provider-",
            dir=output_path.parent,
            delete=False,
        ) as destination:
            temporary_path = Path(destination.name)
            writer = csv.DictWriter(destination, fieldnames=OUTPUT_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        load_project_records(temporary_path)
        temporary_path.replace(output_path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()
    return len(rows) - len(base_records)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="JSON provider results with review_status set to approved")
    parser.add_argument(
        "--base",
        type=Path,
        default=CANONICAL_DATASET_PATH,
        help="Existing canonical CSV to preserve (default: data/historical_projects.csv)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/historical_projects_reviewed.csv"),
        help="New reviewed CSV path; existing files are never overwritten",
    )
    args = parser.parse_args()
    added = import_reviewed_snapshot(args.input, args.output, args.base)
    print(f"Wrote {args.output} with {added} approved provider records added.")
    print("Review the CSV, then set IDEA_ENHANCER_DATASET to its path to use it.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
