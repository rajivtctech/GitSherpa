"""Reusable widgets: file lists and the diff viewer (SPEC F-2, F-3)."""

from __future__ import annotations

import html
from pathlib import Path

from PySide6.QtCore import QItemSelectionModel, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QSyntaxHighlighter, QTextCharFormat
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QPlainTextEdit, QStackedWidget, QTextBrowser,
                               QVBoxLayout, QWidget)

from ..git.parsers import EntryKind, StatusEntry, is_binary_diff, side_by_side
from .help_filter import set_help

MAX_DIFF_CHARS = 2_000_000
MAX_NEW_FILE_BYTES = 1_000_000

# Colours chosen to read on both light and dark themes (translucent backgrounds).
ADD_BG, DEL_BG, HUNK_FG = "rgba(46,160,67,0.22)", "rgba(248,81,73,0.22)", "#6f42c1"

_UNSTAGED_WORDS = {"M": "changed", "D": "deleted", "T": "type changed", "A": "new"}
_STAGED_WORDS = {"A": "new", "M": "changed", "D": "deleted", "R": "renamed", "C": "copied",
                 "T": "type changed"}


def describe(entry: StatusEntry, staged_side: bool) -> str:
    """One plain word for a file's state, as shown next to its name."""
    if entry.kind is EntryKind.UNTRACKED:
        return "new"
    if entry.kind is EntryKind.UNMERGED:
        return "conflict"
    code = entry.x if staged_side else entry.y
    words = _STAGED_WORDS if staged_side else _UNSTAGED_WORDS
    return words.get(code, code)


def mono_font() -> QFont:
    return QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)


class FileList(QListWidget):
    """A list of StatusEntry rows. Keeps the selection across refreshes."""

    def __init__(self, help_key: str, staged_side: bool = False, parent: QWidget | None = None):
        super().__init__(parent)
        set_help(self, help_key)
        self.staged_side = staged_side
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setAlternatingRowColors(True)

    def set_entries(self, entries: list[StatusEntry]) -> None:
        keep = set(self.selected_paths())
        current = self.currentItem().data(Qt.ItemDataRole.UserRole).path if self.currentItem() else None
        self.blockSignals(True)
        self.clear()
        for e in sorted(entries, key=lambda x: x.path.lower()):
            word = describe(e, self.staged_side)
            shown = f"{e.orig_path} → {e.path}" if e.orig_path and self.staged_side else e.path
            it = QListWidgetItem(f"{shown}    ({word})")
            it.setData(Qt.ItemDataRole.UserRole, e)
            if word == "conflict":
                it.setForeground(QColor("#b3261e"))
            self.addItem(it)
            if e.path in keep:
                it.setSelected(True)
            if e.path == current:
                self.setCurrentItem(it, QItemSelectionModel.SelectionFlag.NoUpdate)
        self.blockSignals(False)
        self.itemSelectionChanged.emit()

    def selected_entries(self) -> list[StatusEntry]:
        return [it.data(Qt.ItemDataRole.UserRole) for it in self.selectedItems()]

    def selected_paths(self) -> list[str]:
        return [e.path for e in self.selected_entries()]

    def entries(self) -> list[StatusEntry]:
        return [self.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.count())]


class _DiffHighlighter(QSyntaxHighlighter):
    def __init__(self, doc):
        super().__init__(doc)
        self.add = QTextCharFormat()
        self.add.setBackground(QColor(46, 160, 67, 56))
        self.dele = QTextCharFormat()
        self.dele.setBackground(QColor(248, 81, 73, 56))
        self.hunk = QTextCharFormat()
        self.hunk.setForeground(QColor(HUNK_FG))
        self.meta = QTextCharFormat()
        self.meta.setFontWeight(QFont.Weight.Bold)

    def highlightBlock(self, text: str) -> None:  # noqa: N802 (Qt API)
        if text.startswith("@@"):
            self.setFormat(0, len(text), self.hunk)
        elif text.startswith(("+++", "---", "diff --git", "index ", "new file", "deleted file")):
            self.setFormat(0, len(text), self.meta)
        elif text.startswith("+"):
            self.setFormat(0, len(text), self.add)
        elif text.startswith("-"):
            self.setFormat(0, len(text), self.dele)


