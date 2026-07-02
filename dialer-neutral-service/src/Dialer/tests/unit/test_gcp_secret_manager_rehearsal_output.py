from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from tests.fixtures.synthetic_gcp_secret_refs import synthetic_gcp_material_values


ROOT = Path(__file__).resolve().parents[4]
SCRIPT = ROOT / "scripts" / "gcp-secret-manager-resolution-rehearsal.py"


def _run_script() -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )


def test_script_exits_zero() -> None:
    result = _run_script()

    assert result.returncode == 0


def test_output_contains_pass_marker() -> None:
    result = _run_script()

    assert "GCP_SECRET_MANAGER_RESOLUTION_REHEARSAL_PASSED" in result.stdout


def test_output_does_not_contain_test_only_values() -> None:
    result = _run_script()
    output = result.stdout + result.stderr

    for material in synthetic_gcp_material_values():
        assert material not in output
    assert "TEST_ONLY" not in output


def test_output_does_not_contain_api_key_like_text() -> None:
    output = _run_script().stdout

    assert "sk-" not in output
    assert "xi_" not in output
    assert "ELEVENLABS_API_KEY" not in output


def test_output_does_not_contain_provider_ids() -> None:
    output = _run_script().stdout

    assert "agent_" not in output
    assert "phnum_" not in output


def test_output_reports_disabled_egress_and_live_calls() -> None:
    output = _run_script().stdout

    assert "provider_egress_allowed=false" in output
    assert "live_calls_allowed=false" in output
    assert "secret_values_exposed=false" in output
