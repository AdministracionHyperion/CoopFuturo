from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from tests.fixtures.synthetic_provider_refs import synthetic_material_values


ROOT = Path(__file__).resolve().parents[4]
SCRIPT = ROOT / "scripts" / "provider-config-resolution-rehearsal.py"


def test_provider_config_resolution_rehearsal_script_exits_zero() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0


def test_provider_config_resolution_rehearsal_outputs_pass_marker() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert "PROVIDER_CONFIG_RESOLUTION_REHEARSAL_PASSED" in result.stdout


def test_provider_config_resolution_rehearsal_output_is_sanitized() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    output = result.stdout + result.stderr

    for material in synthetic_material_values():
        assert material not in output
    assert "ELEVENLABS_API_KEY" not in output
    assert "agent_" not in output
    assert "phnum_" not in output
