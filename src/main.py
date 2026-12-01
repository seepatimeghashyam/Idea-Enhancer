"""FastAPI entry point for the approved Idea Enhancer V1 search contract."""

from __future__ import annotations

import logging
import os
import threading
from contextlib import asynccontextmanager
from typing import Any, Mapping
from urllib.parse import urlsplit

from fastapi import Body, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.enhance.contracts import EnhanceEvidenceRequest
from src.enhance.provider import (
    GeminiProvider,
    ProviderBadOutput,
    ProviderConfigurationError,
    ProviderUnavailable,
)
from src.enhance.service import EnhanceService
from src.enhance.usage import GeminiUsageStore
from src.search_gateway import (
    CoreSearchGateway,
    CoreSearchUnavailable,
    SearchGateway,
    SearchOutcome,
    UnavailableCoreSearchGateway,
)
from src.live_search.service import LiveSearchService, LiveSearchUnavailable
from src.search_routing import assess_idea, recommend_online_search

MIN_IDEA_LENGTH = 10
MAX_IDEA_LENGTH = 2000
DEFAULT_TOP_K = 5
MIN_TOP_K = 1
MAX_TOP_K = 20
NO_MATCH_MESSAGE = "No records were returned from the current search."
SEARCH_UNAVAILABLE_MESSAGE = "Search is temporarily unavailable. Please try again shortly."
DEFAULT_CORS_ORIGINS = ("http://localhost:5500", "http://127.0.0.1:5500")
logger = logging.getLogger("idea_enhancer.api")


def warm_up_search() -> None:
    """Initialize the real search engine in the background and log failures."""

    try:
        from src.database import _get_engine

        _get_engine()
        logger.info("Search index is ready.")
    except Exception:
        logger.exception("Search warm-up failed; it will be retried on the first search.")


class ContractValidationError(ValueError):
    """An input does not meet the approved POST /search contract."""

    def __init__(self, message: str, details: dict[str, Any]):
        super().__init__(message)
        self.details = details


def error_response(status_code: int, error_code: str, message: str, details: Any = None) -> JSONResponse:
    """Return the error envelope defined in docs/API_CONTRACT.md."""

    return JSONResponse(
        status_code=status_code,
        content={
            "status": "error",
            "error_code": error_code,
            "message": message,
            "details": details,
        },
    )


def configured_cors_origins() -> list[str]:
    """Return localhost defaults plus validated, explicitly configured origins."""
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass

    origins = list(DEFAULT_CORS_ORIGINS)
    configured = os.getenv("CORS_ALLOWED_ORIGINS", "")
    for value in (part.strip() for part in configured.split(",")):
        if not value:
            continue
        try:
            parsed = urlsplit(value)
            hostname = parsed.hostname
            # An origin has no credentials, path, query, fragment, or wildcard.
            if (
                parsed.scheme not in {"http", "https"}
                or not hostname
                or hostname == "*"
                or not parsed.netloc
                or any(char.isspace() or ord(char) < 33 for char in value)
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path not in {"", "/"}
                or parsed.query
                or parsed.fragment
                or value == "*"
            ):
                raise ValueError
            parsed.port  # Force validation of a malformed port.
            if parsed.scheme == "http" and hostname.casefold() not in {"localhost", "127.0.0.1", "::1"}:
                raise ValueError
        except ValueError as error:
            raise ValueError(f"Invalid CORS origin in CORS_ALLOWED_ORIGINS: {value!r}") from error
        scheme = parsed.scheme.lower()
        netloc = parsed.netloc.lower()
        if (scheme == "https" and parsed.port == 443) or (scheme == "http" and parsed.port == 80):
            netloc = netloc.rsplit(":", 1)[0]
        origin = f"{scheme}://{netloc}"
        if origin not in origins:
            origins.append(origin)
    return origins


