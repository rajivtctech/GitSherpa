"""Entry point."""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    from PySide6.QtWidgets import QApplication

    from . import APP_ID, DISPLAY_NAME, ORG_NAME, __version__
    from .ui.help_filter import HelpEventFilter
    from .ui.main_window import MainWindow

    app = QApplication(sys.argv if argv is None else argv)
    app.setOrganizationName(ORG_NAME)
    app.setApplicationName(APP_ID)
    app.setApplicationDisplayName(DISPLAY_NAME)
    app.setApplicationVersion(__version__)
    app.setDesktopFileName(APP_ID)

    args = app.arguments()[1:]
    win = MainWindow(open_last=not args)
    if args:  # `gitsherpa /path/to/project`
        win.open_repo(args[0])
    help_filter = HelpEventFilter(app)
    help_filter.help_requested.connect(win.help.show_key)
    app.installEventFilter(help_filter)
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
