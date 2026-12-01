from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from src.enhance.contracts import EnhanceResponse
from src.enhance.provider import DEFAULT_MODEL_CHAIN
from src.enhance.usage import GeminiUsageStore
from src.main import create_app
from tests.mock_core_search import MockCoreSearchGateway


class FakeEnhanceService:
    async def enhance_evidence(self, request: Any) -> EnhanceResponse:
        return EnhanceResponse(
            status="success",
            idea=request.idea,
            scope="local",
            coverage="Curated local collection",
            overlap_summary="The submitted evidence suggests partial overlap.",
            facets={},
            recommendations=[],
            evidence=[item.model_dump() for item in request.evidence],
            warnings=[],
        )


def test_model_list_returns_app_observed_usage_counts(tmp_path: Any) -> None:
    usage = GeminiUsageStore(tmp_path / "usage.sqlite3")
    usage.record_request(DEFAULT_MODEL_CHAIN[0])
    client = TestClient(create_app(
        MockCoreSearchGateway(),
        enhance_service=FakeEnhanceService(),
        usage_store=usage,
    ))

    response = client.get("/enhance/models")

    assert response.status_code == 200
    payload = response.json()
    assert payload["provider"] == "gemini"
    assert payload["usage_date"] == "UTC"
    assert payload["usage_counts"][DEFAULT_MODEL_CHAIN[0]]["requests"] == 1
    assert "not remaining Google quota" in payload["usage_note"]


def test_enhance_rejects_models_not_configured_by_server(tmp_path: Any) -> None:
    client = TestClient(create_app(
        MockCoreSearchGateway(),
        enhance_service=FakeEnhanceService(),
        usage_store=GeminiUsageStore(tmp_path / "usage.sqlite3"),
    ))

    response = client.post(
        "/enhance",
        json={"idea": "A sufficiently detailed project idea", "model": "unconfigured-model", "evidence": []},
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == "INVALID_MODEL"


def test_missing_gemini_key_returns_a_clear_configuration_error(tmp_path: Any, monkeypatch: Any) -> None:
    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setenv("GEMINI_API_KEY", "")
    client = TestClient(create_app(
        MockCoreSearchGateway(),
        usage_store=GeminiUsageStore(tmp_path / "usage.sqlite3"),
    ))

    response = client.post(
        "/enhance",
        json={"idea": "A sufficiently detailed project idea", "evidence": []},
    )

    assert response.status_code == 503
    assert response.json()["error_code"] == "GEMINI_CONFIGURATION_ERROR"
    assert "Set GEMINI_API_KEY" in response.json()["message"]
