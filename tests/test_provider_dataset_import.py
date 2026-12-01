import json
from pathlib import Path

import pytest

from scripts.import_reviewed_provider_records import import_reviewed_snapshot
from src.core.dataset_loader import load_project_records


FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_core_projects.csv"


def test_import_adds_only_explicitly_reviewed_provider_records(tmp_path):
    source = tmp_path / "snapshot.json"
    source.write_text(json.dumps([
        {
            "review_status": "approved",
            "source_provider": "crossref",
            "provider_id": "10.1000/test-only",
            "candidate_type": "paper",
            "title": "Synthetic approved project paper",
            "description": "A source-provided test abstract.",
            "source_url": "https://doi.org/10.1000/test-only",
            "publication_year": 2024,
            "topics": ["robotics"],
        },
        {
            "review_status": "pending",
            "source_provider": "github",
            "provider_id": "test-only-pending",
            "candidate_type": "repository",
            "title": "Synthetic pending repository",
            "description": "Not approved for the local collection.",
            "source_url": "https://github.com/test-only/pending",
        },
    ]), encoding="utf-8")
    output = tmp_path / "reviewed.csv"

    added = import_reviewed_snapshot(source, output, FIXTURE)

    records = load_project_records(output)
    assert added == 1
    assert len(records) == len(load_project_records(FIXTURE)) + 1
    imported = records[-1]
    assert imported.source_type == "crossref_paper"
    assert imported.year == 2024
    assert imported.source_url == "https://doi.org/10.1000/test-only"


def test_import_rejects_approved_records_without_source_description_or_https_link(tmp_path):
    source = tmp_path / "snapshot.json"
    source.write_text(json.dumps([{
        "review_status": "approved",
        "source_provider": "openalex",
        "provider_id": "W-test-only",
        "candidate_type": "paper",
        "title": "Synthetic paper without an abstract",
        "description": "",
        "source_url": "http://example.invalid/paper",
    }]), encoding="utf-8")
    output = tmp_path / "reviewed.csv"

    with pytest.raises(ValueError, match="source-provided description"):
        import_reviewed_snapshot(source, output, FIXTURE)

    assert not output.exists()
