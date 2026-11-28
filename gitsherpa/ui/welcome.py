"""First-run welcome and the guided tour (SPEC F-11).

The welcome window checks Git, lets the user pick a level, asks for a name and
email if Git has none, and offers the tour. The tour is a small card that walks
the workflow rail on the practice project (gitsherpa/practice.py): each page
selects a step and says what to look at and try there.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QDialog, QDialogButtonBox, QFormLayout,
                               QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QRadioButton, QVBoxLayout, QWidget)

from .. import DISPLAY_NAME
from ..git.parsers import parse_version
from ..git.runner import MIN_GIT_VERSION, run_git
from ..help.catalog import HelpCatalog
from ..levels import RAIL_STEPS, STEP_LABELS, Level, Step
from .help_filter import set_help


def git_check(git: str | None) -> tuple[bool, str]:
    """(usable, message) for the welcome window's Git line."""
    if git is None:
        return False, ("✗ Git was not found. Install it from https://git-scm.com, "
                       f"then start {DISPLAY_NAME} again.")
    r = run_git(["--version"], None, git=git, timeout=15)
    ver = parse_version(r.out) if r.ok else None
    if ver is None:
        return False, "✗ Git is installed but did not report its version."
    text = ".".join(map(str, ver))
    if ver < MIN_GIT_VERSION:
        need = ".".join(map(str, MIN_GIT_VERSION))
        return True, f"⚠ Git {text} found. Version {need} or newer is recommended; please update."
    return True, f"✓ Git {text} found."


WIDTH = 600


def _reserve(label: QLabel, width: int) -> None:
    label.setMinimumHeight(label.fontMetrics().boundingRect(
        0, 0, width, 2000, Qt.TextFlag.TextWordWrap, label.text()).height() + 4)


