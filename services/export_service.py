from __future__ import annotations

import re
import urllib.parse
from typing import Any

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from services.share_store import _utc_and_ist_timestamp

_STATUS_LABELS = {
    "draft": "Draft",
    "sent": "Sent to Client",
    "locked": "Client Locked",
    "done": "Done",
}

_FILENAME_CLEAN_RE = re.compile(r"[^a-z0-9]+")


def _format_inr(value: float | int | None) -> str:
    amount = round(float(value or 0.0))
    return f"₹{amount:,}"


def _format_inr_pdf(value: float | int | None) -> str:
    amount = round(float(value or 0.0))
    return f"INR {amount:,}"


def _format_hours(value: float | int | None) -> str:
    rounded = round(float(value or 0.0) * 10) / 10
    if rounded.is_integer():
        return f"{int(rounded)}h"
    return f"{rounded:.1f}h"


def _pdf_safe(text: str | None) -> str:
    """Normalize Unicode punctuation/currency symbols into clean latin-1 text for core PDF fonts."""
    if not text:
        return ""
    replacements = {
        "₹": "INR ",
        "•": "-",
        "—": "--",
        "–": "-",
        "‘": "'",
        "’": "'",
        "“": '"',
        "”": '"',
        "…": "...",
        "\u00a0": " ",
    }
    cleaned = str(text)
    for src, dst in replacements.items():
        cleaned = cleaned.replace(src, dst)
    return cleaned.encode("latin-1", "replace").decode("latin-1")


def safe_pdf_filename(project_title: str | None) -> str:
    base = _FILENAME_CLEAN_RE.sub("-", (project_title or "brief").lower()).strip("-")
    slug = base[:48] or "client-brief"
    return f"{slug}-scope-agreement.pdf"


