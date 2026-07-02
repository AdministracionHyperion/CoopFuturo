from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DIALER_SRC = ROOT / "src" / "Dialer"
if str(DIALER_SRC) not in sys.path:
    sys.path.insert(0, str(DIALER_SRC))

from core.domain.secrets.gcp.gcp_secret_manager_rehearsal import (  # noqa: E402
    run_gcp_secret_manager_resolution_rehearsal,
)


def main() -> int:
    try:
        result = run_gcp_secret_manager_resolution_rehearsal()
    except Exception:  # noqa: BLE001
        print("GCP_SECRET_MANAGER_RESOLUTION_REHEARSAL_FAILED")
        print("validation failed")
        return 1
    print(result.safe_summary())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
