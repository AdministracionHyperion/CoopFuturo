#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DIALER_SRC = ROOT / "src" / "Dialer"
if str(DIALER_SRC) not in sys.path:
    sys.path.insert(0, str(DIALER_SRC))

from tools.elevenlabs_no_call_provisioning import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
