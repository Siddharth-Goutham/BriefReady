from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _strip_text(value: str) -> str:
    return value.strip()


class ConfirmedItem(BaseModel):
    """A requirement or fact explicitly stated in the sanitized client message."""

    model_config = ConfigDict(extra="forbid")

    topic: str = Field(..., min_length=1, max_length=120)
    summary: str = Field(..., min_length=1, max_length=600)
    quote: str = Field(..., min_length=1)
    quote_verified: bool = True
    is_deliverable: bool = False

    @field_validator("topic", "summary")
    @classmethod
    def _non_blank(cls, v: str) -> str:
        cleaned = _strip_text(v)
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned


class UnclearItem(BaseModel):
    """An ambiguous detail mentioned in the client message that needs clarification."""

    model_config = ConfigDict(extra="forbid")

    topic: str = Field(..., min_length=1, max_length=120)
    summary: str = Field(..., min_length=1, max_length=600)
    question: str = Field(..., min_length=1, max_length=400)
    quote: str = Field(..., min_length=1)
    quote_verified: bool = True

    @field_validator("topic", "summary", "question")
    @classmethod
    def _non_blank(cls, v: str) -> str:
        cleaned = _strip_text(v)
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned


class MissingItem(BaseModel):
    """Critical scoping information absent from or unconfirmed in the client message."""

    model_config = ConfigDict(extra="forbid")

    topic: str = Field(..., min_length=1, max_length=120)
    summary: str = Field(..., min_length=1, max_length=600)
    question: str = Field(..., min_length=1, max_length=400)
    quote: str | None = None
    quote_verified: bool = False
    downgraded_from: Literal["confirmed", "unclear"] | None = None

    @field_validator("topic", "summary", "question")
    @classmethod
    def _non_blank(cls, v: str) -> str:
        cleaned = _strip_text(v)
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned


class ExtractionResult(BaseModel):
    """Structured output schema returned by the Quote-Locked Extractor agent."""

    model_config = ConfigDict(extra="forbid")

    project_title: str = Field(default="Client Project Brief", min_length=1, max_length=140)
    confirmed: list[ConfirmedItem] = Field(default_factory=list)
    unclear: list[UnclearItem] = Field(default_factory=list)
    missing: list[MissingItem] = Field(default_factory=list)


class QuoteGateEvent(BaseModel):
    """Audit entry emitted when the Quote Gate rejects or downgrades an item."""

    model_config = ConfigDict(extra="forbid")

    category: Literal["confirmed", "unclear", "missing"]
    topic: str
    attempted_quote: str | None = None
    action: Literal["downgraded", "rejected"]
    reason: str


class QuoteGateResult(BaseModel):
    """Verified extraction output accompanied by deterministic Quote Gate metrics."""

    model_config = ConfigDict(extra="forbid")

    extraction: ExtractionResult
    verified_count: int = 0
    downgraded_count: int = 0
    rejected_count: int = 0
    events: list[QuoteGateEvent] = Field(default_factory=list)

