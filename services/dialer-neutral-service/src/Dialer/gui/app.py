"""Dialer AI — GUI entry point."""

from __future__ import annotations

import sys
from pathlib import Path

_root = Path(__file__).resolve().parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

from dotenv import dotenv_values
from PyQt6.QtWidgets import QApplication

from adapters.primary.gui.app_controller import AppController
from adapters.primary.gui.main_window import MainWindow


def main() -> None:
    env_path = _root / ".env"
    config = dotenv_values(str(env_path))

    app = QApplication(sys.argv)
    app.setApplicationName("Dialer AI")

    controller = AppController(dict(config))
    controller.start_async_loop()

    window = MainWindow(controller)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
