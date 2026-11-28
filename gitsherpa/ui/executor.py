"""Executor: the single path every action takes (SPEC H-4, S-2, H-7, N-3).

    confirm (by level)  ->  safety backup (if destructive)  ->  run git
    ->  refresh the repository  ->  explain any error in plain language
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMessageBox

from ..actions.registry import Action, Undo
from ..git.errors import default_translator
from ..git.runner import GitResult, format_command
from ..levels import Level
from ..safety import BackupError, backup_worktree
from .confirm import ConfirmationCard
from .dialogs import ProgressDialog

if TYPE_CHECKING:
    from .main_window import MainWindow

# Network or potentially slow actions get a progress dialog with Cancel.
LONG_RUNNING = {"repo.clone", "sync.fetch", "sync.pull", "sync.push", "sync.publish"}

Done = Callable[[GitResult], None] | None


class Executor(QObject):
    action_finished = Signal(str, object)  # action id, GitResult (or None for app actions)

    def __init__(self, window: MainWindow):
        super().__init__(window)
        self.win = window
        self.translator = default_translator()
        self.last_backup: str | None = None

    # ------------------------------------------------------------ conveniences

    @property
    def level(self) -> Level:
        return self.win.level

    def _action(self, action_id: str) -> Action:
        return self.win.registry.get(action_id)

    def preview(self, action_id: str, params: dict | None = None) -> str | None:
        a = self._action(action_id)
        return format_command(a.argv(**(params or {}))) if a.runs_git else None

    # ------------------------------------------------------------ dialogs (patched in tests)

    def confirm(self, action: Action, params: dict) -> bool:
        if not action.needs_confirmation(self.level, self.win.skipped):
            return True
        card = ConfirmationCard(action, self.level, self.win.catalog,
                                command=self.preview(action.id, params), parent=self.win)
        if card.exec() != ConfirmationCard.DialogCode.Accepted:
            return False
        if card.dont_ask_again:
            self.win.remember_skip(action.id)
        return True

    def ask(self, title: str, text: str) -> bool:
        box = QMessageBox(QMessageBox.Icon.Question, title, text,
                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self.win)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        return box.exec() == QMessageBox.StandardButton.Yes

    def inform(self, title: str, text: str) -> None:
        QMessageBox.information(self.win, title, text)

    def show_error(self, action: Action, result: GitResult) -> None:
        raw = (result.err or result.out).strip()
        explained = self.translator.explain(raw, self.level)
        box = QMessageBox(QMessageBox.Icon.Warning, f"{action.label}: didn't work", "", parent=self.win)
        if self.level >= Level.CLIMBER:
            box.setText(raw or f"git exited with code {result.returncode}")
            if explained:
                box.setInformativeText(explained)
        else:
            box.setText(explained or "Git reported a problem. The details below show exactly "
                                     "what it said.")
            if raw:
                box.setDetailedText(f"$ {result.display}\n\n{raw}")
        box.exec()

    def explain(self, result: GitResult) -> str | None:
        return self.translator.explain((result.err or result.out), self.level)

    # ------------------------------------------------------------ running

    def run(self, action_id: str, params: dict | None = None, on_done: Done = None, *,
            confirm: bool = True, cwd: str | None = None, refresh: bool = True,
            show_errors: bool = True) -> bool:
        """Run a git action. Returns False if it didn't start (cancelled or no backup)."""
        action = self._action(action_id)
        params = dict(params or {})
        if not action.runs_git:
            raise ValueError(f"{action_id} is an app action: use run_app()")
        if confirm and not self.confirm(action, params):
            return False
        if action.undo is Undo.SAFETY_REF and not self._backup(action, params):
            return False

        progress: ProgressDialog | None = None

        def done(result: GitResult) -> None:
            if progress is not None:
                progress.accept()
                progress.deleteLater()
            if refresh:
                self.win.model.refresh()
            if not result.ok and show_errors and not result.cancelled:
                self.show_error(action, result)
            self.action_finished.emit(action.id, result)
            if on_done is not None:
                on_done(result)

        proc = self.win.runner.start(action.argv(**params), done, label=action.label, cwd=cwd)
        if action.id in LONG_RUNNING:
            progress = ProgressDialog(action.label, self.win)
            proc.progress.connect(progress.add_line)
            progress.cancel_btn.clicked.connect(proc.cancel)
            progress.open()
        return True

    def run_app(self, action_id: str, perform: Callable[[], tuple[bool, str]],
                *, confirm: bool = True) -> bool:
        """Run an app-level action (no git command): confirm, perform, report."""
        action = self._action(action_id)
        if confirm and not self.confirm(action, {}):
            return False
        ok, message = perform()
        if not ok and message:
            self.inform(f"{action.label}: didn't work", message)
        self.win.model.refresh()
        self.action_finished.emit(action.id, None)
        return ok

    def _backup(self, action: Action, params: dict) -> bool:
        model = self.win.model
        if not model.is_open:
            return True
        paths = params.get("paths", ())
        paths = [paths] if isinstance(paths, str) else list(paths)
        unborn = bool(model.status and model.status.branch.unborn)
        try:
            self.last_backup = backup_worktree(
                lambda args: model.run_sync(args, f"Safety backup before {action.label}"),
                model.path, action.id, paths, unborn)
        except BackupError as e:
            self.inform("Stopped for safety",
                        "GitSherpa couldn't make a backup before this action, so it did nothing.\n\n"
                        f"Reason: {e}")
            return False
        return True
