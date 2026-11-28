"""M5: Climber/Summit tools F-20..F-27, syntax highlighting (F-3), GUI askpass (O-5)."""

from __future__ import annotations

import os
import subprocess
import sys

import pytest
from conftest import git
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from test_m2 import do_undo, open_and_wait, read, refresh_and_wait, ui, wait_until  # noqa: F401

from gitsherpa.git.parsers import TodoItem, build_todo, hunk_line_range, partial_patch
from gitsherpa.git.runner import run_git
from gitsherpa.levels import Level, Step

UR = Qt.ItemDataRole.UserRole


def lf(path, text):
    path.write_text(text, newline="\n")


def commit(repo, name, text, msg):
    lf(repo / name, text)
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", msg)
    return git(repo, "rev-parse", "HEAD").strip()


# ---------------------------------------------------------------- F-20 partial patches

TEN = "".join(f"line{i}\n" for i in range(1, 21))  # long enough for two separate hunks


def two_hunk_change(repo):
    lf(repo / "t.txt", TEN)
    git(repo, "add", "t.txt")
    git(repo, "commit", "-q", "-m", "ten")
    new = TEN.replace("line2\n", "line2 changed\n").replace("line18\n", "line18 changed\nextra\n")
    lf(repo / "t.txt", new)
    return git(repo, "diff", "--", "t.txt")


def test_partial_patch_selects_one_hunk(repo):
    diff = two_hunk_change(repo)
    lines = diff.split("\n")
    second = next(i for i, ln in enumerate(lines) if ln.startswith("@@") and i > 5)
    sel = hunk_line_range(diff, second + 1)
    patch = partial_patch(diff, sel)
    r = run_git(["apply", "--cached", "--recount", "-"], repo, input_bytes=patch.encode())
    assert r.ok, r.err
    staged = git(repo, "show", ":t.txt")
    assert "line18 changed\nextra\n" in staged and "line2 changed" not in staged


def test_partial_patch_single_added_line_and_reverse(repo):
    diff = two_hunk_change(repo)
    lines = diff.split("\n")
    extra = lines.index("+extra")
    r = run_git(["apply", "--cached", "--recount", "-"], repo,
                input_bytes=partial_patch(diff, {extra}).encode())
    assert r.ok, r.err
    assert git(repo, "show", ":t.txt") == TEN.replace("line18\n", "line18\nextra\n")
    # Unstage that line again from the staged diff (reverse mode).
    sdiff = git(repo, "diff", "--cached", "--", "t.txt")
    idx = sdiff.split("\n").index("+extra")
    r = run_git(["apply", "--cached", "--reverse", "--recount", "-"], repo,
                input_bytes=partial_patch(sdiff, {idx}, reverse=True).encode())
    assert r.ok, r.err
    assert git(repo, "show", ":t.txt") == TEN


def test_partial_patch_nothing_selected():
    diff = "diff --git a/f b/f\n--- a/f\n+++ b/f\n@@ -1 +1 @@\n-a\n+b\n"
    assert partial_patch(diff, set()) is None


def test_stage_selected_lines_in_ui(ui, qapp, repo):
    two_hunk_change(repo)
    ui._apply_level(Level.CLIMBER)
    open_and_wait(qapp, ui, repo)
    page = ui.pages[Step.STAGE]
    assert not page.hunk_btn.isHidden()
    page.unstaged.item(0).setSelected(True)
    wait_until(qapp, lambda: page.diff.patchable and "+extra" in page.diff.inline.toPlainText(),
               what="diff")
    doc = page.diff.inline.document()
    n = page.diff.raw.split("\n").index("+extra")
    cur = QTextCursor(doc.findBlockByNumber(n))
    cur.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
    page.diff.inline.setTextCursor(cur)
    page.stage_lines(False)
    wait_until(qapp, lambda: page.staged.count() == 1, what="partially staged")
    assert git(repo, "show", ":t.txt") == TEN.replace("line18\n", "line18\nextra\n")
    # Undo restores the exact index.
    do_undo(ui, qapp)
    wait_until(qapp, lambda: git(repo, "show", ":t.txt") == TEN, what="undone")


