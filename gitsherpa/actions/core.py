"""Core actions, SPEC §4 and §6.1. The advanced actions (§6.2) are added in M5.

Conventions for builders:
  * "--" always comes before paths, so a file called "-n" or "main" is never
    mistaken for an option or a branch name.
  * Network commands pass --progress, because git only prints progress to a
    terminal by default and our stderr is a pipe.
"""

from __future__ import annotations

from collections.abc import Sequence

from ..levels import Level, Step
from .registry import Action, ActionRegistry, Effect, Undo

L1, L2 = Level.BASECAMP, Level.TREKKER
FILE = {"paths": "<file>"}


def _seq(paths: str | Sequence[str]) -> list[str]:
    return [paths] if isinstance(paths, str) else list(paths)


def _opt(*items: str | None) -> list[str]:
    return [i for i in items if i]


CORE_ACTIONS: list[Action] = [
    # 1 Get a project ------------------------------------------------------
    Action("repo.init", Step.GET_PROJECT, "Create a new project", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda folder: ["init", folder], example={"folder": "<folder>"}),
    Action("repo.clone", Step.GET_PROJECT, "Copy a project from the internet", L1,
           Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda url, folder: ["clone", "--progress", url, folder],
           example={"url": "<url>", "folder": "<folder>"}),
    Action("repo.open", Step.GET_PROJECT, "Open a project on this computer", L1),

    # 2 Choose where to work ------------------------------------------------
    Action("branch.create", Step.BRANCH, "Start a new branch", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda name, start=None: ["switch", "-c", name, *_opt(start)],
           example={"name": "<branch>"}),
    Action("branch.switch", Step.BRANCH, "Switch to another branch", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda name: ["switch", name], example={"name": "<branch>"}),
    Action("branch.rename", Step.BRANCH, "Rename a branch", L2, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda old, new: ["branch", "-m", old, new],
           example={"old": "<branch>", "new": "<new-name>"}),
    Action("branch.delete", Step.BRANCH, "Delete a finished branch", L2, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda name: ["branch", "-d", name], example={"name": "<branch>"}),

    # 3 Make changes --------------------------------------------------------
    Action("changes.diff", Step.CHANGES, "See what changed", L1,
           builder=lambda paths=(): ["diff", "--", *_seq(paths)], example=FILE),
    Action("changes.open_editor", Step.CHANGES, "Open in editor", L1),
    # New (untracked) files aren't in Git at all, so nothing in Git can bring
    # them back. They go to the system trash/recycle bin instead of being deleted.
    Action("changes.trash_new", Step.CHANGES, "Move new file to trash", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE),
    Action("repo.refresh", Step.CHANGES, "Refresh", L1),
    Action("changes.discard", Step.CHANGES, "Throw away changes", L1, Effect.LOCAL,
           destructive=True, undo=Undo.SAFETY_REF,
           builder=lambda paths: ["restore", "--worktree", "--", *_seq(paths)],
           example=FILE),

    # 4 Pick what to save ---------------------------------------------------
    Action("stage.add", Step.STAGE, "Add to the next snapshot", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda paths: ["add", "--", *_seq(paths)], example=FILE),
    Action("stage.unstage", Step.STAGE, "Take out of the next snapshot", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda paths, unborn=False: (
               # Before the first commit there is no HEAD to restore from.
               ["rm", "--cached", "--quiet", "--", *_seq(paths)] if unborn
               else ["restore", "--staged", "--", *_seq(paths)]),
           example=FILE),
    Action("stage.all", Step.STAGE, "Add everything", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE, builder=lambda: ["add", "--all"]),

    # 5 Save a snapshot -----------------------------------------------------
    Action("commit.create", Step.COMMIT, "Save snapshot", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda message: ["commit", "-m", message],
           example={"message": "<message>"}),
    Action("config.identity", Step.COMMIT, "Set your name and email", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE),
    Action("commit.amend", Step.COMMIT, "Fix the last snapshot", L2, Effect.SHARED,
           undo=Undo.REVERSIBLE,
           builder=lambda message: ["commit", "--amend", "-m", message],
           example={"message": "<message>"}),

    # 6 Share & update ------------------------------------------------------
    Action("sync.fetch", Step.SYNC, "Check for updates", L1,
           builder=lambda remote=None: ["fetch", "--prune", "--progress", *_opt(remote)]),
    # Since git 2.33 a pull with no pull.rebase/pull.ff set fails once the two
    # sides have diverged. The page passes "merge" (git's long-standing default)
    # when the user hasn't chosen, so beginners never hit that wall.
    Action("sync.pull", Step.SYNC, "Get updates", L1, Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda strategy=None, remote=None, branch=None: [
               "pull", "--progress",
               *{"merge": ["--no-rebase"], "rebase": ["--rebase"]}.get(strategy, []),
               *_opt(remote, branch)]),
    Action("sync.pull_unrelated", Step.SYNC, "Combine with the online project", L1,
           Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda remote=None, branch=None: [
               "pull", "--progress", "--no-rebase", "--allow-unrelated-histories",
               *_opt(remote, branch)]),
    Action("remote.connect", Step.SYNC, "Connect to an online copy", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda url, name="origin": ["remote", "add", name, url],
           example={"url": "<url>"}),
    Action("sync.push", Step.SYNC, "Share my snapshots", L1, Effect.SHARED,
           undo=Undo.IRREVERSIBLE, builder=lambda: ["push", "--progress"]),
    Action("sync.publish", Step.SYNC, "Publish this branch", L1, Effect.SHARED,
           undo=Undo.IRREVERSIBLE,
           builder=lambda remote, branch: ["push", "--progress", "-u", remote, branch],
           example={"remote": "origin", "branch": "<branch>"}),

    # 7 Combine work --------------------------------------------------------
    Action("merge.branch", Step.COMBINE, "Bring in another branch", L2, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda branch: ["merge", "--no-edit", branch],
           example={"branch": "<branch>"}),
    # Conflicts reach Basecamp users through a plain "Get updates", so the
    # resolution tools are L1 even though starting a merge is L2 (SPEC Rev 1.3).
    Action("merge.abort", Step.COMBINE, "Cancel the merge", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE, builder=lambda: ["merge", "--abort"]),
    Action("merge.continue", Step.COMBINE, "Finish combining", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE, builder=lambda: ["merge", "--continue"]),
    # When one side deleted the file there is no version to check out:
    # keeping the deletion means `git rm`.
    Action("conflict.keep_mine", Step.COMBINE, "Keep my version", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda paths, remove=False: (["rm", "--quiet", "--", *_seq(paths)] if remove
                                                else ["checkout", "--ours", "--", *_seq(paths)]),
           example=FILE),
    Action("conflict.keep_theirs", Step.COMBINE, "Keep their version", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda paths, remove=False: (["rm", "--quiet", "--", *_seq(paths)] if remove
                                                else ["checkout", "--theirs", "--", *_seq(paths)]),
           example=FILE),
    Action("conflict.mark_resolved", Step.COMBINE, "Mark as fixed", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda paths: ["add", "--", *_seq(paths)], example=FILE),

    # 8 Look back & undo ----------------------------------------------------
    Action("history.view", Step.HISTORY, "Show history", L1,
           builder=lambda max_count=500: ["log", "--oneline", "--graph", "--decorate",
                                          f"--max-count={max_count}"]),
    Action("history.inspect", Step.HISTORY, "Look inside a snapshot", L1,
           builder=lambda commit: ["show", "--stat", "--patch", commit],
           example={"commit": "<commit>"}),
    Action("history.revert", Step.HISTORY, "Reverse a snapshot", L2, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda commit: ["revert", "--no-edit", commit],
           example={"commit": "<commit>"}),

    Action("history.revert_continue", Step.HISTORY, "Finish reversing", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE, builder=lambda: ["revert", "--continue"]),
    Action("history.revert_abort", Step.HISTORY, "Cancel reversing", L1, Effect.LOCAL,
           undo=Undo.REVERSIBLE, builder=lambda: ["revert", "--abort"]),

    # Advanced drawer (core part, SPEC F-10) --------------------------------
    Action("stash.save", Step.ADVANCED, "Put changes aside", L2, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda message: ["stash", "push", "--include-untracked", "-m", message],
           example={"message": "<note>"}),
    Action("stash.list", Step.ADVANCED, "List put-aside changes", L2,
           builder=lambda: ["stash", "list"]),
    Action("stash.apply", Step.ADVANCED, "Bring back (keep copy)", L2, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda ref: ["stash", "apply", ref], example={"ref": "stash@{0}"}),
    Action("stash.pop", Step.ADVANCED, "Bring back (remove copy)", L2, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda ref: ["stash", "pop", ref], example={"ref": "stash@{0}"}),
    Action("stash.drop", Step.ADVANCED, "Delete put-aside changes", L2, Effect.LOCAL,
           destructive=True, undo=Undo.SAFETY_REF,
           builder=lambda ref: ["stash", "drop", ref], example={"ref": "stash@{0}"}),
    Action("tag.create", Step.ADVANCED, "Label this snapshot", L2, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda name, message: ["tag", "-a", name, "-m", message],
           example={"name": "<tag>", "message": "<message>"}),
    Action("tag.push", Step.ADVANCED, "Share a label", L2, Effect.SHARED,
           undo=Undo.IRREVERSIBLE,
           builder=lambda remote, name: ["push", remote, "tag", name],
           example={"remote": "origin", "name": "<tag>"}),
    Action("tag.delete", Step.ADVANCED, "Remove a label", L2, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda name: ["tag", "-d", name], example={"name": "<tag>"}),
]


def register_core(registry: ActionRegistry) -> None:
    for action in CORE_ACTIONS:
        registry.register(action)
