"""Executor: the single path every action takes (SPEC H-4, S-2, H-7, N-3).

    confirm (by level)  ->  safety backup (if destructive)  ->  run git
    ->  refresh the repository  ->  explain any error in plain language
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMessageBox

from ..actions.registry import Action, Effect, Undo
from ..git.errors import default_translator
from ..git.runner import GitResult, format_command
from ..levels import Level
from ..safety import BackupError, backup_worktree
from ..undo import (INDEX_ACTIONS, UNDOABLE_BARRIERS, NotUndoable, StateChanged, UndoEntry,
                    index_tree, plan_undo, snapshot)
from .confirm import ConfirmationCard
from .dialogs import ProgressDialog

if TYPE_CHECKING:
    from .main_window import MainWindow

# Network or potentially slow actions get a progress dialog with Cancel.
LONG_RUNNING = {"repo.clone", "sync.fetch", "sync.pull", "sync.push", "sync.publish"}

Done = Callable[[GitResult], None] | None


MAX_UNDO = 50


class Executor(QObject):
    action_finished = Signal(str, object)  # action id, GitResult (or None for app actions)
    undo_changed = Signal()

    def __init__(self, window: MainWindow):
        super().__init__(window)
        self.win = window
        self.translator = default_translator()
        self.last_backup: str | None = None
        self.undo_stack: list[UndoEntry] = []
        self.in_flight = 0  # actions started but not finished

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
            show_errors: bool = True, input_bytes: bytes | None = None,
            env: dict[str, str] | None = None) -> bool:
        """Run a git action. Returns False if it didn't start (cancelled or no backup)."""
        action = self._action(action_id)
        params = dict(params or {})
        if not action.runs_git:
            raise ValueError(f"{action_id} is an app action: use run_app()")
        if confirm and not self.confirm(action, params):
            return False
        self.last_backup = None
        if action.undo is Undo.SAFETY_REF and not self._backup(action, params):
            return False
        entry = self._begin_undo(action, params)

        progress: ProgressDialog | None = None

        def done(result: GitResult) -> None:
            self.in_flight -= 1
            if progress is not None:
                progress.accept()
                progress.deleteLater()
            if entry is not None:
                self._finish_undo(entry, result)
            if refresh:
                self.win.model.refresh()
            if not result.ok and show_errors and not result.cancelled:
                self.show_error(action, result)
            self.action_finished.emit(action.id, result)
            if on_done is not None:
                on_done(result)

        self.in_flight += 1
        proc = self.win.runner.start(action.argv(**params), done, label=action.label, cwd=cwd,
                                     input_bytes=input_bytes, env=env)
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
        if ok and action.id in UNDOABLE_BARRIERS and self.win.model.is_open:
            self._push(UndoEntry(action.id, action.label, {}, snapshot(self._quiet_run)))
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
        if action.id == "stash.drop":  # pin the stash commit itself
            from ..safety import backup_commit
            try:
                self.last_backup = backup_commit(
                    lambda args: model.run_sync(args, f"Safety backup before {action.label}"),
                    params["ref"], action.id)
            except BackupError as e:
                self.inform("Stopped for safety", f"Couldn't back up first, so nothing was done.\n\n{e}")
                return False
            return True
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

    # ------------------------------------------------------------ undo (SPEC S-4)

    def _quiet_run(self, args: list[str]) -> GitResult:
        from ..git.runner import run_git
        return run_git(args, self.win.model.path, git=self.win.runner.git)

    def _begin_undo(self, action: Action, params: dict) -> UndoEntry | None:
        model = self.win.model
        if not model.is_open or action.effect is Effect.READ_ONLY:
            return None
        entry = UndoEntry(action.id, action.label, dict(params), snapshot(self._quiet_run),
                          backup=self.last_backup)
        if action.id in INDEX_ACTIONS:
            entry.index_tree = index_tree(self._quiet_run)
        if action.id == "branch.delete":
            r = self._quiet_run(["rev-parse", "-q", "--verify", f"refs/heads/{params['name']}"])
            entry.extra["oid"] = r.out.strip() if r.ok else None
        elif action.id == "tag.delete":
            r = self._quiet_run(["rev-parse", "-q", "--verify", f"refs/tags/{params['name']}"])
            entry.extra["oid"] = r.out.strip() if r.ok else None
        elif action.id in ("remote.remove", "remote.set_url"):
            r = self._quiet_run(["remote", "get-url", params["name"]])
            entry.extra["url"] = r.out.strip() if r.ok else None
        elif action.id in ("config.set", "config.unset"):
            r = self._quiet_run(["config", params["scope"], "--get", params["key"]])
            entry.extra["old"] = r.out.rstrip("\n") if r.ok else None
        elif action.id == "stash.drop":
            r = self._quiet_run(["rev-parse", "-q", "--verify", params["ref"]])
            entry.extra["oid"] = r.out.strip() if r.ok else None
            entry.extra["message"] = self._quiet_run(["log", "-1", "--format=%s",
                                                       params["ref"]]).out.strip()
        return entry

    def _finish_undo(self, entry: UndoEntry, result: GitResult) -> None:
        if not result.ok or not self.win.model.is_open:
            return
        entry.after = snapshot(self._quiet_run)
        self._push(entry)

    def _push(self, entry: UndoEntry) -> None:
        self.undo_stack.append(entry)
        del self.undo_stack[:-MAX_UNDO]
        self.undo_changed.emit()

    def clear_undo(self) -> None:
        self.undo_stack.clear()
        self.undo_changed.emit()

    @property
    def undo_label(self) -> str | None:
        return self.undo_stack[-1].label if self.undo_stack else None

    def undo_last(self, on_done: Callable[[bool], None] | None = None) -> bool:
        """Reverse the most recent action. Returns False if nothing was started."""
        if self.in_flight:
            # The newest entry isn't recorded until the running action finishes;
            # undoing now would reverse the wrong thing.
            self.win.notify("Wait for the current action to finish, then undo.")
            return False
        if not self.undo_stack or not self.win.model.is_open:
            self.inform("Nothing to undo", "There's nothing GitSherpa can undo right now.")
            return False
        entry = self.undo_stack[-1]
        try:
            plan = plan_undo(entry, snapshot(self._quiet_run))
        except NotUndoable as e:
            if not isinstance(e, StateChanged):
                self.undo_stack.pop()  # explained once; the next Undo looks further back
                self.undo_changed.emit()
            self.inform(f"Can't undo \"{entry.label}\"", str(e))
            return False
        if self.level <= Level.TREKKER and not self.ask(f"Undo \"{entry.label}\"?", plan.description):
            return False
        if plan.needs_backup:
            try:
                backup_worktree(lambda a: self.win.model.run_sync(a, "Safety backup before undo"),
                                self.win.model.path, "undo")
            except BackupError as e:
                self.inform("Stopped for safety", f"Couldn't back up first, so nothing was done.\n\n{e}")
                return False
        self.undo_stack.pop()
        self.undo_changed.emit()

        def finished(ok: bool) -> None:
            self.win.model.refresh()
            if ok:
                self.win.notify(f"Undone: {entry.label}", success=True)
            if on_done is not None:
                on_done(ok)

        self.run_steps(plan.steps, f"Undo: {entry.label}", finished)
        return True

    def run_steps(self, steps: list[list[str]], label: str,
                  on_done: Callable[[bool], None] | None = None) -> None:
        """Run git commands one after another, stopping at the first failure."""
        steps = list(steps)
        self.in_flight += 1  # counts as one action until the last step finishes

        def next_step(prev: GitResult | None = None) -> None:
            if prev is not None and not prev.ok:
                self.in_flight -= 1
                self.inform(f"{label}: didn't work",
                            (self.explain(prev) or "") + "\n\n" + (prev.err or prev.out).strip())
                if on_done:
                    on_done(False)
                return
            if not steps:
                self.in_flight -= 1
                if on_done:
                    on_done(True)
                return
            self.win.runner.start(steps.pop(0), next_step, label=label)

        next_step()
