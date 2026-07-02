from __future__ import annotations

import sys
from pathlib import Path


if __name__ == "__main__":
    repo_root = Path(__file__).resolve().parents[1]
    src_root = repo_root / "src" / "Dialer"
    sys.path.insert(0, str(src_root))

    from tools.r02_functional_inbound_call import main

    raise SystemExit(main())

