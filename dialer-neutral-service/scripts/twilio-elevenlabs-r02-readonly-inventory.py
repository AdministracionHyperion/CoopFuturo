#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "Dialer"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from tools.twilio_elevenlabs_r02_readonly_inventory import main


if __name__ == "__main__":
    raise SystemExit(main())
