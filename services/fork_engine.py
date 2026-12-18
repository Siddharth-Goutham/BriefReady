from __future__ import annotations

from typing import Literal

from services.builder_agents import BuilderRunResult
from services.decision_slots import (
    DEFAULT_HOURLY_RATE,
    DEFAULT_SLOTS_BY_ROLE,
    EFFORT_TABLES_BY_DOMAIN,
    SLOT_KEYWORDS_BY_DOMAIN,
    ProjectDomain,
    calculate_option_effort,
    get_slot_label,
    get_slot_option_meta,
    normalize_template_id,
    resolve_domain_for_template,
)
from services.schemas import (
    ConfirmedItem,
    DecisionSlots,
    ForkAnalysisResult,
    ForkItem,
    ForkOptionEstimate,
    MissingItem,
    RemainingUnresolvedItem,
    UnclearItem,
    UnstatedConsensusItem,
)


def _slot_is_grounded_in_confirmed(
    slot: str,
    confirmed: list[ConfirmedItem],
    *,
    domain: ProjectDomain = "digital_web",
) -> bool:
    """Return True if at least one Confirmed item covers this decision slot."""
    keywords = SLOT_KEYWORDS_BY_DOMAIN.get(domain, {}).get(slot, ())
    if not keywords or not confirmed:
        return False
    corpus = " ".join(
        f"{item.topic} {item.summary} {item.quote}".lower()
        for item in confirmed
        if item.quote_verified
    )
    return any(keyword in corpus for keyword in keywords)


def _match_slot_to_unresolved(
    slot: str,
    unclear: list[UnclearItem],
    missing: list[MissingItem],
    *,
    domain: ProjectDomain = "digital_web",
) -> tuple[set[tuple[Literal["unclear", "missing"], int]], tuple[Literal["unclear", "missing"], str, str] | None]:
    """Match Step 2 Unclear/Missing items to a decision slot via domain keywords."""
    keywords = SLOT_KEYWORDS_BY_DOMAIN.get(domain, {}).get(slot, ())
    if not keywords:
        return set(), None

    scored_matches: list[tuple[int, int, Literal["unclear", "missing"], int, str, str]] = []

    for idx, item in enumerate(unclear):
        text = f"{item.topic} {item.summary} {item.question} {item.quote}".lower()
        hits = sum(1 for kw in keywords if kw in text)
        if hits > 0:
            # Prefer Unclear (priority=1) over Missing (priority=0) on equal keyword hits.
            scored_matches.append((hits, 1, "unclear", idx, item.topic, item.question))

    for idx, item in enumerate(missing):
        text = f"{item.topic} {item.summary} {item.question} {item.quote or ''}".lower()
        hits = sum(1 for kw in keywords if kw in text)
        if hits > 0:
            scored_matches.append((hits, 0, "missing", idx, item.topic, item.question))

    if not scored_matches:
        return set(), None

    scored_matches.sort(key=lambda row: (-row[0], -row[1], row[3]))
    matched_keys = {(row[2], row[3]) for row in scored_matches}
    best = scored_matches[0]
    return matched_keys, (best[2], best[4], best[5])


def _compute_builder_totals(
    slots: DecisionSlots,
    hourly_rate: float,
    *,
    domain: ProjectDomain = "digital_web",
) -> dict[str, float]:
    total_hours = 0.0
    for slot_name, option_val in slots.model_dump().items():
        hours, _ = calculate_option_effort(
            slot_name,
            option_val,
            domain=domain,
            hourly_rate=hourly_rate,
        )
        total_hours += hours
    total_hours = round(total_hours, 2)
    return {
        "hours": total_hours,
        "cost": round(total_hours * hourly_rate, 2),
    }


def _passes_persistence_check(
    slot: str,
    low_option: str,
    high_option: str,
    hours_swing: float,
    stability_check: BuilderRunResult | None = None,
) -> bool:
    """Filter out wording-level noise or non-persistent micro-splits."""
    norm_low = low_option.strip().lower()
    norm_high = high_option.strip().lower()
    if norm_low == norm_high:
        return False
    if hours_swing <= 0:
        return False

    if stability_check is not None:
        check_choices = {
            getattr(stability_check.lean, slot),
            getattr(stability_check.typical, slot),
            getattr(stability_check.thorough, slot),
        }
        if len(check_choices) < 2:
            return False

    return True


_FALLBACK_SLOT_PRIORITY: dict[ProjectDomain, tuple[str, ...]] = {
    "digital_web": (
        "ordering_payment",
        "admin_editing",
        "booking_scheduling",
        "page_count",
        "user_accounts",
        "content_owner",
        "revisions",
        "hosting_domain",
        "languages",
        "acceptance_criteria",
    ),
    "product_order": (
        "ordering_payment",
        "admin_editing",
        "booking_scheduling",
        "page_count",
        "content_owner",
        "revisions",
        "acceptance_criteria",
        "user_accounts",
        "hosting_domain",
        "languages",
    ),
}


