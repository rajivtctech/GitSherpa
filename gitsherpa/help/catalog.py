"""Help catalog (SPEC §5): loads level-specific help text and renders it to HTML.

Data files live in gitsherpa/help/<lang>/:
  actions.toml   one table per action id (keys become "action.<id>")
  ui.toml        one table per UI help key ("step.3", "level.1", "ui.undo" ...)
  glossary.toml  one table per term: short, long

Each help table has l1 ... l4. For actions, l1 is the H-3 template (what,
analogy, changes, unchanged, undo). l2-l4 are strings. In any text,
[[term]] or [[term|shown words]] links to the glossary.
"""

from __future__ import annotations

import html
import re
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass, field
from importlib import resources

from ..levels import Level

L1_FIELDS = ("what", "analogy", "changes", "unchanged", "undo")
L1_HEADINGS = {
    "what": "What this does",
    "analogy": "Think of it like…",
    "changes": "What will change",
    "unchanged": "What won't change",
    "undo": "How to undo",
}
_LINK = re.compile(r"\[\[([a-z0-9 _-]+)(?:\|([^\]]+))?\]\]")


@dataclass
class HelpEntry:
    key: str
    texts: dict[Level, str | dict[str, str]] = field(default_factory=dict)
    min_level: Level = Level.BASECAMP  # UI keys for expert-only widgets set this

    def for_level(self, level: Level) -> tuple[Level, str | dict[str, str]] | None:
        """Text for `level`, else the nearest level that has text, preferring
        more help (lower levels) over less when equally near."""
        if level in self.texts:
            return level, self.texts[level]
        for distance in range(1, 4):
            for cand in (level - distance, level + distance):
                if Level.BASECAMP <= cand <= Level.SUMMIT and Level(cand) in self.texts:
                    lv = Level(cand)
                    return lv, self.texts[lv]
        return None


@dataclass
class GlossaryTerm:
    term: str
    short: str
    long: str


