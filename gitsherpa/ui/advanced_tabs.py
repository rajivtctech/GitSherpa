"""Advanced drawer tabs for Climber and Summit (SPEC F-22 reflog, F-24 to F-27)."""

from __future__ import annotations

import re
import shlex
from datetime import datetime
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QInputDialog,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit,
                               QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from ..git.parsers import (REFLOG_ARGS, Status, parse_config, parse_reflog, parse_submodules,
                           parse_worktrees)
from ..git.runner import run_git
from ..gitignore_templates import TEMPLATES, append_template
from ..levels import Level
from .help_filter import set_help
from .widgets import mono_font

if TYPE_CHECKING:
    from .pages import AdvancedPage

UR = Qt.ItemDataRole.UserRole


class _Tab(QWidget):
    help_key = "ui.advanced_tabs"

    def __init__(self, page: AdvancedPage):
        super().__init__()
        self.page = page
        self.win = page.win
        set_help(self, self.help_key)
        self.build()

    def build(self) -> None:  # overridden
        pass

    def on_status(self, status: Status) -> None:  # overridden
        pass

    @property
    def repo(self):
        return self.win.model.path

    def git(self, *args: str):
        return run_git(list(args), self.repo, git=self.win.runner.git)

    def button(self, action_id: str, slot) -> QPushButton:
        return self.page.button(action_id, slot)


# ─────────────────────────────── Recent positions (reflog) ─────────────────────

