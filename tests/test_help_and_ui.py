"""SPEC H-1 / H-8: help coverage, enforced by tests."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QSettings, Qt
from PySide6.QtWidgets import QListWidget, QPushButton

from gitsherpa.actions.registry import Action, ActionRegistry, Effect, Undo, default_registry
from gitsherpa.help.catalog import HelpCatalog, default_catalog
from gitsherpa.levels import Level, Step

STATIC_UI_KEYS = [s.help_key for s in Step] + [lv.help_key for lv in Level]


# ---------------------------------------------------------------- catalog

def test_full_help_coverage():
    problems = default_catalog().problems(default_registry(), STATIC_UI_KEYS)
    assert problems == [], "\n".join(problems)


def test_coverage_check_catches_gaps():
    reg = ActionRegistry()
    reg.register(Action("made.up", Step.CHANGES, "Made up", effect=Effect.LOCAL,
                        undo=Undo.REVERSIBLE, builder=lambda: ["status"]))
    problems = default_catalog().problems(reg, ["no.such.key"])
    assert "action.made.up: no help entry" in problems
    assert "no.such.key: no help entry" in problems


def test_level_fallback_and_render():
    cat = default_catalog()
    lv, text = cat.get("action.commit.create", Level.BASECAMP)
    assert lv is Level.BASECAMP and set(text) >= {"what", "analogy", "undo"}
    # An L2-only action asked for at L1 falls back to the nearest level (L2).
    lv, _ = cat.get("action.merge.branch", Level.BASECAMP)
    assert lv is Level.TREKKER
    html = cat.render("action.commit.create", Level.BASECAMP, command="git commit -m x")
    assert "Think of it like" in html and "git commit -m x" in html
    assert 'href="glossary:' in cat.render("action.commit.create", Level.TREKKER)


def test_glossary_render():
    cat = HelpCatalog()
    assert "Glossary" in cat.render_glossary()
    assert "snapshot" in cat.render_glossary("commit").lower()


# ---------------------------------------------------------------- UI

@pytest.fixture
def window(qapp, tmp_path):
    from gitsherpa.ui.main_window import MainWindow

    settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    win = MainWindow(settings=settings, check_git=False, open_last=False)
    yield win
    win.close()
    win.deleteLater()


@pytest.mark.parametrize("level", list(Level))
def test_every_selectable_widget_has_help(window, level):
    from gitsherpa.ui.help_filter import help_key_for
    from gitsherpa.ui.main_window import selectable_widgets

    window._apply_level(level)
    cat = window.catalog
    widgets = selectable_widgets(window)
    assert widgets
    missing = []
    for w in widgets:
        key = help_key_for(w)
        if not key or not cat.has(key):
            missing.append(f"{type(w).__name__} {getattr(w, 'text', lambda: '')()!r} key={key}")
    assert missing == [], "\n".join(missing)
    # Items inside the rail and the level combo carry their own keys.
    rail: QListWidget = window.rail
    for i in range(rail.count()):
        assert cat.has(rail.item(i).data(Qt.ItemDataRole.UserRole + 1))
    for i in range(window.level_combo.count()):
        assert cat.has(window.level_combo.itemData(i, Qt.ItemDataRole.UserRole + 1))
    # Non-action keys must have all four levels; action keys are checked against
    # their own visibility by the registry pass.
    ui_keys = {k for k in (help_key_for(w) for w in widgets) if not k.startswith("action.")}
    assert cat.problems(window.registry, ui_keys) == []


def _buttons(window):
    return {b.property("actionId"): b for b in window.findChildren(QPushButton)
            if b.property("actionId") and not b.isHidden()}


def test_level_controls_visible_actions(window):
    window._apply_level(Level.BASECAMP)
    ids = set(_buttons(window))
    assert "commit.create" in ids and "merge.branch" not in ids and "stash.save" not in ids
    window._apply_level(Level.TREKKER)
    ids = set(_buttons(window))
    assert {"merge.branch", "stash.save", "branch.rename"} <= ids
    commit_page = window.pages[Step.COMMIT]
    assert not commit_page.amend.isHidden()  # amend is a checkbox on the commit page


def test_hover_and_focus_show_help(window, qapp):
    from gitsherpa.ui.help_filter import HelpEventFilter

    filt = HelpEventFilter()
    filt.help_requested.connect(window.help.show_key)
    qapp.installEventFilter(filt)
    try:
        window._apply_level(Level.BASECAMP)
        btn = _buttons(window)["stage.add"]
        qapp.sendEvent(btn, QEvent(QEvent.Type.Enter))
        assert window.help.current_key == "action.stage.add"
        assert "Think of it like" in window.help.text()
        assert "git add -- <file>" in window.help.text()

        from PySide6.QtGui import QFocusEvent
        qapp.sendEvent(window.level_combo, QFocusEvent(QEvent.Type.FocusIn))
        assert window.help.current_key == "ui.level"

        # Pointing at the help panel itself must not replace the text being read.
        qapp.sendEvent(window.help.browser, QEvent(QEvent.Type.Enter))
        assert window.help.current_key == "ui.level"
    finally:
        qapp.removeEventFilter(filt)


def test_help_shortens_with_level(window):
    window.help.set_level(Level.BASECAMP)
    window.help.show_key("action.commit.create")
    long_text = window.help.text()
    window.help.set_level(Level.SUMMIT)
    short_text = window.help.text()
    assert len(short_text) < len(long_text) / 3
    assert "git commit -m <message>" in short_text  # the command is always shown


def test_confirmation_card(qapp):
    from gitsherpa.ui.confirm import ConfirmationCard

    reg, cat = default_registry(), default_catalog()
    card = ConfirmationCard(reg.get("changes.discard"), Level.CLIMBER, cat, can_execute=False)
    assert not card.do_btn.isEnabled() and card.cancel_btn.isDefault()
    assert card.skip.isHidden()  # destructive: no opt-out below Summit
    card4 = ConfirmationCard(reg.get("changes.discard"), Level.SUMMIT, cat)
    assert not card4.skip.isHidden() and card4.do_btn.isEnabled()
