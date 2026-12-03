"""FastAPI entry point for the approved Idea Enhancer V1 search contract."""

from __future__ import annotations

import asyncio
import base64
import csv
import io
import logging
import os
import threading
import time
import uuid
from contextlib import asynccontextmanager
from typing import Any, Mapping
from urllib.parse import urlsplit

from fastapi import Body, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from src.search_gateway import (
    CoreSearchGateway,
    CoreSearchUnavailable,
    SearchGateway,
    SearchOutcome,
    UnavailableCoreSearchGateway,
)
from src.live_search.service import LiveSearchService, LiveSearchUnavailable
from src.enhance.contracts import EnhanceRequest
from src.enhance.provider import ProviderBadOutput, ProviderUnavailable
from src.enhance.service import EnhanceService
from src.enhance.provider import EnhancementProvider
from src.hybrid_search import HybridSearchService, HybridSearchConfig, create_hybrid_search_service
from src.additional_providers import get_additional_provider
import httpx
from src.mentor_csv import MAX_UPLOAD_BYTES, MentorCSVError, remove_upload, search_uploaded_detailed, uploaded_rows, upload_spreadsheet
from src import mentor_workspace

MIN_IDEA_LENGTH = 10
MAX_IDEA_LENGTH = 2000
DEFAULT_TOP_K = 5
MIN_TOP_K = 1
MAX_TOP_K = 20
NO_MATCH_MESSAGE = "No records were returned from the current search."
SEARCH_UNAVAILABLE_MESSAGE = "Search is temporarily unavailable. Please try again shortly."
DEFAULT_CORS_ORIGINS = ("http://localhost:5500", "http://127.0.0.1:5500")
logger = logging.getLogger("idea_enhancer.api")

# Rate limiting
RATE_LIMIT_REQUESTS = 60
RATE_LIMIT_WINDOW = 60  # seconds
_rate_limit_store: dict[str, list[float]] = {}
_rate_limit_lock = threading.Lock()


def check_rate_limit(client_ip: str) -> tuple[bool, int]:
    """Check if client has exceeded rate limit. Returns (allowed, remaining)."""
    now = time.time()
    with _rate_limit_lock:
        if client_ip not in _rate_limit_store:
            _rate_limit_store[client_ip] = []
        # Clean old entries
        _rate_limit_store[client_ip] = [t for t in _rate_limit_store[client_ip] if now - t < RATE_LIMIT_WINDOW]
        if len(_rate_limit_store[client_ip]) >= RATE_LIMIT_REQUESTS:
            return False, 0
        _rate_limit_store[client_ip].append(now)
        return True, RATE_LIMIT_REQUESTS - len(_rate_limit_store[client_ip])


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
        "shared_elements": record.get("shared_elements", []),
        "verification_status": record.get("verification_status"),
    }


def success_response(query: str, outcome: SearchOutcome, warnings: list[str]) -> dict[str, Any]:
    """Build the exact top-level success response from the approved contract."""

    matches = [format_match(record) for record in outcome.matches]
    return {
        "status": "success",
        "query": query,
        "result_count": len(matches),
        "matches": matches,
        "message": None if matches else NO_MATCH_MESSAGE,
        "warnings": [*warnings, *outcome.warnings],
    }