_TEMPLATE_FALLBACK_PRIORITY: dict[str, tuple[str, ...]] = {
    "design_branding": (
        "page_count",
        "admin_editing",
        "content_owner",
        "revisions",
        "hosting_domain",
        "ordering_payment",
        "booking_scheduling",
        "acceptance_criteria",
        "user_accounts",
        "languages",
    ),
    "consulting": (
        "booking_scheduling",
        "page_count",
        "admin_editing",
        "revisions",
        "ordering_payment",
        "content_owner",
        "acceptance_criteria",
        "user_accounts",
        "hosting_domain",
        "languages",
    ),
}


class ForkEngine:
    """Deterministic engine comparing 3 builders' slot choices and ranking top 3 forks."""

    def __init__(self, *, top_n: int = 3) -> None:
        self.top_n = top_n

    def analyze(
        self,
        builders: BuilderRunResult,
        *,
        confirmed: list[ConfirmedItem] | None = None,
        unclear: list[UnclearItem] | None = None,
        missing: list[MissingItem] | None = None,
        hourly_rate: float = DEFAULT_HOURLY_RATE,
        stability_check: BuilderRunResult | None = None,
        domain: ProjectDomain | None = None,
        template_id: str | None = None,
        fallback_mode: Literal["none", "partial_builders", "deterministic"] | None = None,
        fallback_match_overrides: dict[str, tuple[set[tuple[Literal["unclear", "missing"], int]], tuple[Literal["unclear", "missing"], str, str]]] | None = None,
    ) -> ForkAnalysisResult:
        confirmed_list = confirmed or []
        unclear_list = unclear or []
        missing_list = missing or []
        has_step2_unresolved = bool(unclear_list or missing_list)
        overrides = fallback_match_overrides or {}
        resolved_fallback_mode: Literal["none", "partial_builders", "deterministic"] = (
            fallback_mode
            if fallback_mode is not None
            else ("partial_builders" if getattr(builders, "partial_fallback", False) else "none")
        )

        rate = float(hourly_rate) if hourly_rate > 0 else DEFAULT_HOURLY_RATE
        clean_tmpl = normalize_template_id(template_id)
        resolved_domain: ProjectDomain = domain or getattr(builders, "domain", "digital_web")
        table = EFFORT_TABLES_BY_DOMAIN[resolved_domain]

        builder_map = {
            "lean": builders.lean,
            "typical": builders.typical,
            "thorough": builders.thorough,
        }
        builder_totals = {
            name: _compute_builder_totals(slots, rate, domain=resolved_domain)
            for name, slots in builder_map.items()
        }

        candidate_entries: list[tuple[ForkItem, set[tuple[Literal["unclear", "missing"], int]]]] = []
        unstated_consensus_missing: list[UnstatedConsensusItem] = []
        filtered_noise_slots: list[str] = []

        for slot_name in table:
            choices_by_builder = {
                name: getattr(slots, slot_name)
                for name, slots in builder_map.items()
            }
            unique_options = sorted(
                set(choices_by_builder.values()),
                key=lambda opt: (
                    get_slot_option_meta(
                        slot_name, opt, domain=resolved_domain, template_id=clean_tmpl
                    ).hours,
                    opt,
                ),
            )

            matched_keys, best_match = _match_slot_to_unresolved(
                slot_name,
                unclear_list,
                missing_list,
                domain=resolved_domain,
            )
            if best_match is None and slot_name in overrides:
                matched_keys, best_match = overrides[slot_name]

            if len(unique_options) == 1:
                agreed_opt = unique_options[0]
                if not _slot_is_grounded_in_confirmed(
                    slot_name, confirmed_list, domain=resolved_domain
                ):
                    meta = get_slot_option_meta(
                        slot_name,
                        agreed_opt,
                        domain=resolved_domain,
                        template_id=clean_tmpl,
                    )
                    unstated_consensus_missing.append(
                        UnstatedConsensusItem(
                            slot=slot_name,
                            slot_label=get_slot_label(
                                slot_name, domain=resolved_domain, template_id=clean_tmpl
                            ),
                            agreed_option=agreed_opt,
                            agreed_label=meta.label,
                        )
                    )
                continue

            # Ground forks in actual Step 2 Unclear/Missing items whenever Step 2 items exist.
            if has_step2_unresolved and best_match is None:
                continue

            low_opt = unique_options[0]
            high_opt = unique_options[-1]
            hours_a, cost_a = calculate_option_effort(
                slot_name, low_opt, domain=resolved_domain, hourly_rate=rate
            )
            hours_b, cost_b = calculate_option_effort(
                slot_name, high_opt, domain=resolved_domain, hourly_rate=rate
            )
            hours_swing = round(hours_b - hours_a, 2)
            cost_swing = round(cost_b - cost_a, 2)

            if not _passes_persistence_check(
                slot_name,
                low_opt,
                high_opt,
                hours_swing,
                stability_check=stability_check,
            ):
                filtered_noise_slots.append(slot_name)
                continue

            meta_a = get_slot_option_meta(
                slot_name, low_opt, domain=resolved_domain, template_id=clean_tmpl
            )
            meta_b = get_slot_option_meta(
                slot_name, high_opt, domain=resolved_domain, template_id=clean_tmpl
            )
            builders_a = [
                name for name, opt in choices_by_builder.items() if opt == low_opt
            ]
            builders_b = [
                name for name, opt in choices_by_builder.items() if opt == high_opt
            ]

            matched_source = best_match[0] if best_match else None
            matched_topic = best_match[1] if best_match else None
            decision_question = best_match[2] if best_match else None

            fork_item = ForkItem(
                rank=1,  # Assigned after sorting
                slot=slot_name,
                slot_label=get_slot_label(
                    slot_name, domain=resolved_domain, template_id=clean_tmpl
                ),
                decision_question=decision_question,
                matched_source=matched_source,
                matched_topic=matched_topic,
                option_a=ForkOptionEstimate(
                    option=low_opt,
                    label=meta_a.label,
                    hours=hours_a,
                    cost=cost_a,
                    builders=builders_a,
                ),
                option_b=ForkOptionEstimate(
                    option=high_opt,
                    label=meta_b.label,
                    hours=hours_b,
                    cost=cost_b,
                    builders=builders_b,
                ),
                hours_swing=hours_swing,
                cost_swing=cost_swing,
                included=True,
            )
            candidate_entries.append((fork_item, matched_keys))

        candidate_entries.sort(
            key=lambda entry: (-entry[0].hours_swing, -entry[0].cost_swing, entry[0].slot)
        )
        selected_entries = candidate_entries[: self.top_n]
        top_forks = [
            entry[0].model_copy(update={"rank": idx + 1})
            for idx, entry in enumerate(selected_entries)
        ]

        if not top_forks and has_step2_unresolved and stability_check is None:
            synthesized = self.analyze_deterministic_fallback(
                sanitized_text="",
                confirmed=confirmed_list,
                unclear=unclear_list,
                missing=missing_list,
                hourly_rate=rate,
                domain=resolved_domain,
                template_id=clean_tmpl,
            )
            return synthesized.model_copy(
                update={
                    "builders": builder_map,
                    "builder_totals": builder_totals,
                    "filtered_noise_slots": filtered_noise_slots,
                }
            )

        covered_keys: set[tuple[Literal["unclear", "missing"], int]] = set()
        for _, keys in selected_entries:
            covered_keys.update(keys)

        remaining_unresolved_items: list[RemainingUnresolvedItem] = []
        for idx, item in enumerate(unclear_list):
            if ("unclear", idx) not in covered_keys:
                remaining_unresolved_items.append(
                    RemainingUnresolvedItem(
                        source="unclear",
                        topic=item.topic,
                        question=item.question,
                    )
                )
        for idx, item in enumerate(missing_list):
            if ("missing", idx) not in covered_keys:
                remaining_unresolved_items.append(
                    RemainingUnresolvedItem(
                        source="missing",
                        topic=item.topic,
                        question=item.question,
                    )
                )

        return ForkAnalysisResult(
            domain=resolved_domain,
            hourly_rate=rate,
            builders=builder_map,
            builder_totals=builder_totals,
            forks=top_forks,
            unstated_consensus_missing=unstated_consensus_missing,
            remaining_unresolved_items=remaining_unresolved_items,
            filtered_noise_slots=filtered_noise_slots,
            fallback_mode=resolved_fallback_mode,
        )

    def analyze_deterministic_fallback(
        self,
        *,
        sanitized_text: str,
        confirmed: list[ConfirmedItem] | None = None,
        unclear: list[UnclearItem] | None = None,
        missing: list[MissingItem] | None = None,
        hourly_rate: float = DEFAULT_HOURLY_RATE,
        domain: ProjectDomain | None = None,
        template_id: str | None = None,
    ) -> ForkAnalysisResult:
        """Build deterministic forks from Unclear/Missing scope items when LLMs fail."""
        confirmed_list = confirmed or []
        unclear_list = unclear or []
        missing_list = missing or []
        rate = float(hourly_rate) if hourly_rate > 0 else DEFAULT_HOURLY_RATE
        clean_tmpl = normalize_template_id(template_id)
        resolved_domain: ProjectDomain = domain or resolve_domain_for_template(
            clean_tmpl, sanitized_text, [item.summary for item in confirmed_list]
        )
        table = EFFORT_TABLES_BY_DOMAIN[resolved_domain]
        priority_order = _TEMPLATE_FALLBACK_PRIORITY.get(
            clean_tmpl or "", _FALLBACK_SLOT_PRIORITY[resolved_domain]
        )

        base = dict(DEFAULT_SLOTS_BY_ROLE["lean"])
        lean_dict = dict(base)
        typical_dict = dict(base)
        thorough_dict = dict(base)

        def _split_slot(slot_name: str) -> None:
            opts = table[slot_name]
            ordered = sorted(opts.keys(), key=lambda opt: (opts[opt].hours, opt))
            if len(ordered) < 2:
                return
            lean_dict[slot_name] = ordered[0]
            typical_dict[slot_name] = ordered[1] if len(ordered) >= 3 else ordered[0]
            thorough_dict[slot_name] = ordered[-1]

        covered_keys: set[tuple[Literal["unclear", "missing"], int]] = set()
        split_slots: list[str] = []
        overrides: dict[
            str,
            tuple[
                set[tuple[Literal["unclear", "missing"], int]],
                tuple[Literal["unclear", "missing"], str, str],
            ],
        ] = {}

        if unclear_list or missing_list:
            candidates: list[tuple[int, float, str, set, tuple]] = []
            for slot_name, opts in table.items():
                matched_keys, best_match = _match_slot_to_unresolved(
                    slot_name, unclear_list, missing_list, domain=resolved_domain
                )
                if best_match is None:
                    continue
                ordered = sorted(opts.keys(), key=lambda opt: (opts[opt].hours, opt))
                swing = opts[ordered[-1]].hours - opts[ordered[0]].hours
                if swing <= 0:
                    continue
                priority = 1 if best_match[0] == "unclear" else 0
                candidates.append((priority, swing, slot_name, matched_keys, best_match))

            candidates.sort(key=lambda row: (-row[0], -row[1], row[2]))
            for _, _, slot_name, matched_keys, best_match in candidates[: self.top_n]:
                _split_slot(slot_name)
                split_slots.append(slot_name)
                covered_keys.update(matched_keys)

            # Map remaining Unclear/Missing items onto unused unconfirmed slots if needed.
            if len(split_slots) < self.top_n:
                unresolved_queue: list[tuple[Literal["unclear", "missing"], int, str, str]] = [
                    ("unclear", idx, item.topic, item.question)
                    for idx, item in enumerate(unclear_list)
                    if ("unclear", idx) not in covered_keys
                ] + [
                    ("missing", idx, item.topic, item.question)
                    for idx, item in enumerate(missing_list)
                    if ("missing", idx) not in covered_keys
                ]
                available_slots = [
                    s
                    for s in priority_order
                    if s not in split_slots and not _slot_is_grounded_in_confirmed(s, confirmed_list, domain=resolved_domain)
                ] + [
                    s for s in priority_order if s not in split_slots
                ]
                for item_tuple, slot_name in zip(unresolved_queue, available_slots):
                    if len(split_slots) >= self.top_n:
                        break
                    source, idx, topic, question = item_tuple
                    _split_slot(slot_name)
                    split_slots.append(slot_name)
                    key_set = {(source, idx)}
                    covered_keys.update(key_set)
                    overrides[slot_name] = (key_set, (source, topic, question))
        else:
            # Standalone fallback when no Step 2 unclear/missing items were supplied.
            lower_text = sanitized_text.lower()
            keywords_map = SLOT_KEYWORDS_BY_DOMAIN.get(resolved_domain, {})
            text_hits = [
                slot_name
                for slot_name in priority_order
                if any(kw in lower_text for kw in keywords_map.get(slot_name, ()))
                and not _slot_is_grounded_in_confirmed(slot_name, confirmed_list, domain=resolved_domain)
            ]
            fallback_order = text_hits + [
                s
                for s in priority_order
                if s not in text_hits and not _slot_is_grounded_in_confirmed(s, confirmed_list, domain=resolved_domain)
            ] + [s for s in priority_order if s not in text_hits]
            for slot_name in fallback_order[: self.top_n]:
                _split_slot(slot_name)

        builders = BuilderRunResult(
            lean=DecisionSlots.model_validate(lean_dict),
            typical=DecisionSlots.model_validate(typical_dict),
            thorough=DecisionSlots.model_validate(thorough_dict),
            domain=resolved_domain,
        )
        return self.analyze(
            builders,
            confirmed=confirmed_list,
            unclear=unclear_list,
            missing=missing_list,
            hourly_rate=rate,
            domain=resolved_domain,
            template_id=clean_tmpl,
            fallback_mode="deterministic",
            fallback_match_overrides=overrides,
        )
