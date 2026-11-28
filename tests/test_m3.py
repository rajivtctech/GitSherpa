"""M3: sharing (step 6), history (step 8), Undo last action, backup pruning."""

from __future__ import annotations

import time

import pytest
from conftest import git
from test_m2 import do_undo, open_and_wait, read, refresh_and_wait, ui, wait_until  # noqa: F401

from gitsherpa.git.parsers import Commit
from gitsherpa.git.runner import run_git
from gitsherpa.graph import layout
from gitsherpa.levels import Level, Step
from gitsherpa.safety import BACKUP_PREFIX, list_backups, prune_backups


def C(oid, *parents):
    return Commit(oid, list(parents), "a", "a@x", 0, [], oid)


# ---------------------------------------------------------------- graph

def test_layout_linear_history_stays_in_one_lane():
    rows, lanes = layout([C("c", "b"), C("b", "a"), C("a")])
    assert [r.col for r in rows] == [0, 0, 0] and lanes == []


def test_layout_fork_and_merge():
    # m merges f into main:  m(b, f) ; f(a) ; b(a) ; a
    rows, _ = layout([C("m", "b", "f"), C("f", "a"), C("b", "a"), C("a")])
    cols = {r.commit.oid: r.col for r in rows}
    assert cols["m"] == 0 and cols["b"] == 0 and cols["f"] == 1
    assert rows[0].after == ["b", "f"]
    assert cols["a"] == 0  # both lanes join back at a
    assert rows[-1].before[:2] == ["a", "a"] or rows[-1].before == ["a", "a"]


def test_layout_continues_across_pages():
    commits = [C("d", "c"), C("c", "b"), C("b", "a"), C("a")]
    r1, lanes = layout(commits[:2])
    r2, _ = layout(commits[2:], lanes)
    assert [r.col for r in r1 + r2] == [0, 0, 0, 0]


# ---------------------------------------------------------------- pruning

def test_prune_old_backups(repo):
    run = lambda a: run_git(a, repo)  # noqa: E731
    head = run(["rev-parse", "HEAD"]).out.strip()
    old = BACKUP_PREFIX + "20200101-000000-000-changes.discard"
    new = BACKUP_PREFIX + time.strftime("%Y%m%d-%H%M%S") + "-000-changes.discard"
    for ref in (old, new):
        assert run(["update-ref", ref, head]).ok
    assert prune_backups(run, repo, 30) == 1
    assert [r for r, _ in list_backups(run)] == [new]


# ---------------------------------------------------------------- undo

def test_undo_commit_and_first_commit(ui, qapp, tmp_path):
    r = tmp_path / "p"
    r.mkdir()
    git(r, "init", "-q")
    ui._apply_level(Level.CLIMBER)
    open_and_wait(qapp, ui, r)
    (r / "f.txt").write_text("x")
    git(r, "add", "f.txt")
    refresh_and_wait(qapp, ui)
    done = []
    ui.executor.run("commit.create", {"message": "first"}, done.append)
    wait_until(qapp, lambda: done and ui.executor.undo_label == "Save snapshot", what="commit")
    do_undo(ui, qapp)
    wait_until(qapp, lambda: not run_git(["rev-parse", "-q", "--verify", "HEAD"], r).ok,
               what="first commit undone")
    refresh_and_wait(qapp, ui)
    st = ui.model.status
    assert st.branch.unborn and [e.path for e in st.staged] == ["f.txt"]  # still picked


def test_undo_stage_restores_exact_index(ui, qapp, repo):
    """Undo of 'add' must not lose changes that were already staged before it."""
    ui._apply_level(Level.CLIMBER)
    (repo / "a.txt").write_text("staged earlier\n")
    git(repo, "add", "a.txt")
    (repo / "a.txt").write_text("staged earlier\nplus more\n")
    (repo / "b.txt").write_text("b")
    open_and_wait(qapp, ui, repo)
    # ls-files -s is read-only; write-tree would take index.lock and race the app.
    before = git(repo, "ls-files", "-s")
    done = []
    ui.executor.run("stage.all", None, done.append)
    wait_until(qapp, lambda: done, what="stage all")
    assert git(repo, "ls-files", "-s") != before
    do_undo(ui, qapp)
    wait_until(qapp, lambda: git(repo, "ls-files", "-s") == before, what="index restored")


def test_undo_discard_brings_changes_back(ui, qapp, repo):
    open_and_wait(qapp, ui, repo)
    (repo / "a.txt").write_text("my work\n", newline="\n")
    refresh_and_wait(qapp, ui)
    page = ui.pages[Step.CHANGES]
    page.list.item(0).setSelected(True)
    page.discard()
    wait_until(qapp, lambda: read(repo / "a.txt") == "one\n", what="discarded")
    refresh_and_wait(qapp, ui)
    assert ui.executor.undo_label == "Throw away changes"
    do_undo(ui, qapp)
    wait_until(qapp, lambda: read(repo / "a.txt") == "my work\n", what="restored")
    assert ui.rec.asks == ['Undo "Throw away changes"?']  # L1 asks before undoing


