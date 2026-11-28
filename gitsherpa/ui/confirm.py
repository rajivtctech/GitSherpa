"""Confirmation card (SPEC H-4): repeats the help, shows the command, asks first."""

from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QTextBrowser,
                               QVBoxLayout, QWidget)

from ..actions.registry import UNDO_NOTES, Action
from ..help.catalog import HelpCatalog
from ..levels import Level
from .help_filter import set_help


class ConfirmationCard(QDialog):
    def __init__(self, action: Action, level: Level, catalog: HelpCatalog,
                 command: str | None = None, can_execute: bool = True,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(f"{action.label}?")
        self.setMinimumWidth(480)
        self.action = action

        body = QTextBrowser(self)
        body.setOpenExternalLinks(False)
        body.setHtml(catalog.render(
            action.help_key, level, title=action.label,
            command=command or action.preview(), destructive=action.destructive,
            undo_note=UNDO_NOTES[action.undo]))

        self.skip = set_help(QCheckBox("Don't ask again for this action", self), "confirm.skip")
        # H-4 / S-1: skipping is offered from L3; for destructive actions only at L4.
        allowed = level >= (Level.SUMMIT if action.destructive else Level.CLIMBER)
        self.skip.setVisible(allowed)

        buttons = QDialogButtonBox(self)
        self.do_btn = set_help(buttons.addButton("Do it", QDialogButtonBox.ButtonRole.AcceptRole),
                               "confirm.do")
        self.cancel_btn = set_help(
            buttons.addButton("Cancel", QDialogButtonBox.ButtonRole.RejectRole), "confirm.cancel")
        if action.destructive:
            self.do_btn.setStyleSheet("QPushButton { color: white; background: #b3261e; }")
        if not can_execute:
            self.do_btn.setEnabled(False)
            self.do_btn.setToolTip("Running actions arrives in milestone M2.")
        self.cancel_btn.setDefault(True)  # the safe choice is the default
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        lay = QVBoxLayout(self)
        lay.addWidget(body, 1)
        lay.addWidget(self.skip)
        lay.addWidget(buttons)

    @property
    def dont_ask_again(self) -> bool:
        return self.skip.isVisible() and self.skip.isChecked()
