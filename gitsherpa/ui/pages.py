"""Step workspaces for the workflow rail (SPEC §4). Steps 1-5 are live from M2."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QGridLayout, QHBoxLayout, QInputDialog, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit,
                               QPushButton, QSplitter, QStackedLayout, QVBoxLayout, QWidget)

from ..actions.registry import Action
from ..git.parsers import Status
from ..git.runner import run_git
from ..levels import STEP_LABELS, Level, Step
from ..repo import resolve_repo
from .dialogs import CloneDialog
from .help_filter import set_help
from .widgets import DiffView, FileList

if TYPE_CHECKING:
    from .main_window import MainWindow


class StepPage(QWidget):
    """Base page: title, level-dependent intro, and a 'no project open' placeholder."""

    needs_repo = True

    def __init__(self, win: MainWindow, step: Step):
        super().__init__()
        self.win = win
        self.step = step
        set_help(self, step.help_key)
        outer = QVBoxLayout(self)
        outer.addWidget(QLabel(f"<h2>{STEP_LABELS[step]}</h2>"))
        if win.level <= Level.TREKKER:
            intro = QLabel(win.catalog.plain(step.help_key, win.level))
            intro.setWordWrap(True)
            outer.addWidget(intro)
        self._stack = QStackedLayout()
        outer.addLayout(self._stack, 1)

        placeholder = QWidget()
        pl = QVBoxLayout(placeholder)
        msg = QLabel("No project is open yet. Start with step 1: create a new project, copy one "
                     "from the internet, or open one on this computer.")
        msg.setWordWrap(True)
        go = set_help(QPushButton("Go to step 1: Get a project"), "ui.goto_step1")
        go.clicked.connect(lambda: win.goto_step(Step.GET_PROJECT))
        pl.addWidget(msg)
        pl.addWidget(go, 0, Qt.AlignmentFlag.AlignLeft)
        pl.addStretch(1)
        self._stack.addWidget(placeholder)

        self.content = QWidget()
        self._stack.addWidget(self.content)
        self.build(self.content)
        self.update_state()

    def build(self, content: QWidget) -> None:  # overridden
        pass

    def button(self, action_id: str, slot) -> QPushButton:
        a: Action = self.win.registry.get(action_id)
        b = set_help(QPushButton(a.label), a.help_key)
        b.setProperty("actionId", a.id)
        b.setMinimumHeight(34)
        b.setToolTip(self.win.catalog.plain(a.help_key, max(self.win.level, a.min_level)))
        if a.destructive:
            b.setStyleSheet("QPushButton { color: #b3261e; font-weight: bold; }")
        b.clicked.connect(lambda _=False: slot())
        b.setVisible(a.visible_at(self.win.level))
        return b

    def update_state(self) -> None:
        open_ = self.win.model.is_open or not self.needs_repo
        self._stack.setCurrentIndex(1 if open_ else 0)
        if self.win.model.status is not None:
            self.on_status(self.win.model.status)

    def on_status(self, status: Status) -> None:  # overridden
        pass

    def on_branches(self, branches) -> None:  # overridden
        pass

    @property
    def run(self):
        return self.win.executor.run

    @property
    def repo(self) -> Path:
        return self.win.model.path  # type: ignore[return-value]

    def show_diff_for(self, view: DiffView, entry, staged: bool) -> None:
        if entry is None:
            view.show_message("Select a file to see what changed.")
            return
        if entry.untracked:
            view.show_new_file(self.repo / entry.path, entry.path)
            return
        args = ["diff", "--cached", "--", entry.path] if staged else ["diff", "--", entry.path]
        title = f"{entry.path} ({'ready to save' if staged else 'not picked yet'})"
        self.win.runner.start(args, lambda r: view.show_diff(r.out, title),
                              label="Show diff", quiet=True)


# ─────────────────────────────── 1 Get a project ───────────────────────────────

class ProjectPage(StepPage):
    needs_repo = False

    def build(self, content: QWidget) -> None:
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 0, 0)
        self.current = QLabel()
        self.current.setWordWrap(True)
        self.current.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.current)
        grid = QGridLayout()
        grid.addWidget(self.button("repo.init", self.create_new), 0, 0)
        grid.addWidget(self.button("repo.clone", self.clone), 0, 1)
        grid.addWidget(self.button("repo.open", self.open_existing), 1, 0)
        lay.addLayout(grid)
        lay.addWidget(QLabel("<b>Recent projects</b>"))
        self.recent = set_help(QListWidget(), "ui.recent")
        self.recent.itemActivated.connect(lambda it: self.win.open_repo(it.data(Qt.ItemDataRole.UserRole)))
        lay.addWidget(self.recent, 1)
        self.fill_recent()

    def fill_recent(self) -> None:
        self.recent.clear()
        for p in self.win.recent_projects():
            it = QListWidgetItem(f"{Path(p).name}    —    {p}")
            it.setData(Qt.ItemDataRole.UserRole, p)
            self.recent.addItem(it)
        if not self.recent.count():
            it = QListWidgetItem("(none yet)")
            it.setFlags(Qt.ItemFlag.NoItemFlags)
            self.recent.addItem(it)

    def update_state(self) -> None:
        super().update_state()
        m = self.win.model
        self.current.setText(f"<b>Current project:</b> {m.path}" if m.is_open
                             else "<i>No project open.</i>")

    def create_new(self) -> None:
        folder = self.win.pick_folder("Choose or create a folder for the new project")
        if not folder:
            return
        if resolve_repo(folder):
            self.win.executor.inform("Already a project",
                                     "That folder already keeps a history with Git, so "
                                     "GitSherpa has simply opened it.")
            self.win.open_repo(folder)
            return
        self.run("repo.init", {"folder": folder},
                 lambda r: r.ok and self.win.open_repo(folder), refresh=False)

    def clone(self) -> None:
        dlg = CloneDialog(self.win.catalog, self.win.level, str(self.win.default_parent_dir()), self.win)
        if dlg.exec() != CloneDialog.DialogCode.Accepted:
            return
        target = str(dlg.target)
        self.win.settings.setValue("lastParentDir", dlg.parent_dir.text())
        self.run("repo.clone", {"url": dlg.url.text().strip(), "folder": target},
                 lambda r: r.ok and self.win.open_repo(target), refresh=False)

    def open_existing(self) -> None:
        folder = self.win.pick_folder("Open a project folder")
        if not folder:
            return
        if self.win.open_repo(folder):
            return
        if self.win.executor.ask("Not a project yet",
                                 "This folder doesn't keep a history with Git yet.\n\n"
                                 "Start keeping history for it now? (Your files won't be changed.)"):
            self.run("repo.init", {"folder": folder},
                     lambda r: r.ok and self.win.open_repo(folder), refresh=False)


# ─────────────────────────────── 2 Choose where to work ────────────────────────

class BranchPage(StepPage):
    def build(self, content: QWidget) -> None:
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 0, 0)
        self.current = QLabel()
        lay.addWidget(self.current)
        lay.addWidget(QLabel("<b>Branches</b>"))
        self.list = set_help(QListWidget(), "ui.branch_list")
        self.list.itemActivated.connect(lambda _it: self.switch())
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        self.name = set_help(QLineEdit(), "ui.branch_name")
        self.name.setPlaceholderText("new-branch-name, e.g. fix-typo")
        self.name.returnPressed.connect(self.create)
        row.addWidget(self.name, 1)
        row.addWidget(self.button("branch.create", self.create))
        lay.addLayout(row)
        btns = QHBoxLayout()
        btns.addWidget(self.button("branch.switch", self.switch))
        btns.addWidget(self.button("branch.rename", self.rename))
        btns.addWidget(self.button("branch.delete", self.delete))
        btns.addStretch(1)
        lay.addLayout(btns)

    def on_status(self, status: Status) -> None:
        b = status.branch
        if b.detached:
            text = (f"<b>Not on any branch</b> (looking at snapshot {b.oid[:7] if b.oid else '?'}). "
                    "Start a new branch here to keep any snapshots you save.")
        elif b.unborn:
            text = f"You are on <b>{b.head}</b>, with no snapshots saved yet."
        else:
            text = f"You are working on <b>{b.head}</b>."
        self.current.setText(text)

    def on_branches(self, branches) -> None:
        sel = self.selected()
        self.list.clear()
        local = {b.name for b in branches if not b.is_remote}
        for b in branches:
            if b.is_remote:
                short = b.name.split("/", 1)[-1]
                if short in local or short == "HEAD":
                    continue
                label, name = f"{short}    (online only)", short
            else:
                label, name = (f"{b.name}    (current)" if b.is_head else b.name), b.name
                if b.ahead or b.behind:
                    label += f"    ↑{b.ahead} ↓{b.behind}"
            it = QListWidgetItem(label)
            it.setData(Qt.ItemDataRole.UserRole, name)
            it.setData(Qt.ItemDataRole.UserRole + 1, b.is_head)
            if b.is_head:
                f = it.font()
                f.setBold(True)
                it.setFont(f)
            self.list.addItem(it)
            if name == sel:
                self.list.setCurrentItem(it)

    def selected(self) -> str | None:
        it = self.list.currentItem()
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _valid_name(self, name: str) -> bool:
        r = run_git(["check-ref-format", "--branch", name], self.repo)
        if not r.ok or not name:
            self.win.executor.inform(
                "Can't use that name",
                self.win.executor.translator.explain("is not a valid branch name", self.win.level)
                or "Invalid branch name.")
            return False
        return True

    def create(self) -> None:
        name = self.name.text().strip()
        if not name:
            self.name.setFocus()
            self.win.notify("Type a name for the new branch first.")
            return
        if self._valid_name(name):
            self.run("branch.create", {"name": name},
                     lambda r: r.ok and (self.name.clear(),
                                         self.win.notify(f"Now working on new branch '{name}'.")))

    def switch(self) -> None:
        name = self.selected()
        if not name:
            self.win.notify("Select a branch in the list first.")
            return
        if name == self.win.model.current_branch:
            self.win.notify(f"You are already on '{name}'.")
            return

        def done(r):
            if r.ok:
                self.win.notify(f"Switched to '{name}'.")
            elif "overwritten" in r.err and self.win.level >= Level.TREKKER and \
                    self.win.executor.ask("Put changes aside?",
                                          "Put your unsaved changes aside (stash them) and then "
                                          f"switch to '{name}'?\n\nBring them back later from "
                                          "Advanced → Bring back."):
                self.run("stash.save", {"message": f"Before switching to {name}"},
                         lambda r2: r2.ok and self.run("branch.switch", {"name": name},
                                                       confirm=False), confirm=False)

        self.run("branch.switch", {"name": name}, done)

    def rename(self) -> None:
        old = self.selected() or self.win.model.current_branch
        if not old:
            return
        new, ok = QInputDialog.getText(self, "Rename branch", f"New name for '{old}':", text=old)
        new = new.strip()
        if ok and new and new != old and self._valid_name(new):
            self.run("branch.rename", {"old": old, "new": new})

    def delete(self) -> None:
        name = self.selected()
        if not name:
            self.win.notify("Select a branch in the list first.")
            return
        self.run("branch.delete", {"name": name})


# ─────────────────────────────── 3 Make changes ────────────────────────────────

class ChangesPage(StepPage):
    def build(self, content: QWidget) -> None:
        split = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.addWidget(QLabel("<b>Changes since the last snapshot</b>"))
        self.list = FileList("ui.changes_list")
        self.list.itemSelectionChanged.connect(self._show_selected)
        ll.addWidget(self.list, 1)
        self.empty = QLabel("No changes yet. Edit, add or delete files in your project folder "
                            "with any program. They will appear here.")
        self.empty.setWordWrap(True)
        ll.addWidget(self.empty)
        self.open_folder = set_help(QPushButton("Open project folder"), "ui.open_folder")
        self.open_folder.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.repo))))
        grid = QGridLayout()
        grid.addWidget(self.button("changes.open_editor", self.open_editor), 0, 0)
        grid.addWidget(self.open_folder, 0, 1)
        grid.addWidget(self.button("changes.discard", self.discard), 1, 0)
        grid.addWidget(self.button("changes.trash_new", self.trash_new), 1, 1)
        grid.addWidget(self.button("repo.refresh", self.win.model.refresh), 2, 0)
        ll.addLayout(grid)
        self.diff = DiffView()
        self.diff.show_headers = self.win.level >= Level.CLIMBER
        split.addWidget(left)
        split.addWidget(self.diff)
        split.setSizes([320, 520])
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(split)

    def on_status(self, status: Status) -> None:
        entries = [e for e in status.entries if e.unstaged or e.untracked or e.conflicted]
        self.list.set_entries(entries)
        self.empty.setVisible(not entries)

    def _show_selected(self) -> None:
        sel = self.list.selected_entries()
        self.show_diff_for(self.diff, sel[0] if len(sel) == 1 else None, staged=False)
        if len(sel) > 1:
            self.diff.show_message(f"{len(sel)} files selected.")

    def open_editor(self) -> None:
        for p in self.list.selected_paths() or []:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.repo / p)))
        if not self.list.selected_paths():
            self.win.notify("Select a file first.")

    def discard(self) -> None:
        sel = self.list.selected_entries()
        tracked = [e.path for e in sel if not e.untracked]
        if not sel:
            self.win.notify("Select the files whose changes you want to throw away.")
            return
        if not tracked:
            self.win.notify("These are new files. Use \"Move new file to trash\" instead.")
            return
        self.run("changes.discard", {"paths": tracked},
                 lambda r: r.ok and self.win.notify(
                     "Changes thrown away. A backup was saved, so Undo last action can bring "
                     "them back."))

    def trash_new(self) -> None:
        new = [e.path for e in self.list.selected_entries() if e.untracked]
        if not new:
            self.win.notify("Select one or more new files first.")
            return

        def perform():
            failed = [p for p in new if not self.win.move_to_trash(self.repo / p)]
            return (not failed,
                    "Couldn't move to the trash: " + ", ".join(failed) if failed else "")

        self.win.executor.run_app("changes.trash_new", perform)


# ─────────────────────────────── 4 Pick what to save ───────────────────────────

class StagePage(StepPage):
    def build(self, content: QWidget) -> None:
        top = QWidget()
        tl = QHBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)

        left = QVBoxLayout()
        left.addWidget(QLabel("<b>Changed, not picked yet</b>"))
        self.unstaged = FileList("ui.unstaged_list")
        self.unstaged.itemActivated.connect(lambda _it: self.add())
        self.unstaged.itemSelectionChanged.connect(lambda: self._show(self.unstaged, False))
        left.addWidget(self.unstaged)

        mid = QVBoxLayout()
        mid.addStretch(1)
        mid.addWidget(self.button("stage.add", self.add))
        mid.addWidget(self.button("stage.unstage", self.unstage))
        mid.addWidget(self.button("stage.all", self.add_all))
        mid.addStretch(1)

        right = QVBoxLayout()
        right.addWidget(QLabel("<b>Ready to save</b>"))
        self.staged = FileList("ui.staged_list", staged_side=True)
        self.staged.itemActivated.connect(lambda _it: self.unstage())
        self.staged.itemSelectionChanged.connect(lambda: self._show(self.staged, True))
        right.addWidget(self.staged)

        tl.addLayout(left, 1)
        tl.addLayout(mid)
        tl.addLayout(right, 1)
        self.diff = DiffView()
        self.diff.show_headers = self.win.level >= Level.CLIMBER
        split = QSplitter(Qt.Orientation.Vertical)
        split.addWidget(top)
        split.addWidget(self.diff)
        split.setSizes([260, 340])
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(split)

    def on_status(self, status: Status) -> None:
        self.unstaged.set_entries([e for e in status.entries if e.unstaged or e.untracked])
        self.staged.set_entries(status.staged)

    def _show(self, lst: FileList, staged: bool) -> None:
        sel = lst.selected_entries()
        if sel:
            other = self.staged if lst is self.unstaged else self.unstaged
            other.blockSignals(True)
            other.clearSelection()
            other.blockSignals(False)
        self.show_diff_for(self.diff, sel[0] if len(sel) == 1 else None, staged)

    def add(self) -> None:
        paths = self.unstaged.selected_paths()
        if not paths:
            self.win.notify("Select files in \"Changed, not picked yet\" first.")
            return
        self.run("stage.add", {"paths": paths})

    def unstage(self) -> None:
        paths = self.staged.selected_paths()
        if not paths:
            self.win.notify("Select files in \"Ready to save\" first.")
            return
        unborn = bool(self.win.model.status and self.win.model.status.branch.unborn)
        self.run("stage.unstage", {"paths": paths, "unborn": unborn})

    def add_all(self) -> None:
        if not self.unstaged.count():
            self.win.notify("There are no changes to add.")
            return
        self.run("stage.all")


# ─────────────────────────────── 5 Save a snapshot ─────────────────────────────

SUMMARY_SOFT, SUMMARY_HARD = 50, 72


class CommitPage(StepPage):
    def build(self, content: QWidget) -> None:
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 0, 0)
        self.ready = QLabel()
        lay.addWidget(self.ready)
        self.files = FileList("ui.commit_files", staged_side=True)
        self.files.setMaximumHeight(140)
        lay.addWidget(self.files)

        lay.addWidget(QLabel("<b>Summary</b> (one short line: what and why)"))
        row = QHBoxLayout()
        self.summary = set_help(QLineEdit(), "ui.commit_summary")
        self.summary.setPlaceholderText("e.g. Add contact page")
        self.summary.textChanged.connect(self._update)
        self.summary.returnPressed.connect(lambda: self.body.setFocus())
        self.counter = QLabel()
        row.addWidget(self.summary, 1)
        row.addWidget(self.counter)
        lay.addLayout(row)
        lay.addWidget(QLabel("<b>Details</b> (optional)"))
        self.body = set_help(QPlainTextEdit(), "ui.commit_body")
        self.body.setPlaceholderText("Anything a reader should know: why the change was needed, "
                                     "what to watch out for.")
        lay.addWidget(self.body, 1)
        self.amend = set_help(QCheckBox("Fix the last snapshot instead of saving a new one"),
                              "ui.commit_amend_toggle")
        self.amend.setVisible(self.win.registry.get("commit.amend").visible_at(self.win.level))
        self.amend.toggled.connect(self._amend_toggled)
        lay.addWidget(self.amend)
        self.amend_warning = QLabel()
        self.amend_warning.setWordWrap(True)
        self.amend_warning.setStyleSheet("color: #b3261e;")
        self.amend_warning.hide()
        lay.addWidget(self.amend_warning)
        self.save_btn = self.button("commit.create", self.save)
        lay.addWidget(self.save_btn)
        self._update()

    def on_status(self, status: Status) -> None:
        self.files.set_entries(status.staged)
        n = len(status.staged)
        changed = len([e for e in status.entries if e.unstaged or e.untracked])
        if n:
            self.ready.setText(f"<b>{n} file{'s' if n != 1 else ''} ready to save:</b>")
        elif changed:
            self.ready.setText(f"<b>Nothing picked yet.</b> {changed} changed file"
                               f"{'s' if changed != 1 else ''} not picked: GitSherpa will offer "
                               "to add them all when you save.")
        else:
            self.ready.setText("<b>Nothing to save.</b> Make some changes first (step 3).")
        self.amend.setEnabled(not status.branch.unborn)
        self._update()

    def message(self) -> str:
        summary = self.summary.text().strip()
        body = self.body.toPlainText().strip()
        return f"{summary}\n\n{body}" if body else summary

    def _update(self) -> None:
        n = len(self.summary.text())
        colour = "gray" if n <= SUMMARY_SOFT else ("#b26a00" if n <= SUMMARY_HARD else "#b3261e")
        self.counter.setText(f"<span style='color:{colour}'>{n}/{SUMMARY_SOFT}</span>")
        self.counter.setToolTip("Aim for 50 characters or fewer. Over 72 gets cut off in many tools.")
        self.save_btn.setEnabled(bool(self.summary.text().strip()))
        self.save_btn.setText("Fix last snapshot" if self.amend.isChecked() else
                              self.win.registry.get("commit.create").label)

    def _amend_toggled(self, on: bool) -> None:
        self.amend_warning.hide()
        if on and self.win.model.is_open:
            r = run_git(["log", "-1", "--format=%B"], self.repo)
            if r.ok and not self.summary.text().strip():
                summary, _, body = r.out.strip().partition("\n")
                self.summary.setText(summary)
                self.body.setPlainText(body.strip())
            shared = run_git(["merge-base", "--is-ancestor", "HEAD", "@{upstream}"], self.repo)
            if shared.returncode == 0:
                self.amend_warning.setText(
                    "The last snapshot has already been shared (pushed). Fixing it rewrites "
                    "history that other people may already have. Prefer a new snapshot instead.")
                self.amend_warning.show()
        self._update()

    # The save flow: identity -> (offer to add everything) -> commit.
    def save(self) -> None:
        if not self.summary.text().strip():
            self.summary.setFocus()
            return
        if not self.win.ensure_identity():
            return
        status = self.win.model.status
        amend = self.amend.isChecked()
        if status and not status.staged and not amend:
            changed = [e for e in status.entries if e.unstaged or e.untracked]
            if not changed:
                self.win.executor.inform("Nothing to save",
                                         "There are no changes to save. Edit some files first.")
                return
            n = len(changed)
            if not self.win.executor.ask(
                    "Add everything and save?",
                    f"Nothing is picked for this snapshot yet.\n\nAdd all {n} changed "
                    f"file{'s' if n != 1 else ''} and save them together as one snapshot?\n\n"
                    "(To save only some of them, choose No and pick files in step 4.)"):
                return
            self.run("stage.all", None, lambda r: r.ok and self._commit(amend, confirm=False),
                     confirm=False)
            return
        self._commit(amend)

    def _commit(self, amend: bool, confirm: bool = True) -> None:
        action = "commit.amend" if amend else "commit.create"

        def done(r):
            if not r.ok:
                return
            self.summary.clear()
            self.body.clear()
            self.amend.setChecked(False)
            head = run_git(["rev-parse", "--short", "HEAD"], self.repo).out.strip()
            self.win.notify(f"Snapshot saved ({head}).", success=True)

        self.run(action, {"message": self.message()}, done, confirm=confirm)


# ─────────────────────────────── 6 Share & update ──────────────────────────────

class SyncPage(StepPage):
    def build(self, content: QWidget) -> None:
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 0, 0)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(self.summary)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet("color: #b26a00;")
        lay.addWidget(self.hint)
        grid = QGridLayout()
        self.connect_btn = self.button("remote.connect", self.connect_remote)
        self.fetch_btn = self.button("sync.fetch", self.fetch)
        self.pull_btn = self.button("sync.pull", self.pull)
        self.push_btn = self.button("sync.push", self.push)
        self.publish_btn = self.button("sync.publish", self.publish)
        grid.addWidget(self.connect_btn, 0, 0)
        grid.addWidget(self.fetch_btn, 1, 0)
        grid.addWidget(self.pull_btn, 1, 1)
        grid.addWidget(self.push_btn, 2, 0)
        grid.addWidget(self.publish_btn, 2, 1)
        lay.addLayout(grid)
        lay.addStretch(1)

    # ------------------------------------------------------------ state

    def on_status(self, status: Status) -> None:
        remotes = self.win.model.remotes()
        b = status.branch
        L = self.win.level
        lines: list[str] = []
        if not remotes:
            lines.append("<b>Not connected to an online copy yet.</b> Create an empty project on "
                         "a site like GitHub, then click \"Connect to an online copy\" and paste "
                         "its address." if L <= Level.TREKKER else "<b>No remotes.</b>")
        else:
            for name, url in remotes.items():
                lines.append(f"Online copy <b>{name}</b>: <code>{url}</code>")
            if b.unborn:
                lines.append("Save your first snapshot (step 5) before sharing.")
            elif b.detached:
                lines.append("You're not on a branch, so there is nothing to share. Switch to a "
                             "branch in step 2.")
            elif not b.upstream:
                lines.append(f"Branch <b>{b.head}</b> isn't online yet. Click \"Publish this "
                             "branch\" to put it there.")
            else:
                lines.append(f"Branch <b>{b.head}</b> is paired with <b>{b.upstream}</b>.")
                if b.ahead:
                    lines.append(f"↑ <b>{b.ahead}</b> snapshot{'s' if b.ahead != 1 else ''} of "
                                 "yours not shared yet. Click \"Share my snapshots\".")
                if b.behind:
                    lines.append(f"↓ <b>{b.behind}</b> new snapshot{'s' if b.behind != 1 else ''} "
                                 "online that you don't have yet. Click \"Get updates\".")
                if not b.ahead and not b.behind:
                    lines.append("Everything is in step, as of the last check. Click \"Check for "
                                 "updates\" to look again.")
        self.summary.setText("<br>".join(lines))
        self.hint.setText(self._credential_hint(remotes))
        has_remote = bool(remotes)
        can_share = has_remote and bool(b.head) and not b.unborn
        self.connect_btn.setVisible(not has_remote)
        for btn in (self.fetch_btn, self.pull_btn):
            btn.setEnabled(has_remote)
        self.push_btn.setEnabled(can_share and bool(b.upstream))
        self.publish_btn.setVisible(can_share and not b.upstream)
        self.pull_btn.setEnabled(has_remote and bool(b.upstream))

    def _credential_hint(self, remotes: dict[str, str]) -> str:
        https = [u for u in remotes.values() if u.startswith("https://")]
        if not https:
            return ""
        # Helpers are often set per host (credential.https://github.com.helper,
        # as `gh auth setup-git` does). --get-urlmatch resolves them like git does.
        if all(self.win.model.credential_helper(u) for u in https):
            return ""
        if self.win.level >= Level.CLIMBER:
            return "credential.helper is not set: HTTPS pushes will fail to authenticate."
        return ("Signing in isn't set up on this computer, so sharing to an https:// address will "
                "probably be refused. See \"Connecting to GitHub\" in the User Guide (for "
                "GitHub: install the GitHub CLI and run `gh auth setup-git`).")

    # ------------------------------------------------------------ actions

    def _strategy(self) -> str | None:
        m = self.win.model
        return None if (m.config_get("pull.rebase") or m.config_get("pull.ff")) else "merge"

    def _matches(self, r, key: str) -> bool:
        e = self.win.executor.translator.match(r.err or r.out)
        return e is not None and e.key == key

    def connect_remote(self) -> None:
        url, ok = QInputDialog.getText(
            self, "Connect to an online copy",
            "Paste the address of the online project\n(for example "
            "https://github.com/you/project.git):")
        url = url.strip()
        if ok and url:
            self.run("remote.connect", {"url": url},
                     lambda r: r.ok and self.win.notify("Connected. Now publish your branch.",
                                                        success=True))

    def fetch(self) -> None:
        self.run("sync.fetch", {},
                 lambda r: r.ok and self.win.notify("Checked for updates.", success=True))

    def get_updates(self, then=None, remote: str | None = None, branch: str | None = None,
                    confirm: bool = True) -> None:
        """Pull, handling the two beginner traps: unrelated histories (offer to
        combine) and conflicts (the banner takes over). Calls then() on success."""
        target = {"remote": remote, "branch": branch} if remote else {}

        def finished(r):
            if r.ok:
                if then:
                    then()
                else:
                    self.win.notify("Up to date with the online copy.", success=True)
            elif self._matches(r, "unrelated_histories"):
                if self.win.executor.ask(
                        "Combine the two projects?",
                        (self.win.executor.explain(r) or "") + "\n\nCombine them now?"):
                    self.run("sync.pull_unrelated", target,
                             lambda r2: r2.ok and then and then(), confirm=False)
            elif self.win.model.operation:
                self.win.model.refresh()  # the conflict banner explains what to do
            else:
                self.win.executor.show_error(self.win.registry.get("sync.pull"), r)

        self.run("sync.pull", {"strategy": self._strategy(), **target}, finished,
                 confirm=confirm, show_errors=False)

    def pull(self) -> None:
        self.get_updates()

    def _offer_update_then(self, r, action_id: str, retry, remote=None, branch=None) -> None:
        if self._matches(r, "push_rejected"):
            if self.win.executor.ask("Get updates first?",
                                     (self.win.executor.explain(r) or "") +
                                     "\n\nGet the updates now and then share again?"):
                self.get_updates(retry, remote, branch, confirm=False)
        else:
            self.win.executor.show_error(self.win.registry.get(action_id), r)

    def push(self) -> None:
        def done(r):
            if r.ok:
                self.win.notify("Your snapshots are shared.", success=True)
            else:
                self._offer_update_then(
                    r, "sync.push", lambda: self.run("sync.push", {}, confirm=False))

        self.run("sync.push", {}, done, show_errors=False)

    def publish(self) -> None:
        remotes = self.win.model.remotes()
        branch = self.win.model.current_branch
        if not remotes or not branch:
            return
        remote = "origin" if "origin" in remotes else next(iter(remotes))
        params = {"remote": remote, "branch": branch}

        def done(r):
            if r.ok:
                self.win.notify(f"Branch '{branch}' is online.", success=True)
            else:
                self._offer_update_then(
                    r, "sync.publish",
                    lambda: self.run("sync.publish", params, done, confirm=False,
                                     show_errors=False),
                    remote, branch)

        self.run("sync.publish", params, done, show_errors=False)


# ─────────────────────────────── 8 Look back & undo ────────────────────────────

HISTORY_PAGE = 300


class HistoryPage(StepPage):
    def build(self, content: QWidget) -> None:
        from PySide6.QtWidgets import QTextBrowser, QTreeWidget

        from .widgets import GraphDelegate

        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.all_refs = set_help(QCheckBox("Show all branches"), "ui.history_all")
        self.all_refs.setVisible(self.win.level >= Level.TREKKER)
        self.all_refs.toggled.connect(lambda _on: self.reload())
        row.addWidget(self.all_refs)
        row.addStretch(1)
        self.revert_btn = self.button("history.revert", self.revert)
        row.addWidget(self.revert_btn)
        lay.addLayout(row)

        self.tree = set_help(QTreeWidget(), "ui.history_list")
        self.tree.setHeaderLabels(["Snapshot", "Who", "When", "ID"])
        self.tree.setRootIsDecorated(False)
        self.tree.setUniformRowHeights(True)
        self.tree.setItemDelegateForColumn(0, GraphDelegate(self.tree))
        self.tree.setColumnWidth(0, 460)
        self.tree.setColumnWidth(1, 140)
        self.tree.setColumnWidth(2, 120)
        self.tree.currentItemChanged.connect(lambda cur, _prev: self._select(cur))
        self.more_btn = set_help(QPushButton("Show older snapshots"), "ui.history_more")
        self.more_btn.clicked.connect(self.load_more)

        self.details = QTextBrowser()
        self.details.setOpenLinks(False)
        self.files = set_help(QListWidget(), "ui.history_files")
        self.files.currentItemChanged.connect(lambda cur, _prev: self._show_file(cur))
        self.diff = DiffView()
        self.diff.show_headers = self.win.level >= Level.CLIMBER
        left = QSplitter(Qt.Orientation.Vertical)
        left.addWidget(self.details)
        left.addWidget(self.files)
        bottom = QSplitter(Qt.Orientation.Horizontal)
        bottom.addWidget(left)
        bottom.addWidget(self.diff)
        bottom.setSizes([300, 500])
        top = QWidget()
        tl = QVBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.addWidget(self.tree, 1)
        tl.addWidget(self.more_btn, 0, Qt.AlignmentFlag.AlignLeft)
        split = QSplitter(Qt.Orientation.Vertical)
        split.addWidget(top)
        split.addWidget(bottom)
        split.setSizes([330, 300])
        lay.addWidget(split, 1)
        self._lanes: list = []
        self._loaded = 0
        self._generation = 0
        self._head_key: tuple | None = None
        self._current_oid: str | None = None

    # ------------------------------------------------------------ loading

    def on_status(self, status: Status) -> None:
        key = (status.branch.oid, status.branch.head, len(self.win.model.branches))
        if key != self._head_key:
            self._head_key = key
            self.reload()

    def on_branches(self, branches) -> None:
        key = (self._head_key[0], self._head_key[1], len(branches)) if self._head_key else None
        if key and key != self._head_key:
            self._head_key = key
            self.reload()

    def reload(self) -> None:
        self._generation += 1  # results of any load still in flight are now stale
        self.tree.clear()
        self._lanes, self._loaded = [], 0
        st = self.win.model.status
        if st is not None and st.branch.unborn and not self.all_refs.isChecked():
            self.details.setHtml("<i>No snapshots saved yet. Your first one will appear here.</i>")
            self.more_btn.hide()
            return
        self.load_more()

    def load_more(self) -> None:
        from ..git.parsers import log_args

        args = log_args(max_count=HISTORY_PAGE, skip=self._loaded, all_refs=self.all_refs.isChecked())
        gen = self._generation
        self.win.runner.start(args, lambda r: self._on_log(r, gen), label="Load history", quiet=True)

    def _on_log(self, r, gen: int) -> None:
        from datetime import datetime

        from PySide6.QtWidgets import QTreeWidgetItem

        from ..git.parsers import parse_log
        from ..graph import layout
        from .widgets import GRAPH_ROLE

        if not r.ok or gen != self._generation:
            return
        commits = parse_log(r.out)
        rows, self._lanes = layout(commits, self._lanes)
        for row in rows:
            c = row.commit
            when = datetime.fromtimestamp(c.author_time).strftime("%d %b %Y %H:%M")
            it = QTreeWidgetItem([c.subject, c.author_name, when, c.short])
            it.setData(0, GRAPH_ROLE, row)
            it.setData(0, Qt.ItemDataRole.UserRole, c)
            it.setToolTip(0, c.subject)
            self.tree.addTopLevelItem(it)
            if c.oid == self._current_oid:
                self.tree.setCurrentItem(it)
        self._loaded += len(commits)
        self.more_btn.setVisible(len(commits) == HISTORY_PAGE)
        if self.tree.currentItem() is None and self.tree.topLevelItemCount():
            self.tree.setCurrentItem(self.tree.topLevelItem(0))

    # ------------------------------------------------------------ details

    def selected_commit(self):
        it = self.tree.currentItem()
        return it.data(0, Qt.ItemDataRole.UserRole) if it else None

    def _select(self, item) -> None:
        import html as _html

        from ..git.parsers import parse_numstat

        c = item.data(0, Qt.ItemDataRole.UserRole) if item else None
        self.files.clear()
        self.diff.show_message("Select a file to see what changed in this snapshot.")
        if c is None:
            self.details.clear()
            return
        self._current_oid = c.oid
        msg = run_git(["show", "-s", "--format=%B", c.oid], self.repo).out.strip()
        from datetime import datetime
        when = datetime.fromtimestamp(c.author_time).strftime("%A %d %B %Y, %H:%M")
        parents = ", ".join(p[:7] for p in c.parents) or "none (the first snapshot)"
        self.details.setHtml(
            f"<h3>{_html.escape(c.subject)}</h3>"
            f"<pre style='white-space:pre-wrap'>{_html.escape(msg.partition(chr(10))[2].strip())}</pre>"
            f"<p><b>Saved by</b> {_html.escape(c.author_name)} &lt;{_html.escape(c.author_email)}&gt;<br>"
            f"<b>When</b> {when}<br><b>ID</b> <code>{c.oid}</code><br>"
            f"<b>Comes after</b> {parents}</p>")
        r = run_git(["show", "--format=", "--numstat", "-z", "-m", "--first-parent", c.oid],
                    self.repo)
        for fs in parse_numstat(r.stdout):
            counts = "binary" if fs.binary else f"+{fs.added} −{fs.deleted}"
            it = QListWidgetItem(f"{fs.path}    ({counts})")
            it.setData(Qt.ItemDataRole.UserRole, fs.path)
            self.files.addItem(it)
        self.revert_btn.setEnabled(not c.is_merge)
        self.revert_btn.setToolTip("Reversing a combining snapshot is an expert operation, "
                                   "not offered here yet." if c.is_merge else
                                   self.win.catalog.plain("action.history.revert",
                                                          max(self.win.level, Level.TREKKER)))

    def _show_file(self, item) -> None:
        c = self.selected_commit()
        if item is None or c is None:
            return
        path = item.data(Qt.ItemDataRole.UserRole)
        self.win.runner.start(["show", "--format=", "-m", "--first-parent", c.oid, "--", path],
                              lambda r: self.diff.show_diff(r.out, f"{path} in {c.short}"),
                              label="Show diff", quiet=True)

    def revert(self) -> None:
        c = self.selected_commit()
        if c is None:
            self.win.notify("Select a snapshot first.")
            return
        if c.is_merge:
            return

        def done(r):
            if r.ok:
                self.win.notify(f"Reversed \"{c.subject}\" with a new snapshot.", success=True)
            elif self.win.model.operation:
                self.win.model.refresh()  # the conflict banner explains what to do
            else:
                self.win.executor.show_error(self.win.registry.get("history.revert"), r)

        self.run("history.revert", {"commit": c.oid}, done, show_errors=False)


class PreviewPage(StepPage):
    """Steps not yet live (6, 7, 8, Advanced): buttons preview their command."""

    def build(self, content: QWidget) -> None:
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 0, 0)
        grid = QGridLayout()
        actions = self.win.registry.for_step(self.step, self.win.level)
        for n, a in enumerate(actions):
            grid.addWidget(self.button(a.id, lambda a=a: self.win.preview_action(a)), n // 2, n % 2)
        lay.addLayout(grid)
        if actions:
            note = QLabel("<i>These tools arrive in a later release. Clicking a button shows what "
                          "it will do and the command it will run.</i>")
        else:
            nxt = min((a.min_level for a in self.win.registry.for_step(self.step)), default=None)
            note = QLabel(f"<i>This step opens up at the {nxt.title} level.</i>" if nxt
                          else "<i>Tools for this step arrive in a later release.</i>")
        note.setWordWrap(True)
        lay.addWidget(note)
        lay.addStretch(1)


PAGE_CLASSES = {
    Step.GET_PROJECT: ProjectPage,
    Step.BRANCH: BranchPage,
    Step.CHANGES: ChangesPage,
    Step.STAGE: StagePage,
    Step.COMMIT: CommitPage,
    Step.SYNC: SyncPage,
    Step.HISTORY: HistoryPage,
}


def make_page(win: MainWindow, step: Step) -> StepPage:
    return PAGE_CLASSES.get(step, PreviewPage)(win, step)


__all__ = ["make_page", "StepPage"]