class WelcomeDialog(QDialog):
    def __init__(self, catalog: HelpCatalog, level: Level, git: str | None,
                 need_identity: bool, parent: QWidget | None = None):
        super().__init__(parent)
        self.catalog = catalog
        self.setWindowTitle(f"Welcome to {DISPLAY_NAME}")
        self.setFixedWidth(WIDTH)
        lay = QVBoxLayout(self)

        head = QLabel(f"<h2>Welcome to {DISPLAY_NAME}</h2>")
        lay.addWidget(head)
        intro = QLabel(catalog.plain("welcome.intro", Level.BASECAMP))
        intro.setWordWrap(True)
        lay.addWidget(intro)

        self.git_ok, msg = git_check(git)
        self.git_label = QLabel(msg)
        self.git_label.setObjectName("gitCheck")
        self.git_label.setWordWrap(True)
        self.git_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.git_label)

        box = QGroupBox("How much help would you like?")
        bl = QVBoxLayout(box)
        self.levels = QButtonGroup(self)
        for lv in Level:
            rb = set_help(QRadioButton(f"{lv.title}", box), "welcome.level")
            self.levels.addButton(rb, int(lv))
            bl.addWidget(rb)
        self.level_text = QLabel(box)
        self.level_text.setWordWrap(True)
        self.level_text.setObjectName("levelText")
        bl.addWidget(self.level_text)
        note = QLabel("You can change this at any time with the Level box in the toolbar.")
        note.setWordWrap(True)
        bl.addWidget(note)
        lay.addWidget(box)
        self.levels.idToggled.connect(self._level_toggled)
        self.levels.button(int(level)).setChecked(True)
        self._level_toggled(int(level), True)

        self.name = self.email = None
        if need_identity:
            idbox = QGroupBox("Your name and email (for your snapshots)")
            form = QFormLayout(idbox)
            hint = QLabel(catalog.plain("welcome.identity", Level.BASECAMP))
            hint.setWordWrap(True)
            form.addRow(hint)
            self.name = set_help(QLineEdit(idbox), "ui.identity_name")
            self.name.setPlaceholderText("Asha Verma")
            self.email = set_help(QLineEdit(idbox), "ui.identity_email")
            self.email.setPlaceholderText("asha@example.com")
            form.addRow("Name:", self.name)
            form.addRow("Email:", self.email)
            lay.addWidget(idbox)

        self.tour = set_help(QCheckBox("Open a practice project and take the 2-minute tour"),
                             "welcome.tour")
        self.tour.setChecked(level <= Level.TREKKER)
        lay.addWidget(self.tour)

        buttons = QDialogButtonBox(self)
        start = set_help(buttons.addButton("Start", QDialogButtonBox.ButtonRole.AcceptRole),
                         "ui.dialog_ok")
        set_help(buttons.addButton("Skip", QDialogButtonBox.ButtonRole.RejectRole),
                 "ui.dialog_cancel")
        start.setDefault(True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        # Wrapped labels (in group boxes especially) don't report the height
        # they need, so reserve it for the dialog's fixed width.
        _reserve(intro, WIDTH - 40)
        _reserve(self.git_label, WIDTH - 40)
        _reserve(note, WIDTH - 70)
        self.level_text.setMinimumHeight(max(
            self.level_text.fontMetrics().boundingRect(
                0, 0, WIDTH - 70, 1000, Qt.TextFlag.TextWordWrap,
                catalog.plain(lv.help_key, Level.BASECAMP)).height() for lv in Level))
        if need_identity:
            _reserve(hint, WIDTH - 70)

    def _level_toggled(self, lid: int, checked: bool) -> None:
        if checked:
            self.level_text.setText(self.catalog.plain(Level(lid).help_key, Level.BASECAMP))

    @property
    def level(self) -> Level:
        return Level(self.levels.checkedId())

    def identity(self) -> tuple[str, str] | None:
        """The name and email typed, if both look usable."""
        if self.name is None or self.email is None:
            return None
        name, email = self.name.text().strip(), self.email.text().strip()
        return (name, email) if name and "@" in email else None


# The tour: (help key, rail step or None). Text lives in ui.toml as tour.*.
TOUR: tuple[tuple[str, Step | None], ...] = (
    ("tour.intro", None),
    *((f"tour.{int(s)}", s) for s in RAIL_STEPS),
    ("tour.done", None),
)


class TourCard(QDialog):
    """A small non-modal card that walks the rail (SPEC F-11)."""

    def __init__(self, win, parent: QWidget | None = None):
        super().__init__(parent or win)
        self.win = win
        self.setWindowTitle("Guided tour")
        self.setModal(False)
        self.setWindowFlag(Qt.WindowType.Tool, True)
        self.setMinimumWidth(420)
        self.index = 0
        lay = QVBoxLayout(self)
        self.title = QLabel(self)
        self.title.setObjectName("tourTitle")
        self.body = QLabel(self)
        self.body.setWordWrap(True)
        self.body.setObjectName("tourBody")
        self.body.setMinimumHeight(110)
        self.body.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(self.title)
        lay.addWidget(self.body, 1)
        row = QHBoxLayout()
        self.count = QLabel(self)
        row.addWidget(self.count)
        row.addStretch(1)
        self.close_btn = set_help(QPushButton("Close tour"), "tour.close")
        self.back_btn = set_help(QPushButton("◀ Back"), "tour.back")
        self.next_btn = set_help(QPushButton("Next ▶"), "tour.next")
        self.next_btn.setDefault(True)
        for b in (self.close_btn, self.back_btn, self.next_btn):
            row.addWidget(b)
        lay.addLayout(row)
        self.close_btn.clicked.connect(self.close)
        self.back_btn.clicked.connect(lambda: self.show_page(self.index - 1))
        self.next_btn.clicked.connect(self._next)
        self.show_page(0)

    def _next(self) -> None:
        if self.index >= len(TOUR) - 1:
            self.close()
        else:
            self.show_page(self.index + 1)

    def show_page(self, index: int) -> None:
        self.index = max(0, min(index, len(TOUR) - 1))
        key, step = TOUR[self.index]
        if step is not None:
            self.title.setText(f"<b>Step {int(step)}: {STEP_LABELS[step]}</b>")
            self.win.goto_step(step)
        elif key == "tour.intro":
            self.title.setText("<b>The workflow, step by step</b>")
            self.win.goto_step(Step.GET_PROJECT, show_help=False)
        else:
            self.title.setText("<b>That's the tour</b>")
        self.body.setText(self.win.catalog.plain(key, self.win.level))
        self.count.setText(f"{self.index + 1} of {len(TOUR)}")
        self.back_btn.setEnabled(self.index > 0)
        self.next_btn.setText("Finish" if self.index == len(TOUR) - 1 else "Next ▶")


__all__ = ["WelcomeDialog", "TourCard", "TOUR", "git_check"]