# ---------------------------------------------------------------- F-21 rebase

def test_build_todo_reword_and_rules(tmp_path):
    items = [TodoItem("pick", "a" * 40, "one"), TodoItem("reword", "b" * 40, "two", "Two!"),
             TodoItem("fixup", "c" * 40, "three")]
    todo = build_todo(items, lambda it: tmp_path / "m")
    assert todo.splitlines()[1].startswith("pick bbbb")
    assert todo.splitlines()[2].startswith("exec git commit --amend")
    assert todo.splitlines()[3].startswith("fixup cccc")
    with pytest.raises(ValueError):
        build_todo([TodoItem("squash", "a" * 40, "x")], lambda it: tmp_path / "m")


class FakeDialog:
    """Stands in for a modal dialog: accept with pre-set results."""

    DialogCode = type("DC", (), {"Accepted": 1})

    def __init__(self, **attrs):
        self.__dict__.update(attrs)

    def exec(self):
        return 1


def test_interactive_rebase_reorder_reword_squash_drop(ui, qapp, repo, monkeypatch):
    base = git(repo, "rev-parse", "HEAD").strip()
    for i in range(1, 5):
        commit(repo, f"f{i}.txt", f"{i}\n", f"c{i}")
    ui._apply_level(Level.SUMMIT)
    open_and_wait(qapp, ui, repo)
    page = ui.pages[Step.HISTORY]
    wait_until(qapp, lambda: page.tree.topLevelItemCount() == 5, what="history")
    page.tree.setCurrentItem(page.tree.topLevelItem(4))  # "first" (the base)

    def script(cls, items):  # c1..c4 oldest first
        c1, c2, c3, c4 = items
        c2.action, c2.message = "reword", "Second, reworded"
        c4.action = "squash"
        c1.action = "drop"
        return FakeDialog(result_items=lambda: [c3, c4, c2, c1])

    monkeypatch.setattr(ui, "make_dialog", script)
    page.rewrite()
    wait_until(qapp, lambda: not ui.executor.in_flight and ui.model.operation is None
               and git(repo, "rev-list", "--count", f"{base}..HEAD").strip() == "2",
               what="rewritten", timeout=30)
    subjects = git(repo, "log", "--format=%s", f"{base}..HEAD").splitlines()
    assert subjects[0] == "Second, reworded"
    assert subjects[1] == "c3"  # c4 squashed into c3 (first line kept)
    assert not (repo / "f1.txt").exists() and (repo / "f4.txt").exists()
    assert ui.rec.errors == []
    do_undo(ui, qapp)
    wait_until(qapp, lambda: git(repo, "rev-list", "--count", f"{base}..HEAD").strip() == "4",
               what="rebase undone")


def test_rebase_onto_with_conflict_swaps_sides(ui, qapp, repo):
    commit(repo, "a.txt", "main side\n", "main edit")
    git(repo, "switch", "-q", "-c", "topic", "HEAD~1")
    commit(repo, "a.txt", "topic side\n", "topic edit")
    ui._apply_level(Level.CLIMBER)
    open_and_wait(qapp, ui, repo)
    page = ui.pages[Step.COMBINE]
    wait_until(qapp, lambda: page.pick.findText("main") >= 0, what="branches")
    page.pick.setCurrentText("main")
    page.rebase()
    # "rebase in progress" appears before the conflict does: wait for git to finish.
    wait_until(qapp, lambda: ui.model.operation == "rebase" and not ui.executor.in_flight,
               what="rebase clash")
    refresh_and_wait(qapp, ui)
    wait_until(qapp, lambda: page.files.count() == 1, what="conflict listed")
    assert "replayed" in page.yours.title_label.text()
    assert page.yours.toPlainText() == "topic side\n"  # stage 3 = your snapshot
    assert not page.finish_rebase.isHidden() and not page.skip_rebase.isHidden()
    page.mine_btn.click()  # keep mine -> git's --theirs during a rebase
    wait_until(qapp, lambda: page.finish_rebase.isEnabled(), what="resolved")
    page.finish_rebase.click()
    wait_until(qapp, lambda: ui.model.operation is None, what="rebase done")
    assert read(repo / "a.txt") == "topic side\n"
    assert git(repo, "log", "--format=%s", "-2").splitlines() == ["topic edit", "main edit"]


