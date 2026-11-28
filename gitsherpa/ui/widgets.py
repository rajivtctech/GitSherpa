"""Reusable widgets: file lists and the diff viewer (SPEC F-2, F-3)."""

from __future__ import annotations

import html
from pathlib import Path

from PySide6.QtCore import QItemSelectionModel, QPointF, QRect, Qt, Signal
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QPainter, QPen, QSyntaxHighlighter,
                           QTextCharFormat)
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QPlainTextEdit, QStackedWidget, QStyle,
                               QStyledItemDelegate, QStyleOptionViewItem, QTextBrowser,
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


# ─────────────────────────────── Syntax highlighting (F-3) ─────────────────────
# Small regex highlighter: keywords, strings, comments and numbers for common
# languages, chosen by file extension. No dependency: the aim is readability,
# not a full lexer.

import re as _re  # noqa: E402

_KW = {
    "py": "False None True and as assert async await break class continue def del elif else "
          "except finally for from global if import in is lambda nonlocal not or pass raise "
          "return try while with yield match case self",
    "c": "auto break case char const continue default do double else enum extern float for goto "
         "if inline int long register return short signed sizeof static struct switch typedef "
         "union unsigned void volatile while bool true false nullptr class public private "
         "protected virtual template typename namespace using new delete this override uint8_t "
         "uint16_t uint32_t int8_t int16_t int32_t size_t setup loop",
    "js": "break case catch class const continue debugger default delete do else export extends "
          "finally for function if import in instanceof let new return super switch this throw "
          "try typeof var void while with yield async await null true false undefined of",
    "java": "abstract boolean break byte case catch char class const continue default do double "
            "else enum extends final finally float for if implements import instanceof int "
            "interface long new package private protected public return short static super "
            "switch synchronized this throw throws try void volatile while true false null var",
    "go": "break case chan const continue default defer else fallthrough for func go goto if "
          "import interface map package range return select struct switch type var nil true false",
    "rs": "as break const continue crate else enum extern false fn for if impl in let loop match "
          "mod move mut pub ref return self Self static struct super trait true type unsafe use "
          "where while async await dyn",
    "sh": "if then else elif fi for while do done case esac in function return local export "
          "echo exit set unset",
}
_EXT = {
    "py": "py", "pyw": "py", "c": "c", "h": "c", "cpp": "c", "cc": "c", "hpp": "c", "ino": "c",
    "cs": "java", "java": "java", "kt": "java", "js": "js", "mjs": "js", "ts": "js", "tsx": "js",
    "jsx": "js", "go": "go", "rs": "rs", "sh": "sh", "bash": "sh", "html": "html", "htm": "html",
    "xml": "html", "svg": "html", "css": "css", "json": "json", "yml": "yaml", "yaml": "yaml",
    "toml": "yaml", "ini": "yaml", "md": "md",
}
_HASH_COMMENT = {"py", "sh", "yaml"}
_SLASH_COMMENT = {"c", "js", "java", "go", "rs", "css"}
_STR = _re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'')
_NUM = _re.compile(r"\b(?:0x[0-9a-fA-F]+|\d+(?:\.\d+)?)\b")
_TAG = _re.compile(r"</?[A-Za-z][\w:-]*|/?>")
_ATTR = _re.compile(r'\b[\w:-]+(?==)')
_KEY = _re.compile(r'^\s*"?[\w.-]+"?\s*(?=[:=])')
_LANGS = sorted(set(_EXT.values()))


def language_for(path: str | None) -> str | None:
    if not path or "." not in path:
        return None
    return _EXT.get(path.rsplit(".", 1)[-1].lower())


