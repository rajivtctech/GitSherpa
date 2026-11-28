"""Regenerate the reference sections of the User Guide from the app's own data.

    python docs/tools/gen_reference.py [--check]

The guide (docs/user-guide/USER_GUIDE.md) holds marked blocks:

    <!-- BEGIN GENERATED: actions -->
    ...
    <!-- END GENERATED: actions -->

Each block is rebuilt from the action registry, the help catalog, the error
translations or the glossary, so the reference can never drift from the code.
With --check, exit 1 if the guide is out of date (used by the test suite).
"""

from __future__ import annotations

import re
import sys
import tomllib
from importlib import resources
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from gitsherpa.actions.registry import UNDO_NOTES, Effect, Undo, default_registry  # noqa: E402
from gitsherpa.git.errors import default_translator  # noqa: E402
from gitsherpa.help.catalog import default_catalog  # noqa: E402
from gitsherpa.levels import STEP_LABELS, Level, Step  # noqa: E402

GUIDE = ROOT / "docs" / "user-guide" / "USER_GUIDE.md"
_LINK = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")

EFFECT_WORDS = {Effect.READ_ONLY: "nothing (read-only)", Effect.LOCAL: "this computer",
                Effect.SHARED: "the online copy"}
UNDO_WORDS = {Undo.NOT_NEEDED: "not needed", Undo.REVERSIBLE: "Undo last action",
              Undo.SAFETY_REF: "backup + Undo", Undo.IRREVERSIBLE: "cannot be undone"}


def links(text: str) -> str:
    """[[term|words]] → words, linked to the glossary entry."""
    return _LINK.sub(lambda m: f"[{m.group(2) or m.group(1)}](#glossary-{slug(m.group(1))})", text)


def slug(term: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", term.lower()).strip("-")


def cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def gen_actions() -> str:
    reg = default_registry()
    out = []
    for step in Step:
        acts = [a for a in reg if a.step is step]
        if not acts:
            continue
        title = STEP_LABELS[step] if step is not Step.ADVANCED else "Advanced drawer"
        num = f"Step {int(step)}: " if step is not Step.ADVANCED else ""
        out.append(f"#### {num}{title}\n")
        out.append("| Button | From level | Git command | Changes | Undo |")
        out.append("|---|---|---|---|---|")
        for a in sorted(acts, key=lambda x: (x.min_level, x.label)):
            cmd = a.preview()
            cmd = f"`{cell(cmd)}`" if cmd else "(no git command)"
            danger = " ⚠" if a.destructive else ""
            out.append(f"| {cell(a.label)}{danger} | {a.min_level.title} | {cmd} | "
                       f"{EFFECT_WORDS[a.effect]} | {UNDO_WORDS[a.undo]} |")
        out.append("")
    out.append("⚠ marks actions that can lose work. Sherpa for Git always confirms them, at every level.\n")
    out.append("**Undo column:** " + "; ".join(
        f"*{UNDO_WORDS[u]}*: {UNDO_NOTES[u]}" for u in Undo if u in UNDO_NOTES))
    return "\n".join(out) + "\n"


def gen_action_help() -> str:
    """Every action's Basecamp explanation, grouped by step: the long-form reference."""
    reg, cat = default_registry(), default_catalog()
    out = []
    for step in Step:
        acts = [a for a in reg if a.step is step]
        if not acts:
            continue
        title = STEP_LABELS[step] if step is not Step.ADVANCED else "Advanced drawer"
        out.append(f"#### {title}\n")
        for a in sorted(acts, key=lambda x: (x.min_level, x.label)):
            got = cat.get(a.help_key, a.min_level)
            if got is None:
                continue
            _, text = got
            out.append(f"**{a.label}** ({a.min_level.title} and up)")
            if isinstance(text, dict):
                for field, label in (("what", ""), ("analogy", "*Think of it as:* "),
                                     ("changes", "*Changes:* "), ("unchanged", "*Leaves alone:* "),
                                     ("undo", "*Undo:* ")):
                    if text.get(field):
                        out.append(f"{label}{links(text[field])}  ")
            else:
                out.append(links(text) + "  ")
            cmd = a.preview()
            if cmd:
                out.append(f"*Git:* `{cmd}`")
            out.append("")
    return "\n".join(out) + "\n"


def gen_errors() -> str:
    tr = default_translator()
    out = []
    for e in tr.entries:
        name = e.key.replace("_", " ").capitalize()
        l1 = e.texts.get(Level.BASECAMP, "")
        l3 = e.texts.get(Level.CLIMBER, "")
        out.append(f"**{name}.** {links(l1)}  ")
        if l3:
            out.append(f"*In short:* {links(l3)}")
        out.append("")
    return "\n".join(out) + "\n"


def gen_glossary() -> str:
    res = resources.files("gitsherpa.help").joinpath("en", "glossary.toml")
    data = tomllib.loads(res.read_text(encoding="utf-8"))
    out = []
    for term in sorted(data, key=str.lower):
        g = data[term]
        out.append(f'<a id="glossary-{slug(term)}"></a>**{term.capitalize()}**: '
                   f'{links(g["short"])} {links(g["long"])}\n')
    return "\n".join(out)


GENERATORS = {"actions": gen_actions, "action-help": gen_action_help,
              "errors": gen_errors, "glossary": gen_glossary}


def render(text: str) -> str:
    for name, fn in GENERATORS.items():
        pat = re.compile(rf"(<!-- BEGIN GENERATED: {name} -->\n).*?(<!-- END GENERATED: {name} -->)",
                         re.DOTALL)
        if not pat.search(text):
            raise SystemExit(f"marker for '{name}' missing from {GUIDE}")
        body = fn()
        text = pat.sub(lambda m: m.group(1) + "\n" + body + "\n" + m.group(2), text)
    return text


def main(argv: list[str]) -> int:
    old = GUIDE.read_text(encoding="utf-8")
    new = render(old)
    if "--check" in argv:
        if new != old:
            print("USER_GUIDE.md is out of date: run python docs/tools/gen_reference.py")
            return 1
        return 0
    GUIDE.write_text(new, encoding="utf-8", newline="\n")
    print(f"updated {GUIDE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
