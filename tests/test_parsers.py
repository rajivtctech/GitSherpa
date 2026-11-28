from __future__ import annotations

import os

from conftest import git

from gitsherpa.git.parsers import (BRANCH_ARGS, STATUS_ARGS, EntryKind, log_args,
                                   parse_branches, parse_log, parse_numstat, parse_status,
                                   parse_version)
from gitsherpa.git.runner import run_git


def status(path):
    r = run_git(STATUS_ARGS, path)
    assert r.ok, r.err
    return parse_status(r.stdout)


# ---------------------------------------------------------------- version

def test_version_variants():
    assert parse_version("git version 2.53.0\n") == (2, 53, 0)
    assert parse_version("git version 2.39.2.windows.1") == (2, 39, 2)
    assert parse_version("git version 2.39.3 (Apple Git-146)") == (2, 39, 3)
    assert parse_version("git version 2.30") == (2, 30, 0)
    assert parse_version("nonsense") is None


def test_real_git_version_meets_minimum():
    from gitsherpa.git.runner import MIN_GIT_VERSION
    ver = parse_version(run_git(["--version"]).out)
    assert ver is not None and ver >= MIN_GIT_VERSION


# ---------------------------------------------------------------- status

def test_unborn_branch(tmp_path):
    git(tmp_path, "init", "-q")
    st = status(tmp_path)
    assert st.branch.unborn and st.branch.head == "main"
    assert st.clean


def test_clean_repo(repo):
    st = status(repo)
    assert st.clean and not st.branch.unborn and not st.branch.detached
    assert st.branch.head == "main" and len(st.branch.oid) == 40


def test_mixed_changes_with_awkward_names(repo):
    (repo / "a.txt").write_text("one\ntwo\n")  # modified, unstaged
    (repo / "b.txt").write_text("new\n")
    git(repo, "add", "b.txt")  # added, staged
    (repo / "sp ace.txt").write_text("x")  # untracked, space in name
    (repo / "café ünï.txt").write_text("x")  # untracked, non-ASCII
    awkward = ["sp ace.txt", "café ünï.txt"]
    if os.name != "nt":  # Windows forbids tabs in file names
        (repo / "tab\tname.txt").write_text("x")
        awkward.append("tab\tname.txt")
    st = status(repo)
    by = {e.path: e for e in st.entries}
    assert by["a.txt"].kind is EntryKind.ORDINARY and by["a.txt"].unstaged and not by["a.txt"].staged
    assert by["b.txt"].staged and by["b.txt"].x == "A"
    for name in awkward:
        assert by[name].untracked, name
    assert not st.clean


def test_rename_record_consumes_original_path(repo):
    git(repo, "mv", "a.txt", "renamed file.txt")
    (repo / "after.txt").write_text("x")  # must still parse after the rename record
    st = status(repo)
    ren = [e for e in st.entries if e.kind is EntryKind.RENAMED]
    assert len(ren) == 1
    assert ren[0].path == "renamed file.txt" and ren[0].orig_path == "a.txt"
    assert ren[0].score.startswith("R")
    assert any(e.path == "after.txt" and e.untracked for e in st.entries)


def test_detached_head(repo):
    git(repo, "checkout", "-q", "--detach")
    st = status(repo)
    assert st.branch.detached and st.branch.head is None


def test_upstream_ahead_behind_and_stash(tmp_path, repo):
    bare = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(bare))
    git(repo, "remote", "add", "origin", str(bare))
    git(repo, "push", "-q", "-u", "origin", "main")
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(bare), str(other))
    (other / "o.txt").write_text("o")
    git(other, "add", ".")
    git(other, "commit", "-q", "-m", "theirs")
    git(other, "push", "-q")
    (repo / "m.txt").write_text("m")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "mine")
    git(repo, "fetch", "-q")
    (repo / "a.txt").write_text("stash me\n")
    git(repo, "stash", "-q")
    st = status(repo)
    assert st.branch.upstream == "origin/main"
    assert (st.branch.ahead, st.branch.behind) == (1, 1)
    assert st.stash_count == 1