class HelpCatalog:
    def __init__(self, lang: str = "en") -> None:
        self.lang = lang
        self.entries: dict[str, HelpEntry] = {}
        self.glossary: dict[str, GlossaryTerm] = {}
        self._load()

    # ------------------------------------------------------------ loading

    def _read(self, name: str) -> dict:
        res = resources.files("gitsherpa.help").joinpath(self.lang, name)
        if not res.is_file():
            return {}
        return tomllib.loads(res.read_text(encoding="utf-8"))

    def _load(self) -> None:
        for key, table in self._read("actions.toml").items():
            self._add(f"action.{key}", table)
        for key, table in self._read("ui.toml").items():
            self._add(key, table)
        for term, t in self._read("glossary.toml").items():
            self.glossary[term] = GlossaryTerm(term, t.get("short", ""), t.get("long", ""))

    def _add(self, key: str, table: dict) -> None:
        if key in self.entries:
            raise ValueError(f"duplicate help key {key!r}")
        entry = HelpEntry(key, min_level=Level(int(table.get("min_level", 1))))
        for lv in Level:
            val = table.get(f"l{int(lv)}")
            if val is not None:
                entry.texts[lv] = val
        self.entries[key] = entry

    # ------------------------------------------------------------ queries

    def has(self, key: str) -> bool:
        return key in self.entries

    def get(self, key: str, level: Level) -> tuple[Level, str | dict[str, str]] | None:
        e = self.entries.get(key)
        return e.for_level(level) if e else None

    def plain(self, key: str, level: Level) -> str:
        """Short plain text for tooltips: the L1 'what' field or the string."""
        got = self.get(key, level)
        if got is None:
            return ""
        _, text = got
        raw = text["what"] if isinstance(text, dict) else text
        return _LINK.sub(lambda m: m.group(2) or m.group(1), raw).replace("`", "")

    # ------------------------------------------------------------ rendering

    def render(self, key: str, level: Level, *, title: str = "",
               command: str | None = None, destructive: bool = False,
               undo_note: str = "") -> str:
        """HTML for the help panel or the confirmation card."""
        parts: list[str] = []
        if title:
            parts.append(f"<h3>{html.escape(title)}</h3>")
        if destructive:
            parts.append('<p><span style="background:#b3261e;color:white;padding:1px 6px;'
                         'border-radius:3px;"><b>Destructive</b></span></p>')
        got = self.get(key, level)
        if got is None:
            parts.append(f"<p><i>No help text for <code>{html.escape(key)}</code>.</i></p>")
        else:
            _, text = got
            if isinstance(text, dict):
                for f in L1_FIELDS:
                    if text.get(f):
                        parts.append(f"<p><b>{L1_HEADINGS[f]}</b><br>{self._inline(text[f])}</p>")
            else:
                parts.append(f"<p>{self._inline(text)}</p>")
        if undo_note and (destructive or level >= Level.TREKKER):
            parts.append(f"<p><i>{html.escape(undo_note)}</i></p>")
        if command:
            parts.append(f'<p style="margin-top:8px"><b>Command</b></p>'
                         f'<pre style="background:rgba(127,127,127,0.15);padding:6px;">'
                         f"{html.escape(command)}</pre>")
        return "\n".join(parts)

    def render_glossary(self, term: str | None = None) -> str:
        if term and term in self.glossary:
            g = self.glossary[term]
            return (f"<h3>{html.escape(g.term.capitalize())}</h3>"
                    f"<p><b>{self._inline(g.short)}</b></p><p>{self._inline(g.long)}</p>"
                    '<p><a href="glossary:">← All terms</a></p>')
        items = "".join(
            f'<li><a href="glossary:{html.escape(t)}">{html.escape(t)}</a>: '
            f"{self._inline(g.short)}</li>"
            for t, g in sorted(self.glossary.items()))
        return f"<h3>Glossary</h3><ul>{items}</ul>"

    def _inline(self, text: str) -> str:
        """Escape, keep paragraph breaks, turn [[links]] into anchors, `code` into <code>."""
        out = html.escape(text.strip())
        out = _LINK.sub(lambda m: f'<a href="glossary:{m.group(1)}">{m.group(2) or m.group(1)}</a>', out)
        out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
        return out.replace("\n\n", "<br><br>")

    # ------------------------------------------------------------ validation (H-8)

    def problems(self, registry: Iterable, ui_keys: Iterable[str] = ()) -> list[str]:
        """Every gap in the help text. An empty list means full coverage."""
        found: list[str] = []
        action_keys = set()
        for action in registry:
            action_keys.add(action.help_key)
            entry = self.entries.get(action.help_key)
            if entry is None:
                found.append(f"{action.help_key}: no help entry")
                continue
            for lv in Level:
                if not action.visible_at(lv):
                    continue
                text = entry.texts.get(lv)
                if text is None:
                    found.append(f"{action.help_key}: missing l{int(lv)}")
                elif lv == Level.BASECAMP:
                    if not isinstance(text, dict):
                        found.append(f"{action.help_key}: l1 must use the template {L1_FIELDS}")
                    else:
                        found += [f"{action.help_key}: l1 missing '{f}'"
                                  for f in L1_FIELDS if not str(text.get(f, "")).strip()]
                elif not isinstance(text, str) or not text.strip():
                    found.append(f"{action.help_key}: l{int(lv)} must be non-empty text")
        for key in ui_keys:
            entry = self.entries.get(key)
            if entry is None:
                found.append(f"{key}: no help entry")
                continue
            found += [f"{key}: missing l{int(lv)}" for lv in Level
                      if lv >= entry.min_level and lv not in entry.texts]
        for key, entry in self.entries.items():
            if key.startswith("action.") and key not in action_keys:
                found.append(f"{key}: help for an action that is not registered")
            for lv, text in entry.texts.items():
                for chunk in (text.values() if isinstance(text, dict) else [text]):
                    for m in _LINK.finditer(str(chunk)):
                        if m.group(1) not in self.glossary:
                            found.append(f"{key} l{int(lv)}: unknown glossary term [[{m.group(1)}]]")
        for term, g in self.glossary.items():
            for m in _LINK.finditer(g.short + g.long):
                if m.group(1) not in self.glossary:
                    found.append(f"glossary {term}: unknown term [[{m.group(1)}]]")
        return found


_default: HelpCatalog | None = None


def default_catalog() -> HelpCatalog:
    global _default
    if _default is None:
        _default = HelpCatalog()
    return _default
