from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.ddi_candidate_private_analyzer import (
    DdiCandidateAnalysisError,
    analyze_candidates,
    assert_no_sanitized_leaks,
    ensure_private_output_path,
    load_private_candidates,
    main,
)


def _candidate() -> dict[str, object]:
    return {
        "phone_number": "+" + "573001112233",
        "phone_number_id": "phnum_" + ("A" * 12),
        "provider": "sip_trunk",
        "supports_inbound": True,
        "supports_outbound": True,
        "has_assigned_agent": True,
        "assigned_agent": {"agent_id": "agent_" + ("B" * 12), "name": "Private Agent"},
        "has_inbound_trunk": True,
        "has_outbound_trunk": True,
        "country_region_hint": "country_code_57",
    }


def test_private_paths_must_stay_under_local_ddi_candidates() -> None:
    with pytest.raises(DdiCandidateAnalysisError):
        ensure_private_output_path(Path("exports/selected.private.json"))

    allowed = ensure_private_output_path(Path(".local/ddi-candidates/selected.private.json"))
    assert allowed.as_posix().startswith(".local/ddi-candidates")


def test_load_private_candidates_requires_private_marker(tmp_path: Path) -> None:
    source = tmp_path / "bad.json"
    source.write_text(json.dumps({"candidates": []}), encoding="utf-8")

    with pytest.raises(DdiCandidateAnalysisError):
        load_private_candidates(source)


def test_sanitized_analysis_does_not_expose_phone_or_provider_ids() -> None:
    outputs = analyze_candidates([_candidate()], selection_mode="first_n", selection_count=1)
    sanitized_text = json.dumps(outputs.sanitized_analysis) + json.dumps(outputs.sanitized_selection)
    agent = "agent_" + ("B" * 12)

    assert "+" + "573001112233" not in sanitized_text
    assert "phnum_" not in sanitized_text
    assert agent not in sanitized_text
    assert outputs.sanitized_analysis["total_phone_candidates_count"] == 1
    assert outputs.sanitized_analysis["provider_type_counts"] == {"sip_trunk": 1}
    assert outputs.sanitized_selection["selected_count"] == 1
    assert outputs.sanitized_selection["safety"]["provider_mutation_executed"] is False


def test_private_shortlist_keeps_values_private() -> None:
    outputs = analyze_candidates([_candidate()])
    private_text = json.dumps(outputs.private_shortlist)

    assert "+" + "573001112233" in private_text
    assert "phnum_" in private_text
    assert outputs.sanitized_selection["selected_count"] == 0
    assert outputs.sanitized_selection["final_selection_created"] is False


def test_first_n_selection_is_capped_to_five() -> None:
    with pytest.raises(DdiCandidateAnalysisError):
        analyze_candidates([_candidate()], selection_mode="first_n", selection_count=6)


def test_sanitized_leak_guard_rejects_real_values() -> None:
    with pytest.raises(DdiCandidateAnalysisError):
        assert_no_sanitized_leaks({"unsafe": "phnum_" + ("C" * 12)})


def test_cli_writes_private_and_sanitized_outputs_without_printing_values(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    private_source = Path(".local/ddi-candidates/old-phone-candidates.private.json")
    private_source.parent.mkdir(parents=True)
    private_source.write_text(
        json.dumps({"private_phone_candidates": True, "candidates": [_candidate()]}),
        encoding="utf-8",
    )
    sanitized_analysis = tmp_path / "sanitized" / "analysis.json"
    sanitized_selection = tmp_path / "sanitized" / "selection.json"

    exit_code = main(
        [
            "--sanitized-analysis-output",
            str(sanitized_analysis),
            "--sanitized-selection-output",
            str(sanitized_selection),
            "--selection-mode",
            "shortlist_only",
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "+" + "573001112233" not in captured.out
    assert "phnum_" not in captured.out
    assert Path(".local/ddi-candidates/ddi-candidate-analysis.private.json").exists()
    assert Path(".local/ddi-candidates/ddi-candidate-shortlist.private.json").exists()
    assert Path(".local/ddi-candidates/selected-ddi-subset.private.json").exists()
    assert "phnum_" not in sanitized_analysis.read_text(encoding="utf-8")
    assert "agent_" + ("B" * 12) not in sanitized_selection.read_text(encoding="utf-8")