def test_conflict_entries(repo):
    git(repo, "switch", "-q", "-c", "feature")
    (repo / "a.txt").write_text("feature\n")
    git(repo, "commit", "-q", "-am", "feature")
    git(repo, "switch", "-q", "main")
    (repo / "a.txt").write_text("main\n")
    git(repo, "commit", "-q", "-am", "main")
    r = run_git(["merge", "feature"], repo)
    assert not r.ok
    st = status(repo)
    assert [e.path for e in st.conflicted] == ["a.txt"]
    assert st.conflicted[0].x == "U" and st.conflicted[0].y == "U"


# ---------------------------------------------------------------- branches

def test_branches_with_tracking(tmp_path, repo):
    bare = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(bare))
    git(repo, "remote", "add", "origin", str(bare))
    git(repo, "push", "-q", "-u", "origin", "main")
    git(repo, "branch", "topic")
    (repo / "z.txt").write_text("z")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "ahead by one")
    branches = {b.name: b for b in parse_branches(run_git(BRANCH_ARGS, repo).out)}
    assert branches["main"].is_head and branches["main"].upstream == "origin/main"
    assert branches["main"].ahead == 1 and branches["main"].behind == 0
    assert not branches["topic"].is_head and branches["topic"].upstream is None
    assert branches["origin/main"].is_remote
    assert branches["main"].subject == "ahead by one"


def test_branch_upstream_gone():
    line = "refs/heads/old\x1f" + "a" * 40 + "\x1f \x1forigin/old\x1fgone\x1fsubj"
    (b,) = parse_branches(line)
    assert b.upstream_gone and b.upstream == "origin/old"


# ---------------------------------------------------------------- log

def test_log_with_merge_and_tricky_subjects(repo):
    git(repo, "switch", "-q", "-c", "feature")
    (repo / "f.txt").write_text("f")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "subject, with comma | pipe; ünïcode")
    git(repo, "switch", "-q", "main")
    (repo / "g.txt").write_text("g")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "on main")
    git(repo, "merge", "-q", "--no-edit", "feature")
    git(repo, "tag", "v1")
    commits = parse_log(run_git(log_args(), repo).out)
    assert len(commits) == 4
    head = commits[0]
    assert head.is_merge and len(head.parents) == 2
    assert "tag: v1" in head.refs and any("main" in r for r in head.refs)
    assert any(c.subject == "subject, with comma | pipe; ünïcode" for c in commits)
    assert commits[-1].parents == [] and commits[-1].subject == "first"
    assert all(c.author_name == "Test User" and c.author_time > 0 for c in commits)


def test_log_paging(repo):
    for i in range(5):
        (repo / f"p{i}").write_text(str(i))
        git(repo, "add", ".")
        git(repo, "commit", "-q", "-m", f"c{i}")
    page1 = parse_log(run_git(log_args(max_count=3), repo).out)
    page2 = parse_log(run_git(log_args(max_count=3, skip=3), repo).out)
    assert [c.subject for c in page1] == ["c4", "c3", "c2"]
    assert [c.subject for c in page2] == ["c1", "c0", "first"]


# ---------------------------------------------------------------- numstat

def test_numstat_synthetic():
    data = (b"3\t1\tsrc/a.py\0"
            b"-\t-\timg.png\0"
            b"0\t0\t\0old name.txt\0new name.txt\0")
    stats = parse_numstat(data)
    assert [(s.path, s.added, s.deleted) for s in stats[:2]] == [("src/a.py", 3, 1),
                                                                  ("img.png", None, None)]
    assert stats[1].binary
    assert stats[2].path == "new name.txt" and stats[2].orig_path == "old name.txt"


def test_numstat_real_rename(repo):
    (repo / "a.txt").write_text("one\nline2\nline3\nline4\n")
    git(repo, "commit", "-q", "-am", "grow")
    git(repo, "mv", "a.txt", "b c.txt")
    r = run_git(["diff", "--cached", "--numstat", "-z", "-M"], repo)
    (s,) = parse_numstat(r.stdout)
    assert s.orig_path == "a.txt" and s.path == "b c.txt"