def test_rebase_buttons_visible_even_at_basecamp(ui, qapp, repo):
    commit(repo, "a.txt", "x\n", "main edit")
    git(repo, "switch", "-q", "-c", "t", "HEAD~1")
    commit(repo, "a.txt", "y\n", "t edit")
    assert not run_git(["rebase", "main"], repo).ok  # started outside GitSherpa
    ui._apply_level(Level.BASECAMP)
    open_and_wait(qapp, ui, repo)
    page = ui.pages[Step.COMBINE]
    assert not page.resolver.isHidden()
    assert not page.abort_rebase.isHidden()
    page.abort_rebase.click()
    wait_until(qapp, lambda: ui.model.operation is None, what="aborted")


# ---------------------------------------------------------------- F-22 cherry-pick, reset, reflog

def test_cherry_pick_clean_and_conflicted(ui, qapp, repo):
    git(repo, "switch", "-q", "-c", "side")
    clean = commit(repo, "s.txt", "s\n", "side file")
    clash = commit(repo, "a.txt", "side a\n", "side a")
    git(repo, "switch", "-q", "main")
    commit(repo, "a.txt", "main a\n", "main a")
    ui._apply_level(Level.CLIMBER)
    open_and_wait(qapp, ui, repo)
    done = []
    ui.executor.run("history.cherry_pick", {"commit": clean}, done.append)
    wait_until(qapp, lambda: done and (repo / "s.txt").exists(), what="clean pick")
    ui.executor.run("history.cherry_pick", {"commit": clash}, show_errors=False)
    wait_until(qapp, lambda: ui.model.operation == "cherry-pick", what="pick clash")
    refresh_and_wait(qapp, ui)
    page = ui.pages[Step.COMBINE]
    assert not page.finish_cherry.isHidden()
    page.theirs_btn.click()
    wait_until(qapp, lambda: page.finish_cherry.isEnabled(), what="resolved")
    page.finish_cherry.click()
    wait_until(qapp, lambda: ui.model.operation is None, what="picked")
    assert read(repo / "a.txt") == "side a\n"


def test_reset_hard_backup_and_undo(ui, qapp, repo, monkeypatch):
    first = git(repo, "rev-parse", "HEAD").strip()
    commit(repo, "b.txt", "b\n", "second")
    lf(repo / "a.txt", "uncommitted work\n")
    ui._apply_level(Level.CLIMBER)
    open_and_wait(qapp, ui, repo)
    page = ui.pages[Step.HISTORY]
    wait_until(qapp, lambda: page.tree.topLevelItemCount() == 2, what="history")
    page.tree.setCurrentItem(page.tree.topLevelItem(1))
    monkeypatch.setattr(ui, "make_dialog", lambda cls, *a, **k: FakeDialog(action_id="history.reset_hard"))
    page.reset_here()
    wait_until(qapp, lambda: git(repo, "rev-parse", "HEAD").strip() == first
               and read(repo / "a.txt") == "one\n", what="hard reset")
    assert "history.reset_hard" in ui.rec.cards  # destructive: always confirmed
    do_undo(ui, qapp)
    wait_until(qapp, lambda: read(repo / "a.txt") == "uncommitted work\n"
               and (repo / "b.txt").exists(), what="reset undone")


def test_reset_mixed_undo_restores_index(ui, qapp, repo):
    commit(repo, "b.txt", "b\n", "second")
    lf(repo / "a.txt", "staged\n")
    git(repo, "add", "a.txt")
    index_before = git(repo, "ls-files", "-s")  # read-only (write-tree would lock the index)
    ui._apply_level(Level.CLIMBER)
    open_and_wait(qapp, ui, repo)
    done = []
    ui.executor.run("history.reset_mixed", {"commit": "HEAD~1"}, done.append)
    wait_until(qapp, lambda: done, what="mixed reset")
    do_undo(ui, qapp)
    wait_until(qapp, lambda: git(repo, "ls-files", "-s") == index_before, what="index back")


