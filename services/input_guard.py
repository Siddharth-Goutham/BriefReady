from __future__ import annotations

import re
from dataclasses import dataclass

DEFAULT_MAX_CLIENT_CHARS = 8000

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

# Matches Indian mobile/landline (+91, 0-prefix, 10-digit 6-9xxx) and international
# phone numbers while avoiding dates (YYYY-MM-DD), weights, and currency values.
PHONE_PATTERN = re.compile(
    r"(?<!\w)"
    r"(?:"
    r"(?:\+?91[\s.-]?|0)?[6-9]\d{4}[\s.-]?\d{5}"
    r"|\+\d{1,3}[\s.-]?(?:\(?\d{1,4}\)?[\s.-]?){2,4}\d{2,4}"
    r"|\+\d{7,15}"
    r"|\(\d{3}\)[\s.-]?\d{3}[\s.-]?\d{4}"
    r"|\b\d{3}[\s.-]\d{3}[\s.-]\d{4}\b"
    r"|\b0\d{2,4}[\s.-]?\d{6,8}\b"
    r"|\b\d{10,11}\b"
    r")"
    r"(?!\w)"
)

_CONTROL_CHARS_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class InputGuardError(ValueError):
    """Raised when pasted client input violates Input Guard constraints."""


@dataclass(frozen=True)
class SanitizedInput:
    """Result of validating, normalizing, and masking untrusted client text."""

    sanitized_text: str
    untrusted_block: str
    original_length: int
    sanitized_length: int
    emails_masked: int
    phones_masked: int


def wrap_untrusted_text(text: str) -> str:
    """Wrap sanitized client text in explicit untrusted-data boundary delimiters."""
    escaped = (
        text.replace("<untrusted_client_message>", "&lt;untrusted_client_message&gt;")
        .replace("</untrusted_client_message>", "&lt;/untrusted_client_message&gt;")
    )
    return (
        "<untrusted_client_message>\n"
        f"{escaped}\n"
        "</untrusted_client_message>"
    )


class InputGuard:
    """Enforces length limits, masks contact PII, and fences untrusted client text."""

    def __init__(self, max_chars: int = DEFAULT_MAX_CLIENT_CHARS) -> None:
        if max_chars <= 0:
            raise ValueError("max_chars must be positive")
        self.max_chars = max_chars

    def sanitize(self, raw_text: str | None) -> SanitizedInput:
        if raw_text is None or not isinstance(raw_text, str):
            raise InputGuardError("Client message must be a non-empty string.")

        normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n")
        normalized = _CONTROL_CHARS_PATTERN.sub("", normalized).strip()

        if not normalized:
            raise InputGuardError("Client message cannot be empty.")

        original_length = len(normalized)
        if original_length > self.max_chars:
            raise InputGuardError(
                f"Input exceeds the {self.max_chars}-character limit "
                f"({original_length} characters provided)."
            )

        masked_text, emails_masked = EMAIL_PATTERN.subn("[EMAIL_REDACTED]", normalized)
        masked_text, phones_masked = PHONE_PATTERN.subn("[PHONE_REDACTED]", masked_text)

        return SanitizedInput(
            sanitized_text=masked_text,
            untrusted_block=wrap_untrusted_text(masked_text),
            original_length=original_length,
            sanitized_length=len(masked_text),
            emails_masked=emails_masked,
            phones_masked=phones_masked,
        )
