"""GUI 入口。"""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .main_window import MainWindow


def main() -> int:
    """启动桌面 GUI。"""
    app = QApplication(sys.argv)
    app.setApplicationName("Panorender")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