class ReflogTab(_Tab):
    help_key = "ui.reflog_tab"

    def build(self) -> None:
        lay = QVBoxLayout(self)
        intro = QLabel("Every position your HEAD has been at recently, newest first, even after "
                       "resets, rebases or deleted branches. Make a branch at an entry to recover it.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.list = set_help(QListWidget(), "ui.reflog_list")
        self.list.setFont(mono_font())
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        row.addWidget(self.button("reflog.branch_here", self.branch_here))
        self.move_btn = set_help(QPushButton("Move branch here…"), "ui.reset_button")
        self.move_btn.clicked.connect(self.move_here)
        row.addWidget(self.move_btn)
        row.addStretch(1)
        lay.addLayout(row)
        self._head = None

    def on_status(self, status: Status) -> None:
        if status.branch.oid == self._head and self.list.count():
            return
        self._head = status.branch.oid
        self.list.clear()
        for e in parse_reflog(self.git(*REFLOG_ARGS).out):
            when = datetime.fromtimestamp(e.time).strftime("%d %b %H:%M")
            it = QListWidgetItem(f"{e.selector:<10} {e.oid[:7]}  {when}  {e.subject}")
            it.setData(UR, e)
            self.list.addItem(it)

    def selected(self):
        it = self.list.currentItem()
        return it.data(UR) if it else None

    def branch_here(self) -> None:
        e = self.selected()
        if e is None:
            self.win.notify("Select an entry first.")
            return
        name, ok = QInputDialog.getText(self, "Create a branch here",
                                        f"Branch name for {e.oid[:7]}:", text="recovered")
        if ok and name.strip():
            self.page.run("reflog.branch_here", {"name": name.strip(), "commit": e.oid})

    def move_here(self) -> None:
        from .dialogs import ResetDialog

        e = self.selected()
        if e is None:
            self.win.notify("Select an entry first.")
            return
        dlg = self.win.make_dialog(ResetDialog, self.win.catalog, self.win.level,
                                   f"{e.oid[:7]} ({e.subject})")
        if dlg.exec() == ResetDialog.DialogCode.Accepted:
            self.page.run(dlg.action_id, {"commit": e.oid})


# ─────────────────────────────── .gitignore and settings ───────────────────────

class IgnoreSettingsTab(_Tab):
    help_key = "ui.settings_tab"

    def build(self) -> None:
        lay = QHBoxLayout(self)
        left = QVBoxLayout()
        left.addWidget(QLabel("<b>.gitignore</b> (files Git should never pick up)"))
        self.editor = set_help(QPlainTextEdit(), "ui.gitignore_editor")
        self.editor.setFont(mono_font())
        left.addWidget(self.editor, 1)
        row = QHBoxLayout()
        self.template = set_help(QComboBox(), "ui.gitignore_template")
        self.template.addItems(sorted(TEMPLATES))
        add = set_help(QPushButton("Add template"), "ui.gitignore_add")
        add.clicked.connect(self.add_template)
        row.addWidget(self.template, 1)
        row.addWidget(add)
        row.addWidget(self.button("gitignore.save", self.save))
        left.addLayout(row)
        lay.addLayout(left, 1)

        right = QVBoxLayout()
        right.addWidget(QLabel("<b>Git settings</b> (git config)"))
        self.table = set_help(QTreeWidget(), "ui.config_list")
        self.table.setHeaderLabels(["Scope", "Setting", "Value"])
        self.table.setRootIsDecorated(False)
        self.table.setColumnWidth(0, 70)
        self.table.setColumnWidth(1, 200)
        self.table.currentItemChanged.connect(self._pick)
        right.addWidget(self.table, 1)
        form = QGridLayout()
        self.scope = set_help(QComboBox(), "ui.config_scope")
        self.scope.addItems(["--local", "--global"])
        self.key = set_help(QLineEdit(), "ui.config_key")
        self.key.setPlaceholderText("e.g. pull.rebase")
        self.value = set_help(QLineEdit(), "ui.config_value")
        form.addWidget(self.scope, 0, 0)
        form.addWidget(self.key, 0, 1)
        form.addWidget(self.value, 0, 2)
        form.addWidget(self.button("config.set", self.set_value), 1, 1)
        form.addWidget(self.button("config.unset", self.unset_value), 1, 2)
        right.addLayout(form)
        lay.addLayout(right, 1)
        self._loaded_for = None

    def on_status(self, status: Status) -> None:
        if self._loaded_for != self.repo:
            self._loaded_for = self.repo
            f = self.repo / ".gitignore"
            self.editor.setPlainText(f.read_text(encoding="utf-8", errors="replace") if f.is_file() else "")
        self.load_config()

    def load_config(self) -> None:
        self.table.clear()
        for scope, key, value in parse_config(self.git("config", "--list", "--show-scope").out):
            if scope in ("local", "global", "worktree"):
                self.table.addTopLevelItem(QTreeWidgetItem([scope, key, value]))

    def _pick(self, item, _prev) -> None:
        if item is None:
            return
        self.scope.setCurrentText("--global" if item.text(0) == "global" else "--local")
        self.key.setText(item.text(1))
        self.value.setText(item.text(2))

    def add_template(self) -> None:
        self.editor.setPlainText(append_template(self.editor.toPlainText(), self.template.currentText()))

    def save(self) -> None:
        text = self.editor.toPlainText()
        if text and not text.endswith("\n"):
            text += "\n"

        def perform():
            try:
                (self.repo / ".gitignore").write_text(text, encoding="utf-8", newline="\n")
                return True, ""
            except OSError as e:
                return False, f"Couldn't write .gitignore: {e.strerror}"

        if self.win.executor.run_app("gitignore.save", perform):
            self.win.notify(".gitignore saved.", success=True)

    def set_value(self) -> None:
        key, value = self.key.text().strip(), self.value.text()
        if not key or "." not in key:
            self.win.notify("Settings look like section.name, e.g. pull.rebase.")
            return
        self.page.run("config.set", {"scope": self.scope.currentText(), "key": key, "value": value},
                      lambda r: self.load_config())

    def unset_value(self) -> None:
        key = self.key.text().strip()
        if key:
            self.page.run("config.unset", {"scope": self.scope.currentText(), "key": key},
                          lambda r: self.load_config())


# ─────────────────────────────── Bisect ────────────────────────────────────────

class BisectTab(_Tab):
    help_key = "ui.bisect_tab"

    def build(self) -> None:
        lay = QVBoxLayout(self)
        intro = QLabel("Find the snapshot that introduced a problem by halving the history: "
                       "test each snapshot GitSherpa checks out and mark it Good or Bad.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        form = QHBoxLayout()
        form.addWidget(QLabel("Bad (has the problem):"))
        self.bad = set_help(QLineEdit("HEAD"), "ui.bisect_bad")
        form.addWidget(self.bad)
        form.addWidget(QLabel("Good (worked):"))
        self.good = set_help(QLineEdit(), "ui.bisect_good")
        self.good.setPlaceholderText("commit id or tag, e.g. v1.0")
        form.addWidget(self.good, 1)
        form.addWidget(self.button("bisect.start", self.start))
        lay.addLayout(form)
        row = QHBoxLayout()
        for aid in ("bisect.good", "bisect.bad", "bisect.skip", "bisect.reset"):
            row.addWidget(self.button(aid, lambda a=aid: self.step(a)))
        row.addStretch(1)
        lay.addLayout(row)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.status_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.status_label)
        lay.addStretch(1)

    def on_status(self, status: Status) -> None:
        if not self.win.model.bisecting and not self.status_label.text().startswith("<b>Found"):
            self.status_label.setText("<i>No bisect running.</i>")

    def _show(self, r) -> None:
        text = (r.out or r.err).strip()
        # Older git prints "is the first bad commit", newer git quotes the term.
        first_bad = next((ln for ln in text.splitlines()
                          if re.search(r"is the first '?bad'? commit", ln)), None)
        if first_bad:
            self.status_label.setText(f"<b>Found it:</b> {first_bad}<br>Click End bisect to go back.")
        elif text:
            self.status_label.setText(text.splitlines()[0])

    def start(self) -> None:
        good = self.good.text().strip()
        if not good:
            self.good.setFocus()
            self.win.notify("Enter a snapshot where things still worked.")
            return
        self.page.run("bisect.start", {"bad": self.bad.text().strip() or "HEAD", "good": good},
                      self._show)

    def step(self, action_id: str) -> None:
        if action_id == "bisect.reset":
            self.page.run(action_id, {}, lambda r: self.status_label.setText("<i>Bisect ended.</i>"))
        else:
            self.page.run(action_id, {}, self._show)


# ─────────────────────────────── Worktrees & submodules ────────────────────────

class WorktreeTab(_Tab):
    help_key = "ui.worktree_tab"

    def build(self) -> None:
        lay = QHBoxLayout(self)
        wl = QVBoxLayout()
        wl.addWidget(QLabel("<b>Worktrees</b> (extra folders sharing this repository)"))
        self.wt_list = set_help(QListWidget(), "ui.worktree_list")
        wl.addWidget(self.wt_list, 1)
        form = QHBoxLayout()
        self.wt_path = set_help(QLineEdit(), "ui.worktree_path")
        self.wt_path.setPlaceholderText("folder, e.g. ../project-hotfix")
        self.wt_branch = set_help(QLineEdit(), "ui.worktree_branch")
        self.wt_branch.setPlaceholderText("branch")
        self.wt_new = set_help(QCheckBox("new branch"), "ui.worktree_new")
        form.addWidget(self.wt_path, 2)
        form.addWidget(self.wt_branch, 1)
        form.addWidget(self.wt_new)
        wl.addLayout(form)
        row = QHBoxLayout()
        row.addWidget(self.button("worktree.add", self.add))
        row.addWidget(self.button("worktree.remove", self.remove))
        open_btn = set_help(QPushButton("Open in GitSherpa"), "ui.worktree_open")
        open_btn.clicked.connect(self.open_selected)
        row.addWidget(open_btn)
        wl.addLayout(row)
        lay.addLayout(wl, 1)

        sl = QVBoxLayout()
        sl.addWidget(QLabel("<b>Submodules</b>"))
        self.sm_list = set_help(QListWidget(), "ui.submodule_list")
        sl.addWidget(self.sm_list, 1)
        sf = QHBoxLayout()
        self.sm_url = set_help(QLineEdit(), "ui.submodule_url")
        self.sm_url.setPlaceholderText("URL")
        self.sm_path = set_help(QLineEdit(), "ui.submodule_path")
        self.sm_path.setPlaceholderText("path, e.g. libs/thing")
        sf.addWidget(self.sm_url, 2)
        sf.addWidget(self.sm_path, 1)
        sl.addLayout(sf)
        sr = QHBoxLayout()
        sr.addWidget(self.button("submodule.add", self.sm_add))
        sr.addWidget(self.button("submodule.update", lambda: self.page.run("submodule.update", {})))
        sl.addLayout(sr)
        lay.addLayout(sl, 1)

    def on_status(self, status: Status) -> None:
        self.wt_list.clear()
        for wt in parse_worktrees(self.git("worktree", "list", "--porcelain").out):
            label = wt.branch or ("(bare)" if wt.bare else f"detached {(wt.head or '')[:7]}")
            it = QListWidgetItem(f"{wt.path}    [{label}]")
            it.setData(UR, wt.path)
            self.wt_list.addItem(it)
        self.sm_list.clear()
        words = {" ": "ok", "-": "not set up", "+": "different commit", "U": "conflict"}
        for state, oid, path in parse_submodules(self.git("submodule", "status").out):
            self.sm_list.addItem(f"{path}    {oid[:7]}    ({words.get(state, state)})")

    def _sel(self) -> str | None:
        it = self.wt_list.currentItem()
        return it.data(UR) if it else None

    def add(self) -> None:
        path, branch = self.wt_path.text().strip(), self.wt_branch.text().strip()
        if not path or not branch:
            self.win.notify("Enter a folder and a branch.")
            return
        from pathlib import Path
        full = path if Path(path).is_absolute() else str((self.repo / path).resolve())
        self.page.run("worktree.add", {"path": full, "branch": branch, "new": self.wt_new.isChecked()})

    def remove(self) -> None:
        path = self._sel()
        if not path or path == str(self.repo):
            self.win.notify("Select a linked worktree (not the main one).")
            return
        self.page.run("worktree.remove", {"path": path})

    def open_selected(self) -> None:
        path = self._sel()
        if path:
            self.win.open_repo(path)

    def sm_add(self) -> None:
        url, path = self.sm_url.text().strip(), self.sm_path.text().strip()
        if not url or not path:
            self.win.notify("Enter the submodule's URL and a path for it.")
            return
        self.page.run("submodule.add", {"url": url, "path": path})


# ─────────────────────────────── Command box ───────────────────────────────────

class CommandTab(_Tab):
    help_key = "ui.command_tab"

    def build(self) -> None:
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(QLabel("<code>git</code>"))
        self.input = set_help(QLineEdit(), "ui.raw_input")
        self.input.setFont(mono_font())
        self.input.setPlaceholderText("log --oneline -5")
        self.input.returnPressed.connect(self.run_command)
        row.addWidget(self.input, 1)
        row.addWidget(self.button("raw.command", self.run_command))
        lay.addLayout(row)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setFont(mono_font())
        lay.addWidget(self.output, 1)

    def run_command(self) -> None:
        text = self.input.text().strip()
        try:
            args = shlex.split(text)
        except ValueError as e:
            self.win.notify(f"Can't parse that: {e}")
            return
        if args and args[0] == "git":
            args = args[1:]
        if not args:
            return

        def done(r):
            body = (r.out + (("\n" + r.err) if r.err.strip() else "")).rstrip()
            self.output.setPlainText(f"$ {r.display}\n{body}\n\n(exit {r.returncode})")

        self.page.run("raw.command", {"args": args}, done, show_errors=False)


TABS = [
    ("reflog", "Recent positions", Level.CLIMBER, ReflogTab),
    ("settings", "Ignore & settings", Level.CLIMBER, IgnoreSettingsTab),
    ("bisect", "Bisect", Level.SUMMIT, BisectTab),
    ("worktrees", "Worktrees & submodules", Level.SUMMIT, WorktreeTab),
    ("command", "Command box", Level.SUMMIT, CommandTab),
]