class _DiffHighlighter(QSyntaxHighlighter):
    """Diff backgrounds plus per-language token colours.

    The block state carries the current file's language from each
    "diff --git a/x b/x" header to the lines below it.
    """

    def __init__(self, doc):
        super().__init__(doc)
        self.default_lang: str | None = None
        self._kw_re = {k: _re.compile(r"\b(?:" + "|".join(v.split()) + r")\b") for k, v in _KW.items()}
        mk = QTextCharFormat
        self.add, self.dele, self.hunk, self.meta = mk(), mk(), mk(), mk()
        self.add.setBackground(QColor(46, 160, 67, 56))
        self.dele.setBackground(QColor(248, 81, 73, 56))
        self.hunk.setForeground(QColor(HUNK_FG))
        self.meta.setFontWeight(QFont.Weight.Bold)
        self.tok = {}
        for name, colour, italic in (("kw", "#8250df", False), ("str", "#0a6e31", False),
                                     ("com", "#6e7781", True), ("num", "#0550ae", False),
                                     ("tag", "#116329", False), ("key", "#953800", False)):
            f = mk()
            f.setForeground(QColor(colour))
            f.setFontItalic(italic)
            self.tok[name] = f

    def set_default_language(self, lang: str | None) -> None:
        self.default_lang = lang
        self.rehighlight()

    def _lang(self) -> str | None:
        prev = self.previousBlockState()
        return _LANGS[prev] if 0 <= prev < len(_LANGS) else self.default_lang

    def highlightBlock(self, text: str) -> None:  # noqa: N802 (Qt API)
        lang = self._lang()
        if text.startswith("diff --git "):
            lang = language_for(text.rsplit(" b/", 1)[-1])
            self.setFormat(0, len(text), self.meta)
        elif text.startswith("@@"):
            self.setFormat(0, len(text), self.hunk)
        elif text.startswith(("+++", "---", "index ", "new file", "deleted file", "similarity",
                              "rename ")):
            self.setFormat(0, len(text), self.meta)
        elif text[:1] in ("+", "-", " "):
            base = self.add if text[0] == "+" else self.dele if text[0] == "-" else None
            if base is not None:
                self.setFormat(0, len(text), base)
            if lang:
                self._tokens(text, lang, base)
        self.setCurrentBlockState(_LANGS.index(lang) if lang in _LANGS else -1)

    def _apply(self, start: int, length: int, name: str, base) -> None:
        f = QTextCharFormat(self.tok[name])
        if base is not None:
            f.setBackground(base.background())
        self.setFormat(start, length, f)

    def _tokens(self, text: str, lang: str, base) -> None:
        body, off = text[1:], 1
        if lang in self._kw_re:
            for m in self._kw_re[lang].finditer(body):
                self._apply(off + m.start(), m.end() - m.start(), "kw", base)
        if lang in ("html",):
            for m in _TAG.finditer(body):
                self._apply(off + m.start(), m.end() - m.start(), "tag", base)
            for m in _ATTR.finditer(body):
                self._apply(off + m.start(), m.end() - m.start(), "key", base)
        if lang in ("json", "yaml", "css"):
            m = _KEY.match(body)
            if m:
                self._apply(off + m.start(), m.end() - m.start(), "key", base)
        if lang == "md" and body.lstrip().startswith("#"):
            self._apply(off, len(body), "kw", base)
        for m in _NUM.finditer(body):
            self._apply(off + m.start(), m.end() - m.start(), "num", base)
        for m in _STR.finditer(body):
            self._apply(off + m.start(), m.end() - m.start(), "str", base)
        com = None
        if lang in _HASH_COMMENT:
            com = self._comment_start(body, "#")
        if com is None and lang in _SLASH_COMMENT:
            com = self._comment_start(body, "//")
            if com is None:
                i = body.find("/*")
                com = i if i >= 0 else None
        if com is None and lang == "html":
            i = body.find("<!--")
            com = i if i >= 0 else None
        if com is not None:
            self._apply(off + com, len(body) - com, "com", base)

    @staticmethod
    def _comment_start(body: str, marker: str) -> int | None:
        """First comment marker that isn't inside a string."""
        in_str = None
        i = 0
        while i < len(body):
            ch = body[i]
            if in_str:
                if ch == "\\":
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
            elif ch in "\"'":
                in_str = ch
            elif body.startswith(marker, i):
                return i
            i += 1
        return None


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
        self.patchable = False
        # File headers (diff --git, index, ---/+++) mean nothing to beginners;
        # pages switch them on from Climber level.
        self.show_headers = True
        self.show_message("Select a file to see what changed.")

    # ------------------------------------------------------------ public

    def show_message(self, text: str, title: str = "") -> None:
        self._diff = ""
        self.patchable = False
        self.title.setText(title)
        self.message.setText(text)
        self.stack.setCurrentWidget(self.message)

    def show_diff(self, diff: str, title: str, path: str | None = None) -> None:
        self.patchable = True
        self._hl.set_default_language(language_for(path or title.split(" (")[0].split(" in ")[0]))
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
        self.show_diff(diff, title, rel)
        self.patchable = False  # synthetic: not a patch git can apply

    @property
    def raw(self) -> str:
        """The full diff text, as shown inline when headers are on."""
        return self._diff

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


