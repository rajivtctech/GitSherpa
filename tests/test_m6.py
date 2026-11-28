"""M6: first-run welcome, practice project, guided tour, self-test (SPEC F-11, N-6)."""

from __future__ import annotations

from pathlib import Path

from conftest import git
from test_m2 import open_and_wait, ui, wait_until  # noqa: F401 (fixture)

from gitsherpa import practice
from gitsherpa.git.parsers import STATUS_ARGS, parse_status
from gitsherpa.git.runner import run_git
from gitsherpa.levels import RAIL_STEPS, Level, Step


def test_practice_project_has_one_snapshot_and_two_changes(tmp_path):
    path = practice.create(tmp_path)
    assert git(path, "log", "--format=%an|%s").strip() == "Sherpa for Git|Start the practice project"
    st = parse_status(run_git(STATUS_ARGS, path).stdout)
    assert [e.path for e in st.unstaged] == ["notes.txt"]
    assert [e.path for e in st.untracked] == ["ideas.txt"]
    assert st.branch.head == "main"
    # The practice author is per-commit only: the user's identity is untouched.
    assert run_git(["config", "user.name"], path).out.strip() == "Test User"


def test_practice_ensure_reuses_and_create_resets(tmp_path):
    first = practice.ensure(tmp_path)
    (first / "mine.txt").write_text("keep\n")
    assert practice.ensure(tmp_path) == first and (first / "mine.txt").exists()
    again = practice.create(first.parent)
    assert again == first and not (first / "mine.txt").exists()


def test_git_check_messages():
    from gitsherpa.ui.welcome import git_check

    ok, msg = git_check(None)
    assert not ok and "git-scm.com" in msg
    from gitsherpa.git.runner import find_git
    ok, msg = git_check(find_git())
    assert ok and msg.startswith("✓ Git ")


def _all_help_keys_present(dialog, catalog, level):
    from gitsherpa.ui.help_filter import help_key_for
    from gitsherpa.ui.main_window import selectable_widgets

    widgets = selectable_widgets(dialog)
    assert widgets
    for w in widgets:
        key = help_key_for(w)
        assert key and catalog.get(key, level), (type(w).__name__, w.text() if hasattr(w, "text") else "", key)


def test_welcome_dialog(qapp):
    from gitsherpa.git.runner import find_git
    from gitsherpa.help.catalog import default_catalog
    from gitsherpa.ui.welcome import WelcomeDialog

    cat = default_catalog()
    dlg = WelcomeDialog(cat, Level.BASECAMP, find_git(), need_identity=True)
    _all_help_keys_present(dlg, cat, Level.BASECAMP)
    assert dlg.level is Level.BASECAMP and dlg.tour.isChecked()
    assert "plain" in dlg.level_text.text().lower() or dlg.level_text.text()
    dlg.levels.button(int(Level.SUMMIT)).setChecked(True)
    assert dlg.level is Level.SUMMIT
    assert dlg.level_text.text() == cat.plain("level.4", Level.BASECAMP)
    assert dlg.identity() is None
    dlg.name.setText("Asha Verma")
    dlg.email.setText("not-an-email")
    assert dlg.identity() is None
    dlg.email.setText("asha@example.com")
    assert dlg.identity() == ("Asha Verma", "asha@example.com")
    # Identity already known: no fields, and an expert isn't pushed into the tour.
    dlg2 = WelcomeDialog(cat, Level.CLIMBER, find_git(), need_identity=False)
    assert dlg2.name is None and dlg2.identity() is None and not dlg2.tour.isChecked()
    dlg.deleteLater()
    dlg2.deleteLater()


