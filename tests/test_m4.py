"""M4: step 7 (merge + guided conflict resolver), stash, tags, guided prompts."""

from __future__ import annotations

import pytest
from conftest import git
from test_m2 import do_undo, open_and_wait, read, refresh_and_wait, ui, wait_until  # noqa: F401

from gitsherpa.git.parsers import EntryKind, Status, StatusEntry
from gitsherpa.guidance import guidance
from gitsherpa.levels import Level, Step
from gitsherpa.safety import list_backups
from gitsherpa.git.runner import run_git
from gitsherpa.ui.pages import has_markers
from PySide6.QtCore import Qt

UR = Qt.ItemDataRole.UserRole


def lf(path, text):
    path.write_text(text, newline="\n")


# ---------------------------------------------------------------- pure parts

def _status(head="main", ahead=0, behind=0, upstream="origin/main", conflicts=0, detached=False):
    st = Status()
    st.branch.oid = "a" * 40
    st.branch.head = None if detached else head
    st.branch.upstream = upstream
    st.branch.ahead, st.branch.behind = ahead, behind
    st.entries = [StatusEntry(EntryKind.UNMERGED, f"c{i}", "U", "U") for i in range(conflicts)]
    return st


def test_guidance_situations():
    assert guidance(_status(), None, Level.BASECAMP) is None
    p = guidance(_status(conflicts=2), "merge", Level.BASECAMP, "Merge branch 'x'")
    assert p.key == "operation" and "2 files" in p.html and "Merge branch 'x'" in p.html
    assert [b[2] for b in p.buttons] == ["goto_combine", "abort"]
    assert "All clashes are sorted out" in guidance(_status(), "merge", Level.BASECAMP).html
    assert guidance(_status(detached=True), None, Level.BASECAMP).key == "detached"
    d = guidance(_status(ahead=1, behind=2), None, Level.TREKKER)
    assert d.key == "diverged" and d.buttons[0][2] == "get_updates"
    short = guidance(_status(conflicts=1), "merge", Level.SUMMIT)
    assert len(short.html) < 60  # experts get the one-liner
    assert guidance(_status(), "rebase", Level.BASECAMP).key == "operation"  # resolver handles it (M5)


def test_marker_detection():
    assert has_markers("a\n<<<<<<< HEAD\nx\n=======\ny\n>>>>>>> other\n")
    assert not has_markers("a\nb == c\n")


# ---------------------------------------------------------------- fixtures

@pytest.fixture
def clash(tmp_path, repo):
    """repo and a server that disagree about a.txt and c.txt. repo is ahead 1, behind 1."""
    server = tmp_path / "server.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(server))
    lf(repo / "c.txt", "base\n")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "add c")
    git(repo, "remote", "add", "origin", str(server))
    git(repo, "push", "-q", "-u", "origin", "main")
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(server), str(other))
    lf(other / "a.txt", "theirs\n")
    lf(other / "c.txt", "their c\n")
    git(other, "commit", "-q", "-am", "their edits")
    git(other, "push", "-q")
    lf(repo / "a.txt", "mine\n")
    lf(repo / "c.txt", "my c\n")
    git(repo, "commit", "-q", "-am", "my edits")
    return repo


def conflicted_paths(page):
    return [page.files.item(i).data(UR) for i in range(page.files.count())
            if not page.files.item(i).data(UR + 1)]


def select(page, path):
    for i in range(page.files.count()):
        if page.files.item(i).data(UR) == path:
            page.files.setCurrentRow(i)
            return
    raise AssertionError(path)


# ---------------------------------------------------------------- exit criterion

def test_basecamp_resolves_conflict_end_to_end(ui, qapp, clash):
    """SPEC M4 exit: a conflict resolved end to end at L1.

    Get updates -> clash -> banner -> step 7 -> keep mine for one file, edit the
    result for the other -> Finish -> one merge snapshot, nothing left over.
    """
    repo = clash
    ui._apply_level(Level.BASECAMP)
    open_and_wait(qapp, ui, repo)
    ui.pages[Step.SYNC].pull()
    wait_until(qapp, lambda: ui.model.operation == "merge" and ui.banner_prompt is not None
               and ui.banner_prompt.key == "operation", what="clash banner")
    assert ui.rec.errors == []

    # The banner's first button takes a beginner to the resolver.
    ui.banner_buttons[0].click()
    assert ui.current_step() is Step.COMBINE
    page = ui.pages[Step.COMBINE]
    assert not page.resolver.isHidden()
    assert sorted(conflicted_paths(page)) == ["a.txt", "c.txt"]

    select(page, "a.txt")
    assert page.yours.toPlainText() == "mine\n" and page.theirs.toPlainText() == "theirs\n"
    assert has_markers(page.result.toPlainText())
    page.mine_btn.click()
    wait_until(qapp, lambda: conflicted_paths(page) == ["c.txt"], what="a.txt fixed")

    select(page, "c.txt")
    page.result.setPlainText("my c and their c")
    page.save_btn.click()
    wait_until(qapp, lambda: conflicted_paths(page) == [] and page.finish_merge.isEnabled(),
               what="all fixed")
    assert "All clashes are sorted out" in page.op_label.text()

    page.finish_merge.click()
    wait_until(qapp, lambda: ui.model.operation is None, what="merge finished")
    refresh_and_wait(qapp, ui)
    parents = git(repo, "log", "-1", "--format=%P").split()
    assert len(parents) == 2  # a real merge snapshot
    assert read(repo / "a.txt") == "mine\n" and read(repo / "c.txt") == "my c and their c\n"
    assert ui.model.status.clean and ui.rec.errors == []
    # L1 confirmed each step that changed something.
    assert {"sync.pull", "conflict.keep_mine", "conflict.mark_resolved", "merge.continue"} \
        <= set(ui.rec.cards)
    assert ui.banner_prompt is None or ui.banner_prompt.key != "operation"