# ─────────────────────────────── History graph ─────────────────────────────────


GRAPH_ROLE = Qt.ItemDataRole.UserRole + 10
LANE_W = 14
LANE_COLOURS = ["#1f77b4", "#d62728", "#2ca02c", "#9467bd", "#ff7f0e", "#17becf", "#8c564b",
                "#e377c2"]


class GraphDelegate(QStyledItemDelegate):
    """Paints the lane graph, then the subject and ref labels, in column 0."""

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        row = index.data(GRAPH_ROLE)
        if row is None:
            return super().paint(painter, option, index)
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        style = opt.widget.style() if opt.widget else None
        text = opt.text
        opt.text = ""
        if style:
            style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)
        r: QRect = option.rect
        top, bottom, mid = r.top(), r.bottom() + 1, r.center().y()
        x = lambda i: r.left() + 8 + i * LANE_W  # noqa: E731
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        def pen(i: int) -> QPen:
            p = QPen(QColor(LANE_COLOURS[i % len(LANE_COLOURS)]))
            p.setWidthF(2.0)
            return p

        c = row.commit
        # Top half: lanes coming down into this row.
        for i, oid in enumerate(row.before):
            if oid is None:
                continue
            painter.setPen(pen(i))
            if oid == c.oid:
                painter.drawLine(QPointF(x(i), top), QPointF(x(row.col), mid))
            elif i < len(row.after) and row.after[i] == oid:
                painter.drawLine(QPointF(x(i), top), QPointF(x(i), mid))
        # Bottom half: lanes leaving this row.
        for i, oid in enumerate(row.after):
            if oid is None:
                continue
            painter.setPen(pen(i))
            # A lane that already carried this oid from above passes straight
            # through, even if the oid is also one of this commit's parents.
            carried = i != row.col and i < len(row.before) and row.before[i] == oid
            if carried:
                painter.drawLine(QPointF(x(i), mid), QPointF(x(i), bottom))
            elif oid in c.parents:
                painter.drawLine(QPointF(x(row.col), mid), QPointF(x(i), bottom))
        # The commit dot (hollow for merges).
        painter.setPen(pen(row.col))
        painter.setBrush(QColor("white") if c.is_merge else QColor(LANE_COLOURS[row.col % len(LANE_COLOURS)]))
        painter.drawEllipse(QPointF(x(row.col), mid), 4.5, 4.5)

        # Ref labels, then the subject.
        tx = x(row.width - 1) + LANE_W
        fm = option.fontMetrics
        for ref in c.refs:
            name = ref.replace("HEAD -> ", "▶ ").replace("tag: ", "🏷 ")
            w = fm.horizontalAdvance(name) + 10
            box = QRect(tx, mid - fm.height() // 2 - 1, w, fm.height() + 2)
            painter.setPen(QColor("#6f42c1") if "tag" in ref else QColor("#1a7f37"))
            painter.setBrush(QColor(111, 66, 193, 30) if "tag" in ref else QColor(26, 127, 55, 30))
            painter.drawRoundedRect(box, 4, 4)
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, name)
            tx += w + 4
        painter.setPen(opt.palette.color(opt.palette.ColorRole.HighlightedText
                                         if option.state & QStyle.StateFlag.State_Selected
                                         else opt.palette.ColorRole.Text))
        painter.drawText(QRect(tx, top, r.right() - tx, r.height()),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         fm.elidedText(text, Qt.TextElideMode.ElideRight, max(0, r.right() - tx)))
        painter.restore()
