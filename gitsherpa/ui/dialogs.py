"""Dialogs: clone, identity, progress."""

from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout,
                               QLabel, QLineEdit, QPlainTextEdit, QPushButton, QRadioButton,
                               QVBoxLayout, QWidget)

from ..help.catalog import HelpCatalog
from ..levels import Level
from .help_filter import set_help
from .widgets import mono_font


def _buttons(dialog: QDialog, ok_text: str) -> QDialogButtonBox:
    box = QDialogButtonBox(dialog)
    ok = set_help(box.addButton(ok_text, QDialogButtonBox.ButtonRole.AcceptRole), "ui.dialog_ok")
    set_help(box.addButton("Cancel", QDialogButtonBox.ButtonRole.RejectRole), "ui.dialog_cancel")
    ok.setDefault(True)
    box.accepted.connect(dialog.accept)
    box.rejected.connect(dialog.reject)
    return box


def _intro(catalog: HelpCatalog, key: str, level: Level) -> QLabel:
    lab = QLabel(catalog.plain(key, level))
    lab.setWordWrap(True)
    return lab


def folder_name_from_url(url: str) -> str:
    """'https://github.com/user/My-Repo.git' -> 'My-Repo'."""
    tail = re.split(r"[/:\\]", url.strip().rstrip("/"))[-1] if url.strip() else ""
    return tail.removesuffix(".git")


class CloneDialog(QDialog):
    def __init__(self, catalog: HelpCatalog, level: Level, default_parent: str,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Copy a project from the internet")
        self.setMinimumWidth(560)
        self.url = set_help(QLineEdit(self), "ui.clone_url")
        self.url.setPlaceholderText("https://github.com/someone/project.git")
        self.parent_dir = set_help(QLineEdit(default_parent, self), "ui.clone_parent")
        browse = set_help(QPushButton("Browse…", self), "ui.clone_browse")
        browse.clicked.connect(self._browse)
        self.name = set_help(QLineEdit(self), "ui.clone_name")
        self._name_edited = False
        self.name.textEdited.connect(lambda _t: setattr(self, "_name_edited", True))
        self.url.textChanged.connect(self._suggest_name)
        self.where = QLabel(self)
        self.where.setWordWrap(True)
        for w in (self.url, self.parent_dir, self.name):
            w.textChanged.connect(self._update)

        row = QHBoxLayout()
        row.addWidget(self.parent_dir, 1)
        row.addWidget(browse)
        form = QFormLayout()
        form.addRow("Web address:", self.url)
        form.addRow("Put it inside:", row)
        form.addRow("Folder name:", self.name)
        self.box = _buttons(self, "Copy project")
        lay = QVBoxLayout(self)
        if level <= Level.TREKKER:
            lay.addWidget(_intro(catalog, "action.repo.clone", level))
        lay.addLayout(form)
        lay.addWidget(self.where)
        lay.addWidget(self.box)
        self._update()

    def _browse(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Choose where to put the project",
                                             self.parent_dir.text())
        if d:
            self.parent_dir.setText(d)

    def _suggest_name(self, url: str) -> None:
        if not self._name_edited:
            self.name.setText(folder_name_from_url(url))

    @property
    def target(self) -> Path:
        return Path(self.parent_dir.text()).expanduser() / self.name.text().strip()

    def _update(self) -> None:
        ok = bool(self.url.text().strip() and self.name.text().strip()
                  and Path(self.parent_dir.text()).expanduser().is_dir())
        exists = ok and self.target.is_dir() and any(self.target.iterdir())
        if exists:
            self.where.setText("<span style='color:#b3261e'>That folder already exists and isn't "
                               "empty. Choose another name.</span>")
            ok = False
        else:
            self.where.setText(f"The project will be copied to: <b>{self.target}</b>" if ok else "")
        self.box.buttons()[0].setEnabled(ok)


class IdentityDialog(QDialog):
    """Name and email for snapshots (SPEC F-11, the identity part)."""

    def __init__(self, catalog: HelpCatalog, level: Level, name: str = "", email: str = "",
                 repo_open: bool = True, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Your name and email")
        self.setMinimumWidth(480)
        self.name = set_help(QLineEdit(name, self), "ui.identity_name")
        self.name.setPlaceholderText("Asha Verma")
        self.email = set_help(QLineEdit(email, self), "ui.identity_email")
        self.email.setPlaceholderText("asha@example.com")
        self.global_scope = set_help(QRadioButton("All my projects", self), "ui.identity_scope")
        self.local_scope = set_help(QRadioButton("This project only", self), "ui.identity_scope")
        self.global_scope.setChecked(True)
        self.local_scope.setEnabled(repo_open)
        form = QFormLayout()
        form.addRow("Name:", self.name)
        form.addRow("Email:", self.email)
        scope = QHBoxLayout()
        scope.addWidget(self.global_scope)
        scope.addWidget(self.local_scope)
        scope.addStretch(1)
        form.addRow("Use for:", scope)
        self.box = _buttons(self, "Save")
        lay = QVBoxLayout(self)
        lay.addWidget(_intro(catalog, "action.config.identity", level))
        lay.addLayout(form)
        lay.addWidget(self.box)
        for w in (self.name, self.email):
            w.textChanged.connect(self._update)
        self._update()

    def _update(self) -> None:
        ok = bool(self.name.text().strip()) and "@" in self.email.text()
        self.box.buttons()[0].setEnabled(ok)

    @property
    def scope_flag(self) -> str:
        return "--global" if self.global_scope.isChecked() else "--local"


class ProgressDialog(QDialog):
    """Shows git's progress lines for long operations, with Cancel (SPEC N-3)."""

    def __init__(self, title: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(520)
        self.label = QLabel("Working…", self)
        self.lines = QPlainTextEdit(self)
        self.lines.setReadOnly(True)
        self.lines.setFont(mono_font())
        self.lines.setMaximumBlockCount(200)
        self.cancel_btn = set_help(QPushButton("Cancel", self), "ui.progress_cancel")
        lay = QVBoxLayout(self)
        lay.addWidget(self.label)
        lay.addWidget(self.lines, 1)
        lay.addWidget(self.cancel_btn)

    def add_line(self, line: str) -> None:
        self.label.setText(line)
        self.lines.appendPlainText(line)