def test_undo_branch_create_switch_delete(ui, qapp, repo):
    ui._apply_level(Level.SUMMIT)
    open_and_wait(qapp, ui, repo)
    git(repo, "branch", "old")

    def do(aid, **p):
        done = []
        ui.executor.run(aid, p, done.append)
        wait_until(qapp, lambda: done and ui.executor.undo_stack, what=aid)
        refresh_and_wait(qapp, ui)

    def undo():
        n = len(ui.executor.undo_stack)
        do_undo(ui, qapp)
        wait_until(qapp, lambda: len(ui.executor.undo_stack) == n - 1 and not ui.runner.busy,
                   what="undo")
        refresh_and_wait(qapp, ui)

    do("branch.create", name="topic")
    assert ui.model.current_branch == "topic"
    undo()
    assert ui.model.current_branch == "main"
    assert "topic" not in git(repo, "branch", "--format=%(refname:short)").split()
    do("branch.delete", name="old")
    undo()
    assert "old" in git(repo, "branch", "--format=%(refname:short)").split()


def test_undo_refuses_after_outside_change(ui, qapp, repo):
    ui._apply_level(Level.CLIMBER)
    open_and_wait(qapp, ui, repo)
    (repo / "x").write_text("x")
    git(repo, "add", "x")
    done = []
    ui.executor.run("commit.create", {"message": "mine"}, done.append)
    wait_until(qapp, lambda: done, what="commit")
    git(repo, "commit", "-q", "--allow-empty", "-m", "made in a terminal")
    assert not ui.executor.undo_last()
    assert ui.rec.infos == ['Can\'t undo "Save snapshot"']
    assert ui.executor.undo_label == "Save snapshot"  # kept: state changed, not unundoable


# ---------------------------------------------------------------- sharing

@pytest.fixture
def server(tmp_path):
    bare = tmp_path / "server.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(bare))
    return bare


def test_connect_publish_push_fetch_pull(ui, qapp, repo, server, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QInputDialog

    ui._apply_level(Level.BASECAMP)
    open_and_wait(qapp, ui, repo)
    page = ui.pages[Step.SYNC]
    assert not page.connect_btn.isHidden() and page.publish_btn.isHidden()
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: (str(server), True))
    page.connect_remote()
    wait_until(qapp, lambda: ui.model.remotes() == {"origin": str(server)}, what="connected")
    refresh_and_wait(qapp, ui)
    assert page.connect_btn.isHidden() and not page.publish_btn.isHidden()

    page.publish()
    wait_until(qapp, lambda: ui.model.status.branch.upstream == "origin/main", what="published")
    assert git(server, "rev-parse", "main") == git(repo, "rev-parse", "HEAD")

    # Someone else pushes; we fetch and see we're behind, then pull.
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(server), str(other))
    (other / "o.txt").write_text("o")
    git(other, "add", ".")
    git(other, "commit", "-q", "-m", "theirs")
    git(other, "push", "-q")
    page.fetch()
    wait_until(qapp, lambda: ui.model.status.branch.behind == 1, what="behind after fetch")
    assert "new snapshot" in page.summary.text()
    page.pull()
    wait_until(qapp, lambda: (repo / "o.txt").exists(), what="pulled")

    # Push after a local commit.
    (repo / "m.txt").write_text("m")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "mine")
    refresh_and_wait(qapp, ui)
    page.push()
    # Wait for the app's completion callback too, not just for git to finish.
    wait_until(qapp, lambda: git(server, "rev-parse", "main") == git(repo, "rev-parse", "HEAD")
               and ui.executor.undo_label == "Share my snapshots", what="pushed")
    assert ui.rec.errors == []
    assert {"remote.connect", "sync.publish", "sync.pull", "sync.push"} <= set(ui.rec.cards)
    # Push is a barrier: Undo explains rather than reaching past it.
    assert ui.executor.undo_label == "Share my snapshots"
    do_undo(ui, qapp)
    assert ui.rec.infos[-1] == 'Can\'t undo "Share my snapshots"'


def test_push_rejected_offers_update_then_push(ui, qapp, repo, server, tmp_path):
    ui._apply_level(Level.CLIMBER)
    git(repo, "remote", "add", "origin", str(server))
    git(repo, "push", "-q", "-u", "origin", "main")
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(server), str(other))
    (other / "o.txt").write_text("o")
    git(other, "add", ".")
    git(other, "commit", "-q", "-m", "theirs")
    git(other, "push", "-q")
    (repo / "m.txt").write_text("m")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "mine")
    open_and_wait(qapp, ui, repo)
    ui.pages[Step.SYNC].push()
    wait_until(qapp, lambda: "Get updates first?" in ui.rec.asks
               and git(server, "rev-parse", "main") == git(repo, "rev-parse", "HEAD"),
               what="pull then push")
    assert (repo / "o.txt").exists() and ui.rec.errors == []