def build_whatsapp_summary(
    brief: dict[str, Any],
    *,
    share_url: str | None = None,
    plan_tier: str = "pro",
    company_name: str = "",
) -> dict[str, Any]:
    """Build a ready-to-paste WhatsApp summary for Pro/Studio workspaces."""
    title = (brief.get("project_title") or "").strip() or "Client Project Brief"
    status_code = brief.get("status") or "draft"
    status_label = _STATUS_LABELS.get(status_code, "Draft")
    clean_company = " ".join((company_name or "").strip().split())

    extraction = ((brief.get("extraction_payload") or {}).get("extraction") or {})
    confirmed = extraction.get("confirmed") or []
    unclear = extraction.get("unclear") or []
    missing = extraction.get("missing") or []
    forks = [
        f
        for f in ((brief.get("fork_analysis") or {}).get("forks") or [])
        if isinstance(f, dict) and f.get("included", True) is not False
    ]
    share_data = brief.get("share_data") or {}
    locked_choices = share_data.get("locked_choices") or {}
    pricing_summary = brief.get("pricing_summary")
    brief_draft = (brief.get("brief_draft") or "").strip()

    lines: list[str] = []
    if plan_tier == "studio" and clean_company:
        lines.append(f"*{clean_company} — Project Scope*")
    elif plan_tier == "studio":
        lines.append("*BriefReady Studio — Scope Summary*")
    else:
        lines.append("*BriefReady — Scope Summary*")
    lines.append(f"*Project:* {title}")
    lines.append(f"*Status:* {status_label}")

    if confirmed:
        lines.append("")
        lines.append("*Confirmed Scope:*")
        for item in confirmed:
            if not isinstance(item, dict):
                continue
            topic = (item.get("topic") or "Scope").strip()
            summary = (item.get("summary") or "").strip()
            if summary:
                lines.append(f"• *{topic}:* {summary}")
    elif brief_draft:
        lines.append("")
        lines.append("*Scope Draft:*")
        for raw_line in brief_draft.splitlines():
            clean = raw_line.strip()
            if clean:
                lines.append(clean if clean.startswith("•") else f"• {clean}")

    open_questions: list[str] = []
    for item in [*unclear, *missing]:
        if not isinstance(item, dict):
            continue
        topic = (item.get("topic") or "Open Item").strip()
        question = (item.get("question") or item.get("summary") or "").strip()
        if question:
            open_questions.append(f"• *{topic}:* {question}")

    if open_questions:
        lines.append("")
        lines.append("*Open Questions (To Confirm):*")
        lines.extend(open_questions)

    if forks:
        lines.append("")
        lines.append("*Scope Options & Pricing:*")
        for fork in forks:
            slot = fork.get("slot") or ""
            slot_label = fork.get("title") or fork.get("slot_label") or slot or "Decision"
            opt_a = fork.get("option_a") or {}
            opt_b = fork.get("option_b") or {}
            chosen_key = locked_choices.get(slot)
            if chosen_key in ("option_a", "option_b"):
                chosen = opt_a if chosen_key == "option_a" else opt_b
                lines.append(
                    f"• *{slot_label}:* {chosen.get('label', '')} "
                    f"({_format_hours(chosen.get('hours'))} · {_format_inr(chosen.get('cost'))}) [Chosen]"
                )
                if (chosen.get("description") or "").strip():
                    lines.append(f"  _{chosen['description'].strip()}_")
            else:
                lines.append(
                    f"• *{slot_label}:* {opt_a.get('label', '')} "
                    f"({_format_hours(opt_a.get('hours'))} · {_format_inr(opt_a.get('cost'))}) "
                    f"vs. {opt_b.get('label', '')} "
                    f"({_format_hours(opt_b.get('hours'))} · {_format_inr(opt_b.get('cost'))})"
                )
                if (opt_a.get("description") or "").strip():
                    lines.append(f"  - Option A: {opt_a['description'].strip()}")
                if (opt_b.get("description") or "").strip():
                    lines.append(f"  - Option B: {opt_b['description'].strip()}")

    if share_data.get("locked_at"):
        lines.append("")
        lines.append(
            f"*Locked Total:* {_format_hours(share_data.get('locked_total_hours'))} · "
            f"{_format_inr(share_data.get('locked_total_cost'))}"
        )
        if share_data.get("client_note"):
            lines.append(f"*Client Note:* {share_data['client_note']}")
    elif pricing_summary:
        min_h = _format_hours(pricing_summary.get("min_hours"))
        max_h = _format_hours(pricing_summary.get("max_hours"))
        min_c = _format_inr(pricing_summary.get("min_cost"))
        max_c = _format_inr(pricing_summary.get("max_cost"))
        lines.append("")
        if min_h == max_h and min_c == max_c:
            lines.append(f"*Estimated Total:* {min_h} · {min_c}")
        else:
            lines.append(f"*Estimated Total:* {min_h}–{max_h} · {min_c}–{max_c}")

    if share_url:
        lines.append("")
        lines.append(f"*Client Decision Link:* {share_url}")

    summary_text = "\n".join(lines).strip()
    wa_me_url = f"https://wa.me/?text={urllib.parse.quote(summary_text)}"
    return {
        "summary": summary_text,
        "wa_me_url": wa_me_url,
        "project_title": title,
        "status": status_label,
    }


class _ScopeAgreementPDF(FPDF):
    def __init__(self, *, studio_branded: bool, company_name: str = "") -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.studio_branded = studio_branded
        self.company_name = " ".join((company_name or "").strip().split())
        self.set_auto_page_break(auto=True, margin=16)
        self.set_margins(16, 16, 16)

    def header(self) -> None:
        if self.page_no() == 1:
            self.set_fill_color(25, 67, 80)  # BriefReady Teal Navy (#194350)
            self.rect(0, 0, 210, 20 if self.studio_branded else 16, style="F")
            self.set_text_color(255, 255, 255)
            self.set_xy(16, 4.5)
            self.set_font("Helvetica", "B", 12)
            if self.studio_branded and self.company_name:
                brand_line = f"{self.company_name}  |  CLIENT SCOPE AGREEMENT"
            elif self.studio_branded:
                brand_line = "BRIEFREADY STUDIO  |  CLIENT SCOPE AGREEMENT"
            else:
                brand_line = "BRIEFREADY  |  CLIENT SCOPE AGREEMENT"
            self.cell(0, 6, _pdf_safe(brand_line), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            if self.studio_branded:
                self.set_x(16)
                self.set_font("Helvetica", "I", 8.5)
                sub_line = (
                    f"Issued by {self.company_name}"
                    if self.company_name
                    else "Prepared with Studio Agency Branding & Scoping Templates"
                )
                self.cell(
                    0,
                    5,
                    _pdf_safe(sub_line),
                    new_x=XPos.LMARGIN,
                    new_y=YPos.NEXT,
                )
            self.set_y(25 if self.studio_branded else 21)
            self.set_text_color(25, 67, 80)

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 120, 126)
        issuer = (
            self.company_name
            if (self.studio_branded and self.company_name)
            else "BriefReady"
        )
        self.cell(0, 6, _pdf_safe(f"{issuer} Scope Agreement  |  Page {self.page_no()}"), align="C")


