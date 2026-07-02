from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


CANDIDATE_ROOT = Path(".local") / "ddi-candidates"
PHONE_RE = re.compile(r"(?<![\w.])\+\d[\d\s().-]{7,}\d(?![\w.])")
AGENT_ID_RE = re.compile(r"\bagent_[A-Za-z0-9]{8,}\b")
PHONE_ID_RE = re.compile(r"\bphnum_[A-Za-z0-9]{8,}\b")


class DdiCandidateAnalysisError(ValueError):
    pass


@dataclass(frozen=True)
class AnalysisOutputs:
    private_analysis: dict[str, Any]
    private_shortlist: dict[str, Any]
    private_selection: dict[str, Any]
    sanitized_analysis: dict[str, Any]
    sanitized_selection: dict[str, Any]


def ensure_private_output_path(path: Path) -> Path:
    normalized = Path(path)
    parts = normalized.parts
    expected = CANDIDATE_ROOT.parts
    if len(parts) < len(expected) or tuple(parts[: len(expected)]) != expected:
        raise DdiCandidateAnalysisError("Private DDI analysis output must stay under .local/ddi-candidates")
    return normalized


def load_private_candidates(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload.get("private_phone_candidates") is not True:
        raise DdiCandidateAnalysisError("Expected private_phone_candidates=true")
    candidates = payload.get("candidates")
    if not isinstance(candidates, list):
        raise DdiCandidateAnalysisError("Private candidate payload must include a candidates list")
    return [candidate for candidate in candidates if isinstance(candidate, dict)]


def analyze_candidates(
    candidates: list[dict[str, Any]],
    *,
    selection_mode: str = "shortlist_only",
    selection_count: int = 0,
    shortlist_limit: int = 25,
) -> AnalysisOutputs:
    if selection_mode not in {"shortlist_only", "first_n"}:
        raise DdiCandidateAnalysisError("selection_mode must be shortlist_only or first_n")
    if selection_count < 0:
        raise DdiCandidateAnalysisError("selection_count must not be negative")
    if selection_count > 5:
        raise DdiCandidateAnalysisError("selection_count must be 5 or lower for staging planning")

    generated_at = datetime.now(timezone.utc).isoformat()
    enriched = [enrich_private_candidate(candidate, index + 1) for index, candidate in enumerate(candidates)]
    shortlist = build_private_shortlist(enriched, shortlist_limit=shortlist_limit)
    selected = shortlist[:selection_count] if selection_mode == "first_n" else []

    private_analysis = {
        "generated_at": generated_at,
        "private_analysis": True,
        "candidate_count": len(candidates),
        "counts": build_counts(enriched),
        "agent_buckets_private": build_private_agent_buckets(enriched),
        "safety": safety_flags(),
    }
    private_shortlist = {
        "generated_at": generated_at,
        "private_shortlist": True,
        "selection_ready": bool(shortlist),
        "shortlist_count": len(shortlist),
        "shortlist_limit": shortlist_limit,
        "candidates": shortlist,
        "safety": safety_flags(),
    }
    private_selection = {
        "generated_at": generated_at,
        "private_selected_subset": True,
        "selection_mode": selection_mode,
        "selected_count": len(selected),
        "final_selection_created": selection_mode == "first_n" and bool(selected),
        "candidates": selected,
        "safety": safety_flags(),
    }
    sanitized_analysis = {
        "generated_at": generated_at,
        "inventory_mode": "ddi_candidate_private_analysis",
        "total_phone_candidates_count": len(candidates),
        "provider_type_counts": count_by(enriched, "provider"),
        "country_region_counts": count_by(enriched, "country_region_hint"),
        "agent_association_counts": count_agent_association(enriched),
        "agent_bucket_counts": build_sanitized_agent_buckets(enriched),
        "inbound_support_counts": count_bool(enriched, "supports_inbound"),
        "outbound_support_counts": count_bool(enriched, "supports_outbound"),
        "trunk_presence_counts": count_trunk_presence(enriched),
        "status_counts": count_by(enriched, "status_hint"),
        "metadata_quality_counts": metadata_quality_counts(enriched),
        "duplicate_counts": duplicate_counts(enriched),
        "valid_looking_phone_count": sum(1 for candidate in enriched if candidate["valid_looking_phone"]),
        "shortlist_count": len(shortlist),
        "telyaco_correlation": {
            "metadata_present": False,
            "result": "not_attempted_in_analyzer",
            "correlated_candidate_count": 0,
        },
        "safety": safety_flags(),
    }
    sanitized_selection = {
        "generated_at": generated_at,
        "selection_mode": selection_mode,
        "selected_count": len(selected),
        "final_selection_created": selection_mode == "first_n" and bool(selected),
        "provider_type_counts": count_by(selected, "provider"),
        "country_region_counts": count_by(selected, "country_region_hint"),
        "agent_association_counts": count_agent_association(selected),
        "safety": safety_flags(),
    }
    return AnalysisOutputs(
        private_analysis=private_analysis,
        private_shortlist=private_shortlist,
        private_selection=private_selection,
        sanitized_analysis=sanitized_analysis,
        sanitized_selection=sanitized_selection,
    )


def enrich_private_candidate(candidate: dict[str, Any], ordinal: int) -> dict[str, Any]:
    phone_number = _string_or_none(candidate.get("phone_number"))
    phone_number_id = _string_or_none(candidate.get("phone_number_id"))
    assigned_agent = candidate.get("assigned_agent")
    enriched = dict(candidate)
    enriched["source_ordinal"] = ordinal
    enriched["valid_looking_phone"] = bool(phone_number and PHONE_RE.search(phone_number))
    enriched["missing_phone_number"] = not bool(phone_number)
    enriched["missing_phone_number_id"] = not bool(phone_number_id)
    enriched["missing_provider"] = not bool(_string_or_none(candidate.get("provider")))
    enriched["provider"] = _string_or_none(candidate.get("provider")) or "unknown"
    enriched["country_region_hint"] = (
        _string_or_none(candidate.get("country_region_hint")) or country_region_hint(phone_number)
    )
    enriched["status_hint"] = status_hint(candidate)
    enriched["agent_bucket_key"] = private_agent_bucket_key(assigned_agent)
    return enriched


def build_private_shortlist(
    candidates: list[dict[str, Any]], *, shortlist_limit: int
) -> list[dict[str, Any]]:
    ranked = sorted(
        candidates,
        key=lambda candidate: (
            not candidate.get("valid_looking_phone"),
            candidate.get("provider") != "sip_trunk",
            candidate.get("country_region_hint") != "country_code_57",
            candidate.get("source_ordinal", 0),
        ),
    )
    shortlist = []
    for rank, candidate in enumerate(ranked[:shortlist_limit], start=1):
        item = dict(candidate)
        item["shortlist_rank"] = rank
        item["selection_rationale"] = "private_planning_candidate_no_provider_mutation"
        shortlist.append(item)
    return shortlist


def build_counts(candidates: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "provider_type_counts": count_by(candidates, "provider"),
        "country_region_counts": count_by(candidates, "country_region_hint"),
        "agent_association_counts": count_agent_association(candidates),
        "inbound_support_counts": count_bool(candidates, "supports_inbound"),
        "outbound_support_counts": count_bool(candidates, "supports_outbound"),
        "trunk_presence_counts": count_trunk_presence(candidates),
        "status_counts": count_by(candidates, "status_hint"),
        "metadata_quality_counts": metadata_quality_counts(candidates),
        "duplicate_counts": duplicate_counts(candidates),
    }


def build_private_agent_buckets(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, Any]] = {}
    for candidate in candidates:
        key = candidate.get("agent_bucket_key")
        if not key:
            continue
        bucket = buckets.setdefault(
            key,
            {
                "agent_bucket_private_key": key,
                "count": 0,
                "provider_type_counts": Counter(),
                "country_region_counts": Counter(),
            },
        )
        bucket["count"] += 1
        bucket["provider_type_counts"][candidate.get("provider") or "unknown"] += 1
        bucket["country_region_counts"][candidate.get("country_region_hint") or "unknown"] += 1
    output = []
    for bucket in sorted(buckets.values(), key=lambda item: (-item["count"], item["agent_bucket_private_key"])):
        output.append(
            {
                "agent_bucket_private_key": bucket["agent_bucket_private_key"],
                "count": bucket["count"],
                "provider_type_counts": dict(sorted(bucket["provider_type_counts"].items())),
                "country_region_counts": dict(sorted(bucket["country_region_counts"].items())),
            }
        )
    return output