def validate_search_payload(payload: Any) -> tuple[str, int, list[str]]:
    """Validate and normalize the public request without exposing framework errors."""

    if not isinstance(payload, dict):
        raise ContractValidationError(
            "The request body must be a JSON object.",
            {"field": "body", "constraint": "object"},
        )

    idea = payload.get("idea")
    if not isinstance(idea, str):
        raise ContractValidationError(
            "The 'idea' field must be a string.",
            {"field": "idea", "constraint": "string"},
        )

    query = idea.strip()
    if len(query) < MIN_IDEA_LENGTH:
        raise ContractValidationError(
            "The 'idea' field must contain at least 10 characters.",
            {
                "field": "idea",
                "constraint": "min_length",
                "min_length": MIN_IDEA_LENGTH,
                "actual_length": len(query),
            },
        )
    if len(query) > MAX_IDEA_LENGTH:
        raise ContractValidationError(
            "The 'idea' field must contain at most 2000 characters.",
            {
                "field": "idea",
                "constraint": "max_length",
                "max_length": MAX_IDEA_LENGTH,
                "actual_length": len(query),
            },
        )

    requested_top_k = payload.get("top_k", DEFAULT_TOP_K)
    if isinstance(requested_top_k, bool) or not isinstance(requested_top_k, int):
        raise ContractValidationError(
            "The 'top_k' field must be an integer.",
            {"field": "top_k", "constraint": "integer"},
        )

    top_k = min(max(requested_top_k, MIN_TOP_K), MAX_TOP_K)
    warnings = []
    if top_k != requested_top_k:
        warnings.append(f"top_k was clamped to {top_k}.")
    return query, top_k, warnings


def format_match(record: Mapping[str, Any]) -> dict[str, Any]:
    """Map a Core Search record to the stable public API field names."""

    technologies = record.get("technologies")
    if technologies is None and record.get("tech_stack"):
        technologies = [item.strip() for item in str(record["tech_stack"]).split(",") if item.strip()]

    return {
        "project_id": record.get("project_id"),
        "title": record.get("title"),
        "description_excerpt": record.get("description_excerpt", record.get("abstract", "")),
        "source_type": record.get("source_type"),
        "source_url": record.get("source_url"),
        "year": record.get("year"),
        "domain": record.get("domain"),
        "technologies": technologies,
        "rank": record.get("rank"),
        "bm25_rank": record.get("bm25_rank"),
        "vector_rank": record.get("vector_rank"),
        "rrf_score": record.get("rrf_score"),
        "bm25_score": record.get("bm25_score"),
        "vector_similarity": record.get("vector_similarity"),
        "shared_elements": record.get("shared_elements", []),
        "verification_status": record.get("verification_status"),
    }


def success_response(query: str, outcome: SearchOutcome, warnings: list[str]) -> dict[str, Any]:
    """Build the exact top-level success response from the approved contract."""

    matches = [format_match(record) for record in outcome.matches]
    assessment = assess_idea(query)
    routing = recommend_online_search(query, outcome.matches, assessment)
    return {
        "status": "success",
        "query": query,
        "result_count": len(matches),
        "matches": matches,
        "message": None if matches else NO_MATCH_MESSAGE,
        "warnings": [*warnings, *outcome.warnings],
        "idea_assessment": assessment,
        "routing": routing,
    }