def test_reflog_branch_here_recovers_commit(ui, qapp, repo, monkeypatch):
    from PySide6.QtWidgets import QInputDialog

    lost = commit(repo, "l.txt", "l\n", "about to be lost")
    git(repo, "reset", "-q", "--hard", "HEAD~1")
    ui._apply_level(Level.CLIMBER)
    open_and_wait(qapp, ui, repo)
    tab = next(t for t in ui.pages[Step.ADVANCED].extra_tabs if type(t).__name__ == "ReflogTab")
    row = next(i for i in range(tab.list.count()) if tab.list.item(i).data(UR).oid == lost)
    tab.list.setCurrentRow(row)
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("rescued", True))
    tab.branch_here()
    wait_until(qapp, lambda: run_git(["rev-parse", "-q", "--verify", "rescued"], repo).ok,
               what="branch")
    assert git(repo, "rev-parse", "rescued").strip() == lost


# ---------------------------------------------------------------- F-23 remotes

def test_remote_management_and_undo(ui, qapp, repo, monkeypatch):
    from PySide6.QtWidgets import QInputDialog

    ui._apply_level(Level.CLIMBER)
    open_and_wait(qapp, ui, repo)
    page = ui.pages[Step.SYNC]
    assert not page.remotes_box.isHidden()
    answers = iter(["upstream", "https://example.invalid/u.git"])
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: (next(answers), True))
    page.remote_add()
    wait_until(qapp, lambda: ui.model.remotes() == {"upstream": "https://example.invalid/u.git"},
               what="added")
    refresh_and_wait(qapp, ui)
    page.remote_list.setCurrentRow(0)
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("git@example.invalid:u.git", True))
    page.remote_set_url()
    wait_until(qapp, lambda: ui.model.remotes().get("upstream") == "git@example.invalid:u.git",
               what="url changed")
    refresh_and_wait(qapp, ui)
    page.remote_list.setCurrentRow(0)
    page.remote_remove()
    wait_until(qapp, lambda: ui.model.remotes() == {}, what="removed")
    do_undo(ui, qapp)
    wait_until(qapp, lambda: ui.model.remotes() == {"upstream": "git@example.invalid:u.git"},
               what="re-added with its URL")


# ---------------------------------------------------------------- F-24 bisect

def test_bisect_finds_first_bad_commit(ui, qapp, repo):
    good = git(repo, "rev-parse", "HEAD").strip()
    oids = []
    for i in range(1, 9):
        oids.append(commit(repo, "state.txt", f"{'bug' if i >= 5 else 'fine'} {i}\n", f"c{i}"))
    ui._apply_level(Level.SUMMIT)
    open_and_wait(qapp, ui, repo)
    tab = next(t for t in ui.pages[Step.ADVANCED].extra_tabs if type(t).__name__ == "BisectTab")
    tab.good.setText(good)
    tab.start()
    wait_until(qapp, lambda: ui.model.bisecting and not ui.executor.in_flight, what="started")
    for _ in range(10):
        if "Found it" in tab.status_label.text():
            break
        verdict = "bisect.bad" if read(repo / "state.txt").startswith("bug") else "bisect.good"
        tab.step(verdict)
        wait_until(qapp, lambda: not ui.executor.in_flight, what=verdict)
    assert "Found it" in tab.status_label.text()
    assert oids[4] in tab.status_label.text()  # c5 introduced the bug
    refresh_and_wait(qapp, ui)
    assert ui.banner_prompt is not None and ui.banner_prompt.key == "bisect"
    tab.step("bisect.reset")
    wait_until(qapp, lambda: not ui.model.bisecting, what="ended")


# ---------------------------------------------------------------- F-25 worktrees, submodules

