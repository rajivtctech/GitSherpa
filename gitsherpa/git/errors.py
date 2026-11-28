"""Plain-language explanations of git error messages (SPEC H-7).

Entries live in help/<lang>/errors.toml: a `match` regular expression and
l1-l4 text. The first entry that matches git's stderr wins, so specific
patterns must come before general ones in the file.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from importlib import resources

from ..levels import Level


@dataclass
class ErrorHelp:
    key: str
    pattern: re.Pattern[str]
    texts: dict[Level, str]


class ErrorTranslator:
    def __init__(self, lang: str = "en") -> None:
        res = resources.files("gitsherpa.help").joinpath(lang, "errors.toml")
        data = tomllib.loads(res.read_text(encoding="utf-8")) if res.is_file() else {}
        self.entries: list[ErrorHelp] = []
        for key, t in data.items():
            texts = {lv: t[f"l{int(lv)}"] for lv in Level if f"l{int(lv)}" in t}
            self.entries.append(ErrorHelp(key, re.compile(t["match"], re.IGNORECASE | re.MULTILINE),
                                          texts))

    def match(self, stderr: str) -> ErrorHelp | None:
        for e in self.entries:
            if e.pattern.search(stderr):
                return e
        return None

    def explain(self, stderr: str, level: Level) -> str | None:
        e = self.match(stderr)
        if e is None:
            return None
        for lv in sorted(Level, key=lambda x: abs(x - level)):
            if lv in e.texts:
                return e.texts[lv]
        return None

    def problems(self) -> list[str]:
        return [f"error {e.key}: missing l{int(lv)}"
                for e in self.entries for lv in Level if lv not in e.texts]


_default: ErrorTranslator | None = None


def default_translator() -> ErrorTranslator:
    global _default
    if _default is None:
        _default = ErrorTranslator()
    return _default
