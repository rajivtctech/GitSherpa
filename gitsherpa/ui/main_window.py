"""Main window (SPEC §4.1): rail, step workspaces, help panel, command log."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QFile, QSettings, QStandardPaths, Qt, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPlainTextEdit,
                               QPushButton, QSplitter, QStackedWidget, QToolBar, QToolButton,
                               QVBoxLayout, QWidget)

from .. import DISPLAY_NAME, __version__, practice
from ..actions.registry import Action, ActionRegistry, default_registry
from ..git.parsers import Status, parse_version
from ..git.qrunner import CommandLog, GitRunner, LogEntry
from ..git.runner import MIN_GIT_VERSION, run_git
from ..help.catalog import HelpCatalog, default_catalog
from ..levels import RAIL_STEPS, STEP_LABELS, Level, Step
from ..guidance import guidance
from ..repo import RepoModel
from ..safety import prune_backups
from .confirm import ConfirmationCard
from .dialogs import IdentityDialog
from .executor import Executor
from .help_filter import HELP_KEY, set_help
from .help_panel import HelpPanel
from .pages import StepPage, make_page

MAX_RECENT = 10
REPO_URL = "https://github.com/rajivtctech/GitSherpa"
GUIDE_URL = REPO_URL + "/blob/main/docs/user-guide/USER_GUIDE.md"
STEP_ROLE = Qt.ItemDataRole.UserRole
KEY_ROLE = Qt.ItemDataRole.UserRole + 1


def suggest_step(is_open: bool, status: Status | None) -> Step:
    """The step a user most likely needs next (the rail highlight, SPEC §4)."""
    if not is_open or status is None:
        return Step.GET_PROJECT
    if status.conflicted:
        return Step.COMBINE
    if status.staged:
        return Step.COMMIT
    if status.unstaged or status.untracked:
        return Step.STAGE
    b = status.branch
    if not b.unborn and (b.ahead > 0 or b.upstream is None):
        return Step.SYNC
    return Step.CHANGES


class MainWindow(QMainWindow):
    def __init__(self, registry: ActionRegistry | None = None,
                 catalog: HelpCatalog | None = None,
                 settings: QSettings | None = None,
                 check_git: bool = True, open_last: bool = True):
        super().__init__()
        self.registry = registry or default_registry()
        self.catalog = catalog or default_catalog()
        self.settings = settings or QSettings()
        self.level = Level(int(self.settings.value("level", int(Level.BASECAMP))))
        self.skipped: set[str] = set(self.settings.value("skipConfirm", [], list) or [])
        self.log = CommandLog(parent=self)
        self.runner = GitRunner(self.log, parent=self)
        self.model = RepoModel(self.runner, self)
        self.executor = Executor(self)
        self.pages: dict[Step, StepPage] = {}
        self.tour = None

        self.resize(1320, 840)
        self._build_toolbar()
        self._build_body()
        self.log.entry_added.connect(self._append_log)
        self.model.repo_changed.connect(self._on_repo_changed)
        self.model.status_changed.connect(self._on_status)
        self.model.branches_changed.connect(self._on_branches)
        self.executor.undo_changed.connect(self._update_undo)
        app = QGuiApplication.instance()
        if app is not None:
            # Catch edits made in other programs when the user comes back (F-2).
            app.applicationStateChanged.connect(self._on_app_state)
        self._apply_level(self.level, initial=True)
        self._update_title()
        self._update_undo()
        if check_git:
            self._check_git()
        if open_last:
            last = self.settings.value("lastRepo", "")
            if last and Path(last).is_dir():
                self.open_repo(last, quiet=True)
        self.goto_step(suggest_step(self.model.is_open, self.model.status))

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        self.runner.cancel_all()  # don't leave git processes running behind us
        super().closeEvent(event)

    def _on_app_state(self, state) -> None:
        if state == Qt.ApplicationState.ApplicationActive:
            self.model.request_refresh()

    # ---------------------------------------------------------------- build

    def _build_toolbar(self) -> None:
        tb = QToolBar("Main", self)
        tb.setMovable(False)
        tb.setObjectName("mainToolbar")
        self.addToolBar(tb)

        def add(text: str, key: str, slot, checkable: bool = False) -> QAction:
            act = QAction(text, self)
            act.setCheckable(checkable)
            if slot is not None:
                act.triggered.connect(slot)
            tb.addAction(act)
            set_help(tb.widgetForAction(act), key)
            return act

        self.repo_action = add("Open project…", "ui.repo", lambda: self.goto_step(Step.GET_PROJECT))
        self.branch_action = add("Branch: –", "ui.branch", lambda: self.goto_step(Step.BRANCH))
        self.refresh_action = add("Refresh", "action.repo.refresh", lambda: self.model.refresh())
        tb.addSeparator()
        tb.addWidget(QLabel(" Level: "))
        self.level_combo = set_help(QComboBox(self), "ui.level")
        for lv in Level:
            self.level_combo.addItem(lv.title, int(lv))
            self.level_combo.setItemData(int(lv) - 1, lv.help_key, KEY_ROLE)
        self.level_combo.highlighted.connect(lambda i: self.help.show_key(Level(i + 1).help_key))
        self.level_combo.currentIndexChanged.connect(lambda i: self._apply_level(Level(i + 1)))
        tb.addWidget(self.level_combo)
        tb.addSeparator()
        self.undo_action = add("Undo last action", "ui.undo", lambda: self.executor.undo_last())
        self.log_action = add("Command log", "ui.command_log", None, checkable=True)
        self.log_action.setChecked(True)
        self.settings_action = add("Settings", "ui.settings", lambda: self.edit_identity())
        tb.addSeparator()
        self.help_button = set_help(QToolButton(self), "ui.help_menu")
        self.help_button.setText("Help")
        self.help_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.help_button)
        menu.addAction("Welcome and level…", lambda: self.show_welcome())
        menu.addAction("Guided tour (practice project)", lambda: self.start_tour())
        menu.addAction("Start the practice project again", lambda: self.start_tour(fresh=True))
        menu.addSeparator()
        menu.addAction("User Guide (online)", self.open_guide)
        menu.addAction(f"About {DISPLAY_NAME}", self.show_about)
        self.help_button.setMenu(menu)
        tb.addWidget(self.help_button)

    def _build_body(self) -> None:
        self.rail = set_help(QListWidget(self), "ui.rail")
        self.rail.setObjectName("workflowRail")
        self.rail.setMouseTracking(True)
        self.rail.setMinimumWidth(220)
        self.rail.setMaximumWidth(290)
        self.rail.setStyleSheet("QListWidget#workflowRail { font-size: 11pt; }"
                                "QListWidget#workflowRail::item { padding: 8px 6px; }")
        self.rail.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.rail.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.rail.itemEntered.connect(lambda it: self.help.show_key(it.data(KEY_ROLE)))
        self.rail.currentRowChanged.connect(self._on_step_changed)

        self.stack = QStackedWidget(self)
        self.help = HelpPanel(self.catalog, self.registry, self)
        self.help.setMinimumWidth(320)

        centre = QWidget(self)
        cl = QVBoxLayout(centre)
        cl.setContentsMargins(0, 0, 0, 0)
        self.banner = self._build_banner()
        cl.addWidget(self.banner)
        cl.addWidget(self.stack, 1)

        top = QSplitter(Qt.Orientation.Horizontal, self)
        top.addWidget(self.rail)
        top.addWidget(centre)
        top.addWidget(self.help)
        top.setStretchFactor(1, 1)
        top.setSizes([240, 700, 380])

        self.log_view = QPlainTextEdit(self)
        self.log_view.setReadOnly(True)
        self.log_view.setObjectName("commandLog")
        self.log_view.setMaximumBlockCount(5000)
        self.log_view.setPlaceholderText("Every git command Sherpa runs for you is listed here.")
        set_help(self.log_view, "ui.command_log")
        self.log_action.toggled.connect(self.log_view.setVisible)

        outer = QSplitter(Qt.Orientation.Vertical, self)
        outer.addWidget(top)
        outer.addWidget(self.log_view)
        outer.setSizes([660, 150])
        self.setCentralWidget(outer)

    def _build_banner(self) -> QWidget:
        """Guided prompt for the repository's situation (SPEC H-6)."""
        box = QFrame(self)
        box.setObjectName("opBanner")
        lay = QHBoxLayout(box)
        self.banner_text = QLabel(box)
        self.banner_text.setWordWrap(True)
        lay.addWidget(self.banner_text, 1)
        self.banner_buttons: list[QPushButton] = []
        for _ in range(2):
            btn = set_help(QPushButton(box), "ui.banner")  # replaced per prompt
            btn.clicked.connect(lambda _=False, b=btn: self._on_banner(b.property("intent")))
            lay.addWidget(btn)
            self.banner_buttons.append(btn)
        self.banner_abort = self.banner_buttons[1]  # kept for tests and callers
        box.hide()
        return box

    def _update_banner(self) -> None:
        prompt = None
        if self.model.is_open:
            prompt = guidance(self.model.status, self.model.operation, self.level,
                              self.model.operation_subject(), self.model.bisecting)
        self.banner_prompt = prompt
        if prompt is None:
            self.banner.hide()
            return
        colour = ("rgba(255,170,0,0.18)", "#b26a00") if prompt.severity == "warn" else \
                 ("rgba(31,119,180,0.14)", "#1f77b4")
        self.banner.setStyleSheet(f"QFrame#opBanner {{ background: {colour[0]}; "
                                  f"border: 1px solid {colour[1]}; border-radius: 4px; }}")
        self.banner_text.setText(prompt.html)
        for i, btn in enumerate(self.banner_buttons):
            if i < len(prompt.buttons):
                label, key, intent = prompt.buttons[i]
                btn.setText(label)
                set_help(btn, key)
                btn.setProperty("intent", intent)
                btn.show()
            else:
                btn.hide()
        self.banner.show()

    def _on_banner(self, intent: str) -> None:
        if intent == "abort":
            self._abort_operation()
        elif intent == "goto_combine":
            self.goto_step(Step.COMBINE)
        elif intent == "goto_branch":
            self.goto_step(Step.BRANCH)
        elif intent == "goto_advanced":
            if Step.ADVANCED in self.pages:
                self.goto_step(Step.ADVANCED)
                self.pages[Step.ADVANCED].show_tab("bisect")
        elif intent == "get_updates":
            self.goto_step(Step.SYNC)
            self.pages[Step.SYNC].get_updates()

    def _abort_operation(self) -> None:
        op = self.model.operation
        abort = {"merge": "merge.abort", "revert": "history.revert_abort",
                 "cherry-pick": "cherry.abort", "rebase": "rebase.abort"}.get(op)
        if abort:
            self.executor.run(abort)

    def _update_undo(self) -> None:
        label = self.executor.undo_label
        self.undo_action.setEnabled(bool(label))
        self.undo_action.setText(f"Undo: {label}" if label and self.level >= Level.TREKKER
                                 else "Undo last action")
        self.undo_action.setToolTip(f"Undo \"{label}\"" if label else "Nothing to undo")

    def _rail_steps(self) -> list[Step]:
        steps = list(RAIL_STEPS)
        if self.registry.for_step(Step.ADVANCED, self.level):
            steps.append(Step.ADVANCED)
        return steps

    def _build_rail(self) -> None:
        current = self.current_step()
        self.rail.blockSignals(True)
        self.rail.clear()
        for step in self._rail_steps():
            it = QListWidgetItem()
            it.setData(STEP_ROLE, int(step))
            it.setData(KEY_ROLE, step.help_key)
            it.setToolTip(self.catalog.plain(step.help_key, Level.TREKKER))
            self.rail.addItem(it)
        self.rail.blockSignals(False)
        self._update_rail()
        self.goto_step(current if current in self._rail_steps() else Step.GET_PROJECT, show_help=False)

    def _build_pages(self) -> None:
        while self.stack.count():
            w = self.stack.widget(0)
            self.stack.removeWidget(w)
            w.deleteLater()
        self.pages = {}
        for step in self._rail_steps():
            page = make_page(self, step)
            self.pages[step] = page
            self.stack.addWidget(page)
        if self.model.branches:
            self._on_branches(self.model.branches)

    # ---------------------------------------------------------------- rail

    def _badge(self, step: Step) -> str:
        st = self.model.status
        if st is None:
            return ""
        changed = len([e for e in st.entries if e.unstaged or e.untracked])
        return {
            Step.BRANCH: f"on {st.branch.head}" if st.branch.head else
                         ("not on a branch" if st.branch.detached else ""),
            Step.CHANGES: f"{changed} changed" if changed else "",
            Step.STAGE: f"{len(st.staged)} picked" if st.staged else "",
            Step.SYNC: " ".join(x for x in (f"↑{st.branch.ahead}" if st.branch.ahead else "",
                                            f"↓{st.branch.behind}" if st.branch.behind else "") if x),
            Step.COMBINE: (f"{len(st.conflicted)} clash" + ("es" if len(st.conflicted) != 1 else ""))
                          if st.conflicted else "",
        }.get(step, "")

    def _update_rail(self) -> None:
        suggested = suggest_step(self.model.is_open, self.model.status)
        for i in range(self.rail.count()):
            it = self.rail.item(i)
            step = Step(it.data(STEP_ROLE))
            label = STEP_LABELS[step] if step is Step.ADVANCED else f"{int(step)}  {STEP_LABELS[step]}"
            badge = self._badge(step)
            mark = "▶ " if step is suggested else "    "
            # The badge goes on its own line, so long branch names never get cut off.
            it.setText(f"{mark}{label}" + (f"\n         {badge}" if badge else ""))
            f = it.font()
            f.setBold(step is suggested)
            it.setFont(f)

    def current_step(self) -> Step:
        it = self.rail.currentItem()
        return Step(it.data(STEP_ROLE)) if it else Step.GET_PROJECT

    def goto_step(self, step: Step, show_help: bool = True) -> None:
        for i in range(self.rail.count()):
            if Step(self.rail.item(i).data(STEP_ROLE)) is step:
                if self.rail.currentRow() == i:
                    self._on_step_changed(i, show_help)
                else:
                    self.rail.setCurrentRow(i)
                return

    def _on_step_changed(self, row: int, show_help: bool = True) -> None:
        if not (0 <= row < self.rail.count()):
            return
        step = Step(self.rail.item(row).data(STEP_ROLE))
        if step in self.pages:
            self.stack.setCurrentWidget(self.pages[step])
        if show_help:
            self.help.show_key(step.help_key)

    # ---------------------------------------------------------------- level

    def _apply_level(self, level: Level, initial: bool = False) -> None:
        self.level = level
        self.settings.setValue("level", int(level))
        if self.level_combo.currentIndex() != int(level) - 1:
            self.level_combo.blockSignals(True)
            self.level_combo.setCurrentIndex(int(level) - 1)
            self.level_combo.blockSignals(False)
        self.help.set_level(level)
        self._build_pages()
        self._build_rail()
        if hasattr(self, "executor"):
            self._update_undo()
            self._update_banner()
        if not initial:
            self.help.show_key(level.help_key)

    # ---------------------------------------------------------------- repository

    def open_repo(self, path: str | Path, quiet: bool = False) -> bool:
        if not self.model.open(path):
            if not quiet:
                self.notify(f"{path} isn't a Git project.")
            return False
        self.add_recent(str(self.model.path))
        self.settings.setValue("lastRepo", str(self.model.path))
        return True

    def _on_repo_changed(self) -> None:
        self.executor.clear_undo()
        if self.model.is_open:
            days = int(self.settings.value("backupDays", 30))
            prune_backups(lambda a: run_git(a, self.model.path), self.model.path, days)
        self._update_title()
        self._update_banner()
        for page in self.pages.values():
            page.update_state()
        project = self.pages.get(Step.GET_PROJECT)
        if project is not None and hasattr(project, "fill_recent"):
            project.fill_recent()
        self._update_rail()

    def _on_status(self, status: Status) -> None:
        for page in self.pages.values():
            page.on_status(status)
        self._update_banner()
        b = status.branch
        self.branch_action.setText(f"Branch: {b.head}" if b.head else "Branch: (none)")
        self._update_rail()

    def _on_branches(self, branches) -> None:
        for page in self.pages.values():
            page.on_branches(branches)

    def _update_title(self) -> None:
        # Qt appends the application display name ("… - Sherpa for Git") itself.
        self.setWindowTitle(self.model.path.name if self.model.path else "")
        if not self.model.is_open:
            self.branch_action.setText("Branch: –")

    def recent_projects(self) -> list[str]:
        return [p for p in (self.settings.value("recent", [], list) or []) if Path(p).is_dir()]

    def add_recent(self, path: str) -> None:
        recent = [path] + [p for p in self.recent_projects() if p != path]
        self.settings.setValue("recent", recent[:MAX_RECENT])

    def default_parent_dir(self) -> Path:
        saved = self.settings.value("lastParentDir", "")
        if saved and Path(saved).is_dir():
            return Path(saved)
        docs = Path.home() / "Documents"
        return docs if docs.is_dir() else Path.home()

    # ---------------------------------------------------------------- services for pages
    # (small methods so tests can replace the interactive parts)

    def make_dialog(self, cls, *args, **kwargs):
        """Create a dialog parented to the window (tests replace this to script dialogs)."""
        return cls(*args, parent=self, **kwargs)

    def pick_folder(self, title: str) -> str:
        return QFileDialog.getExistingDirectory(self, title, str(self.default_parent_dir()))

    def move_to_trash(self, path: Path) -> bool:
        return bool(QFile.moveToTrash(str(path)))

    def notify(self, message: str, success: bool = False, timeout_ms: int = 8000) -> None:
        self.statusBar().showMessage(("✓ " if success else "") + message, timeout_ms)

    def remember_skip(self, action_id: str) -> None:
        self.skipped.add(action_id)
        self.settings.setValue("skipConfirm", sorted(self.skipped))

    def preview_action(self, action: Action) -> None:
        self.help.show_key(action.help_key)
        if action.needs_confirmation(self.level, self.skipped):
            ConfirmationCard(action, self.level, self.catalog, can_execute=False, parent=self).exec()
        self.notify(f"Preview only in this release. Would run: {action.preview() or action.label}")

    def identity(self) -> tuple[str | None, str | None]:
        return self.model.config_get("user.name"), self.model.config_get("user.email")

    # ---------------------------------------------------------------- welcome, tour (F-11)

    def data_dir(self) -> Path:
        return Path(QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppDataLocation))

    def show_welcome(self) -> bool:
        """The welcome window. Returns True if the user pressed Start."""
        from .welcome import WelcomeDialog

        name, email = self.identity()
        dlg = self.make_dialog(WelcomeDialog, self.catalog, self.level, self.runner.git,
                               need_identity=not (name and email))
        accepted = dlg.exec() == WelcomeDialog.DialogCode.Accepted
        self.settings.setValue("welcomeDone", True)
        if not accepted:
            return False
        if dlg.level != self.level:
            self._apply_level(dlg.level)
        ident = dlg.identity()
        if ident:
            self.set_identity(*ident)
        if dlg.tour.isChecked() and dlg.git_ok:
            self.start_tour()
        return True

    def start_tour(self, fresh: bool = False) -> bool:
        from .welcome import TourCard

        try:
            path = (practice.create(practice.location(self.data_dir()).parent, self.runner.git)
                    if fresh else practice.ensure(self.data_dir(), self.runner.git))
        except (OSError, practice.PracticeError) as e:
            self.show_problem("Couldn't make the practice project", str(e))
            return False
        if not self.open_repo(path):
            return False
        if getattr(self, "tour", None) is not None:
            self.tour.close()
        self.tour = TourCard(self)
        g = self.geometry()
        self.tour.adjustSize()
        self.tour.move(g.right() - self.tour.width() - 420, g.bottom() - self.tour.height() - 200)
        self.tour.show()
        return True

    def show_problem(self, title: str, text: str) -> None:
        QMessageBox.warning(self, title, text)

    def open_guide(self) -> None:
        QDesktopServices.openUrl(QUrl(GUIDE_URL))

    def show_about(self) -> None:
        QMessageBox.about(
            self, f"About {DISPLAY_NAME}",
            f"<h3>{DISPLAY_NAME} {__version__}</h3>"
            "<p>A guided, workflow-first graphical front-end for Git, from beginner to expert.</p>"
            f'<p>Free software under the GNU General Public License v3.<br>'
            f'<a href="{REPO_URL}">{REPO_URL}</a></p>'
            "<p><small>Git and the Git logo are trademarks of Software Freedom Conservancy. "
            f"{DISPLAY_NAME} is an independent project, not affiliated with or endorsed by "
            "the Git project or Software Freedom Conservancy.</small></p>")

    def ensure_identity(self) -> bool:
        name, email = self.identity()
        if name and email:
            return True
        return self.edit_identity(first_time=True)

    def edit_identity(self, first_time: bool = False) -> bool:
        name, email = self.identity()
        dlg = IdentityDialog(self.catalog, self.level, name or "", email or "",
                             repo_open=self.model.is_open, parent=self)
        if first_time:
            dlg.setWindowTitle("Before your first snapshot: your name and email")
        if dlg.exec() != IdentityDialog.DialogCode.Accepted:
            return False
        return self.set_identity(dlg.name.text().strip(), dlg.email.text().strip(), dlg.scope_flag)

    def set_identity(self, name: str, email: str, scope: str = "--global") -> bool:
        ok = True
        for key, value in (("user.name", name), ("user.email", email)):
            r = run_git(["config", scope, key, value], self.model.path, git=self.runner.git)
            self.log.add(r, "Set your name and email")
            ok = ok and r.ok
        if not ok:
            self.executor.inform("Couldn't save", "Git couldn't save your name and email.")
        return ok

    # ---------------------------------------------------------------- log & git check

    def _append_log(self, entry: LogEntry) -> None:
        if entry.quiet and entry.result.ok:
            return  # background refreshes: recorded in the log model, not shown
        r = entry.result
        lines = [f"$ {r.display}    → exit {r.returncode} ({r.duration_s * 1000:.0f} ms)"]
        for stream in (r.out, r.err):
            text = stream.strip()
            if text:
                lines += ["  " + ln for ln in text.splitlines()[:20]]
        self.log_view.appendPlainText("\n".join(lines))

    def _check_git(self) -> None:
        if self.runner.git is None:
            QMessageBox.critical(self, DISPLAY_NAME,
                                 "Git is not installed, or not on the PATH.\n\n"
                                 "Install Git from https://git-scm.com and start Sherpa again.")
            return

        def done(result) -> None:
            ver = parse_version(result.out)
            if ver is None:
                self.notify("Could not determine the git version.")
            elif ver < MIN_GIT_VERSION:
                need = ".".join(map(str, MIN_GIT_VERSION))
                QMessageBox.warning(self, DISPLAY_NAME,
                                    f"Git {'.'.join(map(str, ver))} is older than {need}. "
                                    "Some features may not work. Please update Git.")
            else:
                self.notify(f"git {'.'.join(map(str, ver))} ready", timeout_ms=4000)

        self.runner.start(["--version"], done, label="Check git version", quiet=True)


def selectable_widgets(root: QWidget) -> list[QWidget]:
    """Every widget a user can select, for the H-1/H-8 coverage test."""
    from PySide6.QtWidgets import QAbstractButton, QAbstractItemView, QLineEdit, QPlainTextEdit

    out: list[QWidget] = []
    for cls in (QAbstractButton, QComboBox, QAbstractItemView, QLineEdit, QPlainTextEdit):
        for w in root.findChildren(cls):
            if w.objectName().startswith("qt_") or w.objectName() == "helpBrowser":
                continue
            parent = w.parentWidget()
            if parent is not None and (parent.inherits("QComboBoxPrivateContainer")
                                       or isinstance(parent, (QComboBox,))):
                continue  # a combo's own popup/line edit; covered by the combo
            if isinstance(w, QPlainTextEdit) and w.isReadOnly():
                continue  # read-only text (diffs, logs) is shown, not selected
            if isinstance(w, QAbstractItemView) and w.inherits("QTextBrowser"):
                continue
            out.append(w)
    return out


__all__ = ["MainWindow", "selectable_widgets", "suggest_step", "HELP_KEY"]