def create_app(
    search_gateway: SearchGateway | None = None,
    live_search_service: LiveSearchService | None = None,
    enhance_service: EnhanceService | None = None,
    usage_store: GeminiUsageStore | None = None,
) -> FastAPI:
    """Create an app with an injectable search boundary for tests and integration."""
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass
    live_service = live_search_service or LiveSearchService()
    gateway = search_gateway or CoreSearchGateway()
    usage = usage_store or GeminiUsageStore()
    gemini = GeminiProvider(usage_store=usage)
    enhancer = enhance_service or EnhanceService(gateway, live_service, provider=gemini)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if search_gateway is None:
            try:
                from dotenv import load_dotenv

                load_dotenv()
            except ImportError:
                pass
            if os.getenv("IDEA_ENHANCER_WARMUP", "1") != "0":
                threading.Thread(target=warm_up_search, name="search-warm-up", daemon=True).start()
        await live_service.start()
        try:
            yield
        finally:
            await live_service.close()
            if search_gateway is None:
                from src.database import close_search_engine

                close_search_engine()

    app = FastAPI(title="Idea Enhancer API", lifespan=lifespan)
    # The frontend runs on a different local port during development.
    # Allow only local browser origins to call this API.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=configured_cors_origins(),
        allow_origin_regex=r"^http://(localhost|127\.0\.0\.1)(?::\d+)?$",
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )
    @app.get("/health", tags=["operations"])
    def health() -> dict[str, str]:
        """Report process liveness without checking providers, indexes, or models."""
        return {"status": "ok"}

    @app.exception_handler(RequestValidationError)
    def handle_request_validation_error(_request: Any, exc: RequestValidationError) -> JSONResponse:
        return error_response(
            422,
            "VALIDATION_ERROR",
            "The request body must be a valid JSON object.",
            exc.errors(),
        )

    @app.post("/search")
    def search(payload: Any = Body(None)) -> JSONResponse:
        try:
            query, top_k, warnings = validate_search_payload(payload)
        except ContractValidationError as error:
            return error_response(422, "VALIDATION_ERROR", str(error), error.details)

        try:
            outcome = gateway.search(query, top_k)
        except CoreSearchUnavailable as error:
            logger.warning("Search unavailable: %s", error)
            return error_response(503, "SEARCH_UNAVAILABLE", SEARCH_UNAVAILABLE_MESSAGE)
        except Exception:
            logger.exception("Search failed")
            return error_response(
                500,
                "SEARCH_FAILED",
                "An internal error occurred while processing the search. Please try again.",
            )

        return JSONResponse(status_code=200, content=success_response(query, outcome, warnings))

    @app.post("/live-search")
    async def live_search(payload: Any = Body(None)) -> JSONResponse:
        try:
            query, top_k, warnings = validate_search_payload(payload)
        except ContractValidationError as error:
            return error_response(422, "VALIDATION_ERROR", str(error), error.details)

        try:
            outcome = await live_service.search(query, top_k)
        except LiveSearchUnavailable as error:
            logger.warning("Live research search unavailable for all providers")
            return JSONResponse(
                status_code=503,
                content={
                    "status": "error",
                    "error_code": "LIVE_SEARCH_UNAVAILABLE",
                    "message": "Live research sources are temporarily unavailable. Please try again shortly.",
                    "details": {"providers": error.providers},
                },
            )
        except Exception:
            logger.error("Live research search failed due to an internal exception")
            return error_response(
                500,
                "SEARCH_FAILED",
                "An internal error occurred while processing the search. Please try again.",
            )

        matches = []
        for match in outcome.matches:
            candidate_type = match.get("candidate_type")
            publication_date = match.get("publication_date")
            publication_year = match.get("publication_year")
            year = publication_year if isinstance(publication_year, int) else None
            programming_language = match.get("programming_language")
            shared = match.get("shared_concepts", [])
            matches.append({
                **match,
                "project_id": match.get("candidate_id"),
                "description_excerpt": match.get("description") or "",
                "source_type": "research_paper" if candidate_type == "paper" else "open_source_repository",
                "year": year,
                "domain": None,
                "technologies": [programming_language] if isinstance(programming_language, str) and programming_language else None,
                "vector_rank": match.get("dense_rank"),
                "shared_elements": shared,
                "publication_date": publication_date,
            })
        return JSONResponse(status_code=200, content={
            "status": "success",
            "search_state": outcome.state,
            "query": query,
            "result_count": len(matches),
            "matches": matches,
            "message": (
                "No live candidates were returned from the configured research sources."
                if outcome.state == "no_candidates"
                else "The sources that responded returned no candidates; one or more other sources were unavailable."
                if outcome.state == "partial" and not matches
                else None
            ),
            "providers": outcome.providers,
            "ranking_mode": outcome.ranking_mode,
            "warnings": [*warnings, *outcome.warnings],
            "recurring_evidence": list(outcome.recurring_evidence),
        })

    @app.get("/enhance/models")
    def enhancement_models() -> dict[str, Any]:
        return {
            "provider": "gemini",
            "models": list(gemini.models),
            "usage_date": "UTC",
            "usage_counts": usage.counts(gemini.models),
            "usage_note": "Counts are requests observed by this app, not remaining Google quota.",
        }

    @app.post("/enhance")
    async def enhance(payload: EnhanceEvidenceRequest) -> JSONResponse:
        if payload.model is not None and payload.model not in gemini.models:
            return error_response(
                422,
                "INVALID_MODEL",
                "Choose a Gemini model configured by the server.",
                {"field": "model", "allowed_models": list(gemini.models)},
            )
        try:
            result = await enhancer.enhance_evidence(payload)
        except ProviderConfigurationError as error:
            return error_response(503, "GEMINI_CONFIGURATION_ERROR", str(error))
        except ProviderUnavailable as error:
            logger.warning("Gemini enhancement unavailable: %s", error)
            return error_response(503, "GEMINI_UNAVAILABLE", str(error))
        except ProviderBadOutput as error:
            logger.warning("Gemini returned unusable enhancement output: %s", error)
            return error_response(502, "GEMINI_INVALID_OUTPUT", str(error))
        except Exception:
            logger.exception("Gemini enhancement failed")
            return error_response(
                500,
                "ENHANCEMENT_FAILED",
                "An internal error occurred while enhancing the idea. Please try again.",
            )

        response_data = result.model_dump()
        response_data["model_used"] = gemini.last_model_used
        response_data["usage_counts"] = usage.counts(gemini.models)
        return JSONResponse(status_code=200, content=response_data)

    return app


app = create_app()