def test_first_run_welcome_sets_level_identity_and_starts_tour(ui, qapp, tmp_path, monkeypatch):
    from gitsherpa.ui.welcome import WelcomeDialog

    monkeypatch.delenv("GIT_CONFIG_GLOBAL")  # start with no identity at all
    cfg = tmp_path / "empty-gitconfig"
    cfg.write_text("[init]\n\tdefaultBranch = main\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(cfg))
    monkeypatch.setattr(ui, "data_dir", lambda: tmp_path / "data")

    def scripted(cls, *args, **kwargs):
        dlg = cls(*args, parent=ui, **kwargs)
        assert isinstance(dlg, WelcomeDialog) and dlg.name is not None
        dlg.levels.button(int(Level.TREKKER)).setChecked(True)
        dlg.name.setText("Asha Verma")
        dlg.email.setText("asha@example.com")
        dlg.tour.setChecked(True)
        dlg.exec = lambda: WelcomeDialog.DialogCode.Accepted
        return dlg

    monkeypatch.setattr(ui, "make_dialog", scripted)
    assert ui.show_welcome()
    assert ui.level is Level.TREKKER and ui.settings.value("level", type=int) == 2
    assert ui.settings.value("welcomeDone", False, bool)
    assert "Asha Verma" in cfg.read_text() and "asha@example.com" in cfg.read_text()
    assert ui.model.path == practice.location(tmp_path / "data").resolve()
    assert ui.tour is not None and ui.tour.isVisible()
    wait_until(qapp, lambda: ui.model.status is not None and not ui.model.busy, what="status")
    ui.tour.close()


def test_skipping_welcome_still_marks_it_done(ui, monkeypatch):
    from gitsherpa.ui.welcome import WelcomeDialog

    def skipped(cls, *args, **kwargs):
        dlg = cls(*args, parent=ui, **kwargs)
        dlg.exec = lambda: WelcomeDialog.DialogCode.Rejected
        return dlg

    monkeypatch.setattr(ui, "make_dialog", skipped)
    assert not ui.show_welcome()
    assert ui.settings.value("welcomeDone", False, bool) and ui.tour is None
    assert ui.level is Level.BASECAMP


def test_tour_walks_every_rail_step(ui, qapp, tmp_path, monkeypatch):
    from gitsherpa.ui.welcome import TOUR

    monkeypatch.setattr(ui, "data_dir", lambda: tmp_path / "data")
    assert ui.start_tour()
    open_and_wait(qapp, ui, ui.model.path)
    card = ui.tour
    _all_help_keys_present(card, ui.catalog, ui.level)
    seen = []
    assert card.title.text().endswith("</b>") and not card.back_btn.isEnabled()
    for _ in range(len(TOUR) - 1):
        card.next_btn.click()
        key, step = TOUR[card.index]
        assert card.body.text() == ui.catalog.plain(key, ui.level) and card.body.text()
        if step is not None:
            assert ui.current_step() is step, (step, ui.current_step())
            seen.append(step)
    assert seen == list(RAIL_STEPS)
    assert card.next_btn.text() == "Finish"
    card.back_btn.click()
    assert ui.current_step() is Step.HISTORY
    card.next_btn.click()
    card.next_btn.click()  # Finish
    assert not card.isVisible()


def test_tour_text_exists_at_every_level():
    from gitsherpa.help.catalog import default_catalog
    from gitsherpa.ui.welcome import TOUR

    cat = default_catalog()
    for lv in Level:
        for key, _ in TOUR:
            assert cat.plain(key, lv), (key, lv)
    # The tour points at the guide's GitHub chapter, which must keep that title.
    assert "Connecting to GitHub" in cat.plain("tour.6", Level.BASECAMP)


def test_self_test_passes(qapp, tmp_path):
    from gitsherpa.self_test import main

    report = tmp_path / "report.txt"
    assert main([str(report)]) == 0, report.read_text()
    text = report.read_text()
    assert "RESULT: PASS" in text and "sign-in helper" in text


def test_version_flag(capsys):
    from gitsherpa import __version__
    from gitsherpa.app import main

    assert main(["gitsherpa", "--version"]) == 0
    assert __version__ in capsys.readouterr().out


def test_guide_has_the_chapters_error_messages_cite():
    guide = Path(__file__).parent.parent / "docs" / "user-guide" / "USER_GUIDE.md"
    text = guide.read_text(encoding="utf-8")
    import re
    for title in ("Connecting to GitHub", "Dubious ownership"):
        assert re.search(rf"^#+ (\d+(\.\d+)* )?{title}$", text, re.M), title


def test_guide_reference_sections_are_current():
    """docs/tools/gen_reference.py --check: the generated tables match the app."""
    import runpy
    import sys

    tool = Path(__file__).parent.parent / "docs" / "tools" / "gen_reference.py"
    old_argv = sys.argv
    try:
        sys.argv = [str(tool), "--check"]
        try:
            runpy.run_path(str(tool), run_name="__main__")
        except SystemExit as e:
            assert e.code in (0, None), "run: python docs/tools/gen_reference.py"
    finally:
        sys.argv = old_argv
