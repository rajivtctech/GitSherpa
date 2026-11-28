"""Main window shell (SPEC §4.1). In M1 actions preview but do not execute."""

from __future__ import annotations

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QComboBox, QGridLayout, QLabel, QListWidget, QListWidgetItem,
                               QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
                               QSplitter, QStackedWidget, QToolBar, QVBoxLayout, QWidget)

from .. import DISPLAY_NAME, __version__
from ..actions.registry import Action, ActionRegistry, default_registry
from ..git.parsers import parse_version
from ..git.qrunner import CommandLog, GitRunner, LogEntry
from ..git.runner import MIN_GIT_VERSION
from ..help.catalog import HelpCatalog, default_catalog
from ..levels import RAIL_STEPS, STEP_LABELS, Level, Step
from .confirm import ConfirmationCard
from .help_filter import HELP_KEY, set_help
from .help_panel import HelpPanel

ACTIONS_EXECUTE = False  # flips to True in M2, when actions are wired to GitRunner


class MainWindow(QMainWindow):
    def __init__(self, registry: ActionRegistry | None = None,
                 catalog: HelpCatalog | None = None,
                 settings: QSettings | None = None,
                 check_git: bool = True):
        super().__init__()
        self.registry = registry or default_registry()
        self.catalog = catalog or default_catalog()
        self.settings = settings or QSettings()
        self.level = Level(int(self.settings.value("level", int(Level.BASECAMP))))
        self.skipped: set[str] = set(self.settings.value("skipConfirm", [], list) or [])
        self.log = CommandLog(parent=self)
        self.runner = GitRunner(self.log, parent=self)

        self.setWindowTitle(f"{DISPLAY_NAME} {__version__}")
        self.resize(1280, 800)
        self._build_toolbar()
        self._build_body()
        self.log.entry_added.connect(self._append_log)
        self._apply_level(self.level, initial=True)
        self.rail.setCurrentRow(0)
        if check_git:
            self._check_git()

    # ---------------------------------------------------------------- build

    def _build_toolbar(self) -> None:
        tb = QToolBar("Main", self)
        tb.setMovable(False)
        tb.setObjectName("mainToolbar")
        self.addToolBar(tb)

        self.repo_action = QAction("Open project…", self)
        self.repo_action.triggered.connect(lambda: self._not_yet("Opening projects", "M2"))
        tb.addAction(self.repo_action)
        set_help(tb.widgetForAction(self.repo_action), "ui.repo")
        tb.addSeparator()

        tb.addWidget(QLabel(" Level: "))
        self.level_combo = set_help(QComboBox(self), "ui.level")
        for lv in Level:
            self.level_combo.addItem(lv.title, int(lv))
            self.level_combo.setItemData(int(lv) - 1, lv.help_key, Qt.ItemDataRole.UserRole + 1)
        # Help while browsing the drop-down list, before anything is chosen.
        self.level_combo.highlighted.connect(
            lambda i: self.help.show_key(Level(i + 1).help_key))
        self.level_combo.currentIndexChanged.connect(
            lambda i: self._apply_level(Level(i + 1)))
        tb.addWidget(self.level_combo)
        tb.addSeparator()

        self.undo_action = QAction("Undo last action", self)
        self.undo_action.triggered.connect(lambda: self._not_yet("Undo", "M3"))
        tb.addAction(self.undo_action)
        set_help(tb.widgetForAction(self.undo_action), "ui.undo")

        self.log_action = QAction("Command log", self)
        self.log_action.setCheckable(True)
        self.log_action.setChecked(True)
        tb.addAction(self.log_action)
        set_help(tb.widgetForAction(self.log_action), "ui.command_log")

        self.settings_action = QAction("Settings", self)
        self.settings_action.triggered.connect(lambda: self._not_yet("Settings", "M2"))
        tb.addAction(self.settings_action)
        set_help(tb.widgetForAction(self.settings_action), "ui.settings")

    def _build_body(self) -> None:
        self.rail = set_help(QListWidget(self), "ui.rail")
        self.rail.setObjectName("workflowRail")
        self.rail.setMouseTracking(True)
        self.rail.setMinimumWidth(200)
        self.rail.setMaximumWidth(260)
        self.rail.setStyleSheet("QListWidget#workflowRail { font-size: 11pt; }"
                                "QListWidget#workflowRail::item { padding: 8px 6px; }")
        self.rail.itemEntered.connect(lambda it: self.help.show_key(it.data(Qt.ItemDataRole.UserRole + 1)))
        self.rail.currentRowChanged.connect(self._on_step_changed)

        self.stack = QStackedWidget(self)
        self.help = HelpPanel(self.catalog, self.registry, self)
        self.help.setMinimumWidth(320)

        top = QSplitter(Qt.Orientation.Horizontal, self)
        top.addWidget(self.rail)
        top.addWidget(self.stack)
        top.addWidget(self.help)
        top.setStretchFactor(1, 1)
        top.setSizes([220, 640, 380])

        self.log_view = QPlainTextEdit(self)
        self.log_view.setReadOnly(True)
        self.log_view.setObjectName("commandLog")
        self.log_view.setPlaceholderText("Every git command GitSherpa runs is listed here.")
        set_help(self.log_view, "ui.command_log")
        self.log_action.toggled.connect(self.log_view.setVisible)

        outer = QSplitter(Qt.Orientation.Vertical, self)
        outer.addWidget(top)
        outer.addWidget(self.log_view)
        outer.setSizes([620, 160])
        self.setCentralWidget(outer)

    def _build_rail(self) -> None:
        current = self.rail.currentRow()
        self.rail.blockSignals(True)
        self.rail.clear()
        steps = list(RAIL_STEPS)
        if self.registry.for_step(Step.ADVANCED, self.level):
            steps.append(Step.ADVANCED)
        for step in steps:
            label = STEP_LABELS[step] if step is Step.ADVANCED else f"{int(step)}  {STEP_LABELS[step]}"
            it = QListWidgetItem(label)
            it.setData(Qt.ItemDataRole.UserRole, int(step))
            it.setData(Qt.ItemDataRole.UserRole + 1, step.help_key)
            it.setToolTip(self.catalog.plain(step.help_key, Level.TREKKER))
            self.rail.addItem(it)
        self.rail.blockSignals(False)
        self.rail.setCurrentRow(min(max(current, 0), self.rail.count() - 1))

    def _build_pages(self) -> None:
        while self.stack.count():
            w = self.stack.widget(0)
            self.stack.removeWidget(w)
            w.deleteLater()
        self.pages: dict[Step, QWidget] = {}
        for i in range(self.rail.count()):
            step = Step(self.rail.item(i).data(Qt.ItemDataRole.UserRole))
            page = self._make_page(step)
            self.pages[step] = page
            self.stack.addWidget(page)

    def _make_page(self, step: Step) -> QWidget:
        page = set_help(QWidget(), step.help_key)
        lay = QVBoxLayout(page)
        title = QLabel(f"<h2>{STEP_LABELS[step]}</h2>")
        lay.addWidget(title)
        if self.level <= Level.TREKKER:
            intro = QLabel(self.catalog.plain(step.help_key, self.level))
            intro.setWordWrap(True)
            lay.addWidget(intro)
        grid = QGridLayout()
        actions = self.registry.for_step(step, self.level)
        for n, action in enumerate(actions):
            grid.addWidget(self._make_button(action), n // 2, n % 2)
        lay.addLayout(grid)
        if not actions:
            nxt = min((a.min_level for a in self.registry.for_step(step)), default=None)
            msg = (f"This step opens up at the {nxt.title} level." if nxt
                   else "Tools for this step arrive in a later release.")
            note = QLabel(f"<i>{msg}</i>")
            note.setWordWrap(True)
            lay.addWidget(note)
        lay.addStretch(1)
        return page

    def _make_button(self, action: Action) -> QPushButton:
        btn = set_help(QPushButton(action.label), action.help_key)
        btn.setProperty("actionId", action.id)
        btn.setMinimumHeight(36)
        btn.setToolTip(self.catalog.plain(action.help_key, max(self.level, action.min_level)))
        if action.destructive:
            btn.setStyleSheet("QPushButton { color: #b3261e; font-weight: bold; }")
        btn.clicked.connect(lambda _=False, a=action: self.on_action(a))
        return btn

    # ---------------------------------------------------------------- behaviour

    def _apply_level(self, level: Level, initial: bool = False) -> None:
        self.level = level
        self.settings.setValue("level", int(level))
        if self.level_combo.currentIndex() != int(level) - 1:
            self.level_combo.blockSignals(True)
            self.level_combo.setCurrentIndex(int(level) - 1)
            self.level_combo.blockSignals(False)
        self.help.set_level(level)
        self._build_rail()
        self._build_pages()
        self._on_step_changed(self.rail.currentRow())
        if not initial:
            self.help.show_key(level.help_key)

    def _on_step_changed(self, row: int) -> None:
        if row < 0 or row >= self.rail.count():
            return
        self.stack.setCurrentIndex(row)
        self.help.show_key(self.rail.item(row).data(Qt.ItemDataRole.UserRole + 1))

    def on_action(self, action: Action) -> None:
        self.help.show_key(action.help_key)
        if action.needs_confirmation(self.level, self.skipped):
            card = ConfirmationCard(action, self.level, self.catalog,
                                    can_execute=ACTIONS_EXECUTE, parent=self)
            if card.exec() != ConfirmationCard.DialogCode.Accepted:
                return
            if card.dont_ask_again:
                self.skipped.add(action.id)
                self.settings.setValue("skipConfirm", sorted(self.skipped))
        if not ACTIONS_EXECUTE:
            preview = action.preview() or action.label
            self.statusBar().showMessage(
                f"Preview only in this build. Would run: {preview}", 8000)

    def _not_yet(self, what: str, milestone: str) -> None:
        self.statusBar().showMessage(f"{what} arrives in milestone {milestone}.", 6000)

    def _append_log(self, entry: LogEntry) -> None:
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
                                 "Install Git from https://git-scm.com and start GitSherpa again.")
            return

        def done(result) -> None:
            ver = parse_version(result.out)
            if ver is None:
                self.statusBar().showMessage("Could not determine the git version.")
            elif ver < MIN_GIT_VERSION:
                need = ".".join(map(str, MIN_GIT_VERSION))
                QMessageBox.warning(self, DISPLAY_NAME,
                                    f"Git {'.'.join(map(str, ver))} is older than {need}. "
                                    "Some features may not work. Please update Git.")
            else:
                self.statusBar().showMessage(f"git {'.'.join(map(str, ver))} ready", 5000)

        self.runner.start(["--version"], done, label="Check git version")


def selectable_widgets(root: QWidget) -> list[QWidget]:
    """Every widget a user can select, for the H-1/H-8 coverage test."""
    from PySide6.QtWidgets import QAbstractButton, QAbstractItemView

    out: list[QWidget] = []
    for cls in (QAbstractButton, QComboBox, QAbstractItemView):
        for w in root.findChildren(cls):
            if w.objectName().startswith("qt_"):
                continue  # Qt internals, e.g. the toolbar overflow button
            if isinstance(w, QAbstractItemView) and isinstance(w.parentWidget(), QWidget) \
                    and w.parentWidget().inherits("QComboBoxPrivateContainer"):
                continue  # a combo's popup list; covered via the combo's item data
            out.append(w)
    return out


__all__ = ["MainWindow", "selectable_widgets", "HELP_KEY"]
