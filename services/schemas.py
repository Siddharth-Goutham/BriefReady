from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _strip_text(value: str) -> str:
    return value.strip()


class ConfirmedItem(BaseModel):
    """A requirement or fact explicitly stated in the sanitized client message or confirmed via refinement."""

    model_config = ConfigDict(extra="forbid")

    topic: str = Field(..., min_length=1, max_length=120)
    summary: str = Field(..., min_length=1, max_length=600)
    quote: str | None = None
    quote_verified: bool = True
    is_deliverable: bool = False
    source: Literal["client", "refinement"] = "client"
    refinement_note: str | None = Field(default=None, max_length=400)

    @field_validator("topic", "summary")
    @classmethod
    def _non_blank(cls, v: str) -> str:
        cleaned = _strip_text(v)
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned

    @field_validator("quote", "refinement_note")
    @classmethod
    def _clean_optional_text(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = _strip_text(v)
        return cleaned or None

    @model_validator(mode="after")
    def _require_quote_for_client_source(self) -> "ConfirmedItem":
        if self.source != "refinement" and not self.quote:
            raise ValueError("Field `quote` must not be blank for client-sourced items.")
        if self.source == "refinement" and not self.refinement_note and not self.quote:
            raise ValueError("Refined items require a non-blank refinement_note or quote.")
        return self


class UnclearItem(BaseModel):
    """An ambiguous detail mentioned in the client message that needs clarification."""

    model_config = ConfigDict(extra="forbid")

    topic: str = Field(..., min_length=1, max_length=120)
    summary: str = Field(..., min_length=1, max_length=600)
    question: str = Field(..., min_length=1, max_length=400)
    quote: str = Field(..., min_length=1)
    quote_verified: bool = True

    @field_validator("topic", "summary", "question", "quote")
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


class DecisionSlots(BaseModel):
    """10 fixed discrete decision slots selected by each parallel builder agent."""

    model_config = ConfigDict(extra="forbid")

    ordering_payment: Literal["none", "enquiry_form", "full_checkout"]
    user_accounts: Literal["none", "guest_checkout", "member_portal"]
    admin_editing: Literal["static_code", "basic_cms", "custom_dashboard"]
    page_count: Literal["one_pager", "small_3_5", "medium_6_10", "large_10_plus"]
    booking_scheduling: Literal["none", "request_callback", "live_calendar"]
    content_owner: Literal["client_supplied", "collaborative_polish", "agency_copywriting"]
    languages: Literal["single_language", "bilingual", "multi_region"]
    hosting_domain: Literal["client_managed", "managed_setup", "enterprise_ci_cd"]
    revisions: Literal["one_round", "two_rounds", "unlimited_sprint"]
    acceptance_criteria: Literal["visual_signoff", "checklist_qa", "full_uat_accessibility"]


class ForkOptionEstimate(BaseModel):
    """Effort and cost estimate for one side of a decision fork."""

    model_config = ConfigDict(extra="forbid")

    option: str
    label: str
    hours: float = Field(..., ge=0)
    cost: float = Field(..., ge=0)
    builders: list[str] = Field(default_factory=list)


class ForkItem(BaseModel):
    """A ranked scope fork comparing lower-effort Option A vs. higher-effort Option B."""

    model_config = ConfigDict(extra="forbid")

    rank: int = Field(..., ge=1)
    slot: str
    slot_label: str
    decision_question: str | None = None
    matched_source: Literal["unclear", "missing"] | None = None
    matched_topic: str | None = None
    option_a: ForkOptionEstimate
    option_b: ForkOptionEstimate
    hours_swing: float = Field(..., ge=0)
    cost_swing: float = Field(..., ge=0)
    included: bool = True


class UnstatedConsensusItem(BaseModel):
    """Slot where all 3 builders agreed without a Confirmed quote—kept marked Missing."""

    model_config = ConfigDict(extra="forbid")

    slot: str
    slot_label: str
    agreed_option: str
    agreed_label: str
    status: Literal["missing"] = "missing"
    reason: str = "Unstated in confirmed quotes; kept as Missing."


class RemainingUnresolvedItem(BaseModel):
    """Step 2 Unclear or Missing item that was not converted into a top fork."""

    model_config = ConfigDict(extra="forbid")

    source: Literal["unclear", "missing"]
    topic: str
    question: str


class ForkAnalysisResult(BaseModel):
    """Complete deterministic Fork Engine output across Lean, Typical, and Thorough builders."""

    model_config = ConfigDict(extra="forbid")

    domain: Literal["digital_web", "product_order"] = "digital_web"
    hourly_rate: float = Field(default=1000.0, gt=0)
    builders: dict[str, DecisionSlots]
    builder_totals: dict[str, dict[str, float]]
    forks: list[ForkItem] = Field(default_factory=list)
    unstated_consensus_missing: list[UnstatedConsensusItem] = Field(default_factory=list)
    remaining_unresolved_items: list[RemainingUnresolvedItem] = Field(default_factory=list)
    filtered_noise_slots: list[str] = Field(default_factory=list)
    fallback_mode: Literal["none", "partial_builders", "deterministic"] = "none"

