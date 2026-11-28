"""The Help Panel (SPEC §4.1, §5)."""

from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QTextBrowser, QVBoxLayout, QWidget

from ..actions.registry import UNDO_NOTES, ActionRegistry
from ..help.catalog import HelpCatalog
from ..levels import STEP_LABELS, Level, Step
from .help_filter import HELP_STOP, set_help


def describe(key: str, registry: ActionRegistry) -> dict:
    """Title, command and safety details for a help key, for HelpCatalog.render."""
    if key.startswith("action."):
        aid = key.removeprefix("action.")
        if aid in registry:
            a = registry.get(aid)
            return {"title": a.label, "command": a.preview(), "destructive": a.destructive,
                    "undo_note": UNDO_NOTES[a.undo]}
    if key.startswith("step."):
        try:
            step = Step(int(key.split(".")[1]))
            prefix = "" if step is Step.ADVANCED else f"{int(step)}. "
            return {"title": prefix + STEP_LABELS[step]}
        except ValueError:
            pass
    if key.startswith("level."):
        try:
            return {"title": f"Level: {Level(int(key.split('.')[1])).title}"}
        except ValueError:
            pass
    return {}


class HelpPanel(QWidget):
    def __init__(self, catalog: HelpCatalog, registry: ActionRegistry,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.catalog = catalog
        self.registry = registry
        self.level = Level.BASECAMP
        self.current_key: str | None = None
        self.setProperty(HELP_STOP, True)

        self.browser = QTextBrowser(self)
        self.browser.setOpenLinks(False)
        self.browser.anchorClicked.connect(self._on_link)
        self.browser.setObjectName("helpBrowser")

        self.glossary_btn = set_help(QPushButton("Glossary", self), "ui.glossary")
        self.glossary_btn.clicked.connect(lambda: self.show_glossary())
        # The glossary button sits inside the panel but still needs its own help.
        # Its own key is found before the panel's helpStop.

        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.glossary_btn)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.addWidget(self.browser, 1)
        lay.addLayout(row)

    def set_level(self, level: Level) -> None:
        self.level = level
        if self.current_key:
            self.show_key(self.current_key)

    def show_key(self, key: str) -> None:
        self.current_key = key
        self.browser.setHtml(self.catalog.render(key, self.level, **describe(key, self.registry)))

    def show_glossary(self, term: str | None = None) -> None:
        self.browser.setHtml(self.catalog.render_glossary(term))

    def text(self) -> str:
        return self.browser.toPlainText()

    def _on_link(self, url: QUrl) -> None:
        if url.scheme() == "glossary":
            self.show_glossary(url.path() or None)