def test_undo_keep_mine_brings_clash_back(ui, qapp, clash):
    ui._apply_level(Level.CLIMBER)
    open_and_wait(qapp, ui, clash)
    ui.pages[Step.SYNC].pull()
    wait_until(qapp, lambda: ui.model.operation == "merge", what="clash")
    refresh_and_wait(qapp, ui)
    page = ui.pages[Step.COMBINE]
    select(page, "a.txt")
    page.mine_btn.click()
    wait_until(qapp, lambda: "a.txt" not in conflicted_paths(page)
               and ui.executor.undo_label == "Mark as fixed", what="fixed")
    do_undo(ui, qapp)
    wait_until(qapp, lambda: "a.txt" in conflicted_paths(page), what="clash back")
    assert has_markers(read(clash / "a.txt"))


def test_keep_side_that_deleted_the_file(ui, qapp, tmp_path, repo):
    git(repo, "switch", "-q", "-c", "gone")
    git(repo, "rm", "-q", "a.txt")
    git(repo, "commit", "-q", "-m", "delete a")
    git(repo, "switch", "-q", "main")
    lf(repo / "a.txt", "edited\n")
    git(repo, "commit", "-q", "-am", "edit a")
    assert not run_git(["merge", "gone"], repo).ok  # modify/delete conflict
    ui._apply_level(Level.CLIMBER)
    open_and_wait(qapp, ui, repo)
    page = ui.pages[Step.COMBINE]
    select(page, "a.txt")
    assert "deleted on their side" in page.theirs.toPlainText()
    page.theirs_btn.click()  # keep their deletion -> git rm
    wait_until(qapp, lambda: conflicted_paths(page) == [], what="resolved by removal")
    assert not (repo / "a.txt").exists()


def test_merge_branch_at_trekker_and_undo(ui, qapp, repo):
    git(repo, "switch", "-q", "-c", "feature")
    lf(repo / "f.txt", "f\n")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "feature work")
    git(repo, "switch", "-q", "main")
    lf(repo / "m.txt", "m\n")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "main work")
    ui._apply_level(Level.TREKKER)
    open_and_wait(qapp, ui, repo)
    page = ui.pages[Step.COMBINE]
    assert not page.merge_box.isHidden()
    wait_until(qapp, lambda: page.pick.findText("feature") >= 0, what="branch list")
    page.pick.setCurrentText("feature")
    before = git(repo, "rev-parse", "HEAD").strip()
    page.merge()
    wait_until(qapp, lambda: (repo / "f.txt").exists() and ui.executor.undo_label, what="merged")
    assert len(git(repo, "log", "-1", "--format=%P").split()) == 2
    do_undo(ui, qapp)
    wait_until(qapp, lambda: git(repo, "rev-parse", "HEAD").strip() == before, what="undone")
    assert not (repo / "f.txt").exists()


def test_merge_box_hidden_at_basecamp(ui, qapp, repo):
    ui._apply_level(Level.BASECAMP)
    open_and_wait(qapp, ui, repo)
    page = ui.pages[Step.COMBINE]
    assert page.merge_box.isHidden() and "Nothing to combine" in page.idle.text()


def test_revert_conflict_resolved_in_step_7(ui, qapp, repo):
    lf(repo / "a.txt", "two\n")
    git(repo, "commit", "-q", "-am", "two")
    lf(repo / "a.txt", "three\n")
    git(repo, "commit", "-q", "-am", "three")
    target = git(repo, "rev-parse", "HEAD~1").strip()  # reverting "two" clashes with "three"
    ui._apply_level(Level.TREKKER)
    open_and_wait(qapp, ui, repo)
    ui.executor.run("history.revert", {"commit": target}, show_errors=False)
    wait_until(qapp, lambda: ui.model.operation == "revert", what="revert clash")
    refresh_and_wait(qapp, ui)
    page = ui.pages[Step.COMBINE]
    assert not page.finish_revert.isHidden() and page.finish_merge.isHidden()
    select(page, "a.txt")
    page.result.setPlainText("one\nthree")
    page.save_btn.click()
    wait_until(qapp, lambda: page.finish_revert.isEnabled(), what="fixed")
    page.finish_revert.click()
    wait_until(qapp, lambda: ui.model.operation is None, what="revert done")
    assert git(repo, "log", "-1", "--format=%s").startswith("Revert")