def test_worktree_add_open_remove(ui, qapp, repo, tmp_path):
    ui._apply_level(Level.SUMMIT)
    open_and_wait(qapp, ui, repo)
    tab = next(t for t in ui.pages[Step.ADVANCED].extra_tabs if type(t).__name__ == "WorktreeTab")
    wt = tmp_path / "wt"
    tab.wt_path.setText(str(wt))
    tab.wt_branch.setText("hotfix")
    tab.wt_new.setChecked(True)
    tab.add()
    wait_until(qapp, lambda: (wt / "a.txt").exists(), what="worktree added")
    refresh_and_wait(qapp, ui)
    assert tab.wt_list.count() == 2
    do_undo(ui, qapp)
    wait_until(qapp, lambda: not wt.exists(), what="worktree removed by undo")


def test_submodule_add_and_update(ui, qapp, repo, tmp_path, monkeypatch):
    lib = tmp_path / "lib"
    lib.mkdir()
    git(lib, "init", "-q")
    commit(lib, "lib.txt", "lib\n", "lib v1")
    # git >= 2.38 refuses file:// submodules unless allowed.
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "protocol.file.allow")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "always")
    ui._apply_level(Level.SUMMIT)
    open_and_wait(qapp, ui, repo)
    tab = next(t for t in ui.pages[Step.ADVANCED].extra_tabs if type(t).__name__ == "WorktreeTab")
    tab.sm_url.setText(str(lib))
    tab.sm_path.setText("libs/lib")
    tab.sm_add()
    wait_until(qapp, lambda: (repo / "libs/lib/lib.txt").exists(), what="submodule added")
    refresh_and_wait(qapp, ui)
    assert tab.sm_list.count() == 1 and "libs/lib" in tab.sm_list.item(0).text()
    done = []
    ui.executor.run("submodule.update", {}, done.append)
    wait_until(qapp, lambda: done, what="update")
    assert done[0].ok, done[0].err


# ---------------------------------------------------------------- F-26 .gitignore, config

def test_gitignore_template_and_save(ui, qapp, repo):
    from gitsherpa.gitignore_templates import append_template

    once = append_template("", "Python")
    assert append_template(once, "Python") == once  # not added twice
    ui._apply_level(Level.CLIMBER)
    open_and_wait(qapp, ui, repo)
    tab = next(t for t in ui.pages[Step.ADVANCED].extra_tabs if type(t).__name__ == "IgnoreSettingsTab")
    tab.template.setCurrentText("Python")
    tab.add_template()
    tab.save()
    assert "__pycache__/" in read(repo / ".gitignore")
    (repo / "__pycache__").mkdir()
    (repo / "__pycache__" / "x.pyc").write_text("x")
    refresh_and_wait(qapp, ui)
    assert all("__pycache__" not in e.path for e in ui.model.status.entries)


def test_config_set_unset_and_undo(ui, qapp, repo):
    ui._apply_level(Level.CLIMBER)
    open_and_wait(qapp, ui, repo)
    tab = next(t for t in ui.pages[Step.ADVANCED].extra_tabs if type(t).__name__ == "IgnoreSettingsTab")
    tab.scope.setCurrentText("--local")
    tab.key.setText("pull.rebase")
    tab.value.setText("true")
    tab.set_value()
    wait_until(qapp, lambda: git(repo, "config", "--local", "--get", "pull.rebase").strip() == "true"
               if run_git(["config", "--local", "--get", "pull.rebase"], repo).ok else False,
               what="set")
    do_undo(ui, qapp)
    wait_until(qapp, lambda: not run_git(["config", "--local", "--get", "pull.rebase"], repo).ok,
               what="unset by undo")


# ---------------------------------------------------------------- F-27 command box

def test_command_box_runs_and_is_a_barrier(ui, qapp, repo):
    ui._apply_level(Level.SUMMIT)
    open_and_wait(qapp, ui, repo)
    tab = next(t for t in ui.pages[Step.ADVANCED].extra_tabs if type(t).__name__ == "CommandTab")
    tab.input.setText('git log --format="%s" -1')
    tab.run_command()
    wait_until(qapp, lambda: "first" in tab.output.toPlainText(), what="output")
    assert "(exit 0)" in tab.output.toPlainText()
    do_undo(ui, qapp)
    assert ui.rec.infos[-1] == 'Can\'t undo "Run command"'