class DiffView(QWidget):
    """Inline or side-by-side diff of one file (SPEC F-3)."""

    side_by_side_toggled = Signal(bool)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        set_help(self, "ui.diff_view")
        self.title = QLabel("", self)
        self.title.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.sbs_box = set_help(QCheckBox("Side by side", self), "ui.diff_side_by_side")
        self.sbs_box.toggled.connect(self._rerender)

        self.inline = QPlainTextEdit(self)
        self.inline.setReadOnly(True)
        self.inline.setFont(mono_font())
        self.inline.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self._hl = _DiffHighlighter(self.inline.document())
        self.sbs = QTextBrowser(self)
        self.sbs.setFont(mono_font())
        self.message = QLabel("", self)
        self.message.setWordWrap(True)
        self.message.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.message.setMargin(12)

        self.stack = QStackedWidget(self)
        for w in (self.message, self.inline, self.sbs):
            self.stack.addWidget(w)

        head = QHBoxLayout()
        head.addWidget(self.title, 1)
        head.addWidget(self.sbs_box)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(head)
        lay.addWidget(self.stack, 1)
        self._diff = ""
        # File headers (diff --git, index, ---/+++) mean nothing to beginners;
        # pages switch them on from Climber level.
        self.show_headers = True
        self.show_message("Select a file to see what changed.")

    # ------------------------------------------------------------ public

    def show_message(self, text: str, title: str = "") -> None:
        self._diff = ""
        self.title.setText(title)
        self.message.setText(text)
        self.stack.setCurrentWidget(self.message)

    def show_diff(self, diff: str, title: str) -> None:
        self.title.setText(f"<b>{html.escape(title)}</b>")
        if not diff.strip():
            self.show_message("No differences to show.", f"<b>{html.escape(title)}</b>")
            return
        if is_binary_diff(diff):
            self.show_message("This is a binary file (for example an image or a program), "
                              "so there are no lines to compare. Git still tracks its changes.",
                              f"<b>{html.escape(title)}</b>")
            return
        if len(diff) > MAX_DIFF_CHARS:
            self.show_message(f"This change is too large to display here "
                              f"({len(diff) / 1e6:.1f} million characters). Open the file in "
                              "your editor to look at it.", f"<b>{html.escape(title)}</b>")
            return
        self._diff = diff
        self._rerender()

    def show_new_file(self, path: Path, rel: str) -> None:
        """An untracked file has no diff: show its whole content as added lines."""
        title = f"{rel} (new file)"
        try:
            size = path.stat().st_size
            if size > MAX_NEW_FILE_BYTES:
                self.show_message(f"New file, {size / 1e6:.1f} MB: too large to preview.", title)
                return
            data = path.read_bytes()
        except OSError as e:
            self.show_message(f"Can't read this file: {e.strerror}.", title)
            return
        if b"\0" in data[:8000]:
            self.show_message("New binary file (for example an image). No lines to show.", title)
            return
        lines = data.decode("utf-8", errors="replace").splitlines()
        diff = f"@@ -0,0 +1,{len(lines)} @@\n" + "\n".join("+" + ln for ln in lines)
        self.show_diff(diff, title)

    @property
    def side_by_side_mode(self) -> bool:
        return self.sbs_box.isChecked()

    # ------------------------------------------------------------ rendering

    def _rerender(self) -> None:
        if not self._diff:
            return
        if self.sbs_box.isChecked():
            self.sbs.setHtml(self._sbs_html(self._diff))
            self.stack.setCurrentWidget(self.sbs)
        else:
            text = self._diff
            if not self.show_headers:
                lines = text.split("\n")
                first = next((i for i, ln in enumerate(lines) if ln.startswith("@@")), 0)
                text = "\n".join(lines[first:])
            self.inline.setPlainText(text)
            self.stack.setCurrentWidget(self.inline)

    @staticmethod
    def _sbs_html(diff: str) -> str:
        rows = []
        for r in side_by_side(diff):
            if r.kind == "hunk":
                rows.append(f'<tr><td colspan="4" style="color:{HUNK_FG};padding-top:6px">'
                            f"{html.escape(r.left)}</td></tr>")
                continue
            lbg = DEL_BG if r.kind in ("del", "change") else ""
            rbg = ADD_BG if r.kind in ("add", "change") else ""
            def cell(no, text, bg):
                style = f' style="background:{bg}"' if bg else ""
                n = "" if no is None else str(no)
                return (f'<td style="color:gray;text-align:right;padding-right:6px">{n}</td>'
                        f"<td{style}>{html.escape(text).replace(' ', '&nbsp;') or '&nbsp;'}</td>")
            rows.append(f"<tr>{cell(r.left_no, r.left, lbg)}{cell(r.right_no, r.right, rbg)}</tr>")
        return ('<table width="100%" cellspacing="0" cellpadding="1" '
                'style="font-family:monospace;white-space:pre">'
                '<tr><th></th><th align="left">Before</th><th></th><th align="left">After</th></tr>'
                + "".join(rows) + "</table>")