def test_save_with_markers_asks_first(ui, qapp, clash, monkeypatch):
    ui._apply_level(Level.CLIMBER)
    open_and_wait(qapp, ui, clash)
    ui.pages[Step.SYNC].pull()
    wait_until(qapp, lambda: ui.model.operation == "merge", what="clash")
    refresh_and_wait(qapp, ui)
    page = ui.pages[Step.COMBINE]
    select(page, "a.txt")
    monkeypatch.setattr(ui.executor, "ask", lambda t, x: ui.rec.asks.append(t) or False)
    page.save_btn.click()
    assert ui.rec.asks == ["Clash markers are still there"]
    assert "a.txt" in conflicted_paths(page)  # declined: nothing marked


# ---------------------------------------------------------------- stash & tags

def test_stash_save_pop_drop_with_backup_and_undo(ui, qapp, repo):
    ui._apply_level(Level.SUMMIT)
    open_and_wait(qapp, ui, repo)
    page = ui.pages[Step.ADVANCED]
    lf(repo / "a.txt", "wip\n")
    refresh_and_wait(qapp, ui)
    page.stash_msg.setText("half-done")
    page.stash_save()
    wait_until(qapp, lambda: page.stash_list.count() == 1 and read(repo / "a.txt") == "one\n",
               what="stashed")
    assert "half-done" in page.stash_list.item(0).text()
    page.stash_list.setCurrentRow(0)
    wait_until(qapp, lambda: "+wip" in page.diff.inline.toPlainText(), what="stash preview")

    # Drop is destructive: a backup is taken, and Undo puts the entry back.
    page._stash("stash.drop")
    wait_until(qapp, lambda: page.stash_list.count() == 0
               and ui.executor.undo_label == "Delete put-aside changes", what="dropped")
    assert any("stash.drop" in r for r, _ in list_backups(lambda a: run_git(a, repo)))
    do_undo(ui, qapp)
    wait_until(qapp, lambda: (refresh_and_wait(qapp, ui) or True) and page.stash_list.count() == 1,
               what="drop undone")

    page.stash_list.setCurrentRow(0)
    page._stash("stash.pop")
    wait_until(qapp, lambda: read(repo / "a.txt") == "wip\n", what="popped")
    refresh_and_wait(qapp, ui)
    assert page.stash_list.count() == 0


def test_tags_create_push_delete_and_undo(ui, qapp, repo, tmp_path):
    server = tmp_path / "s.git"
    git(tmp_path, "init", "-q", "--bare", str(server))
    git(repo, "remote", "add", "origin", str(server))
    ui._apply_level(Level.TREKKER)
    open_and_wait(qapp, ui, repo)
    page = ui.pages[Step.ADVANCED]
    page.tag_name.setText("bad name")
    page.tag_create()
    assert ui.rec.infos == ["Can't use that name"]
    page.tag_name.setText("v1.0")
    page.tag_msg.setText("First release")
    page.tag_create()
    wait_until(qapp, lambda: page.tag_list.count() == 1, what="tag created")
    page.tag_list.setCurrentRow(0)
    page.tag_push()
    wait_until(qapp, lambda: "refs/tags/v1.0" in git(server, "for-each-ref", "refs/tags"),
               what="tag pushed")
    page.tag_list.setCurrentRow(0)
    oid = git(repo, "rev-parse", "refs/tags/v1.0").strip()
    page.tag_delete()
    wait_until(qapp, lambda: (refresh_and_wait(qapp, ui) or True) and page.tag_list.count() == 0,
               what="tag deleted")
    do_undo(ui, qapp)
    wait_until(qapp, lambda: run_git(["rev-parse", "-q", "--verify", "refs/tags/v1.0"], repo).ok,
               what="tag restored")
    assert git(repo, "rev-parse", "refs/tags/v1.0").strip() == oid  # same annotated tag object
    assert git(repo, "cat-file", "-t", "v1.0").strip() == "tag"


def test_undo_waits_for_running_action(ui, qapp, repo):
    ui._apply_level(Level.SUMMIT)
    open_and_wait(qapp, ui, repo)
    lf(repo / "a.txt", "x\n")
    ui.executor.run("stage.all")
    assert ui.executor.in_flight == 1
    assert not ui.executor.undo_last()  # refused while the action runs
    wait_until(qapp, lambda: ui.executor.in_flight == 0, what="finished")