def build_scope_agreement_pdf(
    brief: dict[str, Any],
    *,
    plan_tier: str = "pro",
    share_url: str | None = None,
    company_name: str = "",
    display_name: str = "",
) -> bytes:
    """Render a clean, printable Branded PDF Scope Agreement using fpdf2."""
    studio_branded = plan_tier == "studio"
    clean_company = " ".join((company_name or "").strip().split())
    clean_display_name = " ".join((display_name or "").strip().split())
    title = (brief.get("project_title") or "").strip() or "Client Project Brief"
    status_code = brief.get("status") or "draft"
    status_label = _STATUS_LABELS.get(status_code, "Draft")
    timestamp = brief.get("updated_at") or brief.get("created_at") or _utc_and_ist_timestamp()
    hourly_rate = float(brief.get("hourly_rate") or 1000.0)

    extraction = ((brief.get("extraction_payload") or {}).get("extraction") or {})
    confirmed = extraction.get("confirmed") or []
    unclear = extraction.get("unclear") or []
    missing = extraction.get("missing") or []
    forks = [
        f
        for f in ((brief.get("fork_analysis") or {}).get("forks") or [])
        if isinstance(f, dict) and f.get("included", True) is not False
    ]
    share_data = brief.get("share_data") or {}
    locked_choices = share_data.get("locked_choices") or {}
    pricing_summary = brief.get("pricing_summary")
    brief_draft = (brief.get("brief_draft") or "").strip()

    pdf = _ScopeAgreementPDF(studio_branded=studio_branded, company_name=clean_company)
    pdf.add_page()
    content_width = pdf.epw

    def _write_block(height: float, text: str) -> None:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            content_width,
            height,
            _pdf_safe(text),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

    def _section_heading(label: str) -> None:
        pdf.ln(3)
        pdf.set_x(pdf.l_margin)
        pdf.set_fill_color(238, 244, 242)
        pdf.set_text_color(25, 67, 80)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(
            content_width,
            7,
            _pdf_safe(f"  {label}"),
            fill=True,
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
        pdf.ln(2)

    # Project Metadata Header
    pdf.set_text_color(25, 67, 80)
    pdf.set_font("Helvetica", "B", 16)
    _write_block(8, title)
    pdf.ln(1)

    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(55, 80, 88)
    pdf.cell(
        content_width,
        5.5,
        _pdf_safe(f"Status: {status_label}    |    Hourly Rate: {_format_inr_pdf(hourly_rate)}/hr"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.cell(
        content_width,
        5.5,
        _pdf_safe(f"Timestamp: {timestamp}"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    if clean_display_name:
        _write_block(5.5, f"Prepared by: {clean_display_name}")
    if share_url:
        _write_block(5.5, f"Client Decision Link: {share_url}")

    # 1. Verified Scope (Quote Gate)
    _section_heading("1. Verified Scope (Quote Gate)")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(30, 48, 54)
    if confirmed:
        for item in confirmed:
            if not isinstance(item, dict):
                continue
            topic = item.get("topic") or "Confirmed Item"
            summary = item.get("summary") or ""
            quote = item.get("quote") or ""
            pdf.set_font("Helvetica", "B", 10)
            _write_block(5.5, f"- {topic}: {summary}")
            if quote:
                pdf.set_font("Helvetica", "I", 9)
                pdf.set_text_color(80, 105, 112)
                _write_block(4.8, f'  Source Quote: "{quote}"')
                pdf.set_text_color(30, 48, 54)
            pdf.ln(1)
    elif brief_draft:
        for raw_line in brief_draft.splitlines():
            clean = raw_line.strip()
            if clean:
                _write_block(5.5, clean)
    else:
        pdf.set_font("Helvetica", "I", 9.5)
        pdf.cell(
            content_width,
            6,
            _pdf_safe("No verified scope items recorded yet."),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

    # 2. Unclear & Missing Checklist
    _section_heading("2. Unclear & Missing Items Checklist")
    pdf.set_font("Helvetica", "", 10)
    unresolved = [("Unclear", it) for it in unclear if isinstance(it, dict)] + [
        ("Missing", it) for it in missing if isinstance(it, dict)
    ]
    if unresolved:
        for kind, item in unresolved:
            topic = item.get("topic") or kind
            summary = item.get("summary") or ""
            question = item.get("question") or ""
            pdf.set_font("Helvetica", "B", 9.5)
            _write_block(5.5, f"[ ] [{kind}] {topic}: {summary}")
            if question:
                pdf.set_font("Helvetica", "", 9)
                pdf.set_text_color(80, 105, 112)
                _write_block(4.8, f"    Clarification Question: {question}")
                pdf.set_text_color(30, 48, 54)
            pdf.ln(0.8)
    else:
        pdf.set_font("Helvetica", "I", 9.5)
        pdf.cell(
            content_width,
            6,
            _pdf_safe("No open unclear or missing items."),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

    # 3. Scope Forks & Pricing (INR)
    _section_heading("3. Scope Choices & Pricing (INR)")
    if forks:
        for fork in forks:
            slot = fork.get("slot") or ""
            slot_label = fork.get("title") or fork.get("slot_label") or slot or "Scope Fork"
            opt_a = fork.get("option_a") or {}
            opt_b = fork.get("option_b") or {}
            chosen_key = locked_choices.get(slot)

            pdf.set_font("Helvetica", "B", 10)
            pdf.set_text_color(25, 67, 80)
            _write_block(5.5, slot_label)

            for opt_key, prefix, opt in (
                ("option_a", "Option A", opt_a),
                ("option_b", "Option B", opt_b),
            ):
                is_chosen = chosen_key == opt_key
                marker = " [CHOSEN]" if is_chosen else ""
                pdf.set_font("Helvetica", "B" if is_chosen else "", 9.5)
                pdf.set_text_color(20, 74, 46) if is_chosen else pdf.set_text_color(60, 80, 86)
                line = (
                    f"  - {prefix}: {opt.get('label', '')} "
                    f"({_format_hours(opt.get('hours'))} | {_format_inr_pdf(opt.get('cost'))}){marker}"
                )
                _write_block(5.2, line)
                desc = (opt.get("description") or "").strip()
                if desc:
                    pdf.set_font("Helvetica", "I", 8.8)
                    pdf.set_text_color(90, 110, 116)
                    _write_block(4.6, f"    {desc}")
            pdf.ln(1.2)
    else:
        pdf.set_font("Helvetica", "I", 9.5)
        pdf.cell(
            content_width,
            6,
            _pdf_safe("No scope forks attached to this agreement."),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

    # Total INR Box
    pdf.ln(2)
    pdf.set_x(pdf.l_margin)
    pdf.set_fill_color(234, 246, 238)
    pdf.set_text_color(20, 74, 46)
    pdf.set_font("Helvetica", "B", 11)
    if share_data.get("locked_at"):
        total_line = (
            f"  TOTAL AGREED (CLIENT LOCKED): "
            f"{_format_hours(share_data.get('locked_total_hours'))}  |  "
            f"{_format_inr_pdf(share_data.get('locked_total_cost'))}"
        )
    elif pricing_summary:
        min_h = _format_hours(pricing_summary.get("min_hours"))
        max_h = _format_hours(pricing_summary.get("max_hours"))
        min_c = _format_inr_pdf(pricing_summary.get("min_cost"))
        max_c = _format_inr_pdf(pricing_summary.get("max_cost"))
        if min_h == max_h and min_c == max_c:
            total_line = f"  ESTIMATED TOTAL: {min_h}  |  {min_c}"
        else:
            total_line = f"  ESTIMATED RANGE: {min_h} - {max_h}  |  {min_c} - {max_c}"
    else:
        total_line = f"  RATE CARD: {_format_inr_pdf(hourly_rate)}/hr"

    pdf.cell(
        content_width,
        8.5,
        _pdf_safe(total_line),
        fill=True,
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )

    if share_data.get("client_note"):
        pdf.ln(2)
        pdf.set_text_color(30, 48, 54)
        pdf.set_font("Helvetica", "I", 9.5)
        _write_block(5.2, f"Client Note: {share_data['client_note']}")

    if share_data.get("locked_at"):
        pdf.ln(2)
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(55, 80, 88)
        pdf.cell(
            content_width,
            5.5,
            _pdf_safe(f"Client Locked Timestamp: {share_data['locked_at']}"),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

    return bytes(pdf.output())
