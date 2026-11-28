"""M2: steps 1-5 working end to end, safety backups, errors, live model."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from conftest import git
from PySide6.QtCore import QEventLoop, QSettings

from gitsherpa.git.errors import default_translator
from gitsherpa.git.parsers import Status, side_by_side
from gitsherpa.git.runner import run_git
from gitsherpa.levels import Level, Step
from gitsherpa.safety import BACKUP_PREFIX, backup_worktree, list_backups


def read(path: Path) -> str | None:
    """Read for polling: git may be between deleting and rewriting the file."""
    try:
        return path.read_text()
    except FileNotFoundError:
        return None


def write(path: Path, text: str, timeout: float = 10.0) -> None:
    """Write for tests: on Windows a background `git status` may briefly hold the file open."""
    deadline = time.monotonic() + timeout
    while True:
        try:
            path.write_text(text, newline="\n")
            return
        except PermissionError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.05)


def wait_until(qapp, cond, timeout=15.0, what="condition"):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 50)
        if cond():
            return
        time.sleep(0.01)
    raise AssertionError(f"timed out waiting for {what}")


# ---------------------------------------------------------------- pure parts

def test_side_by_side_pairs_changes():
    diff = ("diff --git a/f b/f\n--- a/f\n+++ b/f\n@@ -1,4 +1,4 @@\n same\n-old1\n-old2\n"
            "+new1\n tail\n+added\n\\ No newline at end of file\n")
    rows = side_by_side(diff)
    kinds = [r.kind for r in rows]
    assert kinds == ["hunk", "context", "change", "del", "context", "add"]
    change = rows[2]
    assert (change.left_no, change.left, change.right_no, change.right) == (2, "old1", 2, "new1")
    assert rows[3].right_no is None and rows[5].left_no is None


def test_error_translations_complete_and_matching():
    tr = default_translator()
    assert tr.problems() == []
    cases = {
        "*** Please tell me who you are.": "identity",
        "error: Your local changes to the following files would be overwritten by checkout:": "would_overwrite",
        "fatal: a branch named 'x' already exists": "branch_exists",
        "remote: Repository not found.\nfatal: repository 'https://x/y.git/' not found": "repo_not_found",
        "fatal: could not read Username for 'https://github.com': terminal prompts disabled": "auth",
        "fatal: unable to access 'https://x/': Could not resolve host: x": "network",
        "fatal: not a git repository (or any of the parent directories): .git": "not_a_repo",
    }
    for stderr, key in cases.items():
        m = tr.match(stderr)
        assert m is not None and m.key == key, (stderr, m and m.key)
    assert "name and email" in tr.explain("Please tell me who you are", Level.BASECAMP)


def test_suggested_step():
    from gitsherpa.git.parsers import EntryKind, StatusEntry
    from gitsherpa.ui.main_window import suggest_step

    st = Status()
    st.branch.oid, st.branch.head, st.branch.upstream = "a" * 40, "main", "origin/main"
    assert suggest_step(False, None) is Step.GET_PROJECT
    assert suggest_step(True, st) is Step.CHANGES
    st.branch.ahead = 2
    assert suggest_step(True, st) is Step.SYNC
    st.entries.append(StatusEntry(EntryKind.UNTRACKED, "n.txt", "?", "?"))
    assert suggest_step(True, st) is Step.STAGE
    st.entries.append(StatusEntry(EntryKind.ORDINARY, "s.txt", "M", "."))
    assert suggest_step(True, st) is Step.COMMIT
    st.entries.append(StatusEntry(EntryKind.UNMERGED, "c.txt", "U", "U"))
    assert suggest_step(True, st) is Step.COMBINE


# ---------------------------------------------------------------- safety

def test_backup_with_head_keeps_uncommitted_work(repo):
    (repo / "a.txt").write_text("precious edit\n", newline="\n")
    ref = backup_worktree(lambda a: run_git(a, repo), repo, "changes.discard", ["a.txt"])
    assert ref and ref.startswith(BACKUP_PREFIX)
    assert run_git(["show", f"{ref}:a.txt"], repo).out == "precious edit\n"
    assert list_backups(lambda a: run_git(a, repo))[0][0] == ref
    # Making the backup didn't touch the working tree or the stash list.
    assert (repo / "a.txt").read_text() == "precious edit\n"
    assert run_git(["stash", "list"], repo).out == ""


def test_backup_nothing_to_save(repo):
    assert backup_worktree(lambda a: run_git(a, repo), repo, "changes.discard", ["a.txt"]) is None


def test_backup_before_first_commit_copies_files(tmp_path):
    git(tmp_path, "init", "-q")
    (tmp_path / "x.txt").write_text("draft")
    where = backup_worktree(lambda a: run_git(a, tmp_path), tmp_path, "changes.discard",
                            ["x.txt"], unborn=True)
    assert where and Path(where, "x.txt").read_text() == "draft"


def test_backup_refs_are_not_pushed(tmp_path, repo):
    bare = tmp_path / "r.git"
    git(tmp_path, "init", "-q", "--bare", str(bare))
    git(repo, "remote", "add", "origin", str(bare))
    (repo / "a.txt").write_text("x\n")
    backup_worktree(lambda a: run_git(a, repo), repo, "changes.discard", ["a.txt"])
    git(repo, "push", "-q", "-u", "origin", "main")
    assert "gitsherpa" not in git(bare, "for-each-ref")


# ---------------------------------------------------------------- UI harness

class Recorder:
    def __init__(self):
        self.cards: list[str] = []
        self.asks: list[str] = []
        self.errors: list[tuple[str, str]] = []
        self.infos: list[str] = []


@pytest.fixture
def ui(qapp, tmp_path, monkeypatch):
    """A MainWindow with every interactive dialog replaced by a recorder."""
    from gitsherpa.ui import executor as ex
    from gitsherpa.ui.main_window import MainWindow

    rec = Recorder()

    def fake_exec(card):
        rec.cards.append(card.action.id)
        return ex.ConfirmationCard.DialogCode.Accepted

    monkeypatch.setattr(ex.ConfirmationCard, "exec", fake_exec)
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    win = MainWindow(settings=settings, check_git=False, open_last=False)
    monkeypatch.setattr(win.executor, "ask", lambda t, x: rec.asks.append(t) or True)
    monkeypatch.setattr(win.executor, "inform", lambda t, x: rec.infos.append(t))
    monkeypatch.setattr(win.executor, "show_error",
                        lambda a, r: rec.errors.append((a.id, win.executor.explain(r) or r.err)))
    win.rec = rec
    yield win
    win.model.close(emit=False)
    win.close()
    win.deleteLater()


def open_and_wait(qapp, win, path):
    assert win.open_repo(path)
    wait_until(qapp, lambda: win.model.status is not None and not win.model.busy, what="status")


def refresh_and_wait(qapp, win):
    win.model.refresh()
    wait_until(qapp, lambda: not win.model.busy, what="refresh")


# ---------------------------------------------------------------- exit criterion

def test_beginner_first_commit_end_to_end(ui, qapp, tmp_path, monkeypatch):
    """SPEC M2 exit: a beginner makes a first commit with no outside help.

    Basecamp level, no identity configured. Create a project, add a file,
    write a summary, press Save. GitSherpa asks for name and email, offers to
    add everything, and saves the snapshot.
    """
    empty_cfg = tmp_path / "empty-gitconfig"
    empty_cfg.write_text("[init]\n\tdefaultBranch = main\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(empty_cfg))
    folder = tmp_path / "my first project"
    folder.mkdir()
    monkeypatch.setattr(ui, "pick_folder", lambda title: str(folder))
    identity_asked = []

    def fake_identity(first_time=False):
        identity_asked.append(first_time)
        return ui.set_identity("Asha Verma", "asha@example.invalid", "--global")

    monkeypatch.setattr(ui, "edit_identity", fake_identity)
    ui._apply_level(Level.BASECAMP)

    # Step 1: create the project.
    ui.goto_step(Step.GET_PROJECT)
    ui.pages[Step.GET_PROJECT].create_new()
    wait_until(qapp, lambda: ui.model.is_open and ui.model.status is not None, what="repo open")
    assert ui.model.status.branch.unborn
    assert "repo.init" in ui.rec.cards  # L1 confirms anything that changes things

    # Step 3: make a change (as if in an editor), then come back to the window.
    (folder / "hello.txt").write_text("Hello, world!\n")
    refresh_and_wait(qapp, ui)
    changes = ui.pages[Step.CHANGES]
    assert [e.path for e in changes.list.entries()] == ["hello.txt"]
    assert ui.rail.item(3).text().startswith("▶")  # rail now suggests step 4

    # Step 5: write a summary and save. Nothing is staged yet.
    commit = ui.pages[Step.COMMIT]
    assert not commit.save_btn.isEnabled()  # empty-message guard
    commit.summary.setText("Add greeting")
    assert commit.save_btn.isEnabled()
    commit.save_btn.click()
    wait_until(qapp, lambda: run_git(["rev-parse", "--verify", "-q", "HEAD"], folder).ok,
               what="first commit")
    refresh_and_wait(qapp, ui)

    assert identity_asked == [True]
    assert ui.rec.asks == ["Add everything and save?"]
    assert ui.rec.errors == []
    log = run_git(["log", "--format=%an <%ae>|%s"], folder).out.strip()
    assert log == "Asha Verma <asha@example.invalid>|Add greeting"
    assert ui.model.status.clean and not ui.model.status.branch.unborn
    assert commit.summary.text() == ""  # editor cleared after saving


# ---------------------------------------------------------------- other flows

def test_discard_takes_backup_first(ui, qapp, repo):
    open_and_wait(qapp, ui, repo)
    (repo / "a.txt").write_text("mistake\n", newline="\n")
    refresh_and_wait(qapp, ui)
    page = ui.pages[Step.CHANGES]
    page.list.item(0).setSelected(True)
    page.discard()
    wait_until(qapp, lambda: read(repo / "a.txt") == "one\n", what="discard")
    assert ui.rec.cards == ["changes.discard"]  # destructive: confirmed even though...
    ref = ui.executor.last_backup
    assert ref and run_git(["show", f"{ref}:a.txt"], repo).out == "mistake\n"


def test_destructive_still_confirmed_at_climber(ui, qapp, repo):
    ui._apply_level(Level.CLIMBER)
    open_and_wait(qapp, ui, repo)
    write(repo / "a.txt", "x\n")
    refresh_and_wait(qapp, ui)
    page = ui.pages[Step.CHANGES]
    page.list.item(0).setSelected(True)
    page.discard()
    wait_until(qapp, lambda: read(repo / "a.txt") == "one\n", what="discard")
    assert ui.rec.cards == ["changes.discard"]


def test_stage_and_unstage_including_before_first_commit(ui, qapp, tmp_path):
    r = tmp_path / "fresh"  # not tmp_path itself: the settings file lives there
    r.mkdir()
    git(r, "init", "-q")
    (r / "n.txt").write_text("n")
    ui._apply_level(Level.CLIMBER)  # no confirmations for local actions
    open_and_wait(qapp, ui, r)
    page = ui.pages[Step.STAGE]
    page.unstaged.item(0).setSelected(True)
    page.add()
    wait_until(qapp, lambda: page.staged.count() == 1, what="staged")
    page.staged.item(0).setSelected(True)
    page.unstage()  # unborn: must use `rm --cached`, as restore --staged needs HEAD
    wait_until(qapp, lambda: page.staged.count() == 0 and page.unstaged.count() == 1,
               what="unstaged")
    assert ui.rec.errors == [] and ui.rec.cards == []


def test_branch_create_validate_and_switch(ui, qapp, repo):
    ui._apply_level(Level.TREKKER)
    open_and_wait(qapp, ui, repo)
    page = ui.pages[Step.BRANCH]
    page.name.setText("bad name")
    page.create()
    assert ui.rec.infos == ["Can't use that name"]
    page.name.setText("feature/menu")
    page.create()
    wait_until(qapp, lambda: ui.model.current_branch == "feature/menu"
               and page.list.count() == 2, what="branch created")
    # Duplicate name: the error is translated into plain language.
    page.name.setText("main")
    page.create()
    wait_until(qapp, lambda: ui.rec.errors, what="error")
    assert ui.rec.errors[0][0] == "branch.create"
    assert "name is taken" in ui.rec.errors[0][1]  # Trekker wording
    for i in range(page.list.count()):
        if page.list.item(i).text().startswith("main"):
            page.list.setCurrentRow(i)
    page.switch()
    wait_until(qapp, lambda: ui.model.current_branch == "main", what="switched")


def test_clone_and_online_only_branches(ui, qapp, tmp_path, repo):
    git(repo, "branch", "topic")
    bare = tmp_path / "server.git"
    git(tmp_path, "clone", "-q", "--bare", str(repo), str(bare))
    target = tmp_path / "copy"
    done = []
    ui.executor.run("repo.clone", {"url": str(bare), "folder": str(target)},
                    lambda r: done.append(r.ok) or (r.ok and ui.open_repo(target)), refresh=False)
    wait_until(qapp, lambda: done, what="clone")
    assert done == [True]
    wait_until(qapp, lambda: ui.model.branches, what="branches")
    page = ui.pages[Step.BRANCH]
    texts = [page.list.item(i).text() for i in range(page.list.count())]
    assert any(t.startswith("topic") and "online only" in t for t in texts)


def test_trash_new_file_uses_trash(ui, qapp, repo, monkeypatch):
    open_and_wait(qapp, ui, repo)
    (repo / "junk.tmp").write_text("x")
    refresh_and_wait(qapp, ui)
    trashed = []
    monkeypatch.setattr(ui, "move_to_trash", lambda p: trashed.append(p.name) or p.unlink() or True)
    page = ui.pages[Step.CHANGES]
    page.list.item(0).setSelected(True)
    page.trash_new()
    assert trashed == ["junk.tmp"] and ui.rec.cards == ["changes.trash_new"]


def test_diff_view_shows_selection(ui, qapp, repo):
    open_and_wait(qapp, ui, repo)
    (repo / "a.txt").write_text("one\ntwo\n")
    refresh_and_wait(qapp, ui)
    page = ui.pages[Step.CHANGES]
    page.list.item(0).setSelected(True)
    wait_until(qapp, lambda: "+two" in page.diff.inline.toPlainText(), what="diff")
    page.diff.sbs_box.setChecked(True)
    assert "two" in page.diff.sbs.toPlainText()


def test_diff_view_binary_and_new_files(qapp, tmp_path):
    from gitsherpa.ui.widgets import DiffView

    v = DiffView()
    v.show_diff("diff --git a/i.png b/i.png\nBinary files a/i.png and b/i.png differ\n", "i.png")
    assert "binary" in v.message.text().lower()
    (tmp_path / "n.txt").write_text("alpha\nbeta\n")
    v.show_new_file(tmp_path / "n.txt", "n.txt")
    assert v.inline.toPlainText().splitlines()[1:] == ["+alpha", "+beta"]
    (tmp_path / "b.bin").write_bytes(b"\0\1\2")
    v.show_new_file(tmp_path / "b.bin", "b.bin")
    assert "binary" in v.message.text().lower()


def test_dialogs_have_help_everywhere(qapp):
    from gitsherpa.actions.registry import default_registry
    from gitsherpa.help.catalog import default_catalog
    from gitsherpa.ui.dialogs import CloneDialog, IdentityDialog, ProgressDialog
    from gitsherpa.ui.help_filter import help_key_for
    from gitsherpa.ui.main_window import selectable_widgets

    cat = default_catalog()
    for dlg in (CloneDialog(cat, Level.BASECAMP, str(Path.home())),
                IdentityDialog(cat, Level.BASECAMP), ProgressDialog("Cloning")):
        for w in selectable_widgets(dlg):
            key = help_key_for(w)
            assert key and cat.has(key), f"{type(dlg).__name__}: {type(w).__name__} {key}"
            if not key.startswith("action."):
                assert cat.problems(default_registry(), [key]) == []


def test_clone_dialog_name_and_validation(qapp, tmp_path):
    from gitsherpa.help.catalog import default_catalog
    from gitsherpa.ui.dialogs import CloneDialog, folder_name_from_url

    assert folder_name_from_url("https://github.com/u/My-Repo.git") == "My-Repo"
    assert folder_name_from_url("git@github.com:u/thing.git") == "thing"
    d = CloneDialog(default_catalog(), Level.BASECAMP, str(tmp_path))
    ok = d.box.buttons()[0]
    assert not ok.isEnabled()
    d.url.setText("https://example.invalid/team/widget.git")
    assert d.name.text() == "widget" and ok.isEnabled()
    (tmp_path / "widget").mkdir()
    (tmp_path / "widget" / "f").write_text("x")
    d._update()
    assert not ok.isEnabled()  # target exists and isn't empty


def do_undo(ui, qapp):
    """Undo once the running action (if any) has finished and been recorded."""
    wait_until(qapp, lambda: ui.executor.in_flight == 0, what="idle before undo")
    return ui.executor.undo_last()
