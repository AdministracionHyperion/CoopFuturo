"""Shared test fixtures."""

import sys
from pathlib import Path

# Ensure the Dialer root is on sys.path for imports
_dialer_root = Path(__file__).resolve().parent.parent
if str(_dialer_root) not in sys.path:
    sys.path.insert(0, str(_dialer_root))
