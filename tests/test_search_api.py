"""Tests for the committed POST /search API contract."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.main import NO_MATCH_MESSAGE, create_app
from src.search_gateway import SearchOutcome
from tests.mock_core_search import MOCK_MATCH, MockCoreSearchGateway, unavailable_core


def test_health_is_liveness_only_and_does_not_require_the_search_gateway() -> None:
    client = TestClient(create_app(unavailable_core()))

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_search_returns_contract_response_and_calls_core_with_normalized_input() -> None:
    calls: list[tuple[str, int]] = []
    client = TestClient(create_app(MockCoreSearchGateway(calls=calls)))

    response = client.post("/search", json={"idea": "  Crop disease monitoring system  ", "top_k": 5})

    assert response.status_code == 200
    assert response.json() == {
        "status": "success",
        "query": "Crop disease monitoring system",
        "result_count": 1,
        "matches": [
            {
                "project_id": "mock_001",
                "title": "MOCK: Crop Monitoring Concept",
                "description_excerpt": MOCK_MATCH["abstract"],
                "source_type": "mock_fixture",
                "source_url": None,
                "year": None,
                "domain": "IoT",
                "technologies": ["Raspberry Pi", "Python"],
                "rank": 1,
                "bm25_rank": 1,
                "vector_rank": 2,
                "rrf_score": 0.0323,
                "bm25_score": None,
                "vector_similarity": None,
                "shared_elements": ["Raspberry Pi"],
                "verification_status": "checked",
            }
        ],
        "message": None,
        "warnings": [],
        "idea_assessment": {
            "word_count": 4,
            "content_term_count": 3,
            "specificity": "needs_detail",
            "suggestion": "Add the problem, target users or environment, and one method or technology to improve discovery.",
        },
        "routing": {
            "search_online": False,
            "reason": "idea_needs_detail",
            "local_confidence": "unknown",
        },
    }
    assert "abstract" not in response.json()["matches"][0]
    assert "tech_stack" not in response.json()["matches"][0]
    assert calls == [("Crop disease monitoring system", 5)]


def test_search_returns_routing_advice_without_calling_online_providers() -> None:
    class LiveService:
        def __init__(self) -> None:
            self.calls = 0

        async def start(self) -> None:
            return None

        async def close(self) -> None:
            return None

        async def search(self, idea: str, top_k: int) -> Any:
            self.calls += 1
            raise AssertionError("Online search must be a separate, consented request.")

    live = LiveService()
    client = TestClient(create_app(
        MockCoreSearchGateway(outcome=SearchOutcome(matches=())),
        live_search_service=live,
    ))

    response = client.post(
        "/search",
        json={"idea": "Edge federated anomaly detection for battery degradation in underwater robots"},
    )

    assert response.status_code == 200
    assert response.json()["routing"]["search_online"] is True
    assert response.json()["routing"]["reason"] == "no_local_match"
    assert live.calls == 0


def test_search_rejects_too_short_ideas_using_error_envelope() -> None:
    client = TestClient(create_app(MockCoreSearchGateway()))

    response = client.post("/search", json={"idea": " short "})

    assert response.status_code == 422
    assert response.json() == {
        "status": "error",
        "error_code": "VALIDATION_ERROR",
        "message": "The 'idea' field must contain at least 10 characters.",
        "details": {"field": "idea", "constraint": "min_length", "min_length": 10, "actual_length": 5},
    }


def test_search_returns_no_match_message_for_empty_core_results() -> None:
    gateway = MockCoreSearchGateway(outcome=SearchOutcome(matches=()))
    client = TestClient(create_app(gateway))

    response = client.post("/search", json={"idea": "A novel robotics project"})

    assert response.status_code == 200
    assert response.json()["matches"] == []
    assert response.json()["result_count"] == 0
    assert response.json()["message"] == NO_MATCH_MESSAGE


def test_search_clamps_top_k_and_reports_a_warning() -> None:
    calls: list[tuple[str, int]] = []
    client = TestClient(create_app(MockCoreSearchGateway(calls=calls)))

    response = client.post("/search", json={"idea": "A novel robotics project", "top_k": 99})

    assert response.status_code == 200
    assert response.json()["warnings"] == ["top_k was clamped to 20."]
    assert calls == [("A novel robotics project", 20)]


def test_search_returns_service_error_when_core_is_unavailable() -> None:
    client = TestClient(create_app(unavailable_core()))

    response = client.post("/search", json={"idea": "A novel robotics project"})

    assert response.status_code == 503
    assert response.json()["error_code"] == "SEARCH_UNAVAILABLE"
    assert response.json()["details"] is None


def test_search_returns_safe_error_when_core_fails_unexpectedly() -> None:
    client = TestClient(create_app(MockCoreSearchGateway(error=RuntimeError("MOCK: unexpected failure"))))

    response = client.post("/search", json={"idea": "A novel robotics project"})

    assert response.status_code == 500
    assert response.json() == {
        "status": "error",
        "error_code": "SEARCH_FAILED",
        "message": "An internal error occurred while processing the search. Please try again.",
        "details": None,
    }


def test_search_allows_the_local_frontend_to_make_a_cors_preflight_request() -> None:
    client = TestClient(create_app(MockCoreSearchGateway()))

    response = client.options(
        "/search",
        headers={
            "Origin": "http://localhost:8080",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:8080"
    assert "POST" in response.headers["access-control-allow-methods"]


def test_search_rejects_missing_request_body_using_error_envelope() -> None:
    client = TestClient(create_app(MockCoreSearchGateway()))

    response = client.post("/search")

    assert response.status_code == 422
    assert response.json() == {
        "status": "error",
        "error_code": "VALIDATION_ERROR",
        "message": "The request body must be a JSON object.",
        "details": {"field": "body", "constraint": "object"},
    }


def test_search_rejects_non_object_request_body() -> None:
    client = TestClient(create_app(MockCoreSearchGateway()))

    response = client.post("/search", json="not a dictionary")

    assert response.status_code == 422
    assert response.json() == {
        "status": "error",
        "error_code": "VALIDATION_ERROR",
        "message": "The request body must be a JSON object.",
        "details": {"field": "body", "constraint": "object"},
    }


def test_search_rejects_missing_idea_field() -> None:
    client = TestClient(create_app(MockCoreSearchGateway()))

    response = client.post("/search", json={"top_k": 5})

    assert response.status_code == 422
    assert response.json() == {
        "status": "error",
        "error_code": "VALIDATION_ERROR",
        "message": "The 'idea' field must be a string.",
        "details": {"field": "idea", "constraint": "string"},
    }


@pytest.mark.parametrize("invalid_idea", [None, 12345, ["a valid length idea in a list"], {"text": "idea"}])
def test_search_rejects_invalid_idea_types(invalid_idea: Any) -> None:
    client = TestClient(create_app(MockCoreSearchGateway()))

    response = client.post("/search", json={"idea": invalid_idea})

    assert response.status_code == 422
    assert response.json() == {
        "status": "error",
        "error_code": "VALIDATION_ERROR",
        "message": "The 'idea' field must be a string.",
        "details": {"field": "idea", "constraint": "string"},
    }


def test_search_rejects_idea_exceeding_maximum_length() -> None:
    client = TestClient(create_app(MockCoreSearchGateway()))

    long_idea = "A" * 2001
    response = client.post("/search", json={"idea": long_idea})

    assert response.status_code == 422
    assert response.json() == {
        "status": "error",
        "error_code": "VALIDATION_ERROR",
        "message": "The 'idea' field must contain at most 2000 characters.",
        "details": {
            "field": "idea",
            "constraint": "max_length",
            "max_length": 2000,
            "actual_length": 2001,
        },
    }


def test_search_uses_default_top_k_when_omitted() -> None:
    calls: list[tuple[str, int]] = []
    client = TestClient(create_app(MockCoreSearchGateway(calls=calls)))

    response = client.post("/search", json={"idea": "A valid project idea with enough length"})

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["warnings"] == []
    assert calls == [("A valid project idea with enough length", 5)]


@pytest.mark.parametrize("low_top_k", [0, -1, -10])
def test_search_clamps_top_k_below_minimum(low_top_k: int) -> None:
    calls: list[tuple[str, int]] = []
    client = TestClient(create_app(MockCoreSearchGateway(calls=calls)))

    response = client.post("/search", json={"idea": "A valid project idea with enough length", "top_k": low_top_k})

    assert response.status_code == 200
    assert response.json()["warnings"] == ["top_k was clamped to 1."]
    assert calls == [("A valid project idea with enough length", 1)]


@pytest.mark.parametrize("invalid_top_k", ["5", 3.14, True, False, [5], {"k": 5}])
def test_search_rejects_invalid_top_k_types(invalid_top_k: Any) -> None:
    client = TestClient(create_app(MockCoreSearchGateway()))

    response = client.post("/search", json={"idea": "A valid project idea with enough length", "top_k": invalid_top_k})

    assert response.status_code == 422
    assert response.json() == {
        "status": "error",
        "error_code": "VALIDATION_ERROR",
        "message": "The 'top_k' field must be an integer.",
        "details": {"field": "top_k", "constraint": "integer"},
    }
