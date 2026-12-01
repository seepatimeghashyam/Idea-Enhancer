"""Public request and response contracts for evidence grounded enhancement."""

from __future__ import annotations

from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, field_validator, model_validator


class EnhanceRequest(BaseModel):
    idea: str = Field(min_length=10, max_length=2000)
    scope: Literal["local", "online"] = "local"
    top_k: int = Field(default=5, ge=1, le=10)

    @field_validator("idea")
    @classmethod
    def trim_idea(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 10:
            raise ValueError("The idea must contain at least 10 characters.")
        return value


class EvidenceRecord(BaseModel):
    id: str = Field(min_length=1, max_length=512)
    title: str = Field(min_length=1, max_length=300)
    description: str = Field(default="", max_length=4000)
    url: str | None = Field(default=None, max_length=2048)
    source: str = Field(min_length=1, max_length=120)
    rank: int = Field(ge=1, le=50)

    @field_validator("url")
    @classmethod
    def validate_source_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parsed = urlsplit(value)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Evidence links must be HTTPS URLs.")
        return value


class EnhanceEvidenceRequest(BaseModel):
    idea: str = Field(min_length=10, max_length=2000)
    evidence: list[EvidenceRecord] = Field(default_factory=list, max_length=20)
    model: str | None = Field(default=None, min_length=1, max_length=80)

    @field_validator("idea")
    @classmethod
    def trim_idea(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 10:
            raise ValueError("The idea must contain at least 10 characters.")
        return value

    @model_validator(mode="after")
    def ensure_unique_evidence_ids(self) -> "EnhanceEvidenceRequest":
        ids = [record.id for record in self.evidence]
        if len(ids) != len(set(ids)):
            raise ValueError("Evidence IDs must be unique.")
        return self


class Facet(BaseModel):
    overlap: Literal["none", "partial", "strong"]
    details: str = Field(min_length=1, max_length=500)
    evidence_ids: list[str] = Field(default_factory=list, max_length=10)


class Recommendation(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=1000)
    implementation: str = Field(min_length=1, max_length=500)
    tradeoff: str = Field(min_length=1, max_length=300)
    evidence_ids: list[str] = Field(default_factory=list, max_length=10)
    basis: Literal["retrieved_evidence", "general_advice"]


class EnhanceResponse(BaseModel):
    status: Literal["success", "partial"]
    idea: str
    scope: Literal["local", "online", "hybrid"]
    coverage: str
    overlap_summary: str
    facets: dict[str, Facet]
    recommendations: list[Recommendation]
    evidence: list[dict]
    warnings: list[str] = Field(default_factory=list)