def test_publish_into_github_style_repo_with_readme(ui, qapp, repo, server, tmp_path):
    """The classic trap: the online repo was created with a README."""
    seed = tmp_path / "seed"
    git(tmp_path, "clone", "-q", str(server), str(seed))
    (seed / "README.md").write_text("# Project\n")
    git(seed, "add", ".")
    git(seed, "commit", "-q", "-m", "Initial commit")
    git(seed, "push", "-q", "origin", "HEAD:main")
    git(repo, "remote", "add", "origin", str(server))
    ui._apply_level(Level.TREKKER)
    open_and_wait(qapp, ui, repo)
    ui.pages[Step.SYNC].publish()
    wait_until(qapp, lambda: ui.model.status and ui.model.status.branch.upstream == "origin/main"
               and git(server, "rev-parse", "main") == git(repo, "rev-parse", "HEAD"),
               what="combined and published", timeout=20)
    refresh_and_wait(qapp, ui)
    assert ui.rec.asks == ["Get updates first?", "Combine the two projects?"]
    assert (repo / "README.md").exists() and (repo / "a.txt").exists()
    assert ui.rec.errors == []


def test_conflicting_pull_shows_banner_and_abort(ui, qapp, repo, server, tmp_path):
    ui._apply_level(Level.CLIMBER)
    git(repo, "remote", "add", "origin", str(server))
    git(repo, "push", "-q", "-u", "origin", "main")
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(server), str(other))
    (other / "a.txt").write_text("theirs\n")
    git(other, "commit", "-q", "-am", "theirs")
    git(other, "push", "-q")
    (repo / "a.txt").write_text("mine\n")
    git(repo, "commit", "-q", "-am", "mine")
    open_and_wait(qapp, ui, repo)
    ui.pages[Step.SYNC].pull()
    wait_until(qapp, lambda: ui.model.operation == "merge" and not ui.banner.isHidden(),
               what="banner")
    assert ui.rec.errors == []  # the banner explains; no error box
    ui.banner_abort.click()
    # After cancelling, the branch really has diverged, so the guidance switches prompts.
    try:
        wait_until(qapp, lambda: ui.model.operation is None and ui.banner_prompt is not None
                   and ui.banner_prompt.key == "diverged", what="aborted", timeout=30)
    except AssertionError:
        raise AssertionError(f"not aborted: op={ui.model.operation} errors={ui.rec.errors} "
                             f"prompt={ui.banner_prompt and ui.banner_prompt.key}") from None
    assert read(repo / "a.txt") == "mine\n"


# ---------------------------------------------------------------- history

def test_history_page_select_revert_and_undo(ui, qapp, repo):
    for i in range(3):
        (repo / f"f{i}.txt").write_text(str(i))
        git(repo, "add", ".")
        git(repo, "commit", "-q", "-m", f"add f{i}")
    ui._apply_level(Level.TREKKER)
    open_and_wait(qapp, ui, repo)
    page = ui.pages[Step.HISTORY]
    wait_until(qapp, lambda: page.tree.topLevelItemCount() == 4, what="history loaded")
    page.tree.setCurrentItem(page.tree.topLevelItem(1))  # "add f1"
    assert page.selected_commit().subject == "add f1"
    assert page.files.count() == 1 and page.files.item(0).text().startswith("f1.txt")
    page.files.setCurrentRow(0)
    wait_until(qapp, lambda: "+1" in page.diff.inline.toPlainText(), what="file diff")

    page.revert()
    # git removes the file before it creates the commit: wait for the commit.
    wait_until(qapp, lambda: git(repo, "log", "-1", "--format=%s").startswith('Revert "add f1"')
               and not ui.executor.in_flight, what="reverted")
    assert git(repo, "log", "-1", "--format=%s").startswith('Revert "add f1"')
    refresh_and_wait(qapp, ui)
    wait_until(qapp, lambda: page.tree.topLevelItemCount() == 5, what="history reloaded")
    do_undo(ui, qapp)
    wait_until(qapp, lambda: (repo / "f1.txt").exists(), what="revert undone")
    assert git(repo, "log", "-1", "--format=%s").strip() == "add f2"


def test_history_paging(ui, qapp, repo, monkeypatch):
    from gitsherpa.ui import pages

    monkeypatch.setattr(pages, "HISTORY_PAGE", 2)
    for i in range(4):
        git(repo, "commit", "-q", "--allow-empty", "-m", f"c{i}")
    open_and_wait(qapp, ui, repo)
    page = ui.pages[Step.HISTORY]
    page.reload()
    wait_until(qapp, lambda: page.tree.topLevelItemCount() == 2, what="page 1")
    assert not page.more_btn.isHidden()
    page.load_more()
    wait_until(qapp, lambda: page.tree.topLevelItemCount() == 4, what="page 2")
    page.load_more()
    wait_until(qapp, lambda: page.tree.topLevelItemCount() == 5, what="page 3")
    assert page.more_btn.isHidden()


def test_credential_hint_respects_per_host_helpers(ui, qapp, repo):
    git(repo, "remote", "add", "origin", "https://example.invalid/team/repo.git")
    ui._apply_level(Level.BASECAMP)
    open_and_wait(qapp, ui, repo)
    page = ui.pages[Step.SYNC]
    page.on_status(ui.model.status)
    assert "Signing in isn't set up" in page.hint.text()
    git(repo, "config", "credential.https://example.invalid.helper", "store")
    page.on_status(ui.model.status)
    assert page.hint.text() == ""
