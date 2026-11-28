"""Entry point."""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    args_in = sys.argv[1:] if argv is None else argv[1:]
    if args_in[:1] == ["--askpass"]:  # frozen builds: the wrapper calls the app itself
        from .askpass import main as askpass_main
        return askpass_main(args_in[1:])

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

    from pathlib import Path

    from PySide6.QtCore import QStandardPaths

    from .askpass import ensure_wrapper
    from .git import runner
    try:
        data = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
        runner.ASKPASS = str(ensure_wrapper(Path(data)))
    except OSError:
        runner.ASKPASS = None  # fall back to credential helpers only

    args = app.arguments()[1:]
    win = MainWindow(open_last=not args)
    if args:  # `gitsherpa /path/to/project`
        win.open_repo(args[0])
    help_filter = HelpEventFilter(app)
    help_filter.help_requested.connect(win.help.show_key)
    app.installEventFilter(help_filter)
    win.show()
    code = app.exec()
    # Tear down deterministically before interpreter shutdown (see tests/conftest.py).
    app.removeEventFilter(help_filter)
    win.model.close(emit=False)
    win.deleteLater()
    from PySide6.QtCore import QCoreApplication, QEvent
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    del win
    import gc
    gc.collect()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