def build_sanitized_agent_buckets(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    private_buckets = build_private_agent_buckets(candidates)
    sanitized = []
    for index, bucket in enumerate(private_buckets, start=1):
        sanitized.append(
            {
                "agent_bucket": f"agent_bucket_{index:03d}",
                "count": bucket["count"],
                "provider_type_counts": bucket["provider_type_counts"],
                "country_region_counts": bucket["country_region_counts"],
            }
        )
    return sanitized


def count_by(candidates: list[dict[str, Any]], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for candidate in candidates:
        value = candidate.get(key)
        label = str(value) if value not in {None, ""} else "unknown"
        counts[label] = counts.get(label, 0) + 1
    return dict(sorted(counts.items()))


def count_bool(candidates: list[dict[str, Any]], key: str) -> dict[str, int]:
    counts = {"true": 0, "false": 0, "unknown": 0}
    for candidate in candidates:
        value = candidate.get(key)
        if value is True:
            counts["true"] += 1
        elif value is False:
            counts["false"] += 1
        else:
            counts["unknown"] += 1
    return counts


def count_agent_association(candidates: list[dict[str, Any]]) -> dict[str, int]:
    counts = {"assigned": 0, "unassigned": 0}
    for candidate in candidates:
        if candidate.get("has_assigned_agent"):
            counts["assigned"] += 1
        else:
            counts["unassigned"] += 1
    return counts


def count_trunk_presence(candidates: list[dict[str, Any]]) -> dict[str, int]:
    counts = {
        "inbound_and_outbound": 0,
        "inbound_only": 0,
        "outbound_only": 0,
        "none": 0,
    }
    for candidate in candidates:
        inbound = bool(candidate.get("has_inbound_trunk"))
        outbound = bool(candidate.get("has_outbound_trunk"))
        if inbound and outbound:
            counts["inbound_and_outbound"] += 1
        elif inbound:
            counts["inbound_only"] += 1
        elif outbound:
            counts["outbound_only"] += 1
        else:
            counts["none"] += 1
    return counts


def metadata_quality_counts(candidates: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "missing_phone_number": sum(1 for candidate in candidates if candidate.get("missing_phone_number")),
        "missing_phone_number_id": sum(1 for candidate in candidates if candidate.get("missing_phone_number_id")),
        "missing_provider": sum(1 for candidate in candidates if candidate.get("missing_provider")),
        "missing_country_region_hint": sum(
            1 for candidate in candidates if candidate.get("country_region_hint") == "unknown"
        ),
    }


def duplicate_counts(candidates: list[dict[str, Any]]) -> dict[str, int]:
    phones = [_string_or_none(candidate.get("phone_number")) for candidate in candidates]
    phone_ids = [_string_or_none(candidate.get("phone_number_id")) for candidate in candidates]
    return {
        "duplicate_phone_numbers": duplicate_value_count(phones),
        "duplicate_provider_phone_ids": duplicate_value_count(phone_ids),
    }


def duplicate_value_count(values: list[str | None]) -> int:
    counts = Counter(value for value in values if value)
    return sum(1 for value, count in counts.items() if value and count > 1)


def status_hint(candidate: dict[str, Any]) -> str:
    for key in ("status", "state", "phone_number_status"):
        value = _string_or_none(candidate.get(key))
        if value:
            return value
    return "unknown"


def private_agent_bucket_key(value: Any) -> str | None:
    if not isinstance(value, dict) or not value:
        return None
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def country_region_hint(phone_number: str | None) -> str:
    if not phone_number:
        return "unknown"
    compact = re.sub(r"[^\d+]", "", phone_number)
    for prefix, label in (
        ("+" + "57", "country_code_57"),
        ("+" + "1", "country_code_1"),
        ("+" + "34", "country_code_34"),
        ("+" + "52", "country_code_52"),
    ):
        if compact.startswith(prefix):
            return label
    if compact.startswith("+"):
        return "other_international"
    return "unknown"


def assert_no_sanitized_leaks(payload: dict[str, Any]) -> None:
    text = json.dumps(payload, sort_keys=True)
    if PHONE_RE.search(text):
        raise DdiCandidateAnalysisError("Sanitized output contains a phone-number-like value")
    if PHONE_ID_RE.search(text):
        raise DdiCandidateAnalysisError("Sanitized output contains a provider phone id")
    if AGENT_ID_RE.search(text):
        raise DdiCandidateAnalysisError("Sanitized output contains an agent id")


def safety_flags() -> dict[str, bool]:
    return {
        "api_key_stored": False,
        "api_key_printed": False,
        "phone_numbers_exposed_in_sanitized": False,
        "provider_ids_exposed_in_sanitized": False,
        "agent_ids_exposed_in_sanitized": False,
        "provider_mutation_executed": False,
        "outbound_call_endpoint_called": False,
        "provider_egress_for_calls": False,
        "live_calls": False,
        "sip_register_attempted": False,
    }


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _string_or_none(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analyze private DDI candidates without leaking values.")
    parser.add_argument(
        "--private-candidates",
        type=Path,
        default=CANDIDATE_ROOT / "old-phone-candidates.private.json",
    )
    parser.add_argument(
        "--private-analysis-output",
        type=Path,
        default=CANDIDATE_ROOT / "ddi-candidate-analysis.private.json",
    )
    parser.add_argument(
        "--private-shortlist-output",
        type=Path,
        default=CANDIDATE_ROOT / "ddi-candidate-shortlist.private.json",
    )
    parser.add_argument(
        "--private-selection-output",
        type=Path,
        default=CANDIDATE_ROOT / "selected-ddi-subset.private.json",
    )
    parser.add_argument("--sanitized-analysis-output", type=Path, required=True)
    parser.add_argument("--sanitized-selection-output", type=Path, required=True)
    parser.add_argument(
        "--selection-mode",
        choices=("shortlist_only", "first_n"),
        default="shortlist_only",
    )
    parser.add_argument("--selection-count", type=int, default=0)
    parser.add_argument("--shortlist-limit", type=int, default=25)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    private_candidates = ensure_private_output_path(args.private_candidates)
    private_analysis_output = ensure_private_output_path(args.private_analysis_output)
    private_shortlist_output = ensure_private_output_path(args.private_shortlist_output)
    private_selection_output = ensure_private_output_path(args.private_selection_output)
    candidates = load_private_candidates(private_candidates)
    outputs = analyze_candidates(
        candidates,
        selection_mode=args.selection_mode,
        selection_count=args.selection_count,
        shortlist_limit=args.shortlist_limit,
    )
    assert_no_sanitized_leaks(outputs.sanitized_analysis)
    assert_no_sanitized_leaks(outputs.sanitized_selection)
    write_json(private_analysis_output, outputs.private_analysis)
    write_json(private_shortlist_output, outputs.private_shortlist)
    write_json(private_selection_output, outputs.private_selection)
    write_json(args.sanitized_analysis_output, outputs.sanitized_analysis)
    write_json(args.sanitized_selection_output, outputs.sanitized_selection)
    print(
        "DDI_CANDIDATE_PRIVATE_ANALYSIS_COMPLETE "
        f"total_candidates={outputs.sanitized_analysis['total_phone_candidates_count']} "
        f"shortlist_count={outputs.sanitized_analysis['shortlist_count']} "
        f"selection_mode={outputs.sanitized_selection['selection_mode']} "
        f"selected_count={outputs.sanitized_selection['selected_count']} "
        "phone_numbers_printed=false provider_ids_printed=false provider_mutation=false"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
