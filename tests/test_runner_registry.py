from __future__ import annotations

import pytest
from conftest import git

from gitsherpa.actions.registry import (Action, ActionRegistry, Effect, RegistryError, Undo,
                                        default_registry)
from gitsherpa.git.parsers import STATUS_ARGS, parse_status
from gitsherpa.git.runner import format_command, git_env, run_git
from gitsherpa.levels import Level, Step

L1, L2, L3, L4 = Level


# ---------------------------------------------------------------- runner

def test_format_command_quoting():
    assert format_command(["add", "--", "a.txt"]) == "git add -- a.txt"
    assert format_command(["add", "--", "my file.txt"]) == "git add -- 'my file.txt'"
    assert format_command(["commit", "-m", "it's done"]) == 'git commit -m "it\'s done"'
    assert format_command(["add", "--", "<file>"]) == "git add -- <file>"
    assert format_command(["stash", "apply", "stash@{0}"]) == "git stash apply 'stash@{0}'"


def test_env_is_non_interactive():
    env = git_env()
    assert env["GIT_TERMINAL_PROMPT"] == "0"
    assert env["GIT_OPTIONAL_LOCKS"] == "0"
    assert env["GIT_EDITOR"] == ":"


def test_run_git_failure_does_not_raise(tmp_path):
    r = run_git(["status"], tmp_path)  # not a repository
    assert not r.ok and "not a git repository" in r.err


def test_bare_commit_without_message_aborts_instead_of_hanging(repo):
    (repo / "a.txt").write_text("changed\n")
    git(repo, "add", "a.txt")
    r = run_git(["commit"], repo, timeout=20)
    assert not r.ok  # GIT_EDITOR=":" leaves the message empty, so git aborts


# ---------------------------------------------------------------- registry

def test_core_registry_is_consistent():
    reg = default_registry()
    assert len(reg) >= 30
    for a in reg:
        if a.runs_git:
            assert a.preview().startswith("git ")
        if a.destructive:
            assert a.undo in (Undo.SAFETY_REF, Undo.IRREVERSIBLE)
    # Every rail step that L1 users see has at least one L1 action, except Combine (L2+).
    for step in (Step.GET_PROJECT, Step.BRANCH, Step.CHANGES, Step.STAGE, Step.COMMIT,
                 Step.SYNC, Step.HISTORY):
        assert reg.for_step(step, L1), step


@pytest.mark.parametrize("bad, msg", [
    (Action("x", Step.SYNC, "x", effect=Effect.SHARED, undo=Undo.IRREVERSIBLE,
            builder=lambda: ["push", "--force"]), "force-with-lease"),
    (Action("x", Step.CHANGES, "x", undo=Undo.REVERSIBLE), "read-only"),
    (Action("x", Step.CHANGES, "x", effect=Effect.LOCAL), "undo class"),
    (Action("x", Step.CHANGES, "x", effect=Effect.LOCAL, destructive=True,
            undo=Undo.REVERSIBLE), "safety ref"),
])
def test_registry_rejects_unsafe_definitions(bad, msg):
    with pytest.raises(RegistryError, match=msg):
        ActionRegistry().register(bad)


def test_registry_rejects_duplicates():
    reg = ActionRegistry()
    reg.register(Action("x", Step.CHANGES, "x"))
    with pytest.raises(RegistryError, match="duplicate"):
        reg.register(Action("x", Step.CHANGES, "x"))


def test_confirmation_policy_matrix():
    reg = default_registry()
    view, add, push, discard = (reg.get(i) for i in
                                ("changes.diff", "stage.add", "sync.push", "changes.discard"))
    # level:         L1     L2     L3     L4
    assert [view.needs_confirmation(lv) for lv in Level] == [False, False, False, False]
    assert [add.needs_confirmation(lv) for lv in Level] == [True, False, False, False]
    assert [push.needs_confirmation(lv) for lv in Level] == [True, True, False, False]
    assert [discard.needs_confirmation(lv) for lv in Level] == [True, True, True, True]
    # Skipping: destructive only at L4; non-destructive from L3.
    assert discard.needs_confirmation(L3, {"changes.discard"})
    assert not discard.needs_confirmation(L4, {"changes.discard"})
    assert add.needs_confirmation(L1, {"stage.add"})  # L1 users can't opt out


def test_builders_run_against_real_git(repo):
    """The argv each core action builds is accepted by real git."""
    reg = default_registry()

    def run(aid, **p):
        r = run_git(reg.get(aid).argv(**p), repo)
        assert r.ok, f"{aid}: {r.display}\n{r.err}"
        return r

    (repo / "new file.txt").write_text("x")
    run("stage.add", paths="new file.txt")
    run("stage.unstage", paths=["new file.txt"])
    run("stage.all")
    run("commit.create", message="Add file\n\nWith a body.")
    run("branch.create", name="topic")
    run("branch.switch", name="main")
    run("branch.rename", old="topic", new="topic2")
    run("branch.delete", name="topic2")
    (repo / "a.txt").write_text("edit\n")
    run("changes.diff", paths="a.txt")
    run("stash.save", message="wip")
    run("stash.list")
    run("stash.apply", ref="stash@{0}")
    run("changes.discard", paths="a.txt")
    run("stash.drop", ref="stash@{0}")
    run("tag.create", name="v0.1", message="first tag")
    run("tag.delete", name="v0.1")
    run("history.view")
    run("history.inspect", commit="HEAD")
    run("history.revert", commit="HEAD")
    st = parse_status(run_git(STATUS_ARGS, repo).stdout)
    assert st.clean


def test_async_runner_passes_extra_env(qapp, tmp_path):
    """Regression: GitProcess once shadowed its `env` argument and dropped it."""
    import time

    from gitsherpa.git.qrunner import CommandLog, GitRunner

    from PySide6.QtCore import QCoreApplication, QEvent

    log = CommandLog()
    runner = GitRunner(log, parent=log)  # one owner, deleted below
    got = []
    runner.start(["var", "GIT_EDITOR"], got.append, cwd=str(tmp_path),
                 env={"GIT_EDITOR": "my-editor"})
    deadline = time.monotonic() + 10
    while not got and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    assert got and got[0].out.strip() == "my-editor"
    log.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
