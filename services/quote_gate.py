from __future__ import annotations

from services.schemas import (
    ConfirmedItem,
    ExtractionResult,
    MissingItem,
    QuoteGateEvent,
    QuoteGateResult,
    UnclearItem,
)


def is_verbatim_quote(quote: str | None, source_text: str) -> bool:
    """Return True iff `quote` is a non-empty exact substring of `source_text`."""
    if not quote or not quote.strip():
        return False
    return quote in source_text


class QuoteGate:
    """Deterministic verifier ensuring extracted quotes appear verbatim in source text."""

    def __init__(self, *, strict_reject: bool = False) -> None:
        self.strict_reject = strict_reject

    def verify(
        self,
        extraction: ExtractionResult,
        source_text: str,
    ) -> QuoteGateResult:
        verified_confirmed: list[ConfirmedItem] = []
        verified_unclear: list[UnclearItem] = []
        verified_missing: list[MissingItem] = []
        events: list[QuoteGateEvent] = []

        verified_count = 0
        downgraded_count = 0
        rejected_count = 0

        for item in extraction.confirmed:
            if item.source == "refinement" and item.refinement_note:
                # Refinement overrides never fabricate client quotes: keep a quote ONLY
                # if verbatim in the original masked client message, else clear it.
                if item.quote and is_verbatim_quote(item.quote, source_text):
                    verified_confirmed.append(item.model_copy(update={"quote_verified": True}))
                    verified_count += 1
                else:
                    verified_confirmed.append(
                        item.model_copy(update={"quote": None, "quote_verified": False})
                    )
                continue

            if is_verbatim_quote(item.quote, source_text):
                verified_confirmed.append(item.model_copy(update={"quote_verified": True}))
                verified_count += 1
            elif self.strict_reject:
                rejected_count += 1
                events.append(
                    QuoteGateEvent(
                        category="confirmed",
                        topic=item.topic,
                        attempted_quote=item.quote,
                        action="rejected",
                        reason="Quote is not a verbatim match in the sanitized source text.",
                    )
                )
            else:
                downgraded_count += 1
                verified_missing.append(
                    MissingItem(
                        topic=item.topic,
                        summary=f"Unverified claim (needs confirmation): {item.summary}",
                        question=f"Can you confirm the exact details for {item.topic}?",
                        quote=None,
                        quote_verified=False,
                        downgraded_from="confirmed",
                    )
                )
                events.append(
                    QuoteGateEvent(
                        category="confirmed",
                        topic=item.topic,
                        attempted_quote=item.quote,
                        action="downgraded",
                        reason="Quote is not a verbatim match in the sanitized source text.",
                    )
                )

        for item in extraction.unclear:
            if is_verbatim_quote(item.quote, source_text):
                verified_unclear.append(item.model_copy(update={"quote_verified": True}))
                verified_count += 1
            elif self.strict_reject:
                rejected_count += 1
                events.append(
                    QuoteGateEvent(
                        category="unclear",
                        topic=item.topic,
                        attempted_quote=item.quote,
                        action="rejected",
                        reason="Quote is not a verbatim match in the sanitized source text.",
                    )
                )
            else:
                downgraded_count += 1
                verified_missing.append(
                    MissingItem(
                        topic=item.topic,
                        summary=item.summary,
                        question=item.question,
                        quote=None,
                        quote_verified=False,
                        downgraded_from="unclear",
                    )
                )
                events.append(
                    QuoteGateEvent(
                        category="unclear",
                        topic=item.topic,
                        attempted_quote=item.quote,
                        action="downgraded",
                        reason="Quote is not a verbatim match in the sanitized source text.",
                    )
                )

        for item in extraction.missing:
            if item.quote is None or not item.quote.strip():
                verified_missing.append(
                    item.model_copy(update={"quote": None, "quote_verified": False})
                )
            elif is_verbatim_quote(item.quote, source_text):
                verified_missing.append(item.model_copy(update={"quote_verified": True}))
                verified_count += 1
            else:
                rejected_count += 1
                events.append(
                    QuoteGateEvent(
                        category="missing",
                        topic=item.topic,
                        attempted_quote=item.quote,
                        action="rejected",
                        reason="Provided quote is not a verbatim match in the sanitized source text.",
                    )
                )

        return QuoteGateResult(
            extraction=ExtractionResult(
                project_title=extraction.project_title,
                confirmed=verified_confirmed,
                unclear=verified_unclear,
                missing=verified_missing,
            ),
            verified_count=verified_count,
            downgraded_count=downgraded_count,
            rejected_count=rejected_count,
            events=events,
        )