def create_app(
    search_gateway: SearchGateway | None = None,
    live_search_service: LiveSearchService | None = None,
    enhance_provider: EnhancementProvider | None = None,
) -> FastAPI:
    """Create an app with an injectable search boundary for tests and integration."""
    live_service = live_search_service or LiveSearchService()
    hybrid_service: HybridSearchService | None = None
    hybrid_service_lock = asyncio.Lock()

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

    app = FastAPI(title="Idea Enhancer API", lifespan=lifespan)

    # Request logging middleware
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        request_id = str(uuid.uuid4())[:8]
        start_time = time.time()
        client_ip = request.client.host if request.client else "unknown"

        # Rate limiting
        allowed, remaining = check_rate_limit(client_ip)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={
                    "status": "error",
                    "error_code": "RATE_LIMIT_EXCEEDED",
                    "message": f"Rate limit exceeded. Maximum {RATE_LIMIT_REQUESTS} requests per minute.",
                    "details": {"retry_after": RATE_LIMIT_WINDOW},
                },
                headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": str(int(time.time() + RATE_LIMIT_WINDOW))},
            )

        logger.info("Request %s: %s %s from %s", request_id, request.method, request.url.path, client_ip)

        try:
            response = await call_next(request)
            duration = time.time() - start_time
            logger.info("Response %s: %d in %.3fs (remaining: %d)", request_id, response.status_code, duration, remaining)
            response.headers["X-Request-ID"] = request_id
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            return response
        except Exception as e:
            duration = time.time() - start_time
            logger.exception("Request %s failed after %.3fs: %s", request_id, duration, e)
            raise

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=configured_cors_origins(),
        allow_origin_regex=r"^http://(localhost|127\.0\.0\.1)(?::\d+)?$",
        allow_methods=["POST", "OPTIONS", "GET", "DELETE"],
        allow_headers=["Content-Type", "Accept"],
    )
    gateway = search_gateway or CoreSearchGateway()
    enhance_service = EnhanceService(gateway, live_service, enhance_provider)

    @app.get("/health", tags=["operations"])
    def health() -> dict[str, str]:
        """Report process liveness (k8s liveness probe)."""
        return {"status": "ok"}

    @app.get("/health/ready", tags=["operations"])
    def health_ready() -> JSONResponse:
        """Report dependency readiness (k8s readiness probe)."""
        from src.database import CoreSearchUnavailable as DatabaseCoreSearchUnavailable
        from src.core.vector_retriever import VectorIndexUnavailableError

        checks = {
            "api": "ok",
            "database": "unknown",
            "vector_index": "unknown",
            "embedding_model": "unknown",
            "live_providers": "unknown",
        }

        # Check Core Search
        try:
            gateway.search("test query", 1)
            checks["database"] = "ok"
            checks["vector_index"] = "ok"
            checks["embedding_model"] = "ok"
        except CoreSearchUnavailable as e:
            checks["database"] = "unavailable"
            checks["vector_index"] = "unavailable"
            checks["embedding_model"] = "unavailable"
        except DatabaseCoreSearchUnavailable:
            checks["database"] = "unavailable"
        except VectorIndexUnavailableError:
            checks["vector_index"] = "unavailable"
            checks["embedding_model"] = "unavailable"
        except Exception:
            checks["database"] = "error"

        # Check live providers (quick check)
        import httpx
        try:
            with httpx.Client(timeout=2.0) as client:
                r1 = client.get("https://api.openalex.org/works", params={"per-page": 1})
                r2 = client.get("https://api.github.com/search/repositories", params={"q": "test", "per_page": 1})
                checks["live_providers"] = "ok" if r1.status_code == 200 and r2.status_code == 200 else "degraded"
        except Exception:
            checks["live_providers"] = "unavailable"

        status_code = 200 if all(v in ("ok", "unknown") for v in checks.values()) else 503
        return JSONResponse(status_code=status_code, content={"status": "ok" if status_code == 200 else "degraded", "checks": checks})

    @app.post("/mentor/uploads")
    async def mentor_upload(request: Request) -> JSONResponse:
        """Accept a small CSV as JSON text and keep it in process memory temporarily."""
        try:
            raw = await request.body()
            if len(raw) > (MAX_UPLOAD_BYTES * 2) + 16_384:
                raise MentorCSVError("The file must be 5 MB or smaller.")
            payload = await request.json()
            if not isinstance(payload, dict):
                raise MentorCSVError("The upload request must include a supported file.")
            if isinstance(payload.get("content_base64"), str):
                content = base64.b64decode(payload["content_base64"], validate=True)
            elif isinstance(payload.get("content"), str):
                content = payload["content"].encode("utf-8")
            else:
                raise MentorCSVError("The upload request must include the file content.")
            if len(content) > MAX_UPLOAD_BYTES:
                raise MentorCSVError("The file must be 5 MB or smaller.")
            result = upload_spreadsheet(str(payload.get("filename") or "projects.csv"), content)
            return JSONResponse(status_code=201, content={"status": "success", **result})
        except MentorCSVError as error:
            return error_response(422, "INVALID_CSV", str(error))
        except Exception as error:
            if isinstance(error, (UnicodeError, ValueError)):
                return error_response(400, "INVALID_UPLOAD", "Could not read the upload request. Choose a valid CSV, XLSX, or XLS file.")
            raise

    @app.delete("/mentor/uploads/{upload_id}")
    def mentor_delete_upload(upload_id: str) -> JSONResponse:
        removed = remove_upload(upload_id)
        return JSONResponse(status_code=200, content={"status": "success", "removed": removed})

    @app.get("/mentor/workspace")
    def mentor_workspace_summary() -> JSONResponse:
        students = mentor_workspace.list_students()
        projects = mentor_workspace.list_projects()
        counts = {status: sum(student["status"] == status for student in students)
                  for status in ("Needs review", "Discussing", "Accepted", "Revise")}
        return JSONResponse(status_code=200, content={
            "status": "success", "students": students, "student_count": len(students),
            "project_count": len(projects), "review_counts": counts,
        })

    @app.post("/mentor/students")
    def mentor_add_student(payload: Any = Body(None)) -> JSONResponse:
        if not isinstance(payload, dict):
            return error_response(422, "VALIDATION_ERROR", "The request body must be a JSON object.")
        try:
            student = mentor_workspace.add_student(
                str(payload.get("name") or ""), str(payload.get("email") or ""),
                str(payload.get("department") or ""), str(payload.get("idea") or ""),
            )
        except ValueError as error:
            return error_response(422, "VALIDATION_ERROR", str(error))
        return JSONResponse(status_code=201, content={"status": "success", "student": student})

    @app.post("/mentor/students/import")
    async def mentor_import_students(request: Request) -> JSONResponse:
        try:
            raw = await request.body()
            if len(raw) > 1_500_000:
                raise ValueError("Roster file must be 1 MB or smaller.")
            payload = await request.json()
            if not isinstance(payload, dict):
                raise ValueError("The roster upload request must be a JSON object.")
            content = base64.b64decode(payload.get("content_base64", ""), validate=True)
            if len(content) > 1_000_000:
                raise ValueError("Roster file must be 1 MB or smaller.")
            records = list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))
            if not records or len(records) > 500:
                raise ValueError("The CSV must contain between 1 and 500 student rows.")
            def field_key(value: str) -> str:
                return "".join(char for char in value.casefold() if char.isalnum())
            headers = list(records[0])
            name_header = next((h for h in headers if field_key(h or "") in {"name", "student", "studentname", "fullname"}), None)
            email_header = next((h for h in headers if field_key(h or "") in {"email", "studentemail", "emailid"}), None)
            department_header = next((h for h in headers if field_key(h or "") in {"department", "section", "class", "branch"}), None)
            if not name_header:
                raise ValueError("Roster CSV needs a Name or Student Name column.")
            added = skipped = 0
            for record in records:
                name = str(record.get(name_header) or "").strip()
                if not name:
                    skipped += 1
                    continue
                try:
                    mentor_workspace.add_student(name, str(record.get(email_header) or "") if email_header else "",
                                                  str(record.get(department_header) or "") if department_header else "")
                    added += 1
                except ValueError:
                    skipped += 1
            return JSONResponse(status_code=201, content={"status": "success", "added_count": added, "skipped_count": skipped})
        except (ValueError, UnicodeError, csv.Error) as error:
            return error_response(422, "INVALID_ROSTER", str(error))

    @app.get("/mentor/students/{student_id}/reviews")
    def mentor_student_reviews(student_id: str) -> JSONResponse:
        students = mentor_workspace.list_students()
        if not any(student["id"] == student_id for student in students):
            return error_response(404, "STUDENT_NOT_FOUND", "Student was not found.")
        return JSONResponse(status_code=200, content={"status": "success", "reviews": mentor_workspace.reviews_for_student(student_id)})

    @app.post("/mentor/reviews")
    def mentor_save_review(payload: Any = Body(None)) -> JSONResponse:
        if not isinstance(payload, dict):
            return error_response(422, "VALIDATION_ERROR", "The request body must be a JSON object.")
        try:
            review = mentor_workspace.save_review(
                str(payload.get("student_id") or ""), str(payload.get("idea") or ""),
                str(payload.get("status") or "Needs review"), str(payload.get("notes") or ""),
                payload.get("evidence") if isinstance(payload.get("evidence"), list) else [],
            )
        except KeyError as error:
            return error_response(404, "STUDENT_NOT_FOUND", str(error).strip("'"))
        except ValueError as error:
            return error_response(422, "VALIDATION_ERROR", str(error))
        return JSONResponse(status_code=201, content={"status": "success", "review": review})

    @app.post("/mentor/imports/preview")
    def mentor_import_preview(payload: Any = Body(None)) -> JSONResponse:
        if not isinstance(payload, dict) or not isinstance(payload.get("upload_id"), str):
            return error_response(422, "VALIDATION_ERROR", "A valid upload_id is required.")
        try:
            rows, aliases, _filename = uploaded_rows(payload["upload_id"])
            preview = mentor_workspace.preview_import(rows, str(aliases.get("title") or ""))
        except MentorCSVError as error:
            return error_response(422, "UPLOAD_UNAVAILABLE", str(error))
        return JSONResponse(status_code=200, content={"status": "success", **preview})

    @app.post("/mentor/imports/commit")
    def mentor_import_commit(payload: Any = Body(None)) -> JSONResponse:
        if not isinstance(payload, dict) or not isinstance(payload.get("upload_id"), str):
            return error_response(422, "VALIDATION_ERROR", "A valid upload_id is required.")
        try:
            rows, aliases, _filename = uploaded_rows(payload["upload_id"])
            result = mentor_workspace.import_projects(rows, str(aliases.get("title") or ""), str(payload.get("filename") or "Spreadsheet"))
            remove_upload(payload["upload_id"])
        except MentorCSVError as error:
            return error_response(422, "UPLOAD_UNAVAILABLE", str(error))
        return JSONResponse(status_code=201, content={"status": "success", **result})

    @app.get("/mentor/projects")
    def mentor_projects() -> JSONResponse:
        return JSONResponse(status_code=200, content={"status": "success", "projects": mentor_workspace.list_projects()})

    @app.post("/mentor/search")
    async def mentor_search(payload: Any = Body(None)) -> JSONResponse:
        if not isinstance(payload, dict):
            return error_response(422, "VALIDATION_ERROR", "The request body must be a JSON object.")
        try:
            query, top_k, warnings = validate_search_payload(payload)
        except ContractValidationError as error:
            return error_response(422, "VALIDATION_ERROR", str(error), error.details)
        scope = payload.get("scope", "cohort")
        if scope not in {"cohort", "historical", "both", "online", "all"}:
            return error_response(422, "VALIDATION_ERROR", "Scope must be cohort, historical, both, online, or all.")

        sources: list[list[dict[str, Any]]] = []
        search_warnings = list(warnings)
        ranking_mode = "not_run"
        if scope in {"cohort", "both", "all"}:
            try:
                cohort_search = mentor_workspace.search_projects(query, top_k)
            except Exception:
                logger.exception("Mentor shared-library search failed")
                return error_response(500, "SEARCH_FAILED", "Could not search the shared project library.")
            if cohort_search["matches"]:
                sources.append(cohort_search["matches"])
            search_warnings.extend(cohort_search["warnings"])
            ranking_mode = cohort_search["ranking_mode"]

        if scope in {"historical", "both", "all"}:
            try:
                outcome = gateway.search(query, top_k)
                archive_matches = [{**format_match(match), "dataset": "historical archive"} for match in outcome.matches]
            except CoreSearchUnavailable:
                return error_response(503, "SEARCH_UNAVAILABLE", SEARCH_UNAVAILABLE_MESSAGE)
            except Exception:
                logger.exception("Mentor historical search failed")
                return error_response(500, "SEARCH_FAILED", "Could not search the historical project archive.")
            if archive_matches:
                sources.append(archive_matches)
            if scope == "historical":
                ranking_mode = "core_search"

        if scope in {"online", "all"}:
            try:
                live_outcome = await live_service.search(query, top_k)
                live_matches = []
                for match in live_outcome.matches:
                    candidate_type = match.get("candidate_type")
                    live_matches.append({
                        **match,
                        "project_id": match.get("candidate_id"),
                        "description_excerpt": match.get("description") or "",
                        "source_type": "research_paper" if candidate_type == "paper" else "open_source_repository",
                        "year": match.get("publication_year") if isinstance(match.get("publication_year"), int) else None,
                        "domain": None,
                        "technologies": [match["programming_language"]] if match.get("programming_language") else None,
                        "vector_rank": match.get("dense_rank"),
                        "shared_elements": match.get("shared_concepts", []),
                        "dataset": "online research",
                    })
                if live_matches:
                    sources.append(live_matches)
                search_warnings.extend(live_outcome.warnings)
                if scope == "online":
                    ranking_mode = live_outcome.ranking_mode
            except LiveSearchUnavailable:
                search_warnings.append("Online sources are unavailable right now; available college records are still shown.")
            except Exception:
                logger.exception("Mentor online research failed")
                search_warnings.append("Online research could not be completed; available college records are still shown.")

        # Source-specific rankings use different score scales, so combine by source order.
        matches: list[dict[str, Any]] = []
        if len(sources) > 1:
            for index in range(max(len(source) for source in sources)):
                for source in sources:
                    if index < len(source):
                        match = source[index]
                        match["source_rank"] = match.get("rank")
                        matches.append(match)
                        if len(matches) >= top_k:
                            break
                if len(matches) >= top_k:
                    break
            for rank, match in enumerate(matches, start=1):
                match["rank"] = rank
            ranking_mode = "source_specific"
        elif sources:
            matches = sources[0][:top_k]

        return JSONResponse(status_code=200, content={
            "status": "success",
            "query": query,
            "scope": scope,
            "result_count": len(matches),
            "matches": matches,
            "ranking_mode": ranking_mode,
            "message": None if matches else "No matching projects were found in the selected dataset.",
            "warnings": search_warnings,
        })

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

    @app.post("/enhance")
    async def enhance(payload: EnhanceRequest) -> JSONResponse:
        """Retrieve evidence on the server and generate a grounded analysis."""
        try:
            response = await enhance_service.enhance(payload)
        except CoreSearchUnavailable:
            return error_response(503, "SEARCH_UNAVAILABLE", SEARCH_UNAVAILABLE_MESSAGE)
        except LiveSearchUnavailable:
            return error_response(503, "LIVE_SEARCH_UNAVAILABLE", "Online research sources are temporarily unavailable.")
        except ProviderUnavailable as error:
            logger.info("Enhance provider unavailable")
            return error_response(503, "ENHANCE_UNAVAILABLE", str(error))
        except ProviderBadOutput as error:
            logger.warning("Enhance provider returned unusable output")
            return error_response(502, "ENHANCE_BAD_OUTPUT", str(error))
        except Exception:
            logger.exception("Enhancement failed")
            return error_response(500, "ENHANCE_FAILED", "An internal error occurred while preparing the analysis.")
        return JSONResponse(status_code=200, content=response.model_dump())

    @app.get("/export")
    async def export_results(
        format: str = "json",
        mode: str = "local",
        idea: str = "",
        top_k: int = 20,
    ) -> Response:
        """Export search results in various formats (json, csv, bibtex)."""
        if not idea or len(idea.strip()) < MIN_IDEA_LENGTH:
            return error_response(422, "VALIDATION_ERROR", "Query 'idea' parameter is required (min 10 chars)")

        query = idea.strip()
        top_k = max(MIN_TOP_K, min(top_k, MAX_TOP_K))

        if mode == "live":
            try:
                outcome = await live_service.search(query, top_k)
                matches = []
                for match in outcome.matches:
                    matches.append({
                        "id": match.get("candidate_id"),
                        "type": match.get("source_type"),
                        "title": match.get("title"),
                        "description": match.get("description", ""),
                        "url": match.get("source_url"),
                        "source": match.get("source_provider"),
                        "year": match.get("publication_year"),
                        "authors": match.get("authors", []),
                        "venue": match.get("venue"),
                        "doi": match.get("doi"),
                        "rank": match.get("rank"),
                        "rrf_score": match.get("rrf_score"),
                    })
            except LiveSearchUnavailable as e:
                return error_response(503, "LIVE_SEARCH_UNAVAILABLE", "Live sources unavailable", {"providers": e.providers})
        else:
            try:
                outcome = gateway.search(query, top_k)
                matches = []
                for match in outcome.matches:
                    matches.append({
                        "id": f"local:{match.get('project_id')}",
                        "type": match.get("source_type"),
                        "title": match.get("title"),
                        "description": match.get("abstract", ""),
                        "url": match.get("source_url"),
                        "source": match.get("source_type"),
                        "year": match.get("year"),
                        "domain": match.get("domain"),
                        "tech_stack": match.get("tech_stack"),
                        "rank": match.get("rank"),
                        "bm25_rank": match.get("bm25_rank"),
                        "vector_rank": match.get("vector_rank"),
                        "rrf_score": match.get("rrf_score"),
                    })
            except CoreSearchUnavailable:
                return error_response(503, "SEARCH_UNAVAILABLE", SEARCH_UNAVAILABLE_MESSAGE)

        if format == "csv":
            import csv
            from io import StringIO
            output = StringIO()
            if matches:
                writer = csv.DictWriter(output, fieldnames=matches[0].keys())
                writer.writeheader()
                writer.writerows(matches)
            return Response(content=output.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="idea_enhancer_results_{query[:30]}.csv"'})

        elif format == "bibtex":
            lines = []
            for m in matches:
                if m.get("type") in {"research_paper", "paper", "article"}:
                    lines.append(f'@article{{{m["id"]},')
                    lines.append(f'  title = {{{m["title"]}}},')
                    if m.get("authors"):
                        authors_str = " and ".join(m["authors"][:3])
                        lines.append(f'  author = {{{authors_str}}},')
                    if m.get("year"):
                        lines.append(f'  year = {{{m["year"]}}},')
                    if m.get("venue"):
                        lines.append(f'  journal = {{{m["venue"]}}},')
                    if m.get("doi"):
                        lines.append(f'  doi = {{{m["doi"]}}},')
                    if m.get("url"):
                        lines.append(f'  url = {{{m["url"]}}},')
                    lines.append('}')
                    lines.append('')
            return Response(content="\n".join(lines), media_type="text/plain", headers={"Content-Disposition": f'attachment; filename="idea_enhancer_results_{query[:30]}.bib"'})

        else:  # json
            return JSONResponse(content={
                "query": query,
                "mode": mode,
                "result_count": len(matches),
                "matches": matches,
            })

    # === V2 Hybrid Search Endpoint ===
    @app.post("/v2/search/hybrid")
    async def hybrid_search(
        idea: str = Body(..., min_length=10, max_length=2000),
        top_k: int = Body(5, ge=1, le=20),
        mode: str = Body("auto", pattern="^(auto|local|live|hybrid)$"),
    ) -> JSONResponse:
        """Hybrid search with smart routing between local and live sources."""
        try:
            hybrid_config = HybridSearchConfig(
                innovation_threshold=float(os.getenv("HYBRID_INNOVATION_THRESHOLD", "0.7")),
                common_query_cache_ttl=int(os.getenv("HYBRID_CACHE_TTL", "3600")),
                enable_cross_encoder=os.getenv("USE_CROSS_ENCODER", "0").strip().lower() not in {"0", "false", "no", "off"},
                enable_citation_expansion=os.getenv("LIVE_CITATION_EXPANSION", "0").lower() not in {"0", "false", "no"},
                enable_query_expansion=os.getenv("LIVE_QUERY_EXPANSION", "0").lower() not in {"0", "false", "no"}
            )
            
            nonlocal hybrid_service
            async with hybrid_service_lock:
                if hybrid_service is None:
                    hybrid_service = await create_hybrid_search_service()
            # Keep the service and its query cache alive between requests.
            hybrid_service.config = hybrid_config
            hybrid_service.analyzer.config = hybrid_config
            
            result = await hybrid_service.search(idea, top_k, mode)
            
            return JSONResponse(content={
                "status": "success",
                "query": idea,
                "mode_used": result["mode_used"],
                "analysis": result["analysis"],
                "result_count": result["result_count"],
                "matches": result["matches"],
                "warnings": result["warnings"],
                "latency_ms": result["latency_ms"],
                "local_count": result.get("local_count", 0),
                "live_count": result.get("live_count", 0)
            })
        except Exception as e:
            logger.exception("Hybrid search failed")
            return error_response(500, "HYBRID_SEARCH_FAILED", str(e))

    # === V2 Provider Management ===
    @app.get("/v2/providers")
    async def list_providers() -> JSONResponse:
        """List all available search providers."""
        return JSONResponse(content={
            "core_providers": [
                {"id": "openalex", "name": "OpenAlex", "type": "papers", "free": True, "enabled": True},
                {"id": "github", "name": "GitHub", "type": "repositories", "free": True, "enabled": True},
            ],
            "additional_providers": [
                {"id": "semantic_scholar", "name": "Semantic Scholar", "type": "papers", "free": True, "enabled": os.getenv("ENABLE_SEMANTIC_SCHOLAR", "0") == "1"},
                {"id": "arxiv", "name": "arXiv", "type": "preprints", "free": True, "enabled": os.getenv("ENABLE_ARXIV", "0") == "1"},
                {"id": "crossref", "name": "CrossRef", "type": "doi_metadata", "free": True, "enabled": os.getenv("ENABLE_CROSSREF", "0") == "1"},
                {"id": "core", "name": "CORE", "type": "open_access", "free": True, "enabled": os.getenv("ENABLE_CORE", "0") == "1"},
            ]
        })

    @app.post("/v2/providers/test")
    async def test_provider(provider_id: str = Body(...), api_key: str = Body(...)) -> JSONResponse:
        """Test a provider's API key."""
        try:
            if provider_id in ["semantic_scholar", "arxiv", "crossref", "core"]:
                provider = get_additional_provider(provider_id, api_key if api_key else None)
                # Test with a simple query
                async with httpx.AsyncClient(timeout=10.0) as client:
                    result = await provider.search("test query", client, limit=1)
                    return JSONResponse(content={"valid": result.get("state") == "success", "state": result.get("state")})
            else:
                return error_response(400, "INVALID_PROVIDER", f"Unknown research provider: {provider_id}")
        except Exception as e:
            return JSONResponse(content={"valid": False, "error": str(e)})

    @app.post("/v2/search/additional")
    async def search_additional_provider(
        provider_id: str = Body(...),
        idea: str = Body(..., min_length=10, max_length=2000),
        top_k: int = Body(10, ge=1, le=50),
        api_key: str = Body(default=""),
    ) -> JSONResponse:
        """Search using an additional provider."""
        try:
            if provider_id not in ["semantic_scholar", "arxiv", "crossref", "core"]:
                return error_response(400, "INVALID_PROVIDER", f"Unknown provider: {provider_id}")
            
            provider = get_additional_provider(provider_id, api_key if api_key else None)
            async with httpx.AsyncClient(timeout=30.0) as client:
                result = await provider.search(idea, client, limit=top_k)
            
            # Convert CandidateRecord objects to dicts for JSON serialization
            candidates = result.get("candidates", [])
            serialized_candidates = []
            for c in candidates:
                if hasattr(c, 'public_dict'):
                    serialized_candidates.append(c.public_dict())
                else:
                    serialized_candidates.append(c)
            
            return JSONResponse(content={
                "status": "success" if result.get("state") == "success" else "error",
                "provider": provider_id,
                "state": result.get("state"),
                "candidates": serialized_candidates,
                "error": result.get("error")
            })
        except Exception as e:
            logger.exception("Additional provider search failed")
            return error_response(500, "PROVIDER_SEARCH_FAILED", str(e))


    return app


app = create_app()
