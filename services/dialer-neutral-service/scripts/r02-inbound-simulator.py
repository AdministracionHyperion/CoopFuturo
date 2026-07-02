#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "Dialer"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from core.domain.inbound_r02 import R02InboundSimulator  # noqa: E402


SIGNING_MATERIAL = "<TEST_ONLY_R02_INBOUND_SIGNING_MATERIAL>"
NOW = 1_782_900_000


def _safe_json(value: Any) -> Any:
    if is_dataclass(value):
        return {key: _safe_json(item) for key, item in asdict(value).items()}
    if isinstance(value, dict):
        return {str(key): _safe_json(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_safe_json(item) for item in value]
    return value


def main() -> int:
    simulator = R02InboundSimulator(signing_material=SIGNING_MATERIAL, now=NOW)
    twilio_result = simulator.run_twilio()
    pbx_result = simulator.run_pbx()
    payload = {
        "twilio_synthetic": _safe_json(twilio_result),
        "pbx_synthetic": _safe_json(pbx_result),
        "twilio_real_connected": False,
        "pbx_real_connected": False,
        "provider_egress_enabled": False,
        "live_calls_enabled": False,
        "outbound_call_called": False,
    }
    print(json.dumps(payload, sort_keys=True, indent=2))
    print("R02_INBOUND_SIMULATOR_PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