# ---------------------------------------------------------------- F-3 syntax highlighting

def test_syntax_highlighting_formats_keywords(qapp):
    from PySide6.QtGui import QTextDocument

    from gitsherpa.ui.widgets import _DiffHighlighter, language_for

    assert language_for("src/app.py") == "py" and language_for("x.ino") == "c"
    assert language_for("README") is None
    doc = QTextDocument()
    hl = _DiffHighlighter(doc)
    doc.setPlainText("diff --git a/m.py b/m.py\n@@ -1 +1 @@\n+def f():  # note\n-x = 'a'\n")
    hl.rehighlight()
    def colours(n):
        return {f.format.foreground().color().name() for f in doc.findBlockByNumber(n).layout().formats()}
    assert "#8250df" in colours(2)  # keyword: def
    assert "#6e7781" in colours(2)  # comment
    assert "#0a6e31" in colours(3)  # string


# ---------------------------------------------------------------- O-5 askpass

def test_askpass_answers_and_wrapper(tmp_path):
    from gitsherpa.askpass import answer_for_test, ensure_wrapper

    spec = "username=alice;password=s3cret"
    assert answer_for_test("Username for 'https://x': ", spec) == "alice"
    assert answer_for_test("Password for 'https://alice@x': ", spec) == "s3cret"
    w = ensure_wrapper(tmp_path / "data dir")
    assert os.access(w, os.X_OK) and w.read_text().startswith("#!/bin/sh")


@pytest.mark.skipif(sys.platform == "win32", reason="sh wrapper exercised on POSIX CI")
def test_git_uses_askpass_for_missing_credentials(tmp_path, monkeypatch):
    """`git credential fill` with no helper asks GIT_ASKPASS: our prompt answers."""
    from gitsherpa.askpass import ensure_wrapper
    from gitsherpa.git import runner

    monkeypatch.setattr(runner, "ASKPASS", str(ensure_wrapper(tmp_path)))
    monkeypatch.delenv("GIT_ASKPASS", raising=False)
    monkeypatch.setenv("GITSHERPA_ASKPASS_TEST", "username=alice;password=s3cret")
    r = run_git(["credential", "fill"], tmp_path,
                input_bytes=b"protocol=https\nhost=example.invalid\n\n", timeout=60)
    assert r.ok, r.err
    assert "username=alice" in r.out and "password=s3cret" in r.out


# ---------------------------------------------------------------- dialog help coverage

def test_m5_dialogs_have_help(qapp):
    from gitsherpa.actions.registry import default_registry
    from gitsherpa.help.catalog import default_catalog
    from gitsherpa.ui.dialogs import InteractiveRebaseDialog, ResetDialog
    from gitsherpa.ui.help_filter import help_key_for
    from gitsherpa.ui.main_window import selectable_widgets

    cat = default_catalog()
    for dlg in (ResetDialog(cat, Level.CLIMBER, "abc"),
                InteractiveRebaseDialog([TodoItem("pick", "a" * 40, "x")])):
        for w in selectable_widgets(dlg):
            key = help_key_for(w)
            assert key and cat.has(key), f"{type(dlg).__name__}: {type(w).__name__} {key}"
    assert cat.problems(default_registry()) == []


def test_bisect_result_detection_handles_both_git_wordings(ui, qapp, repo):
    from types import SimpleNamespace

    ui._apply_level(Level.SUMMIT)
    open_and_wait(qapp, ui, repo)
    tab = next(t for t in ui.pages[Step.ADVANCED].extra_tabs if type(t).__name__ == "BisectTab")
    for line in ("abc123 is the first bad commit", "abc123 is the first 'bad' commit"):
        tab._show(SimpleNamespace(out=line + "\ncommit abc123", err=""))
        assert "Found it" in tab.status_label.text()
