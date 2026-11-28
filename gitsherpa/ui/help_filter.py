"""Application-wide event filter that drives the help panel (SPEC H-1).

Any widget with a dynamic property "helpKey" shows that help when the pointer
enters it OR when it gets keyboard focus, so the mouse is never required.
Widgets without a key inherit the nearest ancestor's key. A widget with
"helpStop" set (the help panel itself) stops the search, so moving the pointer
onto the panel to read it doesn't replace what you're reading.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Signal
from PySide6.QtWidgets import QWidget

HELP_KEY = "helpKey"
HELP_STOP = "helpStop"


def set_help(widget: QWidget, key: str) -> QWidget:
    widget.setProperty(HELP_KEY, key)
    return widget


def help_key_for(widget: QObject | None) -> str | None:
    w = widget
    while isinstance(w, QWidget):
        if w.property(HELP_STOP):
            return None
        key = w.property(HELP_KEY)
        if key:
            return str(key)
        if w.isWindow():
            return None
        w = w.parentWidget()
    return None


class HelpEventFilter(QObject):
    help_requested = Signal(str)

    _TRIGGERS = (QEvent.Type.Enter, QEvent.Type.FocusIn)

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._last: str | None = None

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802 (Qt API)
        if event.type() in self._TRIGGERS and isinstance(obj, QWidget):
            key = help_key_for(obj)
            if key and key != self._last:
                self._last = key
                self.help_requested.emit(key)
        return False  # never swallow events

    def reset(self) -> None:
        """Forget the last key, so the same key is shown again (e.g. after a level change)."""
        self._last = None
